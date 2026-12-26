import {useEffect,useRef,useState} from "react";
import {changeImportRetention,importJobStatusLabel,listImportV2Jobs,type ImportJobSummary} from "../api";

function ownsOpenJob(job:ImportJobSummary){
  return job.is_owner===true&&!["COMPLETED","CANCELLED"].includes(job.status);
}

function deadline(job:ImportJobSummary){
  if(!ownsOpenJob(job)||!job.delete_after)return;
  const date=new Date(job.delete_after);
  if(!Number.isFinite(date.getTime()))return;
  return date.toLocaleString("nb-NO",{dateStyle:"long",timeStyle:"short",timeZone:"Europe/Oslo"});
}

export function ImportExpiryNotice({jobs}:{jobs:ImportJobSummary[]}){
  const warnings=jobs.filter(deadline);
  if(!warnings.length)return null;
  const first=warnings.reduce((a,b)=>Date.parse(a.delete_after!)<=Date.parse(b.delete_after!)?a:b);
  return <aside role="status" className="panel import-expiry-notice">
    <strong>{warnings.length===1?"Én jobb har vært inaktiv i 90 dager":warnings.length+" jobber har vært inaktive i 90 dager"}</strong>
    <p>Gå til «Importoversikt» og velg «Gjenoppta» for å beholde arbeidet.
      Fristen for «{first.name}» er {deadline(first)}.</p>
  </aside>;
}

type Props={
  tenantId:number;office:string;jobs:ImportJobSummary[];disabled:boolean;
  onOpen:(id:number)=>void;onBusy:(busy:boolean)=>void;onJobs:(jobs:ImportJobSummary[])=>void;
};

export function ImportJobList({tenantId,office,jobs,disabled,onOpen,onBusy,onJobs}:Props){
  const [checking,setChecking]=useState(true);
  const [reload,setReload]=useState(0);
  const [unavailable,setUnavailable]=useState(false);
  const [confirmation,setConfirmation]=useState<ImportJobSummary>();
  const [message,setMessage]=useState("");
  const dialog=useRef<HTMLDialogElement>(null);
  const sending=useRef(false);
  const active=useRef(false);

  useEffect(()=>{
    active.current=true;
    let current=true;
    setChecking(true);
    void listImportV2Jobs(tenantId).then(({jobs:latest})=>{
      if(current){onJobs(latest);setUnavailable(false);}
    }).catch(()=>{if(current)setUnavailable(true);}).finally(()=>{if(current)setChecking(false);});
    return ()=>{current=false;active.current=false;};
  },[tenantId,onJobs,reload]);

  useEffect(()=>{if(confirmation)dialog.current?.showModal();},[confirmation]);

  const locked=disabled||checking||unavailable;
  async function change(job:ImportJobSummary,action:"resume"|"cancel"){
    if(locked||sending.current||!ownsOpenJob(job))return;
    if(action==="cancel"&&confirmation!==job)return;
    if(action==="resume"&&!deadline(job))return;
    sending.current=true;
    onBusy(true);
    setMessage("Kontrollerer lagret status …");
    dialog.current?.close();
    setConfirmation(undefined);
    try{
      // Always read the current list. A lost response must never trigger another POST.
      let acknowledged=false;
      try{
        const response=await changeImportRetention(tenantId,job.id,action,job.revision);
        acknowledged=response.status===(action==="cancel"?"CANCELLED":"DRAFT");
      }catch{ /* A fresh list also covers a changed revision or revoked access. */ }
      if(!active.current)return;
      const {jobs:latest}=await listImportV2Jobs(tenantId);
      if(!active.current)return;
      onJobs(latest);
      const current=latest.find(row=>row.id===job.id);
      const cancelled=current?.status==="CANCELLED";
      if(cancelled)setMessage("Importjobben er avbrutt.");
      else if(action==="resume"&&current&&ownsOpenJob(current)&&!current.delete_after)
        setMessage("Jobben er aktiv igjen. Velg «Fortsett» for å åpne den.");
      else setMessage(acknowledged?"Jobben har endret seg. Kontroller den oppdaterte listen.":"Endringen kunne ikke bekreftes. Kontroller den oppdaterte listen.");
    }catch{
      if(active.current){setUnavailable(true);setMessage("");}
    }finally{
      sending.current=false;
      if(active.current)onBusy(false);
    }
  }

  if(unavailable)return <div>
    <p role="alert">Kunne ikke kontrollere jobbene. Hent oppdatert status før du fortsetter.</p>
    <button type="button" className="ghost-button" disabled={checking} onClick={()=>setReload(value=>value+1)}>Hent lagret status</button>
  </div>;
  return <>
    {message&&<p role="status">{message}</p>}
    {checking?<p role="status">Henter jobber …</p>:!jobs.length?<p className="meta">Ingen nye importjobber for dette kontoret.</p>:null}
    <ul>{[...jobs].sort((a,b)=>Number(Boolean(deadline(b)))-Number(Boolean(deadline(a)))).map(job=>{
      const expires=deadline(job);
      return <li key={job.id} className="import-history-row">
        <div><strong>{job.name}</strong><span className="meta">{office} · {importJobStatusLabel(job.status)}</span>
          {expires&&<p className="import-expiry">Inaktiv i 90 dager. Gjenoppta innen {expires} for å unngå at arbeidsdataene slettes.</p>}
        </div>
        {job.status!=="CANCELLED"&&<div className="import-history-actions">
          {expires?<button type="button" className="primary-button" disabled={locked} aria-label={`Gjenoppta ${job.name}`}
            onClick={()=>void change(job,"resume")}>Gjenoppta</button>:
            <button type="button" className="ghost-button" disabled={locked} aria-label={`Åpne ${job.name}`}
              onClick={()=>onOpen(job.id)}>{job.status==="COMPLETED"?"Se resultat":"Fortsett"}</button>}
          {ownsOpenJob(job)&&<button type="button" className="ghost-button import-cancel" disabled={locked}
            aria-label={`Avbryt jobb ${job.name}`} onClick={()=>setConfirmation(job)}>Avbryt jobb</button>}
        </div>}
      </li>;
    })}</ul>
    <dialog ref={dialog} className="confirm-modal import-cancel-dialog" aria-labelledby="import-cancel-title"
      aria-describedby="import-cancel-details" onClose={()=>setConfirmation(undefined)}>
      <h2 id="import-cancel-title">Avbryte «{confirmation?.name}»?</h2>
      <p id="import-cancel-details">Du kan ikke gjenoppta jobben etterpå. Arbeidsdataene slettes etter 30 dager.
        Eksisterende CRM-profiler og bilder i bruk beholdes.</p>
      <div className="actions">
        <button type="button" className="ghost-button" onClick={()=>dialog.current?.close()}>Behold jobben</button>
        <button type="button" className="primary-button" disabled={locked} onClick={()=>confirmation&&void change(confirmation,"cancel")}>Ja, avbryt jobb</button>
      </div>
    </dialog>
  </>;
}
