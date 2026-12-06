import {useEffect,useState} from "react";
import {getImportAnalysisResults,importJobStatusLabel,type ImportAnalysisGroup,type ImportAnalysisResult,type ImportAnalysisStatus,type ImportV2Candidate} from "../api";
import {ImportPrivateImagePanel} from "./ImportPrivateImagePanel";

export const groupLabels: Record<ImportAnalysisGroup,string> = {READY:"Klare",NEEDS_CHOICE:"Trenger valg",BLOCKED:"Blokkert",SKIPPED:"Hoppet over"};
const types = {actor:"Aktør",person:"Person",link:"Kobling",place:"Sted"};
const outcomes: Record<string,string> = {
  IDENTITY_CONTEXT:"Sikker identitetskontekst",PROBABLE:"Sannsynlig treff",AMBIGUOUS:"Flere mulige treff",CONFLICT:"Motstridende opplysninger",
  NO_MATCH:"Ingen treff i CRM",STALE_CONTEXT:"CRM-grunnlaget har endret seg",REFERENCE_ONLY:"Kildereferanse",SOURCE_EXCLUDED:"Utelatt fra analysen",
  NOT_REQUESTED:"Ingen ekstern berikelse valgt",NO_GAP:"Ingen konkret mangel",NO_BASIS:"Ingen godkjent kilde å undersøke",PLANNED:"Planlagt oppslag",
  FOUND:"Kildetreff",DISABLED:"Oppslag deaktivert",NOT_FOUND:"Kilden svarte uten treff",NO_RESULT:"Ingen relevante opplysninger i den undersøkte kilden",
  UNAVAILABLE:"Kilden er utilgjengelig",PROVIDER_ERROR:"Oppslaget feilet",INVALID_RESPONSE:"Kildesvaret kunne ikke brukes",
  KEEP_CHECK_REQUIRED:"Et eksisterende bilde kan kontrolleres",TRANSIENT_UNAVAILABLE:"Bildetreff er midlertidig utilgjengelige",CANDIDATES_EXPIRED:"Bildetreffene har utløpt",IMAGE_DENIED:"Bildekilden er sperret",
  SAFETY_UNAVAILABLE:"Kan ikke kontrollere bildesikkerhet",CURRENT_CANDIDATE:"Entydig offentlig stedskandidat",HISTORICAL_REVIEW:"Historisk sted krever valg",
  FOREIGN_REVIEW:"Utenlandsk sted krever valg",UNRESOLVED:"Uavklart sted",EMPTY:"Sted mangler",MULTIPLE:"Flere steder krever valg",
};
const signalLabels: Record<string,string> = {NAME:"Navn",ORGANIZATION_NUMBER:"Organisasjonsnummer",WEBSITE_DOMAIN:"Nettsted",
  PLACE_CONTEXT:"Sted",EMAIL:"E-postsignal",PHONE:"Telefonsignal",ACTOR_RELATION:"Aktørtilknytning",ORGANIZATION_NUMBER_MISMATCH:"Ulikt organisasjonsnummer"};
const problemLabels: Record<string,string> = {POSSIBLE_SOURCE_DUPLICATE:"Mulig dublett i samme jobb",IDENTITY_REQUIRES_CHOICE:"Avklar identitet",
  PHONE_COUNTRY_REQUIRED:"Velg telefonland",INVALID_PHONE:"Telefonnummeret kan ikke normaliseres",INVALID_REFERENCE:"Ugyldig kildereferanse",
  PLACE_REQUIRES_CHOICE:"Avklar sted",DEPENDENCY_EXCLUDED:"En oppføring koblingen peker til, er utelatt",STALE_MATCH_CONTEXT:"CRM-treffet må kontrolleres på nytt",
  STALE_SOURCE_CONTEXT:"Kildegrunnlaget må kontrolleres på nytt",
  SOURCE_LOOKUP_FAILED:"Kildesøket feilet",SOURCE_INVALID_RESPONSE:"Kildesvaret kunne ikke brukes",SOURCE_UNAVAILABLE:"Oppslagskilden er utilgjengelig",
  SOURCE_CONFLICT:"Kildene gir ulike opplysninger",INVALID_ORGANIZATION_NUMBER:"Ugyldig organisasjonsnummer",NAME_REQUIRES_REVIEW:"Avklar navn",
  INVALID_BOOLEAN:"Publiseringsvalget er ugyldig",CONFLICTING_SOURCE_VALUES:"Kilderadene har ulike verdier",CONTACT_ID_OWNER_CONFLICT:"Kontakt-ID brukes på flere personer",
  LINK_ID_PAIR_CONFLICT:"Koblings-ID peker til forskjellige oppføringer",ANALYSIS_TASK_FAILED:"Analyseoppgaven kunne ikke fullføres"};
const sourceNames:Record<string,string> = {BRREG:"Brønnøysundregistrene",OFFICIAL:"Offisielt nettsted",MODEL:"Kildestrukturering",BRAVE:"Brave"};
const sourceStatus = (code:string) => outcomes[code] ?? "Krever gjennomgang";

function candidateLabel(candidate:ImportV2Candidate|undefined, ordinal:number) {
  return String(candidate?.fields.name??candidate?.fields.full_name??candidate?.fields.original_place_value??candidate?.source_id??`Kandidat ${ordinal+1}`);
}

export function ImportAnalysisResults({status,tenantId,jobId,revision,candidates,recentJobs,onOpenJob,refreshKey,onRefresh,canOpenJobs,canEditImages,reviewMode=false,reviewStarted=false,onOpenReview}: {
  status:ImportAnalysisStatus;tenantId:number;jobId:number;revision:number;candidates:ImportV2Candidate[];
  recentJobs:{id:number;name:string;revision:number;status:string}[];onOpenJob:(jobId:number)=>void;refreshKey:number;onRefresh:()=>void;canOpenJobs:boolean;canEditImages:boolean;reviewMode?:boolean;reviewStarted?:boolean;onOpenReview?:(continuePending:boolean)=>void;
}) {
  const [group,setGroup]=useState<ImportAnalysisGroup|"">("");
  const [offset,setOffset]=useState(0);
  const [page,setPage]=useState<{results:ImportAnalysisResult[];next_offset:number|null}|null>(null);
  const [error,setError]=useState(false);
  const completed=status.status==="COMPLETED"||status.status==="FAILED";
  const continuing=reviewStarted||(status.reviewed??0)>0;
  const remaining=(status.candidates??0)-(status.candidate_groups?.SKIPPED??0)-(status.approved??0);
  useEffect(()=>{
    const abort=new AbortController();
    setPage(null);setError(false);
    if (completed && !reviewMode) void getImportAnalysisResults(tenantId,jobId,revision,offset,group,abort.signal)
      .then(setPage).catch(()=>{if(!abort.signal.aborted)setError(true);});
    return ()=>abort.abort();
  },[tenantId,jobId,revision,group,offset,completed,refreshKey,reviewMode]);
  const stages=status.stages??{};
  function progress(keys:string[], units?:number) {
    const stats=keys.flatMap(key=>Object.entries(stages[key]??{}));
    const total=stats.reduce((sum,[,count])=>sum+(count??0),0);
    const done=stats.reduce((sum,[state,count])=>sum+(state==="SUCCEEDED"?(count??0):0),0);
    const failed=stats.some(([state,count])=>state==="FAILED"&&Boolean(count));
    if (!total) return "Venter";
    if (failed) return `${done} av ${total} oppgaver ferdig · Feil`;
    if (done===total) return units===undefined?`${done} av ${total} oppgaver ferdig`:`${units} kandidater kontrollert`;
    return `${done} av ${total} oppgaver ferdig`;
  }
  const outcomes=Object.keys(status.enrichment_outcomes??{});
  const profileProgress=completed&&outcomes.length===1&&["NOT_REQUESTED","NO_BASIS","NO_GAP","DISABLED"].includes(outcomes[0])
    ? sourceStatus(outcomes[0]) : progress(["ENRICH_PLAN","ENRICH_PROVIDER"]);
  return <>
    {completed&&<section className="panel import-analysis-summary" aria-labelledby="import-overview-title">
      <div className="import-panel-heading">
        <div><h2 id="import-overview-title">Kandidater til gjennomgang</h2>
         <p className="meta">{status.source_rows??0} kilderader · {status.candidates??0} konsoliderte kandidater</p></div>
        {Boolean(status.source_issues)&&<span className="import-choice-pill needs-choice">{status.source_issues} kildeavklaringer</span>}
      </div>
      {!reviewMode&&<p className="meta">Analysen oppdaterer ikke aktør- eller personprofilene. Importjobben og valgene dine lagres underveis.</p>}
      <div className="import-analysis-cards" aria-label="Status for kandidater">
        {(Object.entries(groupLabels) as [ImportAnalysisGroup,string][]).map(([code,label])=>{
          const className=`import-analysis-card status-${code.toLowerCase()}`;
          const content=<><strong>{status.candidate_groups?.[code]??0}</strong><span>{label}</span></>;
          return reviewMode?<div className={className} key={code}>{content}</div>
            :<button type="button" key={code} className={className} aria-pressed={group===code}
              onClick={()=>{setGroup(group===code?"":code);setOffset(0);}}>{content}</button>;
        })}
      </div>
      {reviewMode&&<div className="import-step-actions">
        <p className="import-reviewed-count"><strong>{status.reviewed??0}</strong> gjennomgått · {status.approved??0} godkjent</p>
        {onOpenReview&&<button type="button" className="primary-button" onClick={()=>onOpenReview(continuing&&remaining>0)}>
          {continuing?"Fortsett gjennomgang":"Start gjennomgang"}
        </button>}
      </div>}
    </section>}
    {completed && !reviewMode && <>
      <p>{status.proposed_review_actions??0} forslag til gjennomgang</p>
      <p className="meta">Gjennomgang og fullføring blir tilgjengelig i senere etapper.</p>
      <button type="button" className="ghost-button" onClick={onRefresh}>Oppdater analysestatus</button>
      {group && <button type="button" className="ghost-button" onClick={()=>{setGroup("");setOffset(0);}}>Vis alle kandidater</button>}
      {error && <p role="alert" className="form-error">Kunne ikke hente analyseresultatene. Prøv å åpne jobben på nytt.</p>}
      {!error&&!page && <p role="status">Henter analyseresultatene …</p>}
      {page?.results.length===0 && <p>Ingen kandidater i dette utvalget.</p>}
      <div className="import-analysis-results">
        {page?.results.map(row=><ResultRow key={row.ordinal} row={row} candidate={candidates[row.ordinal]} tenantId={tenantId} jobId={jobId} revision={revision} canEditImages={canEditImages}/>) }
      </div>
      {page && (offset>0||page.next_offset!==null) && <div className="actions">
        <button type="button" className="ghost-button" disabled={!offset} onClick={()=>setOffset(Math.max(0,offset-50))}>Forrige 50</button>
        <button type="button" className="ghost-button" disabled={page.next_offset===null} onClick={()=>setOffset(page.next_offset??offset)}>Neste 50</button>
      </div>}
    </>}
    <div className="import-analysis-bottom">
      <section className="panel" aria-label="Behandlingsfremdrift"><h2>Behandlingsfremdrift</h2><dl>
        <div><dt>Fil og struktur</dt><dd>{status.source_rows} rader kontrollert</dd></div>
        <div><dt>Normalisering og telefon</dt><dd>{progress(["REVIEW_PREP"],status.candidates)}</dd></div>
        <div><dt>Sammenligning med eksisterende aktører og personer</dt><dd>{progress(["MATCH"],status.candidates)}</dd></div>
        <div><dt>Valgt profilberikelse</dt><dd>{profileProgress}</dd></div>
        <div><dt>Aktørbilder</dt><dd>{progress(["IMAGE_PLAN","IMAGE_KEEP","IMAGE_PROVIDER"])}</dd></div>
        <div><dt>Klargjøring for gjennomgang</dt><dd>{progress(["REVIEW_PREP"],status.candidates)}</dd></div>
      </dl></section>
      <section className="panel" aria-label="Nylige jobber"><h2>Nylige jobber</h2><ul>
        {recentJobs.slice(0,5).map(job=><li key={job.id}>
          <div><strong>{job.name}</strong><span className="meta">{importJobStatusLabel(job.id===jobId?status.status:job.status)}</span></div>
          <button type="button" className="ghost-button" aria-current={job.id===jobId?"page":undefined}
            aria-label={`Åpne ${job.name}`} disabled={!canOpenJobs||job.id===jobId} onClick={()=>onOpenJob(job.id)}>Åpne</button>
        </li>)}
      </ul></section>
    </div>
  </>;
}

function ResultRow({row,candidate,tenantId,jobId,revision,canEditImages}: {
  row:ImportAnalysisResult;candidate?:ImportV2Candidate;tenantId:number;jobId:number;revision:number;canEditImages:boolean;
}) {
  const [imageOpen,setImageOpen]=useState(false);
  const [target,setTarget]=useState<number|null>(row.image?.organization_id??null);
  return <details className="import-analysis-result">
    <summary><span>{candidateLabel(candidate,row.ordinal)} <span className="meta">{types[row.candidate_kind]}</span></span>
      <span className="meta">{row.review?groupLabels[row.review.group]:sourceStatus(row.outcome)}</span></summary>
    <p>{sourceStatus(row.outcome)}</p>
    {row.review?.problems.length ? <ul>{row.review.problems.map(code=><li key={code}>{problemLabels[code]??"Kildeverdien krever gjennomgang"}</li>)}</ul> : null}
    {row.review?.place_outcome && <p>{sourceStatus(row.review.place_outcome)}</p>}
    {row.data.targets.length>0 && <ul>{row.data.targets.map(match=><li key={match.id}><strong>{match.label??`Profil ${match.id}`}</strong> · {match.signals.map(s=>signalLabels[s]).join(", ")}
      {match.conflicts?.map(code=><span key={code}> · {signalLabels[code]}</span>)}</li>)}</ul>}
    {row.enrichment && <div><h4>Kildeoppslag</h4>{row.enrichment.sources.length?<ul>{row.enrichment.sources.map(source=><li key={source.operation}>
      {sourceNames[source.data.provider??""]??"Kilde"} · {sourceStatus(source.outcome)}
      {source.data.source?.url && <> · <a href={source.data.source.url} target="_blank" rel="noreferrer">Åpne kilde</a></>}
      {source.data.model_proposal?.description && <p>{source.data.model_proposal.description}</p>}
    </li>)}</ul>:<p>{sourceStatus(row.enrichment.outcome)}</p>}</div>}
    {row.image && row.review?.group!=="SKIPPED" && <div>
      <p>{sourceStatus(row.image.outcome)}{row.image.count?` · ${row.image.count} mulige treff`:""}</p>
      {canEditImages && <button type="button" className="ghost-button" aria-expanded={imageOpen} onClick={()=>setImageOpen(!imageOpen)}>Forbered bilde</button>}
      {imageOpen&&canEditImages && <>
        {row.data.targets.length>0 && <label className="import-image-target">Image-home <select value={target??""} onChange={event=>setTarget(event.target.value?Number(event.target.value):null)}>
          <option value="">Planlagt ny aktør i jobbens Musikkontor</option>
          {row.data.targets.filter(match=>!match.conflicts?.length).map(match=><option key={match.id} value={match.id}>{match.label??`Aktør ${match.id}`}</option>)}
        </select></label>}
        <ImportPrivateImagePanel key={target??"planned"} tenantId={tenantId} jobId={jobId} revision={revision} ordinal={row.ordinal}
          organizationId={target}/>
      </>}
    </div>}
  </details>;
}
