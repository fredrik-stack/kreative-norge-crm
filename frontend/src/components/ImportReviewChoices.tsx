import {ImportCountry} from "./ImportCountry";
import {useEffect, useRef, useState} from "react";
import {
  ApiError, createPlace, getPlaceAdvice, getPlaceContext, readBackPlace, searchPlaces,
  type ImportPlaceRelation, type ImportReviewCommand, type ImportReviewDetail, type ImportV2Context, type PlaceRecord, type PlaceSource,
} from "../api";
import {ImportTip} from "./ImportTip";
import {Field} from "./Field";

const placeKinds: Record<string, string> = {LOCALITY:"Tettsted/sted", CITY:"By", MUNICIPALITY:"Kommune", REGION:"Region/fylke", COUNTRY:"Land", TERRITORY:"Territorium", OTHER:"Annet sted"};
const existingLabels: Record<string, string> = {KEEP:"Behold", REMOVE:"Fjern"};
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

export function ReviewContactChoices({detail, context, disabled, change, onEditing}: {
  detail:ImportReviewDetail; context:ImportV2Context; disabled:boolean; change:Change; onEditing:Editing;
}) {
  const [adding,setAdding]=useState(false);
  const [expanded,setExpanded]=useState(false);
  const channels=detail.candidate.contacts;
  const simple=!detail.existing_contacts.length&&!detail.matches.length&&channels.length>0
    &&!Object.keys(detail.review.decisions.contacts??{}).length
    &&new Set(channels.map(c=>c.contact_type)).size===channels.length
    &&channels.every(c=>["EMAIL","PHONE"].includes(String(c.contact_type))&&c.contact_value&&!c.conflicts)
    &&!detail.review.problems.some(p=>p.section==="contacts"||p.contact_source_id);
  if(simple&&!expanded)return <div className="import-review-fields">
    {["EMAIL","PHONE"].map(kind=>{
      const contact=channels.find(item=>item.contact_type===kind);
      return contact&&<div key={kind} className="import-review-field">
        <button type="button" className="table-link" disabled={disabled} onClick={()=>setExpanded(true)}
          aria-label={"Rediger "+(kind==="EMAIL"?"e-post":"telefon")}>
          <strong>{kind==="EMAIL"?"E-post":"Telefon"}</strong> {String(contact.contact_value)}
        </button>
      </div>;
    })}
  </div>;
  return <div className="import-review-fields">
    {detail.candidate.contacts.map(contact=><ReviewContact key={String(contact.contact_source_id)}
      defaultCountry={String(detail.candidate.fields.phone_country??"")}
      source={contact} context={context} disabled={disabled} change={change} onEditing={onEditing}
      decision={detail.review.decisions.contacts?.[`source:${String(contact.contact_source_id)}`]}/>)}
    {detail.existing_contacts.map(contact=><ReviewContact key={contact.id} existing={contact} context={context} disabled={disabled}
      change={change} onEditing={onEditing} decision={detail.review.decisions.contacts?.[`existing:${contact.id}`]}/>)}
    {Object.entries(detail.review.decisions.contacts??{}).filter(([key])=>key.startsWith("new:")).map(([key,choice])=>
      <div className="import-review-field" key={key}>
        <p>Ny kontakt · {choice.raw}{choice.primary?" · Primær":""}</p>
        <button className="ghost-button" type="button" disabled={disabled}
          onClick={()=>change({type:"CONTACT_CLEAR",key})}>Fjern ny kontakt fra planen</button>
      </div>)}
    <button className="ghost-button" type="button" disabled={disabled} onClick={()=>setAdding(!adding)}>{adding?"Lukk nytt kontaktvalg":"Legg til kontakt"}</button>
    {adding&&<ReviewContact context={context} disabled={disabled} change={change} onEditing={onEditing} onSaved={()=>setAdding(false)}/>}
  </div>;
}

function ReviewContact({source,existing,context,disabled,decision,change,onEditing,onSaved,defaultCountry}: {
  defaultCountry?:string;
  source?:Record<string,unknown>; existing?:ImportReviewDetail["existing_contacts"][number]; context:ImportV2Context;
  decision?:NonNullable<ImportReviewDetail["review"]["decisions"]["contacts"]>[string];
  disabled:boolean; change:Change; onEditing:Editing; onSaved?:()=>void;
}) {
  const sourceId=source ? String(source.contact_source_id) : null;
  const contactId=existing?.id??null;
  const choiceKey=sourceId!==null?`source:${sourceId}`:contactId!==null?`existing:${contactId}`:"new";
  const savedKind=String(decision?.kind??source?.contact_type??existing?.type??"EMAIL");
  const savedValue=String(decision?.raw??source?.contact_value??existing?.value??"");
  const savedCountry=String(decision?.country??source?.contact_country??existing?.normalization_region??(savedKind==="PHONE"?defaultCountry??"":""));
  const savedPrimary=Boolean(decision?.primary??source?.contact_primary??existing?.is_primary);
  const [kind,setKind]=useState(savedKind);
  const [value,setValue]=useState(savedValue);
  const [country,setCountry]=useState(savedCountry);
  const [primary,setPrimary]=useState(savedPrimary);
  const [confirmed,setConfirmed]=useState(false);
  const [editing,setEditing]=useState(!existing);
  const dirty=editing&&(kind!==savedKind||value!==savedValue||country!==savedCountry||primary!==savedPrimary||confirmed);
  useEffect(()=>()=>onEditing(choiceKey,false,false),[onEditing,choiceKey]);
  useEffect(()=>onEditing(choiceKey,dirty,false),[choiceKey,dirty,onEditing]);
  function reset() {
    setKind(savedKind);setValue(savedValue);setCountry(savedCountry);setPrimary(savedPrimary);setConfirmed(false);
  }
  useEffect(()=>{
    setKind(savedKind);setValue(savedValue);setCountry(savedCountry);setPrimary(savedPrimary);setConfirmed(false);
  },[savedKind,savedValue,savedCountry,savedPrimary,decision?.mode]);
  async function decide(mode:string) {
    const saved=await change({type:"CONTACT",source_id:sourceId,contact_id:contactId,mode,kind,
      expected_stamp:existing?.stamp,
      value:mode==="USE"?value:"",country:mode==="USE"?country:"",primary:mode==="USE"&&primary,confirmed:mode!=="USE"||kind!=="PHONE"||confirmed});
    if(saved){
      setConfirmed(false);
      if(mode!=="USE") reset();
      onSaved?.();
    }
  }
  return <div className="import-review-field" data-contact-source={sourceId??undefined}>
    {existing&&<p>{existing.value}{existing.is_primary?" · Primær":""}</p>}
    {decision&&<p role="status">{decision.mode==="USE" ? `Valgt · ${decision.raw}${decision.normalized ? ` · ${decision.normalized}` : ""}` : existingLabels[decision.mode]??"Utelatt"}</p>}
    {editing&&<>
      <Field label="Kontakttype"><select value={kind} disabled={disabled} onChange={e=>{setKind(e.target.value);setConfirmed(false);}}>
        <option value="EMAIL">E-post</option><option value="PHONE">Telefon</option>
      </select></Field>
      <Field label={kind==="PHONE"?"Telefonnummer":"E-postadresse"}><input value={value} maxLength={255} disabled={disabled}
        data-review-field={kind==="PHONE"?"phone":undefined} onChange={e=>{setValue(e.target.value);setConfirmed(false);}}/></Field>
      {kind==="PHONE"&&<>
        <ImportCountry review label="Telefonland" context={context} value={country} disabled={disabled}
          onChange={region=>{setCountry(region);setConfirmed(false);}}/>
        <label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>setConfirmed(e.target.checked)}/> Bekreft at nummeret tilhører denne personen</label>
      </>}
      <label><input type="checkbox" data-review-field="contact_primary" checked={primary} disabled={disabled} onChange={e=>setPrimary(e.target.checked)}/> Primær intern kontakt</label>
      <button type="button" className="ghost-button" disabled={disabled||!value.trim()||kind==="PHONE"&&!confirmed} onClick={()=>decide("USE")}>
        {existing?"Erstatt kontakt":"Bruk kontakt"}
      </button>
      {dirty&&<button type="button" className="ghost-button" disabled={disabled} onClick={reset}>Forkast ulagret kontaktendring</button>}
    </>}
    {existing&&<div className="actions">
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>setEditing(!editing)}>Endre kontakt</button>
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>decide("KEEP")}>Behold</button>
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>decide("REMOVE")}>Fjern</button>
    </div>}
    {source&&<button type="button" className="ghost-button" disabled={disabled} onClick={()=>decide("OMIT")}>Utelat kontakt</button>}
  </div>;
}
