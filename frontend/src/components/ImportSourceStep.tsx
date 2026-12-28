import {type FormEvent, useId, useRef} from "react";
import {importV2Download, type ImportV2Context, type ImportV2Settings, type ImportV2State} from "../api";
import {ImportTip} from "./ImportTip";
import {ImportCountry} from "./ImportCountry";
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
  onFile: (files: FileList) => void;
  onSubmit: () => void;
}) {
  const guide=useRef<HTMLDialogElement>(null);
  const opener=useRef<HTMLButtonElement>(null);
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
      {selected === "PACKAGE" && <div className="actions import-source-downloads">
        <a href={importV2Download(tenantId,"prompt")}>↓ Last ned KI-prompt</a>
        <button className="ghost-button" type="button" ref={opener} onClick={()=>guide.current?.showModal()}>Slik bruker du importpakken</button>
        <dialog ref={guide} aria-labelledby="import-guide-title" className="confirm-modal import-cancel-dialog import-guide"
          onClose={()=>opener.current?.focus()}>
          <h2 id="import-guide-title">Slik bruker du importpakken</h2>
          <ol>
            <li>Last ned KI-prompten og lag en kopi av listen. Ta bort opplysninger du ikke kan dele med KI-tjenesten.</li>
            <li>Åpne ChatGPT eller Claude med filstøtte. Legg ved prompten og listen. Be om å få laget importpakken.</li>
            <li>Kontroller personer, koblinger, steder og forslag til Musikkontor. Avklar usikre treff før du går videre.</li>
            <li>Last ned Excel-filen fra samtalen. Behold de fire arkene og kolonnenavnene.</li>
            <li>Velg riktig Musikkontor for jobben, gi jobben et navn og last opp filen her. Kontroller innholdet før du fullfører.</li>
          </ol>
          <ImportTip>En importjobb gjelder ett Musikkontor. Stedsforslagene hjelper deg å sortere. Du bestemmer hvilke oppføringer som skal bli med.</ImportTip>
          <div className="actions">
            <a href={importV2Download(tenantId,"template")}>Last ned tom mal</a>
            <button className="ghost-button" type="button" onClick={()=>guide.current?.close()}>Lukk</button>
          </div>
        </dialog>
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
        <ImportCountry context={context} label="Land for nasjonale telefonnumre" value={choices.phone_country}
          disabled={disabled} onChange={onPhone}/>
        <Field label="Foreløpig berikelsesnivå">
          <select value={choices.enrichment} disabled={disabled} onChange={event => onEnrichment(event.target.value)}>
            {Object.entries(importEnrichment).map(([value,label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <span className="meta">Du kan justere valget i Jobbregler.</span>
        </Field>
      </div>

      {state ? <p className="meta">Lagret kilde · {state.source_format==="GOOGLE_SHEET"?"Kopi fra Google Sheets":state.source_format} · versjon {state.source_version}</p> :
        !sheets&&<div className="import-file-area"
          onDragOver={event=>{event.preventDefault();event.dataTransfer.dropEffect=disabled?"none":"copy";}}
          onDrop={event=>{
            event.preventDefault();
            if(disabled)return;
            const input=document.getElementById("import-job-file") as HTMLInputElement|null;
            if(input)input.value="";
            onFile(event.dataTransfer.files);
          }}>
          <div className="import-file-picker">
            <Field label="Importfil" required error={errors.file}>
              <div className="import-file-trigger">
                <span aria-hidden="true">{file ? "Bytt fil" : "Velg fil"}</span>
                <input id="import-job-file" type="file" accept={branch === "CUSTOM" ? ".csv,.xlsx" : ".xlsx"}
                aria-describedby="import-file-hint" disabled={disabled} onChange={event => {
                  if(event.target.files?.length)onFile(event.target.files);
                }}/>
              </div>
              <span id="import-file-hint" className="meta">Dra og slipp her eller velg fil · {branch === "CUSTOM" ? "CSV eller XLSX" : "XLSX"} · opptil 20 MB.</span>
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
        {!sheets &&
        <button className="primary-button" type="submit" disabled={disabled}>
          {state ? (packageSource ? "Fortsett til pakkekontroll" : "Fortsett til mapping")
            : (packageSource ? "Lagre og kontroller pakken" : "Lagre og gå til mapping")}
        </button>}
      </div>
    </form>
  </>;
}
