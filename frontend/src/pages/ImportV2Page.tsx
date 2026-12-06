import {useCallback,useEffect,useRef,useState} from "react";
import {useSearchParams} from "react-router-dom";
import {ImportReviewWorkspace,emptyReviewPosition,type ImportReviewPosition} from "../components/ImportReviewWorkspace";
import {
  ImportSourceStep, importEnrichment as enrichment,
  type ImportFileFormat, type ImportInputErrors, type ImportInputName, type ImportSourceBranch,
} from "../components/ImportSourceStep";
import "./ImportV2Page.css";
import {ImportMappingStep} from "../components/ImportMappingStep";
import {ImportAnalysisPanel} from "../components/ImportAnalysisPanel";
import {Field} from "../components/Field";
import {useEditor} from "../context/EditorContext";
import type {ManagedForm} from "./ManagedProfilesPage";
import {ApiError,importJobStatusLabel,getImportV2Context,listImportV2Jobs,readImportV2,importV2Source,createImportV2,saveImportV2,readBackImportV2,readBackImportV2Create,type ImportV2Context,type ImportV2Mapping,type ImportV2Selection,type ImportV2Settings,type ImportV2Source,type ImportV2State} from "../api";

type SaveStatus="idle"|"saving"|"saved"|"failed"|"unknown"|"stale";
const statusText:Record<SaveStatus,string>={idle:"Ikke lagret",saving:"Lagrer …",saved:"Lagret",failed:"Kunne ikke lagre",unknown:"Lagringsutfallet er ukjent – kontroller før du fortsetter.",stale:"Utkastet er endret i en annen fane. Hent siste lagrede utkast."};
const types:Record<string,string>={actor:"Aktører",person:"Personer",link:"Koblinger",place:"Steder"};
const fieldNames:Record<string,string>={category:"Hovedkategori",subcategory:"Underkategori",editorial_tags:"Redaksjonelle tags",internal_tags:"Interne tags",phone_country:"Telefonland",enrichment:"Berikelsesnivå",place_mode:"Stedsavklaring"};
const filterNames:Record<string,string>={MISSING_CATEGORY:"Mangler hovedkategori",MISSING_SUBCATEGORY:"Mangler relevant underkategori",PHONE_COUNTRY:"Telefon uten avklart land"};
const scopes = [
 {id:"ALL",label:"Hele importjobben",description:"Alle datatyper i importen."},
 {id:"TYPE",label:"Én datatype",description:"Aktører, personer, koblinger eller steder."},
 {id:"FILTERED",label:"Filtrerte kandidater",description:"Aktører eller personer valgt etter kildeverdier."},
 {id:"MANUAL",label:"Manuelt utvalg",description:"Velg oppføringene selv."},
];
function ruleValueLabel(field:string,value:unknown,context:ImportV2Context){
 if(Array.isArray(value))return value.join(", ");
 const label=String(value);
 if(field==="category")return context.contract?.categories[label]??label;
 if(field==="enrichment")return enrichment[label]??label;
 if(field==="place_mode")return label==="GROUP_EQUAL"?"Samle like stedsverdier":"Avklar hver stedsopplysning";
 return label;
}
const errorText=(error:unknown)=>error instanceof ApiError&&error.data&&typeof error.data==="object"&&"code"in error.data?String(error.data.code):"Kontroller forbindelsen og prøv å hente lagret status.";

const initialSettings: ImportV2Settings = {name:"",reviewer_id:0,phone_country:"",enrichment:"NONE"};
const createMessages: Record<string, [ImportInputName, string]> = {
 JOB_NAME_REQUIRED:["name","Gi importjobben et navn"],
 EXPLICIT_JOB_TENANT_REQUIRED:["office","Velg musikkontor"],
 EXPLICIT_REVIEWER_REQUIRED:["reviewer","Velg ansvarlig reviewer"],
 REVIEWER_ACCESS_DENIED:["reviewer","Velg en reviewer med tilgang til jobben"],
 IMPORT_FILE_SIZE:["file","Velg en fil med innhold på opptil 20 MB"],
 INVALID_CSV:["file","Filen kunne ikke leses som CSV. Velg en gyldig CSV-fil"],
 INVALID_XLSX:["file","Filen kunne ikke leses som XLSX. Velg en gyldig Excel-fil"],
 INVALID_XLSX_XML:["file","Filen kunne ikke leses som XLSX. Velg en gyldig Excel-fil"],
 UNSAFE_XLSX_ARCHIVE:["file","Velg en XLSX-fil uten makroer, eksterne lenker eller passord"],
 SOURCE_HEADERS_REQUIRED_UNIQUE:["file","Gi hver kildekolonne en unik overskrift"],
 KN_IMPORT_VERSION_AND_FOUR_SHEETS_REQUIRED:["file","Bruk den gjeldende standardpakken med fire ark, eller velg Egen CSV eller XLSX"],
 AMBIGUOUS_PACKAGE_VERSION:["file","Filen har motstridende pakkeversjoner. Bruk den gjeldende standardmalen"],
};
const fieldIds: Record<ImportInputName,string> = {
 name:"import-job-name",office:"import-job-office",reviewer:"import-job-reviewer",file:"import-job-file",
};
function detectFormat(file: File | null): ImportFileFormat | null {
 if (/\.xlsx$/i.test(file?.name??"")) return "XLSX";
 if (/\.csv$/i.test(file?.name??"")) return "CSV";
 return null;
}
function focusInput(field: ImportInputName) {
 requestAnimationFrame(()=>document.getElementById(fieldIds[field])?.focus());
}

export function ImportV2Page({tenantId,userId,register}:{tenantId:number;userId:number|null;register:(form:ManagedForm|null)=>void}){
 const editor=useEditor();const [params,setParams]=useSearchParams();const jobId=Number(params.get("job"))||null;
 const routeStep=useRef(params.get("step"));routeStep.current=params.get("step");
 const [context,setContext]=useState<ImportV2Context|null>(null);const [state,setState]=useState<ImportV2State|null>(null);const stateRef=useRef(state);stateRef.current=state;
 const [source,setSource]=useState<ImportV2Source|null>(null);const [jobs,setJobs]=useState<{id:number;name:string;revision:number;status:string}[]>([]);
 const [choices,setChoices]=useState<ImportV2Settings>(initialSettings);
 const [jobOffice,setJobOffice]=useState(0);
 const [file,setFile]=useState<File|null>(null);
 const [branch,setBranch]=useState<ImportSourceBranch>("PACKAGE");
 const [format,setFormat]=useState<ImportFileFormat>("XLSX");
 const [inputErrors,setInputErrors]=useState<ImportInputErrors>({});
 const [sourceReset,setSourceReset]=useState(0);
 const nameEdited=useRef(false);
 const createAttempt=useRef<{file:File;settings:string;branch:ImportSourceBranch;format:ImportFileFormat;op:string}|null>(null);
 const [status,setStatus]=useState<SaveStatus>("idle");const [error,setError]=useState<string|null>(null);const [busy,setBusy]=useState(false);const writing=useRef(false);
 const positions=useRef<Record<number,ImportReviewPosition>>({});
 const [reviewForm,setReviewForm]=useState<ManagedForm|null>(null);
 const [step,setStep]=useState(0);const [page,setPage]=useState(0);const [mapping,setMapping]=useState<Record<string,Record<string,string>>>({});const [selectedSheets,setSelectedSheets]=useState<string[]>([]);
 const [manual,setManual]=useState<string[]>([]);const [mappingDirty,setMappingDirty]=useState(false);const [settingsDirty,setSettingsDirty]=useState(false);
 const [pendingTags,setPendingTags]=useState<Record<string,{text:string;mode:string}>>({});
 const [pending,setPending]=useState<{id:number|null;op:string}|null>(null);const generation=useRef(0);
 const disabled=busy||status==="unknown"||status==="stale";
 const tenantName=editor.tenants.find(t=>t.id===tenantId)?.name??"valgt Musikkontor";
 useEffect(()=>{let active=true;getImportV2Context(tenantId).then(c=>{if(active){setContext(c);if(c.enabled)void listImportV2Jobs(tenantId).then(v=>{if(active)setJobs(v.jobs);});}}).catch(e=>{if(active)setError(errorText(e));});return()=>{active=false;generation.current++;};},[tenantId]);
 const accept=useCallback((value:ImportV2State)=>{setJobs(previous=>{
 const existing=previous.find(job=>job.id===value.id);
 const next={id:value.id,name:value.payload.settings.name,revision:value.revision,status:existing?.revision===value.revision?existing.status:"DRAFT"};
 return [next,...previous.filter(job=>job.id!==value.id)].sort((left,right)=>right.id-left.id);
 });createAttempt.current=null;setState(value);stateRef.current=value;setChoices(value.payload.settings);setJobOffice(tenantId);setSettingsDirty(false);setStatus("saved");setError(null);setPending(null);},[tenantId]);
 const load=useCallback(async(id:number)=>{const gen=++generation.current;stateRef.current=null;setState(null);setSource(null);setFile(null);setPending(null);setInputErrors({});setMappingDirty(false);setSettingsDirty(false);setPendingTags({});setBusy(true);try{const [value,details]=await Promise.all([readImportV2(tenantId,id),importV2Source(tenantId,id)]);if(gen===generation.current){accept(value);setSource(details);setSelectedSheets(Object.keys(details.sheets));setMappingDirty(false);setStep(value.payload.mapping_complete&&routeStep.current==="review"?4:routeStep.current==="analysis"&&value.payload.mapping_complete?3:1);setPage(0);
  const choices:Record<string,Record<string,string>>={};for(const [sheet,rows]of Object.entries(details.suggestions)){choices[sheet]={};for(const row of rows)choices[sheet][row.column]=row.target?row.target.join("."):"";}
  for(const [sheet,saved]of Object.entries(value.payload.mapping)){choices[sheet]={};for(const [target,fields]of Object.entries(saved.entities))for(const [field,column]of Object.entries(fields))choices[sheet][column]=target+"."+field;for(const column of saved.ignored)choices[sheet][column]="IGNORE";for(const column of saved.deferred)choices[sheet][column]="DEFER";}
  setMapping(choices);setManual(value.payload.selection.scope==="MANUAL"?value.payload.selection.target_keys??[]:[]);if(Object.keys(value.payload.mapping).length)setSelectedSheets(Object.keys(value.payload.mapping));
 }}catch(e){if(gen===generation.current){setError(errorText(e));setStatus("failed");}}finally{if(gen===generation.current)setBusy(false);}},[tenantId,accept]);
 function resetSource() {
  setSourceReset(value=>value+1);
  nameEdited.current=false;
  createAttempt.current=null;
  setBranch("PACKAGE");
  setFormat("XLSX");
  setFile(null);
  setJobOffice(0);
  setChoices(initialSettings);
  setInputErrors({});
  setPending(null);
  setError(null);
  setStatus("idle");
 }
 useEffect(()=>{
  if(jobId)void load(jobId);
  else{
   generation.current++;
   stateRef.current=null;
   setState(null);
   setSource(null);
   resetSource();
   setBusy(false);
   setPendingTags({});
   setMappingDirty(false);
   setSettingsDirty(false);
   setStep(0);
  }
 },[jobId,load]);
 async function reconcile(id:number|null,op:string){
  const gen=generation.current;
  try{if(id){const result=await readBackImportV2(tenantId,id,op);if(gen!==generation.current)return false;if(result.committed){const value=await readImportV2(tenantId,id);if(gen!==generation.current)return false;accept(value);if(!result.current){setStatus("stale");setError("Valget ble lagret, men en nyere revisjon finnes. Kontroller utkastet.");}return true;}setStatus("failed");setError("Valget er ikke registrert. Kontroller utkastet før et nytt forsøk.");setPending(null);return false;}
   const result=await readBackImportV2Create(tenantId,op);if(gen!==generation.current)return false;if(result.committed&&result.job){accept(result.job);setFile(null);setParams({job:String(result.job.id)});return true;}setStatus("failed");setError("Jobben er ikke registrert. Filen og valgene er beholdt for et nytt forsøk.");setPending(null);return false;
  }catch{if(gen===generation.current)setStatus("unknown");return false;}
 }
 async function command(action:unknown){
  const current=stateRef.current;if(!current||writing.current||disabled)return false;
  const gen=generation.current;const op=crypto.randomUUID();writing.current=true;setBusy(true);setStatus("saving");setError(null);setPending({id:current.id,op});
  try{const value=await saveImportV2(tenantId,current.id,{expected_revision:current.revision,operation_id:op,action});if(gen===generation.current)accept(value);return true;}
  catch(e){if(gen!==generation.current)return false;setError(errorText(e));if(e instanceof ApiError&&e.status<500){setStatus(e.status===409?"stale":"failed");setPending(null);return false;}return await reconcile(current.id,op);}
  finally{writing.current=false;if(gen===generation.current)setBusy(false);}
 }
 function clearInputError(field:ImportInputName) {
  setInputErrors(previous=>({...previous,[field]:undefined}));
  if(status==="failed")setStatus("idle");
  setError(null);
 }
 function updateSettings(next:ImportV2Settings,save=false) {
  setChoices(next);
  if(state){
   setSettingsDirty(true);
   setStatus("idle");
   if(save)void command({kind:"SETTINGS",settings:next});
  }
 }
 function selectFile(picked:File) {
  setFile(picked);
  clearInputError("file");
  if(branch==="CUSTOM")setFormat(detectFormat(picked)??format);
  if(!nameEdited.current&&!choices.name.trim()){
   const name=Array.from(picked.name.replace(/\.[^.]+$/, "").trim()).slice(0,160).join("");
   if(name){
    setChoices(previous=>({...previous,name}));
    setInputErrors(previous=>({...previous,name:undefined}));
   }
  }
 }
 async function create(){
  if(writing.current||disabled)return false;
  const missing:ImportInputErrors={};
  const name=choices.name.trim();
  if(!name)missing.name="Gi importjobben et navn";
  else if(Array.from(name).length>160)missing.name="Bruk opptil 160 tegn i jobbnavnet";
  if(jobOffice!==tenantId)missing.office="Velg musikkontor";
  if(!choices.reviewer_id)missing.reviewer="Velg ansvarlig reviewer";
  if(!file)missing.file="Velg en importfil";
  const first=Object.keys(missing)[0] as ImportInputName|undefined;
  setInputErrors(missing);
  if(first){focusInput(first);return false;}
  if(!file)return false;
  const settings=JSON.stringify(choices);
  const previous=createAttempt.current;
  const op=previous?.file===file&&previous.settings===settings&&previous.branch===branch&&previous.format===format
   ?previous.op:crypto.randomUUID();
  createAttempt.current={file,settings,branch,format,op};
  const gen=generation.current;
  const data=new FormData();
  data.set("operation_id",op);
  data.set("target_tenant_id",String(jobOffice));
  data.set("file",file);
  data.set("format",format);
  data.set("branch",branch);
  data.set("settings",settings);
  writing.current=true;setBusy(true);setStatus("saving");setPending({id:null,op});setError(null);
  try{
   const value=await createImportV2(tenantId,data);
   if(gen===generation.current){accept(value);setFile(null);setParams({job:String(value.id)});}
   return true;
  }catch(e){
   if(gen!==generation.current)return false;
   if(e instanceof ApiError&&e.status<500){
    setStatus("failed");setPending(null);createAttempt.current=null;
    const mapped=createMessages[errorText(e)];
    if(mapped){
     const [field,message]=mapped;
     setInputErrors({[field]:message});
     focusInput(field);
    }else{
     setError("Importjobben kunne ikke lagres. Kontroller tilgangen og at filen passer til valgt importvei.");
    }
    return false;
   }
   return await reconcile(null,op);
  }finally{writing.current=false;if(gen===generation.current)setBusy(false);}
 }
 const dirty=Object.keys(pendingTags).length>0||(!state&&Boolean(file||choices.name||jobOffice||choices.reviewer_id||
  choices.phone_country||choices.enrichment!=="NONE"||branch!=="PACKAGE"))||mappingDirty||settingsDirty||status==="unknown"||status==="stale";
 const savePending=useRef(async()=>false);savePending.current=async()=>{
  if(!state)return create();
  if(Object.keys(pendingTags).length&&!await flushTags())return false;
  if(mappingDirty){if(!mappingComplete){setStatus("failed");setError("Velg tolkning eller utelatelse for hver kolonne før mapping lagres.");return false;}const ok=await command({kind:"MAPPING",mapping:buildMapping()});if(!ok)return false;setMappingDirty(false);}
  if(settingsDirty)return command({kind:"SETTINGS",settings:choices});
  return status!=="unknown"&&status!=="stale";
 };
 const discard=useRef(()=>{});discard.current=()=>{if(state)void load(state.id);else resetSource();setMappingDirty(false);setSettingsDirty(false);setPendingTags({});};
 useEffect(()=>{register(step===4?reviewForm:{dirty,saving:busy,save:()=>savePending.current(),discard:()=>discard.current()});return()=>register(null);},[register,dirty,busy,step,reviewForm]);
 const activeCandidates=state?.payload.candidates??[];const selectedKeys=state?.payload.selection.target_keys??[];
 const selectionScope=state?.payload.selection.scope;
 const listedCandidates=selectionScope==="FILTERED"||selectionScope==="TYPE"?activeCandidates.filter(c=>selectedKeys.includes(c.key)):activeCandidates;
 const visible=listedCandidates.slice(page*50,(page+1)*50);
 const scope=state?.payload.selection.scope??"ALL";
 const currentRule=(field:string)=>state?.payload.rules.find(r=>r.selection_key===state.payload.selection.selection_key&&r.field===field);
 const selection=(value:ImportV2Selection)=>{setPage(0);void command({kind:"SELECT",selection:value});};
 function chooseRule(field:string,value:unknown,mode="REPLACE"){return command({kind:"RULE",field,value,mode:value===""?"KEEP":mode});}
 async function flushTags(){
  for(const [field,draft]of Object.entries(pendingTags)){
   const value=draft.text.trim()?draft.text.split(';').map(t=>t.trim()).filter(Boolean):"";
   if(!await chooseRule(field,value,draft.mode))return false;
   setPendingTags(current=>{const next={...current};if(next[field]?.text===draft.text&&next[field]?.mode===draft.mode)delete next[field];return next;});
  }return true;
 }
 const flushTagsRef=useRef(flushTags);flushTagsRef.current=flushTags;
 useEffect(()=>{if(!Object.keys(pendingTags).length||busy||!["idle","saved"].includes(status))return;const timer=setTimeout(()=>void flushTagsRef.current(),400);return()=>clearTimeout(timer);},[pendingTags,busy,status]);
 const parent=currentRule("category")?.value as string|undefined;
 const mappingComplete=selectedSheets.length>0&&selectedSheets.every(sheet=>{
  const values=Object.values(mapping[sheet]??{}).filter(v=>v&&v!=="IGNORE"&&v!=="DEFER");
  return values.length===new Set(values).size&&source?.sheets[sheet].headers.every(column=>Boolean(mapping[sheet]?.[column]));
 });
 const buildMapping=():ImportV2Mapping=>Object.fromEntries(selectedSheets.map(sheet=>{const entities:Record<string,Record<string,string>>={},ignored:string[]=[],deferred:string[]=[];for(const [column,value]of Object.entries(mapping[sheet]??{})){if(value==="IGNORE")ignored.push(column);else if(value==="DEFER")deferred.push(column);else if(value){const [target,field]=value.split(".");(entities[target]??={})[field]=column;}}return[sheet,{entities,ignored,deferred}];}));
 if(context?.enabled===false)return <p role="status">Import 2.0 er ikke aktivert. Legacyimporten er fortsatt tilgjengelig fra Import.</p>;
 if(jobId&&!state&&error)return <p role="alert">Kunne ikke åpne valgt importjobb: {error}</p>;
 if(!context)return <p role="status">{error??"Kontrollerer importtilgang …"}</p>;
 if(step===4&&context.review_available&&state?.payload.settings.reviewer_id===userId&&state){
  const position=positions.current[state.id]??(positions.current[state.id]=emptyReviewPosition());
  return <ImportReviewWorkspace key={`${state.id}:${state.revision}`} tenantId={tenantId} jobId={state.id}
    revision={state.revision} office={tenantName} jobName={state.payload.settings.name} position={position} context={context} register={setReviewForm}
    onBack={()=>{setStep(3);setParams({job:String(state.id),step:"analysis"});}}/>;
 }
 const packageSource=(state?.payload.branch??branch)==="PACKAGE";
 const steps=[
  {label:"Kilde og jobb",disabled:disabled||mappingDirty,open:()=>setStep(0)},
  {label:packageSource?"Pakkekontroll":"Mapping",disabled:!state||disabled,open:()=>setStep(1)},
  {label:"Jobbregler",disabled:!state?.payload.mapping_complete||disabled||mappingDirty||Boolean(context.review_available&&state&&(state.review_started||positions.current[state.id])),open:()=>setStep(2)},
  {label:"Analyse",disabled:!context.analysis_dashboard||!state?.payload.mapping_complete||disabled||dirty,open:()=>{
   setStep(3);setParams({job:String(state?.id),step:"analysis"},{replace:true});
  }},
 ];
 const heading=["Ny importjobb",packageSource?"Kontroller importpakken":"Mapping","Jobbregler", "Analyse og fremdrift"][step];
 const descriptions=[
  "Velg kilden du vil bruke. Du kontrollerer innholdet før noe lagres i CRM.",
  packageSource?"Se ark og rader før du går videre til jobbregler.":"Kontroller forslagene og avklar kolonner som er tvetydige.",
  "Velg hvilke kandidater reglene skal gjelde. Feltvalg lagres direkte i jobbutkastet.",
 ];
 const saveLabel=statusText[status==="saved"&&(mappingDirty||settingsDirty||Object.keys(pendingTags).length)?"idle":status];
 const analysisPanel=context.analysis_available&&state&&<ImportAnalysisPanel key={`${state.id}:${state.revision}`} tenantId={tenantId} jobId={state.id}
    revision={state.revision} jobName={state.payload.settings.name} inline={step===2}
    reviewStarted={Boolean(state.review_started||positions.current[state.id])}
    onNewJob={()=>setParams({})} dashboard={context.analysis_dashboard} candidates={state.payload.candidates} recentJobs={jobs}
    canOpenJobs={!dirty&&!disabled} canEditImages={state.payload.settings.reviewer_id===userId} onOpenJob={id=>{if(!dirty&&!disabled)setParams({job:String(id),...(jobs.find(job=>job.id===id)?.status==="DRAFT"?{}:{step:"analysis"})});}}
    onAnalysisStarted={()=>{if(context.analysis_dashboard){
      setJobs(previous=>previous.map(job=>job.id===state.id?{...job,status:"ANALYSIS_RECORDED"}:job));
      setStep(3);setParams({job:String(state.id),step:"analysis"},{replace:true});
    }}}
    onOpenReview={context.review_available&&state.payload.settings.reviewer_id===userId&&!dirty&&!disabled
      ?continuePending=>{
        if(continuePending&&!positions.current[state.id]){
          positions.current[state.id]={...emptyReviewPosition(),filter:"NOT_REVIEWED"};
        }
        setStep(4);
        setParams({job:String(state.id),step:"review"});
      }:undefined}
    reviewMode={context.review_available}
    canStart={(step===2||step===3)&&!disabled&&!dirty&&state.source_availability==="READY"&&state.payload.candidates.length>0}/>;
 return <section className={"import-v2 import-flow"+(step===3?" import-flow-overview":"")} aria-label="Import 2.0">
  {step!==3&&<header className="import-page-header">
   {state&&(step===1||step===2)&&<p className="import-job-context">{state.payload.settings.name}</p>}
   <h1>{heading}</h1>
   {descriptions[step]&&<p>{descriptions[step]}</p>}
  </header>}
  <div className="import-flow-grid">
  {step!==3&&<nav className="panel import-step-rail" aria-label="Opprett import">
   <h2>Opprett import</h2>
   <ol>{steps.map(({label,disabled:unavailable,open},index)=><li key={label}>
    <button type="button" className="import-step-link" disabled={unavailable||index===step} aria-current={index===step?"step":undefined} onClick={open}>
     <span className="import-step-index" aria-hidden="true">{index<step?"✓":index+1}</span>
     <span>{label}{index<step&&<span className="sr-only"> · gjennomført</span>}</span>
    </button>
   </li>)}</ol>
  </nav>}
  <div className="import-flow-content">
  {error&&step!==0?<p role="alert" className="form-error">{error}</p>:null}
  {status==="unknown"&&pending?<button className="ghost-button" disabled={busy} onClick={()=>void reconcile(pending.id,pending.op)}>Kontroller lagret status</button>:null}
  {status==="stale"&&state?<button className="ghost-button" onClick={()=>void load(state.id)}>Hent siste lagrede utkast</button>:null}
  {step===0&&<ImportSourceStep key={sourceReset} tenantId={tenantId} tenantName={tenantName} context={context} state={state}
   choices={choices} office={state?tenantId:jobOffice} branch={branch} format={format} file={file} disabled={disabled}
   status={saveLabel} errors={inputErrors} error={error}
   onName={(name,save)=>{
    if(save){if(settingsDirty)void command({kind:"SETTINGS",settings:choices});return;}
    nameEdited.current=true;clearInputError("name");updateSettings({...choices,name});
   }}
   onOffice={id=>{setJobOffice(id);clearInputError("office");}}
   onReviewer={id=>{clearInputError("reviewer");updateSettings({...choices,reviewer_id:id},true);}}
   onPhone={region=>updateSettings({...choices,phone_country:region},true)}
   onEnrichment={level=>updateSettings({...choices,enrichment:level},true)}
   onBranch={value=>{setBranch(value);setFormat(value==="CUSTOM"?detectFormat(file)??"CSV":"XLSX");clearInputError("file");}}
   onFormat={value=>{setFormat(value);clearInputError("file");}} onFile={selectFile}
   onSubmit={()=>{if(state){if(!settingsDirty)setStep(1);}else void create();}}/>}
  {step===1&&state&&source&&(packageSource?
   <section className="panel">
    <header className="import-panel-heading"><div><h2>Kreative Norge-importpakke</h2><p className="meta">{context.contract?.version} · XLSX</p></div><span className="import-choice-pill">Struktur kontrollert</span></header>
    <ul className="import-package-sheets">{Object.entries(source.sheets).map(([name,sheet])=><li key={name}>
     <div><strong>{name}</strong><p className="meta">{sheet.headers.join(" · ")}</p></div><span>{sheet.rows_count} rader</span>
    </li>)}</ul>
    <p>{state.summary.candidate_problems} kildeavklaringer følger med til gjennomgangen.</p>
    <div className="import-step-actions"><span role="status" className="save-status">{saveLabel}</span>
     <button className="primary-button" disabled={disabled} onClick={()=>setStep(2)}>Fortsett til jobbregler</button></div>
   </section>:<ImportMappingStep source={source} context={context} mapping={mapping} selectedSheets={selectedSheets}
    disabled={disabled} complete={mappingComplete} status={saveLabel}
    onSheets={sheets=>{setSelectedSheets(sheets);setMappingDirty(true);}}
    onChoice={(sheet,column,value)=>{setMapping(current=>({...current,[sheet]:{...current[sheet],[column]:value}}));setMappingDirty(true);}}
    onSave={()=>{void command({kind:"MAPPING",mapping:buildMapping()}).then(ok=>{if(ok){setMappingDirty(false);setStep(2);}});}}/>)}
  {step===2&&state?<><div className="panel"><h2>Hvem skal reglene gjelde</h2>
   <fieldset className="import-scope-options" disabled={disabled||Object.keys(pendingTags).length>0}>
    <legend className="sr-only">Omfang</legend>
    {scopes.map(({id,label,description})=><label key={id} className="import-scope-option">
     <input type="radio" name="import-scope" aria-label={label} checked={scope===id}
      onChange={()=>selection({scope:id,type:"actor",filter:"MISSING_CATEGORY",keys:manual})}/>
     <span><strong>{label}</strong><small className="meta">{description}</small></span>
    </label>)}
   </fieldset>
   {(scope==="TYPE"||scope==="FILTERED")&&<div className="import-v2-fields">
   {scope==="TYPE"||scope==="FILTERED"?<Field label="Datatype"><select value={state.payload.selection.type??"actor"} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>selection({scope,type:e.target.value,filter:state.payload.selection.filter??"MISSING_CATEGORY"})}>{Object.entries(types).filter(([key])=>scope!=="FILTERED"||["actor","person"].includes(key)).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>:null}
   {scope==="FILTERED"?<Field label="Filter før analyse"><select value={state.payload.selection.filter??"MISSING_CATEGORY"} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>selection({scope,type:state.payload.selection.type,filter:e.target.value})}>{Object.entries(filterNames).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>:null}
  </div>}<div className="import-scope-result">
   <strong role="status">{state.summary.selection_count} kandidater i valgt omfang.</strong>
   <span className="meta">Utvalget står fast mens du redigerer reglene.</span>
  </div>
  <details className="import-scope-candidates" open={scope==="MANUAL"?true:undefined}>
  <summary>Vis kandidater i utvalget</summary>
  <div className="import-candidate-scroll" role="region" aria-label="Importkandidater" tabIndex={0}><table><thead><tr>{scope==="MANUAL"?<th>Velg</th>:null}<th>Datatype</th><th>Navn / kilde-ID</th><th>Avklaringer</th></tr></thead><tbody>{visible.map(c=><tr key={c.key} className={selectedKeys.includes(c.key)?"is-selected":""}>{scope==="MANUAL"?<td><input type="checkbox" aria-label={`Velg ${c.source_id}`} checked={manual.includes(c.key)} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>{const keys=e.target.checked?[...manual,c.key]:manual.filter(k=>k!==c.key);setManual(keys);selection({scope:"MANUAL",keys});}}/></td>:null}<td>{types[c.type]}</td><td>{String(c.fields.name??c.fields.full_name??c.fields.original_place_value??c.source_id)} <span className="meta">{c.source_id}</span></td><td>{c.problems.length}</td></tr>)}</tbody></table></div><div className="actions"><button className="ghost-button" disabled={page===0||disabled} onClick={()=>setPage(page-1)}>Forrige 50</button><span>{listedCandidates.length?page*50+1:0}–{Math.min((page+1)*50,listedCandidates.length)} av {listedCandidates.length}</span><button className="ghost-button" disabled={(page+1)*50>=listedCandidates.length||disabled} onClick={()=>setPage(page+1)}>Neste 50</button></div></details></div>
  <div className="panel"><h2>Regler for utvalget</h2>{[["Kategorier og tags",["category","subcategory","editorial_tags","internal_tags"]],["Telefon",["phone_country"]],["Berikelsesnivå",["enrichment"]],["Stedsavklaring",["place_mode"]]].map(([heading,fields])=>{const names=fields as string[];const relevant=scope==="FILTERED"||activeCandidates.some(c=>selectedKeys.includes(c.key)&&(names[0]==="place_mode"?c.type!=="link":["actor","person"].includes(c.type)));return <details key={heading as string} className="import-rule-group"><summary><strong>{heading as string}</strong><span className="meta">{names.map(field=>{const rule=currentRule(field);const effect=state.summary.effects.find(e=>e.field===field&&e.selection_key===state.payload.selection.selection_key);return rule?`${fieldNames[field]}: ${ruleValueLabel(field,rule.value,context)} (${effect?.count??0} berørt)`:"";}).filter(Boolean).join(" · ")}</span></summary>{!relevant?<p>Gjelder ikke valgt datatype</p>:null}<fieldset disabled={disabled||!relevant}><div className="import-v2-fields">{names.map(field=><RuleField key={field} field={field} context={context} parent={parent} rule={currentRule(field)} draft={pendingTags[field]} onDraft={(text,mode)=>{setPendingTags(v=>({...v,[field]:{text,mode}}));setStatus("idle");}} onChange={(value,mode)=>chooseRule(field,value,mode)}/>)}</div></fieldset></details>;})}</div>
  <section className="panel import-preflight"><h2>Kontroll før analyse</h2>
  {context.analysis_dashboard&&scope==="MANUAL"&&manual.length>0&&<div className="actions">
   <button type="button" className="ghost-button" disabled={disabled} onClick={()=>void command({kind:"SET_EXCLUSIONS",keys:[...new Set([...(state.payload.excluded_candidate_keys??[]),...manual])]})}>Utelat valgte kandidater</button>
   <button type="button" className="ghost-button" disabled={disabled||!(state.payload.excluded_candidate_keys?.length)} onClick={()=>void command({kind:"SET_EXCLUSIONS",keys:(state.payload.excluded_candidate_keys??[]).filter(key=>!manual.includes(key))})}>Ta med valgte kandidater</button>
  </div>}
  {context.analysis_dashboard&&Boolean(state.payload.excluded_candidate_keys?.length)&&
   <p>{state.payload.excluded_candidate_keys?.length} kandidater er uttrykkelig utelatt.</p>}
  <p><strong>{tenantName}</strong> gjelder hele jobben. {state.summary.selection_count} kandidater i valgt omfang.</p>
  {state.summary.applied_effects.length>0
   ?<ul>{state.summary.applied_effects.map((effect,index)=><li key={index}>
    {fieldNames[effect.field]}: {effect.count} berørt{effect.field==="place_mode"?` · ${effect.place_values} ulike stedsverdier`:""}
   </li>)}</ul>:<p className="meta">Ingen jobbregel har anvendt effekt.</p>}
  <p className="meta">Aktører som mangler et godt bilde, får bildeforslag når bildesøk er tilgjengelig.</p>
  <div className="import-step-actions">
   <span role="status" className="save-status">{saveLabel}</span>
   {analysisPanel??<span className="meta">Analyse er ikke tilgjengelig. Utkastet kan gjenåpnes.</span>}
  </div>
  </section></>:null}
  {(step===3||(!context.analysis_dashboard&&step!==2))&&analysisPanel}
  {step===0&&!state&&jobs.length>0&&<section className="panel import-recent-jobs">
   <h2>Nylige jobber</h2>
   {dirty&&<p className="meta">Lagre eller forkast utkastet før du åpner en annen jobb.</p>}
   <ul>{jobs.map(job=><li key={job.id}>
    <div><strong>{job.name}</strong><span className="meta">{importJobStatusLabel(job.status)}</span></div>
    <button type="button" className="ghost-button" disabled={disabled||dirty} aria-label={`Åpne ${job.name}`}
     onClick={()=>setParams({job:String(job.id),...(context.analysis_dashboard&&job.status!=="DRAFT"?{step:"analysis"}:{})})}>Åpne</button>
   </li>)}</ul>
   {dirty&&status!=="unknown"&&<button type="button" className="ghost-button" disabled={disabled} onClick={resetSource}>Forkast utkast</button>}
  </section>}
  </div>
  </div>
 </section>;
}

function RuleField({field,context,parent,rule,draft,onDraft,onChange}:{field:string;context:ImportV2Context;parent?:string;rule?:{mode:string;value:unknown};draft?:{text:string;mode:string};onDraft:(text:string,mode:string)=>void;onChange:(value:unknown,mode?:string)=>Promise<boolean>}){
 const tagText=draft?.text??(Array.isArray(rule?.value)?rule.value.join("; "):"");const [mode,setMode]=useState(rule?.mode??"REPLACE");
 useEffect(()=>{setMode(rule?.mode??"REPLACE");},[rule]);
 const value=typeof rule?.value==="string"?rule.value:"";
 const options=field==="category"?Object.entries(context.contract?.categories??{}):field==="subcategory"?(context.contract?.subcategories[parent??""]??[]).map(v=>[v,v]):field==="phone_country"?(context.countries??[]).map(v=>[v,v]):field==="enrichment"?Object.entries(enrichment):[["INDIVIDUAL","Avklar hver stedsopplysning"],["GROUP_EQUAL","Samle like stedsverdier til avklaring"]];
 return <div>{["category","subcategory","editorial_tags","internal_tags"].includes(field)?<Field label={`Handling for ${fieldNames[field]}`}><select value={mode} onChange={e=>{setMode(e.target.value);if(field.endsWith("tags")){onDraft(tagText,e.target.value);}else if(rule)void onChange(rule.value,e.target.value);}}><option value="ADD">Legg til</option><option value="REPLACE">Erstatt</option><option value="REMOVE">Fjern</option></select></Field>:null}
 {field.endsWith("tags")?<><Field label={fieldNames[field]}><input value={tagText} placeholder="Skill tags med semikolon" onChange={e=>onDraft(e.target.value,mode)}/></Field><div className="tag-row">{tagText.split(";").filter(t=>t.trim()).map((tag,i)=><span key={i} className={field==="internal_tags"?"pill internal-tag-pill":"pill"}>{tag.trim()}</span>)}</div></>:<Field label={fieldNames[field]}><select value={value} disabled={field==="subcategory"&&!parent} onChange={e=>onChange(e.target.value,mode)}><option value="">Ingen endring</option>{options.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>}
 {field==="subcategory"&&!parent?<p className="meta">Velg en etablert hovedkategori for dette utvalget først.</p>:null}
 </div>;
}
