import {act, cleanup, fireEvent, render, screen, waitFor, within} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {afterEach, beforeEach, describe, expect, it, vi} from "vitest";
import {ApiError, readBackImportReview, searchImportSite, getImportImageState, getImportReviewDetail, getImportReviewQueue, saveImportReview,
  type ImportReviewDetail, type ImportReviewProblem, type ImportReviewQueue, type ImportReviewReceipt} from "../api";
import {emptyReviewPosition, resumeReviewPosition, ImportReviewWorkspace, type ImportReviewPosition} from "./ImportReviewWorkspace";

vi.mock("../api", async importOriginal => ({...await importOriginal<typeof import("../api")>(),
  getImportReviewDetail:vi.fn(), getImportReviewQueue:vi.fn(), saveImportReview:vi.fn(),
  searchImportSite:vi.fn(), getImportImageState:vi.fn(), readBackImportReview:vi.fn(),
}));
vi.mock("./ImportPrivateImagePanel", () => ({ImportPrivateImagePanel:()=>null}));
vi.mock("./ImportReviewChoices", () => ({
  ReviewPlaceChoice:({change}:{change:(value:unknown)=>void})=><button onClick={()=>change({type:"PLACE",mode:"OMIT",place_id:null,place_revision:null})}>Utelat teststed</button>,
  ReviewContactChoices:()=> <><div data-contact-source="first"><input data-review-field="phone_country" aria-label="Første telefonland"/>
      <input type="checkbox" data-review-field="contact_primary" aria-label="Primær intern kontakt"/></div>
    <div data-contact-source="second"><input data-review-field="phone_country" aria-label="Andre telefonland"/></div></>,
}));

const register = vi.fn();
const problem = (overrides:Partial<ImportReviewProblem> = {}):ImportReviewProblem => ({
  id:"required",code:"DEPENDENCY_REQUIRED",section:"relationships",field:null,refs:[],
  dependency:{key:"actor:related",ordinal:1},severity:"REQUIRED",...overrides,
});
function detail(ordinal:number, overrides:Partial<ImportReviewDetail> = {}):ImportReviewDetail {
  return {
    analysis_id:7,analysis_revision:4,source_id:`source:${ordinal}`,label:ordinal ? "Tilknyttet aktør" : "Saga Lund",
    candidate:{key:`candidate:${ordinal}`,source_id:`source:${ordinal}`,type:ordinal ? "actor" : "person",
      fields:ordinal ? {name:"Tilknyttet aktør"} : {full_name:"Saga Lund"},conflicts:{},contacts:[],refs:[{sheet:"Personer",row:2}],problems:[]},
    review:{ordinal,kind:ordinal ? "actor" : "person",status:"OPEN",group:"READY",revision:1,problems:[],decisions:{}},
    proposed_identity:null,crm_field_stamps:{},crm_link:null,matches:[],existing_contacts:[],sources:[],related_places:[],can_reuse_fields:[],
    ...overrides,
  };
}
function queue(candidate:ImportReviewDetail, overrides:Partial<ImportReviewQueue> = {}):ImportReviewQueue {
  return {
    analysis_id:7,analysis_revision:4,total:1,offset:0,next_offset:null,previous_offset:null,previous:null,next:null,
    anchor:candidate.review.ordinal,anchor_in_filter:true,focus:candidate.review.ordinal,reviewed:0,approved:0,
    candidate_groups:{READY:1,NEEDS_CHOICE:0,BLOCKED:0,SKIPPED:0},
    rows:[{...candidate.review,label:candidate.label,problem_count:candidate.review.problems.length}],...overrides,
  };
}
function mount(candidates:ImportReviewDetail[], position:ImportReviewPosition = emptyReviewPosition(), advice?:ImportReviewQueue["office_advice"]) {
  vi.mocked(getImportReviewDetail).mockImplementation(async (_tenant,_job,_revision,ordinal) => structuredClone(candidates.find(row=>row.review.ordinal===ordinal)!));
  vi.mocked(getImportReviewQueue).mockResolvedValue(queue(candidates[0],{office_advice:advice}));
  render(<ImportReviewWorkspace tenantId={2} jobId={13} revision={4} office="Syntetisk kontor" jobName="Syntetisk importjobb" position={position}
    context={{enabled:true,countries:["NO","SE"],contract:candidates[0].card?.research?
      {version:"test",sheets:{},types:{},categories:{musikk:"Musikk",film:"Film"},
        subcategories:{musikk:["Konsertarrangører","Musikere"],film:["Produsent"]}}:undefined}}
    register={register} onBack={vi.fn()}/>);
}
beforeEach(()=>{
  vi.clearAllMocks();
  vi.stubGlobal("ResizeObserver",class {observe() {} disconnect() {}});
  vi.mocked(getImportImageState).mockRejectedValue(new Error("No image in this fixture"));
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});

describe("Import review workspace",()=>{
  it("opens the parent selected by final check even for an ordinal nested on the second card",async()=>{
    const position={...emptyReviewPosition(),ordinal:4};
    const first=detail(1),second=detail(2,{label:"Andre scene"});
    vi.mocked(getImportReviewQueue).mockResolvedValueOnce(queue(first,{
      total:2,focus:2,rows:[...queue(first).rows,...queue(second).rows],
    }));
    mount([first,second],position);
    await waitFor(()=>expect(vi.mocked(getImportReviewDetail).mock.calls[0]?.[3]).toBe(2));
  });
  async function openWebsite(row:ImportReviewDetail) {
    mount([row]);
    await userEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    return screen.getByRole("textbox",{name:/Nettside/});
  }
  function receiptFor(row:ImportReviewDetail, website:string, revision=2):ImportReviewReceipt{
    return {...row,committed:true,committed_revision:revision,review:{...row.review,revision,
      decisions:{fields:{website:{mode:"VALUE",value:website}}}}};
  }
  it("preserves newer edits during a slow save and uses the committed revision for the next write",async()=>{
    const row=detail(1);
    const first="https://example.org";
    const last=first+"/program";
    let reply!:(r:ImportReviewReceipt)=>void;
    vi.mocked(saveImportReview).mockImplementationOnce(()=>new Promise(ok=>{reply=ok;}))
      .mockResolvedValueOnce(receiptFor(row,last,3));
    const input=await openWebsite(row);
    fireEvent.change(input,{target:{value:first}});
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
    expect(input).not.toHaveAttribute("readonly");
    fireEvent.change(input,{target:{value:last}});
    await act(async()=>reply(receiptFor(row,first)));
    expect(input).toHaveValue(last);
    await waitFor(()=>expect(saveImportReview).toHaveBeenLastCalledWith(2,13,1,expect.objectContaining({
      expected_revision:2,command:expect.objectContaining({field:"website",value:last}),
    })));
    expect(input).toHaveValue(last);
  });
  it("retains invalid input and moves focus to the offending field without advancing",async()=>{
    vi.mocked(saveImportReview).mockRejectedValueOnce(new ApiError(400,"",{code:"INVALID_REVIEW_COMMAND"}));
    const input=await openWebsite(detail(1));
    fireEvent.change(input,{target:{value:"example.org"}});
    expect(await screen.findByText(/Skriv hele nettadressen/)).toBeVisible();
    expect(input).toHaveValue("example.org");
    await waitFor(()=>expect(input).toHaveFocus());
    expect(screen.getByRole("button",{name:"Godkjenn og neste"})).toBeDisabled();
    expect(saveImportReview).toHaveBeenCalledTimes(1);
  });
  it("reads back a lost receipt after login without repeating the write",async()=>{
    const row=detail(1);
    const site="https://example.org";
    vi.mocked(saveImportReview).mockRejectedValueOnce(new Error("offline"));
    vi.mocked(readBackImportReview).mockRejectedValueOnce(new ApiError(403,"",{code:"EDITOR_SESSION_REQUIRED"}))
      .mockResolvedValueOnce(receiptFor(row,site));
    const input=await openWebsite(row);
    fireEvent.change(input,{target:{value:site}});
    expect(await screen.findByText(/Kontroller Editor-innloggingen/)).toBeVisible();
    await userEvent.click(screen.getByRole("button",{name:"Kontroller serverkvittering"}));
    expect(await screen.findByText("Lagret")).toBeVisible();
    expect(input).toHaveValue(site);
    expect(saveImportReview).toHaveBeenCalledTimes(1);
    const op=vi.mocked(saveImportReview).mock.calls[0][3].operation_id;
    expect(readBackImportReview).toHaveBeenCalledTimes(2);
    expect(readBackImportReview).toHaveBeenLastCalledWith(2,13,4,1,op);
  });
  it.each([401,403,409])("retains uncommitted text on HTTP %i until an explicit retry",async status=>{
    const row=detail(1);
    const site="https://example.org/ny";
    vi.mocked(saveImportReview).mockRejectedValueOnce(new ApiError(status,"",{})).mockResolvedValueOnce(receiptFor(row,site));
    const input=await openWebsite(row);
    fireEvent.change(input,{target:{value:site}});
    await screen.findByRole("alert");
    expect(input).toHaveValue(site);
    expect(saveImportReview).toHaveBeenCalledTimes(1);
    expect(readBackImportReview).not.toHaveBeenCalled();
    if(status===409){
      const updated=detail(1,{review:{...row.review,revision:2}});
      vi.mocked(getImportReviewDetail).mockResolvedValueOnce(updated);
      vi.mocked(saveImportReview).mockReset().mockResolvedValueOnce(receiptFor(row,site,3));
      fireEvent.click(screen.getByRole("button",{name:"Hent lagret revisjon"}));
    }
    fireEvent.click(await screen.findByRole("button",{name:status===409?"Bruk mitt utkast på ny revisjon":"Prøv å lagre feltvalg"}));
    expect(await screen.findByText("Lagret")).toBeVisible();
    expect(saveImportReview).toHaveBeenLastCalledWith(2,13,1,expect.objectContaining({expected_revision:status===409?2:1}));
  });
  it.each([false,true])("reconciles a 503 before any retry, committed %s",async committed=>{
    const row=detail(1);
    const site="https://example.org/ny";
    const result=receiptFor(row,site);
    vi.mocked(saveImportReview).mockRejectedValueOnce(new ApiError(503,"",{})).mockResolvedValue(result);
    vi.mocked(readBackImportReview).mockResolvedValueOnce({...result,committed});
    const input=await openWebsite(row);
    fireEvent.change(input,{target:{value:site}});
    await waitFor(()=>expect(readBackImportReview).toHaveBeenCalledTimes(1));
    if(!committed)fireEvent.click(await screen.findByRole("button",{name:"Prøv samme lagring"}));
    expect(await screen.findByText("Lagret")).toBeVisible();
    const writes=vi.mocked(saveImportReview).mock.calls;
    expect(writes).toHaveLength(committed?1:2);
    expect(writes[writes.length-1][3]).toEqual(writes[0][3]);
    expect(readBackImportReview).toHaveBeenCalledWith(2,13,4,1,writes[0][3].operation_id);
    expect(input).toHaveValue(site);
  });
  it("keeps an untouched public switch undecided and writes only the keyboard choice",async()=>{
    const row=detail(1);
    mount([row]);
    await userEvent.click(await screen.findByRole("button",{name:"Offentlig synlighet"}));
    const toggle=screen.getByRole("switch",{name:"Vis Tilknyttet aktør offentlig"});
    expect(toggle).not.toBeChecked();
    expect(saveImportReview).not.toHaveBeenCalled();
    vi.mocked(saveImportReview).mockResolvedValueOnce({...row,committed_revision:2,
      review:{...row.review,revision:2,decisions:{fields:{is_published:{mode:"VALUE",value:true}}}}});
    toggle.focus();
    await userEvent.keyboard(" ");
    expect(toggle).toBeChecked();
    expect(saveImportReview).toHaveBeenCalledTimes(1);
    expect(saveImportReview).toHaveBeenCalledWith(2,13,1,expect.objectContaining({
      command:expect.objectContaining({type:"FIELD",field:"is_published",mode:"VALUE",value:true}),
    }));
  });
  it("restores only filter and ordinal for the same tab, user, office, job and revision",async()=>{
    const position=resumeReviewPosition(2,77,13,4);
    position.query="Private text";
    position.filter="NOT_REVIEWED";
    mount([detail(1)],position);
    await screen.findByRole("heading",{name:"Tilknyttet aktør"});
    const key=position.bookmark!;
    await waitFor(()=>expect(JSON.parse(sessionStorage.getItem(key)!)).toEqual({filter:"NOT_REVIEWED",ordinal:1}));
    expect(resumeReviewPosition(2,77,13,4)).toMatchObject({ordinal:1,filter:"NOT_REVIEWED",query:""});
    for(const args of [[2,78,13,4],[1,77,13,4],[2,77,14,4],[2,77,13,5]]){
      expect(resumeReviewPosition(args[0],args[1],args[2],args[3]).ordinal).toBeNull();
    }
    sessionStorage.setItem(key,JSON.stringify({filter:"FAIL",ordinal:2}));
    expect(resumeReviewPosition(2,77,13,4).ordinal).toBeNull();
    sessionStorage.removeItem(key);
  });
  it("requires a separate stamped click to clear the last CRM tag",async()=>{
    const row=detail(0);
    row.candidate.fields.internal_tags=[];
    row.candidate.tag_rule_fields=["internal_tags"];
    row.crm_field_stamps.internal_tags="verified-tags";
    row.review.problems=[problem({code:"TAG_CLEAR_REQUIRES_CONFIRMATION",section:"classification",
      field:"internal_tags",dependency:null})];
    mount([row]);
    await userEvent.click(await screen.findByRole("button",{name:"Kategorier og tags"}));
    expect(saveImportReview).not.toHaveBeenCalled();
    vi.mocked(saveImportReview).mockResolvedValueOnce({...row,committed_revision:2,
      review:{...row.review,revision:2,problems:[]}});
    await userEvent.click(screen.getByRole("button",{name:"Fjern alle interne tags ved fullføring"}));
    expect(saveImportReview).toHaveBeenCalledWith(2,13,0,expect.objectContaining({command:{
      type:"FIELD",field:"internal_tags",mode:"VALUE",value:[],expected_stamp:"verified-tags",confirm_clear:true,
    }}));
  });
  it("refreshes office filters even when changing place keeps the row status",async()=>{
    const row=detail(0);
    row.candidate.type="place";
    row.review.kind="place";
    row.candidate.fields={original_place_value:"Harstad",entity_type:"actor"};
    mount([row]);
    vi.mocked(saveImportReview).mockResolvedValue({...row,committed_revision:2,review:{...row.review,revision:2}});
    await userEvent.click(await screen.findByRole("button",{name:"Sted"}));
    const button=await screen.findByText("Utelat teststed");
    const calls=vi.mocked(getImportReviewQueue).mock.calls.length;
    fireEvent.click(button);
    await waitFor(()=>expect(vi.mocked(getImportReviewQueue).mock.calls.length).toBeGreaterThan(calls));
  });
  it("filters by office without saving or changing the job context",async()=>{
    mount([detail(0)],emptyReviewPosition(),{version:2,groups:[
      {filter:"GEO_3",name:"Nord",count:1,reasons:["Nordland","Troms"]},
      {filter:"GEO_UNKNOWN",name:"Uavklart",count:2,reasons:["Kontroller sted"]},
    ]});
    await userEvent.click(await screen.findByText("Stedsforslag per Musikkontor"));
    expect(screen.getByText("Jobbkontor · Syntetisk kontor")).toBeVisible();
    expect(screen.getByText("Nordland, Troms")).toBeVisible();
    await userEvent.selectOptions(screen.getByRole("combobox",{name:"Filter"}),"GEO_3");
    await waitFor(()=>expect(getImportReviewQueue).toHaveBeenLastCalledWith(2,13,expect.objectContaining({filter:"GEO_3"}),expect.anything()));
    expect(saveImportReview).not.toHaveBeenCalled();
  });
  it("leaves browser navigation alone when a narrow window hides the review",async()=>{
    mount([detail(0)]);
    await screen.findByRole("heading",{name:"Saga Lund"});
    const shell=screen.getByRole("region",{name:"Gjennomgang"});
    const parent=shell.parentElement!;
    const calls=vi.mocked(getImportReviewQueue).mock.calls.length;
    parent.hidden=true;
    for(const key of ["ArrowLeft","ArrowRight"]) {
      expect(fireEvent.keyDown(document.body,{key,altKey:true})).toBe(true);
    }
    expect(getImportReviewQueue).toHaveBeenCalledTimes(calls);
    parent.hidden=false;
    await act(async()=>{expect(fireEvent.keyDown(document.body,{key:"ArrowRight",altKey:true})).toBe(false);});
  });
  it("points namesakes to the existing identity choice without choosing a profile",async()=>{
    const row=detail(0);
    row.review.problems=[problem({id:"namesake",code:"SAME_SOURCE_NAME",section:"identity",field:null,dependency:null})];
    mount([row]);
    const list=await screen.findByRole("list",{name:"Nødvendige valg"});
    await userEvent.click(within(list).getByRole("button",{name:"Samme navn i filen · velg profil"}));
    expect(await screen.findByRole("button",{name:"Dette er en annen person"})).toHaveAttribute("aria-pressed","false");
    expect(saveImportReview).not.toHaveBeenCalled();
  });
  it("shows the saved effective name, planned action and server problems before details",async()=>{
    const row=detail(0);
    row.review.decisions={identity:{mode:"CREATE"},fields:{full_name:{mode:"VALUE",value:"Saga Nytt navn"}}};
    row.review.problems=[problem({id:"name",code:"NAME_REQUIRES_REVIEW",section:"identity",field:"full_name",dependency:null})];
    mount([row]);
    const panel=screen.getByRole("article",{name:"Aktiv kandidat"});
    expect(await within(panel).findByRole("heading",{name:"Saga Nytt navn"})).toBeVisible();
    const header=panel.querySelector(".import-review-profile")!;
    expect(within(header as HTMLElement).getByText("Planlagt handling")).toBeVisible();
    expect(within(header as HTMLElement).getByText("Opprett ny person")).toBeVisible();
    expect(within(header as HTMLElement).getByText("1 valg gjenstår")).toBeVisible();
    expect(screen.getByText("Syntetisk importjobb")).toBeVisible();
    expect(screen.getAllByText("1 valg gjenstår")).toHaveLength(1);
    expect(within(screen.getByRole("region",{name:"Importfil"})).getByText("Personer, rad 2")).toBeVisible();
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it("keeps proposals separate from decisions and saves the exact observed source command",async()=>{
    const user=userEvent.setup();
    const row=detail(1);
    row.sources=[{id:41,provider:"OFFICIAL",url:"https://synthetic.example.invalid",fields:{description:"Et syntetisk kildeforslag"}}];
    row.crm_field_stamps={description:"observed-description"};
    const receipt:ImportReviewReceipt={...row,committed_revision:2,
      review:{...row.review,revision:2,decisions:{fields:{description:{mode:"VALUE",source_id:41,value:"Et syntetisk kildeforslag"}}}}};
    vi.mocked(saveImportReview).mockResolvedValue(receipt);
    mount([row]);
    const source=await screen.findByRole("region",{name:"Offisiell nettside"});
    expect(within(source).getByText("Kildeforslag · Beskrivelse")).toBeVisible();
    await user.click(within(source).getByRole("button",{name:"Bruk forslag til Beskrivelse"}));
    expect(saveImportReview).toHaveBeenCalledWith(2,13,1,{
      revision:4,expected_revision:1,operation_id:expect.any(String),
      command:{type:"SOURCE",source_id:41,field:"description",expected_stamp:"observed-description"},
    });
    expect(await within(source).findByText("Valgt i gjennomgangen · Beskrivelse")).toBeVisible();
    expect(within(source).queryByText(/Godkjent reviewvalg/)).not.toBeInTheDocument();
    expect(saveImportReview).toHaveBeenCalledTimes(1);
  });

  it("approves a dependency and returns to the original candidate with queue, sections, scroll and focus preserved",async()=>{
    const user=userEvent.setup();
    const origin=detail(0), dependency=detail(1);
    origin.review.problems=[problem()];
    const position=emptyReviewPosition();
    position.query="Saga";position.filter="NEEDS_CHOICE";
    position.candidates[0]={sections:["relationships"],scroll:180};
    mount([origin,dependency],position);
    await screen.findByRole("heading",{name:"Saga Lund"});
    const body=screen.getByRole("article",{name:"Aktiv kandidat"}).querySelector(".import-review-candidate")!;
    fireEvent.scroll(body,{target:{scrollTop:180}});
    await user.click(screen.getByRole("button",{name:"Åpne tilknyttet kandidat"}));
    await screen.findByRole("heading",{name:"Tilknyttet aktør"});
    expect(screen.getByText("Avklaring for Saga Lund")).toBeVisible();
    expect(screen.getByRole("button",{name:"Tilbake til Saga Lund"})).toBeEnabled();
    vi.mocked(saveImportReview).mockResolvedValue({...dependency,committed_revision:2,review:{...dependency.review,revision:2,status:"APPROVED"}});
    await user.click(screen.getByRole("button",{name:"Godkjenn og tilbake"}));
    await screen.findByRole("heading",{name:"Saga Lund"});
    expect(screen.queryByText("Avklaring for Saga Lund")).not.toBeInTheDocument();
    expect(screen.getByRole("searchbox",{name:"Søk oppføring"})).toHaveValue("Saga");
    expect(screen.getByRole("combobox",{name:"Filter"})).toHaveValue("NEEDS_CHOICE");
    expect(screen.getByRole("button",{name:"Aktør- og personkobling"})).toHaveAttribute("aria-expanded","true");
    expect(body.scrollTop).toBe(180);
    expect(screen.getByRole("button",{name:"Åpne tilknyttet kandidat"})).toHaveFocus();
    expect(getImportReviewQueue).toHaveBeenLastCalledWith(2,13,expect.objectContaining({q:"Saga",filter:"NEEDS_CHOICE",anchor:0,direction:undefined}),undefined);
    expect(saveImportReview).toHaveBeenCalledTimes(1);
    expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toEqual({type:"APPROVE"});
  });

  it("keeps the dependency return available when opening the original candidate fails",async()=>{
    const user=userEvent.setup(), origin=detail(0), dependency=detail(1);
    origin.review.problems=[problem()];
    const position=emptyReviewPosition();position.candidates[0]={sections:["relationships"],scroll:0};
    mount([origin,dependency],position);
    await user.click(await screen.findByRole("button",{name:"Åpne tilknyttet kandidat"}));
    await screen.findByRole("heading",{name:"Tilknyttet aktør"});
    vi.mocked(getImportReviewDetail).mockRejectedValueOnce(new Error("Lost detail response"));
    await user.click(screen.getByRole("button",{name:"Tilbake til Saga Lund"}));
    expect(await screen.findByRole("alert")).toHaveTextContent("Kandidaten kunne ikke åpnes");
    expect(screen.getByRole("button",{name:"Tilbake til Saga Lund"})).toBeEnabled();
    expect(screen.getByRole("heading",{name:"Tilknyttet aktør"})).toBeVisible();
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it("opens and focuses the specific contact problem without approving anything",async()=>{
    const user=userEvent.setup(), row=detail(0);
    row.review.problems=[problem({id:"phone-first",code:"PHONE_COUNTRY_REQUIRED",section:"contacts",field:"phone_country",dependency:null,contact_source_id:"first"}),
      problem({id:"phone-second",code:"PHONE_COUNTRY_REQUIRED",section:"contacts",field:"phone_country",dependency:null,contact_source_id:"second"})];
    mount([row]);
    await screen.findByRole("heading",{name:"Saga Lund"});
    const warnings=document.querySelector(".import-review-warnings")!;
    await user.click(screen.getByText("Vis alle nødvendige valg"));
    await user.click(within(warnings as HTMLElement).getAllByRole("button",{name:"Velg telefonland"})[1]);
    await waitFor(()=>expect(screen.getByRole("textbox",{name:"Andre telefonland"})).toHaveFocus());
    expect(screen.getByRole("button",{name:"Kontaktopplysninger"})).toHaveAttribute("aria-expanded","true");
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it("opens the primary contact conflict on the person without requiring a public section",async()=>{
    const row=detail(0);
    row.review.problems=[problem({code:"CONTACT_PRIMARY_CONFLICT",field:"contact_primary",
      section:"contacts",contact_source_id:"first",dependency:null})];
    mount([row]);
    await userEvent.click(await screen.findByText("Vis alle nødvendige valg"));
    const list=await screen.findByRole("list",{name:"Nødvendige valg"});
    await userEvent.click(within(list).getByRole("button"));
    await waitFor(()=>expect(screen.getByRole("checkbox",{name:"Primær intern kontakt"})).toHaveFocus());
    expect(saveImportReview).not.toHaveBeenCalled();
  });
  it("preserves remembered field focus when scrolling with focus on a section button",async()=>{
    const user=userEvent.setup(), position=emptyReviewPosition();
    position.candidates[0]={sections:["identity"],scroll:0,field:"full_name"};
    mount([detail(0)],position);
    await waitFor(()=>expect(screen.getByRole("textbox",{name:"Navn"})).toHaveFocus());
    await user.click(screen.getByRole("button",{name:"Kategorier og tags"}));
    fireEvent.scroll(document.querySelector(".import-review-candidate")!,{target:{scrollTop:120}});
    expect(position.candidates[0]).toMatchObject({scroll:120,field:"full_name"});
    expect(saveImportReview).not.toHaveBeenCalled();
  });
});

it("shows transient site suggestions only on an explicit request and never saves them", async()=>{
  vi.mocked(searchImportSite).mockResolvedValue({status:"FOUND",domains:[{domain:"scene.example",name_in_title:false}]});
  mount([detail(1,{site_search:{name:"Tilknyttet aktør",status:"AVAILABLE"}})]);
  const toggle=await screen.findByRole("button",{name:"Kjerneopplysninger"});
  if(toggle.getAttribute("aria-expanded")!=="true") fireEvent.click(toggle);
  const button=screen.getByRole("button",{name:"Finn mulig nettside"});
  expect(button).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox",{name:/offentlige virksomhetsnavnet/}));
  expect(searchImportSite).not.toHaveBeenCalled();
  fireEvent.click(button);
  expect(await screen.findByText(/scene.example · Usikkert treff/)).toBeVisible();
  expect(searchImportSite).toHaveBeenCalledWith(2,13,4,1,"Tilknyttet aktør",1);
  expect(saveImportReview).not.toHaveBeenCalled();
  expect(screen.queryByRole("link",{name:/scene.example/})).toBeNull();
});

it("offers supported social links by field and leaves music links read-only",async()=>{
  const row=detail(1,{sources:[{id:16,provider:"OFFICIAL",url:"https://scene.example/",
    fields:{instagram_url:"https://www.instagram.com/testscene/"},
    music:["https://open.spotify.com/artist/synthetic"]}]});
  mount([row]);
  const toggle=await screen.findByRole("button",{name:"Sosiale lenker"});
  if(toggle.getAttribute("aria-expanded")!=="true")fireEvent.click(toggle);
  expect(screen.getByRole("textbox",{name:"Instagram"})).toHaveValue("");
  expect(screen.getByText(/eget felt for slike musikklenker/)).toBeVisible();
  expect(screen.queryByRole("button",{name:/Bruk forslag til Musikk/})).toBeNull();
  expect(saveImportReview).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Bruk forslag til Instagram"}));
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledWith(2,13,1,expect.objectContaining({
    command:expect.objectContaining({type:"SOURCE",source_id:16,field:"instagram_url"}),
  })));
});

function trialCard(overrides:Partial<NonNullable<ImportReviewDetail["link_preview"]>>={}){
  const person=detail(0,{proposed_identity:"CREATE",model_trial:true});
  const link=detail(2,{model_trial:true,link_preview:{
    actor_name:"Tilknyttet aktør",person_name:"Saga Lund",title:"Produsent",status:"ACTIVE",actor_published:false,
    publish_person:true,visible:false,problem:null,existing:false,preferred_keys:[],email_stamp:"current",public_contacts:[],
    channels:[
      {key:"email",type:"EMAIL",value:"work@example.org",selected:false,primary:true,preferred:false},
      {key:"phone",type:"PHONE",value:"+12025550101",selected:false,primary:true,preferred:false},
    ],...overrides,
  }});
  link.candidate.type=link.review.kind="link";
  link.candidate.fields={title:"Produsent"};
  const actor=detail(1,{model_trial:true,proposed_identity:"CREATE",
    card:{contacts:[{person,link,also_at:[]}],stamp:"first",image_revision:0}});
  actor.candidate.fields.is_published=link.link_preview!.actor_published;
  return {actor,link,preview:link.link_preview!};
}

it("opens the actor switch without writing and unlocks separate channels only on its saved receipt",async()=>{
  const {actor,preview}=trialCard();
  mount([actor]);
  fireEvent.click(await screen.findByText("Offentlig synlighet · Skjult"));
  expect(screen.getByRole("switch",{name:"Vis Saga Lund som kontaktperson hos Tilknyttet aktør"})).toBeChecked();
  expect(screen.getByText("Slik vil det se ut ved publisering")).toBeVisible();
  expect(screen.queryByRole("switch",{name:/Vis e-post|Vis telefon ·/})).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Gå til aktørens synlighet"}));
  const toggle=await screen.findByRole("switch",{name:"Vis Tilknyttet aktør offentlig"});
  await waitFor(()=>expect(toggle).toHaveFocus());
  expect(toggle).not.toBeChecked();
  expect(saveImportReview).not.toHaveBeenCalled();
  let reply!:(receipt:ImportReviewReceipt)=>void;
  vi.mocked(saveImportReview).mockImplementationOnce(()=>new Promise(ok=>{reply=ok;}));
  fireEvent.click(toggle);
  expect(screen.queryByRole("switch",{name:/Vis e-post|Vis telefon ·/})).toBeNull();
  preview.visible=preview.actor_published=true;
  await act(async()=>reply({...actor,committed_revision:2,
    review:{...actor.review,revision:2,decisions:{fields:{is_published:{mode:"VALUE",value:true}}}}}));
  expect(screen.getByText("Saga Lund · Produsent")).toBeVisible();
  for(const name of ["Vis e-post · work@example.org","Vis telefon · +12025550101"]){
    const channel=screen.getByRole("switch",{name});
    expect(channel).toBeEnabled();
    expect(channel).not.toBeChecked();
  }
  expect(saveImportReview).toHaveBeenCalledTimes(1);
  expect(getImportReviewDetail).toHaveBeenCalledTimes(1);
});

it.each([
  [{status:"INACTIVE"},"Tilknytningen er inaktiv."],
  [{publish_person:false},"Kontaktpersonen er skjult på aktørsiden."],
] as const)("explains a hidden person and permits removing a selected channel (%j)",async(overrides,reason)=>{
  const {actor,link,preview}=trialCard({actor_published:true,...overrides});
  preview.channels[0].selected=true;
  mount([actor]);
  fireEvent.click(await screen.findByText("Offentlig synlighet · Skjult"));
  expect(screen.getByText(reason)).toBeVisible();
  expect(screen.queryByRole("switch",{name:/Vis telefon ·/})).toBeNull();
  preview.channels[0].selected=false;
  link.review.revision=2;
  vi.mocked(saveImportReview).mockResolvedValueOnce({...link,committed_revision:2});
  fireEvent.click(screen.getByRole("switch",{name:"Vis e-post · work@example.org"}));
  await waitFor(()=>expect(screen.queryByRole("switch",{name:/Vis e-post/})).toBeNull());
  expect(saveImportReview).toHaveBeenCalledWith(2,13,2,expect.objectContaining({
    command:{type:"LINK_CHANNEL",key:"email",public:false},
  }));
});

it("keeps one preferred office email readable and removable without another open list",async()=>{
  const {actor,link,preview}=trialCard({preferred_keys:["email"]});
  mount([actor]);
  const summary=await screen.findByText("Velg e-post for Tilknyttet aktør · work@example.org");
  expect(summary.closest("details")).not.toHaveAttribute("open");
  fireEvent.click(summary);
  const check=screen.getByRole("checkbox",{name:"work@example.org"});
  expect(check).toBeChecked();
  preview.preferred_keys=[];
  link.review.revision=2;
  vi.mocked(saveImportReview).mockResolvedValueOnce({...link,committed_revision:2});
  fireEvent.click(check);
  expect(await screen.findByText("Velg e-post for Tilknyttet aktør")).toBeVisible();
  expect(check).not.toBeChecked();
  expect(saveImportReview).toHaveBeenCalledTimes(1);
  expect(saveImportReview).toHaveBeenCalledWith(2,13,2,expect.objectContaining({
    command:{type:"LINK_EMAIL",keys:[],expected_stamp:"current"},
  }));
});

it("dismisses only the omitted source publication on its own link",async()=>{
  const person=detail(0,{proposed_identity:"CREATE"});
  const edge=detail(2,{link_preview:{actor_name:"Tilknyttet aktør",person_name:"Saga Lund",title:"Produsent",
    status:"ACTIVE",actor_published:true,publish_person:true,visible:false,problem:"CONTACT_CHANNEL_UNAVAILABLE",existing:false,
    omitted_publications:[{key:"opaque",value:"demo@example.org"}],
    preferred_keys:[],email_stamp:"current",public_contacts:[],channels:[
      {key:"other",type:"PHONE",value:"+12025550101",selected:false,primary:true,preferred:false},
    ]}});
  edge.candidate.type=edge.review.kind="link";
  edge.candidate.contact_choices=[{contact_source_id:"C723",publish_contact:true}];
  edge.review.problems=[problem({code:"CONTACT_CHANNEL_UNAVAILABLE",field:"publish_contact",dependency:null})];
  const actor=detail(1,{proposed_identity:"CREATE",card:{contacts:[{person,link:edge,also_at:[]}],stamp:"card-v1",image_revision:0}});
  mount([actor]);
  const dismiss=await screen.findByRole("button",{name:"Se bort fra publiseringsvalget · demo@example.org"});
  expect(screen.queryByText(/C723|opaque/)).toBeNull();
  expect(screen.getByRole("switch",{name:"Vis telefon · +12025550101"})).not.toBeChecked();
  vi.mocked(saveImportReview).mockResolvedValueOnce({...edge,review:{...edge.review,revision:2},committed_revision:2});
  fireEvent.click(dismiss);
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledWith(2,13,2,expect.objectContaining({
    command:{type:"LINK_DISMISS",key:"opaque"},expected_revision:1,
  })));
});

it("sends one actor decision and shows the real private contact values", async()=>{
  const person=detail(0,{proposed_identity:"CREATE"});
  const edge=detail(2,{link_preview:{actor_name:"Tilknyttet aktør",person_name:"Saga Lund",title:"Produsent",
    status:"ACTIVE",actor_published:true,publish_person:true,visible:true,problem:null,existing:false,
    preferred_keys:[],email_stamp:"current",public_contacts:[],channels:[
      {key:"opaque",type:"EMAIL",value:"scene@example.org",selected:false,primary:true,preferred:false},
    ]}});
  edge.candidate.type=edge.review.kind="link";
  edge.candidate.fields={title:"Produsent"};
  const actor=detail(1,{proposed_identity:"CREATE",card:{contacts:[{person,link:edge,also_at:[]}],stamp:"card-v1",image_revision:0}});
  mount([actor]);
  fireEvent.click(await screen.findByText(/Offentlig synlighet · Synlig ved publisering/));
  expect(screen.getByRole("switch",{name:"Vis e-post · scene@example.org"})).not.toBeChecked();
  expect(screen.queryByText(/Offentlig kanal|opaque/)).toBeNull();
  vi.mocked(saveImportReview).mockResolvedValueOnce({...actor,review:{...actor.review,revision:2,status:"APPROVED"},committed_revision:2});
  fireEvent.click(screen.getByRole("button",{name:"Godkjenn og gå videre"}));
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
  expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toEqual({type:"CARD",action:"APPROVE",stamp:"card-v1",image_revision:0});
});

it("retains the documented business source after transient choices have expired",async()=>{
  const row=detail(1);
  row.review.decisions.fields={description:{mode:"VALUE",value:"Kulturhus",model_id:4,model_url:"https://scene.example/om"}};
  mount([row]);
  const section=await screen.findByRole("button",{name:"Kjerneopplysninger"});
  if(section.getAttribute("aria-expanded")!=="true")fireEvent.click(section);
  expect(screen.getByRole("link",{name:"Se kilde"})).toHaveAttribute("href","https://scene.example/om");
  expect(screen.getByRole("textbox",{name:"Beskrivelse"})).toHaveValue("Kulturhus");
  expect(saveImportReview).not.toHaveBeenCalled();
});

describe("Del B · ferdige feltforslag",()=>{
  const url="https://scene.example/om";
  const offer=(value:string|string[])=>({value,url,urls:[url],provider:"MODEL" as const});
  const sample=()=>detail(1,{proposed_identity:"CREATE",card:{stamp:"card-v1",image_revision:0,contacts:[],
    research:{model_id:"gpt-6.2-sol",stamp:"result-v1",expires_at:new Date(Date.now()+60000).toISOString(),
      fields:{website:offer("https://scene.example/"),description:{...offer("Festival"),urls:[url,url+"/historie"]},
        email:{...offer("post@scene.example"),provider:"OFFICIAL"},category:offer("musikk"),
        subcategory:offer("Konsertarrangører"),editorial_tags:offer(["jazz","festival"])},
      abstentions:{org_number:"Flere mulige arrangører",phone:"Fant ikke et sikkert fellesnummer"}}}});
  const submit=()=>fireEvent.click(screen.getByRole("button",{name:"Godkjenn og gå videre"}));

  const options=(...values:string[])=>{
    const entries=values.map(value=>({...offer(value),provider:"OFFICIAL" as const}));
    return {...entries[0],confirm:true,options:entries};
  };

  it.each([false,true])("C4 samler bare aktive redaksjonelle valg (%s)",async include=>{
    const row=sample();
    const study=row.card!.research!;
    study.fields={
      email:options("post@scene.example","info@scene.example"),
      phone:{...offer("+4722000000"),provider:"OFFICIAL"},
      facebook_url:{...offer("https://facebook.com/scene"),provider:"OFFICIAL"},
      instagram_url:{...offer("https://instagram.com/scene"),provider:"DIRECTORY",confirm:true},
      category:offer("musikk"),subcategory:options("Konsertarrangører","Musikere"),
      description:{...offer("Scenen arrangerer konserter gjennom året."),confirm:true,review:true},
    };
    mount([row]);
    expect(await screen.findByText("Sjekk formuleringen")).toBeVisible();
    expect(screen.getByRole("link",{name:"https://facebook.com/scene"})).toHaveAttribute("href","https://facebook.com/scene");
    expect(screen.getByRole("link",{name:"https://instagram.com/scene"})).toBeVisible();
    fireEvent.click(screen.getByRole("button",{name:"Kjerneopplysninger"}));
    const email=screen.getByRole("textbox",{name:"Offisiell e-post"});
    expect(email).toHaveValue("");
    expect(screen.getByRole("textbox",{name:"Telefon"})).toHaveValue("+4722000000");
    const description=screen.getByRole("textbox",{name:"Beskrivelse"});
    expect(description).toHaveValue("Scenen arrangerer konserter gjennom året.");
    fireEvent.focus(description);
    expect(screen.getByLabelText("Ta med forslag til Beskrivelse")).not.toBeChecked();
    if(include){
      fireEvent.click(screen.getAllByRole("button",{name:"Bruk e-post"})[1]);
      expect(email).toHaveValue("info@scene.example");
      fireEvent.click(screen.getByRole("button",{name:"Bruk profil"}));
      fireEvent.click(screen.getAllByRole("button",{name:"Bruk underkategori"})[1]);
      fireEvent.click(screen.getByLabelText("Ta med forslag til Beskrivelse"));
    }
    vi.mocked(saveImportReview).mockResolvedValueOnce({...row,review:{...row.review,revision:2,status:"APPROVED"},committed_revision:2});
    submit();
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
    expect(vi.mocked(saveImportReview).mock.calls[0][3].command.research).toEqual(include?
      {stamp:"result-v1",fields:["category","subcategory","email","phone","description","facebook_url","instagram_url"],
        confirmed:["description","email","instagram_url","subcategory"],picks:{email:1,subcategory:1}}:
      {stamp:"result-v1",fields:["category","phone","facebook_url"]});
  });

  it("C4 binder eget tekstutkast til valgt kilde under redigering og bevarer de andre valgene",async()=>{
    const row=sample();
    row.card!.research!.fields.email=options("post@scene.example","info@scene.example");
    const saved=structuredClone(row);
    saved.card!.research!.stamp="next";
    delete saved.card!.research!.fields.description;
    saved.review.revision=2;
    saved.review.decisions.fields={description:{mode:"VALUE",value:"Egen vurdering",model_source:"MODEL",model_urls:[url],model_edited:true}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    fireEvent.click(screen.getAllByRole("button",{name:"Bruk e-post"})[1]);
    const description=screen.getByRole("textbox",{name:"Beskrivelse"});
    fireEvent.change(description,{target:{value:"Egen"}});
    fireEvent.change(description,{target:{value:"Egen vurdering"}});
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
    expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({
      type:"FIELD",field:"description",mode:"VALUE",value:"Egen vurdering",research_edit:{stamp:"result-v1"}});
    expect(await screen.findByText(/Kilde til opprinnelig forslag/)).toBeVisible();
    expect(description).toHaveValue("Egen vurdering");
    expect(screen.getByRole("textbox",{name:"Offisiell e-post"})).toHaveValue("info@scene.example");
  });

  it("C4 velger ikke et nytt eller endret tilbud i en forsinket kvittering",async()=>{
    const row=sample();
    delete row.card!.research!.fields.description;
    row.card!.research!.fields.email=options("post@scene.example","info@scene.example");
    const saved=structuredClone(row);
    saved.card!.research!.stamp="next";
    saved.card!.research!.fields.description=offer("Nytt innhold om scenen.");
    saved.card!.research!.fields.email=options("info@scene.example","post@scene.example");
    saved.review.revision=2;
    saved.review.decisions.fields={website:{mode:"VALUE",value:"https://scene.example/hjem"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    fireEvent.click(screen.getAllByRole("button",{name:"Bruk e-post"})[1]);
    fireEvent.change(screen.getByRole("textbox",{name:"Nettside"}),{target:{value:"https://scene.example/hjem"}});
    expect(await screen.findByLabelText("Ta med forslag til Beskrivelse")).not.toBeChecked();
    expect(screen.getByRole("textbox",{name:"Offisiell e-post"})).toHaveValue("");
  });

  it("C4 krever et uttrykkelig fravalg før bytte av hovedkategori med valgt underkategori",async()=>{
    const row=sample();
    const study=row.card!.research!;
    study.fields.subcategory=options("Konsertarrangører","Musikere");
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kategorier og tags"}));
    const parent=screen.getByLabelText("Hovedkategori");
    const child=screen.getByLabelText("Underkategori");
    expect(child).toHaveValue("");
    fireEvent.click(screen.getAllByRole("button",{name:"Bruk underkategori"})[0]);
    expect(child).toHaveValue("Konsertarrangører");
    expect(parent).toBeDisabled();
    expect(screen.getByLabelText("Ta med forslag til Hovedkategori")).toBeDisabled();
    fireEvent.click(screen.getByLabelText("Ta med forslag til Underkategori"));
    expect(parent).toBeEnabled();
    expect(child).toHaveValue("");
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it("C4 utløp mens redaktøren skriver bevarer manuell tekst uten å hente gammelt forslag",async()=>{
    const row=sample();
    const saved=structuredClone(row);
    delete saved.card!.research;
    saved.review.revision=2;
    saved.review.decisions.fields={description:{mode:"VALUE",value:"Egen beskrivelse"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    const description=screen.getByRole("textbox",{name:"Beskrivelse"});
    fireEvent.change(description,{target:{value:"Egen beskrivelse"}});
    const clock=vi.spyOn(Date,"now").mockReturnValue(Date.now()+120000);
    try{
      fireEvent(window,new Event("pageshow"));
      await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
      expect(vi.mocked(saveImportReview).mock.calls[0][3]).toMatchObject({
        expected_revision:1,command:{type:"FIELD",field:"description",mode:"VALUE",value:"Egen beskrivelse"}});
      expect(vi.mocked(saveImportReview).mock.calls[0][3].command).not.toHaveProperty("research_edit");
      expect(description).toHaveValue("Egen beskrivelse");
    }finally{clock.mockRestore();}
  });

  it("C4 sender riktig kildeindeks for manuelt endret nummer og glemmer øvrige alternativer",async()=>{
    const row=sample();
    const study=row.card!.research!;
    study.fields.phone=options("+4722000000","+4722000001");
    study.fields.facebook_url=options("https://facebook.com/scene","https://facebook.com/scene2");
    const saved=structuredClone(row);
    delete saved.card!.research!.fields.phone;
    saved.review.revision=2;
    saved.review.decisions.fields={phone:{mode:"VALUE",value:"+4722000011",model_source:"OFFICIAL",model_urls:[url],model_edited:true}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    const phone=screen.getByRole("textbox",{name:"Telefon"});
    expect(phone).toHaveValue("");
    fireEvent.click(screen.getAllByRole("button",{name:"Bruk nummer"})[1]);
    fireEvent.click(screen.getAllByRole("button",{name:"Bruk profil"})[0]);
    expect(phone).toHaveValue("+4722000001");
    fireEvent.change(phone,{target:{value:"+4722000011"}});
    await waitFor(()=>expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({
      type:"FIELD",field:"phone",mode:"VALUE",value:"+4722000011",research_edit:{stamp:"result-v1",index:1}}));
    expect(screen.queryByRole("button",{name:"Bruk nummer"})).toBeNull();
    expect(screen.getByLabelText("Ta med forslag til Facebook")).toBeChecked();
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:3,review:{...saved.review,status:"APPROVED",revision:3}});
    submit();
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(2));
    expect(vi.mocked(saveImportReview).mock.calls[1][3].command.research).toMatchObject({
      confirmed:["facebook_url"],picks:{facebook_url:0}});
  });

  it("gjenåpner et eksplisitt fravalg etter nye forslag og utelater også skjult underkategori",async()=>{
    const row=sample();
    row.card!.discovery=true;
    const saved=structuredClone(row);
    saved.review.revision=2;
    saved.review.decisions.fields={category:{mode:"KEEP"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByLabelText("Ta med forslag til Hovedkategori"));
    await waitFor(()=>expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({
      type:"FIELD",mode:"KEEP",field:"category"}));
    cleanup();
    saved.card!.research!.stamp="after";
    saved.card!.research!.fields.instagram_url=offer("https://instagram.com/scene");
    mount([saved]);
    expect(await screen.findByLabelText("Ta med forslag til Hovedkategori")).not.toBeChecked();
    expect(screen.queryByLabelText("Ta med forslag til Underkategori")).toBeNull();
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,review:{...saved.review,revision:3,status:"APPROVED"},committed_revision:3});
    submit();
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(2));
    expect(vi.mocked(saveImportReview).mock.calls[1][3].command.research).toEqual({
      stamp:"after",fields:["email","website","description","instagram_url","editorial_tags"]});
  });

  it("viser alternativ med kilde uten å erstatte filen før et eksplisitt valg",async()=>{
    const row=sample();
    const study=row.card!.research!;
    row.candidate.fields.website="https://tidligere.example/";
    study.alternatives={website:study.fields.website};
    delete study.fields.website;
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    expect(screen.getByRole("textbox",{name:"Nettside"})).toHaveValue("https://tidligere.example/");
    expect(screen.getByRole("link",{name:"https://scene.example/"})).toHaveAttribute("href","https://scene.example/");
    expect(screen.queryByLabelText("Ta med forslag til Nettside")).toBeNull();
    vi.mocked(saveImportReview).mockResolvedValueOnce({...row,review:{...row.review,revision:2},committed_revision:2});
    fireEvent.click(screen.getByRole("button",{name:"Bruk nettside"}));
    await waitFor(()=>expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({
      type:"RESEARCH_ALTERNATIVE",field:"website",stamp:study.stamp}));
  });

  it.each(["https://facebook.com/scene","https://www.facebook.com/profile.php?id=123456789"].flatMap(value=>
    [false,true].map(include=>({value,include}))))("tar bare med katalogprofil etter Bruk profil ($value, $include)",async ({value,include})=>{
    const row=sample();
    row.card!.research!.fields.facebook_url={...offer(value),provider:"DIRECTORY",confirm:true};
    mount([row]);
    const choose=await screen.findByRole("button",{name:"Bruk profil"});
    expect(screen.getByRole("link",{name:value})).toHaveAttribute("href",value);
    expect(screen.getByText(/Kontroller at den tilhører/)).toBeVisible();
    if(include)fireEvent.click(choose);
    vi.mocked(saveImportReview).mockResolvedValueOnce({...row,review:{...row.review,revision:2,status:"APPROVED"},committed_revision:2});
    submit();
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
    const research=vi.mocked(saveImportReview).mock.calls[0][3].command.research as {fields:string[];confirmed?:string[]};
    expect(research.fields.includes("facebook_url")).toBe(include);
    expect(research.confirmed).toEqual(include?["facebook_url"]:undefined);
  });

  it("begrenser Facebook-ID til riktig felt og lar aldri ID erstatte kilde",async()=>{
    const row=sample();
    const id="https://facebook.com/profile.php?id=123456789";
    row.card!.research!.fields.facebook_url=options(id+"&ref=tracking",id+"&id=98765",
      id+"#side",id.replace("facebook.com","facebook.com.example"),id.replace("123456789","1234"));
    row.card!.research!.fields.instagram_url=options(id,id+"0");
    row.card!.research!.fields.youtube_url={...offer("https://youtube.com/@scene"),url:id,urls:[id],confirm:true};
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Sosiale lenker"}));
    expect(screen.queryByRole("button",{name:"Bruk profil"})).toBeNull();
    expect(screen.queryByRole("link",{name:id})).toBeNull();
    expect(screen.getByRole("textbox",{name:"Facebook"})).toHaveValue("");
  });

  it("viser utelatt forslag uten å gjeninnsette teksten, og lar redaktøren velge det igjen",async()=>{
    const row=sample();
    row.model_trial=true;
    const saved=structuredClone(row);
    saved.review.revision=2;
    saved.review.decisions.fields={email:{mode:"KEEP"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    const input=screen.getByRole("textbox",{name:"Offisiell e-post"});
    fireEvent.change(input,{target:{value:"x"}});
    fireEvent.change(input,{target:{value:""}});
    await waitFor(()=>expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({mode:"KEEP",field:"email"}));
    expect(input).toHaveValue("");
    const toggle=await screen.findByLabelText("Ta med forslag til Offisiell e-post");
    expect(toggle).not.toBeChecked();
    expect(screen.getAllByText("Kun i prøveutkastet")).toHaveLength(1);
    fireEvent.click(toggle);
    expect(input).toHaveValue("post@scene.example");
    expect(screen.getByLabelText("Ta med forslag til Beskrivelse")).toBeChecked();
  });

  it("bevarer eksisterende CRM-verdi og merker bare en reell endring av felles profil",async()=>{
    const row=detail(1);
    row.review.decisions.identity={mode:"EXISTING",target_id:7};
    row.crm_field_stamps={email:"stamp"};
    row.matches=[{id:7,stamp:"target",signals:[],conflicts:[],profile:{email:"crm@example.org"}}];
    const saved=structuredClone(row);
    saved.review.revision=2;
    saved.review.decisions.fields={email:{mode:"KEEP"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    const input=screen.getByRole("textbox",{name:"Offisiell e-post"});
    fireEvent.change(input,{target:{value:" "}});
    expect(await screen.findByText("Beholder e-post i CRM")).toBeVisible();
    expect(input).toHaveValue("crm@example.org");
    expect(screen.queryByText(/Ved fullføring endres også/)).toBeNull();
    const changed=structuredClone(saved);
    changed.review.revision=3;
    changed.review.decisions.fields={email:{mode:"VALUE",value:"ny@example.org"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...changed,committed_revision:3});
    fireEvent.change(input,{target:{value:"ny@example.org"}});
    expect(await screen.findByText(/Ved fullføring endres også/)).toBeVisible();
  });

  it("viser ikke adressefeil ved annen 400-feil",async()=>{
    vi.mocked(saveImportReview).mockRejectedValueOnce(new ApiError(400,"",{code:"IMPORT_FILE_UNAVAILABLE"}));
    mount([sample()]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    const email=screen.getByRole("textbox",{name:"Offisiell e-post"});
    fireEvent.change(email,{target:{value:"ok@scene.example"}});
    expect(await screen.findByText(/Importkilden er ikke tilgjengelig/)).toBeVisible();
    expect(email).not.toHaveAttribute("aria-invalid");
    expect(email).toHaveValue("ok@scene.example");
  });

  it("viser også sammenfoldede forslag med kilder og godkjenner bare inkluderte felt samlet",async()=>{
    const row=sample();
    mount([row]);
    expect(await screen.findByText(/Konsertarrangører/)).toBeVisible();
    expect(screen.getByText(/· Musikk$/)).toBeVisible();
    expect(screen.getByRole("link",{name:/Kilde 2/})).toHaveAttribute("href",url+"/historie");
    fireEvent.click(screen.getByRole("button",{name:"Identitet og matching"}));
    expect(screen.getByText("Flere mulige arrangører")).toBeVisible();
    fireEvent.click(screen.getByRole("button",{name:"Kjerneopplysninger"}));
    expect(screen.getByRole("textbox",{name:"Nettside"})).toHaveValue("https://scene.example/");
    expect(screen.getByRole("textbox",{name:"Offisiell e-post"})).toHaveValue("post@scene.example");
    expect(screen.getByText("Fant ikke et sikkert fellesnummer")).toBeVisible();
    const skipped=structuredClone(row);
    skipped.review.revision=2;
    skipped.review.decisions.fields={description:{mode:"KEEP"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...skipped,committed_revision:2});
    fireEvent.click(screen.getByLabelText("Ta med forslag til Beskrivelse"));
    expect(await screen.findByLabelText("Ta med forslag til Beskrivelse")).not.toBeChecked();
    expect(screen.getByRole("textbox",{name:"Beskrivelse"})).toHaveValue("");
    fireEvent.click(screen.getByRole("button",{name:"Kategorier og tags"}));
    expect(screen.getByLabelText("Underkategori")).toHaveValue("Konsertarrangører");
    fireEvent.click(screen.getByLabelText("Ta med forslag til Hovedkategori"));
    expect(screen.getByLabelText("Underkategori")).toBeDisabled();
    expect(screen.queryByLabelText("Ta med forslag til Underkategori")).toBeNull();
    expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({type:"FIELD",field:"description",mode:"KEEP"});
    vi.mocked(saveImportReview).mockResolvedValueOnce({...skipped,review:{...skipped.review,revision:3,status:"APPROVED"},committed_revision:3});
    submit();
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(2));
    expect(vi.mocked(saveImportReview).mock.calls[1][3].command).toEqual({
      type:"CARD",action:"APPROVE",stamp:"card-v1",image_revision:0,
      research:{stamp:"result-v1",fields:["email","website","editorial_tags"]},
    });
  });

  it("mellomlagrer fravalg i lukket seksjon og lar redaktøren ombestemme seg etter ny åpning",async()=>{
    const row=sample(),saved=structuredClone(row);
    saved.review.revision=2;
    saved.review.decisions.fields={email:{mode:"KEEP"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:2});
    const label="Ta med forslag til Offisiell e-post";
    mount([row]);
    fireEvent.click(await screen.findByLabelText(label));
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledOnce());
    expect(vi.mocked(saveImportReview).mock.calls[0][3].command).toMatchObject({type:"FIELD",field:"email",mode:"KEEP"});
    cleanup();
    mount([saved]);
    expect(await screen.findByLabelText(label)).not.toBeChecked();
    expect(screen.getByLabelText("Ta med forslag til Beskrivelse")).toBeChecked();
    fireEvent.click(screen.getByLabelText(label));
    expect(screen.getByLabelText(label)).toBeChecked();
  });

  it("viser ett spørsmål ved tvetydig identitet og foreslår ingen felt før avklaring",async()=>{
    const row=sample();
    row.proposed_identity=null;
    row.matches=[1,2].map(id=>({id,stamp:"m"+id,signals:["NAME"],conflicts:[],label:"Lydvik Eksempel"}));
    row.review.problems=[problem({code:"IDENTITY_REQUIRES_CHOICE",section:"identity",field:null,dependency:null})];
    mount([row]);
    expect(await screen.findByText("Hvilken virksomhet gjelder dette?")).toBeVisible();
    expect(screen.getByText("1 valg gjenstår")).toBeVisible();
    expect(screen.getByText("Aktør · 1 valg")).toBeVisible();
    expect(screen.queryByLabelText(/Ta med forslag/)).toBeNull();
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it("tar ikke med skjulte, ugyldige, ubekreftede eller allerede utfylte felt",async()=>{
    const row=sample(),fields=row.card!.research!.fields;
    row.candidate.fields.website="https://bevart.example/";
    fields.subcategory=offer("Produsent");
    fields.phone=offer("+4700000000");
    fields.youtube_url={...offer("https://youtube.com/@scene"),url:"javascript:void(0)",urls:["javascript:void(0)"]};
    fields.internal_tags=offer(["test"]);
    fields.is_published=offer("true");
    mount([row]);
    expect(await screen.findByLabelText("Ta med forslag til Hovedkategori")).toBeChecked();
    expect(screen.queryByLabelText("Ta med forslag til Underkategori")).toBeNull();
    fireEvent.click(screen.getByRole("button",{name:"Kjerneopplysninger"}));
    expect(screen.getByRole("textbox",{name:"Nettside"})).toHaveValue("https://bevart.example/");
    vi.mocked(saveImportReview).mockResolvedValueOnce({...row,review:{...row.review,revision:2,status:"APPROVED"},committed_revision:2});
    submit();
    await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
    expect(vi.mocked(saveImportReview).mock.calls[0][3].command.research).toEqual({
      stamp:"result-v1",fields:["category","email","description","editorial_tags"]});
  });

  it("sperrer bare feltet med konflikt og viser ikke samme dokumenterte verdi to ganger ved feltet",async()=>{
    const row=sample();
    row.review.problems=[problem({code:"SOURCE_CONFLICT",section:"core",field:"website",dependency:null})];
    row.sources=[{id:7,provider:"OFFICIAL",url,fields:{email:"post@scene.example"}}];
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    expect(screen.queryByLabelText("Ta med forslag til Nettside")).toBeNull();
    expect(screen.getByRole("textbox",{name:"Nettside"})).toHaveValue("");
    expect(screen.getByLabelText("Ta med forslag til Offisiell e-post")).toBeChecked();
    expect(screen.queryByRole("button",{name:"Bruk i Offisiell e-post"})).toBeNull();
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it("lar en gyldig foreslått hovedkategori løse en manuelt valgt underkategori",async()=>{
    const row=sample();
    row.review.problems=[problem({code:"INVALID_CATEGORY",section:"classification",field:"category",dependency:null})];
    row.review.decisions.fields={subcategory:{mode:"VALUE",value:"Musikere"}};
    mount([row]);
    expect(await screen.findByText("Ingen nødvendige valg gjenstår")).toBeVisible();
    fireEvent.click(screen.getByLabelText("Ta med forslag til Hovedkategori"));
    expect(screen.getByText("1 valg gjenstår")).toBeVisible();
    expect(screen.getByText("Aktør · 1 valg")).toBeVisible();
    expect(saveImportReview).not.toHaveBeenCalled();
  });

  it.each([true,false])("bevarer retting og fravalg ved mellomlagring, endrede kilder %s",async changed=>{
    const row=sample(),saved=structuredClone(row);
    const omitted=structuredClone(row);
    omitted.review.revision=2;
    omitted.review.decisions.fields={description:{mode:"KEEP"}};
    vi.mocked(saveImportReview).mockResolvedValueOnce({...omitted,committed_revision:2});
    mount([row]);
    fireEvent.click(await screen.findByLabelText("Ta med forslag til Beskrivelse"));
    fireEvent.click(screen.getByRole("button",{name:"Kjerneopplysninger"}));
    const website="https://scene.example/program";
    saved.card!.research!.stamp="result-v2";
    saved.card!.stamp="card-v2";
    delete saved.card!.research!.fields.website;
    if(changed)Object.assign(saved.card!.research!.fields.email,{url:url+"/kontakt",urls:[url+"/kontakt"]});
    saved.review.decisions.fields={description:{mode:"KEEP"},website:{mode:"VALUE",value:website}};
    saved.review.revision=3;
    vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,committed_revision:3});
    if(!changed)vi.mocked(saveImportReview).mockResolvedValueOnce({...saved,review:{...saved.review,revision:4,status:"APPROVED"},committed_revision:4});
    fireEvent.change(screen.getByRole("textbox",{name:"Nettside"}),{target:{value:website}});
    submit();
    if(changed){
      expect(await screen.findByText(/Kortet fikk nye opplysninger/)).toBeVisible();
      expect(screen.getByRole("textbox",{name:"Nettside"})).toHaveValue(website);
      expect(screen.getByLabelText("Ta med forslag til Beskrivelse")).not.toBeChecked();
      expect(saveImportReview).toHaveBeenCalledTimes(2);
    }else{
      await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(3));
      expect(vi.mocked(saveImportReview).mock.calls[2][3].command).toMatchObject({
        type:"CARD",stamp:"card-v2",research:{stamp:"result-v2",fields:["category","subcategory","email","editorial_tags"]}});
    }
  });

  it.each([2,15,30,60])("kontrollerer pakkefristen etter %i minutter med skjult fane",async minutes=>{
    const row=sample();
    const now=Date.now();
    row.card!.research!.expires_at=new Date(now+20*60000).toISOString();
    row.review.decisions.fields={description:{mode:"VALUE",value:"Lagret festivaltekst",
      model_source:"MODEL",model_urls:[url,url+"/historie"]}};
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    expect(screen.getByLabelText("Ta med forslag til Offisiell e-post")).toBeChecked();
    const clock=vi.spyOn(Date,"now").mockReturnValue(now+minutes*60000);
    try{
      fireEvent(window,new Event("pageshow"));
      expect(!!screen.queryByLabelText("Ta med forslag til Offisiell e-post")).toBe(minutes<20);
      expect(screen.getByRole("link",{name:/Kilde 2/})).toHaveAttribute("href",url+"/historie");
      expect(screen.getByRole("textbox",{name:"Beskrivelse"})).toHaveValue("Lagret festivaltekst");
      expect(saveImportReview).not.toHaveBeenCalled();
    }finally{clock.mockRestore();}
  });

  it("fjerner utløpte forslag og beholder flere kilder for allerede godkjent tekst",async()=>{
    const row=sample();
    row.card!.research!.expires_at=new Date(Date.now()-100).toISOString();
    row.review.decisions.fields={description:{mode:"VALUE",value:"Lagret festivaltekst",
      model_source:"MODEL",model_urls:[url,url+"/historie"]}};
    mount([row]);
    fireEvent.click(await screen.findByRole("button",{name:"Kjerneopplysninger"}));
    expect(screen.queryByLabelText(/Ta med forslag/)).toBeNull();
    expect(screen.getByRole("link",{name:/Kilde 2/})).toHaveAttribute("href",url+"/historie");
    expect(screen.getByRole("textbox",{name:"Beskrivelse"})).toHaveValue("Lagret festivaltekst");
    expect(saveImportReview).not.toHaveBeenCalled();
  });
});
