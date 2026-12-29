import {SearchApproval,type SearchVisit} from "./ImportSearchWindow";
import type {SearchConsent} from "../api";
import {lazy, Suspense, useEffect, useRef, useState} from "react";
import {
  ApiError, getImportAnalysisStatus, readBackImportAnalysis, startImportAnalysis,
  type ImportAnalysisStatus, type ImportJobSummary,type ImportV2Candidate,
} from "../api";

const ImportAnalysisResults = lazy(()=>import("./ImportAnalysisResults").then(module=>({default:module.ImportAnalysisResults})));

const statusLabel: Record<ImportAnalysisStatus["status"], string> = {
  WAITING: "Venter på arbeid",
  RUNNING: "Kontrollerer grunnlaget",
  COMPLETED: "Grunnlagskontroll ferdig",
  FAILED: "Grunnlagskontroll feilet",
  STALE: "Grunnlaget er endret. Denne kjøringen er utdatert.",
  ACCESS_REVOKED: "Kjøringen ble stoppet fordi tilgangen ble endret.",
  SOURCE_UNAVAILABLE: "Kjøringen ble stoppet fordi kilden er utilgjengelig.",
};

export function ImportAnalysisPanel({
  searchVisit,tenantId,jobId,revision,canStart,jobName,office,source,inline=false,dashboard=false,candidates=[],recentJobs=[],
  onOpenJob=()=>{},onAnalysisStarted=()=>{},canOpenJobs=true,canEditImages=false,reviewMode=false,
  reviewStarted=false,onOpenReview,onNewJob,onFinal,
}: {
  searchVisit?:SearchVisit; tenantId:number; jobId:number; revision:number; canStart:boolean; jobName?:string; office?:string; source?:string; inline?:boolean;
  dashboard?:boolean; candidates?:ImportV2Candidate[];
  recentJobs?:ImportJobSummary[]; onOpenJob?:(id:number)=>void;
  onAnalysisStarted?:()=>void; canOpenJobs?:boolean; canEditImages?:boolean; reviewMode?:boolean; reviewStarted?:boolean; onOpenReview?:(continuePending:boolean)=>void; onNewJob?:()=>void; onFinal?:()=>void;
}) {
  const [result, setResult] = useState<ImportAnalysisStatus | null>(null);
  const [hasStatus, setHasStatus] = useState(false);
  const [statusError, setStatusError] = useState(false);
  const [commandError, setCommandError] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [consent,setConsent]=useState<SearchConsent>();
  const selected=useRef<SearchConsent>();
  const [unobserved, setUnobserved] = useState(false);
  const [refreshKey,setRefreshKey]=useState(0);
  const mounted=useRef(false);
  useEffect(()=>{mounted.current=true;return ()=>{mounted.current=false;};},[]);
  const commandInFlight = useRef(false);
  const sequence = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      const version = sequence.current;
      let terminal=false;
      try {
        if (!commandInFlight.current) {
          const response = await getImportAnalysisStatus(tenantId, jobId, controller.signal);
          if (!controller.signal.aborted && version === sequence.current) {
            setResult(response.analysis);
            if(response.analysis){
              terminal=dashboard&&["COMPLETED","FAILED","STALE","ACCESS_REVOKED","SOURCE_UNAVAILABLE"].includes(response.analysis.status);
            }
            setHasStatus(true);
            setStatusError(false);
          }
        }
      } catch {
        if (!controller.signal.aborted && version === sequence.current) setStatusError(true);
      } finally {
        if (!controller.signal.aborted&&!terminal) timer = setTimeout(() => void poll(), 2000);
      }
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [tenantId,jobId,dashboard,refreshKey]);

  async function readBack(operation: string) {
    try {
      const response = await readBackImportAnalysis(tenantId, jobId, operation);
      if (response.committed) {
        if(!mounted.current)return;
        if(searchVisit&&response.analysis&&(selected.current?.ordinals.length||selected.current?.model?.ordinals.length))searchVisit.run=response.analysis.id;
        setResult(response.analysis);
        onAnalysisStarted();
        setPending(null);
      } else {
        setUnobserved(true);
        setCommandError("Serveren har ennå ingen kvittering. Prøv oppstarten på nytt med samme operasjon.");
      }
    } catch {
      setCommandError("Utfallet er ukjent. Kontroller om oppstarten ble registrert.");
    }
  }

  async function submit() {
    if (commandInFlight.current) return;
    commandInFlight.current = true;
    sequence.current++;
    setBusy(true);
    setCommandError("");
    try {
      if (pending && !unobserved) {
        await readBack(pending);
      } else {
        const operation = pending ?? crypto.randomUUID();
        setUnobserved(false);
        setPending(operation);
        try {
          if(!pending)selected.current=consent;
          const started=await startImportAnalysis(tenantId,jobId,revision,operation,...(selected.current?[selected.current]:[]));
          if(!mounted.current)return;
          if(searchVisit&&(selected.current?.ordinals.length||selected.current?.model?.ordinals.length))searchVisit.run=started.id;
          setResult(started);onAnalysisStarted();
          setPending(null);
        } catch (error) {
          if (error instanceof ApiError && error.status < 500) {
            setPending(null);
            setCommandError(error.status === 409
              ? "Grunnlaget er endret eller kontrollen er allerede startet. Oppdater utkastet om nødvendig."
              : "Grunnlagskontrollen kunne ikke startes. Kontroller utkast, kilde og tilgang.");
          } else {
            await readBack(operation);
          }
        }
      }
    } finally {
      commandInFlight.current = false;
      sequence.current++;
      setBusy(false);
    }
  }

  const integratedLabels = {...statusLabel,RUNNING:"Behandler",COMPLETED:"Analysen er ferdig",FAILED:"En eller flere analyseoppgaver feilet"};
  const workLabel=dashboard?"analyse":"grunnlagskontroll";
  const currentResult=result?.revision===revision;
  const statusMessage=statusError?"Kunne ikke hente oppdatert status.":result
    ?(dashboard?integratedLabels:statusLabel)[result.status]
    :hasStatus?(dashboard?"Klar til å starte analysen.":"Ingen grunnlagskontroll er startet."):"Henter status …";
  const actions=<>
    {dashboard&&canStart&&hasStatus&&!currentResult&&candidates.some(row=>row.type==="actor")&&
      <SearchApproval tenant={tenantId} job={jobId} revision={revision} disabled={busy||!!pending} onSelect={setConsent}/>}
    {commandError&&<p role="alert" className="form-error">{commandError}</p>}
    {pending?<button type="button" className="ghost-button" disabled={busy||(unobserved&&!canStart)} onClick={()=>void submit()}>
      {unobserved?"Prøv samme oppstart igjen":"Kontroller registrert oppstart"}
    </button>:canStart&&(!dashboard||!currentResult)&&
      <button type="button" className="primary-button" disabled={busy||!hasStatus||statusError||currentResult} onClick={()=>void submit()}>
        Start {workLabel}
      </button>}
  </>;
  if(inline)return <div className="import-analysis-inline">
    {statusError&&<p role="alert" className="form-error">{statusMessage}</p>}
    {!dashboard&&result&&<p role="status">{statusMessage} · {result.completed} av {result.total} kontrollert</p>}
    {!dashboard&&<p className="meta">Bare grunnlagskontroll er tilgjengelig for denne jobben.</p>}
    {dashboard&&currentResult&&canOpenJobs&&<button type="button" className="ghost-button" onClick={onAnalysisStarted}>Vis analyse</button>}
    {actions}
  </div>;

  const terminal=dashboard&&currentResult&&(result.status==="COMPLETED"||result.status==="FAILED");
  const running=dashboard&&currentResult&&(result.status==="WAITING"||result.status==="RUNNING");
  const dashboardTitle=terminal?"Import":"Analyse og fremdrift";
  return <section className={dashboard?"import-analysis-overview":"panel"} aria-label={dashboard?"Analyse":"Grunnlagskontroll"}>
    {dashboard?<header className="import-analysis-title">
      <div>{!terminal&&<p className="import-job-context">{jobName}</p>}<h1>{dashboardTitle}</h1></div>
      {onNewJob&&<button type="button" className="ghost-button" disabled={!canOpenJobs} onClick={onNewJob}>Ny importjobb</button>}
    </header>:<h2>Grunnlagskontroll</h2>}
    {(!terminal||!reviewMode||statusError||result.mode!=="INTEGRATED")&&<div className={dashboard?"panel import-analysis-state":undefined}>
      <div className="import-panel-heading">
        {running&&result.total>0&&<strong className="import-running-percent">{Math.floor(result.completed*100/result.total)} % av analysen er ferdig</strong>}
        <p className={dashboard?"import-analysis-state-label":undefined} role="status">{statusMessage}</p>
        {(running||terminal)&&<span className="meta">{result.completed} av {result.total} oppgaver ferdig</span>}
      </div>
      {running&&result.total>0&&<progress aria-label="Analyseoppgaver ferdig" value={result.completed} max={result.total}/>}
      {!terminal&&<p className="meta">{dashboard?"Analysen klargjør kandidater til gjennomgang. Profilene i CRM oppdateres først ved fullføring."
        :"Kontrollerer det lagrede analysegrunnlaget. Bare grunnlagskontroll er tilgjengelig for denne jobben."}</p>}
      {result&&!statusError&&result.mode!=="INTEGRATED"&&
       <p>{result.completed} av {result.total} kontrollert · {result.waiting} venter · {result.running} pågår · {result.failed} feilet · {result.stopped} stoppet</p>}
      {actions}
    </div>}
    {result&&!statusError&&result.mode==="INTEGRATED"&&currentResult&&dashboard&&result.candidate_groups&&
      <Suspense fallback={<p role="status">Henter analysedashboardet …</p>}>
        <ImportAnalysisResults tenantId={tenantId} jobId={jobId} revision={revision} status={result} candidates={candidates} office={office} source={source} jobName={jobName}
         recentJobs={recentJobs} onOpenJob={onOpenJob} refreshKey={refreshKey} onRefresh={()=>setRefreshKey(value=>value+1)}
         canOpenJobs={canOpenJobs} canEditImages={canEditImages} reviewMode={reviewMode} reviewStarted={reviewStarted}
         onOpenReview={onOpenReview} onFinal={onFinal}/>
      </Suspense>}
  </section>;
}
