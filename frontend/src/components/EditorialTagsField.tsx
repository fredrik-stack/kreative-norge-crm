import { useCallback,useEffect,useMemo,useRef,useState,type ReactNode } from "react";
import { ApiError,createSharedEditorialTag,getEditorialTagContext,getProfileEditorialTags,readBackEditorialTags,saveProfileEditorialTags,type EditorialTag,type EditorialTagContext,type ProfileEditorialTags } from "../api";
import type { EditorialEntity,EditorialTagForm } from "../editorialTagForms";
import { parseInternalTags } from "../editor-utils";
import { Field } from "./Field";

export function EditorialTagsField(props:{tenantId:number;entity:EditorialEntity;entityId:number|null;register:(entity:EditorialEntity,form:EditorialTagForm|null)=>void;children:ReactNode;disabled?:boolean}) {
  const {tenantId,entity,entityId,register}=props;
  const [context,setContext]=useState<EditorialTagContext|null>(null);
  const [loaded,setLoaded]=useState<ProfileEditorialTags|null>(null);
  const [catalog,setCatalog]=useState<EditorialTag[]>([]);
  const [selected,setSelected]=useState<number[]>([]);
  const [baseline,setBaseline]=useState<{shared_ids:number[];internal_names:string[];revision:string}|null>(null);
  const [internal,setInternal]=useState("");
  const [query,setQuery]=useState("");
  const [kind,setKind]=useState<"shared_editorial"|"internal">("shared_editorial");
  const [error,setError]=useState<string|null>(null);
  const [saving,setSaving]=useState(false);
  const [uncertain,setUncertain]=useState(false);
  const writing=useRef(false);
  useEffect(()=>{
    let cancelled=false;
    let contextReceived=false;
    setContext(null);setLoaded(null);setCatalog([]);setSelected([]);setBaseline(null);setInternal("");setError(null);setUncertain(false);
    void getEditorialTagContext(tenantId).then(async ctx=>{
      if(cancelled)return;contextReceived=true;setContext(ctx);setCatalog(ctx.shared_catalog??[]);
      if(ctx.mode!=="shared")return;
      if(entityId===null){setError("Lagre profilen før du velger felles tags.");return;}
      const data=await getProfileEditorialTags(tenantId,entity,entityId);
      if(cancelled)return;
      setLoaded(data);setBaseline({shared_ids:data.shared.map(t=>t.id),internal_names:data.internal.map(t=>t.name),revision:data.revision});setSelected(data.shared.map(t=>t.id));setInternal(data.internal.map(t=>t.name).join(", "));
    }).catch(err=>{
      if(cancelled)return;
      if(err instanceof ApiError&&err.status===404&&!contextReceived){setContext({mode:"legacy",enabled:false});return;}
      setError("Tags kunne ikke hentes. Utkastet er beholdt; oppdater status før du lagrer.");
    });
    return()=>{cancelled=true;};
  },[tenantId,entity,entityId]);
  const names=useMemo(()=>parseInternalTags(internal),[internal]);
  const dirty=uncertain||Boolean(baseline&&(JSON.stringify([...selected].sort((a,b)=>a-b))!==JSON.stringify([...baseline.shared_ids].sort((a,b)=>a-b))||JSON.stringify([...names].sort())!==JSON.stringify([...baseline.internal_names].sort())));
  const discard=useCallback(()=>{
    if(writing.current||!baseline)return;
    setSelected([...baseline.shared_ids]);setInternal(baseline.internal_names.join(", "));setUncertain(false);setError(null);
  },[baseline]);
  const save=useCallback(async()=>{
    if(writing.current||uncertain||!loaded||!baseline||entityId===null||context?.mode!=="shared")return false;
    if(!dirty)return true;
    writing.current=true;setSaving(true);setError(null);
    const payload={operation_id:crypto.randomUUID(),revision:baseline.revision,shared_ids:[...selected],internal_names:[...names]};
    try {
      let revision:string;
      try {revision=(await saveProfileEditorialTags(tenantId,entity,entityId,payload)).revision;}
      catch(err){
        if(err instanceof ApiError&&err.status<500)throw err;
        const receipt=await readBackEditorialTags(tenantId,entity,entityId,payload.revision,payload.operation_id);
        if(!receipt.committed||!receipt.current){setUncertain(true);throw new Error("Unconfirmed write");}
        revision=receipt.revision;
      }
      // A successful write response or actor-scoped durable receipt proves commit.
      // Do not infer success from values or automatically retry a write.
      setBaseline({shared_ids:[...selected],internal_names:[...names],revision});
      // IDs only come from the server. A failed post-save refresh cannot turn
      // a confirmed commit into a failed write or invent private tag IDs.
      try {
        const fresh=await getProfileEditorialTags(tenantId,entity,entityId);
        setLoaded(fresh);setSelected(fresh.shared.map(t=>t.id));setInternal(fresh.internal.map(t=>t.name).join(", "));
        setBaseline({shared_ids:fresh.shared.map(t=>t.id),internal_names:fresh.internal.map(t=>t.name),revision:fresh.revision});
      } catch { /* The successful response/receipt remains durable proof. */ }
      setUncertain(false);return true;
    } catch(err){
      if(!(err instanceof ApiError&&err.status<500))setUncertain(true);
      setError(err instanceof ApiError&&err.status===409?"Profilen er endret siden du åpnet den. Utkastet er beholdt; les nytt grunnlag før du lagrer.":"Taggendringen kunne ikke bekreftes. Utkastet er beholdt. Oppdater siden før du forsøker igjen.");
      return false;
    } finally {writing.current=false;setSaving(false);}
  },[tenantId,entity,entityId,loaded,baseline,selected,names,catalog,context?.mode,dirty,uncertain]);
  const afterCommit=useCallback(async()=>{
    if(entityId===null)return;
    try {
      const fresh=await getProfileEditorialTags(tenantId,entity,entityId);
      setLoaded(fresh);setSelected(fresh.shared.map(t=>t.id));setInternal(fresh.internal.map(t=>t.name).join(", "));
      setBaseline({shared_ids:fresh.shared.map(t=>t.id),internal_names:fresh.internal.map(t=>t.name),revision:fresh.revision});
      setUncertain(false);setError(null);
    } catch {setUncertain(true);setError("Endringen er lagret. Les gjeldende taggstatus før neste endring.");throw new Error("COMMITTED_TAG_REFRESH_REQUIRED");}
  },[tenantId,entity,entityId]);
  const summary=[...catalog.filter(t=>selected.includes(t.id)).map(t=>t.name),...names.map(n=>`${n} (intern)`)].join(", ")||"Ingen tags valgt";
  const handle=useMemo<EditorialTagForm|null>(()=>context?.mode==="legacy"?null:{mode:context?.mode==="shared"&&loaded?"shared":"blocked",dirty,saving,summary,sharedNames:catalog.filter(t=>selected.includes(t.id)).map(t=>t.name).join(", "),internalNames:names.join(", "),error,save,discard,sharedDirty:Boolean(baseline&&JSON.stringify([...selected].sort((a,b)=>a-b))!==JSON.stringify([...baseline.shared_ids].sort((a,b)=>a-b))),profilePatch:{shared_ids:[...selected],internal_names:[...names]},afterCommit},[context?.mode,loaded,dirty,saving,summary,catalog,selected,names,error,save,discard,afterCommit]);
  useEffect(()=>{register(entity,handle);return()=>register(entity,null);},[register,entity,handle]);
  async function create(){
    if(!query.trim()||writing.current||!context?.can_create_shared)return;
    writing.current=true;setSaving(true);setError(null);
    try {
      const result=await createSharedEditorialTag(tenantId,query.trim());
      setCatalog(rows=>[...rows.filter(t=>t.id!==result.id),result]);
      setSelected(ids=>[...new Set([...ids,result.id])]);setQuery("");
    } catch {setUncertain(true);setError("Opprettingen kunne ikke bekreftes. Les gjeldende katalog før du forsøker igjen.");}
    finally {writing.current=false;setSaving(false);}
  }
  if(context?.mode==="legacy")return <>{props.children}</>;
  if(!loaded||context?.mode!=="shared")return <p role={error||context?.mode==="unavailable"?"alert":"status"}>{error??(context?.mode==="unavailable"?"Taggredigering er midlertidig utilgjengelig.":"Henter tags…")}</p>;
  const disabled=saving||uncertain||Boolean(props.disabled);
  const filtered=(kind==="shared_editorial"?catalog:loaded.internal_catalog).filter(t=>t.name.toLocaleLowerCase("nb").includes(query.toLocaleLowerCase("nb")));
  return <div className="editorial-tags-field" aria-label="Felles og interne tags">
    <div className="internal-tag-chips" role="group" aria-label="Valgte tags">
      {catalog.filter(t=>selected.includes(t.id)).map(t=><button type="button" className="mini-pill tag" key={`shared:${t.id}`} disabled={disabled||!loaded.can_write_shared} aria-label={`Fjern felles tag ${t.name}`} onClick={()=>setSelected(ids=>ids.filter(id=>id!==t.id))}>{t.name} ×</button>)}
      {names.map(name=><button type="button" className="mini-pill internal-tag" key={`internal:${name}`} disabled={disabled||!loaded.can_write_internal} aria-label={`Fjern intern tag ${name}`} onClick={()=>setInternal(names.filter(n=>n!==name).join(", "))}>{name} · intern ×</button>)}
    </div>
    <div className="internal-tag-chips" role="radiogroup" aria-label="Taggtype">
      <label className="mini-pill tag"><input type="radio" name={`tag-type-${tenantId}-${entity}-${entityId}`} checked={kind==="shared_editorial"} onChange={()=>setKind("shared_editorial")} />Felles tag</label>
      <label className="mini-pill internal-tag"><input type="radio" name={`tag-type-${tenantId}-${entity}-${entityId}`} checked={kind==="internal"} onChange={()=>setKind("internal")} />Intern tag</label>
    </div>
    <Field label="Søk tag"><input value={query} disabled={disabled} onChange={e=>setQuery(e.target.value)} placeholder="Søk etter navn" /></Field>
    <div className="internal-tag-chips" role="group" aria-label={kind==="shared_editorial"?"Felles taggforslag":"Interne taggforslag"}>
      {filtered.slice(0,12).map(t=><button type="button" className={`mini-pill ${kind==="internal"?"internal-tag":"tag"}`} key={`${t.kind}:${t.id}`} disabled={disabled||(kind==="internal"?!loaded.can_write_internal:!loaded.can_write_shared)} onClick={()=>kind==="shared_editorial"?setSelected(ids=>[...new Set([...ids,t.id])]):setInternal([...new Set([...names,t.name])].join(", "))}>{t.name}</button>)}
    </div>
    {kind==="shared_editorial"?<button type="button" className="ghost-button" disabled={disabled||!context.can_create_shared||!query.trim()} onClick={()=>void create()}>Opprett felles tag</button>:<Field label="Interne tags"><input value={internal} disabled={disabled||!loaded.can_write_internal} onChange={e=>setInternal(e.target.value)} placeholder="Skill egne interne tags med komma" /></Field>}
    <small className="meta">Felles tags kan brukes i samme samarbeid. Interne tags er kun for eget Musikkontor. Lagres med profilen.</small>
    {error?<p role="alert" className="field-error">{error}</p>:null}
  </div>;
}
