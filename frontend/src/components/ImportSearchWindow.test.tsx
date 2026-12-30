import {act,cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {ImportSearchWindow,SearchApproval} from "./ImportSearchWindow";
import {readImportModel,importSearchOffer,importSearchOverview,type ImportReviewDetail,type ImportReviewQueue} from "../api";

vi.mock("../api",()=>({readImportModel:vi.fn(),importSearchOffer:vi.fn(),importSearchOverview:vi.fn()}));
afterEach(()=>{cleanup();vi.clearAllMocks();});

it("requires another confirmation after removing a name and never starts a provider in the overview",async()=>{
  vi.mocked(importSearchOverview).mockResolvedValue({available:true,remaining:10,basis:"frozen",revision:1,
    rows:[{name:"Scene",ordinal:0},{name:"Festival",ordinal:1}]});
  const onSelect=vi.fn();
  render(<SearchApproval tenant={1} job={2} revision={1} disabled={false} onSelect={onSelect}/>);
  const approve=await screen.findByLabelText(/Jeg bekrefter offentlige/);
  expect(approve).not.toBeChecked();
  fireEvent.click(approve);
  expect(onSelect).toHaveBeenLastCalledWith({basis:"frozen",ordinals:[0,1]});
  fireEvent.click(screen.getByLabelText("Scene"));
  expect(approve).not.toBeChecked();
  expect(onSelect).toHaveBeenLastCalledWith(undefined);
  fireEvent.click(approve);
  expect(onSelect).toHaveBeenLastCalledWith({basis:"frozen",ordinals:[1]});
  expect(importSearchOffer).not.toHaveBeenCalled();
});

it("only prepares the approved current and next card, never on a later visit",async()=>{
  const rows=[0,1,2].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true}));
  const props={tenant:2,job:7,disabled:false,change:vi.fn(),onImage:vi.fn(),
    detail:{analysis_id:23,analysis_revision:1,review:{...rows[0],decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail,
    queue:{rows} as ImportReviewQueue};
  vi.mocked(importSearchOffer).mockResolvedValue({status:"NOT_PLANNED"});
  const searchVisit={run:23};
  const mounted=render(<ImportSearchWindow {...props} searchVisit={searchVisit}/>);
  await waitFor(()=>expect(importSearchOffer).toHaveBeenCalledTimes(10));
  expect(new Set(vi.mocked(importSearchOffer).mock.calls.map(c=>c[3]))).toEqual(new Set([0,1]));
  mounted.unmount();
  render(<ImportSearchWindow {...props} searchVisit={searchVisit}/>);
  expect(screen.getByText("Fortsett godkjente gruppeoppslag")).toBeEnabled();
  expect(importSearchOffer).toHaveBeenCalledTimes(10);
});

it("keeps a paid response when moving to the prefetched card and drops abandoned starts",async()=>{
  const rows=[0,1].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true}));
  const card=(index:number,searchVisit:{run?:number})=><ImportSearchWindow tenant={2} job={7} disabled={false}
    change={vi.fn()} onImage={vi.fn()} searchVisit={searchVisit} queue={{rows} as ImportReviewQueue}
    detail={{analysis_id:23,analysis_revision:1,review:{...rows[index],decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail}/>;
  let deliver!:()=>void;
  vi.mocked(importSearchOffer).mockImplementation(async(_t,_j,_v,i,_r,purpose)=>{
    if(i===1&&purpose==="OFFICIAL"){
      await new Promise<void>(resolve=>{deliver=resolve});
      return {status:"FOUND",domains:[{domain:"scene.example",name_in_title:true}]};
    }
    return {status:"NOT_PLANNED"};
  });
  const abandoned={run:23};
  const reopened=render(card(0,{}));
  expect(screen.getByText("Fortsett godkjente gruppeoppslag")).toBeEnabled();
  reopened.unmount();
  const window=render(card(0,abandoned));
  await waitFor(()=>expect(deliver).toBeDefined());
  window.rerender(card(1,abandoned));
  deliver();
  expect(await screen.findByText(/scene.example/)).toBeVisible();
  expect(vi.mocked(importSearchOffer).mock.calls.filter(c=>c[3]===1&&c[5]==="OFFICIAL")).toHaveLength(1);
});

it("binds the model grant separately and excludes actors outside its approved scope",async()=>{
  vi.mocked(importSearchOverview).mockResolvedValue({available:true,remaining:8,basis:"web",revision:1,
    rows:[{name:"Scene",ordinal:0},{name:"Festival",ordinal:1}],
    model:{model_id:"gpt-6.2-sol",basis:"independent",ordinals:[1],remaining:1,tasks:["EXCERPT","IDENTITY"],selectable:true,warning:false}});
  const onSelect=vi.fn();
  render(<SearchApproval tenant={1} job={2} revision={1} disabled={false} onSelect={onSelect}/>);
  const model=await screen.findByLabelText(/Jeg godkjenner KI/);
  expect(screen.getByText(/GPT-6.2 Sol/)).toHaveTextContent("godkjenning. Delramme 2 USD. Samlet ramme 10 USD.");
  const web=screen.getByLabelText(/Jeg bekrefter offentlige/);
  fireEvent.click(model);
  const approval={basis:"independent",ordinals:[1]};
  expect(onSelect).toHaveBeenLastCalledWith({basis:"web",ordinals:[],model:approval});
  fireEvent.click(web);
  expect(onSelect).toHaveBeenLastCalledWith({basis:"web",ordinals:[0,1],model:approval});
  fireEvent.click(screen.getByLabelText("Festival"));
  expect(onSelect).toHaveBeenLastCalledWith(undefined);
  expect(model).toBeDisabled();
  expect(web).not.toBeChecked();
});

it("keeps isolated model results out of fields and reads without requesting another operation on reopen",async()=>{
  const row={ordinal:0,revision:2,status:"OPEN",model_approved:true};
  const props={tenant:2,job:7,disabled:false,change:vi.fn(),onImage:vi.fn(),onFields:vi.fn(),
    detail:{analysis_id:23,analysis_revision:1,review:{...row,decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail,
    queue:{rows:[row]} as ImportReviewQueue};
  const hit={status:"FOUND",sources:[{id:1,provider:"MODEL",url:"https://example.org/",fields:{description:"Scene"}}]};
  vi.mocked(importSearchOffer).mockResolvedValue({...hit,selectable:false});
  const searchVisit={run:23};
  const view=render(<ImportSearchWindow {...props} searchVisit={searchVisit}/>);
  await screen.findByText(/OpenAI · Treff/);
  expect(props.onFields).toHaveBeenLastCalledWith({scope:"23/0/2",results:[]});
  expect(importSearchOffer).toHaveBeenCalledWith(2,7,1,0,2,"MODEL");
  view.unmount();
  vi.mocked(readImportModel).mockResolvedValue({...hit,selectable:true});
  render(<ImportSearchWindow {...props} searchVisit={searchVisit}/>);
  await waitFor(()=>expect(props.onFields).toHaveBeenCalledWith({scope:"23/0/2",results:[{...hit,selectable:true}]}));
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
  expect(props.change).not.toHaveBeenCalled();
});

it("continues reading a slow model response without resending the paid request",async()=>{
  vi.useFakeTimers();
  try{
    const row={ordinal:0,revision:2,status:"OPEN",model_approved:true};
    const props={tenant:2,job:7,disabled:false,change:vi.fn(),onImage:vi.fn(),
      detail:{analysis_id:23,analysis_revision:1,review:{...row,decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail,
      queue:{rows:[row]} as ImportReviewQueue};
    vi.mocked(importSearchOffer).mockResolvedValue({status:"PENDING"});
    vi.mocked(readImportModel).mockResolvedValue({status:"PENDING"});
    render(<ImportSearchWindow {...props} searchVisit={{run:23}}/>);
    await act(async()=>{await vi.advanceTimersByTimeAsync(45000);});
    vi.mocked(readImportModel).mockResolvedValue({status:"FOUND"});
    await act(async()=>{await vi.advanceTimersByTimeAsync(2000);});
    expect(screen.getByText(/OpenAI · Treff/)).toBeVisible();
    expect(importSearchOffer).toHaveBeenCalledTimes(1);
  }finally{vi.useRealTimers();}
});

it("separates paid Brave consent from reuse of completed research and never starts a model",async()=>{
  vi.mocked(importSearchOverview).mockResolvedValue({available:true,remaining:8,basis:"web",revision:1,
    rows:[{name:"Scene",ordinal:0,place:"Tromsø"},{name:"Festival",ordinal:1}],
    model:{model_id:"gpt-6.3-astra",basis:"ready",ordinals:[0],remaining:1,tasks:["RESEARCH"],selectable:true,
      warning:false,research:true,max_usd:3,max_tools:8}});
  const onSelect=vi.fn();
  render(<SearchApproval tenant={1} job={2} revision={1} disabled={false} onSelect={onSelect}/>);
  const model=await screen.findByLabelText(/Jeg vil bruke ferdige KI/);
  expect(screen.getByText(/GPT-6.3 Astra/)).toHaveTextContent(/Ingen nye modellkall.*8 søkehandlinger.*3 USD.*25 USD/);
  const web=screen.getByLabelText(/Jeg bekrefter offentlige/);
  fireEvent.click(web);
  expect(onSelect).toHaveBeenLastCalledWith({basis:"web",ordinals:[0,1]});
  fireEvent.click(model);
  fireEvent.click(web);
  expect(onSelect).toHaveBeenLastCalledWith({basis:"web",ordinals:[],model:{basis:"ready",ordinals:[0]}});
  fireEvent.click(screen.getByLabelText(/Scene · Tromsø/));
  expect(model).not.toBeChecked();
  expect(model).toBeDisabled();
  expect(onSelect).toHaveBeenLastCalledWith(undefined);
  expect(importSearchOffer).not.toHaveBeenCalled();
  expect(readImportModel).not.toHaveBeenCalled();
});

it("queues the next approved image before optional sources without overlapping or retrying",async()=>{
  const rows=[0,1,2].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true}));
  let finish!:()=>void;
  vi.mocked(importSearchOffer).mockImplementation(async(_t,_j,_v,i,_r,purpose)=>{
    if(i===0&&purpose==="IMAGE")await new Promise<void>(resolve=>{finish=resolve});
    if(i===1)throw new Error("offline");
    return {status:"NOT_PLANNED"};
  });
  render(<ImportSearchWindow tenant={2} job={7} disabled={false} change={vi.fn()} onImage={vi.fn()}
    searchVisit={{run:23}} queue={{rows} as ImportReviewQueue}
    detail={{analysis_id:23,analysis_revision:1,review:{...rows[0],decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail}/>);
  await waitFor(()=>expect(finish).toBeDefined());
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
  finish();
  await waitFor(()=>expect(importSearchOffer).toHaveBeenCalledTimes(6));
  expect(vi.mocked(importSearchOffer).mock.calls.map(c=>[c[3],c[5]])).toEqual([
    [0,"IMAGE"],[1,"IMAGE"],[0,"REGISTRY"],[0,"PAGE"],[0,"OFFICIAL"],[0,"SOCIAL"]
  ]);
});
