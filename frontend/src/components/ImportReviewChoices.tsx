import {useEffect, useState} from "react";
import {
  ApiError, createPlace, getPlaceAdvice, getPlaceContext, readBackPlace, searchPlaces,
  type ImportReviewCommand, type ImportReviewDetail, type ImportV2Context, type PlaceRecord, type PlaceSource,
} from "../api";
import {Field} from "./Field";

const placeKinds: Record<string, string> = {LOCALITY:"Tettsted/sted", CITY:"By", MUNICIPALITY:"Kommune", REGION:"Region/fylke", COUNTRY:"Land", TERRITORY:"Territorium", OTHER:"Annet sted"};
const existingLabels: Record<string, string> = {KEEP:"Behold", REMOVE:"Fjern"};

export function ReviewPlaceChoice({tenantId, detail, disabled, change}: {
  tenantId:number; detail:ImportReviewDetail; disabled:boolean; change:(command:ImportReviewCommand)=>void;
}) {
  const fields = detail.candidate.fields;
  const [query, setQuery] = useState(String(fields.original_place_value ?? fields.locality ?? fields.municipality ?? ""));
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

  async function search() {
    setBusy(true);
    setError("");
    try {
      const result = await searchPlaces(tenantId, query, country);
      setOptions(result.places);
      setOfficial(result.sources);
      setCountries(result.countries);
    } catch { setError("Kunne ikke søke etter steder. Kontroller tilgang og landvalg."); }
    finally { setBusy(false); }
  }
  function select(record: PlaceRecord) {
    if (record.revision === undefined) { setError("Stedets gjeldende revisjon mangler. Søk på nytt."); return; }
    change({type:"PLACE", mode:"SELECT", place_id:record.id, place_revision:record.revision});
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
      select(result.place);
    } catch (failure) {
      if (!(failure instanceof ApiError) || failure.status >= 500) {
        try {
          const receipt = await readBackPlace(tenantId, operationId);
          if (receipt.committed && receipt.current && receipt.place) { select(receipt.place); return; }
        } catch { /* Keep the confirmed proposal visible for operator read-back. */ }
      }
      setError("Stedet kunne ikke bekreftes. Søk etter et eksisterende sted før du prøver igjen.");
    } finally {
      setBusy(false);
      setConfirmed(false);
    }
  }
  return <div className="import-review-fields">
    <Field label="Søk etter sted"><input data-review-field="original_place_value" value={query} maxLength={100} disabled={disabled||busy} onChange={e=>setQuery(e.target.value)}/></Field>
    <Field label="Land">
      {Object.keys(countries).length ? <select value={country} disabled={disabled||busy} onChange={e=>setCountry(e.target.value)}>
        <option value="">Velg land</option>{Object.entries(countries).map(([code,name])=><option key={code} value={code}>{name}</option>)}
      </select> : <input value={country} maxLength={2} placeholder="NO" disabled={disabled||busy} onChange={e=>setCountry(e.target.value.toUpperCase())}/>}
    </Field>
    <div className="actions">
      <button type="button" className="ghost-button" disabled={disabled||busy||!query.trim()} onClick={()=>void search()}>Søk etter steder</button>
      <button type="button" className="ghost-button" disabled={disabled||busy} aria-pressed={place?.mode==="OMIT"}
        onClick={()=>change({type:"PLACE",mode:"OMIT",place_id:null,place_revision:null})}>Utelat stedsopplysningen</button>
      {canCreate && <button type="button" className="ghost-button" disabled={disabled||busy}
        aria-expanded={manual} onClick={()=>setManual(!manual)}>Nytt felles sted</button>}
    </div>
    {place?.mode==="SELECT" && <p role="status">Stedet er valgt for denne kandidaten.</p>}
    {suggestions.length>0&&<p className="meta">Rådgivende Musikkontor · {suggestions.join(", ")}. Jobbens valgte Musikkontor gjelder.</p>}
    {error && <p role="alert" className="form-error">{error}</p>}
    {options.map(item=><button type="button" key={item.id} className="ghost-button" disabled={disabled||busy}
      aria-pressed={place?.place_id===item.id} onClick={()=>select(item)}>{[item.name,item.municipality,item.region,item.country_code].filter(Boolean).join(" · ")}</button>)}
    {(manual||official.some(item=>item.confirmation_token)&&canCreate) && <>
      <label><input type="checkbox" checked={confirmed} disabled={disabled||busy} onChange={e=>setConfirmed(e.target.checked)}/>
        Jeg bekrefter at stedet lagres i det felles registeret og kan gjenbrukes i andre jobber.
      </label>
      {official.filter(item=>item.confirmation_token).map(item=><button type="button" key={item.external_id}
        className="ghost-button" disabled={disabled||busy||!confirmed} onClick={()=>void create(item)}>
        Bruk sted fra {item.namespace} · {item.name} · {item.municipality}
      </button>)}
      {manual && <>
        <Field label="Stedstype"><select value={kind} disabled={disabled||busy} onChange={e=>setKind(e.target.value)}>
          {Object.entries(placeKinds).map(([key,label])=><option key={key} value={key}>{label}</option>)}
        </select></Field>
        <Field label="Region"><input value={region} disabled={disabled||busy} onChange={e=>setRegion(e.target.value)}/></Field>
        <Field label="Kommune"><input value={municipality} disabled={disabled||busy} onChange={e=>setMunicipality(e.target.value)}/></Field>
        <button type="button" className="primary-button" disabled={disabled||busy||!confirmed||!query.trim()||country.length!==2}
          onClick={()=>void create()}>Opprett eller gjenbruk felles sted</button>
      </>}
    </>}
  </div>;
}

export function ReviewContactChoices({detail, context, disabled, change}: {
  detail:ImportReviewDetail; context:ImportV2Context; disabled:boolean; change:(command:ImportReviewCommand)=>void;
}) {
  const [adding,setAdding]=useState(false);
  return <div className="import-review-fields">
    {detail.candidate.contacts.map(contact=><ReviewContact key={String(contact.contact_source_id)}
      source={contact} context={context} disabled={disabled} change={change}
      decision={detail.review.decisions.contacts?.[`source:${String(contact.contact_source_id)}`]}/>)}
    {detail.existing_contacts.map(contact=><ReviewContact key={contact.id} existing={contact} context={context} disabled={disabled}
      change={change} decision={detail.review.decisions.contacts?.[`existing:${contact.id}`]}/>)}
    <button className="ghost-button" type="button" disabled={disabled} onClick={()=>setAdding(!adding)}>{adding?"Lukk nytt kontaktvalg":"Legg til kontakt"}</button>
    {adding&&<ReviewContact context={context} disabled={disabled} change={change}/>}
  </div>;
}

function ReviewContact({source,existing,context,disabled,decision,change}: {
  source?:Record<string,unknown>; existing?:ImportReviewDetail["existing_contacts"][number]; context:ImportV2Context;
  decision?:NonNullable<ImportReviewDetail["review"]["decisions"]["contacts"]>[string];
  disabled:boolean; change:(command:ImportReviewCommand)=>void;
}) {
  const sourceId=source ? String(source.contact_source_id) : null;
  const contactId=existing?.id??null;
  const [kind,setKind]=useState(String(source?.contact_type??existing?.type??"EMAIL"));
  const [value,setValue]=useState(String(source?.contact_value??existing?.value??""));
  const [country,setCountry]=useState(String(source?.contact_country??existing?.normalization_region??""));
  const [primary,setPrimary]=useState(Boolean(source?.contact_primary??existing?.is_primary));
  const [confirmed,setConfirmed]=useState(false);
  const [editing,setEditing]=useState(!existing);
  function decide(mode:string) {
    change({type:"CONTACT",source_id:sourceId,contact_id:contactId,mode,kind,
      value:mode==="USE"?value:"",country:mode==="USE"?country:"",primary:mode==="USE"&&primary,confirmed:true});
  }
  return <div className="import-review-field">
    {existing&&<p>{existing.value}{existing.is_primary?" · Primær":""}</p>}
    {decision&&<p role="status">{decision.mode==="USE" ? `Valgt · ${decision.raw}${decision.normalized ? ` · ${decision.normalized}` : ""}` : existingLabels[decision.mode]??"Utelatt"}</p>}
    {editing&&<>
      <Field label="Kontakttype"><select value={kind} disabled={disabled} onChange={e=>{setKind(e.target.value);setConfirmed(false);}}>
        <option value="EMAIL">E-post</option><option value="PHONE">Telefon</option>
      </select></Field>
      <Field label={kind==="PHONE"?"Telefonnummer":"E-postadresse"}><input value={value} maxLength={255} disabled={disabled}
        data-review-field={kind==="PHONE"?"phone":undefined} onChange={e=>{setValue(e.target.value);setConfirmed(false);}}/></Field>
      {kind==="PHONE"&&<>
        <Field label="Telefonland"><select value={country} data-review-field="phone_country" disabled={disabled}
          onChange={e=>{setCountry(e.target.value);setConfirmed(false);}}>
          <option value="">Ingen standardland</option>{context.countries?.map(code=><option key={code} value={code}>{code}</option>)}
        </select></Field>
        <label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>setConfirmed(e.target.checked)}/> Bekreft at nummeret tilhører denne personen</label>
      </>}
      <label><input type="checkbox" checked={primary} disabled={disabled} onChange={e=>setPrimary(e.target.checked)}/> Primær intern kontakt</label>
      <button type="button" className="ghost-button" disabled={disabled||!value.trim()||kind==="PHONE"&&!confirmed} onClick={()=>decide("USE")}>
        {existing?"Erstatt kontakt":"Bruk kontakt"}
      </button>
    </>}
    {existing&&<div className="actions">
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>setEditing(!editing)}>Endre kontakt</button>
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>decide("KEEP")}>Behold</button>
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>decide("REMOVE")}>Fjern</button>
    </div>}
    {source&&<button type="button" className="ghost-button" disabled={disabled} onClick={()=>decide("OMIT")}>Utelat kontakt</button>}
  </div>;
}
