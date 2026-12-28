import {useEffect, useRef, useState} from "react";
import {searchImportSite, type ImportReviewDetail, type SiteResults} from "../api";

const messages: Record<string,string> = {
  FOUND: "Kontroller domenet mot en uavhengig kilde før du fyller inn nettsiden.",
  EMPTY: "Ingen egnede domener i treffene.",
  RATE_LIMITED: "Brave har begrenset antall oppslag. Søket er brukt.",
  FAILED: "Søket mislyktes. Kontroller nettsiden manuelt.",
  BUSY: "Et annet oppslag pågår. Prøv igjen om litt.",
  USED: "Nettsøket er brukt for denne aktøren i analysen.",
  EXHAUSTED: "Alle 20 nettsøk i prøven er brukt.",
  EXPIRED: "Treffene er utløpt. Kontroller domenet manuelt.",
  LOST: "Ukjent resultat. Åpne kandidaten på nytt for å se om søket er brukt.",
};

export function ImportSiteSearch({tenant, job, detail, disabled}: {
  tenant:number; job:number; detail:ImportReviewDetail; disabled:boolean;
}) {
  const option = detail.site_search;
  const [result,setResult] = useState<SiteResults>();
  const [confirmedAt,setConfirmed] = useState<number>();
  const confirmed=confirmedAt===detail.review.revision;
  const sending = useRef(false);
  const [pending,setPending] = useState(false);
  useEffect(()=>{
    if (!result?.domains.length) return;
    const timer = window.setTimeout(()=>setResult({status:"EXPIRED",domains:[]}), 120000);
    return ()=>window.clearTimeout(timer);
  },[result]);
  if (!option) return null;
  const status = result?.status ?? option.status;
  const submit = async () => {
    if (disabled || !confirmed || sending.current) return;
    sending.current=true;
    setPending(true);
    try {
      setResult(await searchImportSite(tenant,job,detail.analysis_revision,detail.review.ordinal,option.name,detail.review.revision));
    } catch {
      setResult({status:"LOST",domains:[]});
    } finally {
      sending.current=false;
      setPending(false);
    }
  };
  return <div className="import-review-source import-site-search">
    {(status==="AVAILABLE" || status==="BUSY") && <>
      <label><input type="checkbox" checked={confirmed} disabled={disabled||pending}
        onChange={event=>setConfirmed(event.target.checked?detail.review.revision:undefined)}/>
        <span>Jeg kan sende det offentlige virksomhetsnavnet «{option.name}» til Brave.</span>
      </label>
      <button type="button" className="ghost-button" disabled={!confirmed || disabled || pending}
        onClick={submit}>{pending?"Søker …":"Finn mulig nettside"}</button>
    </>}
    {!pending && messages[status] && <p role="status" className="meta">{messages[status]}</p>}
    {result?.domains.map(hit=><p key={hit.domain}>{hit.domain} · {hit.name_in_title?"Navn i sidetittel":"Usikkert treff"}</p>)}
  </div>;
}
