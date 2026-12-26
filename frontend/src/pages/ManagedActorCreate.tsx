import {useCallback, useEffect, useMemo, useRef, useState} from "react";
import {Link} from "react-router-dom";
import {
  ApiError, createManagedActor, getEditorialTagContext, getPlaceContext, readManagedActorCreation,
  type EditorialTag, type PlaceContext, type PlaceRecord,
} from "../api";
import {Field} from "../components/Field";
import {OrganizationNumberField} from "../components/OrganizationNumberField";
import {PlacePicker} from "../components/PlacePicker";
import {ProfileSection} from "../components/ProfileSection";
import {useEditor} from "../context/EditorContext";
import {parseInternalTags} from "../editor-utils";
import {ActorImageDraftPicker, type ActorImageForm} from "./OrganizationsPage";
import type {ManagedForm} from "./ManagedProfilesPage";

const empty = {name:"", org_number:"", website_url:"", description:"", email:"", note:"", internal:""};
const messages:Record<string,string> = {
  ARCHIVED_MATCH: "Aktøren finnes i arkivet. Gjenopprett den fra aktøroversikten.",
  INVALID_IMAGE_DRAFT: "Bildevalget må bekreftes på nytt. Velg bildet igjen eller fortsett uten bilde.",
  INVALID_ORGANIZATION_NUMBER: "Kontroller organisasjonsnummeret. Det må ha ni sifre og gyldig kontrollsiffer.",
  INVALID_DUPLICATE_NUMBER: "Organisasjonsnummeret finnes allerede i samarbeidet. Søk etter aktøren før du fortsetter.",
  INVALID_PLACE: "Kontroller at stedet fremdeles er tilgjengelig, eller fortsett uten sted.",
  INVALID_VALUES: "Kontroller navn, e-post og nettadresse.",
};

export function managedActorError(error: unknown) {
  const code = error instanceof ApiError ? (error.data as {code?: string})?.code : undefined;
  return code ? messages[code] : undefined;
}

export function ManagedActorCreate({tenantId,register}:{tenantId:number;register:(form:ManagedForm|null)=>void}) {
  const editor = useEditor();
  const office = editor.tenants.find(tenant=>tenant.id===tenantId);
  const [draft,setDraft]=useState(empty);
  const [shared,setShared]=useState<number[]>([]);
  const [catalog,setCatalog]=useState<EditorialTag[]>([]);
  const [context,setContext]=useState<PlaceContext>();
  const [place,setPlace]=useState<PlaceRecord>();
  const [placeQuery,setPlaceQuery]=useState("");
  const [placeBusy,setPlaceBusy]=useState(false);
  const [image,setImage]=useState<ActorImageForm>(()=>({id:crypto.randomUUID()}));
  const [imageBusy,setImageBusy]=useState(false);
  const [saving,setSaving]=useState(false);
  const [saved,setSaved]=useState<number>();
  const [uncertain,setUncertain]=useState<string>();
  const [error,setError]=useState("");
  const writing=useRef(false);
  const dirty=!saved && (Object.values(draft).some(Boolean)||Boolean(shared.length||image.choice||imageBusy||place||placeQuery||uncertain));
  const disabled=saving||Boolean(uncertain);

  useEffect(()=>{
    let active=true;
    void getEditorialTagContext(tenantId).then(tags=>{
      if(active && tags.mode==="shared")setCatalog(tags.shared_catalog??[]);
    }).catch(()=>{if(active)setError("Felles tagger kunne ikke hentes. Du kan legge dem til senere.");});
    void getPlaceContext(tenantId).then(data=>{if(active)setContext(data);}).catch(()=>{});
    return ()=>{active=false;};
  },[tenantId]);

  const discard=useCallback(()=>{
    if(writing.current)return;
    setDraft(empty);setImage({id:crypto.randomUUID()});setShared([]);setPlace(undefined);
    setPlaceQuery("");setError("");setUncertain(undefined);
  },[]);

  const check=useCallback(async(operation:string)=>{
    try {
      const receipt=await readManagedActorCreation(tenantId,operation);
      if(receipt.committed && receipt.entity_type==="organization" && receipt.entity_id) {
        setSaved(receipt.entity_id);setUncertain(undefined);setError("");return true;
      }
    } catch { /* The receipt remains the only basis for treating an interrupted write as saved. */ }
    setUncertain(operation);
    setError("Uavklart lagring. Kontroller om aktøren er opprettet før du fortsetter.");
    return false;
  },[tenantId]);

  const save=useCallback(async()=>{
    if(writing.current||uncertain||placeBusy||saved||!editor.canWrite)return false;
    if(!draft.name.trim()){setError("Fyll ut aktørens navn.");return false;}
    if(imageBusy){setError("Godkjenn bildevalget eller fortsett uten bilde.");return false;}
    if(placeQuery && !place){setError("Velg riktig sted eller fortsett uten sted.");return false;}
    writing.current=true;setSaving(true);setError("");
    const operation=crypto.randomUUID();
    try {
      const result=await createManagedActor(tenantId,{
        operation_id:operation,
        values:{name:draft.name.trim(),org_number:draft.org_number.trim()||null,
          website_url:draft.website_url.trim()||null,email:draft.email.trim()||null,description:draft.description||null},
        note:draft.note,tags:{shared_ids:shared,internal_names:parseInternalTags(draft.internal)},
        image_draft:image.choice??null,
        place:place?{id:place.id,revision_token:place.revision_token??""}:null,
      });
      setSaved(result.entity_id);return true;
    }catch(reason){
      if(reason instanceof ApiError && reason.status<500) {
        setError(managedActorError(reason)??"Aktøren kunne ikke opprettes. Kontroller feltene og tilgangen til musikkontoret.");
        return false;
      }
      return await check(operation);
    }finally{writing.current=false;setSaving(false);}
  },[tenantId,editor.canWrite,uncertain,saved,draft,shared,image,imageBusy,place,placeQuery,placeBusy,check]);
  const handle=useMemo(()=>({dirty,saving:saving||placeBusy,save,discard}),[dirty,saving,placeBusy,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);

  if(!editor.canWrite)return <p role="alert">Du har ikke skrivetilgang til dette musikkontoret.</p>;
  if(saved)return <section className="managed-profile-form">
    <h1>{draft.name}</h1><p role="status">Aktøren er lagret hos {office?.name}. Den er ikke publisert.</p>
    {image.choice && <p>Bildevalget er lagret. Fullfør bildebekreftelsen på aktørkortet før offentlig bruk.</p>}
    <Link className="primary-button" to={`/organizations/${saved}`}>Åpne lagret aktør</Link>
    <Link to="/organizations">Til aktøroversikten</Link>
  </section>;
  return <section className="managed-profile-form">
    <Link to="/organizations">Tilbake til oversikten</Link>
    <h1>Ny aktør</h1>
    <p>Aktøren opprettes upublisert hos {office?.name}. Musikkontoret får bildeansvaret.</p>
    <form id="create-managed-actor" className="editor-form" onSubmit={event=>{event.preventDefault();void save();}}>
      <fieldset className="profile-fields" disabled={disabled}>
        <div className="grid two">
          <Field label="Navn" required><input required maxLength={255} value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></Field>
          <OrganizationNumberField managedId={null} tenantId={tenantId} placeEnabled={context?.enabled}
            draft={{...draft,municipalities:placeQuery}} change={({municipalities,...fields})=>{
              if(municipalities){setPlaceQuery(municipalities);setPlace(undefined);}
              setDraft(current=>({...current,...fields,org_number:fields.org_number??current.org_number,website_url:fields.website_url??current.website_url}));
            }}/>
          <Field label="Nettside"><input type="url" value={draft.website_url} onChange={e=>setDraft({...draft,website_url:e.target.value})}/></Field>
          <Field label="Offisiell aktøre-post"><input type="email" value={draft.email} onChange={e=>setDraft({...draft,email:e.target.value})}/></Field>
        </div>
        <Field label="Beskrivelse"><textarea value={draft.description} onChange={e=>setDraft({...draft,description:e.target.value})}/></Field>
        {catalog.length>0 && <ProfileSection title="Felles tags" summary={`${shared.length} valgt`}>
          {catalog.map(item=><label key={item.id}><input type="checkbox" checked={shared.includes(item.id)}
            onChange={e=>setShared(e.target.checked?[...shared,item.id]:shared.filter(id=>id!==item.id))}/>{item.name}</label>)}
        </ProfileSection>}
        <Field label="Interne tags"><input value={draft.internal} onChange={e=>setDraft({...draft,internal:e.target.value})}/>
          <small>Bare for {office?.name}. Skill med komma.</small></Field>
        <Field label="Privat notat"><textarea value={draft.note} onChange={e=>setDraft({...draft,note:e.target.value})}/></Field>
      </fieldset>
    </form>
    {context?.enabled && <details key={placeQuery} className="profile-section" open={Boolean(placeQuery)}>
      <summary>{place ? "Sted valgt · "+place.name : "Sted (valgfritt)"}</summary>
      {place ? <p role="status">{place.name} blir aktørens primære sted. Du kan velge offentlig visning etter lagring.</p> :
        <PlacePicker tenant={tenantId} context={context} onSelect={setPlace} onBusy={setPlaceBusy}
          initialQuery={placeQuery.slice(0,100)} blocked={disabled}/>}
      <button type="button" className="ghost-button" disabled={disabled||placeBusy} onClick={()=>{setPlace(undefined);setPlaceQuery("");}}>Fortsett uten sted</button>
    </details>}
    {office?.image_asset_feature_enabled && <ActorImageDraftPicker
      tenantId={tenantId} name={draft.name} website={draft.website_url} municipalities={place?.municipality??""}
      managed value={image} onChange={setImage} onBusy={setImageBusy} disabled={disabled}/>}
    {error && <p role="alert" className="banner error">{error}</p>}
    {uncertain && <button type="button" className="ghost-button" onClick={()=>void check(uncertain)}>Kontroller lagret status</button>}
    <div className="profile-form-actions">
      <button className="primary-button" type="submit" form="create-managed-actor" disabled={disabled||placeBusy}>
        {saving?"Lagrer …":"Opprett aktør"}
      </button>
      <button type="button" className="ghost-button" disabled={disabled||!dirty||placeBusy} onClick={discard}>Forkast endringer</button>
    </div>
  </section>;
}
