import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {Link,useNavigate,useParams} from "react-router-dom";
import {ApiError,getContactProfile,getManagedProfile,getManagedProfiles,getPlaceContext,
  type ManagedValues,type PlaceContext,type PlaceRecord} from "../api";
import type {ManagedForm} from "./ManagedProfilesPage";
import {managedActorError,managedActorField} from "./ManagedActorCreate";
import {Field} from "../components/Field";
import {ProfileSection,revealInvalidProfileField} from "../components/ProfileSection";
import {ProfileSave,usePublicConfirmation} from "../components/ProfileSave";
import {ProfileClassification} from "../components/ManagedActorFields";
import {EditorialTagsField} from "../components/EditorialTagsField";
import type {EditorialEntity,EditorialTagForm} from "../editorialTagForms";
import {PlacePicker} from "../components/PlacePicker";
import {makeDraft,PersonChannels,PersonEdges,type PersonDraft} from "../components/PersonFields";
import {personChange,type PersonState} from "./personSave";
import {useEditor} from "../context/EditorContext";

const links=[["website_url","Nettside"],["instagram_url","Instagram"],["tiktok_url","TikTok"],
  ["linkedin_url","LinkedIn"],["facebook_url","Facebook"],["youtube_url","YouTube"]];
function message(error:unknown){
  const code=error instanceof ApiError?(error.data as {code?:string})?.code:undefined;
  if(code==="STALE_REVISION")return "Grunnlaget er endret. Utkastet er beholdt. Last inn gjeldende status før ny lagring.";
  if(code==="CONTACT_IN_USE")return "Kanalen brukes offentlig. Fjern valget i Rediger aktør før du sletter den.";
  if(code==="DUPLICATE_CONTACT")return "Behold én rad per e-postadresse eller telefonnummer.";
  if(code==="INVALID_CONTACT_VALUE")return "Kontroller e-post, telefon og land for nasjonale numre.";
  return managedActorError(error)??"Lagringen ble avvist. Kontroller feltene og tilgangen. Utkastet er beholdt.";
}
const emptyState=():PersonState=>({
  contacts:{full_name:"",contacts:[],relations:[],actors:[],revision:"",can_write:true},
  profile:{core:{},revision:"",note:{state:"absent",value:null,revision:0},can_publish:false,can_write_private:true,can_write_core:true},
});

export function ContactProfilePage({tenantId,register}:{tenantId:number;register:(form:ManagedForm|null)=>void}){
  const params=useParams(),navigate=useNavigate();
  const person=Number(params.personId)||null, actor=Number(params.orgId)||null;
  const {canWrite}=useEditor();
  const [base,setBase]=useState<PersonState>();
  const [draft,setDraft]=useState<PersonDraft>();
  const [values,setValues]=useState<ManagedValues>({});
  const [note,setNote]=useState(""),[remove,setRemove]=useState(false);
  const [places,setPlaces]=useState<PlaceContext>(),[place,setPlace]=useState<PlaceRecord>();
  const [placeBusy,setPlaceBusy]=useState(false);
  const [tags,setTags]=useState<EditorialTagForm|null>(null);
  const registerTags=useCallback((_:EditorialEntity,form:EditorialTagForm|null)=>setTags(form),[]);
  const [saving,setSaving]=useState(false),[uncertain,setUncertain]=useState(false);
  const [saved,setSaved]=useState<number>();
  const [error,setError]=useState(""),[field,setField]=useState<string>();
  const [reloadKey,reloadTags]=useState(0);
  const pending=useRef<ReturnType<ReturnType<typeof personChange>["operation"]>|null>(null);
  const [canRetry,setRetry]=useState(false);
  const busy=useRef(false),generation=useRef(0);
  const {ask,confirmation}=usePublicConfirmation();
  const apply=useCallback((state:PersonState)=>{
    setBase(state);setDraft(makeDraft(state.contacts));setValues(state.profile.core);
    setNote(state.profile.note.value??"");setRemove(false);setPlace(undefined);
    setError("");setField(undefined);setUncertain(false);setRetry(false);pending.current=null;
  },[]);
  const load=useCallback(async()=>{
    if(person){
      const [contacts,profile]=await Promise.all([getContactProfile(tenantId,person),getManagedProfile(tenantId,"person",person)]);
      if(profile.core.full_name!==contacts.full_name)throw new Error("STALE_REVISION");
      return {contacts,profile};
    }
    const state=emptyState();
    if(actor){
      const org=(await getManagedProfiles(tenantId,"organization")).find(a=>a.id===actor);
      if(!org?.name)throw new Error("OUT_OF_SCOPE");
      state.contacts.actors=[{id:actor,name:org.name,is_published:Boolean(org.is_published)}];
      state.contacts.relations=[{organization_id:actor,title:null,role:null,status:"ACTIVE",publish_person:false,public_contact_ids:[]}];
    }else if(params.personId!=="new")throw new Error("OUT_OF_SCOPE");
    return state;
  },[tenantId,person,params.personId,actor]);
  useEffect(()=>{
    const current=++generation.current;
    busy.current=false;pending.current=null;setBase(undefined);setDraft(undefined);setTags(null);
    setPlaces(undefined);setError("");setSaving(false);setUncertain(false);setSaved(undefined);
    void load().then(state=>{if(current===generation.current)apply(state);})
      .catch(()=>{if(current===generation.current)setError("Person og kontakter kunne ikke hentes. Last inn på nytt.");});
    void getPlaceContext(tenantId).then(data=>{if(current===generation.current)setPlaces(data);}).catch(()=>{});
    return()=>{generation.current++;};
  },[tenantId,load,apply]);
  const change=useMemo(()=>base&&draft?personChange(base,draft,values,note,remove,tags,person,actor,place):null,
    [base,draft,values,note,remove,tags,person,actor,place]);
  const dirty=!saved&&(!!change?.dirty||uncertain);
  const disabled=!!(saving||uncertain||saved||!canWrite||!base?.contacts.can_write);
  const waiting=!!(placeBusy||tags?.saving||tags?.mode!=="shared");
  const discard=useCallback(()=>{
    if(!busy.current&&!uncertain&&base){apply(base);tags?.discard();reloadTags(k=>k+1);}
  },[base,tags,uncertain,apply]);

  const save=useCallback(async(mode:"save"|"check"|"retry"="save")=>{
    const checkOnly=mode==="check";
    if(!change||busy.current||!canWrite||!base?.contacts.can_write||(mode==="save"&&(uncertain||waiting))||(mode==="retry"&&!canRetry))return false;
    if(!dirty)return true;
    const form=document.getElementById("person-form") as HTMLFormElement;
    if(!checkOnly&&!form.reportValidity())return false;
    const current=generation.current;
    busy.current=true;
    try{
      if(!checkOnly&&change.details.length){
        const ok=await ask(<>{change.details.map(row=><div key={row.actor}>
          <strong>{row.actor}</strong>
          {row.before!==row.after?<><p>Før · {row.before}</p><p>Etter · {row.after}</p></>:
            <p>Aktøren er publisert. Endringen gir ingen nye synlige kontaktopplysninger.</p>}
        </div>)}</>);
        if(!ok||generation.current!==current)return false;
      }
      setSaving(true);setError("");setField(undefined);
      let id:number|null;
      setRetry(false);
      if(checkOnly)id=await pending.current?.check()??null;
      else{
        const op=mode==="retry"?pending.current:change.operation(tenantId);
        if(!op)throw new Error("NO_OPERATION");
        pending.current=op;
        try{id=await op.write();}
        catch(reason){
          if(reason instanceof ApiError&&reason.status<500&&mode!=="retry"){
            if(generation.current===current){
              pending.current=null;setField(managedActorField(reason));setError(message(reason));
            }
            return false;
          }
          id=await op.check();
          if(!id&&mode==="retry"&&reason instanceof ApiError&&reason.status<500&&
              (reason.data as {code?:string})?.code!=="OPERATION_ALREADY_COMMITTED"){
            if(current===generation.current){
              pending.current=null;setUncertain(false);setError(message(reason));
            }
            return false;
          }
        }
      }
      if(current!==generation.current)return false;
      if(!id){
        setUncertain(true);setRetry(true);
        setError("Ingen lagring funnet. Kontroller på nytt eller send samme utkast igjen.");
        return false;
      }
      // A later revision never authorizes a new creation. Reload the current record.
      const committed=id;
      pending.current={write:async()=>committed,check:async()=>committed};
      if(!person){setSaved(id);setUncertain(false);return true;}
      const fresh=await load();
      if(current!==generation.current)return false;
      apply(fresh);reloadTags(k=>k+1);
      return true;
    }catch{
      if(current===generation.current){
        setUncertain(true);setError("Kontroller lagret status før du fortsetter. Ingen ny lagring er sendt.");
      }
      return false;
    }finally{
      if(current===generation.current){busy.current=false;setSaving(false);}
    }
  },[base,change,canWrite,uncertain,canRetry,waiting,dirty,ask,tenantId,person,load,apply]);
  const handle=useMemo(()=>({dirty,saving:saving||placeBusy||!!tags?.saving,save:()=>save(),discard}),[dirty,saving,placeBusy,tags?.saving,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);
  useEffect(()=>{
    if(saved&&!dirty&&!saving){
      const timer=setTimeout(()=>navigate("/people/"+saved,{replace:true}),0);
      return()=>clearTimeout(timer);
    }
  },[saved,saving,dirty,navigate]);
  async function reload(){
    if(busy.current||!window.confirm("Forkast utkastet og hent gjeldende person?"))return;
    const current=generation.current;
    busy.current=true;setSaving(true);
    try{const fresh=await load();if(current===generation.current){apply(fresh);reloadTags(k=>k+1);}}
    catch{if(current===generation.current)setError("Gjeldende status kunne ikke hentes. Utkastet er beholdt.");}
    finally{if(current===generation.current){busy.current=false;setSaving(false);}}
  }
  if(!draft||!base)return <p role={error?"alert":"status"}>{error||"Henter person …"}</p>;
  const label=person?"Lagre person":"Opprett person";
  const locked=disabled||!base.profile.can_write_core;
  return <main className="workspace no-sidebar managed-profiles"><section className="panel people-editor">
    <form id="person-form" className="editor-form profile-form" onInvalidCapture={revealInvalidProfileField}
      onSubmit={e=>{e.preventDefault();void save();}}>
      <fieldset className="profile-fields" disabled={disabled}>
        <div className="editor-header profile-header">
          <div className="profile-heading">
            <Link className="profile-back" to={actor?"/organizations/"+actor:"/people"}>{actor?"← Til aktør":"← Til personoversikt"}</Link>
            <p className="eyebrow small">{person?"Person #"+person:"Ny person"}</p>
            <h2>{draft.full_name||"Ny person"}</h2>
            <p className="meta profile-scope">Lagre person lagrer også kontaktopplysningene.</p>
          </div>
          <button type="submit" className="primary-button" disabled={!dirty||waiting}>{label}</button>
        </div>
        <div className="grid two">
          <Field label="Fullt navn" name="full_name" required>
            <input required maxLength={255} value={draft.full_name} onChange={e=>setDraft({...draft,full_name:e.target.value})}/>
          </Field>
        </div>
        {places?.enabled&&(person?<div className="grid two"><div className="field"><span className="field-label">Sted</span>
          <Link to={"/people/"+person+"/places"}>Se og rediger steder</Link></div></div>:
          <ProfileSection title="Sted" summary={place?.name||"Ingen steder valgt"}>
            {place?<button type="button" className="table-link" onClick={()=>setPlace(undefined)}>Fjern valgt sted</button>:
              <PlacePicker tenant={tenantId} context={places} onSelect={setPlace} onBusy={setPlaceBusy} blocked={disabled}/>}
          </ProfileSection>)}
        <PersonChannels draft={draft} change={setDraft}/>
        {actor?<Field label={"Tittel hos "+base.contacts.actors[0].name}><input value={draft.relations[0].title??""}
          onChange={e=>setDraft({...draft,relations:[{...draft.relations[0],title:e.target.value||null}]})}/></Field>:
          person&&<PersonEdges profile={base.contacts} draft={draft} change={setDraft}/>}
        <ProfileSection title="Internt notat" summary={remove?"Fjernes ved lagring":note?"Notat er lagt inn":"Ingen notat"}>
          <Field label="Notat"><textarea disabled={remove||!base.profile.can_write_private} rows={3}
            value={note} onChange={e=>setNote(e.target.value)}/></Field>
          {base.profile.can_write_private&&!["absent","deleted"].includes(base.profile.note.state)&&
            <button type="button" className="table-link" onClick={()=>setRemove(!remove)}>{remove?"Angre fjerning":"Fjern notat"}</button>}
        </ProfileSection>
        <ProfileClassification values={values} change={patch=>setValues(v=>({...v,...patch}))} disabled={locked}
          tagSummary={tags?.summary} tagError={tags?.error??undefined}
          tags={<EditorialTagsField key={reloadKey} tenantId={tenantId} entity="person" entityId={person}
            register={registerTags} disabled={disabled}>{null}</EditorialTagsField>}/>
        <ProfileSection title="Lenker og sosiale medier" summary={String(values.website_url||"Nettside og sosiale profiler")}
          errors={[field?.endsWith("_url")?error:undefined]}>
          <div className="grid two">{links.map(([key,text])=><Field label={text} key={key} name={key}
            error={key===field?error:undefined}><input
            type={values[key]===base.profile.core[key]?"text":"url"} inputMode="url"
            pattern={values[key]===base.profile.core[key]?undefined:"[Hh][Tt][Tt][Pp][Ss]?://.+"}
            placeholder="https://" disabled={locked}
            value={String(values[key]??"")} onChange={e=>setValues({...values,[key]:e.target.value||null})}/></Field>)}</div>
        </ProfileSection>
      </fieldset>
    </form>
    <ProfileSave form="person-form" label={label} dirty={dirty} disabled={disabled||waiting}
      saving={saving} error={error} discard={discard}>
      {uncertain?<><button type="button" disabled={saving} className="ghost-button" onClick={()=>void save("check")}>Kontroller lagret status</button>
        {canRetry&&<button type="button" disabled={saving} className="ghost-button" onClick={()=>void save("retry")}>Send samme utkast igjen</button>}</>:
        error&&person&&<button type="button" className="ghost-button" disabled={saving} onClick={()=>void reload()}>Last inn gjeldende status</button>}
    </ProfileSave>
    {confirmation}
  </section></main>;
}
