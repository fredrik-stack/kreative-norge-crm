import {PublicSwitch} from "../components/PublicSwitch";
import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {Link,useLocation,useParams} from 'react-router-dom';
import {ApiError,getPlaceContext,getPlaceProfile,savePlaceProfile,readBackPlaceProfile,getPlaceAdvice,type PlaceProfile,type PlaceDraftRow,type PlaceRecord,type PlaceContext,type PlaceAdvice} from '../api';
import {PlacePicker} from '../components/PlacePicker';
import {Field} from '../components/Field';
import type {ManagedForm} from './ManagedProfilesPage';
const draftFrom=(p:PlaceProfile):PlaceDraftRow[]=>p.rows.map(r=>({key:String(r.id),id:r.id,place_id:r.place_id,role:r.role,is_primary:r.is_primary,is_public:r.is_public,active:r.active,raw_text:r.raw_text,action:'KEEP'}));
const semantic=(rows:PlaceDraftRow[])=>JSON.stringify(rows.map(({action:_,...r})=>r));
const message=(e:unknown)=>e instanceof ApiError&&(e.data as {code?:string})?.code==='STALE_REVISION'?'Stedene er endret av noen andre. Utkastet er beholdt. Last inn gjeldende status før ny lagring.':e instanceof ApiError&&(e.data as {code?:string})?.code==='DUPLICATE_PLACE_RELATION'?'Samme sted og rolle finnes flere ganger. Behold én aktiv kobling.':'Lagringen kunne ikke bekreftes. Utkastet er beholdt; ingen automatisk gjentakelse.';

export function PlaceProfilePage({tenantId,entity,register}:{tenantId:number;entity:'organization'|'person';register:(form:ManagedForm|null)=>void}){
  const suggestion = useLocation().state?.municipality;
  const params=useParams();const id=Number(params.orgId??params.personId);
  const [profile,setProfile]=useState<PlaceProfile|null>(null);const [context,setContext]=useState<PlaceContext|null>(null);const [rows,setRows]=useState<PlaceDraftRow[]>([]);const [baseline,setBaseline]=useState('');const [references,setReferences]=useState<Record<number,PlaceRecord>>({});
  const [saving,setSaving]=useState(false);const [pickerBusy,setPickerBusy]=useState(false);const [uncertain,setUncertain]=useState(false);const [confirmed,setConfirmed]=useState(false);const [error,setError]=useState('');const [status,setStatus]=useState('');const [advice,setAdvice]=useState<PlaceAdvice|null>(null);const [adviceBusy,setAdviceBusy]=useState(false);const [override,setOverride]=useState(false);
  const generation=useRef(0);const busy=useRef(false);const pending=useRef<{operation:string;before:string}|null>(null);const removed=useRef(new Map<string,PlaceDraftRow>());
  const apply=useCallback((p:PlaceProfile)=>{const next=draftFrom(p);setProfile(p);setRows(next);setBaseline(semantic(next));removed.current.clear();setReferences(Object.fromEntries(p.rows.map(r=>[r.place_id,r.place])));setConfirmed(false);setUncertain(false);setAdvice(null);setOverride(false);},[]);
  useEffect(()=>{const current=++generation.current;setProfile(null);setContext(null);setRows([]);setBaseline('');setError('');setStatus('');setUncertain(false);pending.current=null;busy.current=false;
    void Promise.all([getPlaceContext(tenantId),getPlaceProfile(tenantId,entity,id)]).then(([c,p])=>{if(current===generation.current){setContext(c);apply(p);}}).catch(()=>{if(current===generation.current)setError('Stedstilgangen kunne ikke bekreftes. Ingen annen stedsreise åpnes.');});
    return()=>{generation.current++;};
  },[tenantId,entity,id,apply]);
  const dirty=Boolean(profile)&&semantic(rows)!==baseline||uncertain;
  const publicEffect=rows.some(r=>r.active&&r.is_public)||Boolean(profile?.rows.some(r=>r.active&&r.is_public));
  const disabled=saving||uncertain||pickerBusy||adviceBusy||profile?.can_write!==true;
  const edit=useCallback((key:string,patch:Partial<PlaceDraftRow>)=>{setRows(all=>all.map(r=>r.key===key?{...r,...patch,action:'SET'}:r));setConfirmed(false);setStatus('');setAdvice(null);setOverride(false);},[]);
  const discard=useCallback(()=>{if(!busy.current&&!uncertain&&!pickerBusy&&!adviceBusy&&profile){apply(profile);setError('');setStatus('');}},[apply,profile,uncertain,pickerBusy,adviceBusy]);
  const save=useCallback(async()=>{
    if(busy.current||uncertain||pickerBusy||adviceBusy||!profile?.can_write)return false;if(!dirty)return true;
    if(publicEffect&&!confirmed){setError('Bekreft den offentlige stedsendringen før lagring.');return false;}
    busy.current=true;setSaving(true);setError('');setStatus('');const current=generation.current;const operation=crypto.randomUUID();pending.current={operation,before:profile.revision};
    try{
      try{await savePlaceProfile(tenantId,entity,id,{revision:profile.revision,operation_id:operation,rows,confirmed_public:confirmed});}
      catch(e){if(e instanceof ApiError&&e.status<500)throw e;const receipt=await readBackPlaceProfile(tenantId,entity,id,profile.revision,operation);if(!receipt.committed||!receipt.current)throw new Error('unknown');}
      const fresh=await getPlaceProfile(tenantId,entity,id);if(current===generation.current){apply(fresh);pending.current=null;setStatus('Stedskoblingene er lagret.');}return true;
    }catch(e){if(current===generation.current){if(!(e instanceof ApiError&&e.status<500))setUncertain(true);setError(message(e));}return false;}
    finally{if(current===generation.current){busy.current=false;setSaving(false);}}
  },[uncertain,pickerBusy,adviceBusy,profile,dirty,publicEffect,confirmed,tenantId,entity,id,rows,apply]);
  const handle=useMemo(()=>({dirty,saving:saving||pickerBusy||adviceBusy||uncertain,save,discard}),[dirty,saving,pickerBusy,adviceBusy,uncertain,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);
  async function currentStatus(){if(busy.current||pickerBusy||adviceBusy||!window.confirm('Forkast utkastet og hent gjeldende stedskoblinger?'))return;busy.current=true;setSaving(true);const current=generation.current;try{const p=await getPlaceProfile(tenantId,entity,id);if(current===generation.current){apply(p);pending.current=null;setError('');}}catch{if(current===generation.current)setError('Gjeldende status kunne ikke hentes. Utkastet er beholdt.');}finally{if(current===generation.current){busy.current=false;setSaving(false);}}}
  async function check(){const p=pending.current;if(!p||busy.current)return;busy.current=true;setSaving(true);const current=generation.current;try{const r=await readBackPlaceProfile(tenantId,entity,id,p.before,p.operation);if(!r.committed||!r.current)throw new Error('unknown');const fresh=await getPlaceProfile(tenantId,entity,id);if(current===generation.current){apply(fresh);pending.current=null;setError('');setStatus('Lagringen er bekreftet.');}}catch{if(current===generation.current)setError('Utfallet er fortsatt uavklart eller nyere endringer finnes. Ingen ny skriving er sendt.');}finally{if(current===generation.current){busy.current=false;setSaving(false);}}}
  function select(place:PlaceRecord){setReferences(all=>({...all,[place.id]:place}));if(rows.some(r=>r.active&&r.action!=='REMOVE'&&r.place_id===place.id&&r.role==='BASE')){setError('Stedet er allerede valgt med rollen Base.');return;}setRows(all=>[...all,{key:crypto.randomUUID(),id:null,place_id:place.id,role:'BASE',is_primary:!all.some(r=>r.active&&r.is_primary),is_public:false,active:true,raw_text:place.name,action:'SET'}]);setConfirmed(false);setStatus('');setAdvice(null);setOverride(false);}
  async function suggestions(){if(busy.current||adviceBusy)return;setAdviceBusy(true);setError('');const current=generation.current;try{const r=await getPlaceAdvice(tenantId,rows.filter(r=>r.active&&r.action!=='REMOVE').map(r=>r.place_id));if(current===generation.current){setAdvice(r);setOverride(false);}}catch{if(current===generation.current)setError('Geografisk forslag er uavklart. Ingen tilordning er endret.');}finally{if(current===generation.current)setAdviceBusy(false);}}
  return <section className="place-profile-page"><Link className="ghost-button" to={`/${entity==='organization'?'organizations':'people'}/${id}`}>Tilbake til profilen</Link><h1>Steder{profile?` · ${profile.name}`:''}</h1><p>Koble profilen til strukturerte steder. Offentlig visning velges eksplisitt for hver kobling.</p>
    {error?<p role="alert" className="banner error">{error}</p>:null}{status?<p role="status">{status}</p>:null}
    {!profile||!context?<p role="status">Kontrollerer stedsgrunnlag…</p>:<>
      {profile.legacy_text?<aside className="place-legacy"><strong>Tidligere stedstekst</strong><p>{profile.legacy_text}</p><p className="meta">Bevares inntil datamapping og overgang er godkjent.</p></aside>:null}
      <form onSubmit={e=>{e.preventDefault();void save();}}><fieldset disabled={disabled}><legend>Stedskoblinger</legend>
        {rows.filter(r=>r.active||r.action==='REMOVE').map((r,i)=><section className="place-link-row" key={r.key} aria-label={`Stedskobling ${i+1}`}><h2>{references[r.place_id]?.name??'Sted'}</h2><p className="meta">{[references[r.place_id]?.region,references[r.place_id]?.country_code].filter(Boolean).join(' · ')}</p>
          {r.action==='REMOVE'?<><p>Fjernes ved lagring. Historikken bevares.</p><button type="button" className="ghost-button" onClick={()=>{const original=removed.current.get(r.key);if(original){setRows(all=>all.map(row=>row.key===r.key?original:original.is_primary&&row.active&&row.is_primary?{...row,is_primary:false,action:'SET'}:row));removed.current.delete(r.key);setConfirmed(false);setStatus('');setAdvice(null);}}}>Angre fjerning</button></>:<>
          <Field label={`Stedsrolle ${i+1}`}><select value={r.role} onChange={e=>edit(r.key,{role:e.target.value})}><option value="BASE">Base</option><option value="ACTIVITY_LOCATION">Aktivitetssted</option><option value="OTHER">Annet sted</option></select></Field>
          <label><input type="radio" name="place-primary" checked={r.is_primary} onChange={()=>{setRows(all=>all.map(row=>row.active?{...row,is_primary:row.key===r.key,action:'SET'}:row));setConfirmed(false);setStatus('');}}/>Primærsted {i+1}</label>
          <PublicSwitch label={rows.length>1?"Vis sted "+(i+1)+" offentlig":"Vis sted offentlig"}
            hint={entity==="person"?"Gjelder hos publiserte aktørkoblinger.":"Gjelder når aktøren er offentlig."}
            checked={r.is_public} onChange={is_public=>edit(r.key,{is_public})}/>
          <Field label={`Original stedstekst ${i+1}`}><input value={r.raw_text} maxLength={1000} onChange={e=>edit(r.key,{raw_text:e.target.value})}/></Field>
          <button type="button" className="ghost-button" onClick={()=>{removed.current.set(r.key,{...r});setRows(all=>r.id?all.map(row=>row.key===r.key?{...row,action:'REMOVE',active:false,is_primary:false,is_public:false}:row):all.filter(row=>row.key!==r.key));setConfirmed(false);setStatus('');setAdvice(null);}}>Fjern sted {i+1}</button></>}
        </section>)}
        {!rows.some(r=>r.active)?<p>Ingen aktive strukturerte stedskoblinger.</p>:null}
        <label><input type="radio" name="place-primary" checked={!rows.some(r=>r.active&&r.is_primary)} onChange={()=>{setRows(all=>all.map(r=>r.active?{...r,is_primary:false,action:'SET'}:r));setConfirmed(false);}}/>Ingen primærsted</label>
      </fieldset>
      {publicEffect&&dirty?<label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>setConfirmed(e.target.checked)}/>Jeg bekrefter endringen av offentlig stedsvisning</label>:null}
      <div className="profile-form-actions contact-save-actions"><span role="status">{saving?'Lagrer…':uncertain?'Utfallet må avklares':dirty?'Ulagrede endringer':'Alt er lagret'}</span><button className="primary-button" disabled={disabled||!dirty}>Lagre stedskoblinger</button><button type="button" className="ghost-button" disabled={saving||uncertain||pickerBusy||adviceBusy||!dirty} onClick={discard}>Forkast endringer</button></div></form>
      {uncertain?<button type="button" className="ghost-button" disabled={saving} onClick={()=>void check()}>Kontroller lagringsutfall</button>:null}{error?<button type="button" className="ghost-button" disabled={saving||pickerBusy||adviceBusy} onClick={()=>void currentStatus()}>Last inn gjeldende status</button>:null}
      {profile.can_write&&!saving&&!uncertain?<PlacePicker initialQuery={typeof suggestion==="string"?suggestion.slice(0,100):""} tenant={tenantId} context={context} blocked={adviceBusy} onSelect={select} onBusy={setPickerBusy}/>:null}
      {context.geographic_suggestions?<aside className="place-advice" aria-label="Rådgivende Musikkontor-forslag"><h2>Rådgivende Musikkontor-forslag</h2><p>Forslaget bygger på systemvaliderte offentlige koder. Det endrer ingen tilordning, medlemskap eller tilgang.</p><button type="button" className="ghost-button" disabled={saving||uncertain||pickerBusy||adviceBusy} onClick={()=>void suggestions()}>Vis geografiske forslag</button>
      {advice?<>{advice.suggestions.map(s=><article key={s.tenant_id}><h3>{s.name}</h3>{s.reasons.map((r,i)=><p key={i}>{r.label} · {r.namespace}:{r.code} · kildeversjon {r.source_version} · regelsett {r.ruleset_version}</p>)}</article>)}{advice.fallbacks.map(r=><p key={r.place_id}>{references[r.place_id]?.name}: {r.reason==='FOREIGN'?'utenlandsk':r.reason==='NO_ACTIVE_RULESET'?'ingen aktiv geografiregel':'uavklart geografisk grunnlag'}. Gjeldende Musikkontor kan vurderes uten geografisk match.</p>)}<label><input type="checkbox" checked={override} onChange={e=>setOverride(e.target.checked)}/>Jeg velger å beholde gjeldende Musikkontor uavhengig av forslaget</label>{override?<p role="status">Valget er bekreftet for vurderingen. Ingen tilordning er skrevet.</p>:null}</>:null}</aside>:null}
    </>}
  </section>;
}
