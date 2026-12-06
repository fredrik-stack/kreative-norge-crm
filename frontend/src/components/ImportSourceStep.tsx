import {type FormEvent, useId} from "react";
import {importV2Download, type ImportV2Context, type ImportV2Settings, type ImportV2State} from "../api";
import {EditorIcon} from "./EditorIcon";
import {Field} from "./Field";

export const importEnrichment: Record<string, string> = {
  NONE: "Ingen ekstern berikelse",
  TARGETED: "Målrettet ekstern berikelse",
  EXTENDED: "Utvidet beriket søk",
};

const sourceChoices = [
  {id:"PACKAGE", title:"Kreative Norge-importpakke", description:"Én XLSX med AKTØRER, PERSONER, KOBLINGER og STEDER.", next:"Ferdig mappet · pakkekontroll", icon:"admin"},
  {id:"CUSTOM", title:"Egen CSV eller XLSX", description:"Bruk en fil med dine egne kolonnenavn.", next:"Veiledet mapping", icon:"import"},
  {id:"CHECKIN", title:"Checkin-Excel", description:"Bruk en XLSX-eksport fra Checkin.", next:"Mapping for Checkin", icon:"people"},
] as const;
export type ImportSourceBranch = typeof sourceChoices[number]["id"];
export type ImportFileFormat = "CSV" | "XLSX";
export type ImportInputName = "name" | "office" | "reviewer" | "file";
export type ImportInputErrors = Partial<Record<ImportInputName, string>>;

export function ImportSourceStep({
  tenantId, tenantName, context, state, choices, office, branch, format, file, disabled, status, errors, error,
  onName, onOffice, onReviewer, onPhone, onEnrichment, onBranch, onFormat, onFile, onSubmit,
}: {
  tenantId: number;
  tenantName: string;
  context: ImportV2Context;
  state: ImportV2State | null;
  choices: ImportV2Settings;
  office: number;
  branch: ImportSourceBranch;
  format: ImportFileFormat;
  file: File | null;
  disabled: boolean;
  status: string;
  errors: ImportInputErrors;
  error: string | null;
  onName: (name: string, save?: boolean) => void;
  onOffice: (id: number) => void;
  onReviewer: (id: number) => void;
  onPhone: (region: string) => void;
  onEnrichment: (level: string) => void;
  onBranch: (branch: ImportSourceBranch) => void;
  onFormat: (format: ImportFileFormat) => void;
  onFile: (file: File) => void;
  onSubmit: () => void;
}) {
  const hintId = useId();
  const errorMessages = Object.values(errors).filter(Boolean);
  const packageSource = (state?.payload.branch ?? branch) === "PACKAGE";
  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }

  return <>
    {!state && <section className="panel import-source-panel" aria-labelledby="import-source-title">
      <fieldset disabled={disabled}>
        <legend id="import-source-title">Velg importvei</legend>
        <div className="import-source-options">
          {sourceChoices.map(source => <label key={source.id} className="import-source-option">
            <input type="radio" name="import-source" value={source.id} checked={branch === source.id}
              aria-label={source.title} onChange={() => onBranch(source.id)}/>
            <EditorIcon name={source.icon}/>
            <strong>{source.title}</strong>
            <span>{source.description}</span>
            <small>{source.next}</small>
          </label>)}
        </div>
      </fieldset>
      {branch === "PACKAGE" && <div className="actions import-source-downloads">
        <a href={importV2Download(tenantId,"template")}>Last ned standardmal</a>
        <a href={importV2Download(tenantId,"prompt")}>Last ned KI-prompt</a>
      </div>}
    </section>}
    <form className="panel import-job-form" onSubmit={submit} noValidate>
      <h2>Jobb og fil</h2>
      <div className="import-v2-fields">
        <div className="import-job-name">
          <Field label="Jobbnavn" required error={errors.name}>
            <input id="import-job-name" value={choices.name} disabled={disabled}
              onChange={event => onName(event.target.value)} onBlur={() => state && onName(choices.name, true)}/>
          </Field>
        </div>
        <Field label="Musikkontor" required error={errors.office}>
          <select id="import-job-office" value={office || ""} aria-describedby={hintId}
            disabled={disabled || Boolean(state)} onChange={event => onOffice(Number(event.target.value))}>
            <option value="">Velg musikkontor</option>
            <option value={tenantId}>{tenantName}</option>
          </select>
          <span className="meta" id={hintId}>Kontoret gjelder hele jobben. Tilknytning skjer først ved fullføring. Eksisterende profiler beholder opplysninger og bilde.</span>
        </Field>
        <Field label="Ansvarlig reviewer" required error={errors.reviewer}>
          <select id="import-job-reviewer" value={choices.reviewer_id || ""} disabled={disabled}
            onChange={event => onReviewer(Number(event.target.value))}>
            <option value="">Velg reviewer</option>
            {context.reviewers?.map(user => <option key={user.id} value={user.id}>{user.name}</option>)}
          </select>
        </Field>
        <Field label="Telefonland">
          <select value={choices.phone_country} disabled={disabled} onChange={event => onPhone(event.target.value)}>
            <option value="">Ikke avklart</option>
            {context.countries?.map(country => <option key={country}>{country}</option>)}
          </select>
          <span className="meta">For numre uten landskode. Kan avklares senere.</span>
        </Field>
        <Field label="Profilberikelse">
          <select value={choices.enrichment} disabled={disabled} onChange={event => onEnrichment(event.target.value)}>
            {Object.entries(importEnrichment).map(([value,label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <span className="meta">Kan justeres i Jobbregler. Bildesøk følger behovet for bilde.</span>
        </Field>
      </div>
      {state ? <p>Kildesnapshot v{state.source_version} · {state.source_format}</p> :
        <div className="import-file-area">
          <div className="import-file-picker">
            <Field label="Importfil" required error={errors.file}>
              <input id="import-job-file" type="file" accept={branch === "CUSTOM" ? ".csv,.xlsx" : ".xlsx"}
                aria-describedby="import-file-hint" disabled={disabled} onChange={event => {
                  const picked = event.target.files?.[0];
                  if (picked) onFile(picked);
                }}/>
              <span id="import-file-hint" className="meta">{branch === "CUSTOM" ? "CSV eller XLSX" : "XLSX"} · opptil 20 MB. Velg på nytt for å bytte fil.</span>
            </Field>
            {file && <p className="import-file-name" aria-live="polite">{file.name}</p>}
          </div>
          {branch === "CUSTOM" && <Field label="Filformat">
            <select value={format} disabled={disabled} onChange={event => onFormat(event.target.value as ImportFileFormat)}>
              <option>CSV</option>
              <option>XLSX</option>
            </select>
          </Field>}
        </div>}
      <div className="import-step-actions">
        <div>
          <p role="status" className="save-status">{status}</p>
          {errorMessages.length > 0 && <p className="form-error" role="alert">{errorMessages.join(". ")}.</p>}
          {error && <p className="form-error" role="alert">{error}</p>}
        </div>
        <button className="primary-button" type="submit" disabled={disabled}>
          {state ? (packageSource ? "Fortsett til pakkekontroll" : "Fortsett til mapping")
            : (packageSource ? "Lagre og kontroller pakken" : "Lagre og gå til mapping")}
        </button>
      </div>
    </form>
  </>;
}
