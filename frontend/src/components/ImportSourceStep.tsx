import {type FormEvent, useId} from "react";
import {importV2Download, type ImportV2Context, type ImportV2Settings, type ImportV2State} from "../api";
import {ImportTip} from "./ImportTip";
import {Field} from "./Field";

export const importEnrichment: Record<string, string> = {
  NONE: "Ingen ekstern berikelse",
  TARGETED: "Målrettet ekstern berikelse",
  EXTENDED: "Utvidet beriket søk",
};

const sourceChoices = [
  {id:"PACKAGE", title:"Kreative Norge-importpakke", description:"Én XLSX med AKTØRER, PERSONER, KOBLINGER og STEDER.", next:"Ferdig mappet", icon:"▦"},
  {id:"CUSTOM", title:"Egen CSV eller XLSX", description:"Bruk egne kolonnenavn. Du får forslag til hvordan de kan brukes.", next:"Veiledet mapping", icon:"▤"},
  {id:"SHEETS", title:"Google Sheets", description:"Velg regneark og faner som skal brukes i denne importjobben.", next:"Import av en kopi", icon:"G"},
] as const;
export type ImportSourceBranch = "PACKAGE" | "CUSTOM" | "CHECKIN";
export type ImportFileFormat = "CSV" | "XLSX";
export type ImportInputName = "name" | "office" | "reviewer" | "file";
export type ImportInputErrors = Partial<Record<ImportInputName, string>>;

export function ImportSourceStep({
  tenantId, tenantName, context, state, choices, office, branch, format, file, disabled, status, errors, error,
  sheets, onSheets, onName, onOffice, onReviewer, onPhone, onEnrichment, onBranch, onFormat, onFile, onSubmit,
}: {
  sheets: boolean;
  onSheets: (selected:boolean)=>void;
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
  const selected = sheets ? "SHEETS" : branch === "CHECKIN" ? "CUSTOM" : branch;
  const packageSource = (state?.payload.branch ?? branch) === "PACKAGE";
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!sheets) onSubmit();
  }

  return <>
    {!state && <section className="panel import-source-panel" aria-labelledby="import-source-title">
      <fieldset disabled={disabled}>
        <legend id="import-source-title">Velg importvei</legend>
        <div className="import-source-options">
          {sourceChoices.map(source => <label key={source.id} className="import-source-option">
            <input type="radio" name="import-source" value={source.id} checked={selected === source.id}
              aria-label={source.title} onChange={() => {onSheets(source.id === "SHEETS"); if(source.id !== "SHEETS") onBranch(source.id);}}/>
            <span className="import-source-icon" aria-hidden="true">{source.icon}</span>
            <strong>{source.title}</strong>
            <span>{source.description}</span>
            <small>{source.next}</small>
          </label>)}
        </div>
      </fieldset>
      {selected === "CUSTOM" && <label className="import-checkin-choice">
        <input type="checkbox" checked={branch === "CHECKIN"} disabled={disabled}
          onChange={event=>onBranch(event.target.checked?"CHECKIN":"CUSTOM")}/>
        Checkin-Excel <span className="meta">XLSX-eksport fra Checkin</span>
      </label>}
      {selected === "PACKAGE" && <div className="actions import-source-downloads">
        <a href={importV2Download(tenantId,"prompt")}>↓ Last ned KI-prompt</a>
        <a href={importV2Download(tenantId,"template")}>Last ned standardmal</a>
      </div>}
    </section>}
    <form className="panel import-job-form" onSubmit={submit} noValidate>
      <h2>{sheets?"Jobb og tilkobling":"Jobb og fil"}</h2>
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
          <span className="meta" id={hintId}>{office ? `Ved fullføring knyttes profilene til ${tenantName}. Tilknytningen bevarer opplysninger og bilde.` : "Velg musikkontor for hele importjobben."}</span>
        </Field>
        <Field label="Ansvarlig reviewer" required error={errors.reviewer}>
          <select id="import-job-reviewer" value={choices.reviewer_id || ""} disabled={disabled}
            onChange={event => onReviewer(Number(event.target.value))}>
            <option value="">Velg reviewer</option>
            {context.reviewers?.map(user => <option key={user.id} value={user.id}>{user.name}</option>)}
          </select>
        </Field>
        <Field label="Land for nasjonale telefonnumre">
          <select value={choices.phone_country} disabled={disabled} onChange={event => onPhone(event.target.value)}>
            <option value="">Ingen standardland</option>
            {context.countries?.map(country => <option key={country}>{country}</option>)}
          </select>
          <span className="meta">For numre uten landskode. Kan avklares senere.</span>
        </Field>
        <Field label="Foreløpig berikelsesnivå">
          <select value={choices.enrichment} disabled={disabled} onChange={event => onEnrichment(event.target.value)}>
            {Object.entries(importEnrichment).map(([value,label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <span className="meta">Du kan justere valget i Jobbregler.</span>
        </Field>
      </div>
      {sheets && <ImportTip>Du henter en kopi av de valgte fanene. Regnearket endres ikke.</ImportTip>}
      {state ? <p className="meta">Lagret kilde · {state.source_format} · versjon {state.source_version}</p> :
        <div className="import-file-area" hidden={sheets}>
          <div className="import-file-picker">
            <Field label="Importfil" required error={errors.file}>
              <div className="import-file-trigger">
                <span aria-hidden="true">{file ? "Bytt fil" : "Velg fil"}</span>
                <input id="import-job-file" type="file" accept={branch === "CUSTOM" ? ".csv,.xlsx" : ".xlsx"}
                aria-describedby="import-file-hint" disabled={disabled} onChange={event => {
                  const picked = event.target.files?.[0];
                  if (picked) onFile(picked);
                }}/>
              </div>
              <span id="import-file-hint" className="meta">{branch === "CUSTOM" ? "CSV eller XLSX" : "XLSX"} · opptil 20 MB.  </span>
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
        {sheets ? <p role="status">Google Sheets er ikke tilgjengelig her. Du kan laste opp en eksportert XLSX-fil.</p> :
        <button className="primary-button" type="submit" disabled={disabled}>
          {state ? (packageSource ? "Fortsett til pakkekontroll" : "Fortsett til mapping")
            : (packageSource ? "Lagre og kontroller pakken" : "Lagre og gå til mapping")}
        </button>}
      </div>
    </form>
  </>;
}
