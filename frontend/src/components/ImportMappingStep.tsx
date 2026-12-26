import {useState} from "react";
import type {ImportPhoneOwner,ImportV2Context,ImportV2Source} from "../api";
import {Field} from "./Field";
import {ImportTip} from "./ImportTip";
import {needsPlaceOwner, type MappingChoices,type RowOwners,type PlaceOwners} from "./importMapping";

const CRMFieldLabels: Record<string,string> = {
  name:"Aktørnavn", full_name:"Personnavn", org_number:"Organisasjonsnummer", phone:"Telefon", email:"E-post",
  original_place_value:"Opprinnelig stedsverdi", website:"Nettside", description:"Beskrivelse",
  category:"Hovedkategori", subcategory:"Underkategori", editorial_tags:"Redaksjonelle tags", internal_tags:"Interne tags",
  actor_source_id:"Kilde-ID for aktør", person_source_id:"Kilde-ID for person", role:"Rolle", title:"Tittel",status:"Status",
  country_code:"Landkode", entity_type:"Profiltype", entity_source_id:"Kilde-ID for profil",
  is_published:"Offentlig profil", publish_contact:"Offentlig kontaktkanal", publish_person:"Offentlig personvisning",
  phone_country:"Telefonland",contact_source_id:"Kontakt-ID",contact_type:"Kontakttype",contact_value:"Kontaktverdi",
  contact_primary:"Primærkontakt",contact_country:"Kontaktland",link_source_id:"Kilde-ID for kobling",place_assignment_source_id:"Kilde-ID for stedstilknytning",
  region:"Region",municipality:"Kommune",locality:"Sted",kind:"Stedstype",is_primary:"Primærsted",is_public:"Offentlig sted",provenance:"Kilde",
};
const sheetLabels:Record<string,string>={AKTØRER:"Aktør",PERSONER:"Person",KOBLINGER:"Kobling",STEDER:"Sted"};
const ownerLabels:Record<string,string>={actor:"Aktørtelefon",person:"Persontelefon",each:"Velg for hver oppføring"};
function choiceLabel(value:string){
  if(value==="IGNORE")return "Utelatt";
  if(!value)return "";
  if(ownerLabels[value])return ownerLabels[value];
  const [sheet,field]=value.split(".");
  return [sheetLabels[sheet],CRMFieldLabels[field]??field].join(" · ");
}

function PhoneRows({rows,owners,disabled,onOwner}:{
  rows:{row:number;value:string}[];owners:RowOwners[string];disabled:boolean;
  onOwner:(row:number,owner:ImportPhoneOwner|"")=>void;
}) {
  const [offset,setOffset]=useState(0);
  return <div className="import-row-owners">
    <p className="meta">Velg hvem hvert nummer tilhører. Du kan også utelate enkeltnumre.</p>
    {rows.slice(offset,offset+50).map(({row,value})=><Field key={row} label={`Rad ${row} · ${value}`}>
      <select value={owners[row]??""} disabled={disabled} onChange={event=>onOwner(row,event.target.value as ImportPhoneOwner|"")}>
        <option value="">Velg eier</option><option value="actor">Aktørtelefon</option><option value="person">Persontelefon</option>
        <option value="omit">Utelat nummeret</option>
      </select>
    </Field>)}
    {rows.length>50&&<div className="actions">
      <button type="button" className="ghost-button" disabled={!offset} onClick={()=>setOffset(offset-50)}>Forrige 50</button>
      <span>{offset+1}–{Math.min(rows.length,offset+50)} av {rows.length}</span>
      <button type="button" className="ghost-button" disabled={rows.length<=offset+50} onClick={()=>setOffset(offset+50)}>Neste 50</button>
    </div>}
  </div>;
}

export function ImportMappingStep({source,context,mapping,selectedSheets,disabled,complete,status,issues,total,
  phones,places,onPhone,onPlace,onSheets,onChoice,onSave,resetRules}:{
  source:ImportV2Source; context:ImportV2Context; mapping:MappingChoices; selectedSheets:string[];
  disabled:boolean; complete:boolean; status:string; issues:MappingChoices; total:number;
  phones:RowOwners; places:PlaceOwners;
  onPhone:(sheet:string,row:number,owner:ImportPhoneOwner|"")=>void;
  onPlace:(sheet:string,owner:PlaceOwners[string])=>void;
  onSheets:(sheets:string[])=>void;
  onChoice:(sheet:string,column:string,value:string)=>void;
  onSave:()=>void; resetRules:boolean;
}){
  const columns=selectedSheets.flatMap(sheet=>(source.suggestions[sheet]??[]).map(row=>({sheet,row})));
  const rowCount=selectedSheets.reduce((sum,sheet)=>sum+source.sheets[sheet].rows_count,0);
  const suggested=columns.filter(({sheet,row})=>row.target?.join(".")===mapping[sheet]?.[row.column]&&Boolean(row.target)&&!issues[sheet]?.[row.column]).length;
  const multiple=Object.keys(source.sheets).length>1;
  return <section className="panel import-mapping-columns">
    <div className="import-panel-heading"><h2>Kolonner i kilden</h2>
      {total>0&&<span className="import-choice-pill needs-choice">{total} valg gjenstår</span>}</div>
    <dl className="import-mapping-counts">
      <div><dt>Innhold</dt><dd>{rowCount} rader</dd></div>
      <div><dt>Sikre forslag</dt><dd>{suggested}</dd></div>
      <div><dt>Krever valg</dt><dd>{total}</dd></div>
    </dl>
    {Object.entries(source.suggestions).map(([sheet,rows])=>{
      const selected=selectedSheets.includes(sheet);
      const choices=mapping[sheet]??{};
      return <section className="import-mapping-sheet" key={sheet}>
        {multiple&&<label className="import-mapping-sheet-toggle">
          <input type="checkbox" checked={selected} disabled={disabled} onChange={event=>{
            onSheets(event.target.checked?[...selectedSheets,sheet]:selectedSheets.filter(value=>value!==sheet));
          }}/>
          <strong>{sheet}</strong>
          <span className="meta">{source.sheets[sheet].rows_count} rader</span>
        </label>}
        {selected&&rows.map(row=>{
          const value=choices[row.column]??"";
          const issue=issues[sheet]?.[row.column];
          const isSuggested=row.target?.join(".")===value;
          const region=/^(region|distrikt)$/i.test(row.column);
          return <details key={row.column} className="import-mapping-row">
            <summary>
              <span className="import-mapping-cell">
                <strong>{row.column}</strong><span className="sr-only"> · </span>
                <small className="meta">{row.samples.filter(sample=>String(sample).trim()).join(" · ")||"Ingen eksempelverdi"}</small>
              </span>
              <span className="import-mapping-value">{choiceLabel(value)}</span>
              <span className={issue?"import-choice-pill needs-choice":"import-choice-pill"}>
                {issue??(isSuggested?"✓ Foreslått":"Valgt")}
              </span>
            </summary>
            <div className="import-mapping-edit">
              {issue==="Dobbelt felt"&&<p role="alert">Velg én kildekolonne for hvert CRM-felt.</p>}
              <Field label={`Tolk ${row.column}`}>
                <select value={value} disabled={disabled} onChange={event=>onChoice(sheet,row.column,event.target.value)}>
                  <option value="">Krever valg</option>
                  {row.phones&&Object.entries(ownerLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}
                  {region&&<option value="STEDER.original_place_value">Bruk som sted eller område</option>}
                  <option value="IGNORE">Ignorer kolonnen</option>
                  {(!row.phones||value.includes("."))&&Object.entries(context.contract?.sheets??{}).map(([target,fields])=><optgroup key={target} label={target}>
                    {fields.filter(field=>!region||field!=="original_place_value").map(field=><option key={field} value={target+"."+field}>{CRMFieldLabels[field]??field}</option>)}
                  </optgroup>)}
                </select>
              </Field>
              {value==="each"&&row.phones&&<PhoneRows rows={row.phones} owners={phones[sheet]??{}} disabled={disabled}
                onOwner={(number,owner)=>onPhone(sheet,number,owner)}/>}
              {value==="STEDER.original_place_value"&&<>
                {needsPlaceOwner(choices,phones[sheet])&&<Field label="Hvem gjelder stedet?">
                  <select value={places[sheet]??""} disabled={disabled} onChange={event=>onPlace(sheet,event.target.value as PlaceOwners[string])}>
                    <option value="">Velg profil</option><option value="actor">Aktøren</option><option value="person">Personen</option>
                  </select>
                </Field>}
                <ImportTip>Du kan samle like stedsverdier i Jobbregler og avklare dem i gjennomgangen.</ImportTip>
              </>}
            </div>
          </details>;
        })}
      </section>;
    })}
    {total>0&&<ImportTip>{suggested>0&&"Sikre forslag følger med. "}Åpne de gule radene og avklar feltene før du bekrefter mappingen samlet.</ImportTip>}
    {resetRules&&<p role="alert">Endret mapping nullstiller jobbregler og utelatelser. Kontroller dem på nytt før analyse.</p>}
    <div className="import-step-actions">
      <div>
        <p role="status" className="save-status">{status}</p>
        {!complete&&!total&&<p className="meta">Velg minst ett ark og ett felt som skal brukes.</p>}
      </div>
      <button className="primary-button" type="button" disabled={disabled||!complete} onClick={onSave}>
        Bekreft mapping og fortsett
      </button>
    </div>
  </section>;
}
