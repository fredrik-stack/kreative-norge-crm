import {useState,useEffect,type Dispatch,type SetStateAction} from "react";
import {importMappingColumn,type ImportPhoneOwner,type ImportV2Context,type ImportV2Source,type ImportProfileType,type ImportMappingPreview,type ImportCardSummary,type ImportRowMeaning} from "../api";
import {Field} from "./Field";
import {ImportTip} from "./ImportTip";
import {attendance, ownerKey, placeChoice, suggest, technical, type MappingChoices, type ProfileTypes,type RowOwners,type PlaceOwners} from "./importMapping";

const CRMFieldLabels: Record<string,string> = {
  name:"Aktørnavn", full_name:"Navn på person", org_number:"Organisasjonsnummer", phone:"Telefon", email:"E-post",
  original_place_value:"Sted", website:"Nettside", description:"Beskrivelse",
  category:"Hovedkategori", subcategory:"Underkategori", editorial_tags:"Redaksjonelle tags", internal_tags:"Interne tags",
  actor_source_id:"Kilde-ID for aktør", person_source_id:"Kilde-ID for person", role:"Rolle", title:"Tittel",status:"Status",
  country_code:"Landkode", entity_type:"Profiltype", entity_source_id:"Kilde-ID for profil",
  is_published:"Offentlig profil", publish_contact:"Offentlig kontaktkanal", publish_person:"Offentlig personvisning",
  phone_country:"Telefonland",contact_source_id:"Kontakt-ID",contact_type:"Kontakttype",contact_value:"Kontaktverdi",
  contact_primary:"Primærkontakt",contact_country:"Kontaktland",link_source_id:"Kilde-ID for kobling",place_assignment_source_id:"Kilde-ID for stedstilknytning",
  region:"Fylke",municipality:"Kommune",locality:"Sted",kind:"Stedstype",is_primary:"Primærsted",is_public:"Offentlig sted",provenance:"Kilde",
};
const sheetLabels:Record<string,string>={AKTØRER:"Aktør",PERSONER:"Person",KOBLINGER:"Kobling",STEDER:"Sted"};
const ownerLabels:Record<string,string>={each:"Velg telefon per rad",eachEmail:"Velg e-post per rad"};
const ruleNames:Record<string,string> = {category:"hovedkategori",subcategory:"underkategori",phone_country:"telefonland",
  editorial_tags:"redaksjonelle tags",internal_tags:"interne tags",place_mode:"stedsavklaring",missing_place:"sted",enrichment:"berikelse"};
type LoadedRows = Record<string,{row:number;value:string}[]>;
type SetLoaded = Dispatch<SetStateAction<LoadedRows>>;

function counts(data:Record<string,number>){
  return [data.person+(data.person===1?" person":" personer"),data.actor+(data.actor===1?" aktør":" aktører"),
    data.link+(data.link===1?" kobling":" koblinger"),data.place+(data.place===1?" stedstilknytning":" stedstilknytninger")].join(" · ");
}
export function GroupPreview({summary}:{summary:ImportCardSummary & {counts:Record<string,number>;contacts?:number}}){
  const {main_cards,counts:data,link_example:example}=summary;
  return <>
    <p><strong>{counts(data)}</strong>{summary.contacts!==undefined&&<> · {summary.contacts} personkontakter</>}
      {main_cards!==undefined&&<> · {main_cards} hovedkort</>}</p>
    {example?.person&&example.actor&&<p className="meta">{example.person} er kontaktperson hos {example.actor}.</p>}
    {data.actor>0&&data.person>0&&!data.link&&<p role="alert">Ingen koblinger mellom aktører og personer. Kontroller at profilene skal stå hver for seg.</p>}
  </>;
}
function Consequences({preview}:{preview:ImportMappingPreview}){
  return <div aria-live="polite">
    {preview.correction&&!preview.unchanged&&<p className="meta">Lagret nå · {counts(preview.before)}</p>}
    <GroupPreview summary={preview}/>
    {preview.correction&&!preview.unchanged&&<ImportTip title="Ny revisjon i samme jobb">
      <span>Kilden og tidligere valg blir i historikken. {preview.retained_rules} jobbregler videreføres.</span>
      {preview.removed_rules.length>0&&<span> Kontroller på nytt — {preview.removed_rules.map(field=>ruleNames[field]??field).join(", ")}.</span>}
      {preview.removed_exclusions>0&&<span> {preview.removed_exclusions} utelatelser må velges på nytt.</span>}
      {preview.new_selection&&<span> Kontroller utvalget på nytt. Hele jobben blir valgt.</span>}
      {preview.analyzed&&<span> Start analysen på nytt etter kontroll av jobbreglene. Gjennomgang av {preview.reviewed} kandidater og {preview.images} bildevalg må bekreftes på nytt. Du kan hente feltvalg som fortsatt stemmer.</span>}
    </ImportTip>}
  </div>;
}
function choiceLabel(value:string){
  if(value==="IGNORE")return "Utelatt";
  if(!value)return "";
  if(ownerLabels[value])return ownerLabels[value];
  const [sheet,field]=value.split(".");

  return [sheetLabels[sheet],CRMFieldLabels[field]??field].join(" · ");
}

function ContactRows({tenant,job,sheet,column,rows,owners,disabled,onOwner,email,setLoaded}:{
  tenant:number;job:number;sheet:string;column:string;email:boolean;setLoaded:SetLoaded;
  rows?:{row:number;value:string}[];owners:RowOwners[string];disabled:boolean;
  onOwner:(row:number,owner:ImportPhoneOwner|"")=>void;
}) {
  const [offset,setOffset]=useState(0);
  const [retry,setRetry]=useState(0);
  const [failed,setFailed]=useState(false);
  useEffect(()=>{
    if(rows)return;
    const controller=new AbortController();
    setFailed(false);
    void importMappingColumn(tenant,job,sheet,column,controller.signal).then(result=>{
      if(!controller.signal.aborted)setLoaded(old=>({...old,[ownerKey(sheet,column)]:result.values}));
    }).catch(()=>{if(!controller.signal.aborted)setFailed(true);});
    return ()=>controller.abort();
  },[tenant,job,sheet,column,rows,setLoaded,retry]);
  if(!rows)return failed?<button type="button" className="ghost-button" onClick={()=>setRetry(i=>i+1)}>Hent kontaktverdier på nytt</button>
    :<p role="status">Henter kontaktverdier …</p>;
  return <div className="import-row-owners">
    <p className="meta">Velg hvem hver opplysning tilhører. Enkeltrader kan utelates.</p>
    {rows.slice(offset,offset+50).map(({row,value})=><Field key={row} label={`Rad ${row} · ${value}`}>
      <select value={owners[row]??""} disabled={disabled} onChange={event=>onOwner(row,event.target.value as ImportPhoneOwner|"")}>
        <option value="">Velg eier</option><option value="actor">Aktøren</option><option value="person">Personen</option>
        <option value="omit">{email?"Utelat e-postadressen":"Utelat nummeret"}</option>
      </select>
    </Field>)}
    {rows.length>50&&<div className="actions">
      <button type="button" className="ghost-button" disabled={!offset} onClick={()=>setOffset(offset-50)}>Forrige 50</button>
      <span>{offset+1}–{Math.min(rows.length,offset+50)} av {rows.length}</span>
      <button type="button" className="ghost-button" disabled={rows.length<=offset+50} onClick={()=>setOffset(offset+50)}>Neste 50</button>
    </div>}
  </div>;
}

export function ImportMappingStep({source,context,mapping,selectedSheets,disabled,complete,status,issues,total,meanings,onMeaning,
  phones,places,onPhone,onPlace,onSheets,onChoice,onSave,tenant,job,profiles,onProfile,preview,problem,
  retry,loadedRows,setLoaded,onCancel,checking}:{
  source:ImportV2Source; context:ImportV2Context; mapping:MappingChoices; selectedSheets:string[];
  disabled:boolean; complete:boolean; checking:boolean; status:string; issues:MappingChoices; total:number;
  phones:RowOwners; places:PlaceOwners;
  meanings:Record<string,ImportRowMeaning>;onMeaning:(sheet:string,value:ImportRowMeaning)=>void;
  tenant:number;job:number;profiles:ProfileTypes;onProfile:(sheet:string,profile:ImportProfileType)=>void;
  preview?:ImportMappingPreview;problem?:string;retry:()=>void;loadedRows:LoadedRows;setLoaded:SetLoaded;onCancel?:()=>void;
  onPhone:(key:string,row:number,owner:ImportPhoneOwner|"")=>void;
  onPlace:(sheet:string,owner:PlaceOwners[string])=>void;
  onSheets:(sheets:string[])=>void;
  onChoice:(sheet:string,column:string,value:string)=>void;
  onSave:()=>void;
}){
  const [advanced,setAdvanced]=useState<Record<string,boolean>>({});
  const columns=selectedSheets.flatMap(sheet=>(source.suggestions[sheet]??[]).map(row=>({sheet,row})));
  const rowCount=selectedSheets.reduce((sum,sheet)=>sum+source.sheets[sheet].rows_count,0);
  const suggested=columns.filter(({sheet,row})=>suggest(row,profiles[sheet])===mapping[sheet]?.[row.column]&&Boolean(mapping[sheet]?.[row.column])&&!issues[sheet]?.[row.column]).length;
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
      const profile=profiles[sheet];
      const place=placeChoice(choices,profile);
      const actor=rows.find(row=>choices[row.column]==="AKTØRER.name");
      const person=rows.find(row=>choices[row.column]==="PERSONER.full_name");
      const pair=actor?.samples.findIndex((name,index)=>name.trim()&&person?.samples[index]?.trim())??-1;
      const linked=meanings[sheet]?.link_rows;
      return <section className="import-mapping-sheet" key={sheet}>
        {multiple&&<label className="import-mapping-sheet-toggle">
          <input type="checkbox" checked={selected} disabled={disabled} onChange={event=>{
            onSheets(event.target.checked?[...selectedSheets,sheet]:selectedSheets.filter(value=>value!==sheet));
          }}/>
          <strong>{sheet}</strong>
          <span className="meta">{source.sheets[sheet].rows_count} rader</span>
        </label>}
        {selected&&<Field label={"Hva inneholder fanen "+sheet+"?"}>
          <select value={profile??""} disabled={disabled} onChange={event=>onProfile(sheet,event.target.value as ImportProfileType)}>
            <option value="" disabled>Velg profiltype</option>
            <option value="person">Bare personer</option><option value="actor">Bare aktører</option><option value="mixed">Både aktører og personer</option>
          </select>
          <span className="meta">{profile&&profile===source.sheets[sheet].suggested_profile?"Foreslått ut fra kolonnenavn. ":""}
            {!profile?"Navn eller kontakt alene viser ikke hvem listen gjelder.":profile==="mixed"?
              "Velg hvem telefon, e-post og sted tilhører.":profile==="person"?"Telefon, e-post og sted følger personen.":"Telefon, e-post og sted følger aktøren."}</span>
        </Field>}
        {selected&&profile==="mixed"&&<Field label={"Hva betyr hver rad i "+sheet+"?"}>
          <select value={linked===undefined?"":linked?"linked":"independent"} disabled={disabled}
            onChange={event=>onMeaning(sheet,{link_rows:event.target.value==="linked"})}>
            <option value="" disabled>Velg hvordan raden skal tolkes</option>
            <option value="linked">Aktører med kontaktpersoner</option>
            <option value="independent">Uavhengige aktører og personer</option>
          </select>
          {linked===false?<span className="meta">Aktører og personer får separate kort. Ingen koblinger opprettes.</span>:
            <span className="meta">{linked===undefined&&actor&&person?"Forslag · Aktører med kontaktpersoner. ":""}
              Hver rad knytter kontaktpersonen til aktøren på samme rad.
              {pair>=0&&<> {person?.samples[pair]} blir kontaktperson hos {actor?.samples[pair]}.</>}</span>}
        </Field>}
        {selected&&rows.map(row=>{
          const value=choices[row.column]??"";
          const issue=issues[sheet]?.[row.column];
          const isSuggested=Boolean(value)&&suggest(row,profile)===value;
          const mixed=profile==="mixed";
          const email=row.channel==="EMAIL";
          const ownerChoice=mixed&&(row.channel||row.phones);
          const key=ownerKey(sheet,row.column);
          const more=advanced[key]||value.includes(".")&&technical(value.split(".")[1]);
          const type=email?"email":"phone";
          const example=ownerChoice?row.samples.findIndex(sample=>String(sample).trim()):-1;
          const region=/^(region|distrikt)$/i.test(row.column);
          return <details key={row.column} className="import-mapping-row">
            <summary>
              <span className="import-mapping-cell">
                <strong>{row.column}</strong><span className="sr-only"> · </span>
                <small className="meta">{row.samples.filter(sample=>String(sample).trim()).join(" · ")||"Ingen eksempelverdi"}</small>
              </span>
              <span className="import-mapping-value">{attendance(row.column)?"Påmeldingsvalg · utelatt":
                !profile&&value.startsWith("PERSONER.contact_")?"Person · Kontroller kontakt":choiceLabel(value)}</span>
              <span className={issue?"import-choice-pill needs-choice":"import-choice-pill"}>
                {issue??(isSuggested?"✓ Foreslått":"Valgt")}
              </span>
            </summary>
            <div className="import-mapping-edit">
              {issue==="Dobbelt felt"&&<p role="alert">Velg én kildekolonne for hvert CRM-felt.</p>}
              {!profile?<p className="meta">Velg profiltype for fanen først.</p>:attendance(row.column)?
                <p className="meta">Påmeldingsvalg brukes ikke som bosted eller Musikkontor.</p>:<>
              {example>=0&&<p className="meta">{[
                row.samples[example],person?.samples[example]&&"Person · "+person.samples[example],
                actor?.samples[example]&&"Aktør · "+actor.samples[example],
              ].filter(Boolean).join(" — ")}</p>}
              <Field label={ownerChoice?email?"Hvem tilhører e-postadressen?":"Hvem tilhører telefonnummeret?":`Tolk ${row.column}`}>
                <select value={value} disabled={disabled} aria-label={ownerChoice?"Tolk "+row.column+" · "+(email?"Hvem tilhører e-postadressen?":"Hvem tilhører telefonnummeret?"):undefined}
                  onChange={event=>{
                    if(event.target.value==="advanced")setAdvanced(old=>({...old,[key]:true}));
                    else onChoice(sheet,row.column,event.target.value);
                  }}>
                  <option value="">Krever valg</option>
                  {ownerChoice&&<>
                    <option value={"PERSONER."+type}>Personen</option>
                    <option value={"AKTØRER."+type}>Aktøren</option>
                    <option value={email?"eachEmail":"each"}>Avklar per rad</option>
                  </>}
                  {region&&<option value="STEDER.original_place_value">Bruk som sted eller område</option>}
                  <option value="IGNORE">Ignorer kolonnen</option>
                  {!ownerChoice&&mixed&&<><option value="each">Telefon · avklar per rad</option><option value="eachEmail">E-post · avklar per rad</option></>}
                  {!ownerChoice&&Object.entries(context.contract?.sheets??{}).map(([target,fields])=>{
                    if(target==="KOBLINGER"&&mixed&&linked===false&&!value.startsWith("KOBLINGER."))return null;
                    if(profile==="actor"&&["PERSONER","KOBLINGER"].includes(target)||profile==="person"&&["AKTØRER","KOBLINGER"].includes(target))return null;
                    const basic=fields.filter(field=>(more||!technical(field))&&(!region||field!=="original_place_value"));
                    if(target==="PERSONER")basic.push("email","phone");
                    return <optgroup key={target} label={target==="PERSONER"?"Personer":target==="AKTØRER"?"Aktører":sheetLabels[target]}>
                      {basic.map(field=><option key={field} value={target+"."+field}>{CRMFieldLabels[field]??field}</option>)}
                    </optgroup>;
                  })}
                  {!ownerChoice&&!more&&<option value="advanced">Vis avanserte felt …</option>}
                </select>
              </Field>
              {advanced[key]&&<p className="meta">Avanserte felt er tilgjengelige i listen.</p>}
              {(value==="each"||value==="eachEmail")&&<ContactRows tenant={tenant} job={job} sheet={sheet} column={row.column}
                rows={row.phones??loadedRows[key]} owners={phones[key]??{}} disabled={disabled} email={value==="eachEmail"} setLoaded={setLoaded}
                onOwner={(number,owner)=>onPhone(key,number,owner)}/>}
              {row.column===place&&<Field label="Hvem gjelder stedet?">
                <select value={places[sheet]??""} disabled={disabled} onChange={event=>onPlace(sheet,event.target.value as PlaceOwners[string])}>
                  <option value="">Velg profil</option><option value="actor">Aktøren</option><option value="person">Personen</option>
                </select>
              </Field>}
              {value==="STEDER.original_place_value"&&<ImportTip>Du kan samle like stedsverdier i Jobbregler og avklare dem i gjennomgangen.</ImportTip>}
              </>}
            </div>
          </details>;
        })}
      </section>;
    })}
    {total>0&&<ImportTip>{suggested>0&&"Sikre forslag følger med. "}Åpne de gule radene og avklar feltene før du bekrefter mappingen samlet.</ImportTip>}
    {!!preview?.row_groups?.length&&<fieldset disabled={disabled}>
      <legend>Flere rader med samme navn uten kilde-ID</legend>
      <p className="meta">Kontroller navn og rader før du samler opplysningene. Behold navnebrødre hver for seg.</p>
      {preview.row_groups.map(group=>{
        const meaning=meanings[group.sheet];
        const answer=meaning.row_groups?.[group.key];
        return <Field key={ownerKey(group.sheet,group.key)} label={group.name+" · "+group.sheet+" · rad "+group.rows.join(", ")}>
          <select value={answer===undefined?"":answer?"same":"different"} onChange={event=>onMeaning(group.sheet,{
            link_rows:true,row_groups:{...meaning.row_groups,[group.key]:event.target.value==="same"}})}>
            <option value="" disabled>Velg om radene hører sammen</option>
            <option value="different">Behold som separate profiler</option>
            <option value="same">{group.kind==="actor"?"Samme aktør":"Samme person"}</option>
          </select>
        </Field>;
      })}
    </fieldset>}
    {preview&&<Consequences preview={preview}/>}
    {problem&&<p role="alert" className="form-error">{problem} <button className="ghost-button" type="button" onClick={retry}>Kontroller igjen</button></p>}
    <div className="import-step-actions">
      <div>
        <p role="status" className="save-status">{status}</p>
        {checking&&<p role="status" className="meta">Kontrollerer feltvalg …</p>}
        {!preview&&!checking&&!problem&&!total&&<p className="meta">Velg minst ett ark og ett felt som skal brukes.</p>}
      </div>
      {onCancel&&<button type="button" className="ghost-button" disabled={disabled} onClick={onCancel}>Tilbake til gjennomgang uten endring</button>}
      <button className="primary-button" type="button" disabled={disabled||!complete} onClick={onSave}>
        {preview?.correction&&!preview.unchanged?"Bekreft ny revisjon og fortsett":"Bekreft mapping og fortsett"}
      </button>
    </div>
  </section>;
}
