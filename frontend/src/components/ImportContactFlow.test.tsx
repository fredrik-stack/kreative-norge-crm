import {act, cleanup, fireEvent, render, screen, waitFor, within} from "@testing-library/react";
import {afterEach, beforeEach, expect, it, vi} from "vitest";
import {ApiError, getImportImageState, getImportReviewDetail, getImportReviewQueue, saveImportReview,
  type ImportReviewDetail, type ImportReviewQueue, type ImportReviewReceipt} from "../api";
import {emptyReviewPosition, ImportReviewWorkspace} from "./ImportReviewWorkspace";

vi.mock("../api",async original=>({...await original<typeof import("../api")>(),getImportReviewDetail:vi.fn(),
  getImportReviewQueue:vi.fn(),saveImportReview:vi.fn(),getImportImageState:vi.fn(),getPlaceContext:async()=>({enabled:false})}));

function row(ordinal:number,kind:"person"|"actor"|"link",name:string):ImportReviewDetail{
  return {
    analysis_id:8,analysis_revision:2,source_id:"test",label:name,
    candidate:{key:kind+ordinal,source_id:String(ordinal),type:kind,
      fields:kind==="person"?{full_name:name,phone_country:"NO"}:kind==="actor"?{name}:{title:"Leder"},
      contacts:[],conflicts:{},refs:[],problems:[]},
    review:{ordinal,kind,group:"READY",revision:1,status:"OPEN",decisions:{},problems:[]},
    crm_link:null,crm_field_stamps:{},matches:[],match_status:"NONE",proposed_identity:"CREATE",
    sources:[],existing_contacts:[],related_places:[],can_reuse_fields:[],
  };
}

function mount(){
  const actor=row(0,"actor","Prøvescenen");
  const contacts=["Eksempel Sør","Eksempel Nord"].map((name,i)=>({
    person:row(i+1,"person",name),link:row(i+3,"link","Lenke"),also_at:[],
  }));
  actor.card={stamp:"first",image_revision:0,contacts};
  vi.mocked(getImportReviewDetail).mockImplementation(async()=>structuredClone(actor));
  vi.mocked(getImportImageState).mockRejectedValue(new Error("No image"));
  vi.mocked(getImportReviewQueue).mockResolvedValue({analysis_id:8,analysis_revision:2,total:1,offset:0,
    next_offset:null,previous_offset:null,previous:null,next:null,anchor:0,anchor_in_filter:true,focus:0,
    reviewed:0,approved:0,candidate_groups:{READY:1,NEEDS_CHOICE:0,BLOCKED:0,SKIPPED:0},
    rows:[{...actor.review,label:actor.label,problem_count:0}]} satisfies ImportReviewQueue);
  render(<ImportReviewWorkspace tenantId={1} jobId={3} revision={2} office="Prøvekonto" jobName="Test"
    context={{enabled:true,countries:["NO"]}} register={vi.fn()} position={emptyReviewPosition()} onBack={vi.fn()}/>);
  return {actor,person:contacts[0].person};
}

beforeEach(()=>{
  vi.resetAllMocks();
  vi.stubGlobal("ResizeObserver",class {observe(){} disconnect(){}});
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});

it("keeps the correction on the right person during a slow contact save and approves the new card once",async()=>{
  const {actor,person}=mount();
  let release!:()=>void;
  const pause=new Promise<void>(ok=>{release=ok;});
  vi.mocked(saveImportReview).mockImplementation(async (_tenant,_job,ordinal,{command,expected_revision})=>{
    const current=ordinal===0?actor:person;
    if(command.type==="CONTACT"){
      if(expected_revision===1)await pause;
      current.review.decisions.contacts={[String(command.draft_key)]:{kind:"PHONE",mode:"USE",
        raw:String(command.value),country:"NO",source_id:null,contact_id:null}};
      actor.card!.stamp="stamp-"+(expected_revision+1);
    }
    current.review.revision=expected_revision+1;
    return {...structuredClone(current),committed_revision:expected_revision+1} as ImportReviewReceipt;
  });
  const section=within(await screen.findByRole("region",{name:"Eksempel Sør"}));
  const number=section.getByRole("textbox",{name:"Telefon"});
  number.focus();
  fireEvent.change(number,{target:{value:"41234567"}});
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
  expect(number).toBeEnabled();
  fireEvent.change(number,{target:{value:"41234568"}});
  await act(async()=>release());
  expect(number).toHaveValue("41234568");
  expect(number).toHaveFocus();
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(2));
  const [one,two]=vi.mocked(saveImportReview).mock.calls;
  expect(one[2]).toBe(1);
  expect(two[2]).toBe(1);
  expect(two[3].expected_revision).toBe(2);
  expect(one[3].command.draft_key).toBe(two[3].command.draft_key);
  expect(within(screen.getByRole("region",{name:"Eksempel Nord"})).getByRole("textbox",{name:"Telefon"})).toHaveValue("");
  const approve=screen.getByRole("button",{name:"Godkjenn og gå videre"});
  await waitFor(()=>expect(approve).toBeEnabled());
  fireEvent.click(approve);
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(3));
  expect(vi.mocked(saveImportReview).mock.calls[2][3].command).toMatchObject({type:"CARD",stamp:"stamp-3"});
});

it("focuses the failed field and releases navigation after undo",async()=>{
  mount();
  vi.mocked(saveImportReview).mockRejectedValueOnce(new ApiError(400,"",{code:"INVALID_REVIEW_COMMAND"}));
  const section=within(await screen.findByRole("region",{name:"Eksempel Nord"}));
  const email=section.getByRole("textbox",{name:"E-post"});
  fireEvent.change(email,{target:{value:"not valid"}});
  await waitFor(()=>expect(email).toHaveFocus());
  expect(email).toHaveValue("not valid");
  fireEvent.click(section.getByRole("button",{name:"Angre endringen"}));
  expect(section.getByRole("textbox",{name:"E-post"})).toHaveValue("");
  await waitFor(()=>expect(screen.getByRole("button",{name:"Ta senere"})).toBeEnabled());
  expect(saveImportReview).toHaveBeenCalledTimes(1);
});

it("never rebases another person's pending edit on a revision written by a different tab",async()=>{
  const {actor,person}=mount();
  const other=actor.card!.contacts[1].person;
  let release!:()=>void;
  const pause=new Promise<void>(ok=>{release=ok;});
  vi.mocked(saveImportReview).mockImplementationOnce(async()=>{
    await pause;
    person.review.revision=2;
    other.review.revision=2;
    actor.card!.stamp="changed";
    return {...structuredClone(person),committed_revision:2} as ImportReviewReceipt;
  });
  const a=within(await screen.findByRole("region",{name:"Eksempel Sør"}));
  const b=within(screen.getByRole("region",{name:"Eksempel Nord"}));
  fireEvent.change(a.getByRole("textbox",{name:"Telefon"}),{target:{value:"41234567"}});
  await waitFor(()=>expect(saveImportReview).toHaveBeenCalledTimes(1));
  fireEvent.change(b.getByRole("textbox",{name:"Telefon"}),{target:{value:"41234568"}});
  fireEvent.click(screen.getByRole("button",{name:"Godkjenn og gå videre"}));
  await act(async()=>release());
  expect(await screen.findByText(/annen fane har endret/)).toBeVisible();
  expect(screen.getByRole("button",{name:"Bruk mitt utkast på ny revisjon"})).toBeEnabled();
  expect(b.getByRole("textbox",{name:"Telefon"})).toHaveValue("41234568");
  fireEvent.change(b.getByRole("textbox",{name:"Telefon"}),{target:{value:"41234569"}});
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,550));});
  expect(screen.getByRole("button",{name:"Bruk mitt utkast på ny revisjon"})).toBeEnabled();
  expect(b.getByRole("textbox",{name:"Telefon"})).toHaveValue("41234569");
  expect(saveImportReview).toHaveBeenCalledTimes(1);
  fireEvent.click(b.getByRole("button",{name:"Angre endringen"}));
  await waitFor(()=>expect(screen.getByRole("button",{name:"Ta senere"})).toBeEnabled());
  expect(saveImportReview).toHaveBeenCalledTimes(1);
});
