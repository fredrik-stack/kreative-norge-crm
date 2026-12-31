import {render, screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {expect, it, vi} from "vitest";
import * as api from "../api";
import {OrganizationNumberField} from "./OrganizationNumberField";

vi.mock("../api", async load => ({...await load<typeof import("../api")>(), lookupOrganizationRegistry: vi.fn()}));

it("keeps the display name separate when selecting a sole trader's number", async () => {
  const change = vi.fn();
  const draft = {name: "Prøvestudio ENK", org_number: "", municipalities: "Testby", website_url: "https://studio.example/"};
  vi.mocked(api.lookupOrganizationRegistry).mockResolvedValue({candidates: [{
    name: "Registrert navn", org_number: "974760673", unit_type: "enhet", legal_form: "ENK", status: "REGISTERED",
  }]});
  render(<OrganizationNumberField tenantId={3} managedId={null} draft={draft} change={change}/>);
  expect(api.lookupOrganizationRegistry).not.toHaveBeenCalled();
  await userEvent.click(screen.getByText("Hent fra BRREG"));
  expect(api.lookupOrganizationRegistry).toHaveBeenCalledWith(3, {name: draft.name}, expect.any(AbortSignal), null);
  await userEvent.click(await screen.findByRole("radio", {name: /Registrert navn.*enhet.*ENK/}));
  expect(change).not.toHaveBeenCalled();
  expect(screen.getAllByRole("checkbox")).toHaveLength(2);
  expect(screen.getByRole("checkbox", {name: /Navn/})).not.toBeChecked();
  await userEvent.click(screen.getByRole("checkbox", {name: /Org.nr/}));
  await userEvent.click(screen.getByText("Bruk valgte felt"));
  expect(change).toHaveBeenCalledTimes(1);
  expect(change).toHaveBeenCalledWith({org_number: "974760673"});
});
