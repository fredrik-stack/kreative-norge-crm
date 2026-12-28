import {useEffect, useRef, useState} from "react";
import {ApiError, searchImportSite, type ImportReviewDetail} from "../api";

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
};

export type PublicLookupProps = {
  tenant:number; job:number; detail:ImportReviewDetail; disabled:boolean;
  confirmedPublicName?:[string, (value:string)=>void];
};

export function lookupScope({tenant,job,detail}:PublicLookupProps) {
  return JSON.stringify([tenant,job,detail.analysis_id,detail.analysis_revision,detail.review.ordinal,
    detail.review.decisions.identity?.target_id]);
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

export function ImportSiteSearch(props:PublicLookupProps) {
  return <Site key={lookupScope(props)} {...props}/>;
}

function Site(props:PublicLookupProps) {
  const {detail,disabled}=props;
  const option=detail.site_search;
  const {status,available,checked,result,confirm,submit}=usePublicLookup(props,option,searchImportSite);
  if (!option) return null;
  return <div className="import-review-source import-site-search">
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
