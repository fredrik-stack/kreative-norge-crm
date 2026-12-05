import {useEffect, useState} from "react";
import {
  ApiError, approveImportImage, getImportImageState, importImageCandidatePreview, importImagePreview, prepareImportImage,
  type ImportImageScope, type ImportImageState, type ImportPreparedImage,
} from "../api";
import {Field} from "./Field";

const variants = {square:"Kvadrat",landscape:"Liggende",share:"Deling"};
const kinds = {UPLOAD:"Lastet opp",DIRECT_URL:"Direkte lenke",DISCOVERED:"Valgt kilde",KEEP:"Behold eksisterende bilde",FALLBACK:"Standardbilde"};

function errorText(error: unknown) {
  if (error instanceof ApiError) {
    const code = typeof error.data === "object" && error.data && "code" in error.data ? error.data.code : "";
    if (error.status === 409) return "Bildegrunnlaget er endret. Hent oppdatert status før du prøver igjen.";
    if (error.status === 403) return "Bildet krever ansvarlig reviewer og tilgang til riktig image-home.";
    if (code === "IMAGE_CANDIDATE_UNAVAILABLE") return "Bildekandidaten har utløpt. Velg en annen kilde eller last opp et bilde.";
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
  const [previewFailed,setPreviewFailed] = useState(false);
  const previewCandidate = state?.candidates.find(candidate=>candidate.ref===previewRef);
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
    {state && <>
      {state.stale_image&&<p role="status">Den tidligere bildekilden har endret seg. Velg bildegrunnlag på nytt.</p>}
      {state.image_error==="IMAGE_SOURCE_DENIED" && <p role="status">Det forrige bildevalget er sperret. Velg et annet bilde.</p>}
      {state.image_error==="IMAGE_SAFETY_UNAVAILABLE" && <p role="status">Kunne ikke kontrollere det forrige bildevalget.</p>}
      <p role="status">{state.image ? "Bildevalg lagret for kandidaten." : prepared ? "Bildet er bearbeidet og klart for godkjenning." : "Ingen valg er lagret for kandidaten."}</p>
      {state.candidates.length>0 && <div className="actions">{state.candidates.map((item,index)=><button type="button" key={item.ref}
        className="ghost-button" disabled={editingLocked} aria-pressed={item.ref===previewRef}
        onClick={()=>{setPreviewRef(previewRef===item.ref?undefined:item.ref);setPreviewFailed(false);}}>
          Forhåndsvis treff {index+1} fra {item.domain}
      </button>)}</div>}
      {previewCandidate&&<div>
        {previewFailed?<p role="status">Forhåndsvisningen er utilgjengelig. Velg et annet treff.</p>:
          <div className="import-image-previews"><figure><img key={previewCandidate.ref}
            alt={`Bildekandidat fra ${previewCandidate.domain}`} onError={()=>setPreviewFailed(true)}
            src={importImageCandidatePreview(tenantId,jobId,ordinal,previewCandidate.ref,scope)}/></figure></div>}
        <button type="button" className="ghost-button" disabled={editingLocked||previewFailed}
          onClick={()=>void prepare("DISCOVERED",{candidate_ref:previewCandidate.ref})}>Bearbeid dette bildet</button>
      </div>}
      <div className="import-v2-fields">
        <Field label="Bildetype"><select value={kind} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setKind(event.target.value==="logo"?"logo":"photo"))}><option value="photo">Foto</option><option value="logo">Logo</option></select></Field>
        <Field label="Bildefil"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={editingLocked} onChange={event=>changePreparationInput(()=>setFile(event.target.files?.[0]))}/></Field>
        {state.network_available&&<Field label="Direkte bildelenke"><input type="url" value={url} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setUrl(event.target.value))}/></Field>}
        {kind==="photo" && <>
          <Field label="Horisontalt fokus"><input type="range" min="0" max="1" step="0.01" value={focusX} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setFocusX(event.target.valueAsNumber))}/></Field>
          <Field label="Vertikalt fokus"><input type="range" min="0" max="1" step="0.01" value={focusY} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setFocusY(event.target.valueAsNumber))}/></Field>
          <Field label="Zoom"><input type="range" min="0.1" max="3" step="0.01" value={zoom} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setZoom(event.target.valueAsNumber))}/></Field>
        </>}
      </div>
      <div className="actions">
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
          {Object.entries(variants).map(([variant,label])=><figure key={variant}><img loading="lazy" alt={`Privat forhåndsvisning · ${label}`} src={importImagePreview(tenantId,jobId,ordinal,prepared.id,variant,scope)}/><figcaption className="meta">{label}</figcaption></figure>)}
        </div>}
        {state.image?.preparation.id!==prepared.id && <>
          {prepared.rendition_set_id && <>
            <div className="import-v2-fields">
              <Field label="Alternativ tekst"><input value={alt} maxLength={500} disabled={editingLocked} onChange={event=>setAlt(event.target.value)}/></Field>
              <Field label="Kreditering"><input value={credit} maxLength={500} disabled={editingLocked} onChange={event=>setCredit(event.target.value)}/></Field>
            </div>
            <label className="import-image-rights"><input type="checkbox" checked={rights} disabled={editingLocked} onChange={event=>setRights(event.target.checked)}/>{state.rights_text}</label>
          </>}
          <button type="button" className="primary-button" disabled={busy||Boolean(prepared.rendition_set_id&&!rights)} onClick={()=>void approve()}>{pendingApproval?"Kontroller bildevalg med samme operasjon":"Lagre bildevalg"}</button>
        </>}
      </div>}
    </>}
  </div>;
}
