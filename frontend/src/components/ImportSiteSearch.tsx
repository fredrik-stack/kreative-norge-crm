import {useEffect, useRef, useState} from "react";
import {ImportOfficialSite} from "./ImportOfficialSite";
import {offerScope,secondarySearch,type FieldOffers} from "./ImportSearchWindow";
import {hintLifetime,useSearchExpiry} from "./useSearchExpiry";
import {ApiError, searchImportSite, type ImportReviewCommand, type ImportReviewDetail, type WebPurpose} from "../api";

const messages: Record<string,string> = {
  FOUND: "Kontroller riktig virksomhet i en uavhengig kilde og skriv hele adressen i Nettside. Domenet alene er ikke en bekreftelse.",
  EMPTY: "Ingen egnede domener i treffene.",
  RATE_LIMITED: "Brave har begrenset antall oppslag. Søket er brukt.",
  FAILED: "Søket mislyktes. Kontroller nettsiden manuelt.",
  BUSY: "Et annet oppslag pågår. Prøv igjen om litt.",
  USED: "Nettsøket er brukt for denne aktøren i analysen.",
  EXHAUSTED: "Ingen flere nettsøk er tilgjengelige.",
  EXPIRED: "Søket er utløpt. Du kan fylle inn lenken fra en uavhengig kilde eller gå videre.",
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
  const [hint,setHint]=useState<{result:T;expires:number}>();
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
  useSearchExpiry(hint?.expires,()=>{setHint(undefined);setStatus("EXPIRED");});
  const current=status??option?.status;
  const available=current==="AVAILABLE"||current==="BUSY";
  const submit=async()=>{
    if (!available || !name || disabled || !checked || sending.current || document.hidden) return;
    const epoch=++request.current;
    const expires=Date.now()+hintLifetime;
    sending.current=true;
    setStatus("PENDING");
    try {
      const response=await lookup(tenant,job,detail.analysis_revision,ordinal,name,revision);
      if (epoch!==request.current) return;
      if (response.status==="FOUND") {
        if(Date.now()>=expires){setStatus("EXPIRED");return;}
        setHint({result:response,expires});
      }
      setStatus(response.status);
    } catch (error) {
      if (epoch===request.current) setStatus(error instanceof ApiError && [401,403,409].includes(error.status)?"STALE":"LOST");
    } finally {
      if (epoch===request.current) sending.current=false;
    }
  };
  return {result:hint?.result,status:current,available,checked,submit,confirm:(value:boolean)=>setConfirmation(value?confirmationKey:"")};
}

type SiteProps=PublicLookupProps & {offers?:FieldOffers;change?:(command:ImportReviewCommand)=>unknown};

function siteStatus(detail:ImportReviewDetail) {
  if(detail.card?.discovery||detail.card?.research||detail.card?.research_status)return "";
  if(!detail.review.decisions.identity&&!detail.proposed_identity&&detail.matches.length)
    return "Velg riktig aktør først.";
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
  if(pages.some(row=>row.outcome&&row.outcome!=="FOUND"&&row.outcome!=="NO_RESULT"))return "Kunne ikke lese nettsiden.";
  if(pages.some(row=>row.outcome==="NO_RESULT"))return "Ingen feltforslag fra den kontrollerte siden.";
  if(pages.length)return "Se de kontrollerte sidene under Kilder.";
  if(detail.review.decisions.fields?.website?.model_source)return "";
  if(detail.external_restricted)return "Nett- og bildesøk krever en klarert virksomhet utenfor ENK. Du kan fylle ut feltene selv.";
  switch (detail.enrichment_status) {
    case "NO_BASIS":return current?"Analysen hadde ingen bekreftet nettside. Kontroller adressen i kortet.":"";
    case "NOT_REQUESTED":return "Ingen profilberikelse valgt. Du kan redigere nettside og lenker selv.";
    case "NOT_PLANNED":return "Ingen lagret plan for profilberikelse. Du kan fylle ut feltene selv.";
    case "SOURCE_CONFLICT":return "Avklar motstridende kildeopplysninger før du bruker eksterne forslag.";
    case "NO_GAP":return "Opplysningene var utfylt ved analysen.";
  }
  return "";
}

export function ImportSiteSearch(props:SiteProps) {
  if(props.detail.candidate.type!=="actor")return null;
  const {detail}=props;
  // Research permission alone never enables a Brave lookup.
  if(detail.card?.discovery&&!detail.site_search?.confirmed)return null;
  const scope=lookupScope(props);
  const currentOffers=props.offers?.scope===offerScope(detail)?props.offers:undefined;
  const group=currentOffers?.group;
  const page=group?.PAGE;
  const official=detail.card?.discovery?undefined:detail.official_site;
  // A completed page lookup is already visible under the relevant fields. Do
  // not offer to fetch it again while the card still has pre-search metadata.
  const current=page&&official?{...detail,official_site:{...official,status:page.status,contact_status:page.contact_status,sources:page.sources??[]}}:detail;
  return <>
    {detail.site_search?.purposes
      ? <TrialSite key={JSON.stringify([scope,detail.site_search.name,Object.keys(detail.site_search.purposes).sort()])} {...props} offers={currentOffers} group={group}/>
      : <Site key={JSON.stringify([scope,detail.site_search?.name])} {...props} offers={currentOffers}/>}
    {props.change&&official&&
      <ImportOfficialSite key={JSON.stringify([scope,detail.review.revision,
        official.website,official.status])} {...props} group={!!page} detail={current} change={props.change}/>}
  </>;
}

const actionNames:Record<WebPurpose,string>={
  OFFICIAL:"Finn mulig nettside", SOCIAL:"Finn sosiale profiler", REFINED:"Søk etter kontaktside",
};
const labels:Record<WebPurpose,string>={OFFICIAL:"Nettside",SOCIAL:"Sosiale profiler",REFINED:"Kontaktside"};

function TrialSite(props:SiteProps & {group?:FieldOffers["group"]}) {
  const {detail,disabled,group}=props;
  const secondary=secondarySearch(detail);
  const option=detail.site_search!;
  const summary=detail.official_site?"":siteStatus(detail);
  const [balance,setBalance]=useState(option.remaining??0);
  const remaining=Math.min(balance,option.remaining??0,group?.SOCIAL?.remaining??Infinity,group?.OFFICIAL?.remaining??Infinity);
  const local=useState("");
  const shared={...props,confirmedPublicName:props.confirmedPublicName??local};
  const lookup=(purpose:WebPurpose)=>async(...args:[number,number,number,number,string,number])=>{
    const data=await searchImportSite(...args,purpose);
    if(data.status==="EXHAUSTED") setBalance(0);
    else if(data.remaining!==undefined)setBalance(data.remaining);
    return data;
  };
  const extra=(purpose:"SOCIAL"|"REFINED")=>({...option,status:option.purposes?.[purpose]??"DISABLED"});
  const official=usePublicLookup(shared,option,lookup("OFFICIAL"));
  const social=usePublicLookup(shared,extra("SOCIAL"),lookup("SOCIAL"));
  const refined=usePublicLookup(shared,extra("REFINED"),lookup("REFINED"));
  const actions={OFFICIAL:official,SOCIAL:social,REFINED:refined};
  const pending=Object.values(actions).some(item=>item.status==="PENDING");
  const missingContact=["email","phone"].some(field=>!currentField(detail,field));
  const statusFor=(purpose:WebPurpose)=>{
    const status=actions[purpose].status;
    if(purpose==="REFINED")return !missingContact&&actions[purpose].available?"DISABLED":status;
    if(group?.[purpose]&&group[purpose].status!=="BUSY"&&actions[purpose].available)return "USED";
    return status;
  };
  const purposes=Object.keys(actions) as WebPurpose[];
  const available=(purpose:WebPurpose)=>remaining>0&&["AVAILABLE","BUSY"].includes(statusFor(purpose)??"");
  const permission=purposes.some(available)&&!option.confirmed&&
    <label><input type="checkbox" checked={official.checked} disabled={disabled||pending}
      onChange={event=>official.confirm(event.target.checked)}/>
      <span>Jeg bekrefter at «{option.name}» er det offentlige virksomhetsnavnet.</span>
    </label>;
  const action=(purpose:WebPurpose)=>{
    const {result,submit}=actions[purpose];
    const status=statusFor(purpose);
    if(!status||["DISABLED","EXHAUSTED","USED"].includes(status)||(!remaining&&actions[purpose].available))return null;
    const message=purpose==="SOCIAL"&&status==="EMPTY"?"Ingen egnede sosiale profiler.":messages[status];
    return <div key={purpose}>
      {available(purpose)?<button type="button" className="ghost-button" disabled={!official.checked||disabled||pending}
          onClick={submit}>{actionNames[purpose]}</button>:<strong>{labels[purpose]}</strong>}
      {status==="PENDING"&&<p role="status">Søker …</p>}
      {status==="FOUND"?<p className="meta">Kun til kontroll · Bekreft lenken i en uavhengig kilde før du fyller den inn.</p>:
        message&&<p role="status" className="meta">{message}</p>}
      {result?.domains.map(hit=><p key={hit.url??hit.domain}>{hit.url??hit.domain} · {hit.name_in_title?"Navn i sidetittel":"Usikkert treff"}</p>)}
    </div>;
  };
  const primary=available("OFFICIAL")||available("SOCIAL");
  const additional=action("REFINED");
  const notice=<p className="meta">Brave søker med virksomhetsnavnet. Treff vises i to minutter og lagres ikke.</p>;
  if(secondary){
    const first=action("OFFICIAL"),second=action("SOCIAL");
    const hints=webHints(group);
    if(!first&&!second&&!additional&&!hints.length)return null;
    return <details className="import-review-source import-site-search">
      <summary>Flere søk</summary>
      {(primary||available("REFINED"))&&<>{notice}{permission}</>}
      {hints}
      {first}
      {second}
      {additional}
    </details>;
  }
  return <div className="import-review-source import-site-search">
    {summary&&<p className="meta">{summary}</p>}
    {remaining===0&&<p role="status">Du kan fylle ut feltene selv eller gå videre.</p>}
    {primary&&<>{notice}{permission}</>}
    {action("OFFICIAL")}
    {action("SOCIAL")}
    {additional&&<details>
      <summary>Flere søk</summary>
      {available("REFINED")&&<>
        <p className="meta">Ekstra nettsøk med søkeord for kontakt i Norge. Sjekk adressen hos virksomheten.</p>
        {!primary&&<>{notice}{permission}</>}
      </>}
      {additional}
    </details>}

  </div>;
}

function webHints(group?:FieldOffers["group"]){
  return (["OFFICIAL","SOCIAL"] as const).flatMap(purpose=>{
    const result=group?.[purpose];
    if(!result||result.status==="USED")return [];
    const hits=result.status==="FOUND"?result.domains:undefined;
    const message=hits?.length?"Kun til kontroll · Bekreft lenken i en uavhengig kilde.":
      result.status==="EMPTY"?"Ingen egnede treff.":messages[result.status];
    if(!message)return [];
    return [<div key={purpose}>
      <strong>{labels[purpose]}</strong>
      <p className="meta">{message}</p>
      {hits?.map(hit=><p key={hit.url??hit.domain}>{hit.url??hit.domain}</p>)}
    </div>];
  });
}

function Site(props:SiteProps) {
  const {detail,disabled}=props;
  const option=detail.site_search;
  const secondary=secondarySearch(detail);
  const group=secondary?props.offers?.group:undefined;
  const {status,available,checked,result,confirm,submit}=usePublicLookup(props,option,searchImportSite);
  const summary=detail.official_site?"":siteStatus(detail);
  if (!option) return summary?<p className="meta">{summary}</p>:null;
  const content=<div className="import-review-source import-site-search">
    {summary && <p className="meta">{summary}</p>}
    {webHints(group)}
    {available && (!group?.OFFICIAL||group.OFFICIAL.status==="BUSY") && <>
      {option.confirmed ? <p className="meta">Offentlig virksomhetsnavn bekreftet · {option.name}</p> :
        <label><input type="checkbox" checked={checked} disabled={disabled} onChange={event=>confirm(event.target.checked)}/>
          <span>Jeg bekrefter at «{option.name}» er det offentlige virksomhetsnavnet.</span>
        </label>}
      <p className="meta">Brave søker bare etter navnet. Domenene vises i to minutter og lagres ikke.</p>
      <button type="button" className="ghost-button" disabled={!checked || disabled} onClick={submit}>Finn mulig nettside</button>
    </>}
    {status==="PENDING" && <p role="status">Søker …</p>}
    {!group?.OFFICIAL&&status && messages[status] && <p role="status" className="meta">{status==="FOUND"?"Kun til kontroll · ":""}{messages[status]}</p>}
    {result?.domains.map(hit=><p key={hit.domain}>{hit.domain} · {hit.name_in_title?"Navn i sidetittel":"Usikkert treff"}</p>)}
  </div>;
  return secondary?<details><summary>Flere søk</summary>{content}</details>:content;
}
