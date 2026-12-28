import {cleanup,render,screen} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {afterEach,expect,it,vi} from "vitest";
import {EditorialTagsField} from "./EditorialTagsField";
import {createSharedEditorialTag} from "../api";

vi.mock("../api",()=>({
  getEditorialTagContext:async()=>({mode:"shared",profile_journey:true,can_create_shared:true,
    shared_catalog:[{id:1,name:"Jazz"},{id:2,name:"Jazz, blues"},{id:3,name:"Festival"}]}),
  getManagedProfiles:async()=>[],
  createSharedEditorialTag:vi.fn(async(_tenant:number,name:string)=>({name,id:10})),
}));
afterEach(()=>{cleanup();vi.clearAllMocks();});
it("keeps the full catalog identity and separates new names while typing and pasting",async()=>{
  const user=userEvent.setup();
  const register=vi.fn();
  render(<EditorialTagsField tenantId={1} entity="organization" entityId={null} register={register}>{null}</EditorialTagsField>);
  const tags=await screen.findByRole("textbox",{name:"Tags"});
  await user.type(tags,'"Jazz,');
  expect(screen.queryByRole("button",{name:"Fjern tag Jazz"})).toBeNull();
  await user.type(tags,' blues",Nytt, Neste');
  expect(screen.getByRole("button",{name:"Fjern tag Jazz, blues"})).toBeVisible();
  expect(tags).toHaveValue("Nytt, Neste");
  expect(createSharedEditorialTag).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button",{name:"Opprett tag «Nytt»"}));
  expect(createSharedEditorialTag).toHaveBeenCalledWith(1,"Nytt");
  expect(tags).toHaveValue("Neste");
  await user.clear(tags);
  await user.paste("Festival, Festival, Jazz");
  expect(screen.getAllByRole("button",{name:"Fjern tag Festival"})).toHaveLength(1);
  expect(register.mock.lastCall?.[1].profilePatch.shared_ids).toEqual([2,10,3,1]);
  const privateInput=screen.getByRole("textbox",{name:"Interne tags"});
  await user.type(privateInput,'"Jazz, blues", Nord, ny');
  await user.keyboard("{Enter}");
  expect(register.mock.lastCall?.[1].profilePatch).toEqual({
    shared_ids:[2,10,3,1],internal_names:["Jazz, blues","Nord","ny"],
  });
});
