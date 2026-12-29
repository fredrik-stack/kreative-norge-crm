import {cleanup,fireEvent,render,screen,waitFor} from "@testing-library/react";
import {afterEach,expect,it,vi} from "vitest";
import {enableWindow,ImportSearchWindow,SearchApproval} from "./ImportSearchWindow";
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
  enableWindow(2,7,23);
  const mounted=render(<ImportSearchWindow {...props}/>);
  await waitFor(()=>expect(importSearchOffer).toHaveBeenCalledTimes(10));
  expect(new Set(vi.mocked(importSearchOffer).mock.calls.map(c=>c[3]))).toEqual(new Set([0,1]));
  mounted.unmount();
  render(<ImportSearchWindow {...props}/>);
  expect(screen.getByText("Fortsett godkjente gruppeoppslag")).toBeEnabled();
  expect(importSearchOffer).toHaveBeenCalledTimes(10);
});
