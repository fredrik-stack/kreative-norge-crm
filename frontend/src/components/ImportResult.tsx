import {useEffect,useRef,useState} from "react";
import {Link} from "react-router-dom";
import {
  deliverImportResult, getImportResult, importReportUrl, readImportReport,
  type ImportCompletionReceipt, type ImportFinalRow,
} from "../api";
import {ContactValues,HiddenContacts,publicEffect,publicName} from "./ImportPublicCheck";
import {actionLabels} from "./importCompletionLabels";
import "./ImportCompletion.css";

function Totals({receipt}:{receipt:ImportCompletionReceipt}) {
  const {profiles,counts}=receipt;
  const count=(kind:string,created:boolean)=>profiles.filter(p=>p.kind===kind&&p.created===created).length;
  const figures=[
    ["Nye aktører",count("actor",true)],["Eksisterende aktører",count("actor",false)],
    ["Nye personer",count("person",true)],["Eksisterende personer",count("person",false)],
    ["Koblinger",counts.approved_links],["Stedsavklaringer",counts.approved_places],

  ] as const;
  return <div className="import-final-metrics">{figures.map(([title,value])=>
    value!==undefined&&<div className="panel" key={title}><strong>{value}</strong><span className="meta">{title}</span></div>)}</div>;
}

function Report({tenant,job}:{tenant:number;job:number}) {
  const [rows,setRows]=useState<ImportFinalRow[]>();
  const [error,setError]=useState(false);
  const [loading,setLoading]=useState(false);
  async function read(){
    setLoading(true);setError(false);
    try{
      const result=await readImportReport(tenant,job);
      if(result.job_id!==job||!Array.isArray(result.rows))throw new Error();
      setRows(result.rows);
    }catch{setError(true);}
    finally{setLoading(false);}
  }
  return <>
    <div className="import-step-actions">
      <span className="meta">Handlingene gjelder lagringstidspunktet.</span>
      <button type="button" className="ghost-button" disabled={loading} onClick={()=>rows?setRows(undefined):void read()}>
        {loading?"Henter rapport …":rows?"Skjul rapporten":"Se rapporten"}</button>
    </div>
    {error&&<p role="alert">Kunne ikke hente rapporten. Kontroller tilgangen og prøv igjen.</p>}
    {rows&&<ul className="import-result-list">{rows.map(row=><li key={row.ordinal}>
      <strong>{row.label}</strong>
      <span className="meta">{row.status==="SKIPPED"?"Utelatt":row.actions.map(action=>actionLabels[action]??"Godkjent").join(" · ")||"Ingen endring"}</span>
    </li>)}</ul>}
  </>;
}

export function ImportResult({tenant,job,name,initial,onNew}:{
  tenant:number;job:number;name?:string;initial?:ImportCompletionReceipt;onNew:()=>void;
}){
  const [receipt,setReceipt]=useState(initial);
  const [loading,setLoading]=useState(!initial);
  const [error,setError]=useState("");
  const [delivering,setDelivering]=useState(false);
  const [reload,setReload]=useState(0);
  const running=useRef(false);
  const mounted=useRef(false);

  async function deliver(ordinals:number[]){
    if(running.current||!ordinals.length)return;
    running.current=true;setDelivering(true);setError("");
    try{
      for(const ordinal of ordinals){
        if(!mounted.current)break;
        try{
          const result=await deliverImportResult(tenant,job,ordinal);
          if(mounted.current)setReceipt(result);
        }catch{
          const result=await getImportResult(tenant,job).catch(()=>null);
          if(!mounted.current)break;
          if(result?.committed)setReceipt(result);
          if(!result?.committed||result.pending.includes(ordinal)){
            setError("Importen er lagret. Noe etterarbeid gjenstår. Prøv de gjenstående oppgavene på nytt.");
          }
        }
      }
    }finally{
      running.current=false;
      if(mounted.current)setDelivering(false);
    }
  }
  useEffect(()=>{
    mounted.current=true;
    const abort=new AbortController();
    // Only a new receipt starts deliveries. Returning to a result is read-only until explicit retry.
    const timer=initial&&!initial.expired?setTimeout(()=>void deliver(initial.pending),0):undefined;
    if(!initial){
      setLoading(true);setError("");
      void getImportResult(tenant,job,abort.signal).then(result=>{
        if(abort.signal.aborted)return;
        if(result.committed&&result.job_id===job)setReceipt(result);
        else setError("Det finnes ingen lagret kvittering for denne jobben.");
      }).catch(()=>{
        if(!abort.signal.aborted)setError("Kunne ikke hente kvitteringen. Kontroller tilgangen og prøv igjen.");
      }).finally(()=>{if(!abort.signal.aborted)setLoading(false);});
    }
    return ()=>{mounted.current=false;abort.abort();clearTimeout(timer);};
  },[tenant,job,initial,reload]);

  if(loading)return <p role="status">Henter resultat …</p>;
  if(!receipt)return <section className="panel"><p role="alert">{error}</p>
    <button type="button" className="ghost-button" onClick={()=>setReload(value=>value+1)}>Hent resultat på nytt</button>
    <button type="button" className="ghost-button" onClick={onNew}>Til import</button></section>;
  const {pending,profiles,counts,expired,public_changes}=receipt;
  const reportReady=!expired&&!pending.includes(-1);
  const saved=new Date(receipt.saved_at).toLocaleString("nb-NO");
  return <section className="import-v2 import-flow import-completion">
    <header className="panel import-result-header">
      <span aria-hidden="true">✓</span>
      <div><h1>Importen er fullført</h1><p className="meta">{expired?"Minimumskvittering":name??"Importjobb "+job} · Lagret {saved}</p></div>
      {reportReady&&<a className="ghost-button" download href={importReportUrl(tenant,job)}>Last ned rapport</a>}
      <button type="button" className="primary-button" onClick={onNew}>Start ny import →</button>
    </header>
    {pending.length>0&&<section className="panel">
      <h2>Gjenstående arbeid</h2>
      {error&&<p role="alert">{error}</p>}
      <p role="status">{delivering?"Fullfører etterarbeid …":"Godkjente endringer er lagret. Etterarbeidet kan gjenopptas uten ny profilimport."}</p>
      <ul className="import-result-list">{pending.map(ordinal=>
        <li key={ordinal}>
          <span>{ordinal===-1?"Rapporten er ikke klar":"Offentlig bildelevering · "+(profiles.find(profile=>profile.ordinal===ordinal)?.label??"aktør")}</span>
          <button type="button" className="ghost-button" disabled={delivering} onClick={()=>void deliver([ordinal])}>
            {ordinal===-1?"Lag rapport":"Fullfør bildelevering"}</button>
        </li>)}</ul>
    </section>}
    <div className="import-final-layout">
      <section className="panel">
        <h2>Resultat</h2>
        {!expired&&<Totals receipt={receipt}/>}
        {!expired&&profiles.some(p=>p.actions?.includes("ASSIGN"))&&<p>
          {profiles.filter(p=>p.actions?.includes("ASSIGN")).length} eksisterende profiler knyttet til kontoret</p>}
        <p><strong>{counts.approved} godkjent · {counts.skipped} utelatt</strong></p>
        {expired?<p>Arbeidsdataene er utløpt. Bare kvitteringen med lagringstidspunkt og antall er tilgjengelig.</p>
          :<>
            {profiles.length>0&&<><h3>Profiler i Editor</h3>
              <ul className="import-result-list">{profiles.map(profile=>
                <li key={profile.ordinal}>
                  <Link to={(profile.kind==="actor"?"/organizations/":"/people/")+profile.id}>
                    {profile.label??(profile.kind==="actor"?"Aktør ":"Person ")+profile.id}</Link>
                  <span className="meta">{profile.created?"Opprettet":"Eksisterende profil"}</span>
                </li>)}</ul></>}
            {reportReady&&<Report tenant={tenant} job={job}/>}
          </>}
      </section>
      {!expired&&<aside className="import-dashboard-details"><section className="panel">
        <h2>Offentlig synlighet</h2>
        <p>{public_changes.length?public_changes.length+" bekreftet i sluttkontrollen":"Ingen offentlige endringer"}</p>
        <ul className="import-result-list">{public_changes.map((change,index)=>
          <li key={index}><strong>{publicName(change)}</strong><span className="meta">{publicEffect(change)}</span>
            {change.kind==="person"&&<div>
              {typeof change.after?.title==="string"&&<div>{change.after.title}</div>}
              <ContactValues items={change.after?.public_contacts}/>
            </div>}
          </li>)}</ul>
        <HiddenContacts settings={receipt.contact_settings}/>
      </section></aside>}
    </div>
  </section>;
}
