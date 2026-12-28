import {useEffect,useRef,useState} from 'react';
import {ApiError,searchPlaces,lookupPlaceSource,createPlace,readBackPlace,type PlaceRecord,type PlaceSource,type PlaceContext} from '../api';
import {Field} from './Field';

export function PlacePicker({tenant,context,onSelect,onBusy,blocked=false,initialQuery=''}:{initialQuery?:string;tenant:number;context:PlaceContext;onSelect:(place:PlaceRecord)=>void;onBusy:(busy:boolean)=>void;blocked?:boolean}){
  const [query,setQuery]=useState(initialQuery);const [country,setCountry]=useState('NO');const [countries,setCountries]=useState<Record<string,string>>({NO:'Norge'});
  const [places,setPlaces]=useState<PlaceRecord[]>([]);const [sources,setSources]=useState<PlaceSource[]>([]);const [history,setHistory]=useState<PlaceRecord[]>([]);
  const [selected,setSelected]=useState<PlaceSource|null>(null);const [manual,setManual]=useState(false);const [kind,setKind]=useState('LOCALITY');const [region,setRegion]=useState('');const [municipality,setMunicipality]=useState('');const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [uncertain,setUncertain]=useState(false);const generation=useRef(0);const locked=useRef(false);const pending=useRef<string|null>(null);
  useEffect(()=>{let active=true;void searchPlaces(tenant,'',country).then(r=>{if(active&&r.countries)setCountries(r.countries);}).catch(()=>{});return()=>{active=false;generation.current++;};},[tenant,country]);
  useEffect(()=>{onBusy(busy||uncertain);return()=>onBusy(false);},[busy,uncertain,onBusy]);
  async function search(provider=false){if(locked.current||uncertain)return;locked.current=true;setBusy(true);setError('');setSelected(null);setConfirmed(false);const current=generation.current;
    try{if(provider){const r=await lookupPlaceSource(tenant,query);if(current===generation.current){setSources(r.sources);setPlaces([]);setHistory([]);}}
      else{const r=await searchPlaces(tenant,query,country);if(current===generation.current){setPlaces(r.places);setSources(r.sources);setHistory(r.history);setCountries(r.countries);}}}
    catch{if(current===generation.current)setError('Stedssøket kunne ikke bekreftes. Endre søket eller prøv igjen.');}
    finally{if(current===generation.current){locked.current=false;setBusy(false);}}
  }
  async function create(){if(locked.current||uncertain||!confirmed)return;locked.current=true;setBusy(true);setError('');const op=crypto.randomUUID();pending.current=op;const current=generation.current;
    try{let place:PlaceRecord|undefined;
      try{place=(await createPlace(tenant,{operation_id:op,...(manual?{manual:{name:query,country_code:country,kind,region,municipality,locality:'',confirmed:true}}:selected?.confirmation_token?{confirmation_token:selected.confirmation_token}:{source_key:selected?.key})})).place;}
      catch(e){if(e instanceof ApiError&&e.status<500)throw e;const receipt=await readBackPlace(tenant,op);if(!receipt.committed||!receipt.current||!receipt.place)throw new Error('unknown');place=receipt.place;}
      if(current!==generation.current)return;pending.current=null;setSelected(null);setManual(false);setConfirmed(false);onSelect(place);
    }catch(e){if(current===generation.current){const code=e instanceof ApiError?(e.data as {code?:string})?.code:undefined;if(!(e instanceof ApiError&&e.status<500))setUncertain(true);setError(code==='SIMILAR_PLACES_REQUIRE_SELECTION'?'Et lignende sted finnes. Søk og velg eksisterende sted; ingen dublett ble opprettet.':code==='HISTORICAL_SOURCE_REQUIRES_REVIEW'?'Kilden er historisk og krever registervurdering. Velg en gjeldende kilde eller bekreft manuelt sted.':'Opprettelsen kunne ikke bekreftes. Behold valget og kontroller lagringsutfallet før du prøver igjen.');}}
    finally{if(current===generation.current){locked.current=false;setBusy(false);}}
  }
  async function check(){if(!pending.current||locked.current)return;locked.current=true;setBusy(true);const current=generation.current;try{const r=await readBackPlace(tenant,pending.current);if(!r.committed||!r.current||!r.place)throw new Error('unknown');if(current===generation.current){pending.current=null;setUncertain(false);setError('');setManual(false);setSelected(null);setConfirmed(false);onSelect(r.place);}}catch{if(current===generation.current)setError('Utfallet er fortsatt uavklart. Ingen ny opprettelse er sendt.');}finally{if(current===generation.current){locked.current=false;setBusy(false);}}}
  const disabled=busy||uncertain||blocked;
  return <section className="place-picker" aria-label="Finn eller opprett sted"><h2>Finn eller opprett sted</h2>
    <fieldset disabled={disabled}><Field label="Land"><select value={country} onChange={e=>{setCountry(e.target.value);setSelected(null);setConfirmed(false);setPlaces([]);setSources([]);}}>{Object.entries(countries).sort((a,b)=>a[1].localeCompare(b[1],'nb')).map(([code,name])=><option key={code} value={code}>{name}</option>)}</select></Field>
    <Field label="Stedsnavn eller offentlig kode"><input value={query} maxLength={100} onChange={e=>{setQuery(e.target.value);setSelected(null);setConfirmed(false);}}/></Field>
    <button type="button" className="ghost-button" onClick={()=>void search()}>Søk i steder og offentlige koder</button>
    {context.provider_lookup&&country==='NO'?<button type="button" className="ghost-button" disabled={query.trim().length<2} onClick={()=>void search(true)}>Slå opp stedsnavnet hos Kartverket</button>:null}
    <p className="meta">Kartverket-oppslag sender bare stedsnavnet. Velg alltid riktig geografisk kontekst.</p>
    {places.length?<section aria-label="Eksisterende steder"><h3>Eksisterende steder</h3>{places.map(p=><button type="button" className="place-result ghost-button" key={p.id} onClick={()=>onSelect(p)}>{p.name} · {p.municipality||p.region} · {p.country_code} · velg eksisterende</button>)}</section>:null}
    {sources.length?<section aria-label="Offentlige kilder"><h3>Offentlige kilder</h3>{sources.map((s,i)=><label className="place-result" key={s.key??i}><input type="radio" name="place-source" disabled={s.current===false||!context.can_create} checked={selected===s} onChange={()=>{setSelected(s);setManual(false);setConfirmed(false);}}/>{s.name} · {s.region} · {s.municipality} · {s.namespace}:{s.external_id} · versjon {s.version}{s.current===false?' · historisk, krever vurdering':''}</label>)}</section>:null}
    {history.length?<p>Historiske eller deaktiverte steder finnes. Vanlig redaktør kan ikke endre eller slå sammen registeret.</p>:null}
    {context.can_create?<><button type="button" className="ghost-button" onClick={()=>{setManual(!manual);setSelected(null);setConfirmed(false);}}>Opprett manuelt sted</button>
    {manual?<section><h3>Manuelt brukerbekreftet sted</h3><p>Bruk når ingen entydig offentlig kilde finnes. Stedet gir ikke geografisk regelmatch.</p><Field label="Stedstype"><select value={kind} onChange={e=>{setKind(e.target.value);setConfirmed(false);}}>{[['LOCALITY','Tettsted/sted'],['CITY','By'],['MUNICIPALITY','Kommune'],['REGION','Region/fylke'],['COUNTRY','Land'],['TERRITORY','Territorium'],['OTHER','Annet sted']].map(([v,n])=><option key={v} value={v}>{n}</option>)}</select></Field><Field label="Region/fylke"><input value={region} onChange={e=>{setRegion(e.target.value);setConfirmed(false);}}/></Field><Field label="Kommune"><input value={municipality} onChange={e=>{setMunicipality(e.target.value);setConfirmed(false);}}/></Field></section>:null}
    {selected?<p>Valgt: {selected.name} · {selected.region} · {selected.municipality}. Kilde: <a href={selected.source_url} target="_blank" rel="noreferrer">{selected.attribution}</a></p>:null}
    {manual||selected?<><label><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>Jeg bekrefter stedets navn og geografiske kontekst</label><button type="button" className="ghost-button" disabled={!confirmed||!query.trim()} onClick={()=>void create()}>Bekreft og bruk sted</button></>:null}</>:null}
    <p className="meta">Offentlige koder: <a href="https://data.ssb.no/api/klass/v1/api-guide.html" target="_blank" rel="noreferrer">SSB Klass, CC BY 4.0</a>. Stedsnavn: <a href="https://www.kartverket.no" target="_blank" rel="noreferrer">© Kartverket</a>.</p>
    </fieldset>{error?<p role="alert" className="banner error">{error}</p>:null}{uncertain?<button type="button" className="ghost-button" disabled={busy} onClick={()=>void check()}>Kontroller stedsopprettelse</button>:null}
  </section>;
}
