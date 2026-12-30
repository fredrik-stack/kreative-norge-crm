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

it("keeps all temporary discovery controls and hints secondary, without another confirmation",()=>{
  vi.mocked(api.searchImportSite).mockClear();
  const detail={...props.detail,card:{discovery:true,contacts:[],stamp:"c",image_revision:0},
    site_search:{...option,confirmed:true},enrichment_status:"NO_BASIS"};
  const offers={scope:"7/1/1",results:[],group:{OFFICIAL:{status:"FOUND",
    domains:[{domain:"hint.example",name_in_title:true}]}}};
  const view=render(<ImportSiteSearch {...props} detail={detail} offers={offers}/>);
  expect(screen.queryByText(/manglet/)).toBeNull();
  expect(screen.getByText("hint.example")).not.toBeVisible();
  expect(screen.getByText("Finn sosiale profiler")).not.toBeVisible();
  expect(screen.getByText("Søk etter kontaktside")).not.toBeVisible();
  fireEvent.click(screen.getByText("Flere søk"));
  expect(screen.queryByRole("checkbox")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByText("hint.example")).toBeVisible();
  expect(screen.getByRole("button",{name:"Finn sosiale profiler"})).toBeEnabled();
  expect(screen.getByRole("button",{name:"Søk etter kontaktside"})).toBeEnabled();
  view.rerender(<ImportSiteSearch {...props} detail={{...detail,review:{...detail.review,revision:2}}} offers={offers}/>);
  expect(screen.queryByText("hint.example")).toBeNull();
  expect(api.searchImportSite).not.toHaveBeenCalled();
});

it("never displays a manual raw result whose deadline elapsed during transport",async()=>{
  vi.useFakeTimers();
  try{
    let deliver!:(response:api.SiteResults)=>void;
    vi.mocked(api.searchImportSite).mockClear().mockReturnValue(new Promise(resolve=>{deliver=resolve;}));
    render(<ImportSiteSearch {...props} detail={{...props.detail,site_search:{...option,confirmed:true}}}/>);
    fireEvent.click(screen.getByRole("button",{name:"Finn sosiale profiler"}));
    act(()=>vi.advanceTimersByTime(120001));
    await act(async()=>deliver({status:"FOUND",domains:[{domain:"late.example",name_in_title:true}]}));
    expect(screen.queryByText(/late.example/)).toBeNull();
    expect(screen.getByText(/Søket er utløpt/)).toBeVisible();
    expect(api.searchImportSite).toHaveBeenCalledTimes(1);
  }finally{vi.useRealTimers();}
});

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
    expect(screen.getByText(/Kun til kontroll/)).toBeVisible();
    expect(screen.queryByText(/USD|igjen|Om søk og forbruk/)).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
    expect(change).not.toHaveBeenCalled();
    act(()=>vi.advanceTimersByTime(120001));
    expect(screen.queryByText(/instagram.com\/scene/)).toBeNull();
    expect(screen.queryByText(/domene/i)).toBeNull();
    expect(screen.getByText(/Søket er utløpt/)).toBeVisible();
    expect(screen.queryByRole("button",{name:"Finn sosiale profiler"})).toBeNull();
    expect(api.searchImportSite).toHaveBeenCalledTimes(1);
  } finally {vi.useRealTimers();}
});

it("has a separate fixed refinement and stops other searches when budget is used",async()=>{
  vi.mocked(api.searchImportSite).mockClear().mockResolvedValue({status:"EXHAUSTED",domains:[]});
  render(<ImportSiteSearch {...props} detail={{...props.detail,site_search:{...option,confirmed:true}}}/>);
  expect(screen.getByText("Søk etter kontaktside")).not.toBeVisible();
  fireEvent.click(screen.getByText("Flere søk"));
  expect(screen.getByText(/Ekstra nettsøk/)).toBeVisible();
  await act(async()=>fireEvent.click(screen.getByRole("button",{name:"Søk etter kontaktside"})));
  expect(api.searchImportSite).toHaveBeenCalledWith(2,13,4,1,option.name,1,"REFINED");
  expect(screen.getByText(/fylle ut feltene selv/)).toBeVisible();
  expect(screen.queryByRole("button")).toBeNull();
});

it("preserves a short-lived manual hint across an unrelated edit without renewing it after suspension",async()=>{
  vi.useFakeTimers();
  try{
    const detail={...props.detail,site_search:{...option,confirmed:true}};
    vi.mocked(api.searchImportSite).mockClear().mockResolvedValue({status:"FOUND",remaining:3,domains:[
      {domain:"instagram.com",url:"https://instagram.com/syntetisk-eksempel",name_in_title:true},
    ]});
    const view=render(<ImportSiteSearch {...props} detail={detail}/>);
    await act(async()=>fireEvent.click(screen.getByRole("button",{name:"Finn sosiale profiler"})));
    act(()=>vi.advanceTimersByTime(30_000));
    const revised={...detail,review:{...detail.review,revision:2},site_search:{...detail.site_search,
      purposes:{...option.purposes,SOCIAL:"USED"}}};
    view.rerender(<ImportSiteSearch {...props} detail={revised}/>);
    expect(screen.getByText(/syntetisk-eksempel/)).toBeVisible();
    vi.setSystemTime(Date.now()+90_001);
    fireEvent(document,new Event("visibilitychange"));
    expect(screen.queryByText(/syntetisk-eksempel/)).toBeNull();
    expect(screen.getByText(/Søket er utløpt/)).toBeVisible();
    expect(screen.queryByText(/domen/i)).toBeNull();
    expect(api.searchImportSite).toHaveBeenCalledTimes(1);
    view.unmount();
    render(<ImportSiteSearch {...props} detail={revised}/>);
    expect(screen.queryByText(/syntetisk-eksempel/)).toBeNull();
    expect(screen.queryByRole("button",{name:"Finn sosiale profiler"})).toBeNull();
    expect(api.searchImportSite).toHaveBeenCalledTimes(1);
  }finally{vi.useRealTimers();}
});

it("uses the latest group status for quota and removes already used controls",()=>{
  const detail={...props.detail,site_search:{...option,confirmed:true}};
  const offers={scope:"7/1/1",results:[],group:{SOCIAL:{status:"EMPTY",remaining:2}}};
  render(<ImportSiteSearch {...props} detail={detail} offers={offers}/>);
  expect(screen.queryByText("Finn sosiale profiler")).toBeNull();
  fireEvent.click(screen.getByText("Flere søk"));
  expect(screen.getByText(/Brave søker med/)).toBeVisible();
  expect(screen.getByRole("button",{name:"Søk etter kontaktside"})).toBeEnabled();
});

it("hides refinement if both contact fields are present",()=>{
  const candidate={...props.detail.candidate,fields:{...props.detail.candidate.fields,email:"a@example.org",phone:"+12025550123"}};
  render(<ImportSiteSearch {...props} detail={{...props.detail,candidate}}/>);
  expect(screen.queryByText("Flere søk")).toBeNull();
  expect(screen.queryByText("Søk etter kontaktside")).toBeNull();
});
