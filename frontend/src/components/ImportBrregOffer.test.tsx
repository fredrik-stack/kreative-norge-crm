import {act, fireEvent, render, screen, within} from "@testing-library/react";
import {useState} from "react";
import userEvent from "@testing-library/user-event";
import {expect, it, vi} from "vitest";
import {ImportBrregOffer} from "./ImportBrregOffer";
import {ImportSiteSearch} from "./ImportSiteSearch";
import * as api from "../api";

vi.mock("../api", async importOriginal=>({...await importOriginal<typeof import("../api")>(),
  searchImportRegistry:vi.fn(),searchImportSite:vi.fn()}));

const option={name:"Syntetisk scene",status:"AVAILABLE"};
const props={tenant:2,job:13,disabled:false,detail:{
  analysis_id:7,analysis_revision:4,source_id:"draft",label:"Syntetisk scene",
  candidate:{key:"actor:a",source_id:"a",type:"actor",fields:{name:option.name},
    conflicts:{},contacts:[],refs:[{sheet:"AKTØRER",row:2}],problems:[]},
  review:{ordinal:1,kind:"actor",status:"OPEN",group:"READY",revision:1,problems:[],decisions:{}},
  proposed_identity:null,crm_field_stamps:{},crm_link:null,matches:[],existing_contacts:[],sources:[],related_places:[],
  site_search:option,brreg_search:option,can_reuse_fields:[],
} as api.ImportReviewDetail};

const registry:api.RegistryResults={status:"FOUND",hits:[
  {name:"Juridisk navn",org_number:"123456785",unit_type:"enhet",municipalities:"ALTA",website_url:"https://example.org/scene"},
  {name:"Annen enhet",org_number:"974760673",unit_type:"underenhet",municipalities:"TROMSØ"},
]};

const card={discovery:true,contacts:[],stamp:"c",image_revision:0};

it("shows the documented branch and its owner without a fresh lookup or a two-minute deadline",()=>{
  vi.useFakeTimers();
  try{
    vi.mocked(api.searchImportRegistry).mockClear();
    const onChange=vi.fn();
    const root="https://data.brreg.no/enhetsregisteret/api";
    const url=root+"/underenheter/812345678";
    const research:api.ImportResearch={stamp:"r",model_id:"test",fields:{},abstentions:{},
      expires_at:new Date(Date.now()+24*3600000).toISOString(),units:[
        {number:"812345678",name:"Syntetisk scene",kind:"underenhet",url,municipality:"TESTBY",
          parent_number:"912345678",parent_name:"Syntetisk eier"}]};
    const detail={...props.detail,card:{...card,research}};
    const view=render(<ImportBrregOffer {...props} detail={detail} onChange={onChange}/>);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.getByText("Underenhet · Syntetisk scene")).toBeVisible();
    expect(screen.getByText(/Juridisk eier · Syntetisk eier/)).toBeVisible();
    expect(screen.getByRole("link",{name:"912345678"})).toHaveAttribute("href",root+"/enheter/912345678");
    for(const elapsed of [5,30,55]){
      act(()=>vi.advanceTimersByTime(elapsed*60000));
      expect(screen.getByRole("link",{name:"812345678"})).toHaveAttribute("href",url);
    }
    view.unmount();
    render(<ImportBrregOffer {...props} detail={detail} onChange={onChange}/>);
    vi.setSystemTime(Date.parse(research.expires_at)+1);
    fireEvent(window,new Event("pageshow"));
    expect(screen.queryByText(/Underenhet/)).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
    expect(api.searchImportRegistry).not.toHaveBeenCalled();
    expect(onChange).not.toHaveBeenCalled();
  }finally{vi.useRealTimers();}
});

it("does not prompt for manual searches or self-entry when the frozen analysis lacked a website",()=>{
  const blank={...props.detail,site_search:null,brreg_search:null,enrichment_status:"NO_BASIS"};
  const view=render(<></>);
  for(const detail of [blank,{...props.detail,card},
    ...(["PENDING","UNAVAILABLE"] as const).map(research_status=>({...blank,enrichment_status:"PLANNED",card:{...card,research_status}}))]){
    view.rerender(<><ImportBrregOffer {...props} detail={detail} onChange={vi.fn()}/>
      <ImportSiteSearch {...props} detail={detail}/></>);
    expect(view.container).toBeEmptyDOMElement();
  }
});

it("distinguishes the written name from a registry hit and only changes one chosen field",async()=>{
  const change=vi.fn();
  vi.mocked(api.searchImportRegistry).mockClear().mockResolvedValue(registry);
  render(<ImportBrregOffer {...props} onChange={change}/>);
  const button=screen.getByRole("button",{name:"Søk på navn i BRREG"});
  expect(button).toBeDisabled();
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.click(button);
  expect(api.searchImportRegistry).toHaveBeenCalledTimes(1);
  expect(api.searchImportRegistry).toHaveBeenCalledWith(2,13,4,1,option.name,1);
  expect(await screen.findByText(/Flere treff/)).toBeVisible();
  const offer=screen.getByText(/Juridisk navn/).closest(".import-brreg-offer")! as HTMLElement;
  expect(offer).toHaveTextContent("123456785 · ALTA · Hovedenhet");
  await userEvent.click(within(offer).getByText("Bruk BRREG-data"));
  expect(offer).toHaveTextContent("Aktørnavn · Syntetisk scene → Juridisk navn");
  expect(change).not.toHaveBeenCalled();
  await userEvent.click(within(offer).getByRole("button",{name:/Organisasjonsnummer/}));
  expect(change).toHaveBeenCalledTimes(1);
  expect(change).toHaveBeenCalledWith(expect.objectContaining({type:"FIELD",field:"org_number",mode:"VALUE",value:"123456785"}));
});

it("binds exact registry offers to the original source and the displayed CRM field",async()=>{
  const detail:api.ImportReviewDetail={...props.detail,brreg_search:null,crm_field_stamps:{website:"old"},
    sources:[{id:72,provider:"BRREG",unit_type:"underenhet",municipality:"TESTBY",industry:"Musikk",
      url:"https://data.brreg.no/enhetsregisteret/api/underenheter/123456785",
      fields:{name:"Annet navn",org_number:"123456785",website:"https://example.org/scene",category:"musikk"}}]};
  const change=vi.fn();
  render(<ImportBrregOffer {...props} detail={detail} onChange={change}/>);
  expect(screen.getByText(/TESTBY · Underenhet/)).toBeVisible();
  expect(screen.getByRole("link",{name:"Åpne kilde"})).toHaveAttribute("href",detail.sources[0].url);
  await userEvent.click(screen.getByText("Bruk BRREG-data"));
  expect(screen.getByRole("button",{name:/Kategori/})).toHaveTextContent("musikk");
  await userEvent.click(screen.getByRole("button",{name:/Nettside/}));
  expect(change).toHaveBeenCalledTimes(1);
  expect(change).toHaveBeenCalledWith({type:"SOURCE",field:"website",source_id:72,expected_stamp:"old"});
});

it("shares a name check between sections only in the same candidate and analysis",async()=>{
  function Sections({detail,registry=false}:{detail:api.ImportReviewDetail;registry?:boolean}) {
    const confirmedPublicName=useState("");
    const shared={...props,detail,confirmedPublicName};
    return registry ? <ImportBrregOffer {...shared} onChange={vi.fn()}/> : <ImportSiteSearch {...shared}/>;
  }
  const detail=props.detail;
  const view=render(<Sections detail={detail} registry/>);
  await userEvent.click(screen.getByRole("checkbox"));
  view.rerender(<Sections detail={detail}/>);
  expect(screen.getByRole("checkbox")).toBeChecked();
  for (const other of [{...detail,analysis_id:18}, {...detail,review:{...detail.review,ordinal:2}},
    {...detail,site_search:{...option,name:"Nytt navn"}}]) {
    view.rerender(<Sections detail={other}/>);
    expect(screen.getByRole("checkbox")).not.toBeChecked();
    expect(screen.getByRole("button")).toBeDisabled();
  }
});

it("requires no new permission for the checked name, and rejects stale responses",async()=>{
  let complete!:(result:api.RegistryResults)=>void;
  vi.mocked(api.searchImportRegistry).mockClear().mockReturnValue(new Promise(resolve=>{complete=resolve;}));
  const detail={...props.detail,brreg_search:{...option,confirmed:true}};
  const change=vi.fn();
  const view=render(<ImportBrregOffer {...props} detail={detail} onChange={change}/>);
  expect(screen.queryByRole("checkbox")).toBeNull();
  fireEvent.click(screen.getByRole("button"));
  view.rerender(<ImportBrregOffer {...props} detail={{...detail,review:{...detail.review,revision:2}}} onChange={change}/>);
  await act(async()=>complete(registry));
  expect(screen.queryByText(/Juridisk navn/)).toBeNull();
  expect(change).not.toHaveBeenCalled();
});

it("clears checked, transient site evidence without copying a field or repeating the search",async()=>{
  vi.useFakeTimers();
  try {
    vi.mocked(api.searchImportSite).mockClear().mockResolvedValue({status:"FOUND",domains:[{domain:"scene.example",name_in_title:true}]});
    render(<ImportSiteSearch {...props} detail={{...props.detail,site_search:{...option,confirmed:true}}}/>);
    expect(screen.queryByRole("checkbox")).toBeNull();
    await act(async()=>{fireEvent.click(screen.getByRole("button"));});
    expect(screen.getByText(/scene.example/)).toBeVisible();
    expect(screen.queryByRole("link")).toBeNull();
    act(()=>vi.advanceTimersByTime(120001));
    expect(screen.queryByText(/scene.example/)).toBeNull();
    expect(screen.getByText(/utløpt/)).toBeVisible();
    expect(api.searchImportSite).toHaveBeenCalledTimes(1);
  } finally {vi.useRealTimers();}
});
