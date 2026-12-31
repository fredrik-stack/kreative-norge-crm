import {act,cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {ImportSearchWindow,SearchApproval} from "./ImportSearchWindow";
import {readImportModel,importSearchOffer,importSearchOverview,type ImportReviewDetail,type ImportReviewQueue,type SearchPurpose} from "../api";

vi.mock("../api",()=>({readImportModel:vi.fn(),importSearchOffer:vi.fn(),importSearchOverview:vi.fn()}));
afterEach(()=>{cleanup();vi.clearAllMocks();vi.useRealTimers();vi.restoreAllMocks();});

const plan:SearchPurpose[]=["IMAGE","REGISTRY","PAGE","OFFICIAL","SOCIAL"];
const openActor:Pick<ImportReviewDetail,"analysis_id"|"analysis_revision"|"proposed_identity"|"brreg_search"|"official_site"|"site_search">={
  analysis_id:23,analysis_revision:1,proposed_identity:"CREATE",
  brreg_search:{name:"Test",status:"AVAILABLE"},
  official_site:{website:"https://demo.example/",status:"AVAILABLE",automatic:true,sources:[],remaining:2},
  site_search:{name:"Test",status:"AVAILABLE",purposes:{SOCIAL:"AVAILABLE"}},
};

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
  const rows=[0,1,2].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true,search_pending:plan}));
  const props={tenant:2,job:7,disabled:false,change:vi.fn(),onImage:vi.fn(),
    detail:{...openActor,review:{...rows[0],decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail,
    queue:{rows} as ImportReviewQueue};
  vi.mocked(importSearchOffer).mockResolvedValue({status:"NOT_PLANNED"});
  const searchVisit={run:23};
  const mounted=render(<ImportSearchWindow {...props} searchVisit={searchVisit}/>);
  await waitFor(()=>expect(importSearchOffer).toHaveBeenCalledTimes(10));
  expect(new Set(vi.mocked(importSearchOffer).mock.calls.map(c=>c[3]))).toEqual(new Set([0,1]));
  mounted.unmount();
  render(<ImportSearchWindow {...props} searchVisit={searchVisit}/>);
  expect(screen.getByText("Fortsett søk")).toBeEnabled();
  expect(importSearchOffer).toHaveBeenCalledTimes(10);
});

it("keeps a paid response when moving to the prefetched card and drops abandoned starts",async()=>{
  const rows=[0,1].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true,search_pending:plan}));
  const card=(index:number,searchVisit:{run?:number})=><ImportSearchWindow tenant={2} job={7} disabled={false}
    change={vi.fn()} onImage={vi.fn()} searchVisit={searchVisit} queue={{rows} as ImportReviewQueue}
    detail={{...openActor,review:{...rows[index],decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail}/>;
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
  expect(screen.getByText("Fortsett søk")).toBeEnabled();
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
  expect(screen.getByText(/GPT-6.2 Sol/)).toHaveTextContent("godkjenning.");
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
  const row={ordinal:0,revision:2,status:"OPEN",model_approved:true,model_pending:true};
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
    const row={ordinal:0,revision:2,status:"OPEN",model_approved:true,model_pending:true};
    const props={tenant:2,job:7,disabled:false,change:vi.fn(),onImage:vi.fn(),
      detail:{analysis_id:23,analysis_revision:1,review:{...row,decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail,
      queue:{rows:[row]} as ImportReviewQueue};
    vi.mocked(importSearchOffer).mockResolvedValue({status:"PENDING"});
    vi.mocked(readImportModel).mockResolvedValue({status:"PENDING"});
    render(<ImportSearchWindow {...props} searchVisit={{run:23}}/>);
    await act(async()=>{await vi.advanceTimersByTimeAsync(45000);});
    vi.mocked(readImportModel).mockResolvedValue({status:"FOUND"});
    await act(async()=>{await vi.advanceTimersByTimeAsync(2000);});
    expect(screen.queryByText("Om søk og forbruk")).toBeNull();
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
  expect(screen.getByText(/GPT-6.3 Astra/)).toHaveTextContent(/Ingen nye modellkall.*Brave/);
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
  const rows=[0,1,2].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true,search_pending:plan}));
  let finish!:()=>void;
  vi.mocked(importSearchOffer).mockImplementation(async(_t,_j,_v,i,_r,purpose)=>{
    if(i===0&&purpose==="IMAGE")await new Promise<void>(resolve=>{finish=resolve});
    if(i===1)throw new Error("offline");
    return {status:"NOT_PLANNED"};
  });
  render(<ImportSearchWindow tenant={2} job={7} disabled={false} change={vi.fn()} onImage={vi.fn()}
    searchVisit={{run:23}} queue={{rows} as ImportReviewQueue}
    detail={{...openActor,review:{...rows[0],decisions:{}},proposed_identity:"CREATE"} as ImportReviewDetail}/>);
  await waitFor(()=>expect(finish).toBeDefined());
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
  finish();
  await waitFor(()=>expect(importSearchOffer).toHaveBeenCalledTimes(6));
  expect(vi.mocked(importSearchOffer).mock.calls.map(c=>[c[3],c[5]])).toEqual([
    [0,"IMAGE"],[1,"IMAGE"],[0,"REGISTRY"],[0,"PAGE"],[0,"OFFICIAL"],[0,"SOCIAL"]
  ]);
});

function groupProps(first:SearchPurpose[],second?:SearchPurpose[]){
  const rows=[first,...(second?[second]:[])].map((search_pending,ordinal)=>({
    ordinal,revision:0,status:"OPEN",match_status:"NONE",search_approved:true,search_pending,
  }));
  const actor=(ordinal=0)=>({...openActor,review:{...rows[ordinal],decisions:{}}} as ImportReviewDetail);
  return {actor,props:{tenant:2,job:7,disabled:false,change:vi.fn(),onImage:vi.fn(),onFields:vi.fn(),
    queue:{rows} as ImportReviewQueue,detail:actor()}};
}
const delay=async(ms:number)=>act(async()=>{await vi.advanceTimersByTimeAsync(ms);});

it("does not offer a continuation for spent searches, identity blocks or a manually confirmed website",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps([],[]);
  const view=render(<ImportSearchWindow {...props}/>);
  expect(screen.queryByRole("button")).toBeNull();
  const restricted=groupProps(["SOCIAL","PAGE"]).props;
  const changed={...restricted.detail,official_site:{...openActor.official_site!,automatic:false},
    site_search:{...openActor.site_search!,purposes:{SOCIAL:"USED"}}};
  view.rerender(<ImportSearchWindow {...restricted} detail={changed}/>);
  expect(screen.queryByRole("button")).toBeNull();
  view.rerender(<ImportSearchWindow {...restricted} detail={{...restricted.detail,proposed_identity:null}}/>);
  expect(screen.queryByRole("button")).toBeNull();
  await delay(300);
  expect(importSearchOffer).not.toHaveBeenCalled();
});

it.each([2,15,30,60])("expires temporary prefetch after %i minutes without losing independent official fields",async minutes=>{
  vi.useFakeTimers();
  const {actor,props}=groupProps([],["SOCIAL","PAGE"]);
  const source={id:1,provider:"OFFICIAL",url:"https://example.org/",fields:{description:"Scene"}};
  vi.mocked(importSearchOffer).mockImplementation(async(_t,_j,_v,_i,_r,purpose)=>
    purpose==="PAGE"?{status:"FOUND",sources:[source]}:
      {status:"FOUND",domains:[{domain:"instagram.com",url:"https://instagram.com/syntetisk-scene",name_in_title:true}]});
  const visit={run:23};
  const view=render(<ImportSearchWindow {...props} searchVisit={visit}/>);
  await delay(150);
  expect(importSearchOffer).toHaveBeenCalledTimes(2);
  expect(screen.queryByText(/syntetisk-scene/)).toBeNull();
  await delay(60_000);
  view.rerender(<ImportSearchWindow {...props} searchVisit={visit} detail={actor(1)}/>);
  expect(screen.getByText(/syntetisk-scene/)).toBeVisible();
  expect(screen.getByText(/Kun til kontroll/)).toBeVisible();
  await delay((minutes-1)*60_000);
  expect(screen.queryByText(/syntetisk-scene/)).toBeNull();
  expect(screen.getByRole("status")).toHaveTextContent("Søket er utløpt");
  expect(screen.getByRole("link")).toHaveAttribute("href",source.url);
  expect(props.onFields.mock.lastCall?.[0].results).toEqual([{status:"FOUND",sources:[source]}]);
  expect(screen.queryByRole("button",{name:/Fortsett|Pause/})).toBeNull();
  expect(importSearchOffer).toHaveBeenCalledTimes(2);
  expect(props.change).not.toHaveBeenCalled();
});

it("does not display a response that outlived the group deadline while in flight",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps(["SOCIAL"]);
  let deliver!:()=>void;
  vi.mocked(importSearchOffer).mockImplementation(async()=>{
    await new Promise<void>(resolve=>{deliver=resolve;});
    return {status:"FOUND",domains:[{domain:"oversittet.example",name_in_title:true}]};
  });
  render(<ImportSearchWindow {...props} searchVisit={{run:23}}/>);
  await delay(121_000);
  await act(async()=>deliver());
  expect(screen.queryByText(/oversittet.example/)).toBeNull();
  expect(screen.getByRole("status")).toHaveTextContent("Søket er utløpt");
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
});

it("pauses before dispatch and resumes only the next unspent purpose after a deliberate click",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps(["IMAGE","SOCIAL"]);
  let deliver!:()=>void;
  vi.mocked(importSearchOffer).mockImplementation(async(_t,_j,_v,_i,_r,purpose)=>{
    if(purpose==="IMAGE")await new Promise<void>(resolve=>{deliver=resolve;});
    return {status:"FOUND"};
  });
  render(<ImportSearchWindow {...props}/>);
  const start=()=>fireEvent.click(screen.getByRole("button",{name:"Fortsett søk"}));
  expect(screen.queryByText(/denne og neste aktør/)).toBeNull();
  start();
  expect(screen.getByText("Henter forslag …")).toBeVisible();
  fireEvent.click(screen.getByRole("button",{name:"Pause"}));
  await delay(300);
  expect(importSearchOffer).not.toHaveBeenCalled();
  start();
  await delay(300);
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
  const hidden=vi.spyOn(document,"hidden","get").mockReturnValue(true);
  fireEvent(document,new Event("visibilitychange"));
  await act(async()=>deliver());
  await delay(30*60_000);
  hidden.mockReturnValue(false);
  fireEvent(document,new Event("visibilitychange"));
  await delay(300);
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
  start();
  await delay(300);
  expect(vi.mocked(importSearchOffer).mock.calls.map(c=>c[5])).toEqual(["IMAGE","SOCIAL"]);
  expect(screen.queryByRole("button",{name:/Fortsett|Pause/})).toBeNull();
});

it("reads a previously paid model result without offering another paid operation",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps([]);
  const row={...props.queue.rows[0],model_approved:true,model_pending:false};
  vi.mocked(readImportModel).mockResolvedValue({status:"FOUND",selectable:true});
  render(<ImportSearchWindow {...props} queue={{...props.queue,rows:[row]}} searchVisit={{run:23}}/>);
  await delay(300);
  expect(readImportModel).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole("button")).toBeNull();
  expect(importSearchOffer).not.toHaveBeenCalled();
});

it("never forwards other response shapes from a temporary web result into selectable fields",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps(["SOCIAL"]);
  vi.mocked(importSearchOffer).mockResolvedValue({
    status:"FOUND",domains:[{domain:"hint.example",name_in_title:true}],
    sources:[{id:17,provider:"OFFICIAL",fields:{description:"skal ikke vises"},url:"https://demo.example/"}],
    hits:[{org_number:"123456785",unit_type:"enhet",name:"Skal ikke velges"}],
  });
  const view=render(<ImportSearchWindow {...props} searchVisit={{run:23}}/>);
  await delay(500);
  expect(screen.getByText(/hint.example/)).toBeVisible();
  expect(screen.queryByText(/skal ikke/i)).toBeNull();
  expect(screen.queryByRole("button",{name:/Bruk/})).toBeNull();
  const offers=props.onFields.mock.lastCall?.[0];
  expect(offers.results).toEqual([]);
  expect(offers.group.SOCIAL).not.toHaveProperty("sources");
  expect(offers.group.SOCIAL).not.toHaveProperty("hits");
  view.unmount();
  expect(props.onFields).toHaveBeenLastCalledWith({scope:"",results:[]});
  expect(props.change).not.toHaveBeenCalled();
});

it("keeps approved discovery web hints out of the main window and fields until they expire",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps(["OFFICIAL","SOCIAL"]);
  const detail={...props.detail,card:{discovery:true,contacts:[],stamp:"s",image_revision:0},
    site_search:{...openActor.site_search!,confirmed:true}};
  vi.mocked(importSearchOffer).mockResolvedValue({status:"FOUND",domains:[{domain:"hint.example",name_in_title:true}]});
  render(<ImportSearchWindow {...props} detail={detail} searchVisit={{run:23}}/>);
  await delay(500);
  const latest=()=>props.onFields.mock.lastCall?.[0];
  expect(latest().results).toEqual([]);
  expect(latest().group.OFFICIAL.domains[0].domain).toBe("hint.example");
  expect(screen.queryByText(/hint.example/)).toBeNull();
  await delay(120001);
  expect(latest().results).toEqual([]);
  expect(latest().group.SOCIAL).not.toHaveProperty("domains");
  expect(latest().group.OFFICIAL).not.toHaveProperty("domains");
  expect(screen.queryByText(/utløpt/)).toBeNull();
  expect(importSearchOffer).toHaveBeenCalledTimes(2);
});

it("serializes a resumed lookup behind the prior request without retrying it",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps(["IMAGE","SOCIAL"]);
  let finish!:()=>void;
  vi.mocked(importSearchOffer).mockImplementation(async(_t,_j,_v,_i,_r,purpose)=>{
    if(purpose==="IMAGE")await new Promise<void>(resolve=>{finish=resolve;});
    return {status:"NOT_PLANNED"};
  });
  render(<ImportSearchWindow {...props} searchVisit={{run:23}}/>);
  await delay(200);
  fireEvent.click(screen.getByRole("button",{name:"Pause"}));
  fireEvent.click(screen.getByRole("button",{name:"Fortsett søk"}));
  await delay(200);
  expect(importSearchOffer).toHaveBeenCalledTimes(1);
  await act(async()=>finish());
  expect(vi.mocked(importSearchOffer).mock.calls.map(c=>c[5])).toEqual(["IMAGE","SOCIAL"]);
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByText("Henter forslag …")).toBeNull();
});

it("only releases automatic research for this card and its next neighbour during an active visit",async()=>{
  vi.useFakeTimers();
  const rows=[0,1,2,3].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",
    model_approved:true,model_pending:true,automatic_research:true}));
  const onResearch=vi.fn();
  const props={tenant:2,job:77,disabled:false,change:vi.fn(),onImage:vi.fn(),onResearch,
    queue:{rows} as ImportReviewQueue};
  const card=(i:number)=>({...openActor,review:{...rows[i],decisions:{}}} as ImportReviewDetail);
  vi.mocked(importSearchOffer).mockResolvedValue({status:"PENDING"});
  vi.mocked(readImportModel).mockResolvedValue({status:"AVAILABLE"});
  const mounted=render(<ImportSearchWindow {...props} detail={card(0)} searchVisit={{run:23}}/>);
  const sent=()=>vi.mocked(importSearchOffer).mock.calls.map(c=>c[3]);
  await act(()=>vi.advanceTimersByTimeAsync(200));
  expect(sent()).toEqual([0,1]);
  expect(onResearch).toHaveBeenCalledWith("23/0/0");
  fireEvent.click(screen.getByRole("button",{name:"Pause"}));
  mounted.rerender(<ImportSearchWindow {...props} detail={card(1)}/>);
  await act(()=>vi.advanceTimersByTimeAsync(5000));
  expect(sent()).toEqual([0,1]);
  fireEvent.click(screen.getByRole("button",{name:"Fortsett søk"}));
  await act(()=>vi.advanceTimersByTimeAsync(200));
  expect(sent()).toEqual([0,1,2]);
  const refreshed=rows.map((r,i)=>i<3?{...r,model_pending:false,model_approved:false}:r);
  mounted.rerender(<ImportSearchWindow {...props} queue={{rows:refreshed} as ImportReviewQueue} detail={card(1)}/>);
  await delay(500);
  expect(sent()).toEqual([0,1,2]);
});

it("does not advance image prefetch on a save that refreshes the queue",async()=>{
  vi.useFakeTimers();
  const {props}=groupProps(["IMAGE"],["IMAGE"]);
  const rows=[...props.queue.rows,{...props.queue.rows[1],ordinal:2}];
  vi.mocked(importSearchOffer).mockResolvedValue({status:"FOUND"});
  const mount=render(<ImportSearchWindow {...props} queue={{...props.queue,rows}} searchVisit={{run:23}}/>);
  await delay(300);
  const refreshed=rows.map((r,i)=>i<2?{...r,search_pending:[]}:r);
  mount.rerender(<ImportSearchWindow {...props} queue={{...props.queue,rows:refreshed}}/>);
  await delay(500);
  expect(vi.mocked(importSearchOffer).mock.calls.map(c=>c[3])).toEqual([0,1]);
});

it("continues an armed visit on deliberate progression after a tab switch, never on visibility alone",async()=>{
  vi.useFakeTimers();
  const rows=[0,1,2,3].map(ordinal=>({ordinal,revision:0,status:"OPEN",match_status:"NONE",
    model_approved:true,model_pending:true,automatic_research:true}));
  const props={tenant:2,job:81,disabled:false,change:vi.fn(),onImage:vi.fn(),queue:{rows} as ImportReviewQueue};
  const card=(i:number)=>({...openActor,review:{...rows[i],decisions:{}}} as ImportReviewDetail);
  vi.mocked(importSearchOffer).mockResolvedValue({status:"PENDING"});
  vi.mocked(readImportModel).mockResolvedValue({status:"PENDING"});
  const mounted=render(<ImportSearchWindow {...props} detail={card(0)} searchVisit={{run:23}}/>);
  const sent=()=>vi.mocked(importSearchOffer).mock.calls.map(c=>c[3]);
  await delay(250);
  expect(sent()).toEqual([0,1]);
  const hidden=vi.spyOn(document,"hidden","get").mockReturnValue(true);
  fireEvent(document,new Event("visibilitychange"));
  hidden.mockReturnValue(false);
  fireEvent(document,new Event("visibilitychange"));
  await delay(5000);
  expect(sent()).toEqual([0,1]);
  mounted.rerender(<ImportSearchWindow {...props} detail={card(1)} progression={1}/>);
  await delay(300);
  expect(sent()).toEqual([0,1,2]);
  fireEvent.click(screen.getByRole("button",{name:"Pause"}));
  mounted.rerender(<ImportSearchWindow {...props} detail={card(2)} progression={2}/>);
  await delay(500);
  expect(sent()).toEqual([0,1,2]);
  mounted.unmount();
  render(<ImportSearchWindow {...props} detail={card(2)} progression={1}/>);
  await delay(500);
  expect(sent()).toEqual([0,1,2]);
});

it("binds automatic C3 follow-ups to one informed selection without Brave",async()=>{
  vi.mocked(importSearchOverview).mockResolvedValue({available:true,remaining:0,basis:"frozen",revision:1,
    brave_available:false,rows:[{name:"Prøvescenen AS",ordinal:0}],model:{model_id:"test",basis:"pin",
      ordinals:[0],tasks:[],remaining:1,warning:false,selectable:true,research:true,automatic:true,verified_context:true}});
  const onSelect=vi.fn();
  render(<SearchApproval tenant={1} job={2} revision={1} disabled={false} onSelect={onSelect}/>);
  expect(await screen.findByText(/Personer og enkeltpersonforetak er unntatt/)).toBeVisible();
  expect(screen.queryByLabelText(/Jeg bekrefter offentlige/)).toBeNull();
  fireEvent.click(screen.getByLabelText(/Jeg godkjenner automatisk/));
  expect(onSelect).toHaveBeenLastCalledWith({basis:"frozen",ordinals:[],
    model:{basis:"pin",ordinals:[0],verified_context:true}});
});
