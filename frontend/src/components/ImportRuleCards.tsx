import type {ImportV2State} from "../api";
import {importEnrichment} from "./ImportSourceStep";

const levels=[
  ["NONE","−","Bruk importen og eksisterende CRM-data. Ingen ekstra oppslag for profil eller kontakt.","Minst ekstra søkearbeid"],
  ["TARGETED","◎","Undersøk manglende opplysninger og det som trengs for å finne riktig oppføring.","Avgrenset søk · færre kilder"],
  ["EXTENDED","✦","Undersøk flere tomme felt, blant annet beskrivelse, sosiale profiler og musikklenker.","Flere søk · vanligvis lengre tid"],
] as const;

export function EnrichmentCards({rule,defaultLevel,onChange}:{
  rule?:{value:unknown};defaultLevel:string;onChange:(level:string)=>void;
}){
  return <div className="import-enrichment">
    <div role="radiogroup" aria-label="Berikelsesnivå" className="import-source-options">
      {levels.map(([value,icon,description,effect])=>
        <label key={value} className="import-source-option">
          <input name="import-enrichment" type="radio" aria-label={importEnrichment[value]} value={value}
            checked={(rule?.value??defaultLevel)===value}
            onChange={()=>onChange(value)} onClick={()=>{if(!rule&&value===defaultLevel)onChange(value);}}/>
          <span aria-hidden="true" className="import-source-icon">{icon}</span>
          <strong>{importEnrichment[value]}</strong><span>{description}</span><small>{effect}</small>
        </label>)}
    </div>
    {rule?<button type="button" className="ghost-button" onClick={()=>onChange("")}>Ingen endring · følg importjobben</button>
       :<p className="meta">Ingen ekstra feltvalg. Foreløpig nivå i importjobben er markert. Andre utvalgsregler beholdes.</p>}
  </div>;
}

export function ImportPreflight({state,office}:{state:ImportV2State;office:string}){
  const {candidates,selection,excluded_candidate_keys:excluded=[],settings}=state.payload;
  const omit=new Set(excluded), selected=new Set(selection.target_keys);
  const all=candidates.filter(row=>!omit.has(row.key));
  const scope=all.filter(row=>selected.has(row.key));
  const counts=state.summary.enrichment_counts;
  const breakdown=levels.flatMap(([level])=>counts?.[level]?[counts[level]+" · "+importEnrichment[level]]:[]);
  return <div className="import-preflight-summary">
    <div><strong>Omfang nå</strong>
      <span>{scope.length} av {all.length} kandidater i jobben</span>
      {state.summary.main_cards!==undefined&&<span>{state.summary.main_cards} hovedkort i hele jobben</span>}
      <span>{[["actor","aktør","aktører"],["person","person","personer"],["link","kobling","koblinger"],["place","sted","steder"]]
        .map(([kind,one,many])=>{const count=scope.filter(candidate=>candidate.type===kind).length;return count+" "+(count===1?one:many);}).join(" · ")}</span>
    </div>
    <div><strong>{office}</strong><span>Gjelder hele jobben.</span>
      <span>Eksisterende profiler knyttes til kontoret ved fullføring. Tilknytningen bevarer opplysninger og bilde.</span></div>
    <div><strong>Berikelse og bilder</strong>
      {breakdown.length?breakdown.map(item=><span key={item}>{item}</span>):
        <span>{counts?"Ingen aktør- eller personprofiler":"Jobbens standard · "+importEnrichment[settings.enrichment]}</span>}
      {all.some(row=>row.type==="actor")&&<span>Godkjente bilder beholdes. For øvrige aktører søkes det etter forslag.</span>}
    </div>
  </div>;
}
