import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { AccessManagementPage } from "./AccessManagementPage";
import * as api from "../api";
vi.mock("../api", async () => ({...await vi.importActual("../api"),
  getSession: vi.fn(), getManagementContext: vi.fn(), acceptSharingAgreement: vi.fn(), revokeSharingAcceptance: vi.fn(),
  getManagedMemberships: vi.fn(), saveManagedMembership: vi.fn(), publishSharingAgreement: vi.fn(),
}));
const context: api.ManagementContext = {enabled:true,published_agreements:[],grants:[],acceptances:[],memberships:[{
  tenant_id:10,tenant_name:"Syntetisk kontor",domain_id:20,role:"leser",
  agreement:{id:30,version:1,text:"Syntetisk avtale\nÆ  ",effective_at:"2026-01-01T00:00:00Z"},
}]};
beforeEach(() => {vi.resetAllMocks();vi.mocked(api.getManagementContext).mockResolvedValue(structuredClone(context));});

it("requires explicit checkbox and binds acceptance to displayed exact version",async () => {
  render(<AccessManagementPage username="synthetic" tenantId={10} />);
  const button=await screen.findByRole("button",{name:"Aksepter delingsavtalen"});
  expect(button).toBeDisabled();expect(screen.getByText(/Syntetisk avtale/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole("checkbox"));await userEvent.click(button);
  await waitFor(()=>expect(api.acceptSharingAgreement).toHaveBeenCalledWith(20,10,30));
  expect(api.publishSharingAgreement).not.toHaveBeenCalled();
});
it("shows own revocation after membership loss and no management controls",async () => {
  vi.mocked(api.getManagementContext).mockResolvedValue({...context,memberships:[],acceptances:[{id:9,agreement_id:30,domain_id:20,version:1,revoked:false}]});
  render(<AccessManagementPage username="synthetic" tenantId={10} />);
  await userEvent.click(await screen.findByRole("button",{name:"Tilbakekall min aksept"}));
  await waitFor(()=>expect(api.revokeSharingAcceptance).toHaveBeenCalledWith(9));
  expect(screen.queryByRole("button",{name:"Lagre medlemskap"})).not.toBeInTheDocument();
});
it("keeps stale acceptance failure visible without automatic retry",async () => {
  vi.mocked(api.acceptSharingAgreement).mockRejectedValue(new api.ApiError(409,"conflict",{code:"STALE_AGREEMENT"}));
  render(<AccessManagementPage username="synthetic" tenantId={10} />);
  await screen.findByRole("button",{name:"Aksepter delingsavtalen"});
  await userEvent.click(screen.getByRole("checkbox"));await userEvent.click(screen.getByRole("button",{name:"Aksepter delingsavtalen"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("STALE_AGREEMENT");
  expect(api.acceptSharingAgreement).toHaveBeenCalledTimes(1);
});
it("fails closed when disabled",async () => {
  vi.mocked(api.getManagementContext).mockResolvedValue({enabled:false,published_agreements:[],memberships:[],grants:[],acceptances:[]});
  render(<AccessManagementPage username="synthetic" tenantId={10} />);
  expect(await screen.findByText("Tilgangsforvaltning er ikke aktivert.")).toBeInTheDocument();
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
});

it("groups matching versions, binds selection to the active tenant and clears confirmation on switch",async () => {
  const memberships=[10,11,12].map(id=>({...context.memberships[0],tenant_id:id,tenant_name:"Syntetisk "+id}));
  vi.mocked(api.getManagementContext).mockResolvedValue({...context,memberships});
  const view=render(<AccessManagementPage username="synthetic" tenantId={11} />);
  await screen.findByRole("checkbox");
  expect(screen.getAllByText(/Syntetisk avtale/)).toHaveLength(1);
  expect(screen.getByText(/Gjelder for/)).toHaveTextContent("Syntetisk 10, Syntetisk 11, Syntetisk 12");
  await userEvent.click(screen.getByRole("checkbox"));
  view.rerender(<AccessManagementPage username="synthetic" tenantId={12} />);
  expect(screen.getByRole("checkbox")).not.toBeChecked();
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.click(screen.getByRole("button",{name:"Aksepter delingsavtalen"}));
  expect(api.acceptSharingAgreement).toHaveBeenCalledWith(20,12,30);
});

it("never binds acceptance to another office's domain",async () => {
  const other={...context.memberships[0],tenant_id:12,tenant_name:"Annet kontor",domain_id:21,
    agreement:{...context.memberships[0].agreement!,id:31}};
  vi.mocked(api.getManagementContext).mockResolvedValue({...context,memberships:[...context.memberships,other]});
  render(<AccessManagementPage username="synthetic" tenantId={12} />);
  await screen.findByRole("checkbox");
  expect(screen.getAllByRole("checkbox")).toHaveLength(1);
  await userEvent.click(screen.getByRole("checkbox"));
  await userEvent.click(screen.getByRole("button",{name:"Aksepter delingsavtalen"}));
  expect(api.acceptSharingAgreement).toHaveBeenCalledWith(21,12,31);
});

it("stops on inconsistent current versions within a domain",async () => {
  const other={...context.memberships[0],tenant_id:12,agreement:{...context.memberships[0].agreement!,version:2}};
  vi.mocked(api.getManagementContext).mockResolvedValue({...context,memberships:[...context.memberships,other]});
  render(<AccessManagementPage username="synthetic" tenantId={10} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("stemmer ikke overens");
  expect(screen.queryByRole("checkbox")).toBeNull();
});

it("refuses to submit on a different authenticated account",async () => {
  vi.mocked(api.getSession).mockResolvedValue({authenticated:true,user:{
    id:8,username:"other",is_superuser:false,memberships:[],
  }});
  render(<AccessManagementPage username="synthetic" userId={7} tenantId={10} />);
  await userEvent.click(await screen.findByRole("checkbox"));
  await userEvent.click(screen.getByRole("button",{name:"Aksepter delingsavtalen"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("Kontoen er endret");
  expect(api.acceptSharingAgreement).not.toHaveBeenCalled();
});

it("cancels the pending POST if the office changes while checking the session",async () => {
  const memberships=[10,11].map(id=>({...context.memberships[0],tenant_id:id,tenant_name:"Kontor "+id}));
  vi.mocked(api.getManagementContext).mockResolvedValue({...context,memberships});
  let finish!: (session:api.AuthSession)=>void;
  vi.mocked(api.getSession).mockReturnValue(new Promise(resolve=>{finish=resolve;}));
  const page=(id:number)=><AccessManagementPage username="synthetic" userId={7} tenantId={id} />;
  const view=render(page(10));
  await userEvent.click(await screen.findByRole("checkbox"));
  await userEvent.click(screen.getByRole("button",{name:"Aksepter delingsavtalen"}));
  expect(api.getSession).toHaveBeenCalledTimes(1);
  view.rerender(page(11));
  view.rerender(page(10));
  await act(async()=>finish({authenticated:true,user:{
    id:7,username:"synthetic",is_superuser:false,memberships:[],
  }}));
  expect(await screen.findByRole("alert")).toHaveTextContent("Aktivt kontor er endret");
  expect(api.acceptSharingAgreement).not.toHaveBeenCalled();
  expect(screen.getByRole("checkbox")).not.toBeChecked();
});
