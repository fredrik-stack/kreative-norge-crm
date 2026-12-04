import {useEffect, useState} from "react";
import {
  ApiError, approveImportImage, getImportImageState, importImagePreview, prepareImportImage,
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

export function ImportPrivateImagePanel({tenantId,jobId,revision,ordinal,organizationId,canKeep}: {
  tenantId:number;jobId:number;revision:number;ordinal:number;organizationId:number|null;canKeep:boolean;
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
  const [approvalOperation,setApprovalOperation] = useState<string|null>(null);

  function show(current: ImportImageState) {
    setState(current);
    setPrepared(current.prepared ?? current.image?.preparation ?? null);
  }
  useEffect(() => {
    const abort = new AbortController();
    void getImportImageState(tenantId,jobId,ordinal,{revision,organization_id:organizationId},abort.signal)
      .then(show).catch(reason=>{if(!abort.signal.aborted)setError(errorText(reason));});
    return ()=>abort.abort();
  }, [tenantId,jobId,ordinal,organizationId,revision]);

  async function prepare(source: string, extra: Record<string,unknown> = {}) {
    setBusy(true);setError("");setRights(false);setApprovalOperation(null);
    try {
      const result = await prepareImportImage(tenantId,jobId,ordinal,{
        ...scope,kind:source,operation_id:crypto.randomUUID(),
        options:{image_kind:kind,focus_x:kind==="photo"?focusX:null,focus_y:kind==="photo"?focusY:null,zoom:kind==="photo"?zoom:null},
        ...extra,
      },source==="UPLOAD"?file:undefined);
      setPrepared(result);
    } catch(reason) {setError(errorText(reason));}
    finally {setBusy(false);}
  }

  async function refresh() {
    setError("");setBusy(true);
    try {show(await getImportImageState(tenantId,jobId,ordinal,scope));setApprovalOperation(null);}
    catch(reason){setError(errorText(reason));}
    finally {setBusy(false);}
  }

  async function approve() {
    if (!prepared || !state) return;
    const operation = approvalOperation ?? crypto.randomUUID();
    setApprovalOperation(operation);setBusy(true);setError("");
    try {
      const image = await approveImportImage(tenantId,jobId,ordinal,{...scope,operation_id:operation,preparation_id:prepared.id,
        expected_revision:state.revision,rights,alt_text:alt,credit});
      setState({...state,image,revision:image.revision});setApprovalOperation(null);
    } catch(reason){if(reason instanceof ApiError && reason.status<500)setApprovalOperation(null);setError(errorText(reason));}
    finally{setBusy(false);}
  }

  return <div className="import-image-prep">
    {error && <p role="alert" className="form-error">{error}</p>}
    {error && <button type="button" className="ghost-button" disabled={busy} onClick={()=>void refresh()}>Hent lagret bildestatus</button>}
    {state && <>
      <p role="status">{state.image ? "Bildevalg lagret for kandidaten." : prepared ? "Bildet er bearbeidet og klart for godkjenning." : "Ingen valg er lagret for kandidaten."}</p>
      {state.candidates.length>0 && <div className="actions">{state.candidates.map(item=><button type="button" key={item.ref} className="ghost-button" disabled={busy}
        onClick={()=>void prepare("DISCOVERED",{candidate_ref:item.ref})}>Bruk treff fra {item.domain}</button>)}</div>}
      <div className="import-v2-fields">
        <Field label="Bildetype"><select value={kind} disabled={busy} onChange={event=>setKind(event.target.value==="logo"?"logo":"photo")}><option value="photo">Foto</option><option value="logo">Logo</option></select></Field>
        <Field label="Bildefil"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={event=>setFile(event.target.files?.[0])}/></Field>
        {state.network_available&&<Field label="Direkte bildelenke"><input type="url" value={url} disabled={busy} onChange={event=>setUrl(event.target.value)}/></Field>}
        {kind==="photo" && <>
          <Field label="Horisontalt fokus"><input type="range" min="0" max="1" step="0.01" value={focusX} disabled={busy} onChange={event=>setFocusX(event.target.valueAsNumber)}/></Field>
          <Field label="Vertikalt fokus"><input type="range" min="0" max="1" step="0.01" value={focusY} disabled={busy} onChange={event=>setFocusY(event.target.valueAsNumber)}/></Field>
          <Field label="Zoom"><input type="range" min="0.1" max="3" step="0.01" value={zoom} disabled={busy} onChange={event=>setZoom(event.target.valueAsNumber)}/></Field>
        </>}
      </div>
      <div className="actions">
        <button type="button" className="ghost-button" disabled={!file||busy} onClick={()=>void prepare("UPLOAD")}>Bearbeid opplastet bilde</button>
        {state.network_available&&<button type="button" className="ghost-button" disabled={!url.trim()||busy} onClick={()=>void prepare("DIRECT_URL",{url})}>Bearbeid bildelenke</button>}
        {canKeep && <button type="button" className="ghost-button" disabled={busy} onClick={()=>void prepare("KEEP")}>Behold eksisterende bilde</button>}
        <button type="button" className="ghost-button" disabled={busy} onClick={()=>void prepare("FALLBACK")}>Velg standardbilde</button>
      </div>
      {prepared && <div>
        <p>{kinds[prepared.kind as keyof typeof kinds]}</p>
        {prepared.rendition_set_id && <div className="import-image-previews">
          {Object.entries(variants).map(([variant,label])=><figure key={variant}><img loading="lazy" alt={`Privat forhåndsvisning · ${label}`} src={importImagePreview(tenantId,jobId,ordinal,prepared.id,variant,scope)}/><figcaption className="meta">{label}</figcaption></figure>)}
        </div>}
        {state.image?.preparation.id!==prepared.id && <>
          {prepared.rendition_set_id && <>
            <div className="import-v2-fields">
              <Field label="Alternativ tekst"><input value={alt} maxLength={500} disabled={busy} onChange={event=>setAlt(event.target.value)}/></Field>
              <Field label="Kreditering"><input value={credit} maxLength={500} disabled={busy} onChange={event=>setCredit(event.target.value)}/></Field>
            </div>
            <label className="import-image-rights"><input type="checkbox" checked={rights} disabled={busy} onChange={event=>setRights(event.target.checked)}/>{state.rights_text}</label>
          </>}
          <button type="button" className="primary-button" disabled={busy||Boolean(prepared.rendition_set_id&&!rights)} onClick={()=>void approve()}>Lagre bildevalg</button>
        </>}
      </div>}
    </>}
  </div>;
}
