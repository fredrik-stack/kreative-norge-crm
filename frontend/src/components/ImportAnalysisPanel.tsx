import { useEffect, useRef, useState } from "react";
import {
  ApiError, getImportAnalysisStatus, readBackImportAnalysis, startImportAnalysis,
  type ImportAnalysisStatus,
} from "../api";

const statusLabel: Record<ImportAnalysisStatus["status"], string> = {
  WAITING: "Venter på arbeid",
  RUNNING: "Kontrollerer grunnlaget",
  COMPLETED: "Grunnlagskontroll ferdig",
  FAILED: "Grunnlagskontroll feilet",
  STALE: "Grunnlaget er endret. Denne kjøringen er utdatert.",
  ACCESS_REVOKED: "Kjøringen ble stoppet fordi tilgangen ble endret.",
  SOURCE_UNAVAILABLE: "Kjøringen ble stoppet fordi kilden er utilgjengelig.",
};

export function ImportAnalysisPanel({ tenantId, jobId, revision, canStart }: {
  tenantId: number;
  jobId: number;
  revision: number;
  canStart: boolean;
}) {
  const [result, setResult] = useState<ImportAnalysisStatus | null>(null);
  const [hasStatus, setHasStatus] = useState(false);
  const [statusError, setStatusError] = useState(false);
  const [commandError, setCommandError] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [unobserved, setUnobserved] = useState(false);
  const commandInFlight = useRef(false);
  const sequence = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      const version = sequence.current;
      try {
        if (!commandInFlight.current) {
          const response = await getImportAnalysisStatus(tenantId, jobId, controller.signal);
          if (!controller.signal.aborted && version === sequence.current) {
            setResult(response.analysis);
            setHasStatus(true);
            setStatusError(false);
          }
        }
      } catch {
        if (!controller.signal.aborted && version === sequence.current) setStatusError(true);
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(() => void poll(), 2000);
      }
    }
    void poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [tenantId, jobId]);

  async function readBack(operation: string) {
    try {
      const response = await readBackImportAnalysis(tenantId, jobId, operation);
      if (response.committed) {
        setResult(response.analysis);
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
          setResult(await startImportAnalysis(tenantId, jobId, revision, operation));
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

  return (
    <div className="panel" aria-label="Grunnlagskontroll">
      <h2>Grunnlagskontroll</h2>
      <p className="meta">Kontrollerer det lagrede analysegrunnlaget. Matching, berikelse og bildeforslag kommer i senere etapper.</p>
      <p role="status">
        {statusError ? "Kunne ikke hente oppdatert status." : result ? statusLabel[result.status]
          : hasStatus ? "Ingen grunnlagskontroll er startet." : "Henter status …"}
      </p>
      {result && !statusError && (
        <p>{result.completed} av {result.total} kontrollert · {result.waiting} venter · {result.running} pågår · {result.failed} feilet · {result.stopped} stoppet</p>
      )}
      {commandError && <p role="alert" className="form-error">{commandError}</p>}
      {pending ? (
        <button className="ghost-button" disabled={busy || (unobserved && !canStart)} onClick={() => void submit()}>
          {unobserved ? "Prøv samme oppstart igjen" : "Kontroller registrert oppstart"}
        </button>
      ) : canStart && (
        <button className="primary-button" disabled={busy || !hasStatus || statusError || result?.revision === revision} onClick={() => void submit()}>
          Start grunnlagskontroll
        </button>
      )}
    </div>
  );
}
