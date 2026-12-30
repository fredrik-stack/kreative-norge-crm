import {useRef,useState} from "react";
import {ApiError, readImportOfficialSite, type ImportReviewCommand, type ImportReviewDetail, type OfficialSiteResult} from "../api";

type Source=ImportReviewDetail["sources"][number];
type Props={detail:ImportReviewDetail;disabled:boolean;change:(command:ImportReviewCommand)=>unknown};
const labels:Record<string,string>={
  email:"Offisiell e-post",phone:"Telefon",description:"Beskrivelse",facebook_url:"Facebook",instagram_url:"Instagram",
  youtube_url:"YouTube",linkedin_url:"LinkedIn",tiktok_url:"TikTok",
};

export function ImportSourceField({detail,disabled,change,source,field,label,official=false}:
  Props & {source:Source;field:string;label:string;official?:boolean}) {
  const [hidden,setHidden]=useState(false);
  const choice=detail.review.decisions.fields?.[field];
  const chosen=(official ? choice?.official_id : choice?.source_id)===source.id;
  if (hidden&&!chosen) return <button className="ghost-button" type="button"
    onClick={()=>setHidden(false)}>Vis avvist forslag til {label}</button>;
  return <div className="import-review-source-value">
    <span className="meta">{chosen ? detail.review.status==="APPROVED" ?
      "Godkjent forslag":"Valgt i gjennomgangen":"Kildeforslag"} · {label}</span>
    <p>{source.fields[field]}</p>
    <button type="button" className="ghost-button" disabled={disabled||chosen}
      onClick={()=>change({type:official?"OFFICIAL_SOURCE":"SOURCE",source_id:source.id,field,
        expected_stamp:detail.crm_field_stamps[field]})}>
      {chosen ? "Forslaget er valgt" : "Bruk forslag til "+label}
    </button>
    {!chosen&&<button type="button" className="ghost-button" disabled={disabled}
      aria-label={"Avvis forslag til "+label+" i denne visningen"} onClick={()=>setHidden(true)}>Avvis</button>}
  </div>;
}

const messages:Record<string,string>={
  BUSY:"Et oppslag pågår. Åpne kortet igjen for å lese status.",
  FAILED:"Kunne ikke lese nettsiden. Du kan fylle ut feltene selv.",
  NOT_FOUND:"Fant ikke nettsiden. Kontroller adressen.",
  EXHAUSTED:"Alle sideoppslag for denne aktøren er brukt.",
  USED:"Dette nettstedet er allerede kontrollert i analysen.",
  NO_RESULT:"Fant ingen egnede feltforslag på nettsiden.",
  STALE:"Grunnlaget er endret. Åpne kortet på nytt og kontroller adressen.",
  LOST:"Svaret uteble. Åpne kortet på nytt for å se lagrede forslag og gjenværende oppslag.",
  CONFLICT:"Nettsiden kunne ikke knyttes til den bekreftede adressen.",
  DENIED:"Oppslaget er sperret. Kontroller tilgangen og adressen.",
  PENDING:"Henter forslag fra offisiell nettside …",
};

export function ImportOfficialSite({tenant,job,detail,disabled,change,group}:Props & {tenant:number;job:number;group?:boolean}) {
  const [response,setResponse]=useState<OfficialSiteResult>();
  const inFlight=useRef(false);
  const option=detail.official_site;
  if (!option || detail.candidate.type!=="actor")return null;
  const result=response??option;
  const read=async()=>{
    if(inFlight.current||disabled||result.status!=="AVAILABLE")return;
    inFlight.current=true;
    setResponse({...result,status:"PENDING"});
    try{
      setResponse(await readImportOfficialSite(tenant,job,detail.analysis_revision,
        detail.review.ordinal,result.website,detail.review.revision));
    }catch(reason){
      setResponse({...result,status:reason instanceof ApiError&&reason.status===403?"DENIED":
        reason instanceof ApiError&&reason.status===409?"STALE":"LOST"});
    }finally{inFlight.current=false;}
  };
  const permitted=result.status==="AVAILABLE" && result.remaining>0 && detail.review.status!=="APPROVED";
  const contact=result.contact_status;
  const message=contact==="FAILED"?"Kunne ikke lese nettsiden. Du kan fylle ut feltene selv.":
    contact==="EMPTY"?"Ingen kontaktinfo funnet.":messages[result.status];
  if(!permitted&&!message&&(group||!result.sources.length))return null;
  return <div className="import-review-source import-site-search">
    {permitted&&<>
      <p className="meta">Bekreft at {result.website} er aktørens offisielle nettsted.
        Henter startsiden og inntil {result.remaining-1} undersider. Du velger hvilke forslag du vil bruke.</p>
      <button className="ghost-button" type="button" disabled={disabled} onClick={()=>void read()}>
        Bekreft nettside og hent forslag
      </button>
    </>}
    {message && <p role="status" className="meta">{message}</p>}
    {!group&&result.sources.map(source=><section key={source.id} className="import-review-source-offer"
      aria-label="Forslag fra bekreftet nettside">
      <strong>Offisiell nettside</strong>
      <p><a href={source.url} target="_blank" rel="noreferrer">{source.url}</a></p>
      {Object.keys(source.fields).map(field=><ImportSourceField key={field} field={field} official label={labels[field]??field}
        source={source} detail={detail} disabled={disabled} change={change}/>)}
      {source.music?.map(url=><p key={url}>Musikk · {url}</p>)}
      {!!source.music?.length&&<p className="meta">Musikklenkene er kun til kontroll.</p>}
    </section>)}
  </div>;
}
