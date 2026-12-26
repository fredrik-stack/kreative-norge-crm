import {useState} from "react";
import {priorDetail, priorJobs, priorReport, type PriorDetail, type PriorJob} from "../api";

const status:Record<string,string>={DRAFT:"Utkast",UPLOADED:"Lastet opp",PARSED:"Lest",PREVIEW_READY:"Forhåndsvisning klar",
  AWAITING_REVIEW:"Ventet på gjennomgang",COMMITTING:"Lagring startet",COMPLETED:"Fullført",CANCELLED:"Avbrutt",FAILED:"Mislyktes"};
const date=(value:string)=>new Date(value).toLocaleString("nb-NO");
function Entry({job,tenant}:{job:PriorJob;tenant:number}) {
  const [detail,setDetail]=useState<PriorDetail|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState(false);
  async function load(after:number){
    setBusy(true);
    setError(false);
    try{
      const page=await priorDetail(tenant,job.id,after);
      setDetail({...page,rows:[...(detail?.rows??[]),...page.rows]});
    }catch{setDetail(null);setError(true);}
    finally{setBusy(false);}
  }
  return <details onToggle={event=>{if(event.currentTarget.open&&!detail&&!busy)void load(0);}}>
    <summary>{job.name||`Import ${job.id}`} · {status[job.status]??job.status} · {date(job.created_at)}</summary>
    <p>{job.row_count} rader · Sist endret {date(job.updated_at)}{job.committed_at&&` · Lagret ${date(job.committed_at)}`}</p>
    <p>{job.source_available?"Kildefil registrert":"Kildefilen er ikke tilgjengelig."}</p>
    {busy&&<p role="status">Henter historikk …</p>}
    {error&&<p role="alert">Kunne ikke hente oppføringene. Lukk og åpne på nytt.</p>}
    {detail&&<>
      <p>
        {job.preview_available&&<a href={priorReport(tenant,job.id,"preview")}>Tidligere forhåndsvisning</a>}{" "}
        {job.error_available&&<a href={priorReport(tenant,job.id,"errors")}>Tidligere feilrapport</a>}{" "}
        {job.row_count>0&&<a href={priorReport(tenant,job.id,"issues")}>Last ned avvik fra lagrede rader</a>}
      </p>
      {Object.keys(detail.summary).length>0&&<details><summary>Opprinnelig oppsummering</summary><pre>{JSON.stringify(detail.summary,null,2)}</pre></details>}
      {detail.rows.map(row=><details key={row.id}><summary>Rad {row.row_number} · {row.row_status}</summary>
        <pre>{JSON.stringify(row,null,2)}</pre></details>)}
      {detail.next!==null&&<button type="button" className="ghost-button" disabled={busy} onClick={()=>void load(detail.next!)}>Flere rader</button>}
    </>}
  </details>;
}
export function LegacyHistory({tenantId}:{tenantId:number}){
  const [list,setList]=useState<PriorJob[]|null>(null);
  const [error,setError]=useState(false);
  const [busy,setBusy]=useState(false);
  async function load(){
    setBusy(true);setError(false);
    try{setList(await priorJobs(tenantId));}catch{setError(true);}
    finally{setBusy(false);}
  }
  return <details className="panel import-history" onToggle={event=>{if(event.currentTarget.open&&!list&&!busy)void load();}}>
    <summary>Tidligere importhistorikk</summary>
    {busy&&<p role="status">Henter historikk …</p>}
    {error&&<p role="alert">Kunne ikke hente historikken. Lukk og åpne på nytt.</p>}
    {list&&<p>{list.length? "Jobbene viser opprinnelig status og kan ikke gjenopptas.":"Ingen tidligere jobber for dette kontoret."}</p>}
    {list?.map(job=><Entry key={job.id} job={job} tenant={tenantId}/>)}
  </details>;
}
