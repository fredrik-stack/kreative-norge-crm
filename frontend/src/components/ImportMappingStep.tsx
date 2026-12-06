import type {ImportV2Context, ImportV2Source} from "../api";
import {Field} from "./Field";

const CRMFieldLabels: Record<string,string> = {
  name:"Aktørnavn", full_name:"Personnavn", org_number:"Organisasjonsnummer", phone:"Telefon", email:"E-post",
  original_place_value:"Opprinnelig stedsverdi", website:"Nettside", description:"Beskrivelse",
  category:"Hovedkategori", subcategory:"Underkategori", editorial_tags:"Redaksjonelle tags", internal_tags:"Interne tags",
  actor_source_id:"Kilde-ID for aktør", person_source_id:"Kilde-ID for person", role:"Rolle",
  country_code:"Landkode", entity_type:"Profiltype", entity_source_id:"Kilde-ID for profil",
  is_published:"Offentlig profil", publish_contact:"Offentlig kontaktkanal", publish_person:"Offentlig personvisning",
};
const sheetLabels: Record<string,string> = {AKTØRER:"Aktør", PERSONER:"Person", KOBLINGER:"Kobling", STEDER:"Sted"};
function readableField(field:string) {
  return CRMFieldLabels[field] ?? field.replace(/_/g," ");
}
function choiceLabel(value:string) {
  if(value==="DEFER")return "Velg for hver oppføring";
  if(value==="IGNORE")return "Utelatt";
  if(!value)return "Krever valg";
  const [sheet,field]=value.split(".");
  return `${sheetLabels[sheet]??sheet} · ${readableField(field)}`;
}

export function ImportMappingStep({source, context, mapping, selectedSheets, disabled, complete, status, onSheets, onChoice, onSave}:{
  source:ImportV2Source;
  context:ImportV2Context;
  mapping:Record<string,Record<string,string>>;
  selectedSheets:string[];
  disabled:boolean;
  complete:boolean;
  status:string;
  onSheets:(sheets:string[])=>void;
  onChoice:(sheet:string,column:string,value:string)=>void;
  onSave:()=>void;
}){
  const columns=selectedSheets.flatMap(sheet => (source.suggestions[sheet]??[]).map(row=>({sheet,row})));
  const rowCount=selectedSheets.reduce((total,sheet)=>total+source.sheets[sheet].rows_count,0);
  const unresolved=columns.filter(({sheet,row})=>!mapping[sheet]?.[row.column]).length;
  const suggested=columns.filter(({sheet,row})=>row.target?.join(".")===mapping[sheet]?.[row.column]&&Boolean(row.target)).length;
  return <>
    <section className="panel import-mapping-overview">
      <h2>Kolonner i kilden</h2>
      <p>Originale kolonnenavn og råverdier beholdes i importjobben.</p>
      <dl className="import-mapping-counts">
        <div><dt>Innhold</dt><dd>{rowCount} rader</dd></div>
        <div><dt>Sikre forslag</dt><dd>{suggested}</dd></div>
        <div><dt>Krever valg</dt><dd>{unresolved}</dd></div>
      </dl>
    </section>
    <section className="panel import-mapping-columns">
      <h2>Velg ark og felt</h2>
      {Object.entries(source.suggestions).map(([sheet,rows])=>{
        const selected=selectedSheets.includes(sheet);
        const choices=mapping[sheet]??{};
        const firstUncertain=rows.find(row=>row.status==="REQUIRES_CHOICE")?.column;
        const targets=Object.values(choices);
        return <section className="import-mapping-sheet" key={sheet}>
          <label className="import-mapping-sheet-toggle">
            <input type="checkbox" checked={selected} disabled={disabled} onChange={event=>{
              onSheets(event.target.checked?[...selectedSheets,sheet]:selectedSheets.filter(value=>value!==sheet));
            }}/>
            <strong>{sheet}</strong>
            <span className="meta">{source.sheets[sheet].rows_count} rader</span>
          </label>
          {selected&&rows.map(row=>{
            const value=choices[row.column]??"";
            const duplicate=value.includes(".")&&targets.filter(target=>target===value).length>1;
            const needsChoice=!value||duplicate;
            const isSuggested=row.target?.join(".")===value;
            return <details key={row.column} className="import-mapping-row" open={row.column===firstUncertain?true:undefined}>
              <summary>
                <span className="import-mapping-cell">
                  <strong>{row.column}</strong><span className="sr-only"> · </span>
                  <small className="meta">{row.samples.filter(sample=>String(sample).trim()).join(" · ")||"Ingen eksempelverdi"}</small>
                </span>
                <span className="import-mapping-value">{choiceLabel(value)}</span>
                <span className={needsChoice?"import-choice-pill needs-choice":"import-choice-pill"}>
                  {needsChoice?(duplicate?"Dobbelt felt":"Avklar"):isSuggested?"Foreslått":"Valgt"}
                </span>
              </summary>
              <div className="import-mapping-edit">
                {needsChoice&&<p className="meta">{duplicate?"Velg bare én kildekolonne for hvert CRM-felt."
                  :"Velg hvilket felt verdiene tilhører, eller behold dem til gjennomgangen."}</p>}
                <Field label={`Tolk ${row.column}`}>
                  <select value={value} disabled={disabled} onChange={event=>onChoice(sheet,row.column,event.target.value)}>
                    <option value="">Krever valg</option>
                    <option value="IGNORE">Ignorer kolonnen</option>
                    <option value="DEFER">Velg for hver oppføring i gjennomgangen</option>
                    {Object.entries(context.contract?.sheets??{}).map(([target,fields])=><optgroup key={target} label={target}>
                      {fields.map(field=><option key={field} value={target+"."+field}>{readableField(field)}</option>)}
                    </optgroup>)}
                  </select>
                </Field>
              </div>
            </details>;
          })}
        </section>;
      })}
      <div className="import-step-actions">
        <div>
          <p role="status" className="save-status">{status}</p>
          {!complete&&<p className="meta">Velg minst ett ark og avklar alle kolonnene i utvalget.</p>}
        </div>
        <button className="primary-button" type="button" disabled={disabled||!complete} onClick={onSave}>
          Bekreft mapping og fortsett
        </button>
      </div>
    </section>
  </>;
}
