import {ManagedActorCreate, managedActorError, managedActorField} from "./ManagedActorCreate";
import {ManagedActorFields,ActorDraftPreview} from "../components/ManagedActorFields";
import {ProfileSection,revealInvalidProfileField} from "../components/ProfileSection";
import {useEditor} from "../context/EditorContext";
import {getPlaceContext} from "../api";
import {editorSearchText, editorTagChoices, matchesEditorTag} from "../editorTagFilter";
import {ContactProfilePage} from "./ContactProfilePage";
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
  const {orgId,personId} = useParams();
  const {canWrite} = useEditor();
  if(props.entity==="person" && personId==="new") return props.contactJourney && canWrite ?
    <ContactProfilePage tenantId={props.tenantId} register={props.register}/> : <p role="alert">Ny person er ikke tilgjengelig.</p>;
  if (props.entity==="organization" && orgId==="new") return <ManagedActorCreate tenantId={props.tenantId} register={props.register}/>;
  return <ManagedExistingProfiles {...props}/>;
}

function ManagedExistingProfiles({tenantId,entity,register,contactJourney=false}:ManagedProps) {
  const editor = useEditor();
  const {canWrite} = editor;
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
  const [values,setValues]=useState<ManagedProfile["core"]>({});
  const [note,setNote]=useState("");const [deletingNote,setDeletingNote]=useState(false);
  const [tagForm,setTagForm]=useState<EditorialTagForm|null>(null);
  const registerTags=useCallback((_entity:EditorialEntity,form:EditorialTagForm|null)=>setTagForm(form),[]);
  const [query,setQuery]=useState("");const [tagKey,setTagKey]=useState("");
  const [tagInput,setTagInput]=useState("");
  const [category,setCategory]=useState("");
  const [subcategory,setSubcategory]=useState("");
  function resetFilters(){
    setQuery("");setTagKey("");setTagInput("");setCategory("");setSubcategory("");setShowTags(false);
  }
  const [showTags,setShowTags]=useState(false);
  const [ready,setReady]=useState(false);
  const [listFailed,setListFailed]=useState(false);
  const location=useLocation();
  const navigationType=useNavigationType();
  useEffect(()=>{
    if(navigationType!=="POP"&&location.state?.editorHome){resetFilters();}
  },[location.key,navigationType]);
  const [confirmed,setConfirmed]=useState(false);const [saving,setSaving]=useState(false);const [uncertain,setUncertain]=useState(false);
  const [errorField,setErrorField]=useState<string>();
  const [error,setError]=useState<string|null>(null);const [status,setStatus]=useState<string|null>(null);
  const writing=useRef(false);const generation=useRef(0);
  const path=entity==="organization"?"organizations":"people";
  const reload=useCallback(async()=>setRows(await getManagedProfiles(tenantId,entity)),[tenantId,entity]);
  useEffect(()=>{let active=true;setRows([]);setReady(false);setListFailed(false);resetFilters();getManagedProfiles(tenantId,entity).then(data=>{if(active){setRows(data);setReady(true);}}).catch(()=>{if(active){setReady(true);setListFailed(true);}});return()=>{active=false;};},[tenantId,entity]);
  useEffect(()=>{const current=++generation.current;setLoaded(null);setImageHome(null);setImageBusy(false);setValues({});setNote("");setDeletingNote(false);setConfirmed(false);setUncertain(false);setError(null);setStatus(null);
    if(selected!==null)void getManagedProfile(tenantId,entity,selected).then(data=>{if(current!==generation.current)return;setLoaded(data);setValues(data.core);setNote(data.note.value??"");}).catch(()=>{if(current===generation.current)setError("Profilen kunne ikke hentes. Ingen private legacydata brukes som fallback.");});
    return()=>{generation.current++;};
  },[tenantId,entity,selected]);
  const changed = useMemo(()=>Object.fromEntries(Object.entries(values).filter(([k,v])=>
    JSON.stringify(v)!==JSON.stringify(loaded?.core[k]))),[values,loaded]);
  const coreDirty=Boolean(loaded&&Object.keys(changed).length);
  useEffect(()=>{setConfirmed(false);},[values,tagForm?.sharedNames]);
  useEffect(()=>{if(selected)window.scrollTo(0,0);},[selected]);
  const noteDirty=Boolean(loaded&&(deletingNote||note!==(loaded.note.value??"")));
  const dirty=coreDirty||noteDirty||Boolean(tagForm?.dirty)||uncertain;
  const publicEffect=Boolean(entity==="organization"&&(loaded?.core.is_published||values.is_published)&&(coreDirty||tagForm?.sharedDirty));
  const discard=useCallback(()=>{if(!loaded||writing.current)return;setValues(loaded.core);setNote(loaded.note.value??"");setDeletingNote(false);setConfirmed(false);setUncertain(false);setError(null);setStatus(null);setPlaceQuery("");tagForm?.discard();},[loaded,tagForm]);
  const save=useCallback(async()=>{
    if(imageBusy||homeBusy||writing.current||uncertain||tagForm?.saving||!loaded||selected===null||!tagForm||tagForm.mode!=="shared"||!tagForm.profilePatch)return false;
    if(!dirty)return true;
    const form=document.getElementById("managed-profile") as HTMLFormElement|null;
    if(form && !form.reportValidity())return false;
    if(publicEffect&&!confirmed){
      form?.querySelector<HTMLInputElement>(".confirm-public input")?.focus();
      setErrorField(undefined);setError("Bekreft den globale PUBLIC-effekten før du lagrer.");return false;}
    writing.current=true;setSaving(true);setError(null);setStatus(null);
    const payload={revision:loaded.revision,operation_id:crypto.randomUUID(),values:changed,note_patch:noteDirty?(deletingNote?{action:"delete" as const}:{action:"set" as const,value:note}):null,tag_patch:tagForm.dirty?tagForm.profilePatch:null,confirmed_public:confirmed};
    try {
      try {await saveManagedProfile(tenantId,entity,selected,payload);}
      catch(err){
        if(err instanceof ApiError&&err.status<500)throw err;
        const receipt=await readBackManagedProfile(tenantId,entity,selected,payload.revision,payload.operation_id);
        if(!receipt.committed||!receipt.current){setUncertain(true);throw new Error("Uavklart commit");}
      }

      try {
        const fresh=await getManagedProfile(tenantId,entity,selected);
        setLoaded(fresh);setValues(fresh.core);setNote(fresh.note.value??"");setDeletingNote(false);setConfirmed(false);
        await tagForm.afterCommit?.();await reload();setUncertain(false);setStatus("Profilen er lagret.");
      } catch {setUncertain(true);setError("Lagringen er bekreftet. Last inn gjeldende status før neste endring.");}
      return true;
    } catch(err){
      if(!(err instanceof ApiError&&err.status<500))setUncertain(true);
      requestAnimationFrame(()=>document.querySelector<HTMLElement>(".managed-profiles .has-error input, .managed-profiles [role=alert]")?.scrollIntoView({block:"center"}));
      setErrorField(managedActorField(err));
      setError(managedActorError(err)??(err instanceof ApiError&&err.status===409?"Profilen er endret. Utkastet er beholdt; les nytt grunnlag før ny lagring.":"Endringen kunne ikke bekreftes. Utkastet er beholdt. Ingen automatisk gjentakelse."));return false;
    } finally {writing.current=false;setSaving(false);}
  },[tenantId,entity,selected,loaded,changed,note,deletingNote,tagForm,uncertain,dirty,coreDirty,noteDirty,confirmed,publicEffect,reload,homeBusy,imageBusy]);
  const handle=useMemo(()=>({dirty,saving:saving||imageBusy||homeBusy||Boolean(tagForm?.saving),save,discard}),[dirty,saving,imageBusy,homeBusy,tagForm?.saving,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);
  const choices=useMemo(()=>editorTagChoices(rows.flatMap(row=>row.tags),rows.flatMap(row=>row.internal_tags)),[rows]);
  const categories = [...new Map([...editor.categories,...rows.flatMap(row=>row.categories??[])].map(item=>[item.id,item])).values()];
  const allowed = new Map(editor.subcategories.map(item=>[item.id,item.category.id]));
  const subcategories = [...new Map([...editor.subcategories,...rows.flatMap(row=>row.subcategories??[])].map(item=>[item.id,item])).values()]
    .filter(item=>String(allowed.get(item.id)??("category_id" in item?item.category_id:null))===category);
  const summary=[query.trim() && `søk "${query.trim()}"`,category && "hovedkategori "+categories.find(c=>String(c.id)===category)?.name,
    subcategory && "underkategori "+subcategories.find(c=>String(c.id)===subcategory)?.name,
    tagInput.trim() && (tagKey.startsWith("internal:")?"intern tag ":"tag ")+`«${tagInput.trim()}»`].filter(Boolean).join(", ");
  const actor=entity==="organization";
  const suggestions=choices.filter(tag=>editorSearchText(tag.name).includes(editorSearchText(tagInput)));
  const visible=rows.filter(row=>{
    if(category && !row.categories?.some(item=>String(item.id)===category))return false;
    if(subcategory && !row.subcategories?.some(item=>String(item.id)===subcategory))return false;
    if(tagKey && !matchesEditorTag(row,tagKey))return false;
    if(!tagKey && tagInput && !suggestions.some(tag=>matchesEditorTag(row,tag.key)))return false;
    const labels=[...row.tags,...row.internal_tags,...(row.categories??[]),...(row.subcategories??[])];
    const searchable=[row.name,row.full_name,row.description,row.email,row.note,row.place_text,row.place_search,row.phone,row.org_number,
      ...labels.map(tag=>tag.name),...(row.contacts??[]).map(channel=>channel.value),
      ...(row.relations??[]).flatMap(link=>[link.organization_name,link.role,link.title])];
    return !query||editorSearchText(searchable.join(" ")).includes(editorSearchText(query));
  });
  const disabled=saving||imageBusy||homeBusy||uncertain||Boolean(tagForm?.saving);
  if(selected===null)return <main className="managed-profiles">
    <section className="overview-tools" aria-label={actor?"Søk og filtrer aktører":"Søk og filtrer personer"}>
      <div className="hero-controls">
        <input type="search" className="search-input" aria-label={actor?"Søk aktører":"Søk personer"}
          value={query} onChange={e=>setQuery(e.target.value)}
          placeholder={actor?"Søk navn, sted, kategori eller tag":"Søk personer, aktører, kontaktinfo eller sted"}/>
        <div className="hero-filter-grid">
          <select aria-label="Hovedkategori" className="overview-select" value={category}
            onChange={e=>{setCategory(e.target.value);setSubcategory("");}}>
            <option value="">Alle hovedkategorier</option>
            {categories.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <select aria-label="Underkategori" className="overview-select" disabled={!category}
            value={subcategory} onChange={e=>setSubcategory(e.target.value)}>
            <option value="">{category?"Alle underkategorier":"Velg hovedkategori først"}</option>
            {subcategories.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
      <div className="overview-tag-search" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setShowTags(false);}}>
        <input className="overview-select" disabled={listFailed} aria-label="Søk tag" value={tagInput} placeholder="Søk tag" onFocus={()=>setShowTags(true)}
          onKeyDown={e=>{if(e.key==="Escape")setShowTags(false);}}
          onChange={e=>{setShowTags(true);setTagInput(e.target.value);setTagKey("");}}/>
        {showTags && suggestions.length>0 && <div className="overview-tag-suggestions" role="group" aria-label="Tag-forslag">
          {suggestions.map(tag=><button type="button" key={tag.key} className="overview-tag-suggestion"
            onMouseDown={e=>e.preventDefault()} onClick={()=>{setTagKey(tag.key);setTagInput(tag.name);setShowTags(false);}}>
            <span>{tag.name}</span><span className={"mini-pill "+(tag.kind==="internal"?"internal-tag":"tag")}>
              {tag.kind==="internal"?"Intern tag":"Felles tag"}</span>
          </button>)}
        </div>}
      </div>
        </div>
        {summary && <div className="filter-summary">Viser {actor?"aktører":"personer"} filtrert på {summary}.</div>}
        <div className="hero-actions">
          {canWrite && (actor||contactJourney) && <Link className="primary-button" to={`/${path}/new`}>{actor?"Ny aktør":"Ny person"}</Link>}
          <button type="button" className="ghost-button" onClick={resetFilters}>Nullstill filtre</button>
        </div>
      </div>
    </section>
    <div className="editor-overview-layout">
      <section className="panel overview-panel">
        <div className="sidebar-header">
          <div><p className="eyebrow small">{actor?"Oversikt":"Kontaktoversikt"}</p><h2>{actor?"Aktører":"Personer"}</h2>
            {!actor && <p className="meta overview-hint"><span aria-hidden="true">💡</span> Åpne et navn for kontaktinfo</p>}
          </div>
          {actor && canWrite && <ActorArchive key={tenantId} tenantId={tenantId} onRestored={reload}/>}
          {ready && (actor||summary) && <span className="meta">{visible.length} {actor?"synlige":"treff"}</span>}
        </div>
        {listFailed ? <p role="alert" className="banner error">Profiler kunne ikke hentes. Prøv igjen.</p> :
          <ManagedCards rows={rows} visibleRows={visible} ready={ready} constrained={!!summary}
            tenantId={tenantId} entity={entity} canWrite={canWrite} contactJourney={contactJourney}/>}
      </section>
    </div>
  </main>;
  const row=rows.find(r=>r.id===selected);
  const formTags=<EditorialTagsField key={selected} tenantId={tenantId} entity={entity} entityId={selected}
    register={registerTags} disabled={disabled}>{null}</EditorialTagsField>;
  const formNote=<>
    <Field label="Privat notat"><textarea value={note} disabled={disabled||!loaded?.can_write_private||deletingNote}
      onChange={e=>{setStatus(null);setNote(e.target.value);}}/></Field>
    <small>Notatet tilhører ditt aktive Musikkontor og vises aldri offentlig.</small>
    <button type="button" className="ghost-button" disabled={disabled||!loaded?.can_write_private||["absent","deleted"].includes(loaded.note.state)}
      onClick={()=>setDeletingNote(!deletingNote)}>{deletingNote?"Angre fjerning":"Fjern privat notat"}</button>
    {deletingNote?<p role="status">Notatet fjernes når du lagrer profilen.</p>:null}
  </>;
  const saveButton=<button type="submit" form="managed-profile" className="primary-button"
    disabled={disabled||!dirty||tagForm?.mode!=="shared"}>{saving?"Lagrer …":actor?"Lagre aktør":"Lagre person"}</button>;
  const name=String(values.name??values.full_name??"");
  return <main className="workspace no-sidebar managed-profiles">
    {loaded?<section className="panel editor">
      <form id="managed-profile" className="managed-profile-form editor-form profile-form"
        onInvalidCapture={revealInvalidProfileField} onSubmit={e=>{e.preventDefault();void save();}}>
        <div className="editor-header profile-header">
          <div className="profile-heading">
            <Link className="profile-back" to={`/${path}`}>{actor?"← Til aktøroversikt":"← Til personoversikt"}</Link>
            <p className="eyebrow small">{actor?"Aktør":"Person"} #{selected}</p><h2>{name}</h2>
            <p className="meta profile-scope">{actor?"Bilde, sted og personkoblinger lagres separat.":"Kontaktopplysninger og aktørkoblinger lagres separat."}</p>
          </div>
          <div className="profile-form-actions">{dirty&&<span className="profile-status">Ulagrede endringer</span>}{saveButton}</div>
        </div>
        {status&&!dirty?<p role="status">{status}</p>:null}
        {error?<p role="alert" className="banner error">{error}</p>:null}
        {actor?<ManagedActorFields tenantId={tenantId} id={selected} values={values} placeEnabled={placeEnabled}
          change={patch=>{setValues(v=>({...v,...patch}));setError(null);setStatus(null);}}
          canPublish={!disabled&&loaded.can_publish} disabled={disabled||!loaded.can_write_core}
          placeText={row?.place_names?.join(" · ")||row?.place_text} placeQuery={placeQuery} suggestPlace={setPlaceQuery}
          note={formNote} hasNote={!!note} tags={formTags} tagSummary={tagForm?.summary}
          tagError={tagForm?.error||undefined} error={error||undefined} errorField={errorField}/>
        :<>
          <Field label="Navn"><input required value={name} disabled={disabled||!loaded.can_write_core||contactJourney}
            onChange={e=>setValues(v=>({...v,full_name:e.target.value}))}/></Field>
          {contactJourney && <Link className="primary-button" to={`/people/${selected}/contacts`}>Rediger person, kontakter og aktørkoblinger</Link>}
          <ProfileSection title="Kategorisering og tags" summary={tagForm?.summary||"Felles og interne tags"} errors={[tagForm?.error||undefined]}>{formTags}</ProfileSection>
          <ProfileSection title="Internt notat" summary={note?"Notat for eget Musikkontor":"Ingen interne notater"}>{formNote}</ProfileSection>
        </>}
        {publicEffect?<label className="inline-check confirm-public"><input type="checkbox" checked={confirmed} disabled={disabled}
          onChange={e=>setConfirmed(e.target.checked)}/>Jeg bekrefter at endringen gjelder aktøren i hele samarbeidet og på PUBLIC.</label>:null}
      </form>
      {actor&&<div className="profile-image-entry">
        {imageHome?.can_write_private_image
          ? <ImagePickerTrigger url={row?.image?.square.url} kind={row?.image?.kind} name={name}/>
          : <ProfileThumbnail url={row?.image?.square.url} kind={row?.image?.kind} name={name}/>}
      </div>}
      {entity==="organization"?<ImageHomeControl key={`${tenantId}:${selected}`} tenantId={tenantId} organizationId={selected} disabled={dirty||saving||imageBusy||Boolean(tagForm?.saving)} onBusy={setHomeBusy} onContext={setImageHome}/>:null}
      {entity==="organization"&&imageHome?.can_write_private_image?<OrganizationImagePanel key={`${tenantId}:${selected}:${imageHome.revision.revision}`} tenantId={tenantId} organizationId={selected} organizationName={String(values.name??"")} apiMode="managed" disabled={uncertain||saving||homeBusy||Boolean(tagForm?.saving)} onBusyChange={setImageBusy} onImageChanged={(url,kind)=>{
        const request=generation.current;
        setLoaded(prev=>prev&&({...prev,preview:undefined}));
        void getManagedProfile(tenantId,entity,selected).then(data=>{
          if(request===generation.current)setLoaded(prev=>prev&&({...prev,preview:data.preview}));
        }).catch(()=>setError("Last inn profilen igjen for å se det lagrede bildet i forhåndsvisningen."));
        setRows(current=>current.map(row=>row.id===selected?{...row,image:url?{kind:kind??"asset",square:{url}}:null}:row));void reload().catch(()=>setError("Bildet er lagret. Oversikten kunne ikke oppdateres."));}}/>:null}
      {actor&&contactJourney&&<ManagedActorContacts key={selected} tenantId={tenantId} actorId={selected} disabled={dirty||disabled}/>}
      {actor&&<ActorDraftPreview preview={loaded.preview} values={values} tags={tagForm?.sharedNames}/>}
      <div className="actions profile-bottom-actions actor-profile-footer">
        {saveButton}
        <button type="button" className="ghost-button" disabled={disabled||!dirty} onClick={discard}>Forkast endringer</button>
      {entity==="organization" && selected && loaded.can_write_core && <ArchiveActionButton
        key={`archive:${tenantId}:${selected}`} tenantId={tenantId} actorId={selected} disabled={dirty||disabled}
        onDone={async()=>{await reload();navigate("/organizations");}}/>}
      </div>
    </section>:error?<p role="alert" className="banner error">{error}</p>:<p role="status">Henter profil…</p>}
  </main>;
}
