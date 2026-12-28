import {beforeEach,describe,expect,it,vi} from "vitest";
import * as api from "../api";
import {makeDraft} from "../components/PersonFields";
import {personChange,type PersonState} from "./personSave";

vi.mock("../api",async()=>({...await vi.importActual<typeof import("../api")>("../api"),
  readBackContactCreation:vi.fn(),saveContactProfile:vi.fn(),saveManagedProfile:vi.fn(),readBackContact:vi.fn(),createContactPerson:vi.fn()}));
function setup(){
  const contacts:api.ContactProfile={full_name:"Prøve",revision:"kontakt",can_write:true,
    contacts:[1,2,3].map(id=>({id,type:id===3?"PHONE":"EMAIL",value:id===3?"+4790000001":id+"@example.org",
      normalization_region:null,is_primary:id===1})),
    actors:[{id:1,name:"Scene",is_published:true},{id:2,name:"Klubb",is_published:false}],
    relations:[1,2].map(organization_id=>({organization_id,role:"Kontakt",status:"ACTIVE",publish_person:organization_id===1,
      title:organization_id===1?"Daglig leder":"Bookingansvarlig",public_contact_ids:[1,3],preferred_email_ids:[1,2]}))};
  const state:PersonState={contacts,profile:{revision:"profil",core:{full_name:"Prøve"},
    note:{state:"absent",revision:0,value:null},can_write_private:true,can_publish:false,can_write_core:true}};
  return {state,draft:makeDraft(contacts)};
}
beforeEach(()=>vi.clearAllMocks());
describe("personens lagringsgrunnlag",()=>{
  it("sends only one office email list without changing publication or the other title",async()=>{
    const {state,draft}=setup();
    draft.relations[0].preferred_email_keys=["2"];
    const change=personChange(state,draft,{},"",false,null,4,null);
    expect(change.details).toEqual([]);
    await change.operation(1).write();
    const payload=vi.mocked(api.saveContactProfile).mock.calls[0][2];
    expect(payload.contact_patch).toEqual({action:"KEEP"});
    expect(payload.relation_patch).toEqual([{action:"PERSON",organization_id:1,title:"Daglig leder",preferred_email_keys:["2"]}]);
    expect(payload.confirmed_public).toBe(false);
  });
  it("pins the exact published effect, preserves other choices and checks the operation after a lost reply",async()=>{
    const {state,draft}=setup();
    draft.relations[0].title="Ny leder";
    const change=personChange(state,draft,{instagram_url:"https://example.org"},"privat",false,null,4,null);
    expect(change.details).toHaveLength(1);
    expect(change.details[0].before).toContain("Daglig leder");
    expect(change.details[0].after).toContain("Ny leder");
    expect(JSON.stringify(change.details)).not.toMatch(/privat|2@example/);
    const op=change.operation(1);
    vi.mocked(api.saveContactProfile).mockRejectedValueOnce(new Error("offline"));
    await expect(op.write()).rejects.toThrow();
    const payload=vi.mocked(api.saveContactProfile).mock.calls[0][2];
    expect(payload.profile_patch?.revision).toBe("profil");
    expect(payload.expected_public).toEqual([{id:1,name:"Scene"}]);
    expect(payload.relation_patch[0].preferred_email_keys).toEqual(["1","2"]);
    vi.mocked(api.readBackContact).mockResolvedValue({committed:true,current:true});
    await expect(op.check()).resolves.toBe(4);
    expect(api.readBackContact).toHaveBeenCalledWith(1,4,"kontakt",payload.operation_id);
    expect(api.saveContactProfile).toHaveBeenCalledTimes(1);
  });
  it("uses one operation for an explicit retry and finds a committed person after subsequent edits",async()=>{
    const {state,draft}=setup();
    const op=personChange(state,draft,{},"",false,null,null,null).operation(1);
    vi.mocked(api.createContactPerson).mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce({person_id:10,saved:true});
    vi.mocked(api.readBackContactCreation).mockResolvedValueOnce({committed:false,current:false,person_id:null})
      .mockResolvedValueOnce({committed:true,current:false,person_id:10});
    await expect(op.write()).rejects.toThrow();
    await expect(op.check()).resolves.toBeNull();
    expect(api.createContactPerson).toHaveBeenCalledTimes(1);
    await expect(op.write()).resolves.toBe(10);
    expect(vi.mocked(api.createContactPerson).mock.calls[0]).toEqual(vi.mocked(api.createContactPerson).mock.calls[1]);
    await expect(op.check()).resolves.toBe(10);
  });
  it("shows changed primary order and phone region for public choices only",()=>{
    const {state,draft}=setup();
    state.contacts.relations[0].public_contact_ids=[1,2,3];
    state.contacts.contacts[2].value=draft.rows[2].value="90000001";
    state.contacts.contacts[2].normalization_region="NO";
    draft.rows[2].region="SE";
    draft.rows[0].is_primary=false;draft.rows[1].is_primary=true;
    const change=personChange(state,draft,{},"",false,null,4,null);
    expect(change.details[0].before).toContain("1@example.org · 2@example.org · 90000001 (NO)");
    expect(change.details[0].after).toContain("2@example.org · 1@example.org · 90000001 (SE)");
  });
  it("saves private notes alone without involving public contacts",async()=>{
    const {state,draft}=setup();
    const change=personChange(state,draft,{},"privat",false,null,4,null);
    expect(change.details).toEqual([]);
    await change.operation(1).write();
    expect(api.saveContactProfile).not.toHaveBeenCalled();
    expect(api.saveManagedProfile).toHaveBeenCalledWith(1,"person",4,expect.objectContaining({
      revision:"profil",values:{},note_patch:{action:"set",value:"privat"},confirmed_public:false,
    }));
  });
});
