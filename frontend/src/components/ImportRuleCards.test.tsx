import {cleanup,render,screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {afterEach,expect,it,vi} from "vitest";
import {EnrichmentCards} from "./ImportRuleCards";

afterEach(cleanup);
it("renders the three enrichment levels with a default, an explicit choice and return to inherited settings",async()=>{
  const user=userEvent.setup();
  const save=vi.fn();
  const {rerender}=render(<EnrichmentCards defaultLevel="NONE" onChange={save}/>);
  expect(screen.getAllByRole("radio")).toHaveLength(3);
  expect(screen.getByRole("radio",{name:"Ingen ekstern berikelse"})).toBeChecked();
  await user.click(screen.getByText("Flere søk · vanligvis lengre tid"));
  expect(save).toHaveBeenCalledTimes(1);expect(save).toHaveBeenCalledWith("EXTENDED");
  rerender(<EnrichmentCards rule={{value:"EXTENDED"}} defaultLevel="NONE" onChange={save}/>);
  expect(screen.getByRole("radio",{name:"Utvidet beriket søk"})).toBeChecked();
  await user.click(screen.getByRole("button",{name:/Ingen endring/}));
  expect(save).toHaveBeenLastCalledWith("");
});
