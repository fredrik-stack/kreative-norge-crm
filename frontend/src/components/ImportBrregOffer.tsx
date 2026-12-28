import {useState} from "react";
import {searchImportRegistry, type ImportReviewCommand, type ImportReviewDetail, type RegistrySearchHit} from "../api";
import {lookupScope, usePublicLookup, type PublicLookupProps} from "./ImportSiteSearch";
import "./ImportBrregOffer.css";

type Props=PublicLookupProps & {onChange:(command:ImportReviewCommand)=>unknown};
type Source=ImportReviewDetail["sources"][number];
const messages:Record<string,string>={
  BUSY:"Et annet oppslag pågår. Prøv igjen om litt.",
  EMPTY:"Ingen aktive treff på navnet. Kontroller navnet eller oppgi organisasjonsnummeret.",
  NOT_FOUND:"Ingen registertreff. Kontroller organisasjonsnummeret.",
  CONFLICT:"Opplysningene stemmer ikke overens. Kontroller nummeret og nettsiden hver for seg.",
  DELETED:"Enheten er slettet eller nedlagt. Kontroller organisasjonsnummeret.",
  USED:"Navnesøket er brukt. Du kan fortsatt fylle ut opplysningene selv.",
  RATE_LIMITED:"BRREG har begrenset antall oppslag. Navnesøket er brukt.",
  EXPIRED:"Trefflisten er utløpt. Lagrede feltvalg er beholdt.",
  LOST:"Ukjent resultat. Åpne kandidaten på nytt for å se om søket er brukt.",
  STALE:"Åpne kandidaten på nytt og kontroller navnet og tilgangen.",
  DISABLED:"Registeroppslag er slått av.",
  NO_BASIS:"Kontroller organisasjonsnummeret.",
};
const labels={org_number:"Organisasjonsnummer",name:"Aktørnavn",website:"Nettside",category:"Kategori"};

function current(detail:ImportReviewDetail, field:string) {
  const decision=detail.review.decisions.fields?.[field];
  const existing=detail.matches.find(row=>row.id===detail.review.decisions.identity?.target_id)?.profile?.[field];
  if (decision?.mode==="KEEP") return existing;
  if (decision?.mode==="VALUE") return decision.value;
  if (decision?.mode==="SOURCE_OPTION") return detail.candidate.conflicts[field]?.[decision.index??-1];
  return detail.candidate.fields[field] || existing;
}

function fromSource(source:Source):RegistrySearchHit {
  return {name:source.fields.name,org_number:source.fields.org_number,unit_type:source.unit_type??"enhet",
    municipalities:source.municipality,website_url:source.fields.website};
}

function Offer({hit,source,detail,disabled,onChange}:Props & {hit:RegistrySearchHit;source?:Source}) {
  const [expanded,setExpanded]=useState(false);
  const fields={org_number:hit.org_number, name:hit.name, website:hit.website_url,category:source?.fields.category};
  const changes=(Object.keys(fields) as (keyof typeof fields)[]).filter(key=>fields[key] && fields[key]!==current(detail,key));
  return <div className="import-review-source import-brreg-offer">
    <div>
      <strong>Brønnøysundregistrene · {hit.name}</strong>
      <p className="meta">{[hit.org_number,hit.municipalities,hit.unit_type==="underenhet"?"Underenhet":"Hovedenhet"].filter(Boolean).join(" · ")}</p>
      {source?.industry && <p className="meta">Registrert næring · {source.industry}</p>}
      {source?.url.startsWith("https://data.brreg.no/") && <a href={source.url} target="_blank" rel="noreferrer">Åpne kilde</a>}
    </div>
    {changes.length>0 ? <button className="ghost-button" type="button" aria-expanded={expanded}
      disabled={disabled} onClick={()=>setExpanded(!expanded)}>Bruk BRREG-data</button> :
      <span className="meta">Feltene samsvarer</span>}
    {expanded && changes.length>0 && <div className="import-brreg-fields">
      <p>Velg ett felt om gangen. Aktørnavnet beholdes til du selv velger å endre det.</p>
      {changes.map(field=>{
        const old=current(detail,field);
        return <button key={field} type="button" className="ghost-button" disabled={disabled}
          onClick={()=>onChange(source ? {type:"SOURCE",field,source_id:source.id,expected_stamp:detail.crm_field_stamps[field]} :
            {type:"FIELD",field,mode:"VALUE",value:fields[field],expected_stamp:detail.crm_field_stamps[field]})}>
          {labels[field]} · {old?String(old):"Tomt"} → {fields[field]}
        </button>;
      })}
    </div>}
  </div>;
}

export function ImportBrregOffer(props:Props) {
  if (props.detail.candidate.type!=="actor") return null;
  return <Registry key={lookupScope(props)} {...props}/>;
}

function Registry(props:Props) {
  const {detail,disabled}=props;
  const option=detail.brreg_search;
  const search=usePublicLookup(props,option,searchImportRegistry);
  const sources=detail.sources.filter(row=>row.provider==="BRREG");
  const source=sources.find(row=>row.fields.org_number && row.fields.name);
  const number=current(detail,"org_number");
  const numberChoice=detail.review.decisions.fields?.org_number;
  const eligible=detail.review.status!=="APPROVED" && detail.review.status!=="SKIPPED";
  const hits=eligible && !source ? search.result?.hits.filter(hit=>
    (!number || hit.org_number===number) && (!detail.review.decisions.fields?.name || hit.name===current(detail,"name")))??[]:[];
  const status=sources[sources.length-1]?.outcome??search.status;
  if (source) return <Offer hit={fromSource(source)} source={source} {...props}/>;
  if (!option && !hits.length && !sources.length) return null;
  return <div className="import-site-search">
    {search.available && option && <>
      {option.confirmed ? <p className="meta">Offentlig virksomhetsnavn bekreftet · {option.name}</p> :
        <label><input type="checkbox" checked={search.checked} disabled={disabled}
          onChange={event=>search.confirm(event.target.checked)}/>
          <span>Jeg bekrefter at «{option.name}» er et offentlig virksomhetsnavn.</span>
        </label>}
      <button type="button" className="ghost-button" disabled={disabled||!search.checked}
        onClick={search.submit}>Søk på navn i BRREG</button>
    </>}
    {status==="PENDING" && <p role="status">Søker i Brønnøysundregistrene …</p>}
    {status && status!=="PENDING" && status!=="FOUND" && status!=="AVAILABLE" &&
      <p className="meta" role="status">{messages[status]??"Registeret er utilgjengelig. Du kan fylle ut feltene selv."}</p>}
    {hits.length>0 && <>
      <p className="meta">{!numberChoice && hits.length>1 ? "Flere treff. Velg riktig enhet. ":""}Treffene vises i to minutter. Valg av felt kobler ingen CRM-profiler.</p>
      {hits.map(hit=><Offer key={hit.org_number} hit={hit} {...props}/>)}
    </>}
  </div>;
}
