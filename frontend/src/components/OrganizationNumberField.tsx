import { useLayoutEffect, useRef, useState } from "react";
import { ApiError, lookupOrganizationRegistry, type RegistryCandidate } from "../api";
import { Field } from "./Field";

const labels = {
  org_number: "Org.nr", name: "Navn", municipalities: "Kommune(r)", website_url: "Nettside",
};
type RegistryField = keyof typeof labels;
type Draft = { name: string; org_number: string | null; municipalities: string; website_url: string | null };

function unitText(candidate: RegistryCandidate) {
  const status = candidate.status === "BANKRUPT" ? "Konkurs" : candidate.status === "CLOSING" ? "Under avvikling" : "";
  return [candidate.unit_type, candidate.legal_form, status].filter(Boolean).join(" · ");
}

function messageFor(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403 || error.status === 401) return "Du har ikke tilgang til registeroppslag i dette kontoret.";
    if (error.data && typeof error.data === "object" && "detail" in error.data &&
        typeof error.data.detail === "string") return error.data.detail;
  }
  return "Kunne ikke kontakte BRREG. Prøv igjen senere.";
}

export function OrganizationNumberField({ tenantId, draft, change, error, managedId, placeEnabled }: {
  tenantId: number;
  managedId?: number | null;
  placeEnabled?: boolean;
  draft: Draft;
  change: (values: Partial<Draft>) => void;
  error?: string;
}) {
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [candidates, setCandidates] = useState<RegistryCandidate[]>([]);
  const [selected, setSelected] = useState<RegistryCandidate | null>(null);
  const [fields, setFields] = useState<RegistryField[]>([]);
  const active = useRef<AbortController | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const byNumber = Boolean(draft.org_number?.trim());

  function clear() {
    active.current?.abort();
    active.current = null;
    setCandidates([]);
    setSelected(null);
    setFields([]);
    setLoading(false);
    setFeedback("");
  }

  // A late response or an old checkbox selection must never take precedence over typing.
  useLayoutEffect(() => {
    clear();
    return () => active.current?.abort();
  }, [tenantId, managedId, draft.name, draft.org_number, draft.municipalities, draft.website_url]);

  async function lookup() {
    if (active.current) return;
    clear();
    if (!byNumber && !draft.name.trim()) {
      setFeedback("Fyll ut navn eller organisasjonsnummer før du henter fra BRREG.");
      return;
    }
    const controller = new AbortController();
    active.current = controller;
    setLoading(true);
    try {
      const query = byNumber ? { org_number: draft.org_number!.trim() } : { name: draft.name.trim() };
      const result = await lookupOrganizationRegistry(tenantId, query, controller.signal, managedId);
      if (controller.signal.aborted) return;
      if (!result.candidates.length) setFeedback("Ingen treff i Enhetsregisteret. Kontroller navn eller organisasjonsnummer.");
      else if (byNumber) setSelected(result.candidates[0]);
      else setCandidates(result.candidates);
    } catch (err) {
      if (!controller.signal.aborted) setFeedback(messageFor(err));
    } finally {
      if (active.current === controller) { active.current = null; setLoading(false); }
    }
  }

  const differences = (Object.keys(labels) as RegistryField[]).filter(key => selected?.[key] && selected[key] !== draft[key]);
  return <div className="registry-field">
    <Field label="Org.nr" name="org_number" error={error}
      labelAction={<button type="button" ref={button} className="table-link registry-lookup" disabled={loading}
        onClick={lookup}>{loading ? "Henter …" : "Hent fra BRREG"}</button>}>
      <input value={draft.org_number ?? ""} onChange={e => change({ org_number: e.target.value })} inputMode="numeric" />
    </Field>
    {feedback && <p role="alert" className="field-error">{feedback}</p>}
    {(selected || candidates.length > 0) && <section className="registry-results" aria-label="Enhetsregisteret">
      {candidates.length > 0 && <fieldset>
        <legend>Velg treff fra Enhetsregisteret</legend>
        {candidates.map(candidate => <label key={candidate.org_number}>
          <input type="radio" name="registry-unit" checked={candidate === selected}
            onChange={() => { setSelected(candidate); setFields([]); }} />
          <span>{candidate.name}<small>{[candidate.org_number, unitText(candidate), candidate.municipalities].filter(Boolean).join(" · ")}</small></span>
        </label>)}
      </fieldset>}
      {selected && <>
        {byNumber && <strong>{selected.name} · {unitText(selected)}</strong>}
        {differences.length === 0 ? <p role="status">Opplysningene samsvarer med skjemaet.</p> :
          <fieldset><legend>Velg endringer i skjemaet</legend>
            {differences.map(key => <label key={key}>
              <input type="checkbox" disabled={key==="municipalities" && managedId!==undefined && !placeEnabled} checked={fields.includes(key)}
                onChange={e => setFields(e.target.checked ? [...fields, key] : fields.filter(k => k !== key))} />
              <span>{labels[key]}<small>{draft[key] || "Tomt felt"} → <strong>{selected[key]}</strong></small>
                {key==="municipalities" && managedId!==undefined && <small>{placeEnabled
                  ? "Bruk som søk i Steder. Velg riktig sted før du lagrer stedskoblingen."
                  : "Kommunen må velges i Steder når stedstilgangen er aktiv."}</small>}
              </span>
            </label>)}
          </fieldset>}
      </>}
      <div className="actions">
        {selected && differences.length > 0 && <button type="button" className="ghost-button" disabled={!fields.length}
          onClick={() => {
            change(Object.fromEntries(fields.map(key => [key, selected[key]])));
            clear();
            button.current?.focus();
          }}>Bruk valgte felt</button>}
        <button type="button" className="table-link" onClick={() => { clear(); button.current?.focus(); }}>Lukk</button>
      </div>
    </section>}
  </div>;
}
