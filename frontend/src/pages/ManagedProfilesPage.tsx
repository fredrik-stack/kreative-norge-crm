import {ManagedActorCreate, managedActorError} from "./ManagedActorCreate";
import {OrganizationNumberField} from "../components/OrganizationNumberField";
import {useEditor} from "../context/EditorContext";
import {getPlaceContext} from "../api";
import {editorSearchText, editorTagChoices, matchesEditorTag} from "../editorTagFilter";
import {ManagedCards} from "../components/ManagedCards";
import { ActorArchive, ArchiveActionButton } from "../components/ActorArchive";
import {OrganizationImagePanel} from "./OrganizationsPage";
import {ImageHomeControl} from "../components/ImageHomeControl";
import {ImagePickerTrigger,ProfileThumbnail} from "../components/ProfileThumbnail";
import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {Link,useNavigate,useParams,useLocation,useNavigationType} from "react-router-dom";
import {ApiError,getManagedProfiles,getManagedProfile,saveManagedProfile,readBackManagedProfile,type ManagedProfile,type ManagedProfileRow,type ImageHomeContext} from "../api";
import type {EditorialEntity,EditorialTagForm} from "../editorialTagForms";
import {EditorialTagsField} from "../components/EditorialTagsField";
import {Field} from "../components/Field";
import {ManagedActorContacts} from "../components/ManagedActorContacts";
export type ManagedForm = {dirty:boolean;saving:boolean;save:()=>Promise<boolean>;discard:()=>void};

type ManagedProps = {tenantId:number;entity:EditorialEntity;register:(form:ManagedForm|null)=>void;contactJourney?:boolean};

export function ManagedProfilesPage(props:ManagedProps) {
  const {orgId} = useParams();
  if (props.entity==="organization" && orgId==="new") return <ManagedActorCreate tenantId={props.tenantId} register={props.register}/>;
  return <ManagedExistingProfiles {...props}/>;
}

function ManagedExistingProfiles({tenantId,entity,register,contactJourney=false}:ManagedProps) {
  const {canWrite} = useEditor();
  const [placeEnabled,setPlaceEnabled] = useState(false);
  const [placeQuery,setPlaceQuery] = useState("");
  const navigate=useNavigate();
  const params=useParams();const selected=Number(entity==="organization"?params.orgId:params.personId)||null;
  useEffect(()=>{
    let active = true;
    setPlaceQuery("");setPlaceEnabled(false);
    if(entity==="organization" && selected!==null) {
      void getPlaceContext(tenantId).then(value=>{if(active)setPlaceEnabled(value.enabled);}).catch(()=>{});
    }
    return ()=>{active=false;};
  },[selected,entity,tenantId]);
  const [homeBusy,setHomeBusy]=useState(false);
  const [imageHome,setImageHome]=useState<ImageHomeContext|null>(null);const [imageBusy,setImageBusy]=useState(false);
  const [rows,setRows]=useState<ManagedProfileRow[]>([]);
  const [loaded,setLoaded]=useState<ManagedProfile|null>(null);
  const [values,setValues]=useState<Record<string,string|boolean|null>>({});
  const [note,setNote]=useState("");const [deletingNote,setDeletingNote]=useState(false);
  const [tagForm,setTagForm]=useState<EditorialTagForm|null>(null);
  const registerTags=useCallback((_entity:EditorialEntity,form:EditorialTagForm|null)=>setTagForm(form),[]);
  const [query,setQuery]=useState("");const [tagKey,setTagKey]=useState("");
  const [tagInput,setTagInput]=useState("");
  const [category,setCategory]=useState("");
  const [showTags,setShowTags]=useState(false);
  const [ready,setReady]=useState(false);
  const location=useLocation();
  const navigationType=useNavigationType();
  useEffect(()=>{
    if(navigationType!=="POP"&&location.state?.editorHome){setQuery("");setTagKey("");setTagInput("");setCategory("");setShowTags(false);}
  },[location.key,navigationType]);
  const [confirmed,setConfirmed]=useState(false);const [saving,setSaving]=useState(false);const [uncertain,setUncertain]=useState(false);
  const [error,setError]=useState<string|null>(null);const [status,setStatus]=useState<string|null>(null);
  const writing=useRef(false);const generation=useRef(0);
  const path=entity==="organization"?"organizations":"people";
  const reload=useCallback(async()=>setRows(await getManagedProfiles(tenantId,entity)),[tenantId,entity]);
  useEffect(()=>{let active=true;setRows([]);setReady(false);setQuery("");setTagKey("");setTagInput("");setCategory("");setShowTags(false);getManagedProfiles(tenantId,entity).then(data=>{if(active){setRows(data);setReady(true);}}).catch(()=>{if(active){setReady(true);setError("Profiler kunne ikke hentes. Prøv igjen.");}});return()=>{active=false;};},[tenantId,entity]);
  useEffect(()=>{const current=++generation.current;setLoaded(null);setImageHome(null);setImageBusy(false);setValues({});setNote("");setDeletingNote(false);setConfirmed(false);setUncertain(false);setError(null);setStatus(null);
    if(selected!==null)void getManagedProfile(tenantId,entity,selected).then(data=>{if(current!==generation.current)return;setLoaded(data);setValues(data.core);setNote(data.note.value??"");}).catch(()=>{if(current===generation.current)setError("Profilen kunne ikke hentes. Ingen private legacydata brukes som fallback.");});
    return()=>{generation.current++;};
  },[tenantId,entity,selected]);
  const coreDirty=Boolean(loaded&&JSON.stringify(values)!==JSON.stringify(loaded.core));
  const noteDirty=Boolean(loaded&&(deletingNote||note!==(loaded.note.value??"")));
  const dirty=coreDirty||noteDirty||Boolean(tagForm?.dirty)||uncertain;
  const publicEffect=Boolean(entity==="organization"&&(loaded?.core.is_published||values.is_published)&&(coreDirty||tagForm?.sharedDirty));
  const discard=useCallback(()=>{if(!loaded||writing.current)return;setValues(loaded.core);setNote(loaded.note.value??"");setDeletingNote(false);setConfirmed(false);setUncertain(false);setError(null);setPlaceQuery("");tagForm?.discard();},[loaded,tagForm]);
  const save=useCallback(async()=>{
    if(imageBusy||homeBusy||writing.current||uncertain||tagForm?.saving||!loaded||selected===null||!tagForm||tagForm.mode!=="shared"||!tagForm.profilePatch)return false;
    if(!dirty)return true;
    if(publicEffect&&!confirmed){setError("Bekreft den globale PUBLIC-effekten før du lagrer.");return false;}
    writing.current=true;setSaving(true);setError(null);setStatus(null);
    const payload={revision:loaded.revision,operation_id:crypto.randomUUID(),values:coreDirty?values:{},note_patch:noteDirty?(deletingNote?{action:"delete" as const}:{action:"set" as const,value:note}):null,tag_patch:tagForm.dirty?tagForm.profilePatch:null,confirmed_public:confirmed};
    try {
      try {await saveManagedProfile(tenantId,entity,selected,payload);}
      catch(err){
        if(err instanceof ApiError&&err.status<500)throw err;
        const receipt=await readBackManagedProfile(tenantId,entity,selected,payload.revision,payload.operation_id);
        if(!receipt.committed||!receipt.current){setUncertain(true);throw new Error("Uavklart commit");}
      }
      setStatus("Profilen er lagret.");
      try {
        const fresh=await getManagedProfile(tenantId,entity,selected);
        setLoaded(fresh);setValues(fresh.core);setNote(fresh.note.value??"");setDeletingNote(false);setConfirmed(false);
        await tagForm.afterCommit?.();await reload();setUncertain(false);
      } catch {setUncertain(true);setError("Lagringen er bekreftet. Last inn gjeldende status før neste endring.");}
      return true;
    } catch(err){
      if(!(err instanceof ApiError&&err.status<500))setUncertain(true);
      setError(managedActorError(err)??(err instanceof ApiError&&err.status===409?"Profilen er endret. Utkastet er beholdt; les nytt grunnlag før ny lagring.":"Endringen kunne ikke bekreftes. Utkastet er beholdt. Ingen automatisk gjentakelse."));return false;
    } finally {writing.current=false;setSaving(false);}
  },[tenantId,entity,selected,loaded,values,note,deletingNote,tagForm,uncertain,dirty,coreDirty,noteDirty,confirmed,publicEffect,reload,homeBusy,imageBusy]);
  const handle=useMemo(()=>({dirty,saving:saving||imageBusy||homeBusy||Boolean(tagForm?.saving),save,discard}),[dirty,saving,imageBusy,homeBusy,tagForm?.saving,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);
  const choices=useMemo(()=>editorTagChoices(rows.flatMap(row=>row.tags),rows.flatMap(row=>row.internal_tags)),[rows]);
  const categories=useMemo(()=>[...new Map(rows.flatMap(row=>row.categories??[]).map(item=>[item.id,item])).values()]
    .sort((a,b)=>a.name.localeCompare(b.name,"nb")),[rows]);
  const suggestions=choices.filter(tag=>editorSearchText(tag.name).includes(editorSearchText(tagInput)));
  const visible=rows.filter(row=>{
    if(category && !row.categories?.some(item=>String(item.id)===category))return false;
    if(tagKey && !matchesEditorTag(row,tagKey))return false;
    if(!tagKey && tagInput && !suggestions.some(tag=>matchesEditorTag(row,tag.key)))return false;
    const labels=[...row.tags,...row.internal_tags,...(row.categories??[]),...(row.subcategories??[])];
    const searchable=[row.name,row.full_name,row.description,row.email,row.note,row.place_text,row.org_number,
      ...labels.map(tag=>tag.name),...(row.contacts??[]).map(channel=>channel.value),
      ...(row.relations??[]).flatMap(link=>[link.organization_name,link.role,link.title])];
    return !query||editorSearchText(searchable.join(" ")).includes(editorSearchText(query));
  });
  const disabled=saving||imageBusy||homeBusy||uncertain||Boolean(tagForm?.saving);
  return <section className="editor-overview-layout managed-profiles" aria-label={entity==="organization"?"Felles aktører":"Felles personer"}>
    {selected===null && entity==="organization" && canWrite ? <Link className="primary-button" to="/organizations/new">Ny aktør</Link> : null}
    {selected===null && entity==="organization" && canWrite && <ActorArchive key={tenantId} tenantId={tenantId} onRestored={reload}/>}
    {selected===null && <div className="overview-tools assigned-tools">
      <Field label={entity==="organization"?"Søk aktører":"Søk personer"}>
        <input type="search" value={query} onChange={e=>setQuery(e.target.value)}
          placeholder={entity==="organization"?"Søk navn, sted, kategori eller tag":"Søk personer, aktører, kontaktinfo eller sted"}/>
      </Field>
      <div className="overview-tag-search" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setShowTags(false);}}>
        <Field label="Søk tag"><input value={tagInput} placeholder="Søk tag" onFocus={()=>setShowTags(true)}
          onKeyDown={e=>{if(e.key==="Escape")setShowTags(false);}}
          onChange={e=>{setShowTags(true);setTagInput(e.target.value);setTagKey("");}}/></Field>
        {showTags && suggestions.length>0 && <div className="overview-tag-suggestions" role="group" aria-label="Tag-forslag">
          {suggestions.map(tag=><button type="button" key={tag.key} className="overview-tag-suggestion"
            onMouseDown={e=>e.preventDefault()} onClick={()=>{setTagKey(tag.key);setTagInput(tag.name);setShowTags(false);}}>
            <span>{tag.name}</span><span className={"mini-pill "+(tag.kind==="internal"?"internal-tag":"tag")}>
              {tag.kind==="internal"?"Intern tag":"Felles tag"}</span>
          </button>)}
        </div>}
      </div>
      {categories.length>0 && <Field label="Hovedkategori"><select value={category} onChange={e=>setCategory(e.target.value)}>
        <option value="">Alle hovedkategorier</option>
        {categories.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
      </select></Field>}
    </div>}
    {error?<p role="alert" className="banner error">{error}</p>:null}{status?<p role="status">{status}</p>:null}
    {selected===null?<ManagedCards rows={rows} visibleRows={visible} ready={ready}
      tenantId={tenantId} entity={entity} canWrite={canWrite} contactJourney={contactJourney}/>:loaded?<form className="managed-profile-form" onSubmit={e=>{e.preventDefault();void save();}}>
      <Link to={`/${path}`}>Tilbake til oversikten</Link>
      {entity==="organization"&&imageHome?.can_write_private_image
        ? <ImagePickerTrigger url={rows.find(r=>r.id===selected)?.image?.square.url} kind={rows.find(r=>r.id===selected)?.image?.kind} name={String(values.name??values.full_name??"")}/>
        : <ProfileThumbnail url={rows.find(r=>r.id===selected)?.image?.square.url} kind={rows.find(r=>r.id===selected)?.image?.kind} name={String(values.name??values.full_name??"")}/>}
      <h1>{entity==="organization"?"Rediger aktør":"Rediger person"}</h1>
      <Field label="Navn"><input value={String(values[entity==="organization"?"name":"full_name"]??"")} disabled={disabled||!loaded.can_write_core||(entity==="person"&&contactJourney)} onChange={e=>setValues(v=>({...v,[entity==="organization"?"name":"full_name"]:e.target.value}))}/></Field>
      {entity==="organization" && selected!==null ? <fieldset className="profile-fields" disabled={disabled||!loaded.can_write_core}>
        <OrganizationNumberField tenantId={tenantId} managedId={selected} placeEnabled={placeEnabled}
          draft={{name:String(values.name??""),org_number:String(values.org_number??""),website_url:String(values.website_url??""),municipalities:placeQuery}}
          change={({municipalities,...fields})=>{
            if(municipalities)setPlaceQuery(municipalities);
            setValues(current=>({...current,...fields}));
          }}/>
        <Field label="Nettside"><input type="url" value={String(values.website_url??"")}
          onChange={e=>setValues(current=>({...current,website_url:e.target.value||null}))}/></Field>
        {placeQuery && placeEnabled && <p>Kommuneforslag fra BRREG. <Link to={`/organizations/${selected}/places`} state={{municipality:placeQuery}}>
          Finn «{placeQuery}» i Steder</Link> og velg riktig kobling der.</p>}
      </fieldset> : null}
      {entity==="person"&&contactJourney?<p><Link to={`/people/${selected}/contacts`}>Rediger person, kontakter og aktørkoblinger</Link></p>:null}
      {entity==="organization"&&contactJourney&&selected?<ManagedActorContacts tenantId={tenantId} actorId={selected} disabled={dirty||disabled}/>:null}
      {entity==="organization"?<><Field label="Beskrivelse"><textarea value={String(values.description??"")} disabled={disabled||!loaded.can_write_core} onChange={e=>setValues(v=>({...v,description:e.target.value}))}/></Field><Field label="Offisiell aktøre-post"><input type="email" value={String(values.email??"")} disabled={disabled||!loaded.can_write_core} onChange={e=>setValues(v=>({...v,email:e.target.value}))}/></Field><label><input type="checkbox" checked={values.is_published===true} disabled={disabled||!loaded.can_publish} onChange={e=>setValues(v=>({...v,is_published:e.target.checked}))}/>Vis aktøren offentlig</label></>:null}
      {entity==="organization"?<ImageHomeControl key={`${tenantId}:${selected}`} tenantId={tenantId} organizationId={selected} disabled={dirty||saving||imageBusy||Boolean(tagForm?.saving)} onBusy={setHomeBusy} onContext={setImageHome}/>:null}
      {entity==="organization"&&imageHome?.can_write_private_image?<OrganizationImagePanel key={`${tenantId}:${selected}:${imageHome.revision.revision}`} tenantId={tenantId} organizationId={selected} organizationName={String(values.name??"")} apiMode="managed" disabled={uncertain||saving||homeBusy||Boolean(tagForm?.saving)} onBusyChange={setImageBusy} onImageChanged={(url,kind)=>{setRows(current=>current.map(row=>row.id===selected?{...row,image:url?{kind:kind??"asset",square:{url}}:null}:row));void reload().catch(()=>setError("Bildet er lagret. Oversikten kunne ikke oppdateres."));}}/>:null}
      <h2>Felles og interne tags</h2><EditorialTagsField tenantId={tenantId} entity={entity} entityId={selected} register={registerTags} disabled={disabled}>{null}</EditorialTagsField>
      <Field label="Privat notat"><textarea value={note} disabled={disabled||!loaded.can_write_private||deletingNote} onChange={e=>setNote(e.target.value)} /></Field>
      <small>Notatet tilhører ditt aktive Musikkontor og vises aldri offentlig.</small>
      <button type="button" className="ghost-button" disabled={disabled||!loaded.can_write_private||loaded.note.state==="absent"||loaded.note.state==="deleted"} onClick={()=>setDeletingNote(true)}>Fjern privat notat</button>
      {deletingNote?<p role="status">Notatet fjernes når du lagrer profilen.</p>:null}
      {publicEffect?<label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>setConfirmed(e.target.checked)}/>Jeg bekrefter at endringen gjelder aktøren i hele samarbeidet og på PUBLIC.</label>:null}
      <p className="meta">Øvrige eksisterende profilopplysninger er bevart. Kontakt-/relasjons- og stedsredigering åpnes gjennom sine egne godkjente overganger.</p>
      <div className="profile-form-actions"><button className="primary-button" disabled={disabled||!dirty||tagForm?.mode!=="shared"}>Lagre profil</button><button type="button" className="ghost-button" disabled={disabled||!dirty} onClick={discard}>Forkast endringer</button></div>
      {entity==="organization" && selected && loaded.can_write_core && <ArchiveActionButton
        key={`archive:${tenantId}:${selected}`} tenantId={tenantId} actorId={selected} disabled={dirty||disabled}
        onDone={async()=>{await reload();navigate("/organizations");}}/>}
    </form>:<p role="status">Henter profil…</p>}
  </section>;
}
