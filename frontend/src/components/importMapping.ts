import type {ImportPhoneOwner, ImportV2Mapping, ImportV2Source} from "../api";

export type MappingChoices = Record<string,Record<string,string>>;
export type RowOwners = Record<string,Record<string,ImportPhoneOwner>>;
export type PlaceOwners = Record<string,"actor"|"person"|undefined>;

export function mappedSheets(source:ImportV2Source, saved:ImportV2Mapping) {
  const choices:MappingChoices=Object.create(null);
  const phones:RowOwners=Object.create(null);
  const places:PlaceOwners=Object.create(null);
  for (const [sheet, rows] of Object.entries(source.suggestions)){
    choices[sheet]=Object.fromEntries(rows.map(row=>[row.column,row.target?.join(".")??""]));
    const previous=Object.prototype.hasOwnProperty.call(saved,sheet)?saved[sheet]:undefined;
    if(!previous) continue;
    for(const [target,fields] of Object.entries(previous.entities))
      for(const [field,column] of Object.entries(fields)) choices[sheet][column]=target+"."+field;
    for(const column of previous.ignored) choices[sheet][column]="IGNORE";
    for(const column of previous.deferred) choices[sheet][column]="";
    if(previous.phone) {
      const {column,owners}=previous.phone;
      choices[sheet][column]=typeof owners==="string"?owners:"each";
      if(typeof owners!=="string")phones[sheet]=owners;
    }
    places[sheet]=previous.place_owner;
  }
  return {choices,phones,places};
}

export function needsPlaceOwner(choices:Record<string,string>,phones:RowOwners[string]|undefined){
  const targets=Object.values(choices);
  const actor=targets.some(value=>value.startsWith("AKTØRER.")||value==="actor")
    || (targets.includes("each")&&Object.values(phones??{}).includes("actor"));
  const person=targets.some(value=>value.startsWith("PERSONER.")||value==="person")
    || (targets.includes("each")&&Object.values(phones??{}).includes("person"));
  return actor&&person&&targets.includes("STEDER.original_place_value")&&!targets.includes("STEDER.entity_type")&&!targets.includes("STEDER.entity_source_id");
}

export function buildMapping(source:ImportV2Source|null,sheets:string[],mapping:MappingChoices,phones:RowOwners,places:PlaceOwners) {
  const result:ImportV2Mapping=Object.create(null);
  const issues:MappingChoices=Object.create(null);
  let total=0;
  let used=false;
  for (const sheet of sheets) {
    const choices=mapping[sheet]??{};
    const fields:ImportV2Mapping[string]={entities:{},ignored:[],deferred:[]};
    const errors:Record<string,string>=Object.create(null);
    const targets=Object.values(choices);
    const mappedOwners=phones[sheet]??{};
    const phoneColumns=targets.filter(value=>["each","actor","person"].includes(value));
    for (const row of source?.suggestions[sheet]??[]){
      const {column}=row;
      const choice=choices[column];
      if(!choice) errors[column]="Krever valg";
      else if(choice==="IGNORE") fields.ignored.push(column);
      else if(["each","actor","person"].includes(choice)) {
        if(phoneColumns.length>1)errors[column]="Velg én telefonkolonne";
        const owners=choice==="each"?mappedOwners:choice as "actor"|"person";
        const assigned=typeof owners==="string"?[owners]:Object.values(owners);
        if((assigned.includes("actor")&&targets.includes("AKTØRER.phone"))||
           (assigned.includes("person")&&targets.includes("PERSONER.contact_value"))) errors[column]="Dobbelt felt";
        if(choice==="each" && row.phones?.some(number=>!mappedOwners[number.row])) errors[column]="Velg eier";
        fields.phone={column,owners};
        used=used||assigned.some(owner=>owner!=="omit");
      } else {
        const [target,field]=choice.split(".");
        if (targets.filter(value=>value===choice).length>1)errors[column]="Dobbelt felt";
        if (choice==="STEDER.original_place_value"&&needsPlaceOwner(choices,mappedOwners)){
          if(!places[sheet]) errors[column]="Velg profil";
          else fields.place_owner=places[sheet];
        }
        (fields.entities[target]??={})[field]=column;
        used=true;
      }
    }
    issues[sheet]=errors;
    total+=Object.keys(errors).length;
    result[sheet]=fields;
  }
  return {result,issues,total,complete:Boolean(source&&sheets.length&&used&&!total)};
}
