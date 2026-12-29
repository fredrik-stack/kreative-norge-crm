import type {ImportContactMapping, ImportPhoneOwner, ImportProfileType, ImportRowMeaning, ImportV2Mapping, ImportV2Source} from "../api";

export type MappingChoices = Record<string,Record<string,string>>;
export type RowOwners = Record<string,Record<string,ImportPhoneOwner>>;
export type PlaceOwners = Record<string,"actor"|"person"|undefined>;
export type ProfileTypes = Record<string,ImportProfileType|undefined>;
export type RowMeanings = Record<string,ImportRowMeaning>;
export type MappingRow = ImportV2Source["suggestions"][string][number];

export const ownerKey = (sheet:string,column:string) => JSON.stringify([sheet,column]);
export const attendance = (column:string) => /^hvor vil du delta\??$/i.test(column.trim());
export const technical = (field:string) => field.endsWith("_id") || field.startsWith("contact_") || field==="entity_type";
export function suggest(row:MappingRow, profile?:ImportProfileType) {
  if(attendance(row.column)||/^adresse$/i.test(row.column))return "IGNORE";
  const target=row.target?.join(".");
  const name=/^(navn|name)$/i.test(row.column);
  if(!profile)return "";
  if(name)return profile==="person"?"PERSONER.full_name":profile==="actor"?"AKTØRER.name":"";
  if(row.channel||row.phones) {
    if(profile==="mixed")return "";
    return (profile==="person"?"PERSONER.":"AKTØRER.")+(row.channel??"PHONE").toLowerCase();
  }
  if(!target||!row.target||technical(row.target[1])&&profile!=="mixed")return "";
  if(profile==="person"&&(target.startsWith("AKTØRER.")||target.startsWith("KOBLINGER.")))return "";
  if(profile==="actor"&&(target.startsWith("PERSONER.")||target.startsWith("KOBLINGER.")))return "";
  return target;
}

export function mappedSheets(source:ImportV2Source, saved:ImportV2Mapping) {
  const choices:MappingChoices=Object.create(null);
  const phones:RowOwners=Object.create(null);
  const places:PlaceOwners=Object.create(null);
  const profiles:ProfileTypes=Object.create(null);
  const meanings:RowMeanings=Object.create(null);
  for (const [sheet, rows] of Object.entries(source.suggestions)){
    const previous=Object.prototype.hasOwnProperty.call(saved,sheet)?saved[sheet]:undefined;
    const type=previous?previous.profile_type:source.sheets[sheet].suggested_profile??undefined;
    profiles[sheet]=type;
    meanings[sheet]=previous?.link_rows===undefined?{}:{link_rows:previous.link_rows,
      ...(previous.row_groups?{row_groups:previous.row_groups}:{})};
    choices[sheet]=Object.fromEntries(rows.map(row=>[row.column,suggest(row,type)]));
    if(!previous)continue;
    for(const [target,fields] of Object.entries(previous.entities))
      for(const [field,column] of Object.entries(fields))choices[sheet][column]=target+"."+field;
    for(const column of previous.ignored??[])choices[sheet][column]="IGNORE";
    for(const column of previous.deferred??[])choices[sheet][column]="";
    function restore({column,owners,kind}:ImportContactMapping){
      choices[sheet][column]=typeof owners==="string"?(owners==="person"?"PERSONER.":"AKTØRER.")+kind.toLowerCase()
        :kind==="PHONE"?"each":"eachEmail";
      if(typeof owners!=="string")phones[ownerKey(sheet,column)]=owners;
    }
    for(const contact of previous.contacts??[])restore(contact);
    if(previous.phone)restore({...previous.phone,kind:"PHONE"});
    places[sheet]=previous.place_owner;
  }
  return {choices,phones,places,profiles,meanings};
}

export function placeChoice(choices:Record<string,string>,profile?:ImportProfileType){
  if(profile!=="mixed"||Object.values(choices).some(c=>["STEDER.entity_type","STEDER.entity_source_id"].includes(c)))return;
  const columns=Object.keys(choices);
  return columns.find(name=>choices[name]==="STEDER.original_place_value")??columns.find(name=>choices[name].startsWith("STEDER."));
}

export function buildMapping(source:ImportV2Source|null,sheets:string[],mapping:MappingChoices,phones:RowOwners,places:PlaceOwners,
  profiles:ProfileTypes,loadedRows:Record<string,{row:number;value:string}[]>,meanings:RowMeanings={}) {
  const result:ImportV2Mapping=Object.create(null);
  const issues:MappingChoices=Object.create(null);
  let total=0;
  let used=false;
  for (const sheet of sheets) {
    const choices=mapping[sheet]??{};
    const profile=profiles[sheet];
    const fields:ImportV2Mapping[string]={profile_type:profile,entities:{},ignored:[],deferred:[]};
    const errors:Record<string,string>=Object.create(null);
    const targets=Object.values(choices);
    const place=placeChoice(choices,profile);
    if(!profile)total++;
    if(profile==="mixed"){
      if(meanings[sheet]?.link_rows===undefined)total++;
      else Object.assign(fields,meanings[sheet]);
    }
    for(const row of source?.suggestions[sheet]??[]){
      const {column}=row;
      const choice=choices[column];
      if(!choice)errors[column]="Krever valg";
      else if(choice==="IGNORE")fields.ignored.push(column);
      else if(["each","eachEmail","PERSONER.phone","PERSONER.email"].includes(choice)){
        const each=choice.startsWith("each");
        const key=ownerKey(sheet,column);
        const owners=each?phones[key]??{}:"person";
        const values=row.phones??loadedRows[key];
        if(each&&(!values||values.some(item=>!phones[key]?.[item.row])))errors[column]="Velg eier";
        if(row.phones&&each&&!fields.phone){
          fields.phone={column,owners};
        }else{
          (fields.contacts??=[]).push({column,kind:choice==="each"||choice==="PERSONER.phone"?"PHONE":"EMAIL",owners});
        }
        used=used||owners==="person"||Object.values(owners).some(owner=>owner!=="omit");
      }else{
        const [target,field]=choice.split(".");
        if(target==="KOBLINGER"&&fields.link_rows===false)errors[column]="Velg et annet felt eller utelat kolonnen";
        if(targets.filter(value=>value===choice).length>1)errors[column]="Dobbelt felt";
        if(column===place){
          if(!places[sheet])errors[column]="Velg profil";
          else fields.place_owner=places[sheet];
        }
        (fields.entities[target]??={})[field]=column;
        used=true;
      }
    }
    issues[sheet]=errors;
    if(profile)total+=Object.keys(errors).length;
    result[sheet]=fields;
  }
  return {result,issues,total,complete:Boolean(source&&sheets.length&&used&&!total)};
}
