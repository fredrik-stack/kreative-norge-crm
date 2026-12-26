import {useCompactImagePreviews} from "./useCompactImagePreviews";
import {LiveCropPreviewGrid, LogoPreview} from "./ImageCrop";
import {useEffect, useRef, useState} from "react";
import {
  ApiError, renewImportImages, approveImportImage, getImportImageState, importImageCandidatePreview, importImagePreview, prepareImportImage,
  type ImportImageScope, type ImportImageState, type ImportPreparedImage,
} from "../api";
import {Field} from "./Field";

const kinds = {UPLOAD:"Lastet opp",DIRECT_URL:"Direkte lenke",DISCOVERED:"Valgt kilde",KEEP:"Behold eksisterende bilde",FALLBACK:"Standardbilde"};

function errorText(error: unknown) {
  if (error instanceof ApiError) {
    const code = typeof error.data === "object" && error.data && "code" in error.data ? error.data.code : "";
    if (error.status === 409) return "Bildegrunnlaget er endret. Hent oppdatert status før du prøver igjen.";
    if (error.status === 403) return "Bildet krever ansvarlig reviewer og bildeansvar ved aktivt musikkontor.";
    if (code === "IMAGE_CANDIDATE_UNAVAILABLE") return "Bildekandidaten har utløpt. Velg en annen kilde eller last opp et bilde.";
    if (code === "IMAGE_BUDGET_EXHAUSTED") return "Søkebudsjettet er brukt opp. Last opp en fil eller lim inn en bildelenke.";
    if (code === "IMAGE_PROVIDER_BUSY") return "Et annet bildesøk pågår. Prøv igjen om litt.";
    if (code === "IMAGE_RENEWAL_NOT_AVAILABLE") return "Forslagene kan ikke fornyes nå. Hent lagret bildestatus.";
    if (code === "IMAGE_SOURCE_DENIED") return "Bildet kan ikke brukes fordi det er sperret.";
    if (code === "IMAGE_SAFETY_UNAVAILABLE") return "Kunne ikke kontrollere om bildet kan brukes. Prøv igjen.";
  }
  return "Kunne ikke fullføre bildevalget. Kontroller lagret status før du fortsetter.";
}

export function ImportPrivateImagePanel({tenantId,jobId,revision,ordinal,organizationId,onState,onEditing}: {
  tenantId:number;jobId:number;revision:number;ordinal:number;organizationId:number|null;
  onState?:(state:ImportImageState)=>void;
  onEditing?:(dirty:boolean,saving:boolean)=>void;
}) {
  const scope: ImportImageScope = {revision,organization_id:organizationId};
  const [state,setState] = useState<ImportImageState|null>(null);
  const [prepared,setPrepared] = useState<ImportPreparedImage|null>(null);
  const [kind,setKind] = useState<"photo"|"logo">("photo");
  const [zoom,setZoom] = useState(1);
  const [focusX,setFocusX] = useState(0.5);
  const [focusY,setFocusY] = useState(0.5);
  const [file,setFile] = useState<File>();
  const [url,setUrl] = useState("");
  const [rights,setRights] = useState(false);
  const [alt,setAlt] = useState("");
  const [credit,setCredit] = useState("");
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  const [pendingApproval,setPendingApproval] = useState<Record<string,unknown>|null>(null);
  const [editedPreparation,setEditedPreparation] = useState<{operationId?:string}|null>(null);
  const [previewRef,setPreviewRef] = useState<string>();
  const [failedRefs,setFailedRefs] = useState<string[]>([]);
  const [showAll,setShowAll] = useState(false);
  const [renewing,setRenewing] = useState(false);
  const sending = useRef(false);
  const suggestions = state?.suggestions;
  const [localUrl,setLocalUrl] = useState<string>();
  const workspace=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    if (!file) {setLocalUrl(undefined);return;}
    const src=URL.createObjectURL(file);
    setLocalUrl(src);
    return ()=>URL.revokeObjectURL(src);
  },[file]);
  useEffect(()=>{
    if (!localUrl) return;
    // The native file dialog restores focus to its own input on close.
    const task=window.setTimeout(()=>workspace.current?.focus(),0);
    return ()=>window.clearTimeout(task);
  },[localUrl]);
  const remaining = (state?.candidates??[]).filter(item=>!failedRefs.includes(item.ref));
  const previews = useCompactImagePreviews(remaining,item=>item.ref,previewRef);
  const visible = showAll ? remaining : previews.compact;
  const previewCandidate = state?.candidates.find(candidate=>candidate.ref===previewRef);
  const previewUrl = file ? localUrl : previewCandidate
    ? importImageCandidatePreview(tenantId,jobId,ordinal,previewCandidate.ref,scope)
    : undefined;
  const editingLocked=busy||pendingApproval!==null;
  useEffect(()=>{if(state) onState?.(state);},[state,onState]);
  useEffect(()=>{
    onEditing?.(Boolean(editedPreparation||pendingApproval),busy);
    return ()=>onEditing?.(false,false);
  },[editedPreparation,pendingApproval,busy,onEditing]);

  function changePreparationInput(update:()=>void) {
    update();
    setPrepared(state?.image?.preparation??null);
    setEditedPreparation({});
    setRights(false);
  }

  function show(current: ImportImageState, recovering=false) {
    setState(current);
    if (recovering && editedPreparation &&
        (!editedPreparation.operationId || current.prepared?.operation_id!==editedPreparation.operationId)) {
      setPrepared(current.image?.preparation??null);
      return;
    }
    setPrepared(current.prepared ?? current.image?.preparation ?? null);
    setEditedPreparation(null);
  }
  useEffect(() => {
    const abort = new AbortController();
    void getImportImageState(tenantId,jobId,ordinal,{revision,organization_id:organizationId},abort.signal)
      .then(current=>{if(!abort.signal.aborted)show(current);})
      .catch(reason=>{if(!abort.signal.aborted)setError(errorText(reason));});
    return ()=>abort.abort();
  }, [tenantId,jobId,ordinal,organizationId,revision]);

  // Polling can only read the current result. An explicit click reserves any
  // additional search, including when the short-lived cache is lost.
  useEffect(() => {
    const pending=suggestions?.status==="PENDING";
    if ((!pending && !state?.candidates.length) || busy || file || pendingApproval) return;
    const controller = new AbortController();
    const timer = window.setTimeout(()=>{
      void getImportImageState(tenantId,jobId,ordinal,{revision,organization_id:organizationId},controller.signal)
        .then(current=>{
          if(controller.signal.aborted)return;
          setState(previous=>previous&&previous.revision===current.revision
            ? {...previous,suggestions:current.suggestions,candidates:current.candidates}:previous);
          if(!current.candidates.some(item=>item.ref===previewRef))setPreviewRef(undefined);
        })
        .catch(reason=>{if(!controller.signal.aborted)setError(errorText(reason));});
    },pending?4000:60000);
    return ()=>{controller.abort();window.clearTimeout(timer);};
  }, [tenantId,jobId,ordinal,revision,organizationId,state,busy,file,pendingApproval,previewRef,suggestions]);

  async function renew() {
    if(sending.current||editingLocked||!suggestions?.can_renew)return;
    sending.current=true;
    setBusy(true);setRenewing(true);setError("");
    try {
      const current=await renewImportImages(tenantId,jobId,ordinal,scope,crypto.randomUUID());
      setState(current);setFailedRefs([]);setPreviewRef(undefined);setShowAll(Boolean(current.image));
    } catch(reason){setError(errorText(reason));}
    finally {sending.current=false;setRenewing(false);setBusy(false);}
  }

  async function prepare(source: string, extra: Record<string,unknown> = {}) {
    setBusy(true);setError("");setRights(false);setPendingApproval(null);
    const operationId=crypto.randomUUID();
    setPrepared(state?.image?.preparation??null);
    setEditedPreparation({operationId});
    try {
      const result = await prepareImportImage(tenantId,jobId,ordinal,{
        ...scope,kind:source,operation_id:operationId,
        options:{image_kind:kind,focus_x:kind==="photo"?focusX:null,focus_y:kind==="photo"?focusY:null,zoom:kind==="photo"?zoom:null},
        ...extra,
      },source==="UPLOAD"?file:undefined);
      setPrepared(result);setEditedPreparation(null);
    } catch(reason) {setError(errorText(reason));}
    finally {setBusy(false);}
  }

  async function refresh() {
    setError("");setBusy(true);
    try {show(await getImportImageState(tenantId,jobId,ordinal,scope),true);setPendingApproval(null);}
    catch(reason){setError(errorText(reason));}
    finally {setBusy(false);}
  }

  async function approve() {
    if (!prepared || !state || editedPreparation) return;
    const command=pendingApproval??{...scope,operation_id:crypto.randomUUID(),preparation_id:prepared.id,
      expected_revision:state.revision,rights,alt_text:alt,credit};
    setPendingApproval(command);setBusy(true);setError("");
    try {
      const image=await approveImportImage(tenantId,jobId,ordinal,command);
      setState({...state,image,revision:image.revision});setPendingApproval(null);
    } catch(reason){if(reason instanceof ApiError&&reason.status<500)setPendingApproval(null);setError(errorText(reason));}
    finally{setBusy(false);}
  }

  return <div className="import-image-prep">
    {error && <p role="alert" className="form-error">{error}</p>}
    {error && <button type="button" className="ghost-button" disabled={busy} onClick={()=>void refresh()}>Hent lagret bildestatus</button>}
    {!state && !error && <p role="status">Henter bildeforslag …</p>}
    {state && <>
      {state.stale_image&&<p role="status">Den tidligere bildekilden har endret seg. Velg bildegrunnlag på nytt.</p>}
      {state.image_error==="IMAGE_SOURCE_DENIED" && <p role="status">Det forrige bildevalget er sperret. Velg et annet bilde.</p>}
      {state.image_error==="IMAGE_SAFETY_UNAVAILABLE" && <p role="status">Kunne ikke kontrollere det forrige bildevalget.</p>}
      <p role="status">{state.image ? "Bildevalg lagret for kandidaten." : prepared ? "Bildet er bearbeidet og klart for godkjenning." : "Ingen valg er lagret for kandidaten."}</p>
      {!file && suggestions && state.network_available && <>
        {suggestions.status==="PENDING" || renewing ? <p role="status">Henter bildeforslag …</p> : <>
          {!suggestions.website && <p className="meta">Ingen bekreftet nettside registrert.</p>}
          <p role="status" className="meta">
            {suggestions.provider==="BRAVE"?"Brave · ":suggestions.provider==="OFFICIAL"?"Nettside · ":""}
            {suggestions.status==="EXPIRED"?"Forslagene er utløpt.":
              suggestions.status==="FOUND"?"Bildeforslag hentet.":
              suggestions.status==="PROVIDER_ERROR"||suggestions.status==="DISABLED"
                ? suggestions.provider==="BRAVE"?"Brave er utilgjengelig.":"Kilden avviste henting eller svarte ikke.":
              suggestions.status==="TRANSIENT_UNAVAILABLE"?"Midlertidig bildelagring er utilgjengelig.":
              state.keep_status==="KEEP_AVAILABLE"?"Godkjent bilde kan beholdes.":"Ingen egnede treff."}
          </p>
          {suggestions.exhausted && <p role="status">Søkebudsjettet er brukt opp. Last opp en fil eller lim inn en bildelenke.</p>}
          {suggestions.can_renew && <div className="actions">
            <button type="button" className="ghost-button" disabled={editingLocked} onClick={()=>void renew()}>
              {suggestions.status==="EXPIRED"?"Forny forslag":"Finn alternativer"}
            </button>
            <span className="meta">{suggestions.remaining} søk igjen</span>
          </div>}
        </>}
      </>}
      {!file && state.candidates.length>0 && (!state.image || showAll || previewCandidate) && <>
        <div className="image-candidate-grid">
          {visible.map((item,index)=><button type="button" key={item.ref} className="image-candidate-card"
            disabled={editingLocked} aria-pressed={item.ref===previewRef}
            aria-label={`Velg treff ${index+1} fra ${item.domain}`}
            onClick={()=>changePreparationInput(()=>{
              setPreviewRef(item.ref===previewRef ? undefined : item.ref);setUrl("");
              setKind(item.suggested_kind??"photo");
              setFocusX(0.5);setFocusY(0.5);setZoom(1);
            })}>
            <img alt={`Bildekandidat fra ${item.domain}`}
              onLoad={event=>previews.loaded(item,event.currentTarget)}
              onError={()=>{setFailedRefs(current=>[...current,item.ref]);if(item.ref===previewRef)setPreviewRef(undefined);}}
              src={importImageCandidatePreview(tenantId,jobId,ordinal,item.ref,scope)}/>
            <strong>{item.suggested_kind==="logo"?"Logoforslag":"Fotoforslag"}</strong>
            <span className="meta">{item.provider==="BRAVE"?"Brave":"Nettside"} · {item.domain}</span>
            <span>{item.ref===previewRef?"Valgt bilde":"Velg bilde"}</span>
          </button>)}
        </div>
        {!remaining.length&&<p role="status">Ingen tilgjengelige forhåndsvisninger. Prøv en egen fil eller bildelenke.</p>}
      </>}
      {!file && (state.image && remaining.length>0 || remaining.length>visible.length || showAll) &&
        <button className="ghost-button" type="button" disabled={editingLocked} onClick={()=>setShowAll(!showAll)}>
          {showAll?"Vis færre bilder":state.image?"Finn alternativer":"Vis flere bilder"}
        </button>}
      {previewUrl && <div ref={workspace} tabIndex={-1} aria-label="Valgt bilde">
        {kind==="logo" ? <LogoPreview url={previewUrl}/> :
          <LiveCropPreviewGrid url={previewUrl} focusX={focusX} focusY={focusY} zoom={zoom}/>}
        {file && <button type="button" className="ghost-button" disabled={editingLocked}
          onClick={()=>changePreparationInput(()=>setFile(undefined))}>
          {state.candidates.length?"Tilbake til bildeforslag":"Fjern opplastet fil"}
        </button>}
      </div>}
      <div className="import-v2-fields">
        <Field label="Bildetype"><select value={kind} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setKind(event.target.value==="logo"?"logo":"photo"))}><option value="photo">Foto</option><option value="logo">Logo</option></select></Field>
        <Field label="Bildefil"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={editingLocked} onChange={event=>changePreparationInput(()=>{setFile(event.target.files?.[0]);event.target.value="";setPreviewRef(undefined);
          setFocusX(0.5);setFocusY(0.5);setZoom(1);setShowAll(false);setUrl("");})}/></Field>
        {state.network_available&&<Field label="Direkte bildelenke"><input type="url" value={url} disabled={editingLocked} onChange={event=>changePreparationInput(()=>{setUrl(event.target.value);setPreviewRef(undefined);setFile(undefined);})}/></Field>}
        {kind==="photo" && <>
          <Field label="Horisontalt fokus"><input type="range" min="0" max="1" step="0.01" value={focusX} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setFocusX(event.target.valueAsNumber))}/></Field>
          <Field label="Vertikalt fokus"><input type="range" min="0" max="1" step="0.01" value={focusY} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setFocusY(event.target.valueAsNumber))}/></Field>
          <Field label="Zoom"><input type="range" min="0.1" max="3" step="0.01" value={zoom} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setZoom(event.target.valueAsNumber))}/></Field>
        </>}
      </div>
      <div className="actions">
        {previewCandidate&&<button type="button" className="primary-button" disabled={editingLocked}
          onClick={()=>void prepare("DISCOVERED",{candidate_ref:previewCandidate.ref})}>Bearbeid dette bildet</button>}
        <button type="button" className="ghost-button" disabled={!file||editingLocked} onClick={()=>void prepare("UPLOAD")}>Bearbeid opplastet bilde</button>
        {state.network_available&&<button type="button" className="ghost-button" disabled={!url.trim()||editingLocked} onClick={()=>void prepare("DIRECT_URL",{url})}>Bearbeid bildelenke</button>}
        {state.keep_status==="KEEP_AVAILABLE" && <button type="button" className="ghost-button" disabled={editingLocked} onClick={()=>void prepare("KEEP")}>Behold eksisterende bilde</button>}
        <button type="button" className="ghost-button" disabled={editingLocked} onClick={()=>void prepare("FALLBACK")}>Velg standardbilde</button>
      </div>
      {state.keep_status==="IMAGE_SOURCE_DENIED" && <p role="status">Det eksisterende bildet er sperret.</p>}
      {state.keep_status==="IMAGE_SAFETY_UNAVAILABLE" && <p role="status">Kunne ikke kontrollere det eksisterende bildet.</p>}
      {prepared && <div>
        <p>{kinds[prepared.kind as keyof typeof kinds]}</p>
        {prepared.rendition_set_id && <div className="import-image-previews">
          <figure><img alt="Privat forhåndsvisning · Kvadrat" src={importImagePreview(tenantId,jobId,ordinal,prepared.id,"square",scope)}/><figcaption className="meta">Kvadrat</figcaption></figure>
        </div>}
        {state.image?.preparation.id!==prepared.id && <>
          {prepared.rendition_set_id && <>
            <div className="import-v2-fields">
              <Field label="Alternativ tekst"><input value={alt} maxLength={500} disabled={editingLocked} onChange={event=>setAlt(event.target.value)}/></Field>
              <Field label="Kreditering"><input value={credit} maxLength={500} disabled={editingLocked} onChange={event=>setCredit(event.target.value)}/></Field>
            </div>
            <label className="import-image-rights"><input type="checkbox" checked={rights} disabled={editingLocked} onChange={event=>setRights(event.target.checked)}/>{state.rights_text}</label>
          </>}
          <button type="button" className="primary-button" disabled={busy||Boolean(prepared.rendition_set_id&&!rights)} onClick={()=>void approve()}>{pendingApproval?"Kontroller bildevalg med samme operasjon":"Godkjenn bildevalget"}</button>
        </>}
      </div>}
    </>}
  </div>;
}
