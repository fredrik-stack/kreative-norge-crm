import {useCompactImagePreviews} from "./useCompactImagePreviews";
import {LiveCropPreviewGrid, LogoPreview} from "./ImageCrop";
import {useEffect, useLayoutEffect, useRef, useState} from "react";
import {
  ApiError, renewImportImages, approveImportImage, getImportImageState, importImageCandidatePreview, importImagePreview, prepareImportImage,
  type ImportImageScope, type ImportImageState, type ImportPreparedImage,
} from "../api";
import {Field} from "./Field";
import "./ImportPrivateImagePanel.css";

const kinds = {UPLOAD:"Lastet opp",DIRECT_URL:"Direkte lenke",DISCOVERED:"Valgt kilde",KEEP:"Behold eksisterende bilde",FALLBACK:"Standardbilde"};

function errorText(error: unknown) {
  if (error instanceof ApiError) {
    const code = typeof error.data === "object" && error.data && "code" in error.data ? error.data.code : "";
    if (code === "INVALID_IMAGE_QUERY") return "Bruk kun offentlig aktørnavn og sted, 1–400 tegn og høyst 50 ord.";
    if (code === "INVALID_IMAGE_FORMAT" || code === "INVALID_IMAGE_SOURCE")
      return "Bildet kan ikke leses i dette formatet. Bruk JPEG, PNG eller WebP. Eksporter SVG som PNG først.";
    if (code === "IMAGE_SOURCE_UNAVAILABLE") return "Kunne ikke hente bildet. Kontroller kilden eller last opp JPEG, PNG eller WebP.";
    if (error.status === 403) return "Bildet krever ansvarlig reviewer og bildeansvar ved aktivt musikkontor.";
    if (code === "IMAGE_CANDIDATE_UNAVAILABLE") return "Bildekandidaten har utløpt. Velg en annen kilde eller last opp et bilde.";
    if (code === "IMAGE_BUDGET_EXHAUSTED") return "Du kan fortsette uten bilde. Last opp en fil eller lim inn en bildelenke.";
    if (code === "IMAGE_PROVIDER_BUSY") return "Et annet bildesøk pågår. Prøv igjen om litt.";
    if (code === "IMAGE_RENEWAL_NOT_AVAILABLE") return "Forslagene kan ikke fornyes nå. Hent lagret bildestatus.";
    if (error.status === 409) return "Bildegrunnlaget er endret. Hent oppdatert status før du prøver igjen.";
    if (code === "IMAGE_SOURCE_DENIED") return "Bildet kan ikke brukes fordi det er sperret.";
    if (code === "IMAGE_SAFETY_UNAVAILABLE") return "Kunne ikke kontrollere om bildet kan brukes. Prøv igjen.";
  }
  return "Kunne ikke fullføre bildevalget. Kontroller lagret status før du fortsetter.";
}

type PanelProps = {
  tenantId:number;jobId:number;revision:number;ordinal:number;organizationId:number|null;
  blocked?:boolean;
  onState?:(state:ImportImageState)=>void;
  onEditing?:(dirty:boolean,saving:boolean)=>void;
};

type WindowedState = ImportImageState & {deadline?:number};

// The server owns the original 30-minute deadline. A slow response, an edit,
// a background tab or reopening this component must not restart that clock.
async function withWindow(read:Promise<ImportImageState>):Promise<WindowedState> {
  const started=Date.now();
  const current=await read;
  return current.expires_in_ms ? {...current,deadline:started+current.expires_in_ms} : current;
}

function updateSuggestions(previous:WindowedState|null,current:WindowedState) {
  return previous&&previous.revision===current.revision ? {...previous,
    suggestions:current.suggestions,candidates:current.candidates,deadline:current.deadline,
    expires_in_ms:current.expires_in_ms,keep_preview_url:current.keep_preview_url,keep_status:current.keep_status,
  } : previous;
}

export function ImportPrivateImagePanel(props:PanelProps) {
  const {tenantId,jobId,revision,ordinal,organizationId}=props;
  return <ImagePanel key={JSON.stringify([tenantId,jobId,revision,ordinal,organizationId])} {...props}/>;
}

function ImagePanel({tenantId,jobId,revision,ordinal,organizationId,onState,onEditing,blocked=false}:PanelProps) {
  const scope: ImportImageScope = {revision,organization_id:organizationId};
  const [state,setState] = useState<WindowedState|null>(null);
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
  const [awaitingConsent,setAwaitingConsent] = useState(false);
  const [previewAttempt,setPreviewAttempt]=useState(0);
  const [error,setError] = useState("");
  const [pendingApproval,setPendingApproval] = useState<Record<string,unknown>|null>(null);
  const [editedPreparation,setEditedPreparation] = useState<{operationId?:string}|null>(null);
  const [previewRef,setPreviewRef] = useState<string>();
  const [failedRefs,setFailedRefs] = useState<string[]>([]);
  const [alternativesOpen,setAlternativesOpen]=useState(false);
  const [showAll,setShowAll] = useState(false);
  const [largePreview,setLargePreview] = useState(false);
  const [readbackRequired,setReadbackRequired] = useState(false);
  const sending = useRef(false);
  const [query,setQuery] = useState("");
  const [searching,setSearching] = useState(false);
  const [searchError,setSearchError] = useState("");
  const searchEpoch = useRef(0);
  useEffect(()=>()=>{searchEpoch.current++;},[tenantId,jobId,ordinal,revision,organizationId]);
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
  const hidden = state?.image && !showAll && !previewRef ? remaining.length : remaining.length-visible.length;
  const previewCandidate = state?.candidates.find(candidate=>candidate.ref===previewRef);
  const previewUrl = file ? localUrl : previewCandidate
    ? importImageCandidatePreview(tenantId,jobId,ordinal,previewCandidate.ref,scope)
    : undefined;
  const editingLocked=blocked||busy||pendingApproval!==null;
  // Preparing the crop is not a receipt for the user's rights and selection.
  // Navigation stays guarded across both requests and the gap between them.
  const dirty=Boolean(editedPreparation||pendingApproval||awaitingConsent);
  const needsApproval=prepared&&(prepared.id!==state?.image?.preparation.id||awaitingConsent);
  useLayoutEffect(()=>{if(state) onState?.(state);},[state,onState]);
  useLayoutEffect(()=>{
    onEditing?.(dirty,busy);
    return ()=>onEditing?.(false,false);
  },[dirty,busy,onEditing]);
  useEffect(()=>{
    if(!dirty&&!busy)return;
    const warn=(event:BeforeUnloadEvent)=>{event.preventDefault();event.returnValue="";};
    window.addEventListener("beforeunload",warn);
    return ()=>window.removeEventListener("beforeunload",warn);
  },[dirty,busy]);

  function changePreparationInput(update:()=>void) {
    update();
    setPrepared(state?.image?.preparation??null);
    setEditedPreparation({});
    setAwaitingConsent(false);
    setRights(false);
  }

  function finishChoice() {
    setPendingApproval(null);setEditedPreparation(null);setAwaitingConsent(false);
    setAlternativesOpen(false);setShowAll(false);setPreviewRef(undefined);setFile(undefined);
    setUrl("");setAlt("");setCredit("");setRights(false);
  }

  function show(current: ImportImageState, recovering=false) {
    setState(current);
    if (recovering && pendingApproval && current.image && current.image.operation_id===pendingApproval.operation_id &&
        current.image.preparation.id===pendingApproval.preparation_id) {
      setPrepared(current.image.preparation);
      finishChoice();
      return;
    }
    if (recovering && editedPreparation) {
      // A lost preparation response can be recovered only by its operation.
      if (!editedPreparation.operationId || current.prepared?.operation_id!==editedPreparation.operationId) {
        setPrepared(current.image?.preparation??null);
        return;
      }
      setAwaitingConsent(true);
    } else if (recovering && (pendingApproval||awaitingConsent)) {
      // Never carry rights, text or an approval over to a different crop.
      // With two tabs the latest prepared image need not be ours.
      if(state?.revision!==current.revision) {
        setRights(false);
        setError("Bildevalget er endret i en annen fane. Kontroller valget før du fortsetter.");
        // A different operation can approve the same underlying crop with
        // different credit or alt text. Our local values still need a choice.
        setPendingApproval(null);setAwaitingConsent(true);
      } else if(pendingApproval) {
        setError("Lagringen er ikke bekreftet. Kontroller med samme operasjon.");
      }
      return;
    }
    setPrepared(current.prepared ?? current.image?.preparation ?? null);
    setEditedPreparation(null);
  }
  useEffect(() => {
    const abort = new AbortController();
    void withWindow(getImportImageState(tenantId,jobId,ordinal,{revision,organization_id:organizationId},abort.signal))
      .then(current=>{if(!abort.signal.aborted)show(current);})
      .catch(reason=>{if(!abort.signal.aborted)setError(errorText(reason));});
    return ()=>abort.abort();
  }, [tenantId,jobId,ordinal,organizationId,revision]);

  useEffect(()=>{
    const deadline=state?.deadline;
    if (!deadline || !state.candidates.length) return;
    const expire=()=>{
      if(Date.now()<deadline)return;
      setState(previous=>previous?.deadline===deadline ? {...previous,candidates:[],deadline:undefined,
        suggestions:previous.suggestions && {...previous.suggestions,status:"CHECK_EXPIRY",can_fallback:false,
          can_search:false,can_renew:false}} : previous);
      if(previewRef) {
        setPreviewRef(undefined);
        // Keep independently processed preparations, approvals and uploads.
        if(editedPreparation&&!editedPreparation.operationId)setError("Forhåndsvisningen utløp før bearbeiding. Velg et nytt bilde eller forkast endringen.");
        setEditedPreparation(current=>current?.operationId?current:null);
      }
    };
    const timer=window.setTimeout(expire,Math.max(0,deadline-Date.now()));
    document.addEventListener("visibilitychange",expire);
    return ()=>{window.clearTimeout(timer);document.removeEventListener("visibilitychange",expire);};
  },[state?.deadline,state?.candidates.length,previewRef,editedPreparation]);

  // Polling and broken previews never authorize paid traffic.
  useEffect(() => {
    const checkExpiry=suggestions?.status==="CHECK_EXPIRY";
    const pending=suggestions?.status==="PENDING"||checkExpiry;
    if ((!pending && !state?.candidates.length) || busy || file || pendingApproval || searching) return;
    const controller = new AbortController();
    const timer = window.setTimeout(()=>{
      void withWindow(getImportImageState(tenantId,jobId,ordinal,{revision,organization_id:organizationId},controller.signal))
        .then(current=>{
          if(controller.signal.aborted)return;
          setState(previous=>updateSuggestions(previous,current));
          if(!current.candidates.some(item=>item.ref===previewRef))setPreviewRef(undefined);
        })
        .catch(reason=>{if(!controller.signal.aborted)setError(errorText(reason));});
    },checkExpiry?0:pending?4000:60000);
    return ()=>{controller.abort();window.clearTimeout(timer);};
  }, [tenantId,jobId,ordinal,revision,organizationId,state,busy,file,pendingApproval,previewRef,suggestions,searching]);

  // A preview search must not lock the upload control or replace an edit.
  // Hide invalidated references as soon as a search starts. Only update
  // the list underneath any newer file, crop, credit or rights selection.
  async function alternatives(options?:{failed_refs:string[]}|{query:string}) {
    if (sending.current || editingLocked || file || previewRef || url || readbackRequired) return;
    const epoch=++searchEpoch.current;
    sending.current=true;
    setSearching(true);setSearchError("");setError("");
    setState(previous=>previous&&{...previous,candidates:[]});
    try {
      const current=await withWindow(options
        ? renewImportImages(tenantId,jobId,ordinal,scope,crypto.randomUUID(),options)
        : renewImportImages(tenantId,jobId,ordinal,scope,crypto.randomUUID()));
      if (searchEpoch.current!==epoch) return;
      if (current.revision!==state?.revision) {
        setReadbackRequired(true);
        setSearchError("Bildevalget ble endret. Hent lagret bildestatus.");
        return;
      }
      setState(previous=>updateSuggestions(previous,current));
      setFailedRefs([]);setShowAll(Boolean(current.image));setQuery("");
    } catch(reason) {
      if(searchEpoch.current!==epoch) return;
      setSearchError(errorText(reason));
      // A lost reply can follow a successful reservation. Read back before
      // exposing any old reference. This GET cannot consume another search.
      try {
        const current=await withWindow(getImportImageState(tenantId,jobId,ordinal,scope));
        if (searchEpoch.current===epoch) {
          if (current.revision!==state?.revision) {
            setReadbackRequired(true);
            setSearchError("Bildevalget ble endret. Hent lagret bildestatus.");
            return;
          }
          const uncertain=!(reason instanceof ApiError)||reason.status>=500;
          const recovered=uncertain &&
            current.suggestions?.status==="FOUND" &&
            current.candidates.some(hit=>!state.candidates.some(old=>old.ref===hit.ref));
          if(recovered) {setSearchError("");setQuery("");setFailedRefs([]);setShowAll(Boolean(current.image));}
          setState(previous=>updateSuggestions(previous,current));
        }
      } catch {
        if (searchEpoch.current===epoch) {
          setReadbackRequired(true);
          setSearchError("Ukjent søkeresultat. Hent lagret bildestatus.");
        }
      }
    } finally {
      if(searchEpoch.current===epoch){sending.current=false;setSearching(false);}
    }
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
      setPrepared(result);setEditedPreparation(null);setAwaitingConsent(true);
    } catch(reason) {setError(errorText(reason));}
    finally {setBusy(false);}
  }

  async function refresh() {
    setError("");setSearchError("");setBusy(true);
    try {
      show(await withWindow(getImportImageState(tenantId,jobId,ordinal,scope)),true);
      setPreviewAttempt(n=>n+1);setReadbackRequired(false);
    }
    catch(reason){setError(errorText(reason));}
    finally {setBusy(false);}
  }

  async function approve() {
    if (searching || !prepared || !state || editedPreparation) return;
    const command=pendingApproval??{...scope,operation_id:crypto.randomUUID(),preparation_id:prepared.id,
      expected_revision:state.revision,rights,alt_text:prepared.kind==="KEEP"?"":alt,credit:prepared.kind==="KEEP"?"":credit};
    setPendingApproval(command);setAwaitingConsent(true);setBusy(true);setError("");
    try {
      const image=await approveImportImage(tenantId,jobId,ordinal,command);
      if(image.status!=="APPROVED"||image.operation_id!==command.operation_id||image.revision!==state.revision+1||
          image.preparation.id!==prepared.id||image.preparation.ordinal!==ordinal||
          image.preparation.rendition_set_id!==prepared.rendition_set_id)throw new Error("Unexpected image receipt");
      if(pendingApproval) {
        // Replaying an operation returns its original receipt, even if a
        // newer tab has superseded it. Check the current choice separately.
        await refresh();
        return;
      }
      setState(previous=>previous&&{...previous,image,revision:image.revision,stale_image:false,image_error:null});
      finishChoice();
    } catch(reason){
      if(reason instanceof ApiError&&reason.status<500){
        setPendingApproval(null);
        if(reason.status===409){setRights(false);setReadbackRequired(true);}
      }
      setError(errorText(reason));
    }
    finally{setBusy(false);}
  }

  const previewFailed=()=>setError("Kunne ikke vise utsnittet. Hent lagret bildestatus og kontroller bildet.");
  return <div className="import-image-prep">
    {error && <p role="alert" className="form-error">{error}</p>}
    {(error||readbackRequired&&!searchError) && <button type="button" className="ghost-button" disabled={blocked||busy||searching} onClick={()=>void refresh()}>Hent lagret bildestatus</button>}
    {!state && !error && <p role="status">Henter bildeforslag …</p>}
    {state && <>
      {state.stale_image&&<p role="status">Den tidligere bildekilden har endret seg. Velg bildegrunnlag på nytt.</p>}
      {state.image_error==="IMAGE_SOURCE_DENIED" && <p role="status">Det forrige bildevalget er sperret. Velg et annet bilde.</p>}
      {state.image_error==="IMAGE_SAFETY_UNAVAILABLE" && <p role="status">Kunne ikke kontrollere det forrige bildevalget.</p>}
      <p role="status">{busy&&pendingApproval ? "Lagrer bilde …" : pendingApproval ? "Lagringen er ikke bekreftet."
        : busy&&editedPreparation ? "Bearbeider bilde …"
        : editedPreparation ? "Endringen er ikke lagret."
        : needsApproval ? "Bildet er bearbeidet og klart for godkjenning."
        : state.image ? "Bilde lagret" : state.revision ? "Kontroller lagret bildevalg." : "Ingen valg er lagret for kandidaten."}</p>
      {state.image?.preparation.kind==="FALLBACK"&&<p className="meta">{kinds.FALLBACK}</p>}
      {state.image?.preparation.rendition_set_id&&<div className="import-image-previews">
        <figure><img key={previewAttempt} onError={previewFailed} alt="Privat forhåndsvisning · Kvadrat"
          src={importImagePreview(tenantId,jobId,ordinal,state.image.preparation.id,"square",scope)}/>
          <figcaption className="meta">Godkjent bilde</figcaption></figure>
      </div>}
      {!state.network_available && <p className="meta">Last opp bilde eller fortsett uten bilde.</p>}
      {state.image&&!file&&state.network_available&&suggestions&&!remaining.length&&!alternativesOpen&&
        (suggestions.can_renew||suggestions.can_search)&&<button type="button" className="ghost-button"
          onClick={()=>setAlternativesOpen(true)}>Vis alternativer</button>}
      {!file && suggestions && state.network_available && (!state.image||alternativesOpen||showAll) && <>
        {suggestions.svg_only && !searching && !remaining.length && <p className="meta">Vi fant SVG, men ingen egnede bildefiler på nettstedet. Bruk en PNG-versjon av logoen eller velg en annen kilde.</p>}
        {searchError && !searching && <div>
          <p role="alert" className="form-error">{searchError}</p>
          <button type="button" className="ghost-button" disabled={editingLocked} onClick={()=>void refresh()}>Oppdater forslag</button>
        </div>}
        {searching ? <p role="status">{suggestions.can_renew && suggestions.provider==="OFFICIAL" && !query.trim() ? "Henter bildeforslag …":"Henter bilder fra Brave …"}</p>
          : suggestions.status==="CHECK_EXPIRY" ? <p role="status">Kontrollerer bildestatus …</p>
          : suggestions.status==="PENDING" ? <p role="status">Henter bildeforslag …</p> : <>
          {!suggestions.website && <p className="meta">Ingen bekreftet nettside registrert.</p>}
          <p role="status" className="meta">
            {suggestions.provider==="BRAVE"?"Brave · ":suggestions.provider==="OFFICIAL"?"Nettside · ":""}
            {suggestions.status==="EXPIRED"?"Forslagene er utløpt. Lagrede bildevalg beholdes.":
              suggestions.status==="FOUND"?(remaining.length?"Bildeforslag hentet.":"Ingen egnede treff."):
              suggestions.status==="RATE_LIMITED"?"Brave har nådd søkegrensen. Prøv senere.":
              suggestions.status==="DISABLED"?"Søk er ikke tilgjengelig med denne tilgangen.":
              suggestions.status==="PROVIDER_ERROR"
                ? suggestions.provider==="BRAVE"?"Brave er utilgjengelig.":"Kilden avviste henting eller svarte ikke.":
              suggestions.status==="TRANSIENT_UNAVAILABLE"?"Midlertidig bildelagring er utilgjengelig.":
              suggestions.status==="CONFLICT"?"Bildegrunnlaget er endret. Kontroller aktøren og kilden.":
              suggestions.status==="NO_BASIS"&&state.keep_status!=="KEEP_AVAILABLE"?"Mangler grunnlag for automatisk bildesøk.":
              state.keep_status==="KEEP_AVAILABLE"?"Godkjent bilde kan beholdes.":"Ingen egnede treff."}
          </p>
          {suggestions.can_fallback && suggestions.status==="FOUND" && suggestions.provider==="OFFICIAL" &&
            state.network_available && state.candidates.length>0 && !state.image && !prepared && !editedPreparation &&
            !remaining.length && !searching && !file && !previewRef && !url && !query && state.candidates.every(item=>item.provider==="OFFICIAL") &&
            <button type="button" className="ghost-button" disabled={editingLocked}
              onClick={()=>void alternatives({failed_refs:state.candidates.map(item=>item.ref)})}>Hent bilder fra Brave</button>}
          {suggestions.exhausted && <p role="status">Du kan fortsette uten bilde. {remaining.length>0?"Velg et treff, last opp en fil eller lim inn en bildelenke.":"Last opp en fil eller lim inn en bildelenke."}</p>}
          {suggestions.can_renew && !readbackRequired && !url && !previewRef && <div className="actions">
            <button type="button" className="ghost-button" disabled={editingLocked} onClick={()=>void alternatives()}>
              {suggestions.status==="EXPIRED"?"Hent nye bildeforslag":"Finn alternativer"}
            </button>
          </div>}
        </>}
      </>}
      {!file && !searching && state.candidates.length>0 && (!state.image || showAll || previewCandidate) && <>
        <div className="image-candidate-grid">
          {visible.map((item,index)=><button type="button" key={item.ref} className={item.ref===previewRef?"image-candidate-card active":"image-candidate-card"}
            disabled={editingLocked} aria-pressed={item.ref===previewRef}
            aria-label={`Velg treff ${index+1} fra ${item.domain}`}
            onClick={()=>changePreparationInput(()=>{
              setPreviewRef(item.ref===previewRef ? undefined : item.ref);setUrl("");setLargePreview(false);
              setKind(item.suggested_kind??"photo");
              setFocusX(0.5);setFocusY(0.5);setZoom(1);
            })}>
            <img alt={`Bildekandidat fra ${item.domain}`}
              onLoad={event=>previews.loaded(item,event.currentTarget)}
              onError={()=>{setFailedRefs(current=>[...current,item.ref]);if(item.ref===previewRef)setPreviewRef(undefined);}}
              src={importImageCandidatePreview(tenantId,jobId,ordinal,item.ref,scope)}/>
            <strong>{item.suggested_kind==="logo"?"Logo":item.suggested_kind==="photo"?"Representativt bilde":"Usikker tilknytning · kontroller kilden"}</strong>
            <span className="meta">{item.provider==="BRAVE"?"Brave":"Nettside"} · {item.domain}</span>
            <span>{item.ref===previewRef?"Valgt bilde":"Velg bilde"}</span>
          </button>)}
        </div>
        {!remaining.length&&!searching&&<p role="status">Ingen tilgjengelige forhåndsvisninger. Prøv en egen fil eller bildelenke.</p>}
      </>}
      {!file && !searching && remaining.length>0 && (hidden>0 || showAll) &&
        <div className="actions">
          <button className="ghost-button" type="button" disabled={editingLocked}
            aria-expanded={showAll} onClick={()=>{setShowAll(!showAll);setAlternativesOpen(!showAll);}}>
            {showAll?"Vis færre bilder":"Vis flere bilder"}
          </button>
          <span className="meta">{showAll?`Viser alle ${remaining.length} treff`:`${hidden} flere fra samme søk · bruker ingen ekstra søk`}</span>
        </div>}
      {!file && !searching && !readbackRequired && (!state.image||showAll||alternativesOpen) && state.network_available && suggestions?.can_search && !previewRef && !url && <details className="import-image-search">
            <summary className="ghost-button">Endre bildesøk</summary>
            <Field label="Søk i Brave"><input type="search" value={query} maxLength={400} disabled={editingLocked}
              onChange={event=>setQuery(event.target.value)}
              onKeyDown={event=>{
                if(event.key!=="Enter" || event.nativeEvent.isComposing) return;
                event.preventDefault();
                if(query.trim()) void alternatives({query:query.trim()});
              }}/></Field>
            <p className="meta">Bruk kun offentlig aktørnavn og sted. Et nytt søk i Brave erstatter forslagene.</p>
            <button type="button" className="ghost-button" disabled={editingLocked||!query.trim()}
              onClick={()=>void alternatives({query:query.trim()})}>Finn bilder</button>
          </details>}
      {previewUrl && <div ref={workspace} tabIndex={-1} aria-label="Valgt bilde"
        className={largePreview?"import-image-large":undefined}>
        <button type="button" className="ghost-button" aria-expanded={largePreview}
          onClick={()=>setLargePreview(!largePreview)}>{largePreview?"Vis mindre bilde":"Vis større bilde"}</button>
        {kind==="logo" ? <LogoPreview url={previewUrl}/> :
          <LiveCropPreviewGrid url={previewUrl} focusX={focusX} focusY={focusY} zoom={zoom}/>}
        {file && <button type="button" className="ghost-button" disabled={editingLocked}
          onClick={()=>changePreparationInput(()=>setFile(undefined))}>
          {state.candidates.length||searching?"Tilbake til bildeforslag":"Fjern opplastet fil"}
        </button>}
      </div>}
      <div className="import-v2-fields">
        <Field label="Bildetype"><select value={kind} disabled={editingLocked} onChange={event=>changePreparationInput(()=>setKind(event.target.value==="logo"?"logo":"photo"))}><option value="photo">Foto</option><option value="logo">Logo</option></select></Field>
        <Field label="Bildefil"><input type="file" accept="image/jpeg,image/png,image/webp" disabled={editingLocked} onChange={event=>{
          const selected=event.target.files?.[0];
          event.target.value="";
          if (!selected) return;
          if (selected.type==="image/svg+xml" || /[.]svgz?$/i.test(selected.name)) {
            setError("SVG kan ikke brukes direkte. Eksporter logoen som PNG og last den opp på nytt.");return;
          }
          setError("");
          changePreparationInput(()=>{setFile(selected);setPreviewRef(undefined);setLargePreview(false);
          setFocusX(0.5);setFocusY(0.5);setZoom(1);setShowAll(false);setUrl("");});}}/></Field>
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
      {needsApproval && <div>
        <p>{kinds[prepared.kind as keyof typeof kinds]}</p>
        {prepared.rendition_set_id && <div className="import-image-previews">
          <figure><img key={previewAttempt} onError={previewFailed} alt="Privat forhåndsvisning · Kvadrat" src={importImagePreview(tenantId,jobId,ordinal,prepared.id,"square",scope)}/><figcaption className="meta">Kvadrat</figcaption></figure>
        </div>}
        {prepared.rendition_set_id && <>
            {prepared.kind==="KEEP" ? <p className="meta">Eksisterende alternativ tekst og kreditering beholdes.</p> :
            <div className="import-v2-fields">
              <Field label="Alternativ tekst"><input value={alt} maxLength={500} disabled={editingLocked} onChange={event=>{setAwaitingConsent(true);setAlt(event.target.value);}}/></Field>
              <Field label="Kreditering"><input value={credit} maxLength={500} disabled={editingLocked} onChange={event=>{setAwaitingConsent(true);setCredit(event.target.value);}}/></Field>
            </div>}
            <label className="import-image-rights"><input type="checkbox" checked={rights} disabled={editingLocked} onChange={event=>{setAwaitingConsent(true);setRights(event.target.checked);}}/>{state.rights_text}</label>
        </>}
        <button type="button" className="primary-button" disabled={blocked||busy||searching||readbackRequired||Boolean(prepared.rendition_set_id&&!rights)} onClick={()=>void approve()}>{pendingApproval?"Kontroller bildevalg med samme operasjon":"Godkjenn bildevalget"}</button>
      </div>}
    </>}
  </div>;
}
