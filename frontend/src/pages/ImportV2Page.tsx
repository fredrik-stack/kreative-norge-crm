import {ImportCountry} from "../components/ImportCountry";
import {ImportJobList,ImportExpiryNotice} from "../components/ImportJobList";
import {LegacyHistory} from "../components/LegacyHistory";
import {useCallback,useEffect,useRef,useState} from "react";
import {useSearchParams} from "react-router-dom";
import {ImportReviewWorkspace,emptyReviewPosition,type ImportReviewPosition} from "../components/ImportReviewWorkspace";
import {
  ImportSourceStep, importEnrichment as enrichment,
  type ImportFileFormat, type ImportInputErrors, type ImportInputName, type ImportSourceBranch,
} from "../components/ImportSourceStep";
import "./ImportV2Page.css";
import {buildMapping, mappedSheets, type PlaceOwners, type RowOwners} from "../components/importMapping";
import {ImportFinalCheck} from "../components/ImportFinalCheck";
import {ImportResult} from "../components/ImportResult";
import type {ImportCompletionReceipt} from "../api";
import {EnrichmentCards,ImportPreflight} from "../components/ImportRuleCards";
import {ImportSheets} from "../components/ImportSheets";
import type {SheetSnapshot} from "../components/importSheetsClient";
import {ImportTip} from "../components/ImportTip";
import {ImportMappingStep} from "../components/ImportMappingStep";
import {ImportAnalysisPanel} from "../components/ImportAnalysisPanel";
import {Field} from "../components/Field";
import {useEditor} from "../context/EditorContext";
import type {ManagedForm} from "./ManagedProfilesPage";
import {ApiError,type ImportJobSummary,getImportV2Context,listImportV2Jobs,readImportV2,importV2Source,createImportV2,saveImportV2,readBackImportV2,readBackImportV2Create,type ImportV2Context,type ImportV2Selection,type ImportV2Settings,type ImportV2Source,type ImportV2State} from "../api";

type SaveStatus="idle"|"saving"|"saved"|"failed"|"unknown"|"stale";
const statusText:Record<SaveStatus,string>={idle:"Ikke lagret",saving:"Lagrer …",saved:"Lagret",failed:"Kunne ikke lagre",unknown:"Lagringsutfallet er ukjent – kontroller før du fortsetter.",stale:"Utkastet er endret i en annen fane. Hent siste lagrede utkast."};
const types:Record<string,string>={actor:"Aktører",person:"Personer",link:"Koblinger",place:"Steder"};
const fieldNames:Record<string,string>={category:"Hovedkategori",subcategory:"Underkategori",editorial_tags:"Redaksjonelle tags",internal_tags:"Interne tags",phone_country:"Telefonland",enrichment:"Berikelsesnivå",place_mode:"Stedsavklaring"};
const filterNames:Record<string,string>={MISSING_CATEGORY:"Mangler hovedkategori",MISSING_SUBCATEGORY:"Mangler relevant underkategori",PHONE_COUNTRY:"Telefon uten avklart land"};
const scopes = [
 {id:"ALL",label:"Hele jobben",description:"Alle datatyper i importen."},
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
const actionMessages:Record<string,string>={
 REVIEW_IN_PROGRESS:"Gjennomgangen er i gang. Innstillingene er låst. Hent siste lagrede utkast for å fortsette.",
 STALE_REVISION:"Endret i en annen fane. Hent siste lagrede utkast.",
 JOB_NOT_FOUND:"Jobben finnes ikke eller du mangler tilgang.",
 ACCESS_DENIED:"Du har ikke lenger tilgang til importen.",
 SUBCATEGORY_PARENT_REQUIRED:"Velg en underkategori som tilhører hovedkategorien.",
 INVALID_TAG_RULE:"Bruk opptil 30 tags med høyst 80 tegn per tag.",
 IMPORT_FILE_UNAVAILABLE:"Kilden er ikke lenger tilgjengelig.",
 PHONE_OWNER_REQUIRED:"Velg hvem hvert nummer tilhører.",
 DUPLICATE_PHONE_MAPPING:"Velg bare én kildekolonne per telefonfelt.",
 PLACE_OWNER_REQUIRED:"Stedet mangler tilhørende profil i en kilderad. Kontroller mappingen.",
};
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
 SOURCE_ROW_LIMIT:["file","Velg en fil med opptil 5000 rader per ark"],
 SOURCE_COLUMN_LIMIT:["file","Velg en fil med opptil 80 kolonner per ark"],
 XLSX_FORMULA_REQUIRES_VALUES:["file","Erstatt formlene i regnearket med verdier før opplasting"],
 XLSX_EXTERNAL_RELATIONSHIP:["file","Fjern eksterne koblinger fra regnearket"],
 KN_IMPORT_COLUMNS_MUST_MATCH_SCHEMA:["file","Kontroller kolonnene mot standardmalen eller velg Egen CSV eller XLSX"],
 KN_IMPORT_VERSION_AND_FOUR_SHEETS_REQUIRED:["file","Bruk fire ark og dokumentegenskapen dc:identifier KN_IMPORT/1. For egne kolonner velger du Egen CSV eller XLSX"],
 AMBIGUOUS_PACKAGE_VERSION:["file","Filen har motstridende pakkeversjoner. Bruk den gjeldende standardmalen"],
};
const sheetErrors:Record<string,string>={
 INVALID_SHEETS_COPY:"Kontroller fanenavn og innhold. Hent kopien på nytt.",
 SHEETS_BRANCH_CHANGED:"Standardmalen er endret. Oppdater siden og kontroller kopien på nytt.",
 SHEETS_COPY_EMPTY:"Velg faner med minst én datarad.",
 GOOGLE_SHEETS_UNAVAILABLE:"Tilkoblingen er ikke tilgjengelig. Kopien er beholdt i dette vinduet.",
 SOURCE_ROW_LIMIT:"Bruk høyst 5 000 datarader til sammen i de valgte fanene.",
 SOURCE_EXTRA_CELLS:"Gi alle kolonner med verdier en overskrift.",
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
 const [source,setSource]=useState<ImportV2Source|null>(null);const [jobs,setJobs]=useState<ImportJobSummary[]>([]);
 const [choices,setChoices]=useState<ImportV2Settings>(initialSettings);
 const [jobOffice,setJobOffice]=useState(0);
 const [file,setFile]=useState<File|null>(null);
 const [branch,setBranch]=useState<ImportSourceBranch>("PACKAGE");
 const [format,setFormat]=useState<ImportFileFormat>("XLSX");
 const [inputErrors,setInputErrors]=useState<ImportInputErrors>({});
 const [sheets,setSheets]=useState(false);
 const [googleBusy,setGoogleBusy]=useState(false);
 const [sheetStep,setSheetStep]=useState(false);
 const [sheetCopy,setSheetCopy]=useState<SheetSnapshot>();
 function chooseSheets(enabled:boolean){
  setSheets(enabled);setSheetStep(false);setSheetCopy(undefined);
  setInputErrors(previous=>({...previous,file:undefined}));setError(null);
 }
 const [history,setHistory]=useState(false);
 const [listFailed,setListFailed]=useState(false);
 const [cancelled,setCancelled]=useState<number>();
 const [phoneOwners,setPhoneOwners]=useState<RowOwners>({});
 const [placeOwners,setPlaceOwners]=useState<PlaceOwners>({});
 const [sourceReset,setSourceReset]=useState(0);
 const nameEdited=useRef(false);
 const createAttempt=useRef<{file:File;settings:string;branch:ImportSourceBranch;format:ImportFileFormat|"GOOGLE_SHEET";op:string}|null>(null);
 const [status,setStatus]=useState<SaveStatus>("idle");const [error,setError]=useState<string|null>(null);const [busy,setBusy]=useState(false);const writing=useRef(false);
 const directResult=params.get("step")==="result";
 const [finalBusy,setFinalBusy]=useState(false);
 const [receipt,setReceipt]=useState<ImportCompletionReceipt>();
 const editPosition=useRef<{job:number;ordinal:number;position:ImportReviewPosition}|null>(null);
 const onSaved=useCallback((result:ImportCompletionReceipt)=>{
  setReceipt(result);
  setFinalBusy(false);
  setJobs(previous=>previous.map(job=>job.id===result.job_id?{...job,status:"COMPLETED"}:job));
  setState(previous=>previous?.id===result.job_id?{...previous,status:"COMPLETED"}:previous);
  setParams({job:String(result.job_id),step:"result"},{replace:true});
  window.scrollTo(0,0);
 },[setParams]);
 const positions=useRef<Record<number,ImportReviewPosition>>({});
 const [reviewForm,setReviewForm]=useState<ManagedForm|null>(null);
 const [step,setStep]=useState(0);const [page,setPage]=useState(0);const [mapping,setMapping]=useState<Record<string,Record<string,string>>>({});const [selectedSheets,setSelectedSheets]=useState<string[]>([]);
 const [manual,setManual]=useState<string[]>([]);const [mappingDirty,setMappingDirty]=useState(false);const [settingsDirty,setSettingsDirty]=useState(false);
 const [pendingTags,setPendingTags]=useState<Record<string,{text:string;mode:string}>>({});
 const [pending,setPending]=useState<{id:number|null;op:string}|null>(null);const generation=useRef(0);
 const disabled=busy||status==="unknown"||status==="stale";
 const tenantName=editor.tenants.find(t=>t.id===tenantId)?.name??"valgt Musikkontor";
 useEffect(()=>{let active=true;getImportV2Context(tenantId).then(c=>{if(active)setContext(c);}).catch(e=>{if(active)setError(actionMessages[errorText(e)]??"Kontroller kilden, tilgangen og forbindelsen. Prøv igjen.");});return()=>{active=false;generation.current++;};},[tenantId]);
 useEffect(()=>{
  if(!context?.enabled||history)return;
  let active=true;
  void listImportV2Jobs(tenantId).then(value=>{
   if(active){setListFailed(false);setJobs(value.jobs);}
  }).catch(()=>{if(active)setListFailed(true);});
  return ()=>{active=false;};
 },[tenantId,context?.enabled,history,jobId]);
 const accept=useCallback((value:ImportV2State)=>{setJobs(previous=>{
 const existing=previous.find(job=>job.id===value.id);
 const next={...existing,id:value.id,name:value.payload.settings.name,revision:value.revision,status:value.status==="COMPLETED"?"COMPLETED":existing?.revision===value.revision?existing.status:"DRAFT"};
 return [next,...previous.filter(job=>job.id!==value.id)].sort((left,right)=>right.id-left.id);
 });createAttempt.current=null;setState(value);stateRef.current=value;setChoices(value.payload.settings);setJobOffice(tenantId);setSettingsDirty(false);setStatus("saved");setError(null);setPending(null);},[tenantId]);
 const load=useCallback(async(id:number)=>{const gen=++generation.current;stateRef.current=null;setState(null);setSource(null);setCancelled(undefined);setHistory(false);setSheets(false);setSheetStep(false);setSheetCopy(undefined);setFile(null);setPending(null);setInputErrors({});setMappingDirty(false);setSettingsDirty(false);setPendingTags({});setBusy(true);try{const value=await readImportV2(tenantId,id);
  if(gen!==generation.current)return;
  if(value.status==="CANCELLED"){setCancelled(id);return;}
  if(value.status==="COMPLETED"){accept(value);return;}
  const details=await importV2Source(tenantId,id);
  if(gen===generation.current){accept(value);setSource(details);setSelectedSheets(Object.keys(details.sheets));setMappingDirty(false);setStep(value.payload.mapping_complete&&routeStep.current==="review"?3:(routeStep.current==="analysis"||value.review_started)&&value.payload.mapping_complete?3:1);setPage(0);
  const restored=mappedSheets(details,value.payload.mapping);
  setMapping(restored.choices);setPhoneOwners(restored.phones);setPlaceOwners(restored.places);
  setManual(value.payload.selection.scope==="MANUAL"?value.payload.selection.target_keys??[]:[]);if(Object.keys(value.payload.mapping).length)setSelectedSheets(Object.keys(value.payload.mapping));
 }}catch(e){if(gen===generation.current){setError(actionMessages[errorText(e)]??"Kontroller kilden, tilgangen og forbindelsen. Prøv igjen.");setStatus("failed");}}finally{if(gen===generation.current)setBusy(false);}},[tenantId,accept]);
 function resetSource() {
  chooseSheets(false);
  setHistory(false);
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
  if(jobId&&directResult){
   generation.current++;
   setStatus("saved");setBusy(false);setFile(null);setError(null);
   return;
  }
  setReceipt(undefined);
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
 },[jobId,load,directResult]);
 useEffect(()=>{
  if(params.get("step")!=="finalcheck")setFinalBusy(false);
  if(!state||state.id!==jobId||!state.payload.mapping_complete||state.status==="COMPLETED")return;
  if(params.get("step")==="review"&&context?.review_available&&state.payload.settings.reviewer_id===userId)setStep(4);
  else if(["analysis","review","finalcheck"].includes(params.get("step")??""))setStep(3);
 },[params,jobId,state?.id,context?.review_available,userId]);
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
  catch(e){if(gen!==generation.current)return false;setError(actionMessages[errorText(e)]??"Kontroller kilden, tilgangen og forbindelsen. Prøv igjen.");if(e instanceof ApiError&&e.status<500){setStatus(e.status===409||errorText(e)==="REVIEW_IN_PROGRESS"?"stale":"failed");setPending(null);return false;}return await reconcile(current.id,op);}
  finally{writing.current=false;if(gen===generation.current)setBusy(false);}
 }
 function clearInputError(field:ImportInputName) {
  setInputErrors(previous=>({...previous,[field]:undefined}));
  if(status==="failed")setStatus("idle");
  setError(null);
 }
 function updateSettings(next:ImportV2Settings,save=false) {
  if(state&&(state.review_started||positions.current[state.id]))return;
  setChoices(next);
  if(state){
   if(Object.entries(next).every(([key,value])=>value===state.payload.settings[key as keyof ImportV2Settings])){
    setSettingsDirty(false);setStatus("saved");return;
   }
   setSettingsDirty(true);
   setStatus("idle");
   if(save)void command({kind:"SETTINGS",settings:next});
  }
 }
 function selectFile(picked:File) {
  setFile(picked);
  clearInputError("file");
  if(branch==="CUSTOM")setFormat(detectFormat(picked)??format);
  if(!nameEdited.current){
   const name=Array.from(picked.name.replace(/\.[^.]+$/, "").trim()).slice(0,160).join("");
   if(name){
    setChoices(previous=>({...previous,name}));
    setInputErrors(previous=>({...previous,name:undefined}));
   }
  }
 }
 async function create(){
  if(sheets&&!sheetCopy){setError("Hent en kopi fra Google Sheets før lagring.");return false;}
  const sourceFile=sheets?sheetCopy?.file:file;
  const sourceBranch=sheets&&sheetCopy?sheetCopy.branch:branch;
  const sourceFormat=sheets?"GOOGLE_SHEET":format;
  if(writing.current||disabled||googleBusy)return false;
  const missing:ImportInputErrors={};
  const name=choices.name.trim();
  if(!name)missing.name="Gi importjobben et navn";
  else if(Array.from(name).length>160)missing.name="Bruk opptil 160 tegn i jobbnavnet";
  if(jobOffice!==tenantId)missing.office="Velg musikkontor";
  if(!choices.reviewer_id)missing.reviewer="Velg ansvarlig reviewer";
  if(!sourceFile)missing.file="Velg en importfil";
  const first=Object.keys(missing)[0] as ImportInputName|undefined;
  setInputErrors(missing);
  if(first){setSheetStep(false);focusInput(first);return false;}
  if(!sourceFile)return false;
  const settings=JSON.stringify(choices);
  const previous=createAttempt.current;
  const op=previous?.file===sourceFile&&previous.settings===settings&&previous.branch===sourceBranch&&previous.format===sourceFormat
   ?previous.op:crypto.randomUUID();
  createAttempt.current={file:sourceFile,settings,branch:sourceBranch,format:sourceFormat,op};
  const gen=generation.current;
  const data=new FormData();
  data.set("operation_id",op);
  data.set("target_tenant_id",String(jobOffice));
  data.set("file",sourceFile);
  data.set("format",sourceFormat);
  data.set("branch",sourceBranch);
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
    if(sheets&&(sheetErrors[errorText(e)]||mapped?.[0]==="file")){
     setError(sheetErrors[errorText(e)]??mapped[1]);return false;
    }
    if(mapped){
     const [field,message]=mapped;
     setSheetStep(false);setInputErrors({[field]:message});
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
  choices.phone_country||choices.enrichment!=="NONE"||sheets||branch!=="PACKAGE"))||mappingDirty||settingsDirty||status==="unknown"||status==="stale";
 const savePending=useRef(async()=>false);savePending.current=async()=>{
  if(!state)return create();
  if(Object.keys(pendingTags).length&&!await flushTags())return false;
  if(mappingDirty){if(!mappingComplete){setStatus("failed");setError("Velg tolkning eller utelatelse for hver kolonne før mapping lagres.");return false;}const ok=await command({kind:"MAPPING",mapping:checked.result});if(!ok)return false;setMappingDirty(false);}
  if(settingsDirty)return command({kind:"SETTINGS",settings:choices});
  return status!=="unknown"&&status!=="stale";
 };
 const discard=useRef(()=>{});discard.current=()=>{if(state)void load(state.id);else resetSource();setMappingDirty(false);setSettingsDirty(false);setPendingTags({});};
 useEffect(()=>{register(directResult?null:step===4?reviewForm:{dirty,saving:busy||finalBusy||googleBusy,save:()=>savePending.current(),discard:()=>discard.current()});return()=>register(null);},[register,dirty,busy,step,reviewForm,finalBusy,directResult,googleBusy]);
 const activeCandidates=state?.payload.candidates??[];const selectedKeys=state?.payload.selection.target_keys??[];
 const selectionScope=state?.payload.selection.scope;
 const listedCandidates=selectionScope==="FILTERED"||selectionScope==="TYPE"?activeCandidates.filter(c=>selectedKeys.includes(c.key)):activeCandidates;
 const visible=listedCandidates.slice(page*50,(page+1)*50);
 const scope=state?.payload.selection.scope??"ALL";
 const currentRule=(field:string)=>state?.payload.rules.find(r=>r.selection_key===state.payload.selection.selection_key&&r.field===field);
 const selection=async(value:ImportV2Selection)=>{
  if(value.scope!=="MANUAL"||scope!=="MANUAL")setPage(0);
  const gen=generation.current;
  if(value.scope==="MANUAL")setManual(value.keys??[]);
  const saved=await command({kind:"SELECT",selection:value});
  if(!saved&&gen===generation.current&&value.scope==="MANUAL")setManual(manual);
 };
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
 const checked=buildMapping(source,selectedSheets,mapping,phoneOwners,placeOwners);
 const mappingComplete=checked.complete;
 const locked=Boolean(context?.review_available&&state&&(state.review_started||positions.current[state.id]));
 const sourceLabel=state?.source_format==="GOOGLE_SHEET"?"Google Sheets · lagret kopi":state?.payload.branch==="PACKAGE"?"Kreative Norge-importpakke":state?.payload.branch==="CHECKIN"?"Checkin-Excel":state?.source_format;
 const placeCount=new Set(activeCandidates.filter(candidate=>candidate.type==="place").map(candidate=>String(candidate.fields.original_place_value??"").trim().toLocaleLowerCase("nb-NO")).filter(Boolean)).size;
 const ruleDescriptions:Record<string,[string,string]>={
  category:["Legg til, erstatt eller fjern verdier.","Ingen ekstra feltvalg"],
  phone_country:["Land for numre uten landskode.",state?.payload.settings.phone_country||"Ingen standardland"],
  enrichment:["Velg søkeomfang for profilopplysninger.",enrichment[state?.payload.settings.enrichment??"NONE"]],
  place_mode:["Behandle like stedsverdier samlet.",placeCount===1?"1 stedsverdi":placeCount+" ulike stedsverdier"],
 };
  if(context?.enabled===false)return <p role="status">Import 2.0 er ikke aktivert. Legacyimporten er fortsatt tilgjengelig fra Import.</p>;
 if(jobId&&(cancelled===jobId||jobs.some(job=>job.id===jobId&&job.status==="CANCELLED"))){
  return <section className="import-v2 import-flow"><h1>Importjobben er avbrutt</h1>
   <p>En avbrutt jobb kan ikke gjenopptas. Eksisterende CRM-profiler er uendret.</p>
   <button type="button" className="primary-button" onClick={()=>setParams({})}>Ny importjobb</button>
  </section>;
 }
 if(jobId&&(directResult||state?.id===jobId&&state.status==="COMPLETED")){
  return <ImportResult key={jobId} tenant={tenantId} job={jobId}
    name={jobs.find(job=>job.id===jobId)?.name} initial={receipt?.job_id===jobId?receipt:undefined}
    onNew={()=>{setParams({});window.scrollTo(0,0);}}/>;
 }
 if(jobId&&!state&&error)return <section className="panel"><p role="alert">Kunne ikke åpne valgt importjobb. {error}</p>
  <button type="button" className="ghost-button" onClick={()=>setParams({})}>Ny importjobb</button></section>;
 if(!context)return <p role="status">{error??"Kontrollerer importtilgang …"}</p>;
 const canReview=Boolean(context.review_available&&state&&state.id===jobId&&state.payload.settings.reviewer_id===userId);
 function finalCheck(){
  setStep(3);
  setParams({job:String(jobId),step:"finalcheck"});
  window.scrollTo(0,0);
 }
 function openJob(id:number) {
  if(dirty||disabled)return;
  const status=jobs.find(job=>job.id===id)?.status;
  if(status==="CANCELLED")return;
  setParams({job:String(id),...(status==="COMPLETED"?{step:"result"}:context?.analysis_dashboard&&status!=="DRAFT"?{step:"analysis"}:{})});
 }
 if(params.get("step")==="finalcheck"&&state&&canReview&&state.payload.mapping_complete){
  const review=(ordinal?:number)=>{
   editPosition.current=null;
   setStep(4);
   setParams({job:String(state.id),step:"review",...(ordinal===undefined?{}:{edit:String(ordinal)})});
   window.scrollTo(0,0);
  };
  return <ImportFinalCheck key={state.id+":"+state.revision} tenant={tenantId} job={state.id}
    revision={state.revision} office={tenantName} name={state.payload.settings.name}
    onEdit={review} onBack={()=>review()} onSaved={onSaved} onBusy={setFinalBusy}/>;
 }
 if(step===4&&canReview&&state){
  const edit=params.get("edit");
  const ordinal=edit&&/^\d+$/.test(edit)?Number(edit):null;
  if(ordinal!==null&&(editPosition.current?.job!==state.id||editPosition.current.ordinal!==ordinal)){
   editPosition.current={job:state.id,ordinal,position:{...emptyReviewPosition(),ordinal}};
  }
  const position=ordinal!==null&&editPosition.current?editPosition.current.position:
   positions.current[state.id]??(positions.current[state.id]=emptyReviewPosition());
  return <ImportReviewWorkspace key={state.id+":"+state.revision+":"+ordinal} tenantId={tenantId} jobId={state.id}
    revision={state.revision} office={tenantName} jobName={state.payload.settings.name} position={position} context={context} register={setReviewForm}
    editingPlan={ordinal!==null} onFinal={finalCheck}
    onBack={ordinal!==null?finalCheck:()=>{setStep(3);setParams({job:String(state.id),step:"analysis"});}}/>;
 }
 const picking=sheets&&!state&&sheetStep;
 const sheetsPath=sheets||state?.source_format==="GOOGLE_SHEET";
 const packageSource=(state?.payload.branch??branch)==="PACKAGE";
 const steps=[
  {label:"Kilde og jobb",disabled:disabled||mappingDirty||locked||googleBusy,open:()=>setStep(0)},
  {label:packageSource?"Pakkekontroll":"Mapping",disabled:!state||disabled,open:()=>setStep(1)},
  {label:"Jobbregler",disabled:!state?.payload.mapping_complete||disabled||mappingDirty||Boolean(context.review_available&&state&&(state.review_started||positions.current[state.id])),open:()=>setStep(2)},
  {label:"Analyse",disabled:!context.analysis_dashboard||!state?.payload.mapping_complete||disabled||dirty,open:()=>{
   setStep(3);setParams({job:String(state?.id),step:"analysis"},{replace:true});
  }},
 ];
 const rail=sheetsPath?[{...steps[0],open:()=>{setSheetStep(false);setStep(0);}},
  {label:"Regneark og faner",disabled:true,open:()=>{}},
  {...steps[1],label:state?steps[1].label:"Kontroll / mapping"},steps[2],steps[3]]:steps;
 const railStep=picking?1:sheetsPath&&step>0?step+1:step;
 const heading=picking?"Velg regneark og faner":["Ny importjobb",packageSource?"Kontroller importpakken":"Kontroller mapping","Jobbregler og massevalg", "Analyse og fremdrift"][step];
 const descriptions=[
  "Velg kilden du vil bruke. Du kontrollerer innholdet før noe lagres i CRM.",
  packageSource?"Se ark og rader før du går videre til jobbregler.":"Kontroller forslagene og avklar kolonner som er tvetydige.",
  "Feltvalg lagres i jobbutkastet. Kontroller oppsummeringen før du starter analysen.",
 ];
 const saveLabel=statusText[status==="saved"&&(mappingDirty||settingsDirty||Object.keys(pendingTags).length)?"idle":status];
 const analysisPanel=context.analysis_available&&state&&<ImportAnalysisPanel key={`${state.id}:${state.revision}`} tenantId={tenantId} jobId={state.id}
    revision={state.revision} office={tenantName} source={sourceLabel} jobName={state.payload.settings.name} inline={step===2}
    reviewStarted={Boolean(state.review_started||positions.current[state.id])}
    onNewJob={()=>setParams({})} dashboard={context.analysis_dashboard} candidates={state.payload.candidates} recentJobs={jobs}
    canOpenJobs={!dirty&&!disabled} canEditImages={state.payload.settings.reviewer_id===userId} onOpenJob={openJob}
    onFinal={canReview&&!dirty&&!disabled?finalCheck:undefined}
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
 if(jobId&&!state)return <p role="status">Henter importjobben …</p>;
 if(history&&!state)return <section className="import-v2 import-flow import-recent-jobs">
  <header className="import-analysis-title"><h1>Importoversikt</h1>
    <button type="button" className="primary-button" disabled={busy} onClick={()=>setHistory(false)}>{dirty?"Tilbake til utkast":"Ny importjobb"}</button>
  </header>
  <section className="panel"><h2>Nylige jobber</h2>
   {dirty&&<p className="meta">Lagre eller forkast utkastet før du åpner en annen jobb.</p>}
   <ImportJobList tenantId={tenantId} office={tenantName} jobs={jobs} onJobs={setJobs} onBusy={setBusy}
    disabled={disabled||dirty} onOpen={openJob}/>
   {dirty&&status!=="unknown"&&<button type="button" className="ghost-button" disabled={disabled} onClick={resetSource}>Forkast utkast</button>}
  </section>
  {editor.managedMode==="shared"&&<LegacyHistory key={tenantId} tenantId={tenantId}/>}
 </section>;
 return <section className={"import-v2 import-flow"+(step===3?" import-flow-overview":"")} aria-label="Import 2.0">
  {step!==3&&<header className="import-page-header">
   {picking&&<p className="import-job-context">Google Sheets</p>}
   {state&&(step===1||step===2)&&<p className="import-job-context">{state.payload.settings.name}</p>}
   <div className="import-panel-heading"><h1>{heading}</h1>
   {picking&&<button type="button" className="ghost-button" disabled={disabled||googleBusy} onClick={()=>setSheetStep(false)}>← Kilde og jobb</button>}
   {step===0&&!state&&!sheets&&(editor.managedMode==="shared"||jobs.length>0||listFailed)&&<button type="button" className="ghost-button" disabled={disabled} onClick={()=>setHistory(true)}>Importoversikt</button>}</div>
   {picking?<p>En kopi av de valgte dataene brukes i denne importjobben.</p>:descriptions[step]&&<p>{descriptions[step]}</p>}
   {state?.source_format==="GOOGLE_SHEET"&&step>0&&<p className="meta">Google Sheets · lagret kopi, versjon {state.source_version}</p>}
  </header>}
  <div className="import-flow-grid">
  {step!==3&&<nav className="panel import-step-rail" aria-label="Opprett import">
   <h2>Opprett import</h2>
   <ol>{rail.map(({label,disabled:unavailable,open},index)=><li key={label}>
    <button type="button" className="import-step-link" disabled={unavailable||index===railStep} aria-current={index===railStep?"step":undefined} onClick={open}>
     <span className="import-step-index" aria-hidden="true">{index<railStep?"✓":index+1}</span>
     <span><strong>{label}</strong><small aria-hidden="true">{index===railStep?"Du er her":index<railStep?"Gjennomført":"Kommer senere"}</small></span>
    </button>
   </li>)}</ol>
   <ImportTip title="Du beholder kontrollen">Valgene lagres i importjobben. Profilene oppdateres når du fullfører importen.</ImportTip>
  </nav>}
  <div className="import-flow-content">
  {error&&step!==0?<p role="alert" className="form-error">{error}</p>:null}
  {status==="unknown"&&pending?<button className="ghost-button" disabled={busy} onClick={()=>void reconcile(pending.id,pending.op)}>Kontroller lagret status</button>:null}
  {status==="stale"&&state?<button className="ghost-button" onClick={()=>void load(state.id)}>Hent siste lagrede utkast</button>:null}
  {step===0&&!state&&!sheets&&(listFailed?
   <p role="alert">Kunne ikke kontrollere inaktive jobber. Åpne «Importoversikt» for å prøve igjen.</p>:
   <ImportExpiryNotice jobs={jobs}/>)}
  {step===0&&!picking&&<ImportSourceStep key={sourceReset} tenantId={tenantId} tenantName={tenantName} context={context} state={state}
   sheets={sheets} onSheets={chooseSheets} choices={choices} office={state?tenantId:jobOffice} branch={branch} format={format} file={file} disabled={disabled||locked||googleBusy}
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
  {step===0&&sheets&&!state&&<ImportSheets context={context} disabled={disabled} picking={picking}
   saving={busy} uncertain={status==="unknown"} onPending={setGoogleBusy}
   copy={sheetCopy} onPick={setSheetStep} onCopy={value=>{setSheetCopy(value);setError(null);createAttempt.current=null;}}
   onTitle={name=>{if(!nameEdited.current){setChoices(previous=>({...previous,name:Array.from(name).slice(0,160).join("")}));clearInputError("name");}}}
   onSave={()=>void create()} error={picking?error??(status==="unknown"?saveLabel:undefined):undefined}/>}
  {step===1&&state&&source&&(packageSource?
   <section className="panel">
    <header className="import-panel-heading"><h2>Kreative Norge-importpakke</h2><span className="import-choice-pill">Struktur kontrollert</span></header>
    <ul className="import-package-sheets">{Object.entries(source.sheets).map(([name,sheet])=><li key={name}>
     <div><strong>✓ {name}</strong><p className="meta">{{AKTØRER:"Aktørprofiler",PERSONER:"Personprofiler",KOBLINGER:"Koblinger mellom personer og aktører",STEDER:"Stedsopplysninger"}[name]}</p></div><span>{sheet.rows_count} rader</span>
    </li>)}</ul>
    <ImportTip>Pakken er ferdig mappet. {state.summary.candidate_problems>0?`${state.summary.candidate_problems} kildeavklaringer følger med til gjennomgangen.`:"Kontroller antallet før du går videre."}</ImportTip>
    <div className="import-step-actions"><span role="status" className="save-status">{saveLabel}</span>
     <button className="primary-button" disabled={disabled||locked} onClick={()=>setStep(2)}>Fortsett til jobbregler</button></div>
   </section>:<ImportMappingStep source={source} context={context} mapping={mapping} selectedSheets={selectedSheets}
    disabled={disabled||locked} complete={mappingComplete}
    issues={checked.issues} total={checked.total} phones={phoneOwners} places={placeOwners}
    resetRules={Boolean(mappingDirty&&(state.payload.rules.length||state.payload.excluded_candidate_keys?.length))}
    onPhone={(sheet,row,owner)=>{
     const assignments={...phoneOwners[sheet]};
     if(owner)assignments[row]=owner;else delete assignments[row];
     setPhoneOwners({...phoneOwners,[sheet]:assignments});setMappingDirty(true);
    }}
    onPlace={(sheet,owner)=>{setPlaceOwners({...placeOwners,[sheet]:owner});setMappingDirty(true);}} status={saveLabel}
    onSheets={sheets=>{setSelectedSheets(sheets);setMappingDirty(true);}}
    onChoice={(sheet,column,value)=>{setMapping(current=>({...current,[sheet]:{...current[sheet],[column]:value}}));setMappingDirty(true);}}
    onSave={()=>{if(!mappingDirty&&state.payload.mapping_complete){setStep(2);return;}void command({kind:"MAPPING",mapping:checked.result}).then(ok=>{if(ok){setMappingDirty(false);setStep(2);}});}}/>)}
  {step===2&&state?<><div className="panel"><h2>Hvem skal reglene gjelde?</h2>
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
   <span className="meta">{scope==="FILTERED"?"Utvalget står fast mens du redigerer reglene.":Object.entries(types).map(([key,label])=>{const count=activeCandidates.filter(c=>c.type===key&&selectedKeys.includes(c.key)).length;return `${count} ${count===1?({actor:"aktør",person:"person",link:"kobling",place:"sted"} as Record<string,string>)[key]:label.toLowerCase()}`;}).join(" · ")}</span>
  </div>
  <details className="import-scope-candidates" open={scope==="MANUAL"?true:undefined}>
  <summary>Vis kandidater i utvalget</summary>
  <div className="import-candidate-scroll" role="region" aria-label="Importkandidater" tabIndex={0}><table><thead><tr>{scope==="MANUAL"?<th>Velg</th>:null}<th>Datatype</th><th>Navn / kilde-ID</th><th>Avklaringer</th></tr></thead><tbody>{visible.map(c=><tr key={c.key} className={selectedKeys.includes(c.key)?"is-selected":""}>{scope==="MANUAL"?<td><input type="checkbox" aria-label={`Velg ${c.source_id}`} checked={manual.includes(c.key)} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>{const keys=e.target.checked?[...manual,c.key]:manual.filter(k=>k!==c.key);void selection({scope:"MANUAL",keys});}}/></td>:null}<td>{types[c.type]}</td><td>{String(c.fields.name??c.fields.full_name??c.fields.original_place_value??c.source_id)} <span className="meta">{c.source_id}</span></td><td>{c.problems.length}</td></tr>)}</tbody></table></div><div className="actions"><button className="ghost-button" disabled={page===0||disabled} onClick={()=>setPage(page-1)}>Forrige 50</button><span>{listedCandidates.length?page*50+1:0}–{Math.min((page+1)*50,listedCandidates.length)} av {listedCandidates.length}</span><button className="ghost-button" disabled={(page+1)*50>=listedCandidates.length||disabled} onClick={()=>setPage(page+1)}>Neste 50</button></div></details></div>
  <div className="import-rule-list">{[["Kategorier og tags",["category","subcategory","editorial_tags","internal_tags"]],["Telefon",["phone_country"]],["Berikelsesnivå",["enrichment"]],["Stedsavklaring",["place_mode"]]].map(([heading,fields])=>{const names=fields as string[];const relevant=scope==="FILTERED"||activeCandidates.some(c=>selectedKeys.includes(c.key)&&(names[0]==="place_mode"?c.type!=="link":["actor","person"].includes(c.type)));return <details key={heading as string} className="panel import-rule-group"><summary><div><strong>{heading as string}</strong><p className="meta">{ruleDescriptions[names[0]][0]}</p></div><span className="meta">{names.map(field=>{const rule=currentRule(field);const effect=state.summary.effects.find(e=>e.field===field&&e.selection_key===state.payload.selection.selection_key);return rule?`${fieldNames[field]}: ${ruleValueLabel(field,rule.value,context)} (${effect?.profiles??effect?.count??0} berørt)`:"";}).filter(Boolean).join(" · ")||ruleDescriptions[names[0]][1]}</span></summary>{!relevant?<p>Gjelder ikke valgt datatype</p>:null}<fieldset disabled={disabled||!relevant}>
  {names[0]==="enrichment"?<EnrichmentCards rule={currentRule("enrichment")} defaultLevel={state.payload.settings.enrichment}
    onChange={value=>void chooseRule("enrichment",value)}/>:<div className="import-v2-fields">{names.map(field=><RuleField key={field} field={field} context={context} parent={parent} rule={currentRule(field)} draft={pendingTags[field]} onDraft={(text,mode)=>{setPendingTags(v=>({...v,[field]:{text,mode}}));setStatus("idle");}} onChange={(value,mode)=>chooseRule(field,value,mode)}/>)}</div>}
  {names[0]==="enrichment"&&<>
    <ImportTip>Bildesøk skjer automatisk når aktøren mangler et godkjent bilde, uavhengig av berikelsesnivå.</ImportTip>
  </>}
  {names[0]==="place_mode"&&<ImportTip>Like stedsverdier kan avklares samlet. Musikkontor endres ikke av stedsvalget.</ImportTip>}
  </fieldset></details>;})}</div>
  <section className="panel import-preflight"><h2>Kontroll før analyse</h2>
  {context.analysis_dashboard&&scope==="MANUAL"&&manual.length>0&&<div className="actions">
   <button type="button" className="ghost-button" disabled={disabled} onClick={()=>void command({kind:"SET_EXCLUSIONS",keys:[...new Set([...(state.payload.excluded_candidate_keys??[]),...manual])]})}>Utelat valgte kandidater</button>
   <button type="button" className="ghost-button" disabled={disabled||!(state.payload.excluded_candidate_keys?.length)} onClick={()=>void command({kind:"SET_EXCLUSIONS",keys:(state.payload.excluded_candidate_keys??[]).filter(key=>!manual.includes(key))})}>Ta med valgte kandidater</button>
  </div>}
  {context.analysis_dashboard&&Boolean(state.payload.excluded_candidate_keys?.length)&&
   <p>{state.payload.excluded_candidate_keys?.length} kandidater er uttrykkelig utelatt.</p>}
  <ImportPreflight state={state} office={tenantName}/>
  {state.summary.applied_effects.length>0
   ?<ul>{state.summary.applied_effects.map((effect,index)=><li key={index}>
    {fieldNames[effect.field]}: {effect.field==="place_mode"?`${effect.place_values} ulike stedsverdier · ${effect.profiles??effect.count} berørte profiler`:`${effect.count} berørt`}
   </li>)}</ul>:<p className="meta">Importens opplysninger og jobbens standardvalg brukes.</p>}
  {!activeCandidates.length&&<p role="alert">Ingen kandidater i kilden. Kontroller innholdet og mappingen.</p>}
  <div className="import-step-actions">
   <span role="status" className="save-status">{saveLabel}</span>
   {analysisPanel??<span className="meta">Analyse er ikke tilgjengelig. Utkastet kan gjenåpnes.</span>}
  </div>
  </section></>:null}
  {(step===3||(!context.analysis_dashboard&&step!==2))&&analysisPanel}
  </div>
  </div>
 </section>;
}

function RuleField({field,context,parent,rule,draft,onDraft,onChange}:{field:string;context:ImportV2Context;parent?:string;rule?:{mode:string;value:unknown};draft?:{text:string;mode:string};onDraft:(text:string,mode:string)=>void;onChange:(value:unknown,mode?:string)=>Promise<boolean>}){
 const tagText=draft?.text??(Array.isArray(rule?.value)?rule.value.join("; "):"");const [mode,setMode]=useState(rule?.mode??"REPLACE");
 useEffect(()=>{setMode(rule?.mode??"REPLACE");},[rule]);
 const value=typeof rule?.value==="string"?rule.value:"";
 if(field==="phone_country")return <ImportCountry label={fieldNames[field]} context={context} value={value} onChange={value=>onChange(value,mode)}/>;
 const options=field==="category"?Object.entries(context.contract?.categories??{}):field==="subcategory"?(context.contract?.subcategories[parent??""]??[]).map(v=>[v,v]):field==="enrichment"?Object.entries(enrichment):[["INDIVIDUAL","Avklar hver stedsopplysning"],["GROUP_EQUAL","Samle like stedsverdier til avklaring"]];
 const pill=({category:"category",subcategory:"subcategory",editorial_tags:"tag",internal_tags:"internal-tag"} as Record<string,string>)[field];
 return <div>{pill&&<span aria-hidden="true" className={"mini-pill "+pill}>{fieldNames[field]}</span>}{pill?<Field label={`Handling for ${fieldNames[field]}`}><select value={mode} onChange={e=>{setMode(e.target.value);if(field.endsWith("tags")){onDraft(tagText,e.target.value);}else if(rule)void onChange(rule.value,e.target.value);}}><option value="ADD">Legg til</option><option value="REPLACE">Erstatt</option><option value="REMOVE">Fjern</option></select></Field>:null}
 {field.endsWith("tags")?<><Field label={fieldNames[field]}><input value={tagText} placeholder="Skill tags med semikolon" onChange={e=>onDraft(e.target.value,mode)}/></Field><div className="tag-row">{tagText.split(";").filter(t=>t.trim()).map((tag,i)=><span key={i} className={field==="internal_tags"?"mini-pill internal-tag":"mini-pill tag"}>{tag.trim()}</span>)}</div></>:<Field label={fieldNames[field]}><select value={value} disabled={field==="subcategory"&&(!parent||!options.length)} onChange={e=>onChange(e.target.value,mode)}><option value="">Ingen endring</option>{options.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>}
 {field==="subcategory"&&!parent?<p className="meta">Velg en etablert hovedkategori for dette utvalget først.</p>:null}
 </div>;
}
