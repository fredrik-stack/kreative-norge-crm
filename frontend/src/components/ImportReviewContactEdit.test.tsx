import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, it, vi} from "vitest";
import {ReviewContactChoices} from "./ImportReviewChoices";
import type {ImportReviewCommand, ImportReviewDetail} from "../api";

type Entry = {text:string;command:ImportReviewCommand};
const profile=(ordinal=1,contacts:Record<string,unknown>[]=[],country="NO")=>({
  analysis_id:10, candidate:{fields:{phone_country:country},contacts},
  existing_contacts:[],matches:[],review:{ordinal,decisions:{},problems:[]},
} as unknown as ImportReviewDetail);
function show(detail=profile()){
  const stage=vi.fn<(key:string,entry:Entry|null,ordinal:number)=>void>();
  const change=vi.fn().mockResolvedValue(true);
  const props={context:{enabled:true,countries:["NO","SE"]},disabled:false,locked:false,change,stage};
  const element=(row:ImportReviewDetail,drafts:Record<string,Entry>,writing?:string)=>
    <ReviewContactChoices {...props} detail={row} drafts={drafts} writing={writing}/>;
  const mounted=render(element(detail,{}));
  return {stage,change,update:(row:ImportReviewDetail,drafts:Record<string,Entry>={},writing?:string)=>
    mounted.rerender(element(row,drafts,writing))};
}
afterEach(cleanup);
const input=(label:string)=>screen.getByRole("textbox",{name:label}) as HTMLInputElement;
const fill=(control:HTMLElement,value:string)=>fireEvent.change(control,{target:{value}});

it("stages a national number directly, keeps focus during receipts and never confirms ownership",()=>{
  const person=profile();
  const {stage,change,update}=show(person);
  expect(input("E-post")).toHaveValue("");
  expect(screen.queryByText(/Kontakttype|Bruk kontakt|tilhører denne personen|Primær intern/)).toBeNull();
  const phone=input("Telefon");
  phone.focus();
  fill(phone,"41234567");
  const [key,entry,ordinal]=stage.mock.calls[0];
  expect(ordinal).toBe(1);
  expect(entry?.command).toMatchObject({type:"CONTACT",mode:"USE",value:"41234567",kind:"PHONE",country:"NO",primary:false});
  expect(entry?.command).not.toHaveProperty("confirmed");
  update(person,{[key]:entry!},key);
  expect(input("Telefon")).toHaveFocus();
  expect(screen.getByLabelText("Telefonland")).toHaveValue("NO");
  fill(phone,"41234568");
  const [same,next]=stage.mock.calls[1];
  expect(same).toBe(key);
  const saved=structuredClone(person);
  const slot=String(entry?.command.draft_key);
  saved.review.decisions.contacts={[slot]:{mode:"USE",kind:"PHONE",country:"NO",raw:"41234567",source_id:null,contact_id:null}};
  update(saved,{[key]:next!});
  expect(input("Telefon")).toHaveFocus();
  expect(phone).toHaveValue("41234568");
  expect(screen.getAllByRole("textbox",{name:/Telefon/})).toHaveLength(1);
  expect(change).not.toHaveBeenCalled();
});

it("limits undo to one person and never keeps a hidden lock on another person",()=>{
  const a=profile(11,[],"");
  const {stage,update}=show(a);
  fill(input("Telefon"),"41234567");
  const [key,entry]=stage.mock.calls[0];
  update(a,{[key]:entry!});
  expect(screen.getByText(/Velg telefonland eller/)).toBeVisible();
  fireEvent.click(screen.getByRole("button",{name:"Angre endringen"}));
  expect(stage).toHaveBeenLastCalledWith(key,null,11);
  update(profile(12),{[key]:entry!});
  expect(input("Telefon")).toHaveValue("");
  expect(screen.queryByText("Angre endringen")).toBeNull();
  fill(input("E-post"),"test@example.org");
  const [second,email,ordinal]=stage.mock.calls[2];
  expect(second).not.toBe(key);
  expect(ordinal).toBe(12);
  expect(email?.command).toMatchObject({kind:"EMAIL",value:"test@example.org",country:""});
  expect(email?.command).not.toHaveProperty("confirmed");
});

it("preserves a source address on blank input and allows one more address without unsaved empty rows",()=>{
  const person=profile(1,[{contact_source_id:"a",contact_type:"EMAIL",contact_value:"first@example.org"}]);
  const {stage}=show(person);
  const original=input("E-post");
  original.focus();
  fill(original,"");
  expect(original).toHaveValue("");
  fireEvent.blur(original);
  fireEvent.click(screen.getByRole("button",{name:"Legg til e-post"}));
  expect(original).toHaveValue("first@example.org");
  expect(input("E-post 2")).toHaveValue("");
  expect(stage).toHaveBeenCalledTimes(1);
  expect(stage).toHaveBeenCalledWith("1:contact:source:a",null,1);
  fill(input("E-post 2"),"second@example.org");
  expect(stage.mock.calls[1][1]?.command).toMatchObject({kind:"EMAIL",draft_key:expect.stringMatching(/^new:[a-f0-9]{32}$/)});
});

it("labels and edits primary email independently of the primary phone",()=>{
  const person=profile(5,["first@example.org","second@example.org","+12025550101","+12025550102"].map((value,i)=>({
    contact_source_id:"source"+i,contact_type:i<2?"EMAIL":"PHONE",contact_value:value,contact_primary:i===0||i===3,
  })));
  const {stage}=show(person);
  const emails=screen.getAllByRole("checkbox",{name:"Primær e-post"});
  const phones=screen.getAllByRole("checkbox",{name:"Primær telefon"});
  expect(emails[0]).toBeChecked();
  expect(emails[1]).not.toBeChecked();
  expect(phones[0]).not.toBeChecked();
  expect(phones[1]).toBeChecked();
  fireEvent.click(emails[1]);
  expect(stage).toHaveBeenCalledTimes(1);
  expect(stage.mock.calls[0][1]?.command).toMatchObject({type:"CONTACT",source_id:"source1",kind:"EMAIL",primary:true});
});

it("requires the specific removal confirmation and preserves the CRM contact stamp",()=>{
  const person=profile();
  person.existing_contacts=[{id:4,type:"PHONE",value:"+12025550101",is_primary:false,normalization_region:null,stamp:"verified"}];
  const {stage,change}=show(person);
  expect(screen.queryByLabelText("Telefonland")).toBeNull();
  fill(input("Telefon"),"+12025550102");
  expect(stage.mock.calls[0][1]?.command).toMatchObject({expected_stamp:"verified",contact_id:4,kind:"PHONE",country:""});
  fireEvent.click(screen.getByRole("button",{name:"Fjern fra CRM"}));
  expect(change).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button",{name:"Bekreft fjerning"}));
  expect(change).toHaveBeenCalledWith(expect.objectContaining({mode:"REMOVE",contact_id:4,expected_stamp:"verified",remove_confirmed:true}));
});

it("keeps a changed type, country and primary together on the right source row",()=>{
  const person=profile(2,[{contact_source_id:"one",conflicts:{contact_type:["EMAIL","PHONE"]}},
    {contact_source_id:"two",contact_type:"PHONE",contact_value:"+12025550101"}],"");
  const {stage,update}=show(person);
  fill(screen.getByLabelText("Kontakttype"),"PHONE");
  expect(stage).toHaveBeenLastCalledWith("2:contact:source:one",null,2);
  fill(input("Telefon"),"41234567");
  const [key,entry]=stage.mock.calls[1];
  update(person,{[key]:entry!});
  fill(screen.getByLabelText("Telefonland"),"NO");
  const [,national]=stage.mock.calls[2];
  update(person,{[key]:national!});
  fireEvent.click(screen.getAllByRole("checkbox",{name:"Primær telefon"})[0]);
  expect(stage).toHaveBeenLastCalledWith(key,expect.objectContaining({command:expect.objectContaining({
    source_id:"one",kind:"PHONE",value:"41234567",country:"NO",primary:true,
  })}),2);
});

it("lets the editor discard only the orphaned draft when a contact disappears at reload",()=>{
  const row=profile(8);
  row.existing_contacts=[{id:17,type:"EMAIL",value:"old@example.org",stamp:"v1",is_primary:false,normalization_region:null}];
  const {stage,update}=show(row);
  fill(input("E-post"),"changed@example.org");
  const [key,draft]=stage.mock.calls[0];
  update(profile(8),{[key]:draft!});
  expect(input("E-post")).toHaveValue("");
  expect(screen.queryByDisplayValue("changed@example.org")).toBeNull();
  fireEvent.click(screen.getByRole("button",{name:/Forkast endringen for den fjernede/}));
  expect(stage).toHaveBeenLastCalledWith(key,null,8);
});

it.each(["E-post","Telefon"])("keeps a manually emptied %s blank across blur and a late receipt",label=>{
  const person=profile();
  const {stage,update}=show(person);
  const value=label==="E-post"?"test@example.org":"+12025550101";
  fill(input(label),value);
  const [key,entry]=stage.mock.calls[0];
  const slot=String(entry!.command.draft_key);
  update(person,{[key]:entry!},key);
  const original=input(label);
  original.focus();
  fill(original," ");
  const clear=stage.mock.calls[1][1]!;
  expect(clear.command).toEqual({type:"CONTACT_CLEAR",key:slot});
  update(person,{[key]:clear},key);
  expect(screen.getAllByRole("textbox")).toHaveLength(2);
  expect(input(label)).toBe(original);
  expect(original).toHaveFocus();
  expect(original).toHaveValue("");
  const saved=structuredClone(person);
  saved.review.decisions.contacts={[slot]:{mode:"USE",kind:label==="E-post"?"EMAIL":"PHONE",
    raw:value,source_id:null,contact_id:null}};
  update(saved,{[key]:clear});
  fireEvent.blur(input(label));
  expect(input(label)).toHaveValue("");
  update(saved);
  fill(input(label),"");
  expect(stage).toHaveBeenLastCalledWith(key,clear,1);
  update(person);
  expect(input(label)).toHaveValue("");
});
