import {ImportCountry} from "./ImportCountry";
import {useEffect, useRef, useState} from "react";
import {
  ApiError, createPlace, getPlaceAdvice, getPlaceContext, readBackPlace, searchPlaces,
  type ImportPlaceRelation, type ImportReviewCommand, type ImportReviewDetail, type ImportV2Context, type PlaceRecord, type PlaceSource,
} from "../api";
import {ImportTip} from "./ImportTip";
import {Field} from "./Field";

const placeKinds: Record<string, string> = {LOCALITY:"Tettsted/sted", CITY:"By", MUNICIPALITY:"Kommune", REGION:"Region/fylke", COUNTRY:"Land", TERRITORY:"Territorium", OTHER:"Annet sted"};
type Change = (command:ImportReviewCommand)=>Promise<boolean>;
type Editing = (key:string,dirty:boolean,saving:boolean)=>void;

export function placeLabel(item:PlaceRecord) {
  return Array.from(new Set([item.name, placeKinds[item.kind]??item.kind,
    item.municipality, item.region, item.country_code].filter(Boolean))).join(" · ");
}

export function ReviewPlaceChoice({tenantId, detail, disabled, change, onEditing, relation, optional}: {
  relation?:ImportPlaceRelation; optional?:boolean;
  tenantId:number; detail:ImportReviewDetail; disabled:boolean; change:Change; onEditing:Editing;
}) {
  const fields:Record<string,unknown> = optional ? {} : relation?.fields ?? detail.candidate.fields;
  const editingKey=relation ? "place-"+relation.ordinal : "place";
  const [query, setQuery] = useState(String(relation?.query ?? fields.original_place_value ?? fields.locality ?? fields.municipality ?? ""));
  const [country, setCountry] = useState(String(fields.country_code ?? ""));
  const [kind, setKind] = useState(String(fields.kind ?? "LOCALITY"));
  const [region, setRegion] = useState(String(fields.region ?? ""));
  const [municipality, setMunicipality] = useState(String(fields.municipality ?? ""));
  const [options, setOptions] = useState<PlaceRecord[]>([]);
  const [official, setOfficial] = useState<PlaceSource[]>([]);
  const [countries, setCountries] = useState<Record<string,string>>({});
  const [canCreate, setCanCreate] = useState(false);
  const [hasAdvice, setHasAdvice] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [manual, setManual] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const mounted=useRef(false);
  useEffect(()=>{
    mounted.current=true;
    return ()=>{mounted.current=false;onEditing(editingKey,false,false);};
  },[onEditing,editingKey]);
  useEffect(()=>onEditing(editingKey,manual||confirmed,busy),[onEditing,editingKey,manual,confirmed,busy]);
  useEffect(() => {
    let active = true;
    getPlaceContext(tenantId).then(value => { if(active) {
      setCanCreate(value.enabled && value.can_create);
      setHasAdvice(Boolean(value.geographic_suggestions));
    }}).catch(() => {});
    return () => { active = false; };
  }, [tenantId]);
  const place = detail.review.decisions.place;
  useEffect(()=>{
    let active=true;
    setSuggestions([]);
    if(hasAdvice&&place?.place_id) void getPlaceAdvice(tenantId,[place.place_id],tenantId)
      .then(info=>{if(active) setSuggestions(info.suggestions.map(item=>item.name));}).catch(()=>{});
    return()=>{active=false;};
  },[tenantId,hasAdvice,place?.place_id]);

  function resetResults(){
    setOptions([]);setOfficial([]);setError("");setConfirmed(false);
  }
  async function search() {
    setBusy(true);
    setError("");
    try {
      const result = await searchPlaces(tenantId, query, country);
      setOptions(result.places);
      if(!result.places.length)setError("Ingen aktive treff. Prøv et annet navn eller velg et felles sted.");
      setOfficial(result.sources);
      setCountries(result.countries);
    } catch { setError("Kunne ikke søke etter steder. Kontroller tilgang og landvalg."); }
    finally { setBusy(false); }
  }
  async function select(record: PlaceRecord) {
    if (!mounted.current) return false;
    if (record.revision === undefined) { setError("Stedets gjeldende revisjon mangler. Søk på nytt."); return false; }
    const saved=await change({type:"PLACE", mode:"SELECT", place_id:record.id, place_revision:record.revision});
    if (saved && mounted.current) {setManual(false);setConfirmed(false);}
    return saved;
  }
  async function create(source?: PlaceSource) {
    if (!confirmed || !canCreate) return;
    const operationId = crypto.randomUUID();
    const payload = source
      ? {confirmation_token: source.confirmation_token}
      : {manual: {name:query, country_code:country, region, municipality, locality:kind === "LOCALITY" ? query : "", kind, confirmed:true}};
    setBusy(true);
    setError("");
    try {
      const result = await createPlace(tenantId, {...payload, operation_id:operationId});
      setOptions(list => [result.place, ...list.filter(item => item.id !== result.place.id)]);
      await select(result.place);
    } catch (failure) {
      if (!(failure instanceof ApiError) || failure.status >= 500) {
        try {
          const receipt = await readBackPlace(tenantId, operationId);
          if (receipt.committed && receipt.current && receipt.place) { await select(receipt.place); return; }
        } catch { /* Keep the confirmed proposal visible for operator read-back. */ }
      }
      setError("Stedet kunne ikke bekreftes. Søk etter et eksisterende sted før du prøver igjen.");
    } finally {
      setBusy(false);
      setConfirmed(false);
    }
  }
  return <div className="import-review-fields">
    <Field label={optional?"Legg til sted":"Søk etter sted"}><input data-review-field="original_place_value" value={query} maxLength={100} disabled={disabled||busy}
      onKeyDown={e=>{if(e.key==="Enter"&&query.trim()){e.preventDefault();void search();}}}
      onChange={e=>{setQuery(e.target.value);resetResults();}}/></Field>
    <Field label="Land">
      {Object.keys(countries).length ? <select value={country} disabled={disabled||busy} onChange={e=>{setCountry(e.target.value);resetResults();}}>
        <option value="">Velg land</option>{Object.entries(countries).map(([code,name])=><option key={code} value={code}>{name}</option>)}
      </select> : <input value={country} maxLength={2} placeholder="NO" disabled={disabled||busy} onChange={e=>{setCountry(e.target.value.toUpperCase());resetResults();}}/>}
    </Field>
    <div className="actions">
      <button type="button" className="ghost-button" disabled={disabled||busy||!query.trim()} onClick={()=>void search()}>Søk etter steder</button>
      {!optional && <button type="button" className="ghost-button" disabled={disabled||busy} aria-pressed={place?.mode==="OMIT"}
        onClick={async ()=>{
          if(await change({type:"PLACE",mode:"OMIT",place_id:null,place_revision:null})) {setManual(false);setConfirmed(false);}
        }}>Utelat stedsopplysningen</button>}
      {canCreate && <button type="button" className="ghost-button" disabled={disabled||busy}
        aria-expanded={manual} onClick={()=>{setManual(!manual);setConfirmed(false);}}>Nytt felles sted</button>}
    </div>
    {place?.mode==="SELECT" && <p role="status">Stedet er valgt for denne kandidaten.</p>}
    {suggestions.length>0&&<p className="meta">Rådgivende Musikkontor · {suggestions.join(", ")}. Jobbens valgte Musikkontor gjelder.</p>}
    {error && <p role="alert" className="form-error">{error}</p>}
    {options.map(item=><button type="button" key={item.id} className="ghost-button" disabled={disabled||busy}
      aria-pressed={place?.place_id===item.id} onClick={()=>select(item)}>{placeLabel(item)}</button>)}
    {(manual||official.some(item=>item.confirmation_token)&&canCreate) && <>
      <ImportTip>Selve stedet lagres straks i det felles registeret. Profilen knyttes til stedet ved fullføring.</ImportTip>
      <label><input type="checkbox" checked={confirmed} disabled={disabled||busy} onChange={e=>setConfirmed(e.target.checked)}/>
        Jeg bekrefter at stedet lagres i det felles registeret og kan gjenbrukes i andre jobber.
      </label>
      {official.filter(item=>item.confirmation_token).map(item=><button type="button" key={item.external_id}
        className="ghost-button" disabled={disabled||busy||!confirmed} onClick={()=>void create(item)}>
        Bruk sted fra {item.namespace} · {item.name} · {item.municipality}
      </button>)}
      {manual && <>
        <Field label="Stedstype"><select value={kind} disabled={disabled||busy} onChange={e=>{setKind(e.target.value);setConfirmed(false);}}>
          {Object.entries(placeKinds).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></Field>
        <Field label="Region"><input value={region} disabled={disabled||busy} onChange={e=>{setRegion(e.target.value);setConfirmed(false);}}/></Field>
        <Field label="Kommune"><input value={municipality} disabled={disabled||busy} onChange={e=>{setMunicipality(e.target.value);setConfirmed(false);}}/></Field>
        <button type="button" className="primary-button" disabled={disabled||busy||!confirmed||!query.trim()||country.length!==2}
          onClick={()=>void create()}>Opprett eller gjenbruk felles sted</button>
      </>}
    </>}
  </div>;
}

type ContactDraft={text:string;command:ImportReviewCommand};
type ContactProps={
  detail:ImportReviewDetail;context:ImportV2Context;disabled:boolean;locked:boolean;change:Change;
  drafts:Record<string,ContactDraft>;writing?:string;
  stage:(key:string,entry:ContactDraft|null,ordinal:number)=>void;
};
type ContactKind="EMAIL"|"PHONE";
type ContactRow={
  key:string;kind:ContactKind;
  source?:Record<string,unknown>;
  existing?:ImportReviewDetail["existing_contacts"][number];
};
const newRow=(kind:ContactKind):ContactRow=>({key:"new:"+crypto.randomUUID().replace(/-/g,""),kind});
const kindOf=(value:unknown):ContactKind=>value==="PHONE"?"PHONE":"EMAIL";
const contactLabel=(kind:ContactKind)=>kind==="PHONE"?"Telefon":"E-post";

export function ReviewContactChoices(props:ContactProps){
  // A shared profile can also occur on another actor card. Only the parent
  // draft buffer holds typed values. Remount the blank slots for each person.
  return <ContactRows key={props.detail.analysis_id+":"+props.detail.review.ordinal} {...props}/>;
}

function ContactRows(props:ContactProps){
  const {detail,drafts,disabled}=props;
  const saved=detail.review.decisions.contacts??{};
  const prefix=detail.review.ordinal+":contact:";
  const [defaults]=useState(()=>[newRow("EMAIL"),newRow("PHONE")]);
  const [extra,setExtra]=useState<ContactRow[]>([]);
  const [initial]=useState(()=>Object.keys(saved).filter(key=>key.startsWith("new:")));
  const [emptyKinds,setEmptyKinds]=useState<Record<string,ContactKind|undefined>>({});
  const rows:ContactRow[]=[
    ...detail.candidate.contacts.map(source=>{
      const key="source:"+source.contact_source_id;
      const kind=kindOf(drafts[prefix+key]?.command.kind??emptyKinds[key]??saved[key]?.kind??source.contact_type);
      return {key,kind,source};
    }),
    ...detail.existing_contacts.map(existing=>({key:"existing:"+existing.id,kind:kindOf(existing.type),existing})),
  ];
  const manual=new Map<string,ContactRow>();
  for(const [key,choice] of Object.entries(saved)){
    if(key.startsWith("new:"))manual.set(key,{key,kind:kindOf(choice.kind)});
  }
  for(const [key,draft] of Object.entries(drafts)){
    if(key.startsWith(prefix+"new:"))manual.set(key.slice(prefix.length),{key:key.slice(prefix.length),kind:kindOf(draft.command.kind)});
  }
  for(const row of extra)manual.set(row.key,row);
  // JSON object order can change after a round trip. Keep the current
  // input in place even if the server sorts the new keys differently.
  const order=new Set([...initial,...defaults.map(row=>row.key),...extra.map(row=>row.key),...manual.keys()]);
  for(const key of order){
    const row=manual.get(key);
    if(row)rows.push(row);
  }
  const visible=(r:ContactRow)=>!["OMIT","REMOVE"].includes(saved[r.key]?.mode??"");
  for(const row of defaults){
    if(!rows.some(r=>visible(r)&&r.kind===row.kind))rows.push(row);
  }
  const activePrimary=(kind:ContactKind)=>rows.find(r=>visible(r)&&r.kind===kind&&saved[r.key]?.primary)
    ??rows.find(r=>r.kind===kind&&visible(r)&&r.existing?.is_primary&&!saved[r.key]);
  const groups=defaults.map(({kind})=>{
    const items=rows.filter(row=>row.kind===kind);
    return {kind,items,active:items.filter(visible),primary:activePrimary(kind)?.key};
  });
  // A different tab may remove a CRM contact while this tab is editing
  // it. Do not show its old value or let a hidden draft lock the card.
  const present=new Set(rows.map(row=>row.key));
  const editable=new Set(rows.filter(visible).map(row=>prefix+row.key));
  const hiddenDrafts=Object.keys(drafts).filter(k=>k.startsWith(prefix)&&!editable.has(k));
  const missing=Object.keys(saved).filter(k=>k.startsWith("existing:")&&!present.has(k));
  return <div className="import-review-core">
    {groups.map(({kind,items,active,primary})=><div key={kind}>
      {items.map((row,index)=><ContactInput key={row.key} {...props} row={row} draftKey={prefix+row.key}
        label={contactLabel(kind)+(index?" "+(index+1):"")} multiple={active.length>1}
        setEmptyKind={kind=>setEmptyKinds(old=>({...old,[row.key]:kind}))}
        selectedPrimary={primary}
        removeBlank={()=>setExtra(previous=>previous.filter(item=>item.key!==row.key))}/>)}
    </div>)}
    <div className="actions">
      {hiddenDrafts.map(k=><div key={k} data-contact-draft={k}>
        <p role="alert">Kontakten er ikke lenger tilgjengelig. Endringen kan ikke lagres.</p>
        <button type="button" className="ghost-button" disabled={disabled||props.writing===k}
          onClick={()=>props.stage(k,null,detail.review.ordinal)}>Forkast endringen for den fjernede kontakten</button>
      </div>)}
      {missing.map(key=><button key={key} type="button" className="ghost-button" disabled={props.locked}
        onClick={()=>props.change({type:"CONTACT_CLEAR",key})}>Fjern valget for en utilgjengelig kontakt</button>)}
      {groups.map(({kind,active})=>active.length>0&&active.every(r=>r.source||r.existing||saved[r.key]||drafts[prefix+r.key])&&
        <button key={kind} type="button" className="ghost-button" disabled={disabled}
          onClick={()=>{const row=newRow(kind);setExtra(old=>[...old,row]);}}>
          {kind==="PHONE"?"Legg til telefon":"Legg til e-post"}
        </button>)}
    </div>
  </div>;
}

function ContactInput({row,draftKey,label,multiple,selectedPrimary,removeBlank,setEmptyKind,detail,context,disabled,locked,change,drafts,stage,writing}:ContactProps&{
  row:ContactRow;draftKey:string;label:string;multiple:boolean;selectedPrimary?:string;removeBlank:()=>void;
  setEmptyKind:(kind?:ContactKind)=>void;
}){
  const {source,existing,key}=row;
  const saved=detail.review.decisions.contacts?.[key];
  const pending=drafts[draftKey]?.command;
  const [confirmRemove,setConfirmRemove]=useState(false);
  const [blank,setBlank]=useState(false);
  const sourceId=source?String(source.contact_source_id):null;
  const original=String(source?.contact_value??existing?.value??"");
  const stored=String(saved?.raw??original);
  const kind=row.kind;
  const value=blank?"":String(pending?.value??stored);
  const needsCountry=kind==="PHONE"&&!!value.trim()&&!value.trim().startsWith("+");
  const fallback=String(source?.contact_country||existing?.normalization_region||detail.candidate.fields.phone_country||"");
  const country=String(pending?.country??saved?.country??fallback);
  const primary=Boolean(pending?.primary??(selectedPrimary?selectedPrimary===key:saved?.primary??source?.contact_primary??existing?.is_primary));
  const conflict=!!source&&(!!source.conflicts||!["EMAIL","PHONE"].includes(String(source.contact_type)));
  const ordinal=detail.review.ordinal;
  function edit(update:{value?:string;country?:string;primary?:boolean;kind?:ContactKind}){
    const next={kind,value,country,primary,...update};
    if(conflict)setEmptyKind(!next.value.trim()?next.kind:undefined);
    const national=next.kind==="PHONE"&&!next.value.trim().startsWith("+");
    setBlank(!next.value.trim()&&!!stored);
    const command:ImportReviewCommand={
      type:"CONTACT",source_id:sourceId,contact_id:existing?.id??null,mode:"USE",
      ...next,country:national?next.country:"",
      ...(existing?{expected_stamp:existing.stamp}:{}),
      ...(!source&&!existing?{draft_key:key}:{}),
    };
    stage(draftKey,next.value.trim()?{text:next.value,command}:null,ordinal);
  }
  function clear(){
    setBlank(false);
    setEmptyKind(undefined);
    stage(draftKey,null,ordinal);
  }
  function restore(){
    void change({type:"CONTACT_CLEAR",key});
  }
  function exclude(mode:"OMIT"|"REMOVE"){
    void change({type:"CONTACT",mode,source_id:sourceId,contact_id:existing?.id??null,
      kind,value:"",country:"",primary:false,...(existing?{expected_stamp:existing.stamp,remove_confirmed:true}:{})});
  }
  if(saved?.mode==="OMIT"||saved?.mode==="REMOVE")return <div className="import-review-field">
    <p>{saved.mode==="REMOVE"?"Fjernes ved fullføring":"Utelatt"} · {original}</p>
    <button type="button" className="ghost-button" disabled={locked} onClick={restore}>Ta med igjen</button>
  </div>;
  return <div className="import-review-field" data-contact-source={sourceId??undefined} data-contact-draft={draftKey}>
    {conflict&&<Field label="Kontakttype"><select value={kind} disabled={disabled}
      onChange={e=>edit({kind:kindOf(e.target.value)})}><option value="EMAIL">E-post</option><option value="PHONE">Telefon</option></select></Field>}
    <Field label={label}>
      <input type={kind==="PHONE"?"tel":"email"} value={value} maxLength={255} disabled={disabled}
        autoComplete="off" data-review-field={kind==="PHONE"?"phone":"contact_value"}
        onChange={e=>edit({value:e.target.value})} onBlur={()=>setBlank(false)}/>
    </Field>
    {multiple&&existing&&<p className="meta">Fra CRM</p>}
    {multiple&&source&&<p className="meta">Fra kilden</p>}
    {blank&&<p className="meta">En tom verdi beholder den lagrede opplysningen.</p>}
    {needsCountry&&<ImportCountry review label="Telefonland" context={context} value={country} disabled={disabled}
      onChange={region=>edit({country:region})}/>}
    {needsCountry&&!country&&<p className="form-error">Velg telefonland eller skriv nummeret med landskode.</p>}
    {!pending&&saved?.normalized&&saved.normalized!==value&&<p className="meta">{saved.normalized}</p>}
    {multiple&&!!value&&<label><input type="checkbox" data-review-field="contact_primary" checked={primary}
      disabled={disabled} onChange={e=>edit({primary:e.target.checked})}/> Primær intern kontakt</label>}
    <div className="actions">
      {pending&&<button type="button" className="ghost-button" disabled={disabled||writing===draftKey}
        onClick={clear}>Angre endringen</button>}
      {source&&<button type="button" className="ghost-button" disabled={locked}
        onClick={()=>exclude("OMIT")}>Utelat kontakt</button>}
      {!pending&&saved?.mode==="USE"&&(source||existing)&&<button type="button" className="ghost-button"
        disabled={locked} onClick={restore}>Angre kontaktvalg</button>}
      {existing&&!confirmRemove&&<button type="button" className="ghost-button" disabled={locked}
        onClick={()=>setConfirmRemove(true)}>Fjern fra CRM</button>}
      {existing&&confirmRemove&&<>
        <p>Fjern {original} fra personen ved fullføring?</p>
        <button type="button" className="ghost-button" disabled={locked}
          onClick={()=>{setConfirmRemove(false);exclude("REMOVE");}}>Bekreft fjerning</button>
        <button type="button" className="ghost-button" onClick={()=>setConfirmRemove(false)}>Avbryt</button>
      </>}
      {!existing&&!source&&saved&&<button type="button" className="ghost-button" disabled={locked}
        onClick={async()=>{if(await change({type:"CONTACT_CLEAR",key}))removeBlank();}}>Fjern fra utkastet</button>}
    </div>
  </div>;
}
