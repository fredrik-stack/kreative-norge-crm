import {useCallback,useEffect,useRef,useState} from "react";
import {useSearchParams} from "react-router-dom";
import {ImportReviewWorkspace,emptyReviewPosition,type ImportReviewPosition} from "../components/ImportReviewWorkspace";
import {ImportAnalysisPanel} from "../components/ImportAnalysisPanel";
import {Field} from "../components/Field";
import {useEditor} from "../context/EditorContext";
import type {ManagedForm} from "./ManagedProfilesPage";
import {ApiError,importJobStatusLabel,getImportV2Context,listImportV2Jobs,readImportV2,importV2Source,createImportV2,saveImportV2,readBackImportV2,readBackImportV2Create,importV2Download,type ImportV2Context,type ImportV2Mapping,type ImportV2Selection,type ImportV2Settings,type ImportV2Source,type ImportV2State} from "../api";

type SaveStatus="idle"|"saving"|"saved"|"failed"|"unknown"|"stale";
const statusText:Record<SaveStatus,string>={idle:"Ikke lagret",saving:"Lagrer …",saved:"Lagret",failed:"Kunne ikke lagre",unknown:"Lagringsutfallet er ukjent – kontroller før du fortsetter.",stale:"Utkastet er endret i en annen fane. Hent siste lagrede utkast."};
const types:Record<string,string>={actor:"Aktører",person:"Personer",link:"Koblinger",place:"Steder"};
const fieldNames:Record<string,string>={category:"Hovedkategori",subcategory:"Underkategori",editorial_tags:"Redaksjonelle tags",internal_tags:"Interne tags",phone_country:"Telefonland",enrichment:"Berikelsesnivå",place_mode:"Stedsavklaring"};
const enrichment:Record<string,string>={NONE:"Ingen ekstern berikelse",TARGETED:"Målrettet ekstern berikelse",EXTENDED:"Utvidet beriket søk"};
const filterNames:Record<string,string>={MISSING_CATEGORY:"Mangler hovedkategori",MISSING_SUBCATEGORY:"Mangler relevant underkategori",PHONE_COUNTRY:"Telefon uten avklart land"};
const errorText=(error:unknown)=>error instanceof ApiError&&error.data&&typeof error.data==="object"&&"code"in error.data?String(error.data.code):"Kontroller forbindelsen og prøv å hente lagret status.";

export function ImportV2Page({tenantId,userId,register}:{tenantId:number;userId:number|null;register:(form:ManagedForm|null)=>void}){
 const editor=useEditor();const [params,setParams]=useSearchParams();const jobId=Number(params.get("job"))||null;
 const routeStep=useRef(params.get("step"));routeStep.current=params.get("step");
 const [context,setContext]=useState<ImportV2Context|null>(null);const [state,setState]=useState<ImportV2State|null>(null);const stateRef=useRef(state);stateRef.current=state;
 const [source,setSource]=useState<ImportV2Source|null>(null);const [jobs,setJobs]=useState<{id:number;name:string;revision:number;status:string}[]>([]);
 const [choices,setChoices]=useState<ImportV2Settings>({name:"",reviewer_id:0,phone_country:"",enrichment:"NONE"});
 const [jobOffice,setJobOffice]=useState(0);
 const [file,setFile]=useState<File|null>(null);const [branch,setBranch]=useState("PACKAGE");const [format,setFormat]=useState("XLSX");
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
 });setState(value);stateRef.current=value;setChoices(value.payload.settings);setJobOffice(tenantId);setSettingsDirty(false);setStatus("saved");setError(null);setPending(null);},[tenantId]);
 const load=useCallback(async(id:number)=>{const gen=++generation.current;stateRef.current=null;setState(null);setSource(null);setFile(null);setPending(null);setMappingDirty(false);setSettingsDirty(false);setPendingTags({});setBusy(true);try{const [value,details]=await Promise.all([readImportV2(tenantId,id),importV2Source(tenantId,id)]);if(gen===generation.current){accept(value);setSource(details);setSelectedSheets(Object.keys(details.sheets));setMappingDirty(false);setStep(value.payload.mapping_complete&&routeStep.current==="review"?4:routeStep.current==="analysis"&&value.payload.mapping_complete?3:1);setPage(0);
  const choices:Record<string,Record<string,string>>={};for(const [sheet,rows]of Object.entries(details.suggestions)){choices[sheet]={};for(const row of rows)choices[sheet][row.column]=row.target?row.target.join("."):"";}
  for(const [sheet,saved]of Object.entries(value.payload.mapping)){choices[sheet]={};for(const [target,fields]of Object.entries(saved.entities))for(const [field,column]of Object.entries(fields))choices[sheet][column]=target+"."+field;for(const column of saved.ignored)choices[sheet][column]="IGNORE";for(const column of saved.deferred)choices[sheet][column]="DEFER";}
  setMapping(choices);setManual(value.payload.selection.scope==="MANUAL"?value.payload.selection.target_keys??[]:[]);if(Object.keys(value.payload.mapping).length)setSelectedSheets(Object.keys(value.payload.mapping));
 }}catch(e){if(gen===generation.current){setError(errorText(e));setStatus("failed");}}finally{if(gen===generation.current)setBusy(false);}},[tenantId,accept]);
 useEffect(()=>{if(jobId)void load(jobId);else{generation.current++;stateRef.current=null;setState(null);setSource(null);setFile(null);setJobOffice(0);setChoices({name:"",reviewer_id:0,phone_country:"",enrichment:"NONE"});setBusy(false);setPending(null);setError(null);setPendingTags({});setMappingDirty(false);setSettingsDirty(false);setStatus("idle");setStep(0);}},[jobId,load]);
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
 async function create(){
  if(writing.current||disabled||!file||!choices.name.trim()||!choices.reviewer_id||jobOffice!==tenantId)return false;
  const op=crypto.randomUUID(),gen=generation.current;const data=new FormData();data.set("operation_id",op);data.set("target_tenant_id",String(jobOffice));data.set("file",file);data.set("format",format);data.set("branch",branch);data.set("settings",JSON.stringify(choices));
  writing.current=true;setBusy(true);setStatus("saving");setPending({id:null,op});setError(null);
  try{const value=await createImportV2(tenantId,data);if(gen===generation.current){accept(value);setFile(null);setParams({job:String(value.id)});}return true;}
  catch(e){if(gen!==generation.current)return false;setError(errorText(e));if(e instanceof ApiError&&e.status<500){setStatus("failed");setPending(null);return false;}return await reconcile(null,op);}
  finally{writing.current=false;if(gen===generation.current)setBusy(false);}
 }
 const dirty=Object.keys(pendingTags).length>0||(!state&&Boolean(file||choices.name||jobOffice))||mappingDirty||settingsDirty||status==="unknown"||status==="stale";
 const savePending=useRef(async()=>false);savePending.current=async()=>{
  if(!state)return create();
  if(Object.keys(pendingTags).length&&!await flushTags())return false;
  if(mappingDirty){if(!mappingComplete){setStatus("failed");setError("Velg tolkning eller utelatelse for hver kolonne før mapping lagres.");return false;}const ok=await command({kind:"MAPPING",mapping:buildMapping()});if(!ok)return false;setMappingDirty(false);}
  if(settingsDirty)return command({kind:"SETTINGS",settings:choices});
  return status!=="unknown"&&status!=="stale";
 };
 const discard=useRef(()=>{});discard.current=()=>{if(state)void load(state.id);else{setFile(null);setJobOffice(0);setChoices({name:"",reviewer_id:0,phone_country:"",enrichment:"NONE"});setStatus("idle");}setMappingDirty(false);setSettingsDirty(false);setPendingTags({});};
 useEffect(()=>{register(step===4?reviewForm:{dirty,saving:busy,save:()=>savePending.current(),discard:()=>discard.current()});return()=>register(null);},[register,dirty,busy,step,reviewForm]);
 const activeCandidates=state?.payload.candidates??[];const selectedKeys=state?.payload.selection.target_keys??[];
 const selectionScope=state?.payload.selection.scope;
 const listedCandidates=selectionScope==="FILTERED"||selectionScope==="TYPE"?activeCandidates.filter(c=>selectedKeys.includes(c.key)):activeCandidates;
 const visible=listedCandidates.slice(page*50,(page+1)*50);
 const counts=state?.summary.counts;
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
    revision={state.revision} office={tenantName} position={position} context={context} register={setReviewForm}
    onBack={()=>{setStep(3);setParams({job:String(state.id),step:"analysis"});}}/>;
 }
 return <section className="import-v2" aria-label="Import 2.0">
  <header className="profile-header"><div><h1>Import 2.0</h1><p className="meta">Kilde og jobb → Kontroll eller mapping → Jobbregler → Analyse → Review → Sluttkontroll → Resultat</p></div><span role="status" className="save-status">{statusText[status==="saved"&&Object.keys(pendingTags).length?"idle":status]}</span></header>
  {error?<p role="alert" className="form-error">{error}</p>:null}
  {status==="unknown"&&pending?<button className="ghost-button" disabled={busy} onClick={()=>void reconcile(pending.id,pending.op)}>Kontroller lagret status</button>:null}
  {status==="stale"&&state?<button className="ghost-button" onClick={()=>void load(state.id)}>Hent siste lagrede utkast</button>:null}
  <nav className="actions" aria-label="Importsteg"><button className="ghost-button" disabled={disabled||mappingDirty} aria-current={step===0?"step":undefined} onClick={()=>setStep(0)}>Kilde og jobb</button><button className="ghost-button" disabled={!state||disabled} aria-current={step===1?"step":undefined} onClick={()=>setStep(1)}>{state?.payload.branch==="PACKAGE"?"Kontroll":"Mapping"}</button><button className="ghost-button" disabled={!state?.payload.mapping_complete||disabled||mappingDirty||Boolean(context.review_available&&state&&(state.review_started||positions.current[state.id]))} aria-current={step===2?"step":undefined} onClick={()=>setStep(2)}>Jobbregler</button>{context.analysis_dashboard&&<button type="button" className="ghost-button"
   disabled={!state?.payload.mapping_complete||disabled||dirty} aria-current={step===3?"step":undefined}
   onClick={()=>{setStep(3);setParams({job:String(state?.id),step:"analysis"},{replace:true});}}>Analyse</button>}</nav>
  {step===0?<div className="panel"><h2>Jobb og fil</h2><div className="import-v2-fields">
   <Field label="Jobbnavn" required><input value={choices.name} disabled={disabled} onChange={e=>{setChoices({...choices,name:e.target.value});setSettingsDirty(Boolean(state));}} onBlur={()=>{if(state&&settingsDirty)void command({kind:"SETTINGS",settings:choices});}}/></Field>
   <Field label="Musikkontor" required><select value={state?tenantId:jobOffice||""} disabled={disabled||Boolean(state)} onChange={e=>setJobOffice(Number(e.target.value))}><option value="">Velg jobbens Musikkontor</option><option value={tenantId}>{tenantName}</option></select><span className="meta">Velg et annet autorisert arbeidskontor i menyen før du oppretter jobben.</span></Field>
   <Field label="Ansvarlig reviewer" required><select value={choices.reviewer_id||""} disabled={disabled} onChange={e=>{const next={...choices,reviewer_id:Number(e.target.value)};setChoices(next);if(state){setSettingsDirty(true);void command({kind:"SETTINGS",settings:next});}}}><option value="">Velg reviewer</option>{context.reviewers?.map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select></Field>
   <Field label="Telefonland"><select value={choices.phone_country} disabled={disabled} onChange={e=>{const next={...choices,phone_country:e.target.value};setChoices(next);if(state){setSettingsDirty(true);void command({kind:"SETTINGS",settings:next});}}}><option value="">Ikke avklart</option>{context.countries?.map(c=><option key={c}>{c}</option>)}</select></Field>
   <Field label="Profilberikelse"><select value={choices.enrichment} disabled={disabled} onChange={e=>{const next={...choices,enrichment:e.target.value};setChoices(next);if(state){setSettingsDirty(true);void command({kind:"SETTINGS",settings:next});}}}>{Object.entries(enrichment).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></Field>
  </div><p>Legg eksisterende profiler til {tenantName}. Dette er en egen tilknytning. Profilenes opplysninger og bilde beholdes.</p><p className="meta">Tilknytninger og profilendringer utføres først ved senere fullføring. Bildeløpet finner fortsatt kandidater når et godt bilde mangler, uavhengig av profilberikelse.</p>
  {!state?<><Field label="Kilde"><select value={branch} disabled={disabled} onChange={e=>{setBranch(e.target.value);setFormat(e.target.value==="PACKAGE"||e.target.value==="CHECKIN"?"XLSX":"CSV");}}><option value="PACKAGE">Kreative Norge-importpakke</option><option value="CUSTOM">Egen CSV eller XLSX</option><option value="CHECKIN">Checkin-Excel</option></select></Field>{branch==="CUSTOM"?<Field label="Filformat"><select value={format} disabled={disabled} onChange={e=>setFormat(e.target.value)}><option>CSV</option><option>XLSX</option></select></Field>:null}
   <Field label="Importfil" required><input type="file" accept={format==="CSV"?".csv":".xlsx"} disabled={disabled} onChange={e=>setFile(e.target.files?.[0]??null)}/></Field><div className="actions"><a href={importV2Download(tenantId,"template")}>Last ned standardmal</a><a href={importV2Download(tenantId,"prompt")}>Last ned siste KI-prompt</a></div><p className="meta">Mal, prompt og validering bruker {context.contract?.version}. Bevar kilder og tomme felt; kontroller KI-generert innhold.</p><button className="primary-button" disabled={disabled||!file||!choices.name.trim()||!choices.reviewer_id||jobOffice!==tenantId} onClick={()=>void create()}>Lagre kilde og fortsett</button>
  </>:<><p>Kildesnapshot v{state.source_version}: {state.source_format}. Tilgjengelighet: {state.source_availability}.</p><button className="primary-button" disabled={disabled||settingsDirty} onClick={()=>setStep(1)}>Fortsett til {state.payload.branch==="PACKAGE"?"kontroll":"mapping"}</button></>}
  {!state&&jobs.length?<><h2>{context.analysis_dashboard?"Nylige jobber":"Lagrede importjobber"}</h2><ul>{jobs.map(job=><li key={job.id}><button className="ghost-button" disabled={disabled||dirty} onClick={()=>setParams({job:String(job.id),...(context.analysis_dashboard&&job.status!=="DRAFT"?{step:"analysis"}:{})})}>{job.name} · {context.analysis_dashboard?importJobStatusLabel(job.status):`utkast v${job.revision}`}</button></li>)}</ul></>:null}
  </div>:null}
  {step===1&&state?<div className="panel"><h2>{state.payload.branch==="PACKAGE"?"Kontroller importpakken":"Mapping"}</h2>
   {state.payload.branch==="PACKAGE"?<><p>Standard importpakke hopper over mapping fordi feltene allerede er koblet.</p><p>{context.contract?.version} · {Object.entries(counts??{}).map(([k,v])=>`${v} ${types[k]}`).join(" · ")}</p><p>{state.summary.candidate_problems} kildeavklaringer bevart for senere review. Ingen identitet, kontakt, sted eller publisering er godkjent.</p><button className="primary-button" disabled={disabled} onClick={()=>setStep(2)}>Fortsett til jobbregler</button></>:<>
   <p>Velg ark og tolkning. Hvert CRM-felt kan bare få én kildekolonne. Originale kolonnenavn og verdier bevares. Region erstatter ikke et faktisk kildenavn som «Distrikt».</p>
   {source&&Object.entries(source.suggestions).map(([sheet,rows])=><section key={sheet}><label><input type="checkbox" checked={selectedSheets.includes(sheet)} disabled={disabled} onChange={e=>{setSelectedSheets(e.target.checked?[...selectedSheets,sheet]:selectedSheets.filter(s=>s!==sheet));setMappingDirty(true);}}/>{sheet} · {source.sheets[sheet].rows_count} rader</label>{selectedSheets.includes(sheet)?rows.map(row=><details key={row.column} className="import-mapping-row"><summary>{row.column} · {mapping[sheet]?.[row.column]?mapping[sheet][row.column]==="IGNORE"?"Utelatt":mapping[sheet][row.column]==="DEFER"?"Velg for hver oppføring":mapping[sheet][row.column]:"Krever valg"}</summary><p className="meta">Eksempel: {row.samples.join(" · ")||"Ingen verdier"}</p><Field label={`Tolk ${row.column}`}><select value={mapping[sheet]?.[row.column]??""} disabled={disabled} onChange={e=>{setMapping({...mapping,[sheet]:{...mapping[sheet],[row.column]:e.target.value}});setMappingDirty(true);}}><option value="">Krever valg</option><option value="IGNORE">Ignorer kolonnen</option><option value="DEFER">Velg for hver oppføring i review</option>{Object.entries(context.contract?.sheets??{}).map(([target,fields])=><optgroup key={target} label={target}>{fields.map(field=><option key={field} value={target+"."+field}>{fieldNames[field]??field}</option>)}</optgroup>)}</select></Field></details>):null}</section>)}
   <p className="meta">Mobil / kontor bestemmer aldri eier fra nummerets utseende. Stedsverdier og tvetydige personnavn kan beholdes til review. Mapping publiserer ingenting.</p>
   <button className="primary-button" disabled={disabled||!mappingComplete} onClick={()=>{void command({kind:"MAPPING",mapping:buildMapping()}).then(ok=>{if(ok){setMappingDirty(false);setStep(2);}});}}>Bekreft mapping og fortsett</button></>}
  </div>:null}
  {step===2&&state?<><div className="panel"><h2>Hvem skal reglene gjelde</h2><div className="import-v2-fields"><Field label="Omfang"><select value={scope} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>selection({scope:e.target.value,type:"actor",filter:"MISSING_CATEGORY",keys:manual})}><option value="ALL">Hele importjobben</option><option value="TYPE">Aktuell datatype</option><option value="FILTERED">Filtrerte kandidater</option><option value="MANUAL">Manuelt utvalg</option></select></Field>
   {scope==="TYPE"||scope==="FILTERED"?<Field label="Datatype"><select value={state.payload.selection.type??"actor"} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>selection({scope,type:e.target.value,filter:state.payload.selection.filter??"MISSING_CATEGORY"})}>{Object.entries(types).filter(([key])=>scope!=="FILTERED"||["actor","person"].includes(key)).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>:null}
   {scope==="FILTERED"?<Field label="Filter før analyse"><select value={state.payload.selection.filter??"MISSING_CATEGORY"} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>selection({scope,type:state.payload.selection.type,filter:e.target.value})}>{Object.entries(filterNames).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></Field>:null}
  </div><p role="status">{state.summary.selection_count} treff i hele jobben. Utvalget står fast under feltredigering.</p><p className="meta">{scope==="FILTERED"?filterNames[state.payload.selection.filter??""]:"Hvert feltvalg gjelder bare relevante datatyper i utvalget."} {!context.analysis_dashboard&&"Ingen matching er utført. "}Null treff gir null effekt.</p>
  <div className="import-candidate-scroll" role="region" aria-label="Importkandidater" tabIndex={0}><table><thead><tr>{scope==="MANUAL"?<th>Velg</th>:null}<th>Datatype</th><th>Navn / kilde-ID</th><th>Avklaringer</th></tr></thead><tbody>{visible.map(c=><tr key={c.key} className={selectedKeys.includes(c.key)?"is-selected":""}>{scope==="MANUAL"?<td><input type="checkbox" aria-label={`Velg ${c.source_id}`} checked={manual.includes(c.key)} disabled={disabled||Object.keys(pendingTags).length>0} onChange={e=>{const keys=e.target.checked?[...manual,c.key]:manual.filter(k=>k!==c.key);setManual(keys);selection({scope:"MANUAL",keys});}}/></td>:null}<td>{types[c.type]}</td><td>{String(c.fields.name??c.fields.full_name??c.fields.original_place_value??c.source_id)} <span className="meta">{c.source_id}</span></td><td>{c.problems.length}</td></tr>)}</tbody></table></div><div className="actions"><button className="ghost-button" disabled={page===0||disabled} onClick={()=>setPage(page-1)}>Forrige 50</button><span>{listedCandidates.length?page*50+1:0}–{Math.min((page+1)*50,listedCandidates.length)} av {listedCandidates.length}</span><button className="ghost-button" disabled={(page+1)*50>=listedCandidates.length||disabled} onClick={()=>setPage(page+1)}>Neste 50</button></div></div>
  <div className="panel"><h2>Jobbregler</h2>{[["Kategorier og tags",["category","subcategory","editorial_tags","internal_tags"]],["Telefon",["phone_country"]],["Berikelsesnivå",["enrichment"]],["Stedsavklaring",["place_mode"]]].map(([heading,fields])=>{const names=fields as string[];const relevant=scope==="FILTERED"||activeCandidates.some(c=>selectedKeys.includes(c.key)&&(names[0]==="place_mode"?c.type!=="link":["actor","person"].includes(c.type)));return <details key={heading as string} className="import-rule-group"><summary>{heading as string} <span className="meta">{names.map(field=>{const rule=currentRule(field);const effect=state.summary.effects.find(e=>e.field===field&&e.selection_key===state.payload.selection.selection_key);return rule?`${fieldNames[field]}: ${Array.isArray(rule.value)?rule.value.join(", "):String(rule.value)} (${effect?.count??0} berørt)`:"";}).filter(Boolean).join(" · ")}</span></summary>{!relevant?<p>Gjelder ikke valgt datatype</p>:null}<fieldset disabled={disabled||!relevant}><div className="import-v2-fields">{names.map(field=><RuleField key={field} field={field} context={context} parent={parent} rule={currentRule(field)} draft={pendingTags[field]} onDraft={(text,mode)=>{setPendingTags(v=>({...v,[field]:{text,mode}}));setStatus("idle");}} onChange={(value,mode)=>chooseRule(field,value,mode)}/>)}</div></fieldset></details>;})}</div>
  <div className="panel"><h2>Kontroll før analyse</h2>
  {context.analysis_dashboard&&scope==="MANUAL"&&manual.length>0&&<div className="actions">
   <button type="button" className="ghost-button" disabled={disabled} onClick={()=>void command({kind:"SET_EXCLUSIONS",keys:[...new Set([...(state.payload.excluded_candidate_keys??[]),...manual])]})}>Utelat valgte kandidater</button>
   <button type="button" className="ghost-button" disabled={disabled||!(state.payload.excluded_candidate_keys?.length)} onClick={()=>void command({kind:"SET_EXCLUSIONS",keys:(state.payload.excluded_candidate_keys??[]).filter(key=>!manual.includes(key))})}>Ta med valgte kandidater</button>
  </div>}
  {context.analysis_dashboard&&Boolean(state.payload.excluded_candidate_keys?.length)&&<p>{state.payload.excluded_candidate_keys?.length} kandidater er uttrykkelig utelatt.</p>}<p>{tenantName} gjelder hele jobben. {state.summary.selection_count} kandidater i valgt omfang.</p>{state.summary.applied_effects.length?<ul>{state.summary.applied_effects.map((e,i)=><li key={i}>{fieldNames[e.field]}: {e.count} berørt{e.field==="place_mode"?` · ${e.place_values} ulike stedsverdier`:""}</li>)}</ul>:<p>Ingen jobbregel har anvendt effekt.</p>}<p className="meta">Manglende bildekandidater skal finnes uavhengig av profilberikelse. Ingen automatisk godkjenning, tilknytning eller publisering.</p>{!context.analysis_available&&<><button className="primary-button" disabled>Start analyse</button><p>Analyse følger i 7B. Utkastet kan lagres og gjenåpnes nå.</p></>}</div></>:null}
  {context.analysis_available&&state&&(!context.analysis_dashboard||step>=2)&&<ImportAnalysisPanel key={`${state.id}:${state.revision}`} tenantId={tenantId} jobId={state.id}
    revision={state.revision} dashboard={context.analysis_dashboard} candidates={state.payload.candidates} recentJobs={jobs}
    canOpenJobs={!dirty&&!disabled} canEditImages={state.payload.settings.reviewer_id===userId} onOpenJob={id=>{if(!dirty&&!disabled)setParams({job:String(id),step:"analysis"});}}
    onAnalysisStarted={()=>{if(context.analysis_dashboard){
      setJobs(previous=>previous.map(job=>job.id===state.id?{...job,status:"ANALYSIS_RECORDED"}:job));
      setStep(3);setParams({job:String(state.id),step:"analysis"},{replace:true});
    }}}
    onOpenReview={context.review_available&&state.payload.settings.reviewer_id===userId&&!dirty&&!disabled
      ?()=>{setStep(4);setParams({job:String(state.id),step:"review"});} : undefined}
    reviewMode={context.review_available}
    canStart={(step===2||step===3)&&!disabled&&!dirty&&state.source_availability==="READY"&&state.payload.candidates.length>0}/>}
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
