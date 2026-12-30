import {act, fireEvent, render, screen, waitFor} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {expect, it, vi} from "vitest";
import {ImportPrivateImagePanel} from "./ImportPrivateImagePanel";
import * as api from "../api";

vi.mock("../api", async importOriginal => ({
  ...await importOriginal<typeof import("../api")>(),
  getImportImageState:vi.fn(), renewImportImages:vi.fn(), prepareImportImage:vi.fn(), approveImportImage:vi.fn(),
}));

it("shows the first logo and photo, replaces a failed preview and prepares only a selected image", async () => {
  const state:api.ImportImageState = {
    image:null, prepared:null, revision:0, rights_text:"Test", network_available:true,
    keep_status:null, stale_image:false, image_error:null,
    candidates:[
      {ref:"first",provider:"OFFICIAL",domain:"brand.example",suggested_kind:"logo"},
      {ref:"second",provider:"OFFICIAL",domain:"photo.example",suggested_kind:"photo"},
      {ref:"third",provider:"OFFICIAL",domain:"alternative.example",suggested_kind:"logo"},
    ],
  };
  vi.mocked(api.getImportImageState).mockResolvedValue(state);
  vi.mocked(api.prepareImportImage).mockResolvedValue({
    id:20, ordinal:499,kind:"DISCOVERED",rendition_set_id:3,status:"PREPARED",operation_id:"fixture",
  });
  render(<ImportPrivateImagePanel tenantId={4} jobId={21} revision={5} ordinal={499} organizationId={null}/>);
  const logo = await screen.findByRole("img",{name:/brand.example/});
  expect(screen.getAllByRole("img")).toHaveLength(2);
  expect(screen.getByRole("img",{name:/photo.example/})).toBeVisible();
  await userEvent.click(screen.getByRole("button",{name:"Vis flere bilder"}));
  await userEvent.click(screen.getByRole("button",{name:/alternative.example/}));
  await userEvent.click(screen.getByRole("button",{name:"Vis færre bilder"}));
  const selected=screen.getByRole("button",{name:/alternative.example/});
  expect(selected).toHaveAttribute("aria-pressed","true");
  await userEvent.click(selected);
  fireEvent.error(logo);
  await userEvent.click(await screen.findByRole("button",{name:/alternative.example/}));
  expect(screen.getByLabelText("Bildetype")).toHaveValue("logo");
  expect(api.prepareImportImage).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button",{name:"Bearbeid dette bildet"}));
  await waitFor(()=>expect(api.prepareImportImage).toHaveBeenCalledWith(4,21,499,expect.objectContaining({
    candidate_ref:"third",revision:5,organization_id:null,kind:"DISCOVERED",
    options:{image_kind:"logo",focus_x:null,focus_y:null,zoom:null},
  }),undefined));
  expect(await screen.findByRole("button",{name:"Godkjenn bildevalget"})).toBeDisabled();
  expect(api.approveImportImage).not.toHaveBeenCalled();
});

it("places the uploaded image in a focused square workspace, then returns to existing results", async () => {
  const revoke=vi.fn();
  Object.defineProperty(URL, "createObjectURL", {configurable:true, value:vi.fn(()=>"blob:test")});
  Object.defineProperty(URL, "revokeObjectURL", {configurable:true, value:revoke});
  vi.mocked(api.getImportImageState).mockResolvedValue({
    image:null,prepared:null,revision:0,rights_text:"Test",network_available:true,
    keep_status:null,stale_image:false,image_error:null,
    candidates:[{ref:"first",provider:"OFFICIAL",domain:"brand.example",suggested_kind:"logo"}],
  });
  render(<ImportPrivateImagePanel tenantId={4} jobId={21} revision={5} ordinal={499} organizationId={null}/>);
  const file=new File(["test"],"logo.png",{type:"image/png"});
  await userEvent.upload(await screen.findByLabelText("Bildefil"),file);
  await waitFor(()=>expect(screen.getByLabelText("Valgt bilde")).toHaveFocus());
  expect(screen.getByRole("img",{name:/Live crop-preview/})).toHaveAttribute("src","blob:test");
  expect(screen.queryByRole("button",{name:/brand.example/})).toBeNull();
  expect(screen.getByRole("button",{name:"Bearbeid opplastet bilde"})).toBeEnabled();
  await userEvent.selectOptions(screen.getByLabelText("Bildetype"),"logo");
  expect(screen.getByAltText("Forhåndsvisning av hele logoen")).toHaveAttribute("src","blob:test");
  await userEvent.click(screen.getByRole("button",{name:"Tilbake til bildeforslag"}));
  expect(revoke).toHaveBeenCalledWith("blob:test");
  expect(screen.getByRole("button",{name:/brand.example/})).toBeEnabled();
  expect(screen.getByRole("button",{name:"Bearbeid opplastet bilde"})).toBeDisabled();
});

it("only explicitly refreshes expired suggestions for actor 500 and offers a file when exhausted", async () => {
  const suggestions={provider:"BRAVE",status:"EXPIRED",website:false,can_renew:true,remaining:1,exhausted:false};
  const state:api.ImportImageState = {image:null, prepared:null, revision:0, rights_text:"Test", network_available:true,
    keep_status:null, stale_image:false, image_error:null, candidates:[], suggestions};
  vi.mocked(api.getImportImageState).mockResolvedValue(state);
  vi.mocked(api.renewImportImages).mockResolvedValue({...state,suggestions:{
    ...suggestions,can_renew:false,remaining:0,exhausted:true,status:"NO_RESULT",
  }});
  const panel=<ImportPrivateImagePanel tenantId={4} jobId={21} revision={5} ordinal={499} organizationId={null}/>;
  const first=render(panel);
  await screen.findByText(/Forslagene er utløpt/);
  first.unmount();
  render(panel);
  const button=await screen.findByRole("button",{name:"Hent nye bildeforslag"});
  expect(api.renewImportImages).not.toHaveBeenCalled();
  await userEvent.click(button);
  expect(api.renewImportImages).toHaveBeenCalledWith(4,21,499,{revision:5,organization_id:null},expect.any(String));
  expect(await screen.findByText(/Du kan fortsette uten bilde/)).toBeVisible();
  expect(screen.queryByRole("button",{name:"Hent nye bildeforslag"})).toBeNull();
  expect(screen.getByLabelText("Bildefil")).toBeEnabled();
  expect(screen.getByLabelText("Direkte bildelenke")).toBeEnabled();
});

it("collapses the same decoded preview from two URLs only in the compact list",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue({
    image:null,prepared:null,revision:0,rights_text:"Test",network_available:true,
    keep_status:null,stale_image:false,image_error:null,
    candidates:[
      {ref:"brand",provider:"OFFICIAL",domain:"brand.example",suggested_kind:"logo"},
      {ref:"poster",provider:"OFFICIAL",domain:"duplicate.example",suggested_kind:"photo"},
      {ref:"concert",provider:"OFFICIAL",domain:"show.example",suggested_kind:"photo"},
    ],
  });
  const canvas = vi.spyOn(HTMLCanvasElement.prototype,"getContext").mockReturnValue({
    drawImage:vi.fn(),getImageData:()=>({data:new Uint8ClampedArray([12,24,36,255])}),
  } as unknown as CanvasRenderingContext2D);
  try {
    render(<ImportPrivateImagePanel tenantId={4} jobId={21} revision={5} ordinal={499} organizationId={null}/>);
    const images=await screen.findAllByRole("img");
    expect(images).toHaveLength(2);
    for(const item of images.reverse()){
      Object.defineProperties(item,{naturalWidth:{value:351},naturalHeight:{value:60}});
      fireEvent.load(item);
    }
    const replacement=await screen.findByRole("img",{name:/show.example/});
    Object.defineProperties(replacement,{naturalWidth:{value:640},naturalHeight:{value:400}});
    fireEvent.load(replacement);
    expect(screen.queryByRole("img",{name:/duplicate.example/})).toBeNull();
    expect(screen.getByRole("img",{name:/brand.example/})).toBeVisible();
    expect(replacement).toBeVisible();
    await userEvent.click(screen.getByRole("button",{name:"Vis flere bilder"}));
    expect(screen.getByRole("img",{name:/duplicate.example/})).toBeVisible();
  } finally {canvas.mockRestore();}
});

const original:api.ImportImageState = {
  image:null,prepared:null,revision:0,rights_text:"Test",network_available:true,
  keep_status:null,stale_image:false,image_error:null,
  suggestions:{status:"FOUND",provider:"OFFICIAL",website:true,can_renew:false,remaining:2,exhausted:false,
    can_fallback:true,can_search:true},
  candidates:[
    {ref:"a",provider:"OFFICIAL",domain:"brand.example",suggested_kind:"logo"},
    {ref:"b",provider:"OFFICIAL",domain:"photo.example",suggested_kind:"photo"},
    {ref:"c",provider:"OFFICIAL",domain:"third.example",suggested_kind:"photo"},
  ],
};
const fromBrave:api.ImportImageState = {
  ...original,suggestions:{...original.suggestions!,provider:"BRAVE",can_fallback:false,remaining:1},
  candidates:[{ref:"d",provider:"BRAVE",domain:"alternative.example",suggested_kind:"photo"}],
};
const panel = <ImportPrivateImagePanel tenantId={4} jobId={21} revision={5} ordinal={499} organizationId={null}/>;

it("expires an open preview without another search and retains an approved square",async()=>{
  vi.useFakeTimers();
  try {
    const saved:api.ImportImageState={...original,expires_in_ms:530,
      image:{id:1,revision:1,status:"APPROVED",preparation:{id:1,ordinal:499,kind:"DISCOVERED",
        rendition_set_id:33,status:"PREPARED",operation_id:"saved"}},revision:1};
    const expired={...saved,expires_in_ms:null,candidates:[],suggestions:{...original.suggestions!,
      status:"EXPIRED",can_renew:true,remaining:2,can_fallback:false}};
    vi.mocked(api.getImportImageState).mockReset().mockResolvedValueOnce(saved).mockResolvedValue(expired);
    vi.mocked(api.renewImportImages).mockClear();
    await act(async()=>{render(panel);});
    fireEvent.click(screen.getByRole("button",{name:"Vis flere bilder"}));
    expect(screen.getByRole("img",{name:/brand.example/})).toBeVisible();
    await act(async()=>{await vi.advanceTimersByTimeAsync(530);});
    expect(screen.queryByRole("img",{name:/brand.example/})).toBeNull();
    await act(async()=>{await vi.advanceTimersByTimeAsync(1);});
    expect(screen.getByRole("button",{name:"Hent nye bildeforslag"})).toBeEnabled();
    expect(screen.queryByText(/søk igjen/)).toBeNull();
    expect(screen.getByRole("img",{name:/Privat forhåndsvisning/})).toBeVisible();
    expect(api.getImportImageState).toHaveBeenCalledTimes(2);
    expect(api.renewImportImages).not.toHaveBeenCalled();
  } finally {vi.useRealTimers();}
});

it("reopening the next day with no attempts left still permits file and URL",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue({...original,candidates:[],suggestions:{
    ...original.suggestions!,status:"EXPIRED",remaining:0,exhausted:true,can_renew:false,can_search:false,
  }});
  vi.mocked(api.renewImportImages).mockClear();
  render(panel);
  expect(await screen.findByText(/Du kan fortsette uten bilde/)).toBeVisible();
  expect(screen.queryByText("Hent nye bildeforslag")).toBeNull();
  expect(screen.queryByText("Endre bildesøk")).toBeNull();
  expect(screen.getByLabelText("Bildefil")).toBeEnabled();
  expect(screen.getByLabelText("Direkte bildelenke")).toBeEnabled();
  expect(api.renewImportImages).not.toHaveBeenCalled();
});

it("a pending renewal cannot lock the actor card or leak to the next actor",async()=>{
  let release!:(state:api.ImportImageState)=>void;
  const editing=vi.fn();
  const expired={...original,candidates:[],suggestions:{...original.suggestions!,status:"EXPIRED",can_renew:true}};
  vi.mocked(api.getImportImageState).mockResolvedValue(expired);
  vi.mocked(api.renewImportImages).mockReset().mockReturnValue(new Promise(resolve=>{release=resolve;}));
  const view=render(<ImportPrivateImagePanel tenantId={4} jobId={21} revision={5}
    ordinal={11} organizationId={null} onEditing={editing}/>);
  const renew=await screen.findByRole("button",{name:"Hent nye bildeforslag"});
  fireEvent.click(renew);
  expect(editing).toHaveBeenLastCalledWith(false,false);
  view.rerender(panel);
  await act(async()=>release(original));
  expect(await screen.findByText(/Forslagene er utløpt/)).toBeVisible();
  expect(screen.queryByRole("img",{name:/brand.example/})).toBeNull();
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

async function failOfficial() {
  fireEvent.error(await screen.findByRole("img",{name:/brand.example/}));
  fireEvent.error(screen.getByRole("img",{name:/photo.example/}));
  expect(api.renewImportImages).not.toHaveBeenCalled();
  const last=await screen.findByRole("img",{name:/third.example/});
  await act(async()=>{fireEvent.error(last);});
}

it("uses exactly one authorized fallback after every official preview failed, including hidden results",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear().mockResolvedValue(fromBrave);
  render(panel);
  await failOfficial();
  expect(api.renewImportImages).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Hent bilder fra Brave"}));
  const photo=await screen.findByRole("img",{name:/alternative.example/});
  expect(api.renewImportImages).toHaveBeenCalledWith(4,21,499,{revision:5,organization_id:null},
    expect.any(String),{failed_refs:["a","b","c"]});
  fireEvent.error(photo);
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
  expect(screen.queryByText(/Bildeforslag hentet/)).toBeNull();
});

it("leaves an upload and its focus alone if explicit fallback is slow",async()=>{
  Object.defineProperty(URL, "createObjectURL", {configurable:true, value:vi.fn(()=>"blob:local")});
  Object.defineProperty(URL, "revokeObjectURL", {configurable:true, value:vi.fn()});
  let complete!:(data:api.ImportImageState)=>void;
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear().mockReturnValue(new Promise(resolve=>{complete=resolve;}));
  render(panel);
  await failOfficial();
  expect(api.renewImportImages).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Hent bilder fra Brave"}));
  await screen.findByText(/Henter bilder fra Brave/);
  await userEvent.upload(screen.getByLabelText("Bildefil"),new File(["private"],"logo.png",{type:"image/png"}));
  await waitFor(()=>expect(screen.getByLabelText("Valgt bilde")).toHaveFocus());
  await act(async()=>complete(fromBrave));
  await waitFor(()=>expect(screen.getByLabelText("Valgt bilde")).toHaveFocus());
  expect(screen.queryByRole("img",{name:/alternative.example/})).toBeNull();
  expect(screen.getByRole("button",{name:"Bearbeid opplastet bilde"})).toBeEnabled();
});

it("never expands access for failed previews and explains SVG",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue({...original,suggestions:{
    ...original.suggestions!,can_fallback:false,can_search:false,
  }});
  vi.mocked(api.renewImportImages).mockClear();
  render(panel);
  await failOfficial();
  expect(api.renewImportImages).not.toHaveBeenCalled();
  expect(screen.queryByRole("button",{name:"Hent bilder fra Brave"})).toBeNull();
  expect(screen.queryByText("Endre bildesøk")).toBeNull();
  expect(api.renewImportImages).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("Bildefil"),{target:{files:[new File(["x"],"x.svg",{type:"image/svg+xml"})]}});
  expect(await screen.findByRole("alert")).toHaveTextContent("Eksporter logoen som PNG");
  expect(screen.getByRole("button",{name:"Bearbeid opplastet bilde"})).toBeDisabled();
});

it("only sends user-entered words after confirmation",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear().mockResolvedValue(fromBrave);
  render(panel);
  await userEvent.click(await screen.findByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"  Eksempel Øy  ");
  expect(api.renewImportImages).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button",{name:"Finn bilder"}));
  await screen.findByRole("img",{name:/alternative.example/});
  expect(api.renewImportImages).toHaveBeenCalledWith(4,21,499,{revision:5,organization_id:null},
    expect.any(String),{query:"Eksempel Øy"});
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

it("keeps the existing credit and alt text without offering edits, and keeps rights confirmation",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue({...original,keep_status:"KEEP_AVAILABLE",candidates:[],
    prepared:{id:31,ordinal:499,kind:"KEEP",rendition_set_id:4,status:"PREPARED",operation_id:"keep"}});
  render(panel);
  expect(await screen.findByText(/Eksisterende alternativ tekst/)).toBeVisible();
  expect(screen.queryByLabelText("Kreditering")).toBeNull();
  expect(screen.queryByLabelText("Alternativ tekst")).toBeNull();
  expect(screen.getByRole("button",{name:"Godkjenn bildevalget"})).toBeDisabled();
  await userEvent.click(screen.getByRole("checkbox",{name:"Test"}));
  expect(screen.getByRole("button",{name:"Godkjenn bildevalget"})).toBeEnabled();
});

it("retires obsolete previews during a manual search and returns from an upload to the new list",async()=>{
  Object.defineProperty(URL,"createObjectURL",{configurable:true,value:vi.fn(()=>"blob:mine")});
  Object.defineProperty(URL,"revokeObjectURL",{configurable:true,value:vi.fn()});
  let complete!:(data:api.ImportImageState)=>void;
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear().mockReturnValue(new Promise(resolve=>{complete=resolve;}));
  render(panel);
  await userEvent.click(await screen.findByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"Alternativ{Enter}");
  await screen.findByText(/Henter bilder fra Brave/);
  expect(screen.queryByRole("button",{name:/brand.example/})).toBeNull();
  expect(screen.getByLabelText("Direkte bildelenke")).toBeEnabled();
  await userEvent.upload(screen.getByLabelText("Bildefil"),new File(["x"],"test.png",{type:"image/png"}));
  await waitFor(()=>expect(screen.getByLabelText("Valgt bilde")).toHaveFocus());
  await act(async()=>complete(fromBrave));
  expect(screen.getByLabelText("Valgt bilde")).toHaveFocus();
  expect(screen.getByRole("img",{name:/Live crop-preview/})).toHaveAttribute("src","blob:mine");
  await userEvent.click(screen.getByText("Tilbake til bildeforslag"));
  expect(await screen.findByRole("button",{name:/alternative.example/})).toBeEnabled();
  expect(screen.queryByRole("button",{name:/brand.example/})).toBeNull();
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

it("removes a previous source error and reads back a lost search reply without a second POST",async()=>{
  vi.mocked(api.getImportImageState).mockClear().mockResolvedValueOnce(original).mockResolvedValue(fromBrave);
  vi.mocked(api.prepareImportImage).mockRejectedValueOnce(new api.ApiError(400,"",{code:"IMAGE_SOURCE_UNAVAILABLE"}));
  vi.mocked(api.renewImportImages).mockClear().mockRejectedValueOnce(new Error("lost"));
  render(panel);
  await userEvent.click(await screen.findByRole("button",{name:/brand.example/}));
  await userEvent.click(screen.getByText("Bearbeid dette bildet"));
  await screen.findByText(/Kunne ikke hente bildet/);
  await userEvent.click(screen.getByRole("button",{name:/brand.example/}));
  await userEvent.click(screen.getByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"Navn{Enter}");
  expect(await screen.findByRole("button",{name:/alternative.example/})).toBeEnabled();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
  expect(api.getImportImageState).toHaveBeenCalledTimes(2);
});

it("keeps a rejected query visible after readback of an unchanged list",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear().mockRejectedValueOnce(new api.ApiError(400,"",{code:"INVALID_IMAGE_QUERY"}));
  render(panel);
  await userEvent.click(await screen.findByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"Navn{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("høyst 50 ord");
  expect(screen.getByRole("button",{name:/brand.example/})).toBeEnabled();
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

it("requires a fresh read when the saved image changed while the search response was lost",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValueOnce(original).mockResolvedValue({...fromBrave,revision:1});
  vi.mocked(api.renewImportImages).mockClear().mockRejectedValueOnce(new Error("lost"));
  render(panel);
  await userEvent.click(await screen.findByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"Navn{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("Bildevalget ble endret");
  expect(screen.queryByText("Endre bildesøk")).toBeNull();
  await userEvent.click(screen.getByText("Oppdater forslag"));
  expect(await screen.findByRole("button",{name:/alternative.example/})).toBeEnabled();
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

it("keeps preparation usable but waits for search readback before approving",async()=>{
  let complete!:(data:api.ImportImageState)=>void;
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear().mockReturnValue(new Promise(resolve=>{complete=resolve;}));
  vi.mocked(api.prepareImportImage).mockResolvedValueOnce({
    id:24, ordinal:499,kind:"FALLBACK",rendition_set_id:null,status:"PREPARED",operation_id:"default",
  });
  render(panel);
  await userEvent.click(await screen.findByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"Navn{Enter}");
  await userEvent.click(screen.getByText("Velg standardbilde"));
  const button=await screen.findByRole("button",{name:"Godkjenn bildevalget"});
  expect(button).toBeDisabled();
  await act(async()=>complete(fromBrave));
  expect(button).toBeEnabled();
  expect(screen.getByRole("button",{name:/alternative.example/})).toBeEnabled();
});

it("expands cached results and enlarges the chosen square without spending another search",async()=>{
  vi.mocked(api.getImportImageState).mockResolvedValue(original);
  vi.mocked(api.renewImportImages).mockClear();
  render(panel);
  await userEvent.click(await screen.findByRole("button",{name:"Vis flere bilder"}));
  expect(screen.getByText("Viser alle 3 treff")).toBeVisible();
  await userEvent.click(screen.getByRole("button",{name:/third.example/}));
  const originalUrl=screen.getByAltText(/Live crop-preview/).getAttribute("src");
  await userEvent.click(screen.getByRole("button",{name:"Vis større bilde"}));
  expect(screen.getByLabelText("Valgt bilde")).toHaveClass("import-image-large");
  expect(screen.getByAltText(/Live crop-preview/)).toHaveAttribute("src",originalUrl);
  expect(api.renewImportImages).not.toHaveBeenCalled();
});

it("renewing an expired list keeps edits and uploads usable, even after a slow response",async()=>{
  Object.defineProperty(URL,"createObjectURL",{configurable:true,value:vi.fn(()=>"blob:mine")});
  let complete!:(data:api.ImportImageState)=>void;
  vi.mocked(api.getImportImageState).mockResolvedValue({...original,candidates:[],
    suggestions:{...original.suggestions!,status:"EXPIRED",can_renew:true}});
  vi.mocked(api.renewImportImages).mockClear().mockReturnValue(new Promise(resolve=>{complete=resolve;}));
  const onEditing=vi.fn();
  render(<ImportPrivateImagePanel tenantId={4} jobId={21} revision={5} ordinal={499} organizationId={null} onEditing={onEditing}/>);
  await userEvent.click(await screen.findByRole("button",{name:"Hent nye bildeforslag"}));
  expect(onEditing).toHaveBeenLastCalledWith(false,false);
  await userEvent.upload(screen.getByLabelText("Bildefil"),new File(["x"],"test.png",{type:"image/png"}));
  await act(async()=>complete(fromBrave));
  expect(screen.getByAltText(/Live crop-preview/)).toHaveAttribute("src","blob:mine");
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

it("blocks repeat dispatch after unknown search and failed status read until recovery",async()=>{
  vi.mocked(api.getImportImageState).mockClear().mockResolvedValueOnce(original).mockRejectedValueOnce(new Error("lost"))
    .mockResolvedValueOnce(fromBrave);
  vi.mocked(api.renewImportImages).mockClear().mockRejectedValueOnce(new Error("lost"));
  render(panel);
  await userEvent.click(await screen.findByText("Endre bildesøk"));
  await userEvent.type(screen.getByLabelText("Søk i Brave"),"Alternativ{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("Ukjent søkeresultat");
  expect(screen.queryByText("Endre bildesøk")).toBeNull();
  await userEvent.click(screen.getByRole("button",{name:"Oppdater forslag"}));
  expect(await screen.findByRole("button",{name:/alternative.example/})).toBeVisible();
  expect(api.renewImportImages).toHaveBeenCalledTimes(1);
});

it.each([5,35,90,1440])("keeps the approved square across a %i minute break and reopening",async minutes=>{
  vi.useFakeTimers();
  try{
    const approved:api.ImportImageState={...original,expires_in_ms:1800000,revision:1,
      image:{id:1,revision:1,status:"APPROVED",preparation:{id:1,ordinal:499,kind:"DISCOVERED",
        rendition_set_id:33,status:"PREPARED",operation_id:"saved"}}};
    const expired={...approved,expires_in_ms:null,candidates:[],suggestions:{...original.suggestions!,
      status:"EXPIRED",can_renew:true,remaining:1,can_fallback:false}};
    vi.mocked(api.getImportImageState).mockReset().mockResolvedValueOnce(approved)
      .mockResolvedValue(minutes>30?expired:approved);
    vi.mocked(api.renewImportImages).mockClear();
    const view=render(panel);
    await act(async()=>{});
    act(()=>{vi.setSystemTime(Date.now()+minutes*60000);document.dispatchEvent(new Event("visibilitychange"));});
    await act(async()=>{await vi.advanceTimersByTimeAsync(2);});
    view.unmount();
    await act(async()=>{render(panel);});
    expect(screen.getByRole("img",{name:/Privat forhåndsvisning/})).toBeVisible();
    expect(screen.queryByText(/utløpt/)).toBeNull();
    if(minutes>30){
      fireEvent.click(screen.getByRole("button",{name:"Vis alternativer"}));
      expect(screen.getByRole("button",{name:"Hent nye bildeforslag"})).toBeEnabled();
    }
    expect(api.renewImportImages).not.toHaveBeenCalled();
  }finally{vi.useRealTimers();}
});
