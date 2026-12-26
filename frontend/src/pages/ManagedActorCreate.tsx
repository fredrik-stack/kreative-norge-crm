import {useCallback, useEffect, useMemo, useRef, useState} from "react";
import {Link} from "react-router-dom";
import {
  ApiError, createManagedActor, getEditorialTagContext, getPlaceContext, readManagedActorCreation,
  type EditorialTag, type PlaceContext, type PlaceRecord,
} from "../api";
import {linkFields} from "../components/ManagedCards";
import {Field} from "../components/Field";
import {ManagedActorFields, ActorDraftPreview} from "../components/ManagedActorFields";
import {revealInvalidProfileField} from "../components/ProfileSection";
import type {ManagedValues} from "../api";
import {PlacePicker} from "../components/PlacePicker";
import {ProfileSection} from "../components/ProfileSection";
import {useEditor} from "../context/EditorContext";
import {parseInternalTags} from "../editor-utils";
import {ActorImageDraftPicker, type ActorImageForm} from "./OrganizationsPage";
import type {ManagedForm} from "./ManagedProfilesPage";

const empty = {name:"", org_number:"", website_url:"", description:"", email:"", note:"", internal:""};
const messages:Record<string,string> = {
  ARCHIVED_MATCH: "Aktøren finnes i arkivet. Gjenopprett den fra aktøroversikten.",
  INVALID_PHONE: "Kontroller telefonnummer og telefonland.",
  INVALID_CLASSIFICATION: "Kontroller at hver underkategori har riktig hovedkategori.",
  INVALID_IMAGE_DRAFT: "Bildevalget må bekreftes på nytt. Velg bildet igjen eller fortsett uten bilde.",
  INVALID_ORGANIZATION_NUMBER: "Kontroller organisasjonsnummeret. Det må ha ni sifre og gyldig kontrollsiffer.",
  INVALID_DUPLICATE_NUMBER: "Organisasjonsnummeret finnes allerede i samarbeidet. Søk etter aktøren før du fortsetter.",
  INVALID_PLACE: "Kontroller at stedet fremdeles er tilgjengelig, eller fortsett uten sted.",
  INVALID_NAME: "Fyll ut et gyldig navn.",
  INVALID_EMAIL: "Kontroller e-postadressen.",
  NO_CHANGES: "Ingen endrede verdier å lagre. Du kan forkaste utkastet eller fortsette å redigere.",
  ...Object.fromEntries(linkFields.map(([key,label])=>["INVALID_"+key.toUpperCase(),label+" må ha en gyldig nettadresse. Kontroller lengden og adressen."])),
};

export function managedActorField(error: unknown) {
  const code = error instanceof ApiError ? (error.data as {code?: string})?.code : undefined;
  if(code==="INVALID_ORGANIZATION_NUMBER"||code==="INVALID_DUPLICATE_NUMBER")return "org_number";
  return code?.startsWith("INVALID_")?code.slice(8).toLowerCase():undefined;
};

export function managedActorError(error: unknown) {
  const code = error instanceof ApiError ? (error.data as {code?: string})?.code : undefined;
  return code ? messages[code] : undefined;
}

export function ManagedActorCreate({tenantId,register}:{tenantId:number;register:(form:ManagedForm|null)=>void}) {
  const editor = useEditor();
  const office = editor.tenants.find(tenant=>tenant.id===tenantId);
  const [draft,setDraft]=useState(empty);
  const [extra,setExtra]=useState<ManagedValues>({});
  const values={...draft,...extra};
  useEffect(()=>{window.scrollTo(0,0);},[]);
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
  const [errorField,setErrorField]=useState<string>();
  const [error,setError]=useState("");
  const writing=useRef(false);
  const dirty=!saved && (Object.values(extra).some(Boolean)||Object.values(draft).some(Boolean)||Boolean(shared.length||image.choice||imageBusy||place||placeQuery||uncertain));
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
    setDraft(empty);setExtra({});setImage({id:crypto.randomUUID()});setShared([]);setPlace(undefined);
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
    const form=document.getElementById("create-managed-actor") as HTMLFormElement|null;
    if(form && !form.reportValidity())return false;
    if(!draft.name.trim()){setErrorField("name");setError("Fyll ut aktørens navn.");return false;}
    if(imageBusy){setErrorField(undefined);setError("Godkjenn bildevalget eller fortsett uten bilde.");return false;}
    if(placeQuery && !place){setErrorField(undefined);setError("Velg riktig sted eller fortsett uten sted.");return false;}
    writing.current=true;setSaving(true);setError("");
    const operation=crypto.randomUUID();
    try {
      const result=await createManagedActor(tenantId,{
        operation_id:operation,
        values:{...extra,name:draft.name.trim(),org_number:draft.org_number.trim()||null,
          website_url:draft.website_url.trim()||null,email:draft.email.trim()||null,description:draft.description||null},
        note:draft.note,tags:{shared_ids:shared,internal_names:parseInternalTags(draft.internal)},
        image_draft:image.choice??null,
        place:place?{id:place.id,revision_token:place.revision_token??""}:null,
      });
      setSaved(result.entity_id);return true;
    }catch(reason){
      if(reason instanceof ApiError && reason.status<500) {
        setErrorField(managedActorField(reason));
        setError(managedActorError(reason)??"Aktøren kunne ikke opprettes. Kontroller feltene og tilgangen til musikkontoret.");
        return false;
      }
      return await check(operation);
    }finally{writing.current=false;setSaving(false);}
  },[tenantId,editor.canWrite,uncertain,saved,draft,extra,shared,image,imageBusy,place,placeQuery,placeBusy,check]);
  const handle=useMemo(()=>({dirty,saving:saving||placeBusy,save,discard}),[dirty,saving,placeBusy,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);

  if(!editor.canWrite)return <p role="alert">Du har ikke skrivetilgang til dette musikkontoret.</p>;
  if(saved)return <section className="managed-profile-form">
    <h1>{draft.name}</h1><p role="status">Aktøren er lagret hos {office?.name}. Den er ikke publisert.</p>
    {image.choice && <p>Bildevalget er lagret. Fullfør bildebekreftelsen på aktørkortet før offentlig bruk.</p>}
    <Link className="primary-button" to={`/organizations/${saved}`}>Åpne lagret aktør</Link>
    <Link to="/organizations">Til aktøroversikten</Link>
  </section>;
  const submit=<button className="primary-button" type="submit" form="create-managed-actor"
    disabled={disabled||placeBusy}>{saving?"Lagrer …":"Opprett aktør"}</button>;
  const picker=<>
    {context?.enabled && <details key={placeQuery} className="profile-section" open={Boolean(placeQuery)}>
      <summary>{place ? "Sted valgt · "+place.name : "Sted (valgfritt)"}</summary>
      {place ? <p role="status">{place.name} blir aktørens primære sted. Du kan velge offentlig visning etter lagring.</p> :
        <PlacePicker tenant={tenantId} context={context} onSelect={setPlace} onBusy={setPlaceBusy}
          initialQuery={placeQuery.slice(0,100)} blocked={disabled}/>}
      <button type="button" className="ghost-button" disabled={disabled||placeBusy} onClick={()=>{setPlace(undefined);setPlaceQuery("");}}>Fortsett uten sted</button>
    </details>}
  </>;
  return <main className="workspace no-sidebar managed-profiles"><section className="panel editor">
    <form id="create-managed-actor" className="managed-profile-form editor-form profile-form"
      onInvalidCapture={revealInvalidProfileField} onSubmit={event=>{event.preventDefault();void save();}}>
      <div className="editor-header profile-header">
        <div className="profile-heading">
          <Link className="profile-back" to="/organizations">← Til aktøroversikt</Link>
          <p className="eyebrow small">Ny aktør</p>
          <h2>{draft.name||"Ny aktør"}</h2>
          <p className="meta profile-scope">Aktøren opprettes upublisert hos {office?.name}. Musikkontoret får bildeansvaret.</p>
        </div>
        {submit}
      </div>
      <ManagedActorFields tenantId={tenantId} id={null} disabled={disabled} canPublish={!disabled}
        values={values} change={patch=>{
          setError("");
          for(const [key,value] of Object.entries(patch)){
            if(key in empty)setDraft(current=>({...current,[key]:value??""}));
            else setExtra(current=>({...current,[key]:value}));
          }
        }}
        placeEnabled={!!context?.enabled} placeQuery={placeQuery} placePicker={picker}
        suggestPlace={name=>{setPlaceQuery(name);setPlace(undefined);}} hasNote={!!draft.note} error={error} errorField={errorField}
        note={<Field label="Privat notat"><textarea disabled={disabled} value={draft.note} onChange={e=>setDraft({...draft,note:e.target.value})}/></Field>}
        tags={<fieldset className="profile-fields" disabled={disabled}>
          {catalog.length>0 && <ProfileSection title="Felles tags" summary={`${shared.length} valgt`}>
            {catalog.map(item=><label className="inline-check" key={item.id}><input type="checkbox" checked={shared.includes(item.id)}
              onChange={e=>setShared(e.target.checked?[...shared,item.id]:shared.filter(id=>id!==item.id))}/>{item.name}</label>)}
          </ProfileSection>}
          <Field label="Interne tags"><input value={draft.internal} onChange={e=>setDraft({...draft,internal:e.target.value})}/>
            <small>Bare for {office?.name}. Skill med komma.</small></Field>
        </fieldset>}/>
    </form>
    {office?.image_asset_feature_enabled && <ActorImageDraftPicker
      tenantId={tenantId} name={draft.name} website={draft.website_url} municipalities={place?.municipality??""}
      managed value={image} onChange={setImage} onBusy={setImageBusy} disabled={disabled}/>}
    {error && <p role="alert" className="banner error">{error}</p>}
    {uncertain && <button type="button" className="ghost-button" onClick={()=>void check(uncertain)}>Kontroller lagret status</button>}
    <ActorDraftPreview values={values} tags={catalog.filter(t=>shared.includes(t.id)).map(t=>t.name).join(", ")}/>
    <div className="actions profile-bottom-actions">
      {submit}
      <button type="button" className="ghost-button" disabled={disabled||!dirty||placeBusy} onClick={discard}>Forkast endringer</button>
    </div>
  </section></main>;
}
