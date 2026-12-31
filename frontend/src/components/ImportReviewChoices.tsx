import {ImportCountry} from "./ImportCountry";
import {useEffect, useRef, useState} from "react";
import {
  ApiError, createPlace, getPlaceAdvice, getPlaceContext, readBackPlace, searchPlaces, lookupImportPlace,
  type ImportPlaceRelation, type ImportReviewCommand, type ImportReviewDetail, type ImportV2Context, type PlaceRecord, type PlaceSource, type CatalogPlace,
} from "../api";
import {ImportTip} from "./ImportTip";
import {Field} from "./Field";

const placeKinds: Record<string, string> = {LOCALITY:"Tettsted/sted", CITY:"By", MUNICIPALITY:"Kommune", REGION:"Region/fylke", COUNTRY:"Land", TERRITORY:"Territorium", OTHER:"Annet sted"};
type Change = (command:ImportReviewCommand)=>Promise<boolean>;
type Editing = (key:string,dirty:boolean,saving:boolean)=>void;

const countryNames = new Intl.DisplayNames(["nb"], {type:"region"});
function countryLabel(code:string) {
  return /^[A-Z]{2}$/.test(code) ? countryNames.of(code) : "";
}

export function placeLabel(item:PlaceRecord|PlaceSource, fullCountry=false) {
  return Array.from(new Set([item.name, ("place_type" in item&&item.place_type)||placeKinds[item.kind]||item.kind,
    item.municipality, item.region, fullCountry?countryLabel(item.country_code):item.country_code].filter(Boolean))).join(" · ");
}

export function CatalogLabel({item,sourceOnly}:{item:CatalogPlace;sourceOnly?:boolean}) {
  return <>
    {!sourceOnly&&<>{item.kind==="MUNICIPALITY"?[item.name+" kommune",item.region,countryLabel(item.country_code)].filter(Boolean).join(" · "):placeLabel(item,true)} · </>}
    <span className="meta">Kun i utkast · <a href={item.source_url} target="_blank" rel="noopener noreferrer">{item.attribution}</a></span>
  </>;
}

export function ReviewPlaceChoice({tenantId, detail, disabled, change, onEditing, relation, optional}: {
  relation?:ImportPlaceRelation; optional?:boolean;
  tenantId:number; detail:ImportReviewDetail; disabled:boolean; change:Change; onEditing:Editing;
}) {
  const fields:Record<string,unknown> = optional ? {} : relation?.fields ?? detail.candidate.fields;
  const editingKey=relation ? "place-"+relation.ordinal : "place";
  const [query, setQuery] = useState(String(relation?.unresolved ?? (optional?detail.additional_place?.unresolved:undefined)
    ?? relation?.query ?? fields.original_place_value ?? fields.locality ?? fields.municipality ?? ""));
  const [country, setCountry] = useState(String(fields.country_code ?? "").toUpperCase());
  const [filterCountry, setFilterCountry] = useState(country);
  const [countries,setCountries]=useState<Record<string,string>>(()=>country?{[country]:countryLabel(country)||country}:{});
  const [kind, setKind] = useState(String(fields.kind ?? "LOCALITY"));
  const [region, setRegion] = useState(String(fields.region ?? ""));
  const [municipality, setMunicipality] = useState(String(fields.municipality ?? ""));
  const [result, setResult] = useState<Awaited<ReturnType<typeof searchPlaces>>>();
  const [mayCreate, setMayCreate] = useState(false);
  const canCreate = mayCreate && detail.model_trial===false && !!detail.job_id && !!detail.analysis_revision;
  const [looking,setLooking]=useState(false);
  const [external,setExternal]=useState<PlaceSource[]>();
  const [waiting,setWaiting]=useState(false);
  const [notice,setNotice]=useState("");
  const externalSeq=useRef(0);
  const allowExternal=detail.model_trial&&detail.card?.discovery&&detail.candidate.type==="actor"
    &&(optional||!!relation)&&(!filterCountry||filterCountry==="NO");
  useEffect(()=>{
    externalSeq.current++;
    setExternal(undefined);setWaiting(false);setNotice("");
    return ()=>{externalSeq.current++;};
  },[tenantId,detail.job_id,detail.analysis_revision,detail.review.ordinal,detail.review.revision,editingKey,allowExternal]);
  const generation=useRef(0);
  const timer=useRef<number>();
  const [hasAdvice, setHasAdvice] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [manual, setManual] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [uncertain, setUncertain] = useState("");
  const [error, setError] = useState("");
  const mounted=useRef(false);
  useEffect(()=>{
    mounted.current=true;
    return ()=>{mounted.current=false;onEditing(editingKey,false,false);};
  },[onEditing,editingKey]);
  useEffect(()=>()=>{
    window.clearTimeout(timer.current);
    generation.current++;
  },[tenantId,detail.job_id,detail.analysis_revision,editingKey]);
  useEffect(()=>onEditing(editingKey,canCreate&&manual,busy),[onEditing,editingKey,canCreate,manual,busy]);
  useEffect(() => {
    let active = true;
    setMayCreate(false);
    getPlaceContext(tenantId).then(value => { if(active) {
      setMayCreate(value.enabled && value.can_create);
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

  function updateQuery(value:string,scope=filterCountry){
    externalSeq.current++;setExternal(undefined);setWaiting(false);setNotice("");
    setQuery(value);
    setFilterCountry(scope);
    window.clearTimeout(timer.current);
    generation.current++;
    setResult(undefined);setError("");setConfirmed(false);setManual(false);setLooking(false);
    if(value.trim().length>=2)timer.current=window.setTimeout(()=>void search(value,scope),300);
  }
  async function searchExternal(){
    if(!allowExternal||!detail.job_id||!detail.analysis_revision||waiting||disabled)return;
    const seq=++externalSeq.current;
    setWaiting(true);setExternal(undefined);setNotice("");
    try{
      const response=await lookupImportPlace(tenantId,detail.job_id,detail.analysis_revision,
        detail.review.ordinal,detail.review.revision,query.trim());
      if(seq!==externalSeq.current)return;
      const available=response.sources.filter(item=>item.confirmation_token&&(!fields.kind||item.kind===String(fields.kind).toUpperCase()));
      setExternal(available);
      if(!available.length)setNotice("Ingen passende treff hos Kartverket. Du kan beholde teksten som uavklart.");
    }catch{
      if(seq===externalSeq.current)setNotice("Kunne ikke hente sted. Kontroller stedsnavnet og tilgangen, eller behold teksten som uavklart.");
    }finally{if(seq===externalSeq.current)setWaiting(false);}
  }
  // Only search the local register. Never infer a place from a profile name.
  async function search(value=query,scope=filterCountry) {
    window.clearTimeout(timer.current);
    const seq=++generation.current;
    setLooking(true);
    setError("");setResult(undefined);setConfirmed(false);setManual(false);
    try {
      const matches = await searchPlaces(tenantId, value.trim(), scope);
      if(seq===generation.current){setResult(matches);setCountries(matches.countries);}
    } catch {
      if(seq===generation.current)setError("Kunne ikke søke etter steder. Kontroller tilgang og landvalg.");
    } finally { if(seq===generation.current)setLooking(false); }
  }
  useEffect(()=>{
    if(relation&&query.trim().length>=2) void search();
  },[relation?.ordinal, tenantId]);
  async function select(record: PlaceRecord) {
    if (!mounted.current || disabled) return false;
    if (record.revision === undefined) { setError("Stedets gjeldende revisjon mangler. Søk på nytt."); return false; }
    const saved=await change({type:"PLACE", mode:"SELECT", place_id:record.id, place_revision:record.revision});
    if (saved && mounted.current) {setManual(false);setConfirmed(false);}
    return saved;
  }
  async function createdPlace(record:PlaceRecord) {
    if(!mounted.current)return;
    setResult(current=>current&&({...current,places:[record,...current.places.filter(item=>item.id!==record.id)]}));
    setManual(false);
    setConfirmed(false);
    await select(record);
  }
  async function checkCreation(operationId:string) {
    setBusy(true);
    try {
      const receipt = await readBackPlace(tenantId,operationId);
      if(receipt.committed&&receipt.current&&receipt.place) {
        setUncertain("");setError("");
        await createdPlace(receipt.place);
        return;
      }
      if(receipt.committed===false || receipt.committed&&receipt.current===false) {
        setUncertain("");setManual(false);setResult(undefined);
        setError(receipt.committed?"Stedet er endret. Søk etter stedet på nytt.":"Ingen kvittering funnet. Søk på nytt før du prøver igjen.");
        return;
      }
    } catch { /* Keep the operation for read-back, never retry creation automatically. */ }
    finally {setBusy(false);}
    setUncertain(operationId);
    setError("Stedsopprettelsen er ikke bekreftet. Kontroller kvitteringen før du oppretter et nytt sted.");
  }
  async function create(source?: PlaceSource) {
    if (!confirmed || !canCreate || !manual || !result || busy || disabled || uncertain) return;
    const operationId = crypto.randomUUID();
    const payload = source
      ? (source.confirmation_token?{confirmation_token:source.confirmation_token}:{source_key:source.key})
      : {manual: {name:query, country_code:country, region, municipality, locality:kind === "LOCALITY" ? query : "", kind, confirmed:true}};
    setBusy(true);
    setError("");
    try {
      const created = await createPlace(tenantId, {...payload, operation_id:operationId,
        import_review:{job_id:detail.job_id,revision:detail.analysis_revision}});
      await createdPlace(created.place);
    } catch (failure) {
      if (!(failure instanceof ApiError) || failure.status >= 500) {
        await checkCreation(operationId);
        return;
      }
      setError("Stedet kunne ikke bekreftes. Søk etter et eksisterende sted før du prøver igjen.");
    } finally {
      setBusy(false);
      setConfirmed(false);
    }
  }
  const catalog=(detail.model_trial&&(relation||optional)?result?.sources??[]:[])
    .flatMap(source=>source.current&&source.draft_source?[source.draft_source]:[])
    .filter(source=>(!fields.kind||source.kind===String(fields.kind).toUpperCase())&&
      (!fields.locality||["CITY","LOCALITY"].includes(source.kind))&&
      !result?.places.some(item=>item.kind===source.kind&&item.country_code===source.country_code&&item.name===source.name));
  return <div className="import-review-fields">
    <Field label={optional?"Legg til sted":"Søk etter sted"}><input data-review-field={relation?"dependency:"+relation.ordinal:"original_place_value"}
      value={query} maxLength={100} disabled={disabled||busy||!!uncertain}
      onKeyDown={e=>{if(e.key==="Enter"&&!e.nativeEvent.isComposing&&query.trim()){e.preventDefault();void search();}}}
      onChange={e=>updateQuery(e.target.value)}/></Field>
    <Field label="Land for søk"><select value={filterCountry} disabled={disabled||busy||!!uncertain}
      onChange={e=>{setCountry(e.target.value);updateQuery(query,e.target.value);}}>
      <option value="">Alle land</option>
      {Object.entries(countries).sort((a,b)=>a[1].localeCompare(b[1],"nb")).map(([code,name])=>
        <option key={code} value={code}>{name}</option>)}
    </select></Field>
    {!optional&&!relation&&<button type="button" className="ghost-button" disabled={disabled||busy||!!uncertain} aria-pressed={place?.mode==="OMIT"}
      onClick={async ()=>{
        if(await change({type:"PLACE",mode:"OMIT",place_id:null,place_revision:null})) {setManual(false);setConfirmed(false);}
      }}>Fortsett uten sted</button>}
    {looking?<p role="status">Søker …</p>:!error&&result?.places.length===0&&!catalog.length&&
      <p role="status">Ingen aktive treff. Prøv et annet stedsnavn eller land.</p>}
    {detail.model_trial&&(relation||optional)&&query.trim()&&<div className="actions">
      <button type="button" className="ghost-button" disabled={disabled||busy}
        onClick={()=>void change({type:"PROFILE_PLACE",mode:"DEFER",text:query.trim()})}>Behold som uavklart</button>
    </div>}
    {place?.mode==="SELECT" && <p role="status">Stedet er valgt for denne kandidaten.</p>}
    {suggestions.length>0&&<p className="meta">Rådgivende Musikkontor · {suggestions.join(", ")}. Jobbens valgte Musikkontor gjelder.</p>}
    {error && <p role="alert" className="form-error">{error}</p>}
    {uncertain&&<button type="button" className="ghost-button" disabled={disabled||busy}
      onClick={()=>void checkCreation(uncertain)}>Kontroller stedsopprettelse</button>}
    {result?.places.map(item=><button type="button" key={item.id} className="ghost-button" disabled={disabled||busy||!!uncertain}
      aria-pressed={place?.place_id===item.id} onClick={()=>select(item)}>{placeLabel(item,true)}</button>)}
    {catalog.map(item=><div key={item.key} className="actions">
      <button type="button" className="ghost-button" disabled={disabled||busy||!!uncertain}
        onClick={()=>void change({type:"PROFILE_PLACE",mode:"CATALOG",source_key:item.key,source_digest:item.source_digest})}>
        {placeLabel(item,true)}
      </button>
      <CatalogLabel item={item} sourceOnly/>
    </div>)}
    {allowExternal&&/^[\p{L}][\p{L} ’'-]{1,99}$/u.test(query.trim())&&<>
      <div className="actions">
        <button type="button" className="ghost-button" disabled={disabled||waiting}
          onClick={()=>void searchExternal()}>Søk offentlig stedsnavn hos Kartverket</button>
      </div>
      <p className="meta">Send bare offentlig stedsnavn. Ingen adresser eller personopplysninger.</p>
      {waiting&&<p role="status">Søker hos Kartverket …</p>}
      {notice&&<p role="status">{notice}</p>}
      {external?.map(item=><div className="actions" key={item.key}>
        <button type="button" className="ghost-button" disabled={disabled||waiting}
          onClick={()=>void change({type:"PROFILE_PLACE",mode:"SSR",confirmation_token:item.confirmation_token})}>
          {placeLabel(item,true)}
        </button>
        <a href={item.source_url} target="_blank" rel="noopener noreferrer">© Kartverket</a>
      </div>)}
    </>}
    {result&&canCreate&&!uncertain&&<>
      <p className="meta">Finner du ikke stedet?</p>
      <button type="button" className="ghost-button" disabled={disabled||busy}
        aria-expanded={manual} onClick={()=>{setManual(!manual);setConfirmed(false);}}>{manual?"Avbryt oppretting":"Opprett nytt sted"}</button>
    </>}
    {result&&canCreate&&manual&&!uncertain&&<>
      <ImportTip>Selve stedet lagres straks i det felles registeret. Profilen knyttes til stedet ved fullføring.</ImportTip>
      <label><input type="checkbox" checked={confirmed} disabled={disabled||busy} onChange={e=>setConfirmed(e.target.checked)}/>
        Jeg bekrefter at stedet lagres i det felles registeret og kan gjenbrukes i andre jobber.
      </label>
      {result.sources.filter(item=>item.current===true&&(item.key||item.confirmation_token)).map(item=><button type="button" key={item.key??item.external_id}
        className="ghost-button" disabled={disabled||busy||!confirmed} onClick={()=>void create(item)}>
        Bruk {placeLabel(item,true)} · {item.attribution}
      </button>)}
        <Field label="Land"><select value={country} disabled={disabled||busy} onChange={e=>{setCountry(e.target.value);setConfirmed(false);}}>
          <option value="">Velg land</option>{Object.entries(result.countries).filter(([code])=>!filterCountry||code===filterCountry)
            .map(([code,name])=><option key={code} value={code}>{name}</option>)}
        </select></Field>
        <Field label="Stedstype"><select value={kind} disabled={disabled||busy} onChange={e=>{setKind(e.target.value);setConfirmed(false);}}>
          {Object.entries(placeKinds).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></Field>
        <Field label="Region"><input value={region} disabled={disabled||busy} onChange={e=>{setRegion(e.target.value);setConfirmed(false);}}/></Field>
        <Field label="Kommune"><input value={municipality} disabled={disabled||busy} onChange={e=>{setMunicipality(e.target.value);setConfirmed(false);}}/></Field>
        <button type="button" className="primary-button" disabled={disabled||busy||!confirmed||!query.trim()||!result.countries[country]}
          onClick={()=>void create()}>Opprett eller gjenbruk felles sted</button>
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
    if(!key.startsWith(prefix+"new:"))continue;
    const slot=key.slice(prefix.length);
    const kind=draft.command.kind??saved[slot]?.kind??defaults.find(row=>row.key===slot)?.kind;
    manual.set(slot,{key:slot,kind:kindOf(kind)});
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
  const value=blank||pending?.type==="CONTACT_CLEAR"?"":String(pending?.value??stored);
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
    // A manually added draft has no source/CRM value to restore on blur.
    if(!source&&!existing&&!next.value.trim()){
      stage(draftKey,saved||writing===draftKey?{text:"",command:{type:"CONTACT_CLEAR",key}}:null,ordinal);
      return;
    }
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
      disabled={disabled} onChange={e=>edit({primary:e.target.checked})}/> {kind==="PHONE"?"Primær telefon":"Primær e-post"}</label>}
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
