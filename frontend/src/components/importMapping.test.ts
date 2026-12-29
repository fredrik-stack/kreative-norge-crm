import {describe,expect,it} from "vitest";
import type {ImportV2Mapping,ImportV2Source} from "../api";
import {buildMapping,mappedSheets,ownerKey,suggest,type MappingRow} from "./importMapping";

const column=(column:string,extra:Partial<MappingRow>={}):MappingRow=>({
  column,status:"REQUIRES_CHOICE",target:null,samples:[],...extra,
});
const rows=[
  column("Navn"),column("E-post",{channel:"EMAIL"}),column("Telefon",{channel:"PHONE"}),
  column("Epostadresse",{channel:"EMAIL"}),column("Mobil",{channel:"PHONE"}),
  column("Adresse"),column("Hvor vil du delta?"),
];
const source:ImportV2Source={
  suggestions:{Liste:rows},
  sheets:{Liste:{headers:rows.map(row=>row.column),rows_count:11}},
};
describe("valg per fane",()=>{
  it("venter med tvetydige navn og kontaktopplysninger til brukeren velger profiltype",()=>{
    const initial=mappedSheets(source,{});
    expect(initial.choices.Liste.Navn).toBe("");
    expect(initial.choices.Liste["E-post"]).toBe("");
    expect(initial.choices.Liste.Telefon).toBe("");
    expect(buildMapping(source,["Liste"],initial.choices,{}, {},initial.profiles,{}).complete).toBe(false);
    const choices=Object.fromEntries(rows.map(row=>[row.column,suggest(row,"person")]));
    const mapped=buildMapping(source,["Liste"],{Liste:choices},{},{},{Liste:"person"},{});
    expect(mapped.complete).toBe(true);
    expect(mapped.result.Liste).toEqual({profile_type:"person",entities:{PERSONER:{full_name:"Navn"}},
      ignored:["Adresse","Hvor vil du delta?"],deferred:[],contacts:[
        {column:"E-post",kind:"EMAIL",owners:"person"},{column:"Telefon",kind:"PHONE",owners:"person"},
        {column:"Epostadresse",kind:"EMAIL",owners:"person"},{column:"Mobil",kind:"PHONE",owners:"person"},
      ]});
    expect(mappedSheets(source,mapped.result).choices.Liste).toEqual(choices);
  });

  it("holder blandede kolonner hver for seg og krever en eier for hver utfylt rad",()=>{
    const mapping:ImportV2Mapping={
      Liste:{profile_type:"mixed",link_rows:true,ignored:["Adresse","Hvor vil du delta?","Mobil","Epostadresse"],deferred:[],
        entities:{PERSONER:{full_name:"Navn"}},contacts:[
          {column:"E-post",kind:"EMAIL",owners:{2:"actor",12:"person"}},
          {column:"Telefon",kind:"PHONE",owners:{2:"person",3:"omit"}},
        ]},
    };
    const state=mappedSheets(source,mapping);
    const loaded={
      [ownerKey("Liste","E-post")]:[{row:2,value:"scene@example.org"},{row:12,value:"person@example.org"}],
      [ownerKey("Liste","Telefon")]:[{row:2,value:"+12025550145"},{row:3,value:"123"}],
    };
    const build=(values:typeof loaded)=>buildMapping(source,["Liste"],state.choices,state.phones,{},state.profiles,values,state.meanings);
    expect(build({}).complete).toBe(false);
    expect(build(loaded).complete).toBe(true);
    expect(build(loaded).result.Liste.contacts).toEqual(mapping.Liste.contacts);
    loaded[ownerKey("Liste","E-post")].push({row:7,value:"third@example.org"});
    expect(build(loaded).issues.Liste).toEqual({"E-post":"Velg eier"});
  });

  it("beholder eksplisitte gamle valg ved lesing uten å utlede profil eller legge til ekstra felt",()=>{
    const legacy:ImportV2Mapping={Liste:{entities:{AKTØRER:{name:"Navn",email:"E-post",phone:"Telefon"}},
      ignored:["Adresse","Epostadresse","Mobil","Hvor vil du delta?"],deferred:[]}};
    const state=mappedSheets(source,legacy);
    expect(state.profiles.Liste).toBeUndefined();
    expect(state.choices.Liste.Navn).toBe("AKTØRER.name");
    expect(state.choices.Liste["E-post"]).toBe("AKTØRER.email");
    expect(buildMapping(source,["Liste"],state.choices,state.phones,{},state.profiles,{}).complete).toBe(false);
  });

  it("skiller separate ark og behandler ark- og feltnavn som kildetekst",()=>{
    const sheets:ImportV2Source={
      suggestions:{["__proto__"]:[column("Navn"),column("constructor")],Liste:[column("Navn")]},
      sheets:{["__proto__"]:{headers:["Navn","constructor"],suggested_profile:"actor",rows_count:1},
        Liste:{headers:["Navn"],suggested_profile:"person",rows_count:1}},
    };
    const state=mappedSheets(sheets,{});
    state.choices["__proto__"]["constructor"]="IGNORE";
    const mapped=buildMapping(sheets,Object.keys(sheets.sheets),state.choices,{},{},state.profiles,{});
    expect(mapped.complete).toBe(true);
    expect(mapped.result["__proto__"].entities).toEqual({AKTØRER:{name:"Navn"}});
    expect(mapped.result.Liste.entities).toEqual({PERSONER:{full_name:"Navn"}});
  });
});
