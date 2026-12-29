import {cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {ImportSearchWindow,SearchApproval} from "./ImportSearchWindow";
import {importSearchOffer,importSearchOverview,type ImportReviewDetail,type ImportReviewQueue} from "../api";

vi.mock("../api",()=>({importSearchOffer:vi.fn(),importSearchOverview:vi.fn()}));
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
