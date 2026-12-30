import {act,cleanup,fireEvent,render,screen,waitFor,within} from "@testing-library/react";
import {afterEach,beforeEach,expect,it,vi} from "vitest";
import * as api from "../api";
import {emptyReviewPosition,ImportReviewWorkspace} from "./ImportReviewWorkspace";

vi.mock("../api", async original=>({...await original<typeof api>(),getImportReviewQueue:vi.fn(),
  getImportReviewDetail:vi.fn(),saveImportReview:vi.fn(),getImportImageState:vi.fn(),
  prepareImportImage:vi.fn(),approveImportImage:vi.fn(),renewImportImages:vi.fn(),
}));

function actor(ordinal:number):api.ImportReviewDetail {
  const label="Prøvescene "+ordinal;
  return {
    analysis_id:7,analysis_revision:4,source_id:label,label,
    candidate:{key:label,source_id:label,type:"actor",fields:{name:label},conflicts:{},contacts:[],
      refs:[{sheet:"Test",row:ordinal+1}],problems:[]},
    review:{ordinal,kind:"actor",status:"OPEN",group:"READY",revision:1,problems:[],decisions:{}},
    proposed_identity:"CREATE",crm_field_stamps:{},crm_link:null,matches:[],existing_contacts:[],sources:[],
    related_places:[],can_reuse_fields:[],card:{contacts:[],stamp:"card-"+ordinal,image_revision:0},
  };
}
const empty:api.ImportImageState={revision:0,image:null,prepared:null,candidates:[],network_available:true,
  rights_text:"Rettigheter bekreftet",keep_status:null,stale_image:false,image_error:null};
const crop:api.ImportPreparedImage={id:32,ordinal:1,status:"PREPARED",operation_id:"test",kind:"DIRECT_URL",rendition_set_id:6};
const saved:api.ImportApprovedImage={id:16,revision:1,status:"APPROVED",preparation:crop};
const square=api.importImagePreview(2,13,1,32,"square",{revision:4,organization_id:null});
const next=()=>screen.getByRole("button",{name:"Neste uten godkjenning"});
const approve=()=>screen.getByRole("button",{name:"Godkjenn og gå videre"});
const save=()=>screen.getByRole("button",{name:"Godkjenn bildevalget"});
const preview=()=>screen.findByRole("img",{name:"Privat godkjent aktørbilde"});
const mount=()=>render(<ImportReviewWorkspace tenantId={2} jobId={13} revision={4} office="Testkontor"
  context={{enabled:true,countries:["NO"]}} position={emptyReviewPosition()} register={vi.fn()} onBack={vi.fn()}/>);

let first:api.ImportReviewDetail;
let current:api.ImportImageState;
beforeEach(()=>{
  vi.resetAllMocks();
  vi.stubGlobal("ResizeObserver",class {observe(){} disconnect(){}});
  first=actor(1);
  current=empty;
  vi.mocked(api.getImportReviewDetail).mockImplementation(async(_t,_j,_r,i)=>i===1?structuredClone(first):actor(i));
  vi.mocked(api.getImportReviewQueue).mockImplementation(async(_t,_j,options)=>({
    analysis_id:7,analysis_revision:4,total:2,offset:0,next_offset:null,previous_offset:null,previous:null,next:null,
    anchor:1,anchor_in_filter:true,focus:options.direction==="next"?2:1,reviewed:0,approved:0,
    candidate_groups:{READY:2,NEEDS_CHOICE:0,BLOCKED:0,SKIPPED:0},
    rows:[first,actor(2)].map(row=>({...row.review,label:row.label,problem_count:0})),
  }));
  vi.mocked(api.getImportImageState).mockImplementation(async(_t,_j,i)=>i===1?current:empty);
  vi.mocked(api.prepareImportImage).mockResolvedValue(crop);
  vi.mocked(api.approveImportImage).mockImplementation(async(_t,_j,_i,command)=>{
    const image={...saved,operation_id:String(command.operation_id)};
    current={...empty,revision:1,image,prepared:crop};
    first.card!.image_revision=1;
    return image;
  });
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});

async function prepare(){
  fireEvent.click(await screen.findByRole("button",{name:"Velg aktørbilde"}));
  fireEvent.change(await screen.findByLabelText("Direkte bildelenke"),{target:{value:"https://example.test/test.jpg"}});
  fireEvent.change(screen.getByLabelText("Zoom"),{target:{value:"1.5"}});
  fireEvent.click(screen.getByText("Bearbeid bildelenke"));
  await screen.findByLabelText("Rettigheter bekreftet");
}
async function choose(){
  await prepare();
  fireEvent.click(screen.getByLabelText("Rettigheter bekreftet"));
  fireEvent.click(save());
}

it("keeps preparation, rights and pending approval on this card until the server replies",async()=>{
  let prepared!:(value:api.ImportPreparedImage)=>void;
  let approved!:(value:api.ImportApprovedImage)=>void;
  vi.mocked(api.prepareImportImage).mockReturnValueOnce(new Promise(resolve=>{prepared=resolve;}));
  vi.mocked(api.approveImportImage).mockReturnValueOnce(new Promise(resolve=>{approved=resolve;}));
  mount();
  const opening=prepare();
  await waitFor(()=>expect(api.prepareImportImage).toHaveBeenCalledOnce());
  expect(next()).toBeDisabled();
  expect(api.prepareImportImage).toHaveBeenCalledWith(2,13,1,expect.objectContaining({
    options:expect.objectContaining({zoom:1.5}),
  }),undefined);
  await act(async()=>prepared(crop));
  await opening;
  expect(next()).toBeDisabled();
  expect(approve()).toBeDisabled();
  expect(save()).toBeDisabled();
  expect(window.dispatchEvent(new Event("beforeunload",{cancelable:true}))).toBe(false);
  fireEvent.click(screen.getByLabelText("Rettigheter bekreftet"));
  fireEvent.click(save());
  expect(next()).toBeDisabled();
  expect(screen.getByText("Lagrer bilde …")).toBeVisible();
  expect(screen.queryByText("Bilde lagret")).toBeNull();
  await act(async()=>approved({...saved,operation_id:String(vi.mocked(api.approveImportImage).mock.calls[0][3].operation_id)}));
  expect(next()).toBeEnabled();
  expect(approve()).toBeEnabled();
  expect(screen.getByText("Bilde lagret")).toBeVisible();
  expect(await preview()).toHaveAttribute("src",square);
  expect(window.dispatchEvent(new Event("beforeunload",{cancelable:true}))).toBe(true);
});

it("does not let late header data replace the acknowledged square",async()=>{
  let late!:(state:api.ImportImageState)=>void;
  vi.mocked(api.getImportImageState).mockReturnValueOnce(new Promise(resolve=>{late=resolve;}));
  mount();
  await choose();
  expect(await preview()).toHaveAttribute("src",square);
  await act(async()=>late(empty));
  expect(screen.getByAltText("Privat godkjent aktørbilde")).toHaveAttribute("src",square);
});

it.each([false,true])("restores the right square on immediate return and reopen (group approved %s)",async grouped=>{
  const view=mount();
  await choose();
  await screen.findByText("Bilde lagret");
  if(grouped) {
    vi.mocked(api.saveImportReview).mockImplementationOnce(async()=>{
      first.review={...first.review,status:"APPROVED",revision:2};
      return {...first,committed_revision:2};
    });
    fireEvent.click(approve());
  } else fireEvent.click(next());
  await screen.findByRole("heading",{name:"Prøvescene 2"});
  if(grouped)expect(api.saveImportReview).toHaveBeenCalledWith(2,13,1,expect.objectContaining({
    command:expect.objectContaining({type:"CARD",action:"APPROVE",image_revision:1}),
  }));
  expect(screen.queryByAltText("Privat godkjent aktørbilde")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:/Prøvescene 1/}));
  expect(await preview()).toHaveAttribute("src",square);
  expect(screen.getByAltText("Privat forhåndsvisning · Kvadrat")).toHaveAttribute("src",square);
  view.unmount();
  current={...current,candidates:[],expires_in_ms:null,prepared:null,
    suggestions:{status:"EXPIRED",provider:"BRAVE",website:false,can_renew:true,remaining:2,exhausted:false}};
  mount();
  expect(await preview()).toHaveAttribute("src",square);
  fireEvent.click(screen.getByRole("button",{name:"Åpne bildevalg"}));
  expect(await screen.findByAltText("Privat forhåndsvisning · Kvadrat")).toHaveAttribute("src",square);
  expect(screen.getByText("Bilde lagret")).toBeVisible();
  expect(api.renewImportImages).not.toHaveBeenCalled();
  expect(api.approveImportImage).toHaveBeenCalledOnce();
});

it("reads back a missing approval response using the operation and crop, without repeating it",async()=>{
  vi.mocked(api.approveImportImage).mockImplementationOnce(async(_t,_j,_i,command)=>{
    current={...empty,revision:1,prepared:crop,image:{...saved,operation_id:String(command.operation_id)}};
    throw new Error("Lost reply");
  });
  mount();
  await choose();
  await screen.findByRole("alert");
  expect(next()).toBeDisabled();
  expect(screen.queryByText("Bilde lagret")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:"Hent lagret bildestatus"}));
  expect(await preview()).toHaveAttribute("src",square);
  expect(screen.getByText("Bilde lagret")).toBeVisible();
  expect(next()).toBeEnabled();
  expect(api.approveImportImage).toHaveBeenCalledOnce();
});

it("preserves the local crop after rejection and never transfers rights to a competing tab's crop",async()=>{
  vi.mocked(api.approveImportImage).mockRejectedValueOnce(new api.ApiError(409,"",{code:"STALE_REVISION"}));
  mount();
  await choose();
  expect(await screen.findByRole("alert")).toHaveTextContent(/Bildegrunnlaget er endret/);
  expect(screen.queryByText("Bilde lagret")).toBeNull();
  expect(next()).toBeDisabled();
  expect(save()).toBeDisabled();
  const foreign={...crop,id:72,operation_id:"other",rendition_set_id:55};
  current={...empty,revision:1,prepared:foreign,image:{...saved,preparation:foreign,operation_id:"another"}};
  fireEvent.click(screen.getByRole("button",{name:"Hent lagret bildestatus"}));
  await screen.findByText(/i en annen fane/);
  expect(await preview()).toHaveAttribute("src",api.importImagePreview(2,13,1,72,"square",{revision:4,organization_id:null}));
  expect(screen.getAllByAltText("Privat forhåndsvisning · Kvadrat").map(img=>img.getAttribute("src"))).toContain(square);
  expect(screen.getByLabelText("Rettigheter bekreftet")).not.toBeChecked();
  expect(save()).toBeDisabled();
  expect(next()).toBeDisabled();
  fireEvent.click(screen.getByRole("button",{name:"Forkast ulagret bildeendring"}));
  await screen.findByText("Bilde lagret");
  expect(next()).toBeEnabled();
  expect(api.approveImportImage).toHaveBeenCalledOnce();
});

it("shows a failed read as a retrieval problem and recovers the square with GET only",async()=>{
  first.card!.image_revision=1;
  current={...empty,image:saved,revision:1};
  vi.mocked(api.getImportImageState).mockRejectedValueOnce(new Error("Network"));
  mount();
  expect(await screen.findByRole("alert")).toHaveTextContent("Kunne ikke vise bildet");
  expect(screen.queryByText("Valgfritt bilde")).toBeNull();
  fireEvent.click(screen.getByText("Hent lagret bildestatus"));
  expect(await preview()).toHaveAttribute("src",square);
  expect(api.renewImportImages).not.toHaveBeenCalled();
  expect(api.approveImportImage).not.toHaveBeenCalled();
});

it("requires fresh consent in the other workspace even when both use the same processed crop",async()=>{
  current={...empty,prepared:crop};
  const left=within(mount().container),right=within(mount().container);
  for(const [tab,credit] of [[left,"Første"],[right,"Andre"]] as const){
    fireEvent.click(await tab.findByText("Velg aktørbilde"));
    fireEvent.change(await tab.findByLabelText("Kreditering"),{target:{value:credit}});
    fireEvent.click(tab.getByLabelText("Rettigheter bekreftet"));
  }
  fireEvent.click(left.getByText("Godkjenn bildevalget"));
  await left.findByText("Bilde lagret");
  vi.mocked(api.approveImportImage).mockRejectedValueOnce(new api.ApiError(409,"",{code:"STALE_REVISION"}));
  fireEvent.click(right.getByText("Godkjenn bildevalget"));
  fireEvent.click(await right.findByText("Hent lagret bildestatus"));
  await right.findByText(/i en annen fane/);
  expect(right.getByLabelText("Kreditering")).toHaveValue("Andre");
  expect(right.getByLabelText("Rettigheter bekreftet")).not.toBeChecked();
  expect(right.getByText("Godkjenn bildevalget")).toBeDisabled();
  expect(right.getByText("Neste uten godkjenning")).toBeDisabled();
  expect(left.getByText("Neste uten godkjenning")).toBeEnabled();
  expect(api.approveImportImage).toHaveBeenCalledTimes(2);
});
