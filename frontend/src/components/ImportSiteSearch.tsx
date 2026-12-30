import {useEffect, useRef, useState} from "react";
import {ImportOfficialSite} from "./ImportOfficialSite";
import {ApiError, searchImportSite, type ImportReviewCommand, type ImportReviewDetail, type WebPurpose} from "../api";

const messages: Record<string,string> = {
  FOUND: "Kontroller riktig virksomhet i en uavhengig kilde og skriv hele adressen i Nettside. Domenet alene er ikke en bekreftelse.",
  EMPTY: "Ingen egnede domener i treffene.",
  RATE_LIMITED: "Brave har begrenset antall oppslag. Søket er brukt.",
  FAILED: "Søket mislyktes. Kontroller nettsiden manuelt.",
  BUSY: "Et annet oppslag pågår. Prøv igjen om litt.",
  USED: "Nettsøket er brukt for denne aktøren i analysen.",
  EXHAUSTED: "Alle 20 nettsøk i prøven er brukt.",
  EXPIRED: "Treffene er utløpt. Kontroller domenet manuelt.",
  LOST: "Ukjent resultat. Åpne kandidaten på nytt for å se om søket er brukt.",
  STALE: "Åpne kandidaten på nytt og kontroller navnet og tilgangen.",
  DISABLED: "Nettsøk er slått av. Du kan skrive inn adressen selv.",
};

export type PublicLookupProps = {
  tenant:number; job:number; detail:ImportReviewDetail; disabled:boolean;
  confirmedPublicName?:[string, (value:string)=>void];
};

export function lookupScope({tenant,job,detail}:PublicLookupProps) {
  return JSON.stringify([tenant,job,detail.analysis_id,detail.analysis_revision,detail.review.ordinal,
    detail.review.decisions.identity?.mode,detail.review.decisions.identity?.target_id,
    detail.review.decisions.identity?.stamp]);
}

export function currentField(detail:ImportReviewDetail, field:string) {
  const decision=detail.review.decisions.fields?.[field];
  const existing=detail.matches.find(row=>row.id===detail.review.decisions.identity?.target_id)?.profile?.[field];
  if (decision?.mode==="KEEP") return existing;
  if (decision?.mode==="VALUE") return decision.value;
  if (decision?.mode==="SOURCE_OPTION") return detail.candidate.conflicts[field]?.[decision.index??-1];
  return detail.candidate.fields[field] || existing;
}

// The name is checked separately from permission to use a particular provider.
// Keep responses in this mounted candidate only, never in persistent review state.
export function usePublicLookup<T extends {status:string}>(
  props:PublicLookupProps, option:ImportReviewDetail["site_search"],
  lookup:(tenant:number,job:number,revision:number,ordinal:number,name:string,expected:number)=>Promise<T>,
) {
  const [result,setResult]=useState<T>();
  const [status,setStatus]=useState<string>();
  const {tenant,job,detail,disabled}=props;
  const localConfirmation=useState("");
  const [confirmation,setConfirmation]=props.confirmedPublicName??localConfirmation;
  const request=useRef(0);
  const sending=useRef(false);
  const {ordinal,revision}=detail.review;
  const name=option?.name;
  const confirmationKey=JSON.stringify([lookupScope(props),name]);
  const checked=Boolean(option?.confirmed || (name && confirmation===confirmationKey));
  useEffect(()=>{
    // Ignore a late result after the user has edited a field or moved on.
    return ()=>{request.current++;sending.current=false;};
  },[revision]);
  useEffect(()=>{
    if (status==="PENDING" && !sending.current) setStatus("STALE");
  },[revision,status]);
  useEffect(()=>{
    if (!result) return;
    const timer=window.setTimeout(()=>{setResult(undefined);setStatus("EXPIRED");},120000);
    return ()=>window.clearTimeout(timer);
  },[result]);
  const current=status??option?.status;
  const available=current==="AVAILABLE"||current==="BUSY";
  const submit=async()=>{
    if (!available || !name || disabled || !checked || sending.current) return;
    const epoch=++request.current;
    sending.current=true;
    setStatus("PENDING");
    try {
      const response=await lookup(tenant,job,detail.analysis_revision,ordinal,name,revision);
      if (epoch!==request.current) return;
      if (response.status==="FOUND") setResult(response);
      setStatus(response.status);
    } catch (error) {
      if (epoch===request.current) setStatus(error instanceof ApiError && [401,403,409].includes(error.status)?"STALE":"LOST");
    } finally {
      if (epoch===request.current) sending.current=false;
    }
  };
  return {result,status:current,available,checked,submit,confirm:(value:boolean)=>setConfirmation(value?confirmationKey:"")};
}

type SiteProps=PublicLookupProps & {change?:(command:ImportReviewCommand)=>unknown};

function siteStatus(detail:ImportReviewDetail) {
  const current=currentField(detail,"website");
  const registry=detail.sources.find(row=>row.provider==="BRREG"&&row.fields.website);
  const pages=detail.sources.filter(row=>row.provider==="OFFICIAL");
  const links=new Set(pages.flatMap(row=>Object.keys(row.fields).filter(field=>
    field.endsWith("_url")&&row.fields[field]!==currentField(detail,field))));
  const summary=[];
  if(!current && registry)summary.push("Nettside foreslått i Brønnøysundregistrene");
  if(links.size)summary.push(links.size===1?"Én lenke foreslått":links.size+" lenker foreslått");
  if(summary.length)return summary.join(" · ");
  if(pages.some(row=>row.outcome==="DISABLED"))return "Henting fra offisielle sider er slått av.";
  if(pages.some(row=>row.outcome==="CONFLICT"))return "Nettstedet må kontrolleres på nytt.";
  if(pages.some(row=>row.outcome==="NO_RESULT"))return "Ingen feltforslag fra den kontrollerte siden.";
  if(pages.some(row=>row.outcome&&row.outcome!=="FOUND"))return "Den offisielle siden kunne ikke leses.";
  if(pages.length)return "Se de kontrollerte sidene under Kilder.";
  if(detail.card?.research?.fields.website||detail.review.decisions.fields?.website?.model_source)return "";
  switch (detail.enrichment_status) {
    case "NOT_REQUESTED":return "Ingen profilberikelse valgt. Du kan redigere nettside og lenker selv.";
    case "NOT_PLANNED":return "Ingen lagret plan for profilberikelse. Du kan fylle ut feltene selv.";
    case "SOURCE_CONFLICT":return "Avklar motstridende kildeopplysninger før du bruker eksterne forslag.";
    case "NO_GAP":return "Opplysningene var utfylt ved analysen.";
    case "NO_BASIS":
      if (current)return "Analysen hadde ingen bekreftet nettside. Kontroller adressen i kortet.";
      if(detail.site_search)return "Analysen manglet nummer eller bekreftet nettside.";
      if(detail.brreg_search)return "Du kan søke på navn under Identitet og matching.";
      return "Analysen manglet grunnlag. Nettsøk er utilgjengelig for dette kortet. Fyll inn adressen selv.";
    case "PLANNED":
      if(!current&&!detail.site_search)return "Ingen bekreftet nettside fra analysen. Du kan fylle inn adressen selv.";
  }
  return "";
}

export function ImportSiteSearch(props:SiteProps) {
  if(props.detail.candidate.type!=="actor")return null;
  const scope=lookupScope(props);
  return <>
    {props.detail.site_search?.purposes
      ? <TrialSite key={JSON.stringify([scope,props.detail.site_search.name,props.detail.review.revision])} {...props}/>
      : <Site key={scope} {...props}/>}
    {props.change&&props.detail.official_site&&
      <ImportOfficialSite key={JSON.stringify([scope,props.detail.review.revision,
        props.detail.official_site.website,props.detail.official_site.status])} {...props} change={props.change}/>}
  </>;
}

const actionNames:Record<WebPurpose,string>={
  OFFICIAL:"Finn mulig nettside", SOCIAL:"Finn sosiale profiler", REFINED:"Søk etter offisiell kontakt i Norge",
};

function TrialSite(props:SiteProps) {
  const {detail,disabled}=props;
  const option=detail.site_search!;
  const summary=detail.official_site?"":siteStatus(detail);
  const [remaining,setRemaining]=useState(option.remaining??0);
  const local=useState("");
  const shared={...props,confirmedPublicName:props.confirmedPublicName??local};
  const lookup=(purpose:WebPurpose)=>async(...args:[number,number,number,number,string,number])=>{
    const data=await searchImportSite(...args,purpose);
    if(data.status==="EXHAUSTED") setRemaining(0);
    else if(data.remaining!==undefined)setRemaining(data.remaining);
    return data;
  };
  const extra=(purpose:"SOCIAL"|"REFINED")=>({...option,status:option.purposes?.[purpose]??"DISABLED"});
  const official=usePublicLookup(shared,option,lookup("OFFICIAL"));
  const social=usePublicLookup(shared,extra("SOCIAL"),lookup("SOCIAL"));
  const refined=usePublicLookup(shared,extra("REFINED"),lookup("REFINED"));
  const actions={OFFICIAL:official,SOCIAL:social,REFINED:refined};
  const pending=Object.values(actions).some(item=>item.status==="PENDING");
  const available=remaining>0 && Object.values(actions).some(item=>item.available);
  return <div className="import-review-source import-site-search">
    {summary && <p className="meta">{summary}</p>}
    {available && <>
      {option.confirmed ? <p className="meta">Offentlig virksomhetsnavn bekreftet · {option.name}</p> :
        <label><input type="checkbox" checked={official.checked} disabled={disabled||pending}
          onChange={event=>official.confirm(event.target.checked)}/>
          <span>Jeg bekrefter at «{option.name}» er det offentlige virksomhetsnavnet.</span>
        </label>}
      <p className="meta">Brave søker med navnet og valgt avgrensning. Treffene vises i to minutter og lagres ikke.</p>
      <p className="meta">Ett oppslag per valg · 0,005 USD · {remaining} igjen for nett og bilder.</p>
    </>}
    {remaining===0&&<p role="status">Felles søkebudsjett på 25 USD er brukt. Du kan fylle ut feltene selv.</p>}
    {(Object.keys(actions) as WebPurpose[]).map(purpose=>{
      const {available:ready,status,result,submit}=actions[purpose];
      if(status==="DISABLED"||status==="EXHAUSTED"||(!remaining&&ready))return null;
      return <div key={purpose}>
        {ready?<button type="button" className="ghost-button" disabled={!official.checked||disabled||pending}
          onClick={submit}>{actionNames[purpose]}</button>:<strong>{actionNames[purpose]}</strong>}
        {status==="PENDING"&&<p role="status">Søker …</p>}
        {status&&messages[status]&&<p role="status" className="meta">{status==="USED"?"Søket er brukt.":
          status==="FOUND"&&purpose==="SOCIAL"?"Kontroller profilen i en uavhengig kilde før du fyller inn lenken.":messages[status]}</p>}
        {result?.domains.map(hit=><p key={hit.url??hit.domain}>{hit.url??hit.domain} · {hit.name_in_title?"Navn i sidetittel":"Usikkert treff"}</p>)}
      </div>;
    })}
  </div>;
}

function Site(props:SiteProps) {
  const {detail,disabled}=props;
  const option=detail.site_search;
  const {status,available,checked,result,confirm,submit}=usePublicLookup(props,option,searchImportSite);
  const summary=detail.official_site?"":siteStatus(detail);
  if (!option) return summary?<p className="meta">{summary}</p>:null;
  return <div className="import-review-source import-site-search">
    {summary && <p className="meta">{summary}</p>}
    {available && <>
      {option.confirmed ? <p className="meta">Offentlig virksomhetsnavn bekreftet · {option.name}</p> :
        <label><input type="checkbox" checked={checked} disabled={disabled} onChange={event=>confirm(event.target.checked)}/>
          <span>Jeg bekrefter at «{option.name}» er det offentlige virksomhetsnavnet.</span>
        </label>}
      <p className="meta">Brave søker bare etter navnet. Domenene vises i to minutter og lagres ikke.</p>
      <button type="button" className="ghost-button" disabled={!checked || disabled} onClick={submit}>Finn mulig nettside</button>
    </>}
    {status==="PENDING" && <p role="status">Søker …</p>}
    {status && messages[status] && <p role="status" className="meta">{messages[status]}</p>}
    {result?.domains.map(hit=><p key={hit.domain}>{hit.domain} · {hit.name_in_title?"Navn i sidetittel":"Usikkert treff"}</p>)}
  </div>;
}
