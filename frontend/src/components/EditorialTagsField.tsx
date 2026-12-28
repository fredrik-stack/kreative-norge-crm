import {formatTagInput,parseTagInput,tagEntry} from "../tagInput";
import { useCallback,useEffect,useMemo,useRef,useState,type ReactNode } from "react";
import { ApiError,getManagedProfiles,createSharedEditorialTag,getEditorialTagContext,getProfileEditorialTags,readBackEditorialTags,saveProfileEditorialTags,type EditorialTag,type EditorialTagContext,type ProfileEditorialTags } from "../api";
import type { EditorialEntity,EditorialTagForm } from "../editorialTagForms";

import { Field } from "./Field";

export function EditorialTagsField(props:{tenantId:number;entity:EditorialEntity;entityId:number|null;register:(entity:EditorialEntity,form:EditorialTagForm|null)=>void;children:ReactNode;disabled?:boolean}) {
  const {tenantId,entity,entityId,register}=props;
  const [context,setContext]=useState<EditorialTagContext|null>(null);
  const [loaded,setLoaded]=useState<ProfileEditorialTags|null>(null);
  const [catalog,setCatalog]=useState<EditorialTag[]>([]);
  const [selected,setSelected]=useState<number[]>([]);
  const [baseline,setBaseline]=useState<{shared_ids:number[];internal_names:string[];revision:string}|null>(null);
  const [names,setInternal]=useState<string[]>([]);
  const [query,setQuery]=useState("");
  const [privateQuery,setPrivateQuery]=useState("");
  const [error,setError]=useState<string|null>(null);
  const [saving,setSaving]=useState(false);
  const [uncertain,setUncertain]=useState(false);
  const writing=useRef(false);
  const [retry,setRetry]=useState(0);
  const [checkCatalog,setCheckCatalog]=useState(false);
  useEffect(()=>{
    let cancelled=false;
    let contextReceived=false;
    setCheckCatalog(false);setContext(null);setLoaded(null);setCatalog([]);setSelected([]);setBaseline(null);setInternal([]);setQuery("");setPrivateQuery("");setError(null);setUncertain(false);
    void getEditorialTagContext(tenantId).then(async ctx=>{
      if(cancelled)return;contextReceived=true;setContext(ctx);setCatalog(ctx.shared_catalog??[]);
      if(ctx.mode!=="shared")return;
      if(entityId===null){
        if(!ctx.profile_journey){setError("Lagre profilen før du velger tags.");return;}
        const rows=await getManagedProfiles(tenantId,entity).catch(()=>[]);
        if(cancelled)return;
        const internal_catalog=[...new Map(rows.flatMap(r=>r.internal_tags??[]).map(t=>[t.name,t])).values()];
        setLoaded({shared:[],internal:[],internal_catalog,revision:"",can_write_shared:true,can_write_internal:true});
        setBaseline({shared_ids:[],internal_names:[],revision:""});
        return;
      }
      const data=await getProfileEditorialTags(tenantId,entity,entityId);
      if(cancelled)return;
      setLoaded(data);setBaseline({shared_ids:data.shared.map(t=>t.id),internal_names:data.internal.map(t=>t.name),revision:data.revision});setSelected(data.shared.map(t=>t.id));setInternal(data.internal.map(t=>t.name));
    }).catch(err=>{
      if(cancelled)return;
      if(err instanceof ApiError&&err.status===404&&!contextReceived){setContext({mode:"legacy",enabled:false});return;}
      setError("Tags kunne ikke hentes. Utkastet er beholdt; oppdater status før du lagrer.");
    });
    return()=>{cancelled=true;};
  },[tenantId,entity,entityId,retry]);

  const dirty=uncertain||Boolean(baseline&&(JSON.stringify([...selected].sort((a,b)=>a-b))!==JSON.stringify([...baseline.shared_ids].sort((a,b)=>a-b))||JSON.stringify([...names].sort())!==JSON.stringify([...baseline.internal_names].sort())));
  const discard=useCallback(()=>{
    if(writing.current||!baseline)return;
    setSelected([...baseline.shared_ids]);setInternal(baseline.internal_names);setQuery("");setPrivateQuery("");setCheckCatalog(false);setUncertain(false);setError(null);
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
        setLoaded(fresh);setSelected(fresh.shared.map(t=>t.id));setInternal(fresh.internal.map(t=>t.name));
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
      setLoaded(fresh);setSelected(fresh.shared.map(t=>t.id));setInternal(fresh.internal.map(t=>t.name));
      setBaseline({shared_ids:fresh.shared.map(t=>t.id),internal_names:fresh.internal.map(t=>t.name),revision:fresh.revision});
      setUncertain(false);setError(null);
    } catch {setUncertain(true);setError("Endringen er lagret. Les gjeldende taggstatus før neste endring.");throw new Error("COMMITTED_TAG_REFRESH_REQUIRED");}
  },[tenantId,entity,entityId]);
  const summary=[...catalog.filter(t=>selected.includes(t.id)).map(t=>t.name),...names.map(n=>`${n} (intern)`)].join(", ");
  const handle=useMemo<EditorialTagForm|null>(()=>context?.mode==="legacy"?null:{mode:context?.mode==="shared"&&loaded&&!uncertain?"shared":"blocked",dirty,saving,summary,sharedNames:catalog.filter(t=>selected.includes(t.id)).map(t=>t.name).join(", "),internalNames:names.join(", "),error,save,discard,sharedDirty:Boolean(baseline&&JSON.stringify([...selected].sort((a,b)=>a-b))!==JSON.stringify([...baseline.shared_ids].sort((a,b)=>a-b))),profilePatch:{shared_ids:[...selected],internal_names:[...names]},afterCommit},[context?.mode,loaded,dirty,saving,summary,catalog,selected,names,error,save,discard,afterCommit]);
  useEffect(()=>{register(entity,handle);return()=>register(entity,null);},[register,entity,handle]);
  async function create(name:string,rest:string){
    if(!query.trim()||writing.current||!context?.can_create_shared)return;
    writing.current=true;setSaving(true);setError(null);
    try {
      const result=await createSharedEditorialTag(tenantId,name);
      setCatalog(rows=>[...rows.filter(t=>t.id!==result.id),result]);
      setSelected(ids=>[...new Set([...ids,result.id])]);setQuery(rest);
    } catch(reason){
      if(reason instanceof ApiError&&reason.status<500)setError("Taggen ble avvist. Kontroller navnet og tilgangen.");
      else {setCheckCatalog(true);setUncertain(true);setError("Opprettingen kunne ikke bekreftes. Kontroller katalogen og velg taggen hvis den finnes.");}
    }
    finally {writing.current=false;setSaving(false);}
  }
  async function refreshCatalog(){
    if(writing.current)return;
    writing.current=true;setSaving(true);
    try{
      const latest=await getEditorialTagContext(tenantId);
      if(latest.mode!=="shared"||!latest.shared_catalog)throw new Error("NO_CATALOG");
      setContext(latest);setCatalog(latest.shared_catalog);setCheckCatalog(false);
      setUncertain(false);setError(null);
    }catch{setError("Katalogen kunne ikke hentes. Prøv igjen.");}
    finally{writing.current=false;setSaving(false);}
  }
  if(context?.mode==="legacy")return <>{props.children}</>;
  if(!loaded||context?.mode!=="shared")return <p role={error||context?.mode==="unavailable"?"alert":"status"}>{error??(context?.mode==="unavailable"?"Taggredigering er midlertidig utilgjengelig.":"Henter tags…")}
    {(error||context?.mode==="unavailable")&&<button type="button" className="table-link"
      onClick={()=>setRetry(k=>k+1)}>Hent tags på nytt</button>}</p>;
  const disabled=saving||uncertain||Boolean(props.disabled);
  function picker(privateTag:boolean) {
    const text=privateTag?privateQuery:query;
    const update=privateTag?setPrivateQuery:setQuery;
    const label=privateTag?"Interne tags":"Tags";
    const locked=disabled||(privateTag?!loaded?.can_write_internal:!loaded?.can_write_shared);
    const options=privateTag?loaded?.internal_catalog??[]:catalog;
    const normalize=(name:string)=>name.trim().normalize("NFC").toLocaleLowerCase("nb");
    const tokens=parseTagInput(text);
    const term=tokens[0]??"";
    const match=options.find(t=>normalize(t.name)===normalize(term));
    const rest=formatTagInput(tokens.slice(1));
    const chosen=privateTag?names:catalog.filter(t=>selected.includes(t.id)).map(t=>t.name);
    const available=options.filter(t=>!chosen.includes(t.name)&&normalize(t.name).includes(normalize(term)));
    const cls="mini-pill "+(privateTag?"internal-tag":"tag");
    function add(item?:EditorialTag){
      if(locked)return;
      if(privateTag)setInternal(prev=>[...new Set([...prev,item?.name??term])]);
      else if(item)setSelected(prev=>[...new Set([...prev,item.id])]);
      update(rest);
    }
    function type(next:string, pasted:boolean) {
      // Keep the unfinished token, including quotes and spaces, exactly as typed.
      const {parts,remainder}=tagEntry(next,pasted);
      if(!parts.length){update(remainder);return;}
      const unresolved:string[]=[];
      const known=new Set(chosen.map(normalize));
      for(const part of parts) {
        const key=normalize(part);
        if(known.has(key))continue;
        known.add(key);
        const hit=options.find(t=>normalize(t.name)===key);
        if(privateTag&&part.length<=100)setInternal(prev=>[...prev,hit?.name??part]);
        else if(!privateTag&&hit)setSelected(prev=>[...new Set([...prev,hit.id])]);
        else unresolved.push(part);
      }
      update((unresolved.length?formatTagInput(unresolved)+",":"")+remainder);
    }
    const canAdd=term&&term.length<=100&&!match&&!chosen.some(n=>normalize(n)===normalize(term))&&(privateTag||context?.can_create_shared);
    return <div className="profile-tag-picker">
      <Field label={label} labelAction={<small className="meta">{chosen.length} valgt</small>}>
        <input value={text} disabled={locked} maxLength={4096} placeholder={privateTag?"Søk i interne tags":"Søk i tags"}
          onChange={e=>type(e.target.value,(e.nativeEvent as InputEvent).inputType==="insertFromPaste")} onKeyDown={e=>{
            if(e.key!=="Enter")return;
            e.preventDefault();
            if(match)add(match);
            else if(canAdd&&privateTag)add();
          }}/>
      </Field>
      <small className="meta">{privateTag?"Skill interne tags med komma":"Skill tags med komma"}</small>
      {chosen.length>0 && <div className="internal-tag-chips">
        {chosen.map(name=><button className={cls} type="button" key={name} disabled={locked}
          aria-label={(privateTag?"Fjern intern tag ":"Fjern tag ")+name}
          onClick={()=>privateTag?setInternal(names.filter(n=>n!==name)):setSelected(selected.filter(id=>!catalog.some(t=>t.id===id&&t.name===name)))}>
          {name} ×</button>)}
      </div>}
      <div className="internal-tag-chips" role="group" aria-label={privateTag?"Interne taggforslag":"Taggforslag"}>
        {available.slice(0,8).map(t=><button key={t.id} type="button" className={cls} disabled={locked}
          onClick={()=>add(t)}>{t.name}</button>)}
        {canAdd && <button type="button" className="table-link" disabled={locked}
          onClick={()=>privateTag?add():void create(term,rest)}>{privateTag?"Legg til intern tag":"Opprett tag"} «{term}»</button>}
      </div>
      {privateTag && <small className="meta">Bare for eget Musikkontor.</small>}
    </div>;
  }
  return <div className="editorial-tags-field"><div className="editorial-tags-body" role="group" aria-label="Valgte tags">
    {checkCatalog&&<button type="button" className="table-link" disabled={saving||props.disabled}
      onClick={()=>void refreshCatalog()}>Kontroller katalogen</button>}
    {picker(false)}{picker(true)}</div>
    {error && <p role="alert" className="field-error">{error}</p>}
  </div>;
}
