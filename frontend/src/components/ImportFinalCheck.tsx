import {actionLabels} from "./importCompletionLabels";
import {useEffect,useRef,useState} from "react";
import {
  ApiError, finishImport, getImportFinalPlan, getImportResult,
  type ImportCompletionReceipt, type ImportFinalPlan, type ImportFinishCommand,
} from "../api";
import {ImportTip} from "./ImportTip";
import {HiddenContacts,ImportPublicCheck} from "./ImportPublicCheck";
import "./ImportCompletion.css";

const kinds: Record<string,string>={actor:"Aktør",person:"Person",link:"Kobling",place:"Sted"};
const statuses: Record<string,string>={APPROVED:"Godkjent",UNRESOLVED:"Uavklart",OPEN:"Gjenstår",STALE:"Kontroller på nytt",SKIPPED:"Utelatt"};
const errors:Record<string,string>={
  ACCESS_DENIED:"Du har ikke lenger tilgang til å fullføre denne importen.",
  MODEL_TRIAL_ONLY:"Dette er en prøvejobb. Fullføring er sperret.",
  PUBLIC_CONFIRMATION_REQUIRED:"Den offentlige virkningen må bekreftes på nytt.",
  CONTACT_CHANNEL_CONFLICT:"To kildefelt viser samme kontakt med ulike offentlige valg. Kontroller kanalene på koblingen.",
  CONTACT_CHANNEL_CHANGED:"Kontakten eller tilknytningen har endret seg. Kontroller valgene hos aktøren på nytt.",
  CONTACT_CHANNEL_UNAVAILABLE:"En kontakt er ikke lenger tilgjengelig. Kontroller personens kontaktvalg.",
  CONTACT_CONTEXT_CHANGED:"En kontakt er både fjernet og med i kilden. Kontroller personens kontaktvalg.",
  DUPLICATE_CONTACT:"To kontaktvalg er like. Kontroller personens e-post og telefon.",
  UNKNOWN_EDITORIAL_TAG:"Et redaksjonelt merke finnes ikke i felleskatalogen. Åpne Kategorier og tags i gjennomgangen, rett navnet eller velg Ingen endring.",
  PLACE_LINK_CONFLICT:"Stedet er allerede koblet med andre valg. Gå tilbake og behold eksisterende valg eller utelat stedet.",
  MULTIPLE_PRIMARY_PLACES:"En profil kan bare ha ett hovedsted. Gå tilbake og kontroller stedsvalgene.",
  PLACE_PUBLIC_UNAVAILABLE:"Offentlig stedsvisning er utilgjengelig. Prøv igjen senere.",
  STALE_REVISION:"Grunnlaget har endret seg. Hent ny sluttkontroll og kontroller endringene på nytt.",
  COMPLETION_CONTEXT_CHANGED:"Profilene eller tilgangen er endret. Kontroller planen på nytt.",
  STALE_MATCH_CONTEXT:"CRM-treff har endret seg. Gå tilbake til gjennomgangen og kontroller identitetene.",
  DUPLICATE_PROFILE_TARGET:"Flere oppføringer gjelder samme profil. Kontroller treffene i gjennomgangen.",
  STALE_IMAGE:"Et bildevalg har endret seg. Kontroller bildene i gjennomgangen.",
  IMAGE_RIGHTS_REQUIRED:"Kontroller rettighetene til bildene før du fortsetter.",
  INVALID_CATEGORY:"Kontroller kategorier og underkategorier i gjennomgangen.",
  DEPENDENCY_REQUIRED:"En kobling eller et sted mangler godkjent profil. Kontroller oppføringene sammen.",
  IMPORT_FILE_UNAVAILABLE:"Kilden er ikke lenger tilgjengelig. Importen kan ikke fullføres.",
  REVIEW_ANALYSIS_REQUIRED:"Jobben må analyseres før sluttkontrollen.",
};
function errorCode(error:unknown) {
  return error instanceof ApiError&&error.data&&typeof error.data==="object"&&"code" in error.data
    ?String(error.data.code):"";
}

function FinalRows({plan,office,disabled,onEdit,onNext}:{
  plan:ImportFinalPlan;office:string;disabled:boolean;onEdit:(ordinal:number)=>void;onNext:()=>void;
}){
  const {counts,rows}=plan;
  const unresolved=rows.find(row=>row.status!=="APPROVED"&&row.status!=="SKIPPED");
  const entries=[
    ["Godkjente kandidater",counts.approved],["Ikke ferdig gjennomgått",counts.unresolved],
    ["Utelatt",counts.skipped],["Offentlige endringer",plan.version?plan.public_changes.length:"Avventer"],
  ] as const;
  return <>
    <div className="import-final-metrics">{entries.map(([title,count])=>
      <div className="panel" key={title}><strong>{count}</strong><span className="meta">{title}</span></div>)}</div>
    <div className="import-final-layout">
      <section className="panel">
        <h2>Planlagte handlinger</h2>
        {plan.model_trial?<p>Prøvejobb · Du kan kontrollere og rette utkastet.</p>:
          <p>Du kan åpne og rette hver oppføring før du fullfører.</p>}
        <table className="import-final-rows">
          <thead><tr><th>Oppføring</th><th>Handling og endring</th><th>Status</th><th><span className="sr-only">Åpne</span></th></tr></thead>
          <tbody>{rows.map(row=>{
            const lines=row.actions.map(action=>action==="ASSIGN"?"Knytt til "+office:actionLabels[action]??"Kontroller endring");
            const complete=row.status==="APPROVED"||row.status==="SKIPPED";
            return <tr key={row.ordinal}>
              <th scope="row"><strong>{row.label}</strong><span className="meta">{kinds[row.kind]}</span></th>
              <td>{lines[0]??(row.status==="SKIPPED"?"Utelat fra importen":row.status!=="APPROVED"?"Krever gjennomgang":
                row.kind==="place"?"Utelat stedsopplysningen":"Avventer samlet plan")}
                {lines.length>1&&<span className="meta">{lines.slice(1).join(" · ")}</span>}</td>
              <td><span className={"import-choice-pill"+(complete?"":" needs-choice")}>{statuses[row.status]}</span></td>
              <td><button type="button" className="ghost-button" disabled={disabled} onClick={()=>onEdit(row.ordinal)}
                aria-label={"Åpne "+row.label}>Åpne</button></td>
            </tr>;
          })}</tbody>
        </table>
        <HiddenContacts settings={plan.contact_settings}/>
        <div className="import-step-actions">
          {unresolved?<><span>Avklar eller utelat alle gjenstående oppføringer.</span>
            <button type="button" className="primary-button" disabled={disabled} onClick={()=>onEdit(unresolved.ordinal)}>Åpne første uavklarte</button></>
            :plan.model_trial?<span>Prøven er gjennomgått. Ingen profiler skrives til CRM.</span>
            :<><span className="meta">{plan.public_changes.length?"Kontroller offentlig synlighet før lagring.":"Ingen offentlige endringer."}</span>
            <button type="button" className="primary-button" disabled={disabled||!plan.version||counts.unresolved!==0} onClick={onNext}>
              {plan.public_changes.length?"Kontroller offentlige endringer →":"Fullfør import"}</button></>}
        </div>
      </section>
      <aside className="panel">
        {plan.model_trial?<ImportTip>Fullføring er sperret i denne prøvejobben. Ingen opplysninger blir publisert.</ImportTip>:<>
        <h2>Før du fullfører</h2>
        <p><strong>{office}</strong> gjelder hele jobben. Profilene knyttes til kontoret ved fullføring.</p>
        {counts.unresolved>0?<ImportTip>Den samlede virkningen beregnes når siste oppføring er godkjent eller utelatt.</ImportTip>
          :plan.public_changes.length>0?<ImportTip>Offentlige endringer krever én felles bekreftelse i neste steg.</ImportTip>
          :<p>Fullføring lagrer alle godkjente endringer i CRM.</p>}</>}
      </aside>
    </div>
  </>;
}

export function ImportFinalCheck({tenant,job,revision,office,name,onEdit,onBack,onSaved,onBusy}:{
  tenant:number;job:number;revision:number;office:string;name:string;
  onEdit:(ordinal:number)=>void;onBack:()=>void;onSaved:(result:ImportCompletionReceipt)=>void;onBusy:(value:boolean)=>void;
}){
  const [plan,setPlan]=useState<ImportFinalPlan>();
  const [showPublic,setShowPublic]=useState(false);
  const [confirmation,setConfirmation]=useState<string|null>(null);
  const [retry,setRetry]=useState<ImportFinishCommand|null>(null);
  const [epoch,setEpoch]=useState(0);
  const [error,setError]=useState("");
  const [saving,setSaving]=useState(false);
  const busy=useRef(false);
  const mounted=useRef(false);

  useEffect(()=>{
    mounted.current=true;
    const abort=new AbortController();
    setError("");setPlan(undefined);setConfirmation(null);setShowPublic(false);
    void getImportFinalPlan(tenant,job,revision,abort.signal).then(result=>{
      if(abort.signal.aborted)return;
      if(result.contract!==1||result.job_id!==job||result.revision!==revision){
        setError("Uventet planversjon. Hent ny sluttkontroll.");return;
      }
      setPlan(result);
    }).catch(async reason=>{
      if(abort.signal.aborted)return;
      if(errorCode(reason)==="JOB_CLOSED"){
        const result=await getImportResult(tenant,job,abort.signal).catch(()=>null);
        if(abort.signal.aborted)return;
        if(result?.committed){onSaved(result);return;}
      }
      setError(errors[errorCode(reason)]??"Kunne ikke hente sluttkontrollen. Kontroller tilgangen og prøv igjen.");
    });
    return ()=>{abort.abort();mounted.current=false;};
  },[tenant,job,revision,epoch,onSaved]);

  async function submit() {
    if(busy.current||!plan?.version||plan.counts.unresolved||plan.public_changes.length&&confirmation!==plan.version)return;
    busy.current=true;setSaving(true);onBusy(true);setError("");
    const command=retry??{operation_id:crypto.randomUUID(),revision,version:plan.version,public_confirmation:confirmation};
    try{
      const receipt=await finishImport(tenant,job,command);
      if(mounted.current)onSaved(receipt);
    }catch(reason){
      if(!mounted.current)return;
      const code=errorCode(reason);
      if(!(reason instanceof ApiError)||reason.status>=500||["OPERATION_CONTENT_CONFLICT","JOB_CLOSED"].includes(code)){
        const result=await getImportResult(tenant,job).catch(()=>null);
        if(!mounted.current)return;
        if(result?.committed){onSaved(result);return;}
        setError("Lagring er ikke bekreftet. Prøv igjen med den samme operasjonen.");
        setRetry(command);
      }else{
        setConfirmation(null);setRetry(null);setShowPublic(false);setPlan(undefined);
        setError(errors[code]??"Importen kunne ikke fullføres. Kontroller planen og prøv igjen.");
      }
      window.scrollTo(0,0);
    }finally{
      busy.current=false;
      if(mounted.current){setSaving(false);onBusy(false);}
    }
  }
  const disabled=saving||Boolean(retry);
  return <section className="import-v2 import-flow import-completion">
    <header className="import-analysis-title">
      <div><p className="import-job-context">{showPublic?"Sluttkontroll":name}</p>
        <h1>{showPublic?"Kontroller offentlige endringer":"Samlet sluttkontroll"}</h1></div>
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>{
        if(showPublic){setShowPublic(false);setConfirmation(null);}else onBack();
      }}>{showPublic?"← Samlet sluttkontroll":"← Til gjennomgangen"}</button>
    </header>
    {error&&<section className="panel"><p role="alert" className="form-error">{error}</p>
      {retry?<button type="button" className="ghost-button" disabled={saving} onClick={()=>void submit()}>Prøv samme fullføring igjen</button>
        :<button type="button" className="ghost-button" onClick={()=>setEpoch(value=>value+1)}>Hent ny sluttkontroll</button>}</section>}
    {saving&&<p role="status">Lagrer importen …</p>}
    {!plan&&!error&&<p role="status">Henter samlet sluttkontroll …</p>}
    {plan&&(showPublic?<ImportPublicCheck plan={plan} tenant={tenant} disabled={disabled}
      confirmed={confirmation===plan.version} onConfirm={checked=>setConfirmation(checked?plan.version:null)}
      onEdit={onEdit} onFinish={()=>void submit()}/>
      :<FinalRows plan={plan} office={office} disabled={disabled} onEdit={onEdit}
        onNext={()=>{if(plan.public_changes.length){setShowPublic(true);window.scrollTo(0,0);}else void submit();}}/>)}
  </section>;
}
