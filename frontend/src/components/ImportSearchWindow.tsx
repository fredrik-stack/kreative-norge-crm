import {useEffect, useRef, useState} from "react";
import {
  importSearchOffer,importSearchOverview,readImportModel,type ImportReviewCommand,type ImportReviewDetail,type ImportReviewQueue,
  type SearchConsent,type SearchOffer,type SearchOverview,type SearchPurpose,
} from "../api";

// Owned by the mounted job view. A late response can only arm its old visit.
export type SearchVisit={run?:number};
const visit=(tenant:number,job:number,run:number)=>[tenant,job,run].join("/");

const modelNames:Record<string,string>={
  "gpt-5.4-mini-2026-03-17":"GPT-5.4 mini","gpt-6-luna":"GPT-6 Luna","gpt-6.1-terra":"GPT-6.1 Terra",
  "gpt-6.2-sol":"GPT-6.2 Sol","gpt-6.3-astra":"GPT-6.3 Astra",
};

export function SearchApproval({tenant,job,revision,disabled,onSelect}:{
  tenant:number;job:number;revision:number;disabled:boolean;onSelect:(value?:SearchConsent)=>void;
}){
  const [overview,setOverview]=useState<SearchOverview>();
  const [chosen,setChosen]=useState<number[]>([]);
  const [model,setModel]=useState(false);
  const [checked,setChecked]=useState(false);
  const [failed,setFailed]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    setModel(false);setChecked(false);onSelect(undefined);setFailed(false);setOverview(undefined);
    void importSearchOverview(tenant,job,controller.signal).then(data=>{
      if(controller.signal.aborted||!data.available||data.revision!==revision)return;
      setOverview(data);setChosen(data.rows.map(row=>row.ordinal));
    }).catch(()=>{if(!controller.signal.aborted)setFailed(true);});
    return ()=>controller.abort();
  },[tenant,job,revision,onSelect]);
  if(failed)return <p role="alert">Søkegrunnlaget kunne ikke kontrolleres. Gruppeoppslag er av.</p>;
  if(!overview?.available||!overview.rows.length)return null;
  const limit=Math.min(overview.remaining,chosen.length*3);
  const actors=chosen.filter(i=>overview.model?.ordinals.includes(i));
  const confirm=(value:boolean,ai=model)=>{
    setModel(ai);
    setChecked(value);
    onSelect(value||ai?{basis:overview.basis,ordinals:value?chosen:[],
      ...(ai&&overview.model?{model:{basis:overview.model.basis,ordinals:actors}}:{})}:undefined);
  };
  return <fieldset disabled={disabled}>
    <legend>Utvidet beriket søk</legend>
    <p>Kontroller virksomhetsnavnene. Fjern private eller usikre oppføringer.</p>
    {overview.rows.map(({name,ordinal,place})=><div key={ordinal}><label>
      <input type="checkbox" checked={chosen.includes(ordinal)} onChange={e=>{
        confirm(false,false);
        setChosen(e.target.checked?[...chosen,ordinal]:chosen.filter(i=>i!==ordinal));
      }}/> {name}{overview.model?.research&&place?" · "+place:""}</label>{overview.model?.ordinals.includes(ordinal)&&<small> · Klarert KI-grunnlag</small>}</div>)}
    {overview.brave_available!==false&&<>
    <p>{chosen.length} aktører · inntil {limit} automatiske Brave-oppslag · maks {(limit*0.005).toFixed(3)} USD.
      Felles prøvegrense 25 USD. Register og offisielle nettsider kontrolleres der det finnes grunnlag.</p>
    <label><input type="checkbox" checked={checked} disabled={!chosen.length||!limit} onChange={e=>confirm(e.target.checked)}/>
      Jeg bekrefter offentlige virksomhetsnavn og godkjenner oppslag for utvalget ved analyse og gjennomgang.</label></>}
    {overview.model&&<>
      {overview.model.research?<p>OpenAI · {modelNames[overview.model.model_id]??overview.model.model_id} · {actors.length} klarerte virksomheter.
        {" "}Gjenbruk av ferdige forslag fra nettsøk på offentlig virksomhetsnavn og eventuelt sted.
        {" "}Ingen nye modellkall eller kostnader ved gjenbruk. Ingen Brave-treff deles med OpenAI.
        {" "}Inntil {overview.model.max_tools} søkehandlinger per forespørsel. Minst {overview.model.max_usd} USD reservert til eiertesten. Samlet ramme 25 USD.</p>:
      <p>OpenAI · {modelNames[overview.model.model_id]??overview.model.model_id} · {actors.length} klarerte virksomheter · inntil {Math.min(overview.model.remaining,actors.length)} kall.
        Bare godkjente, uavhengige virksomhetsutdrag og feltalternativer. Ingen personopplysninger, CRM-uttrekk eller Brave-treff.
        {overview.model.selectable?" Du velger forslag før godkjenning.":" Isolert sammenligning uten overføring til felt."}
        {" "}Delramme 2 USD. Samlet ramme 10 USD.</p>}
      {overview.model.warning&&<p role="status">Minst 75 % av prøvekvoten er brukt.</p>}
      <label><input type="checkbox" checked={model} disabled={!actors.length||!overview.model.remaining}
        onChange={e=>confirm(checked,e.target.checked)}/> {overview.model.research?
          "Jeg vil bruke ferdige KI-forslag for det klarerte utvalget.":"Jeg godkjenner KI-vurdering av det klarerte utvalget."}</label>
    </>}
    {!model&&!checked&&<p className="meta">Uten godkjenning gjøres bare intern sammenligning for disse aktørene.</p>}
  </fieldset>;
}

export type FieldOffers={scope:string;results:SearchOffer[]};
export const offerScope=(detail:ImportReviewDetail)=>[detail.analysis_id,detail.review.ordinal,detail.review.revision].join("/");
type Props={onFields?:(value:FieldOffers)=>void;searchVisit?:SearchVisit;tenant:number;job:number;detail:ImportReviewDetail;queue:ImportReviewQueue;disabled:boolean;
  change:(command:ImportReviewCommand)=>Promise<boolean>;onImage:()=>void};
type Offer={purpose:SearchPurpose;result:SearchOffer;expires:number;ordinal:number;revision:number};
const services={REGISTRY:"Brønnøysundregistrene",OFFICIAL:"Nettside",SOCIAL:"Sosiale medier",PAGE:"Offisiell side",IMAGE:"Bilder"};
const messages:Record<string,string>={FOUND:"Treff",EMPTY:"Ingen treff",NO_RESULT:"Ingen treff",USED:"Oppslag brukt",
  BUSY:"Tjenesten er opptatt",RATE_LIMITED:"Begrenset av leverandøren",EXHAUSTED:"Kvoten er brukt",EXPIRED:"Treffene er utløpt",
  IDENTITY_REQUIRED:"Venter på identitetsvalg",UNAVAILABLE:"Tjenesten er utilgjengelig",
  AVAILABLE:"Klar for behandling",PENDING:"Vurderer godkjente kilder …",ABSTAINED:"Ingen sikre forslag",
  NO_BASIS:"Ingen sikker kilde",FAILED:"Forslagene kunne ikke hentes",STALE:"Kontroller grunnlaget"};
const order:SearchPurpose[]=["IMAGE","REGISTRY","PAGE","OFFICIAL","SOCIAL"];

export function ImportSearchWindow({onFields,searchVisit,tenant,job,detail,queue,disabled,change,onImage}:Props){
  const id=visit(tenant,job,detail.analysis_id);
  const [enabled,setEnabled]=useState(()=>searchVisit?.run===detail.analysis_id);
  const [offers,setOffers]=useState<Offer[]>([]);
  const [pending,setPending]=useState(false);
  const [rated,setRated]=useState<Record<string,string>>({});
  const [error,setError]=useState("");
  const {ordinal,revision}=detail.review;
  const attempted=useRef(new Set<string>());
  const image=useRef(onImage);image.current=onImage;
  const current=queue.rows.findIndex(r=>r.ordinal===ordinal);
  const approved=current>=0&&queue.rows[current].search_approved&&detail.review.status==="OPEN";
  const next=current<0?undefined:queue.rows[current+1];
  const nextOrdinal=current>=0&&next?.search_approved&&next.status==="OPEN"&&next.match_status==="NONE"?next.ordinal:undefined;
  const ready=!!(detail.proposed_identity||detail.review.decisions.identity);
  const version=detail.analysis_revision;
  useEffect(()=>{if(searchVisit)delete searchVisit.run;},[searchVisit]);
  const visible=useRef<string[]>([]);
  const visibleRoot=useRef(ordinal);
  useEffect(()=>{
    let closed=false;
    setError("");
    const active=approved&&ready;
    const list=active?[{ordinal,revision}]:[];
    if(next&&nextOrdinal!==undefined)list.push({ordinal:nextOrdinal,revision:next.revision});
    visible.current=enabled?list.map(row=>row.ordinal+"/"+row.revision):[];
    visibleRoot.current=ordinal;
    setOffers(old=>old.filter(o=>list.some(row=>row.ordinal===o.ordinal&&row.revision===o.revision)));
    if(!enabled||current<0||!list.length){setPending(false);return;}
    const run=async()=>{
      // Give the next approved image a turn before slower, optional source lookups.
      // Still serial, so the provider lease is released before the next call.
      const work=[...list.map(row=>({row,purpose:order[0]})),
        ...list.flatMap(row=>order.slice(1).map(purpose=>({row,purpose})))];
      const failed=new Set<number>();
      for(const {row,purpose} of work){
        if(failed.has(row.ordinal))continue;
        if(closed)return;
        if(document.hidden){setPending(false);setEnabled(false);return;}
        const key=[id,row.ordinal,row.revision,purpose].join("/");
        if(attempted.current.has(key))continue;
        attempted.current.add(key);
        setPending(true);
        const expires=Date.now()+120000;
        try{
          const result=await importSearchOffer(tenant,job,version,row.ordinal,row.revision,purpose);
          // Navigation may have promoted an in-flight prefetch to the active card.
          if(!visible.current.includes(row.ordinal+"/"+row.revision))return;
          if(result.status==="NOT_PLANNED"||result.status==="USED")continue;
          if(purpose==="IMAGE"&&row.ordinal===visibleRoot.current)image.current();
          if(Date.now()<expires)setOffers(old=>[...old,{...row,expires,purpose,result}]);
        }catch{
          if(!closed&&row.ordinal===ordinal)setError("Oppslaget ble avbrutt. Kontroller felt og tilgang.");
          failed.add(row.ordinal);
        }
      }
      if(!closed)setPending(false);
    };
    const timer=window.setTimeout(()=>void run(),150);
    return ()=>{closed=true;visible.current=[];window.clearTimeout(timer);};
  },[enabled,id,tenant,job,version,ordinal,revision,approved,ready,current,nextOrdinal,next?.revision]);
  useEffect(()=>{
    const deadlines=offers.filter(o=>o.result.status!=="EXPIRED").map(o=>o.expires);
    if(!deadlines.length)return;
    const timer=window.setTimeout(()=>setOffers(old=>old.map(o=>Date.now()>=o.expires?
      {...o,result:{status:"EXPIRED"}}:o)),Math.max(0,Math.min(...deadlines)-Date.now()));
    return ()=>window.clearTimeout(timer);
  },[offers]);
  const scope=offerScope(detail);
  const aiApproved=!!queue.rows[current]?.model_approved&&detail.review.status==="OPEN";
  const aiNext=next?.model_approved&&next.match_status==="NONE"?next.ordinal:undefined;
  const [ai,setAi]=useState<{scope:string;result:SearchOffer}>();
  useEffect(()=>{
    if(!aiApproved&&(!enabled||aiNext===undefined))return;
    const controller=new AbortController();
    const signal=controller.signal;
    let poll=0;
    async function check(i:number,r:number,start:boolean,round=0){
      if(signal.aborted||document.hidden)return;
      const key=[id,i,r,"MODEL"].join("/");
      const send=start&&!attempted.current.has(key);
      if(send)attempted.current.add(key);
      try{
        const result=send?await importSearchOffer(tenant,job,version,i,r,"MODEL"):
          await readImportModel(tenant,job,version,i,r,signal);
        if(signal.aborted||i!==ordinal)return;
        setAi({scope,result});
        if(result.status==="PENDING"&&round<100)
          poll=window.setTimeout(()=>void check(i,r,false,round+1),1500);
      }catch{
        if(!signal.aborted&&i===ordinal)setAi({scope,result:{status:"UNAVAILABLE"}});
      }
    }
    function resume(){
      if(document.hidden)return;
      window.clearTimeout(poll);
      if(aiApproved&&ready)void check(ordinal,revision,enabled);
      if(enabled&&aiNext!==undefined&&next)void check(aiNext,next.revision,true);
    }
    const timer=window.setTimeout(resume,150);
    document.addEventListener("visibilitychange",resume);
    return ()=>{controller.abort();window.clearTimeout(timer);window.clearTimeout(poll);
      document.removeEventListener("visibilitychange",resume);};
  },[scope,tenant,job,version,ordinal,revision,id,enabled,aiApproved,ready,aiNext,next?.revision]);
  const model=aiApproved&&ready&&ai?.scope===scope?ai.result:undefined;
  useEffect(()=>{
    const results=offers.filter(o=>o.ordinal===ordinal&&o.revision===revision&&o.result.status==="FOUND").map(o=>o.result);
    if(model?.selectable)results.unshift(model);
    onFields?.({scope,results});
  },[offers,ordinal,revision,model,scope,onFields]);
  if(!approved&&!next?.search_approved&&!aiApproved&&aiNext===undefined)return null;
  const rate=async(purpose:SearchPurpose,value:string)=>{
    try{
      await importSearchOffer(tenant,job,version,ordinal,revision,purpose,value);
      setRated(old=>({...old,[ordinal+purpose]:value}));
    }catch{setError("Vurderingen ble ikke lagret.");}
  };
  return <div className="import-review-source">
    <button type="button" className="ghost-button" onClick={()=>setEnabled(value=>!value)}>
      {enabled?"Pause gruppeoppslag":"Fortsett godkjente gruppeoppslag"}</button>
    {aiApproved&&<p className="meta" role="status">OpenAI · {!ready?messages.IDENTITY_REQUIRED:
      model?messages[model.status]??messages.UNAVAILABLE:"Kontrollerer grunnlaget …"}
      {model?.warning?" · Minst 75 % av prøvekvoten er brukt":""}</p>}
    {pending&&<span role="status"> Henter forslag …</span>}
    {error&&<p role="alert">{error}</p>}
    {offers.filter(o=>o.ordinal===ordinal&&o.revision===revision).map(({purpose,result})=>
      <details key={purpose} open={result.status==="FOUND"}>
        <summary>{services[purpose]} · {messages[result.status]??"Ingen tilgjengelige forslag"}</summary>
        {result.hits?.map(hit=><div key={hit.org_number}>
          <strong>{hit.name}</strong> · {hit.municipalities} · {hit.unit_type==="underenhet"?"Underenhet":"Hovedenhet"}
          {([["org_number",hit.org_number],["website",hit.website_url]] as const).map(([field,value])=>value&&
            !detail.review.decisions.fields?.[field]&&<button type="button" disabled={disabled} key={field} className="ghost-button"
              onClick={()=>change({type:"FIELD",field,mode:"VALUE",value,expected_stamp:detail.crm_field_stamps[field]})}>Bruk {value}</button>)}
        </div>)}
        {result.domains?.map(d=><p key={d.url||d.domain}>{d.url||d.domain} · kontroller i en uavhengig kilde</p>)}
        {result.sources?.map(source=><div key={source.id}><p>{source.url}</p>
          {Object.entries(source.fields).map(([field,value])=>!detail.review.decisions.fields?.[field]&&
            <button key={field} type="button" disabled={disabled} className="ghost-button"
              onClick={()=>change({type:"OFFICIAL_SOURCE",field,source_id:source.id,expected_stamp:detail.crm_field_stamps[field]})}>Bruk {value}</button>)}
        </div>)}
        {result.status==="FOUND"&&<div className="actions">
          {(["RELEVANT","WRONG"] as const).map(v=><button key={v} type="button" className="ghost-button"
            aria-pressed={rated[ordinal+purpose]===v} onClick={()=>rate(purpose,v)}>{v==="RELEVANT"?"Relevant":"Feil treff"}</button>)}
        </div>}
      </details>)}
  </div>;
}
