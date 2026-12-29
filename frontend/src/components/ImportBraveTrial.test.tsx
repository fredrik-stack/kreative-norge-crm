import {act, fireEvent, render, screen} from "@testing-library/react";
import {expect, it, vi} from "vitest";
import {ImportSiteSearch} from "./ImportSiteSearch";
import * as api from "../api";

vi.mock("../api", async importOriginal=>({...await importOriginal<typeof import("../api")>(),
  searchImportSite:vi.fn()}));

const option={name:"Syntetisk scene",status:"USED",remaining:4,purposes:{SOCIAL:"AVAILABLE",REFINED:"AVAILABLE"}};
const props={tenant:2,job:13,disabled:false,detail:{
  analysis_id:7,analysis_revision:4,source_id:"draft",label:option.name,
  candidate:{key:"actor:a",source_id:"a",type:"actor",fields:{name:option.name},
    conflicts:{},contacts:[],refs:[{sheet:"AKTØRER",row:2}],problems:[]},
  review:{ordinal:1,kind:"actor",status:"OPEN",group:"READY",revision:1,problems:[],decisions:{}},
  proposed_identity:null,crm_field_stamps:{},crm_link:null,matches:[],existing_contacts:[],sources:[],related_places:[],
  site_search:option,can_reuse_fields:[],
} as api.ImportReviewDetail};

it("shows short-lived social hints after deliberate confirmation without changing the draft or repeating a call",async()=>{
  vi.useFakeTimers();
  try {
    vi.mocked(api.searchImportSite).mockClear().mockResolvedValue({status:"FOUND",remaining:3,domains:[
      {domain:"instagram.com",url:"https://instagram.com/scene",name_in_title:true},
    ]});
    const change=vi.fn();
    render(<ImportSiteSearch {...props} change={change}/>);
    expect(api.searchImportSite).not.toHaveBeenCalled();
    const social=screen.getByRole("button",{name:"Finn sosiale profiler"});
    expect(social).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox"));
    await act(async()=>fireEvent.click(social));
    expect(api.searchImportSite).toHaveBeenCalledWith(2,13,4,1,option.name,1,"SOCIAL");
    expect(screen.getByText(/instagram.com\/scene/)).toBeVisible();
    expect(screen.getByText(/3 igjen/)).toBeVisible();
    expect(screen.queryByRole("link")).toBeNull();
    expect(change).not.toHaveBeenCalled();
    act(()=>vi.advanceTimersByTime(120001));
    expect(screen.queryByText(/instagram.com\/scene/)).toBeNull();
    expect(screen.queryByRole("button",{name:"Finn sosiale profiler"})).toBeNull();
    expect(api.searchImportSite).toHaveBeenCalledTimes(1);
  } finally {vi.useRealTimers();}
});

it("has a separate fixed refinement and stops other searches when budget is used",async()=>{
  vi.mocked(api.searchImportSite).mockClear().mockResolvedValue({status:"EXHAUSTED",domains:[]});
  render(<ImportSiteSearch {...props} detail={{...props.detail,site_search:{...option,confirmed:true}}}/>);
  await act(async()=>fireEvent.click(screen.getByRole("button",{name:/offisiell kontakt/})));
  expect(api.searchImportSite).toHaveBeenCalledWith(2,13,4,1,option.name,1,"REFINED");
  expect(screen.getByText(/25 USD er brukt/)).toBeVisible();
  expect(screen.queryByRole("button")).toBeNull();
});
