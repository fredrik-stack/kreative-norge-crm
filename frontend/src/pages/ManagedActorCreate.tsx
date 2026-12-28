import {useCallback, useEffect, useMemo, useRef, useState} from "react";
import {Link} from "react-router-dom";
import {
  ApiError, createManagedActor, getPlaceContext, readManagedActorCreation,
  type PlaceContext, type PlaceRecord,
} from "../api";
import {linkFields} from "../components/ManagedCards";
import {Field} from "../components/Field";
import {ManagedActorFields, ActorDraftPreview} from "../components/ManagedActorFields";
import {revealInvalidProfileField} from "../components/ProfileSection";
import type {ManagedValues} from "../api";
import {PlacePicker} from "../components/PlacePicker";
import {EditorialTagsField} from "../components/EditorialTagsField";
import type {EditorialEntity,EditorialTagForm} from "../editorialTagForms";
import {useEditor} from "../context/EditorContext";

import {ActorImageDraftPicker, type ActorImageForm} from "./OrganizationsPage";
import type {ManagedForm} from "./ManagedProfilesPage";

const empty = {name:"", org_number:"", website_url:"", description:"", email:"", note:""};
const messages:Record<string,string> = {
  ARCHIVED_MATCH: "Aktøren finnes i arkivet. Gjenopprett den i Admin.",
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
  const [tags,setTags]=useState<EditorialTagForm|null>(null);
  const registerTags=useCallback((_:EditorialEntity,data:EditorialTagForm|null)=>setTags(data),[]);
  const [context,setContext]=useState<PlaceContext>();
  const [place,setPlace]=useState<PlaceRecord>();
  const [placeQuery,setPlaceQuery]=useState("");
  const [placeBusy,setPlaceBusy]=useState(false);
  const [image,setImage]=useState<ActorImageForm>(()=>({id:crypto.randomUUID()}));
  const [imageBusy,setImageBusy]=useState(false);
  const [saving,setSaving]=useState(false);
  const [saved,setSaved]=useState<number>();
  const [uncertain,setUncertain]=useState<string>();
  const pending=useRef<Parameters<typeof createManagedActor>[1]|null>(null);
  const [retry,setRetry]=useState(false);
  const [errorField,setErrorField]=useState<string>();
  const [error,setError]=useState("");
  const writing=useRef(false);
  const dirty=!saved && (Object.values(extra).some(Boolean)||Object.values(draft).some(Boolean)||Boolean(tags?.dirty||image.choice||imageBusy||place||placeQuery||uncertain));
  const disabled=saving||Boolean(uncertain);

  useEffect(()=>{
    let active=true;
    void getPlaceContext(tenantId).then(data=>{if(active)setContext(data);}).catch(()=>{});
    return ()=>{active=false;};
  },[tenantId]);

  const discard=useCallback(()=>{
    if(writing.current||uncertain)return;
    setDraft(empty);setExtra({});setImage({id:crypto.randomUUID()});tags?.discard();setPlace(undefined);
    setPlaceQuery("");setError("");setUncertain(undefined);
  },[tags,uncertain]);

  const check=useCallback(async(operation:string)=>{
    try {
      setRetry(false);
      const receipt=await readManagedActorCreation(tenantId,operation);
      if(receipt.committed && receipt.entity_type==="organization" && receipt.entity_id) {
        setSaved(receipt.entity_id);setUncertain(undefined);setError("");return true;
      }
      if(receipt.committed===false){
        setRetry(true);setUncertain(operation);
        setError("Ingen lagring funnet. Kontroller på nytt eller send samme utkast igjen.");
        return false;
      }
    } catch { /* The receipt remains the only basis for treating an interrupted write as saved. */ }
    setUncertain(operation);
    setError("Uavklart lagring. Kontroller om aktøren er opprettet før du fortsetter.");
    return false;
  },[tenantId]);

  async function recover(resend:boolean){
    const command=pending.current;
    if(!command||writing.current||command.operation_id!==uncertain||!editor.canWrite)return;
    writing.current=true;setSaving(true);
    try{
      if(resend&&retry){
        try{
          const result=await createManagedActor(tenantId,command);
          setSaved(result.entity_id);setUncertain(undefined);setError("");return;
        }catch(reason){
          if(await check(command.operation_id))return;
          const message=managedActorError(reason);
          if(message){setError(message);setUncertain(undefined);setRetry(false);}
          return;
        }
      }
      await check(command.operation_id);
    }finally{writing.current=false;setSaving(false);}
  }
  const save=useCallback(async()=>{
    if(writing.current||uncertain||placeBusy||!tags?.profilePatch||tags.saving||tags.mode!=="shared"||saved||!editor.canWrite)return false;
    const form=document.getElementById("create-managed-actor") as HTMLFormElement|null;
    if(form && !form.reportValidity())return false;
    if(!draft.name.trim()){setErrorField("name");setError("Fyll ut aktørens navn.");return false;}
    if(imageBusy){setErrorField(undefined);setError("Godkjenn bildevalget eller fortsett uten bilde.");return false;}
    if(placeQuery && !place){setErrorField(undefined);setError("Velg riktig sted eller fortsett uten sted.");return false;}
    writing.current=true;setSaving(true);setError("");
    const operation=crypto.randomUUID();
    try {
      pending.current={
        operation_id:operation,
        values:{...extra,name:draft.name.trim(),org_number:draft.org_number.trim()||null,
          website_url:draft.website_url.trim()||null,email:draft.email.trim()||null,description:draft.description||null},
        note:draft.note,tags:tags.profilePatch,
        image_draft:image.choice??null,
        place:place?{id:place.id,revision_token:place.revision_token??""}:null,
      };
      const result=await createManagedActor(tenantId,pending.current);
      setSaved(result.entity_id);return true;
    }catch(reason){
      if(reason instanceof ApiError && reason.status<500) {
        setErrorField(managedActorField(reason));
        setError(managedActorError(reason)??"Aktøren kunne ikke opprettes. Kontroller feltene og tilgangen til musikkontoret.");
        return false;
      }
      return await check(operation);
    }finally{writing.current=false;setSaving(false);}
  },[tenantId,editor.canWrite,uncertain,saved,draft,extra,tags,image,imageBusy,place,placeQuery,placeBusy,check]);
  const handle=useMemo(()=>({dirty,saving:saving||placeBusy||!!tags?.saving,save,discard}),[dirty,saving,tags?.saving,placeBusy,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);

  if(!editor.canWrite)return <p role="alert">Du har ikke skrivetilgang til dette musikkontoret.</p>;
  if(saved)return <section className="managed-profile-form">
    <h1>{draft.name}</h1><p role="status">Aktøren er lagret hos {office?.name}. Den er ikke publisert.</p>
    {image.choice && <p>Bildevalget er lagret. Fullfør bildebekreftelsen på aktørkortet før offentlig bruk.</p>}
    <Link className="primary-button" to={`/organizations/${saved}`}>Åpne lagret aktør</Link>
    <Link to="/organizations">Til aktøroversikten</Link>
  </section>;
  const submit=<button className="primary-button" type="submit" form="create-managed-actor"
    disabled={disabled||placeBusy||imageBusy||tags?.mode!=="shared"||tags.saving}>{saving?"Lagrer …":"Opprett aktør"}</button>;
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
          <p className="meta profile-scope">Aktøren opprettes upublisert hos {office?.name}.</p>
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
        tagSummary={tags?.summary} tagError={tags?.error??undefined}
        tags={<EditorialTagsField tenantId={tenantId} entity="organization" entityId={null}
          register={registerTags} disabled={disabled}>{null}</EditorialTagsField>}/>
    </form>
    {office?.image_asset_feature_enabled && <ActorImageDraftPicker
      tenantId={tenantId} name={draft.name} website={draft.website_url} municipalities={place?.municipality??""}
      managed value={image} onChange={setImage} onBusy={setImageBusy} disabled={disabled}/>}
    {error && <p role="alert" className="banner error">{error}</p>}
    {uncertain && <button type="button" className="ghost-button" disabled={saving} onClick={()=>void recover(false)}>Kontroller lagret status</button>}
    {uncertain&&retry&&<button type="button" className="ghost-button" disabled={saving} onClick={()=>void recover(true)}>Send samme utkast igjen</button>}
    <section className="actor-links">
      <div className="actor-links-header"><h3>Personkoblinger</h3><small className="meta">0 koblinger</small></div>
      <p className="meta">Opprett aktøren først. Deretter kan du knytte til personer eller opprette en ny kontaktperson.</p>
    </section>
    <ActorDraftPreview values={values} tags={tags?.sharedNames??""}/>
    <div className="actions profile-bottom-actions">
      {submit}
      <button type="button" className="ghost-button" disabled={disabled||!dirty||placeBusy||tags?.saving} onClick={discard}>Forkast endringer</button>
    </div>
  </section></main>;
}
