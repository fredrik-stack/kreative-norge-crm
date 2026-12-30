import {act,fireEvent,render,screen} from "@testing-library/react";
import {expect,it,vi} from "vitest";
import {ImportSiteSearch} from "./ImportSiteSearch";
import * as api from "../api";

vi.mock("../api",async original=>({...await original<typeof import("../api")>(),readImportOfficialSite:vi.fn()}));

const website="https://arena.example.org/";
const option={website,status:"AVAILABLE",remaining:2,sources:[]};
const detail:api.ImportReviewDetail={
  analysis_id:1,analysis_revision:4,source_id:"demo",label:"Prøvearena",
  candidate:{key:"actor:a",source_id:"a",type:"actor",fields:{name:"Prøvearena",website},
    conflicts:{},contacts:[],refs:[{sheet:"AKTØRER",row:2}],problems:[]},
  review:{ordinal:1,kind:"actor",status:"OPEN",group:"READY",revision:3,problems:[],decisions:{}},
  proposed_identity:"CREATE",crm_field_stamps:{description:"old"},crm_link:null,
  matches:[],existing_contacts:[],sources:[],related_places:[],can_reuse_fields:[],
  official_site:option,enrichment_status:"NO_BASIS",
};
const found:api.OfficialSiteResult={...option,status:"FOUND",remaining:0,
  sources:[{id:8,url:website,provider:"OFFICIAL",fields:{description:"Kort beskrivelse",instagram_url:"https://instagram.com/example/"}}]};
const props={tenant:2,job:33,detail,disabled:false};
const label="Bekreft nettside og hent forslag";

it("requires a click and preserves full site provenance and explicit field selection",async()=>{
  const change=vi.fn();
  const read=vi.mocked(api.readImportOfficialSite).mockReset().mockResolvedValue(found);
  render(<ImportSiteSearch {...props} change={change}/>);
  expect(read).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:label}));
  expect(await screen.findByText("Kort beskrivelse")).toBeVisible();
  expect(read).toHaveBeenCalledWith(2,33,4,1,website,3);
  expect(screen.getByRole("link",{name:website})).toHaveAttribute("href",website);
  fireEvent.click(screen.getByRole("button",{name:/Avvis forslag til Instagram/}));
  expect(screen.queryByText("https://instagram.com/example/")).toBeNull();
  expect(change).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Bruk forslag til Beskrivelse"}));
  expect(change).toHaveBeenCalledWith({type:"OFFICIAL_SOURCE",field:"description",source_id:8,expected_stamp:"old"});
  expect(read).toHaveBeenCalledTimes(1);
});

it("never applies a delayed result to a different actor or a revised field",async()=>{
  let complete!:(data:api.OfficialSiteResult)=>void;
  const change=vi.fn();
  const read=vi.mocked(api.readImportOfficialSite).mockReset().mockReturnValue(new Promise(resolve=>{complete=resolve;}));
  const view=render(<ImportSiteSearch {...props} change={change}/>);
  fireEvent.click(screen.getByRole("button",{name:label}));
  expect(screen.getByText(/Henter forslag/)).toBeVisible();
  const revised={...detail,review:{...detail.review,revision:4}};
  view.rerender(<ImportSiteSearch {...props} detail={revised} change={change}/>);
  await act(async()=>complete(found));
  expect(screen.queryByText("Kort beskrivelse")).toBeNull();
  view.rerender(<ImportSiteSearch {...props} detail={{...detail,official_site:found}} change={change}/>);
  expect(screen.getByText("Kort beskrivelse")).toBeVisible();
  view.rerender(<ImportSiteSearch {...props} detail={{...detail,review:{...detail.review,ordinal:2}}} change={change}/>);
  expect(screen.queryByText("Kort beskrivelse")).toBeNull();
  expect(read).toHaveBeenCalledTimes(1);
  expect(change).not.toHaveBeenCalled();
});

it("separates no basis, depleted budget and no results without an automatic retry",async()=>{
  const change=vi.fn();
  const read=vi.mocked(api.readImportOfficialSite).mockReset();
  const view=render(<ImportSiteSearch {...props} change={change} detail={{...detail,official_site:null}}/>);
  expect(screen.getByText(/ingen bekreftet nettside/)).toBeVisible();
  for(const [status,expectation] of [["EXHAUSTED",/brukt/],["NO_RESULT",/Ingen egnede|ingen egnede/],["FAILED",/Kunne ikke lese nettsiden/]] as const){
    view.rerender(<ImportSiteSearch {...props} change={change} detail={{...detail,official_site:{...option,status}}}/>);
    expect(screen.getByText(expectation)).toBeVisible();
    expect(screen.queryByRole("button",{name:label})).toBeNull();
  }
  expect(read).not.toHaveBeenCalled();
});

it("distinguishes a checked site with no public contact info from a failed read and missing identity",()=>{
  const change=vi.fn();
  const group=(contact_status:"EMPTY"|"FAILED")=>({
    scope:"1/1/3",results:[],group:{PAGE:{status:"FOUND",contact_status,sources:[]}},
  });
  const view=render(<ImportSiteSearch {...props} change={change} offers={group("EMPTY")}/>);
  expect(screen.getByText("Ingen kontaktinfo funnet.")).toBeVisible();
  expect(screen.queryByRole("button",{name:label})).toBeNull();
  view.rerender(<ImportSiteSearch {...props} change={change} offers={group("FAILED")}/>);
  expect(screen.getByText(/Kunne ikke lese nettsiden/)).toBeVisible();
  expect(screen.queryByText(/Ingen kontaktinfo/)).toBeNull();
  view.rerender(<ImportSiteSearch {...props} change={change} detail={{...detail,proposed_identity:null,
    matches:[{} as api.ImportReviewDetail["matches"][number]],official_site:null}}/>);
  expect(screen.getByText(/Velg riktig aktør først/)).toBeVisible();
  expect(change).not.toHaveBeenCalled();
});
