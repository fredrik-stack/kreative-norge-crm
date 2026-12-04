import {lazy, Suspense, useEffect, useRef, useState} from "react";
import {
  ApiError, getImportAnalysisStatus, readBackImportAnalysis, startImportAnalysis,
  type ImportAnalysisStatus, type ImportV2Candidate,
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

export function ImportAnalysisPanel({tenantId,jobId,revision,canStart,dashboard=false,candidates=[],recentJobs=[],onOpenJob=()=>{},onAnalysisStarted=()=>{},onStatus=()=>{},canOpenJobs=true,canEditImages=false}: {
  tenantId:number; jobId:number; revision:number; canStart:boolean; dashboard?:boolean; candidates?:ImportV2Candidate[];
  recentJobs?:{id:number;name:string;revision:number;status:string}[]; onOpenJob?:(id:number)=>void;
  onAnalysisStarted?:()=>void; onStatus?:(status:string)=>void; canOpenJobs?:boolean; canEditImages?:boolean;
}) {
  const [result, setResult] = useState<ImportAnalysisStatus | null>(null);
  const [hasStatus, setHasStatus] = useState(false);
  const [statusError, setStatusError] = useState(false);
  const [commandError, setCommandError] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [unobserved, setUnobserved] = useState(false);
  const [refreshKey,setRefreshKey]=useState(0);
  const commandInFlight = useRef(false);
  const sequence = useRef(0);
  const reportStatus=useRef(onStatus);reportStatus.current=onStatus;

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
              reportStatus.current(response.analysis.status);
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
        setResult(response.analysis);
        if(response.analysis)reportStatus.current(response.analysis.status);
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
          const started=await startImportAnalysis(tenantId,jobId,revision,operation);
          setResult(started);reportStatus.current(started.status);onAnalysisStarted();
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
  return (
    <div className="panel" aria-label={dashboard?"Analyse":"Grunnlagskontroll"}>
      <h2>{dashboard?"Analyse":"Grunnlagskontroll"}</h2>
      <p className="meta">{dashboard?"Analysen oppdaterer ikke aktør- eller personprofilene. Importjobben og valgene dine lagres underveis.":"Kontrollerer det lagrede analysegrunnlaget. Matching, berikelse og bildeforslag kommer i senere etapper."}</p>
      <p role="status">
        {statusError ? "Kunne ikke hente oppdatert status." : result ? (dashboard?integratedLabels:statusLabel)[result.status]
          : hasStatus ? dashboard?"Analysen kan startes når kilde og jobbregler er lagret.":"Ingen grunnlagskontroll er startet." : "Henter status …"}
      </p>
      {result && !statusError && result.mode==="INTEGRATED"&&result.revision===revision&&dashboard&&result.candidate_groups&&
        <Suspense fallback={<p role="status">Henter analysedashboardet …</p>}><ImportAnalysisResults tenantId={tenantId} jobId={jobId} revision={revision}
          status={result} candidates={candidates} recentJobs={recentJobs} onOpenJob={onOpenJob} refreshKey={refreshKey}
          onRefresh={()=>setRefreshKey(value=>value+1)} canOpenJobs={canOpenJobs} canEditImages={canEditImages}/></Suspense>}
      {result && !statusError && result.mode!=="INTEGRATED" &&
        <p>{result.completed} av {result.total} kontrollert · {result.waiting} venter · {result.running} pågår · {result.failed} feilet · {result.stopped} stoppet</p>}
      {commandError && <p role="alert" className="form-error">{commandError}</p>}
      {pending ? (
        <button type="button" className="ghost-button" disabled={busy || (unobserved && !canStart)} onClick={() => void submit()}>
          {unobserved ? "Prøv samme oppstart igjen" : "Kontroller registrert oppstart"}
        </button>
      ) : canStart && (!dashboard||result?.revision!==revision) && (
        <button type="button" className="primary-button" disabled={busy || !hasStatus || statusError || result?.revision === revision} onClick={() => void submit()}>
          Start {workLabel}
        </button>
      )}
    </div>
  );
}
