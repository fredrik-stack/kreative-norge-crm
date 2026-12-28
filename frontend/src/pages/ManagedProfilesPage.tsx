import {filterSubcategoriesForCategory,sortedCategories} from "../editorTaxonomy";
import {ManagedActorCreate, managedActorError, managedActorField} from "./ManagedActorCreate";
import {ManagedActorFields,ActorDraftPreview} from "../components/ManagedActorFields";
import {ProfileSection,revealInvalidProfileField} from "../components/ProfileSection";
import {useEditor} from "../context/EditorContext";
import {getPlaceContext} from "../api";
import {editorSearchText, editorTagChoices, matchesEditorTag} from "../editorTagFilter";
import {ContactProfilePage} from "./ContactProfilePage";
import {ManagedCards} from "../components/ManagedCards";
import { ArchiveActionButton } from "../components/ActorArchive";
import {OrganizationImagePanel} from "./OrganizationsPage";
import {ImageHomeControl} from "../components/ImageHomeControl";
import {ImagePickerTrigger,ProfileThumbnail} from "../components/ProfileThumbnail";
import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {Link,useNavigate,useParams,useLocation,useNavigationType} from "react-router-dom";
import {ApiError,getManagedProfiles,getManagedProfile,saveManagedProfile,readBackManagedProfile,type ManagedProfile,type ManagedProfileRow,type ImageHomeContext} from "../api";
import type {EditorialEntity,EditorialTagForm} from "../editorialTagForms";
import {EditorialTagsField} from "../components/EditorialTagsField";
import {Field} from "../components/Field";
import {ProfileSave,usePublicConfirmation} from "../components/ProfileSave";
import {ActorPublicChange} from "../components/ActorPublicChange";
import {readBackContact} from "../api";
import {ManagedActorContacts,draftPreview,type ActorContactForm} from "../components/ManagedActorContacts";
export type ManagedForm = {dirty:boolean;saving:boolean;save:()=>Promise<boolean>;discard:()=>void};

type ManagedProps = {tenantId:number;entity:EditorialEntity;register:(form:ManagedForm|null)=>void;contactJourney?:boolean};

export function ManagedProfilesPage(props:ManagedProps) {
  const {orgId,personId} = useParams();
  const {canWrite} = useEditor();
  if(props.entity==="person" && personId && props.contactJourney && canWrite)
    return <ContactProfilePage key={personId} tenantId={props.tenantId} register={props.register}/>;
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
  const [edges,setEdges]=useState<ActorContactForm|null>(null);
  const [conflict,setConflict]=useState(false);
  const [refresh,setRefresh]=useState(0);
  const [edgeKey,setEdgeKey]=useState(0);
  const {ask,confirmation}=usePublicConfirmation();
  const pending=useRef<{write:()=>Promise<unknown>;check:()=>Promise<boolean>}|null>(null);
  const [retry,setRetry]=useState(false);
  const [saving,setSaving]=useState(false);const [uncertain,setUncertain]=useState(false);
  const [errorField,setErrorField]=useState<string>();
  const [error,setError]=useState<string|null>(null);const [status,setStatus]=useState<string|null>(null);
  const writing=useRef(false);const generation=useRef(0);
  const path=entity==="organization"?"organizations":"people";
  const reload=useCallback(async()=>setRows(await getManagedProfiles(tenantId,entity)),[tenantId,entity]);
  useEffect(()=>{let active=true;setRows([]);setReady(false);setListFailed(false);resetFilters();getManagedProfiles(tenantId,entity).then(data=>{if(active){setRows(data);setReady(true);}}).catch(()=>{if(active){setReady(true);setListFailed(true);}});return()=>{active=false;};},[tenantId,entity]);
  useEffect(()=>{const current=++generation.current;setConflict(false);setLoaded(null);setImageHome(null);setImageBusy(false);setValues({});setNote("");setDeletingNote(false);pending.current=null;setRetry(false);setEdges(null);setEdgeKey(k=>k+1);setUncertain(false);setError(null);setStatus(null);
    if(selected!==null)void getManagedProfile(tenantId,entity,selected).then(data=>{if(current!==generation.current)return;setLoaded(data);setValues(data.core);setNote(data.note.value??"");}).catch(()=>{if(current===generation.current)setError("Profilen kunne ikke hentes. Ingen private legacydata brukes som fallback.");});
    return()=>{generation.current++;};
  },[tenantId,entity,selected,refresh]);
  const changed = useMemo(()=>Object.fromEntries(Object.entries(values).filter(([k,v])=>
    JSON.stringify(v)!==JSON.stringify(loaded?.core[k]))),[values,loaded]);
  const coreDirty=Boolean(loaded&&Object.keys(changed).length);

  useEffect(()=>{if(selected)window.scrollTo(0,0);},[selected]);
  const noteDirty=Boolean(loaded&&(deletingNote||note!==(loaded.note.value??"")));
  const dirty=coreDirty||noteDirty||Boolean(tagForm?.dirty||edges?.changes.length)||uncertain;
  const publicEffect=Boolean(entity==="organization"&&(loaded?.core.is_published||values.is_published)&&(coreDirty||tagForm?.sharedDirty||edges?.changes.length));
  const discard=useCallback(()=>{if(!loaded||writing.current||uncertain)return;if(conflict){setRefresh(k=>k+1);return;}setValues(loaded.core);setNote(loaded.note.value??"");setDeletingNote(false);pending.current=null;setRetry(false);setEdges(null);setEdgeKey(k=>k+1);setUncertain(false);setError(null);setStatus(null);setPlaceQuery("");tagForm?.discard();},[loaded,tagForm,uncertain,conflict]);
  const save=useCallback(async(mode:"save"|"check"|"retry"="save")=>{
    if(imageBusy||homeBusy||edges?.busy||writing.current||tagForm?.saving||!loaded||selected===null||
        !tagForm||(mode==="save"&&(tagForm.mode!=="shared"||!tagForm.profilePatch))||(mode==="save"&&uncertain))return false;
    if(!dirty)return true;
    const form=document.getElementById("managed-profile") as HTMLFormElement|null;
    if(mode==="save"&&form&&!form.reportValidity())return false;
    if("is_published" in changed&&contactJourney&&!loaded.publication){
      setError("Kan ikke kontrollere alle offentlige kontaktpersoner. Les inn på nytt og kontroller tilgangen.");return false;
    }
    const current=generation.current;
    writing.current=true;
    let committed=false;
    try{
      if(mode!=="check"&&publicEffect){
        const ok=await ask(<ActorPublicChange before={loaded} changes={changed} values={values} edges={edges?.changes??[]}
          tags={tagForm.sharedDirty?tagForm.sharedNames:undefined}/>);
        if(!ok||current!==generation.current)return false;
      }
      setSaving(true);setError(null);setStatus(null);setRetry(false);
      if(mode==="save"){
        const operation_id=crypto.randomUUID();
        const contacts=edges?.changes.map(e=>e.command);
        const first=contacts?.[0];
        const payload:Parameters<typeof saveManagedProfile>[3]={
          revision:loaded.revision,operation_id,values:changed,
          note_patch:noteDirty?(deletingNote?{action:"delete"}:{action:"set",value:note}):null,
          tag_patch:tagForm.dirty?tagForm.profilePatch??null:null,confirmed_public:publicEffect,
          ...(first?{actor_contacts:contacts}:{}),
          ...("is_published" in changed&&loaded.publication?{publication_revision:loaded.publication.revision}:{}),
        };
        pending.current={
          write:()=>saveManagedProfile(tenantId,entity,selected,payload),
          check:async()=>first?(await readBackContact(tenantId,first.person_id,first.revision,operation_id)).committed:
            (await readBackManagedProfile(tenantId,entity,selected,payload.revision,operation_id)).committed,
        };
      }
      const op=pending.current;
      if(!op)return false;
      let rejected:ApiError|undefined;
      if(mode!=="check"){
        try{await op.write();committed=true;}
        catch(reason){
          if(reason instanceof ApiError&&reason.status<500){
            if(mode==="save")throw reason;
            rejected=reason;
          }
        }
      }
      if(!committed)committed=await op.check();
      if(current!==generation.current)return false;
      if(!committed){
        if(rejected&&(rejected.data as {code?:string})?.code!=="OPERATION_ALREADY_COMMITTED"){
          setUncertain(false);throw rejected;
        }
        setRetry(true);setUncertain(true);setError("Ingen lagring funnet. Kontroller på nytt eller send samme utkast igjen.");return false;
      }
      const fresh=await getManagedProfile(tenantId,entity,selected);
      if(current!==generation.current)return false;
      setConflict(false);setLoaded(fresh);setValues(fresh.core);setNote(fresh.note.value??"");setDeletingNote(false);
      setEdges(null);setEdgeKey(k=>k+1);
      await tagForm.afterCommit?.();await reload();
      pending.current=null;setUncertain(false);setStatus("Profilen er lagret.");return true;
    }catch(err){
      if(current!==generation.current)return false;
      if(committed){
        setUncertain(true);
        if(pending.current)pending.current.check=async()=>true;
        setError("Lagringen er bekreftet. Last inn gjeldende status før neste endring.");return false;
      }
      if(!(err instanceof ApiError&&err.status<500)){
        setUncertain(true);setError("Kontroller lagret status før du går videre.");return false;
      }
      setErrorField(managedActorField(err));
      if(err.status===409)setConflict(true);
      setError(managedActorError(err)??(err.status===409?"Profilen er endret. Utkastet er beholdt. Forkast endringer for å lese inn nytt grunnlag.":"Lagringen ble avvist. Kontroller feltene og tilgangen."));
      return false;
    }finally{if(current===generation.current){writing.current=false;setSaving(false);}}
  },[tenantId,entity,selected,loaded,changed,note,deletingNote,tagForm,uncertain,dirty,noteDirty,publicEffect,
    reload,homeBusy,imageBusy,edges,ask,rows,values,contactJourney]);
  const handle=useMemo(()=>({dirty,saving:saving||imageBusy||homeBusy||Boolean(tagForm?.saving||edges?.busy),save:()=>save(),discard}),
    [dirty,saving,imageBusy,homeBusy,tagForm?.saving,edges?.busy,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);
  const choices=useMemo(()=>editorTagChoices(rows.flatMap(row=>row.tags),rows.flatMap(row=>row.internal_tags)),[rows]);
  const categories=sortedCategories(editor.categories);
  const parent=categories.find(c=>String(c.id)===category);
  const subcategories=parent?filterSubcategoriesForCategory(editor.subcategories.filter(c=>c.category.id===parent.id),parent.slug):[];
  const summary=[query.trim() && `søk "${query.trim()}"`,category==="none"?"ingen hovedkategori":parent && "hovedkategori "+parent.name,
    subcategory && "underkategori "+subcategories.find(c=>String(c.id)===subcategory)?.name,
    tagInput.trim() && (tagKey.startsWith("internal:")?"intern tag ":"tag ")+`«${tagInput.trim()}»`].filter(Boolean).join(", ");
  const actor=entity==="organization";
  const suggestions=choices.filter(tag=>editorSearchText(tag.name).includes(editorSearchText(tagInput)));
  const visible=rows.filter(row=>{
    if(category==="none"?row.categories?.length:category && !row.categories?.some(item=>String(item.id)===category))return false;
    if(subcategory && !row.subcategories?.some(item=>String(item.id)===subcategory))return false;
    if(tagKey && !matchesEditorTag(row,tagKey))return false;
    if(!tagKey && tagInput && !suggestions.some(tag=>matchesEditorTag(row,tag.key)))return false;
    const labels=[...row.tags,...row.internal_tags,...(row.categories??[]),...(row.subcategories??[])];
    const searchable=[row.name,row.full_name,row.description,row.email,row.note,row.place_text,row.place_search,row.phone,row.org_number,
      ...labels.map(tag=>tag.name),...(row.contacts??[]).map(channel=>channel.value),
      ...(row.relations??[]).flatMap(link=>[link.organization_name,link.role,link.title])];
    return !query||editorSearchText(searchable.join(" ")).includes(editorSearchText(query));
  });
  const disabled=saving||imageBusy||homeBusy||uncertain||Boolean(tagForm?.saving||edges?.busy);
  if(selected===null)return <main className="managed-profiles">
    <section className="overview-tools" aria-label={actor?"Søk og filtrer aktører":"Søk og filtrer personer"}>
      <div className="hero-controls">
        <input type="search" className="search-input" aria-label={actor?"Søk aktører":"Søk personer"}
          value={query} onChange={e=>setQuery(e.target.value)}
          placeholder={actor?"Søk navn, sted, kategori eller tag":"Søk personer, aktører, kontaktinfo eller sted"}/>
        <div className="hero-filter-grid">
          <select aria-label="Hovedkategori" className="overview-select" value={category}
            onChange={e=>{setCategory(e.target.value);setSubcategory("");}}>
            <option value="">Velg hovedkategori</option>
            <option value="none">Ingen hovedkategori</option>
            {categories.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <select aria-label="Underkategori" className="overview-select" disabled={!subcategories.length}
            value={subcategory} onChange={e=>setSubcategory(e.target.value)}>
            <option value="">Velg underkategori</option>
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
              {tag.kind==="internal"?"Intern tag":"Tag"}</span>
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
          {ready && (actor||summary) && <span className="meta">{visible.length} {actor?"synlige":"treff"}</span>}
        </div>
        {listFailed ? <p role="alert" className="banner error">Profiler kunne ikke hentes. Prøv igjen.</p> :
          <ManagedCards rows={rows} visibleRows={visible} ready={ready} constrained={!!summary}
            tenantId={tenantId} entity={entity} canWrite={canWrite} contactJourney={contactJourney}/>}
      </section>
    </div>
  </main>;
  const row=rows.find(r=>r.id===selected);
  const formTags=<EditorialTagsField key={selected+"-"+refresh} tenantId={tenantId} entity={entity} entityId={selected}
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
            <p className="meta profile-scope">{actor?"Lagre aktør lagrer også personkoblingene.":"Kontaktopplysninger og aktørkoblinger lagres separat."}</p>
          </div>
          <div className="profile-form-actions">{dirty&&<span className="profile-status">Ulagrede endringer</span>}{saveButton}</div>
        </div>
        {status&&!dirty?<p role="status">{status}</p>:null}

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
          <ProfileSection title="Kategorisering og tags" summary={tagForm?.summary||"Tags og interne tags"} errors={[tagForm?.error||undefined]}>{formTags}</ProfileSection>
          <ProfileSection title="Internt notat" summary={note?"Notat for eget Musikkontor":"Ingen interne notater"}>{formNote}</ProfileSection>
        </>}
      </form>
      {actor&&<div className="profile-image-entry">
        {imageHome?.can_write_private_image
          ? <ImagePickerTrigger url={row?.image?.square.url} kind={row?.image?.kind} name={name}/>
          : <ProfileThumbnail url={row?.image?.square.url} kind={row?.image?.kind} name={name}/>}
        <ProfileSection title="Bilde" summary={row?.image?.square.url?"Bilde valgt":"Intet bilde valgt"}>
      {entity==="organization"?<ImageHomeControl key={`${tenantId}:${selected}`} tenantId={tenantId} organizationId={selected} disabled={dirty||saving||imageBusy||Boolean(tagForm?.saving)} onBusy={setHomeBusy} onContext={setImageHome}/>:null}
      {entity==="organization"&&imageHome?.can_write_private_image?<OrganizationImagePanel key={`${tenantId}:${selected}:${imageHome.revision.revision}`} tenantId={tenantId} organizationId={selected} organizationName={String(values.name??"")} apiMode="managed" pendingProfile={dirty} disabled={uncertain||saving||homeBusy||Boolean(tagForm?.saving)} onBusyChange={setImageBusy} onImageChanged={(url,kind)=>{
        const request=generation.current;
        setLoaded(prev=>prev&&({...prev,preview:undefined}));
        void getManagedProfile(tenantId,entity,selected).then(data=>{
          if(request===generation.current)setLoaded(prev=>prev&&({...prev,preview:data.preview}));
        }).catch(()=>setError("Last inn profilen igjen for å se det lagrede bildet i forhåndsvisningen."));
        setRows(current=>current.map(row=>row.id===selected?{...row,image:url?{kind:kind??"asset",square:{url}}:null}:row));void reload().catch(()=>setError("Bildet er lagret. Oversikten kunne ikke oppdateres."));}}/>:null}
        </ProfileSection>
      </div>}
      {actor&&contactJourney&&<ManagedActorContacts key={selected+"-"+edgeKey} tenantId={tenantId} actorId={selected}
        disabled={disabled||!loaded.can_write_core} canPublish={loaded.can_publish} published={values.is_published===true} register={setEdges}/>}
      {actor&&<ActorDraftPreview preview={draftPreview(loaded,edges?.changes??[],typeof values.is_published==="boolean"?values.is_published:undefined)} values={values} tags={tagForm?.sharedNames}/>}
      <ProfileSave form="managed-profile" label={actor?"Lagre aktør":"Lagre person"}
        dirty={dirty} disabled={disabled||tagForm?.mode!=="shared"} saving={saving} discard={discard} error={error}>
        {uncertain&&<button type="button" className="ghost-button" disabled={saving} onClick={()=>void save("check")}>Kontroller lagret status</button>}
        {retry&&<button type="button" className="ghost-button" disabled={saving} onClick={()=>void save("retry")}>Send samme utkast igjen</button>}
      </ProfileSave>
      {confirmation}
      <div className="actions profile-bottom-actions actor-profile-footer">
      {entity==="organization" && selected && loaded.can_write_core && <ArchiveActionButton
        key={`archive:${tenantId}:${selected}`} tenantId={tenantId} actorId={selected} disabled={dirty||disabled}
        onDone={async()=>{await reload();navigate("/organizations");}}/>}
      </div>
    </section>:error?<p role="alert" className="banner error">{error}</p>:<p role="status">Henter profil…</p>}
  </main>;
}
