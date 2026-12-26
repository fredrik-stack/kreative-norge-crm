import {StrictMode} from "react";
import {cleanup,render,screen,waitFor} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {MemoryRouter} from "react-router-dom";
import {afterEach,beforeEach,expect,it,vi} from "vitest";
import {
  ApiError,deliverImportResult,finishImport,getImportFinalPlan,getImportResult,
  type ImportCompletionReceipt,type ImportFinalPlan,
} from "../api";
import {ImportFinalCheck} from "./ImportFinalCheck";
import {ImportResult} from "./ImportResult";

vi.mock("../api",async importOriginal=>({...await importOriginal<typeof import("../api")>(),
  getImportFinalPlan:vi.fn(),finishImport:vi.fn(),getImportResult:vi.fn(),deliverImportResult:vi.fn(),
}));

const version="a".repeat(64);
const plan:ImportFinalPlan={
  contract:1,job_id:1,revision:4,run_id:1,version,counts:{approved:4,unresolved:0,skipped:1},
  rows:[{ordinal:0,kind:"actor",label:"Alfa",status:"APPROVED",group:"READY",revision:2,problem_count:0,actions:["CREATE","PROFILE","IMAGE"]}],
  public_changes:[
    {ordinal:0,kind:"actor",before:null,after:{name:"Alfa",image:{kind:"UPLOAD",alt:"Testlogo",preparation:8,organization_id:9}}},
    {ordinal:1,kind:"actor",before:{name:"Beta"},after:null},
    {ordinal:2,kind:"actor",before:{name:"Gamma"},after:{name:"Gamma",image:{kind:"FALLBACK",preparation:12}}},
    {ordinal:3,kind:"person",actor:"Utenfor filen",before:{full_name:"Tidligere navn"},
      after:{full_name:"Nytt navn",public_contacts:[{type:"PHONE",value:"00000000"}]}},
  ],
};
const receipt:ImportCompletionReceipt={
  committed:true,job_id:1,version,saved_at:"2026-12-25T09:10:00Z",counts:plan.counts,pending:[],
  profiles:[{ordinal:0,kind:"actor",id:18,label:"Alfa",created:true,assignment_id:1}],public_changes:plan.public_changes,
};
const onEdit=vi.fn(),onSaved=vi.fn();
function mount(overrides:Partial<ImportFinalPlan>={}){
  vi.mocked(getImportFinalPlan).mockResolvedValue({...plan,...overrides});
  render(<ImportFinalCheck tenant={7} job={1} revision={4} office="Testkontor" name="Testjobb" onBack={vi.fn()}
    onBusy={vi.fn()} onEdit={onEdit} onSaved={onSaved}/>);
  return userEvent.setup();
}
const button=(name:string|RegExp)=>screen.findByRole("button",{name});
beforeEach(()=>{vi.resetAllMocks();vi.stubGlobal("scrollTo",vi.fn());});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});

it("keeps all changed actors and off-file people visible, uses protected previews and gives a direct edit",async()=>{
  const user=mount();
  await user.click(await button(/Kontroller offentlige/));
  expect(screen.getAllByRole("button",{name:"Se før og etter"})).toHaveLength(4);
  expect(screen.getByText("Nytt navn hos Utenfor filen")).toBeVisible();
  expect(screen.getByText("Aktørside fjernes")).toBeVisible();
  expect(screen.getAllByRole("img")).toHaveLength(1);
  expect(screen.getByAltText("Testlogo")).toHaveAttribute("src","/api/tenants/7/import-v2/jobs/1/analysis/images/0/preview/8/square/?revision=4&organization_id=9");
  await user.click(screen.getAllByRole("button",{name:"Se før og etter"})[3]);
  expect(screen.getByText("Tidligere navn")).toBeVisible();
  expect(screen.getByText("00000000")).toBeVisible();
  await user.click(screen.getAllByRole("button",{name:"Endre"})[3]);
  expect(onEdit).toHaveBeenCalledWith(3);
  expect(finishImport).not.toHaveBeenCalled();
});

it("shows both public contact orders and blocks an unconfirmed reorder",async()=>{
  const first={type:"EMAIL",value:"first@example.invalid"};
  const second={type:"EMAIL",value:"second@example.invalid"};
  const user=mount({public_changes:[{ordinal:0,kind:"person",actor:"Utenfor filen",
    before:{full_name:"Ada",public_contacts:[first,second]},
    after:{full_name:"Ada",public_contacts:[second,first]}}]});
  await user.click(await button(/Kontroller offentlige/));
  expect(screen.getByText("Kontaktkanaler")).toBeVisible();
  await user.click(await button("Se før og etter"));
  expect(screen.getByRole("heading",{name:"Før"}).parentElement).toHaveTextContent(first.value+" · "+second.value);
  expect(screen.getByRole("heading",{name:"Etter"}).parentElement).toHaveTextContent(second.value+" · "+first.value);
  expect(await button("Fullfør import")).toBeDisabled();
  await user.click(screen.getByRole("checkbox"));
  expect(await button("Fullfør import")).toBeEnabled();
});

it("invalidates the single confirmation after a conflicting version",async()=>{
  const user=mount();
  vi.mocked(finishImport).mockRejectedValue(new ApiError(409,"",{code:"STALE_REVISION"}));
  await user.click(await button(/Kontroller offentlige/));
  expect(await button("Fullfør import")).toBeDisabled();
  await user.click(screen.getByRole("checkbox"));
  await user.click(await button("Fullfør import"));
  expect((await screen.findByRole("alert")).textContent).toContain("Grunnlaget har endret seg");
  expect(finishImport).toHaveBeenCalledWith(7,1,expect.objectContaining({revision:4,version,public_confirmation:version}));
  vi.mocked(getImportFinalPlan).mockResolvedValue({...plan,version:"b".repeat(64)});
  await user.click(await button("Hent ny sluttkontroll"));
  await user.click(await button(/Kontroller offentlige/));
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  expect(await button("Fullfør import")).toBeDisabled();
});

it("unresolved rows stay editable without any commit action",async()=>{
  const user=mount({version:null,counts:{approved:0,unresolved:1,skipped:0},public_changes:[],rows:[{...plan.rows[0],status:"STALE",actions:[]}]});
  await user.click(await button("Åpne første uavklarte"));
  expect(onEdit).toHaveBeenCalledWith(0);
  expect(screen.queryByRole("button",{name:"Fullfør import"})).toBeNull();
});

it("reuses the identical private command on an unknown outcome",async()=>{
  const user=mount({public_changes:[]});
  vi.mocked(finishImport).mockRejectedValueOnce(new Error()).mockResolvedValue(receipt);
  vi.mocked(getImportResult).mockRejectedValue(new Error());
  await user.click(await button("Fullfør import"));
  await user.click(await button("Prøv samme fullføring igjen"));
  expect(finishImport).toHaveBeenCalledTimes(2);
  const [first,second]=vi.mocked(finishImport).mock.calls;
  expect(second).toEqual(first);
  expect(first[2].public_confirmation).toBeNull();
  expect(onSaved).toHaveBeenCalledOnce();
});

it("recovers a lost response by reading the receipt before offering another write",async()=>{
  const user=mount({public_changes:[]});
  vi.mocked(finishImport).mockRejectedValue(new Error());
  vi.mocked(getImportResult).mockResolvedValue(receipt);
  await user.click(await button("Fullfør import"));
  expect(onSaved).toHaveBeenCalledWith(receipt);
  expect(finishImport).toHaveBeenCalledOnce();
});

it("retries only unfinished delivery and preserves the committed receipt under StrictMode",async()=>{
  const user=userEvent.setup();
  const partial={...receipt,pending:[0]};
  vi.mocked(deliverImportResult).mockResolvedValueOnce(partial).mockRejectedValueOnce(new Error()).mockResolvedValue(receipt);
  vi.mocked(getImportResult).mockResolvedValue(partial);
  render(<StrictMode><MemoryRouter><ImportResult job={1} tenant={7} initial={{...receipt,pending:[-1,0]}} onNew={vi.fn()}/></MemoryRouter></StrictMode>);
  expect(await screen.findByRole("alert")).toHaveTextContent("Importen er lagret");
  expect(screen.getByRole("link",{name:"Alfa"})).toHaveAttribute("href","/organizations/18");
  expect(screen.getByRole("link",{name:"Last ned rapport"})).toBeVisible();
  await user.click(await button("Fullfør bildelevering"));
  await waitFor(()=>expect(screen.queryByText("Gjenstående arbeid")).toBeNull());
  expect(vi.mocked(deliverImportResult).mock.calls.map(c=>c[2])).toEqual([-1,0,0]);
  expect(finishImport).not.toHaveBeenCalled();
});

it("does not disclose an old source name or offer a report after expiry",async()=>{
  vi.mocked(getImportResult).mockResolvedValue({...receipt,expired:true,profiles:[],public_changes:[]});
  render(<MemoryRouter><ImportResult tenant={7} job={1} name="Tidligere navn" onNew={vi.fn()}/></MemoryRouter>);
  expect(await screen.findByText(/Arbeidsdataene er utløpt/)).toBeVisible();
  expect(screen.queryByText(/Tidligere navn/)).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
  expect(deliverImportResult).not.toHaveBeenCalled();
});
