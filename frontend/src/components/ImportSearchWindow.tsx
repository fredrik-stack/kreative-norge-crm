import {createPortal} from "react-dom";
import {useEffect, useRef, useState} from "react";
import {hintLifetime, useSearchExpiry} from "./useSearchExpiry";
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
      ...(ai&&overview.model?{model:{basis:overview.model.basis,ordinals:actors,
        ...(overview.model.verified_context?{verified_context:true as const}:{})}}:{})}:undefined);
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
    <p>{overview.registry_only?"Kun registerkontroll ved tydelig foretaksgrunnlag. Nett- og bildesøk krever en klarert virksomhet utenfor ENK.":
      "Brave søker etter virksomhetene. Register og offisielle nettsider kontrolleres der det finnes grunnlag."}</p>
    <label><input type="checkbox" checked={checked} disabled={!chosen.length||!limit} onChange={e=>confirm(e.target.checked)}/>
      Jeg bekrefter offentlige virksomhetsnavn og godkjenner oppslag for utvalget ved analyse og gjennomgang.</label></>}
    {overview.model&&<>
      {overview.model.simulated?<p>Simulert research med testdata. Ingen eksterne oppslag.</p>:overview.model.research?<p>OpenAI · {modelNames[overview.model.model_id]??overview.model.model_id} · {actors.length} klarerte virksomheter.
        {" "}{overview.model.automatic?"Nettsøk på offentlig virksomhetsnavn og eventuelt sted. Søk kan omskrives og sendes til eksterne søketjenester.":"Gjenbruk av ferdige forslag fra nettsøk på offentlig virksomhetsnavn og eventuelt sted."}
        {overview.model.verified_context&&" Oppfølgingssøk kan også bruke bekreftet domene, virksomhetsnavn, sted og registrert navn og nummer med tilknytning. Personer og enkeltpersonforetak er unntatt."}
        {" "}{!overview.model.automatic&&"Ingen nye modellkall ved gjenbruk. "}Ingen Brave-treff deles med OpenAI.</p>:
      <p>OpenAI · {modelNames[overview.model.model_id]??overview.model.model_id} · {actors.length} klarerte virksomheter.
        Bare godkjente, uavhengige virksomhetsutdrag og feltalternativer. Ingen personopplysninger, CRM-uttrekk eller Brave-treff.
        {overview.model.selectable?" Du velger forslag før godkjenning.":" Isolert sammenligning uten overføring til felt."}</p>}
      <label><input type="checkbox" checked={model} disabled={!actors.length||!overview.model.remaining}
        onChange={e=>confirm(checked,e.target.checked)}/> {overview.model.simulated?"Jeg vil prøve simulerte forslag.":overview.model.automatic?"Jeg godkjenner automatisk research for det klarerte utvalget.":overview.model.research?
          "Jeg vil bruke ferdige KI-forslag for det klarerte utvalget.":"Jeg godkjenner KI-vurdering av det klarerte utvalget."}</label>
    </>}
    {!model&&!checked&&<p className="meta">Uten godkjenning gjøres bare intern sammenligning for disse aktørene.</p>}
  </fieldset>;
}

export type FieldOffers={
  scope:string;
  results:SearchOffer[];
  group?:Partial<Record<SearchPurpose,SearchOffer>>;
  serviceInfo?:string[];
};
export const offerScope=(detail:ImportReviewDetail)=>[detail.analysis_id,detail.review.ordinal,detail.review.revision].join("/");
export const secondarySearch=(detail:ImportReviewDetail)=>Boolean(detail.card?.discovery||
  detail.card?.research||detail.card?.research_status||detail.enrichment_status==="NO_BASIS");
const webHint=(o:Offer)=>o.purpose==="OFFICIAL"||o.purpose==="SOCIAL";
type Props={progression?:number;onResearch?:(scope:string)=>void;controls?:HTMLElement|null;onFields?:(value:FieldOffers)=>void;searchVisit?:SearchVisit;tenant:number;job:number;detail:ImportReviewDetail;queue:ImportReviewQueue;disabled:boolean;
  change:(command:ImportReviewCommand)=>Promise<boolean>;onImage:()=>void};
type Offer={purpose:SearchPurpose;result:SearchOffer;expires?:number;ordinal:number;revision:number};
const services={REGISTRY:"Brønnøysundregistrene",OFFICIAL:"Nettside",SOCIAL:"Sosiale medier",PAGE:"Offisiell side",IMAGE:"Bilder"};
const messages:Record<string,string>={FOUND:"Treff",EMPTY:"Ingen treff",NO_RESULT:"Ingen treff",USED:"Oppslag brukt",
  BUSY:"Tjenesten er opptatt",RATE_LIMITED:"Begrenset av leverandøren",EXHAUSTED:"Fyll ut feltene selv eller gå videre",EXPIRED:"Søket er utløpt",
  IDENTITY_REQUIRED:"Venter på identitetsvalg",UNAVAILABLE:"Tjenesten er utilgjengelig",
  AVAILABLE:"Klar for behandling",PENDING:"Vurderer godkjente kilder …",ABSTAINED:"Ingen sikre forslag",
  NO_BASIS:"Ingen sikker kilde",FAILED:"Forslagene kunne ikke hentes",STALE:"Kontroller grunnlaget"};
const order:SearchPurpose[]=["IMAGE","REGISTRY","PAGE","OFFICIAL","SOCIAL"];

// A grant permits a search, it does not say whether a reservation is spent.
// The queue reports remaining purposes. A fresh card can narrow that set further.
function planned(detail:ImportReviewDetail, purpose:SearchPurpose){
  switch(purpose){
    case "IMAGE":return true;
    case "REGISTRY":return detail.brreg_search?.status==="AVAILABLE";
    case "PAGE":return detail.official_site?.automatic&&detail.official_site.status==="AVAILABLE";
    case "OFFICIAL":return detail.site_search?.status==="AVAILABLE";
    case "SOCIAL":return detail.site_search?.purposes?.SOCIAL==="AVAILABLE";
  }
}

export function ImportSearchWindow({progression=0,onResearch,controls,onFields,searchVisit,tenant,job,detail,queue,disabled,change,onImage}:Props){
  const id=visit(tenant,job,detail.analysis_id);
  const [enabled,setEnabled]=useState(()=>!document.hidden&&searchVisit?.run===detail.analysis_id);
  // A background tab suspends transport. Only a deliberate move within this
  // mounted visit may resume it, never a queue refresh or a restored document.
  const armed=useRef(enabled);
  const lastMove=useRef(progression);
  useEffect(()=>{
    if(progression===lastMove.current)return;
    lastMove.current=progression;
    if(armed.current&&!document.hidden)setEnabled(true);
  },[progression]);
  const [offers,setOffers]=useState<Offer[]>([]);
  const [pending,setPending]=useState(false);
  const [rated,setRated]=useState<Record<string,string>>({});
  const [error,setError]=useState("");
  const {ordinal,revision}=detail.review;
  const attempted=useRef(new Set<string>());
  const previous=useRef(Promise.resolve());
  const image=useRef(onImage);image.current=onImage;
  const current=queue.rows.findIndex(r=>r.ordinal===ordinal);
  const row=queue.rows[current];
  const approved=!!row?.search_approved&&detail.review.status==="OPEN";
  const next=current<0?undefined:queue.rows.slice(current+1).find(item=>
    item.status==="OPEN"&&item.match_status==="NONE"&&
    (item.search_approved||item.automatic_research||item.model_approved));
  const nextOrdinal=current>=0&&next?.search_approved&&next.status==="OPEN"&&next.match_status==="NONE"?next.ordinal:undefined;
  const ready=!!(detail.proposed_identity||detail.review.decisions.identity)
    &&!detail.review.decisions.fields?.name
    &&!detail.review.problems?.some(p=>["STALE_MATCH_CONTEXT","IDENTITY_REQUIRES_CHOICE","ORGANIZATION_NUMBER_MISMATCH"].includes(p.code));
  const version=detail.analysis_revision;
  useEffect(()=>{if(searchVisit)delete searchVisit.run;},[searchVisit]);
  // A hidden tab stops the automatic visit. Returning to the tab never buys
  // another lookup. A submitted request still belongs to its original card.
  useEffect(()=>{
    const pause=()=>{if(document.hidden)setEnabled(false);};
    document.addEventListener("visibilitychange",pause);
    return ()=>document.removeEventListener("visibilitychange",pause);
  },[]);
  const currentPlan=approved&&ready?order.filter(p=>row.search_pending?.includes(p)&&planned(detail,p)):[];
  const nextPlan=nextOrdinal!==undefined?order.filter(p=>next?.search_pending?.includes(p)):[];
  const currentKey=currentPlan.join("/");
  const nextKey=nextPlan.join("/");
  const keyFor=(index:number,purpose:SearchPurpose|"MODEL")=>[id,index,purpose].join("/");
  const available=(index:number,purpose:SearchPurpose|"MODEL")=>!attempted.current.has(keyFor(index,purpose));
  const visible=useRef<string[]>([]);
  const visibleRoot=useRef(ordinal);
  useEffect(()=>setError(""),[ordinal,revision]);
  useEffect(()=>{
    let closed=false;
    const active=approved&&ready;
    const list=active?[{ordinal,revision,plan:currentPlan}]:[];
    if(next&&nextOrdinal!==undefined)list.push({ordinal:nextOrdinal,revision:next.revision,plan:nextPlan});
    visible.current=list.map(row=>row.ordinal+"/"+row.revision);
    visibleRoot.current=ordinal;
    setOffers(old=>old.filter(o=>list.some(row=>row.ordinal===o.ordinal&&row.revision===o.revision)));
    setPending(false);
    if(!enabled||current<0||!list.length)return;
    const run=async()=>{
      if(closed)return;
      // Give the next approved image a turn before slower, optional source lookups.
      // Still serial, so the provider lease is released before the next call.
      const work=[...list.map(row=>({row,purpose:order[0]})),
        ...list.flatMap(row=>order.slice(1).map(purpose=>({row,purpose})))];
      const failed=new Set<number>();
      for(const {row,purpose} of work){
        if(!row.plan.includes(purpose)||failed.has(row.ordinal))continue;
        if(closed)return;
        if(document.hidden){setPending(false);setEnabled(false);return;}
        const key=keyFor(row.ordinal,purpose);
        if(attempted.current.has(key))continue;
        attempted.current.add(key);
        setPending(true);
        // Start before transport, including prefetch. Opening the next card
        // cannot extend the original deadline. Page fields and image status
        // have their own lifetimes, not the web hint timer.
        const expires=purpose==="PAGE"||purpose==="IMAGE"?undefined:Date.now()+hintLifetime;
        try{
          const response=await importSearchOffer(tenant,job,version,row.ordinal,row.revision,purpose);
          // Temporary web hints cannot supply selectable fields or registry data.
          const result=purpose==="OFFICIAL"||purpose==="SOCIAL"?
            {status:response.status,remaining:response.remaining,domains:response.domains}:response;
          // Navigation may have promoted an in-flight prefetch to the active card.
          if(!visible.current.includes(row.ordinal+"/"+row.revision))return;
          if(result.status==="NOT_PLANNED"){
            // Keep the pending indicator in sync even when the server narrows
            // every queued task after this view was loaded.
            setOffers(old=>old.slice());
            continue;
          }
          if(purpose==="IMAGE"&&result.status!=="USED"&&row.ordinal===visibleRoot.current)image.current();
          const timed=expires!==undefined&&result.status==="FOUND";
          setOffers(old=>[...old,{ordinal:row.ordinal,revision:row.revision,purpose,
            expires:timed?expires:undefined,result:timed&&Date.now()>=expires?{status:"EXPIRED"}:result}]);
        }catch{
          if(!closed)setError("Oppslaget ble avbrutt. Kontroller felt og tilgang.");
          failed.add(row.ordinal);
        }
      }
      if(!closed){
        setPending(false);
        // The failed purpose remains spent. Unrelated actors retain their own grants.
      }
    };
    // Pausing or navigating does not cancel a request already accepted by the
    // server. Do not overlap it with the next provider request on resume.
    const timer=window.setTimeout(()=>{previous.current=previous.current.then(run);},150);
    return ()=>{closed=true;visible.current=[];window.clearTimeout(timer);};
  },[enabled,id,tenant,job,version,ordinal,revision,approved,ready,current,nextOrdinal,next?.revision,currentKey,nextKey]);
  const deadlines=offers.flatMap(o=>o.expires===undefined?[]:[o.expires]);
  useSearchExpiry(deadlines.length?Math.min(...deadlines):undefined,()=>{
    setOffers(old=>old.map(o=>o.expires!==undefined&&Date.now()>=o.expires
      ?{...o,expires:undefined,result:{status:"EXPIRED",remaining:o.result.remaining}}:o));
  });
  const scope=offerScope(detail);
  const aiApproved=!!queue.rows[current]?.model_approved&&detail.review.status==="OPEN";
  const aiNext=next?.model_approved&&next.model_pending&&next.status==="OPEN"&&next.match_status==="NONE"?next.ordinal:undefined;
  const [ai,setAi]=useState<{scope:string;result:SearchOffer}>();
  const notify=useRef(onResearch);notify.current=onResearch;
  const [prefetching,setPrefetching]=useState(false);
  useEffect(()=>{
    setPrefetching(false);
    if(!aiApproved&&(!enabled||aiNext===undefined))return;
    const controller=new AbortController();
    const signal=controller.signal;
    let poll=0;
    async function check(i:number,r:number,start:boolean,round=0){
      if(signal.aborted||document.hidden)return;
      const key=keyFor(i,"MODEL");
      const send=start&&!attempted.current.has(key);
      if(send)attempted.current.add(key);
      if(i!==ordinal)setPrefetching(true);
      try{
        const result=send?await importSearchOffer(tenant,job,version,i,r,"MODEL"):
          await readImportModel(tenant,job,version,i,r,signal);
        if(signal.aborted||i!==ordinal)return;
        if(row.automatic_research&&(result.status==="PENDING"||result.status==="FOUND"))
          notify.current?.(scope);
        setAi({scope,result});
        if(result.status==="PENDING"&&round<100)
          poll=window.setTimeout(()=>void check(i,r,false,round+1),1500);
      }catch{
        if(!signal.aborted&&i===ordinal)setAi({scope,result:{status:"UNAVAILABLE"}});
      }finally{
        if(!signal.aborted&&i!==ordinal)setPrefetching(false);
      }
    }
    function resume(){
      if(document.hidden)return;
      window.clearTimeout(poll);
      if(aiApproved&&ready)void check(ordinal,revision,enabled&&!!row.model_pending);
      if(enabled&&aiNext!==undefined&&next&&available(aiNext,"MODEL"))void check(aiNext,next.revision,true);
    }
    const timer=window.setTimeout(resume,150);
    document.addEventListener("visibilitychange",resume);
    return ()=>{controller.abort();window.clearTimeout(timer);window.clearTimeout(poll);
      document.removeEventListener("visibilitychange",resume);};
  },[scope,tenant,job,version,ordinal,revision,id,enabled,aiApproved,ready,aiNext,next?.revision,row?.model_pending,row?.automatic_research]);
  const model=aiApproved&&ready&&ai?.scope===scope?ai.result:undefined;
  const siteInfo=!!detail.site_search?.purposes;
  const aiInfo=aiApproved?(detail.card?.simulated?"Simulert · ":"OpenAI · ")+(!ready?"Velg riktig aktør først":
    model?messages[model.status]??messages.UNAVAILABLE:"Kontrollerer grunnlaget …"):"";
  const status=(o:Offer)=>services[o.purpose]+" · "+(messages[o.result.status]??"Ingen tilgjengelige forslag");
  useEffect(()=>()=>onFields?.({scope:"",results:[]}),[onFields]);
  useEffect(()=>{
    const here=offers.filter(o=>o.ordinal===ordinal&&o.revision===revision);
    // Raw Brave hints are control material only. Never feed them into a field.
    const results=here.filter(o=>!webHint(o)&&o.result.status==="FOUND").map(o=>o.result);
    if(model?.selectable)results.unshift(model);
    const group=Object.fromEntries(here.map(o=>[o.purpose,o.result]));
    const serviceInfo=[aiInfo,...here.map(status)].filter(Boolean);
    onFields?.({scope,results,...(here.length?{group}:{}),...(siteInfo?{serviceInfo}:{})});
  },[offers,ordinal,revision,model,scope,onFields,siteInfo,aiInfo]);
  const remaining=currentPlan.some(p=>available(ordinal,p))||
    (nextOrdinal!==undefined&&nextPlan.some(p=>available(nextOrdinal,p)))||
    (aiApproved&&ready&&row.model_pending&&available(ordinal,"MODEL"))||
    (aiNext!==undefined&&available(aiNext,"MODEL"));
  // The review card renders short-lived web hints in its one secondary panel.
  const here=offers.filter(o=>o.ordinal===ordinal&&o.revision===revision&&
    !(secondarySearch(detail)&&webHint(o)));
  const active=enabled&&(pending||prefetching||remaining||model?.status==="PENDING");
  const expired=here.some(o=>o.result.status==="EXPIRED");
  const attention=here.filter(o=>["BUSY","RATE_LIMITED","EXHAUSTED","FAILED","UNAVAILABLE"].includes(o.result.status));
  const found=here.filter(o=>o.result.status==="FOUND");
  const showInfo=!siteInfo&&(aiApproved||here.length>0);
  if(!remaining&&!active&&!error&&!expired&&!found.length&&!showInfo&&!attention.length&&!model?.warning)return null;
  const rate=async(purpose:SearchPurpose,value:string)=>{
    try{
      await importSearchOffer(tenant,job,version,ordinal,revision,purpose,value);
      setRated(old=>({...old,[ordinal+purpose]:value}));
    }catch{setError("Vurderingen ble ikke lagret.");}
  };
  const buttons=<>
    {active?<><span role="status">Henter forslag …</span>{" "}
      <button type="button" className="ghost-button" onClick={()=>{armed.current=false;setEnabled(false);}}>Pause</button></>:
      remaining&&<>
        <button type="button" className="ghost-button" disabled={disabled} onClick={()=>{armed.current=true;setError("");setEnabled(true);}}>Fortsett søk</button>
      </>}
  </>;
  return <>
    {controls?createPortal(buttons,controls):buttons}
    {error&&<p role="alert">{error}</p>}
    {expired&&<p role="status">Søket er utløpt. Du kan fylle inn felt fra en uavhengig kilde eller gå videre.</p>}
    {attention.map(({purpose,result})=><p key={purpose} role="status">{services[purpose]} · {messages[result.status]}</p>)}
    {showInfo&&aiInfo&&<p className="meta" role="status">{aiInfo}</p>}
    {found.map(({purpose,result})=>
      <details key={purpose} open>
        <summary>{services[purpose]} · Treff</summary>
        {result.hits?.map(hit=><div key={hit.org_number}>
          <strong>{hit.name}</strong> · {hit.municipalities} · {hit.unit_type==="underenhet"?"Underenhet":"Hovedenhet"}
          {([["org_number",hit.org_number],["website",hit.website_url]] as const).map(([field,value])=>value&&
            !detail.review.decisions.fields?.[field]&&<button type="button" disabled={disabled} key={field} className="ghost-button"
              onClick={()=>change({type:"FIELD",field,mode:"VALUE",value,expected_stamp:detail.crm_field_stamps[field]})}>Bruk {value}</button>)}
        </div>)}
        {!!result.domains?.length&&<p className="meta">Kun til kontroll · Bekreft lenken i en uavhengig kilde.</p>}
        {result.domains?.map(d=><p key={d.url||d.domain}>{d.url||d.domain}</p>)}
        {result.sources?.map(source=><div key={source.id}><p><a href={source.url} target="_blank" rel="noreferrer">{source.url}</a></p>
          {Object.entries(source.fields).map(([field,value])=>!detail.review.decisions.fields?.[field]&&
            <button key={field} type="button" disabled={disabled} className="ghost-button"
              onClick={()=>change({type:"OFFICIAL_SOURCE",field,source_id:source.id,expected_stamp:detail.crm_field_stamps[field]})}>Bruk {value}</button>)}
        </div>)}
        <div className="actions">
          {(["RELEVANT","WRONG"] as const).map(v=><button key={v} type="button" className="ghost-button"
            aria-pressed={rated[ordinal+purpose]===v} onClick={()=>rate(purpose,v)}>{v==="RELEVANT"?"Relevant":"Feil treff"}</button>)}
        </div>
      </details>)}
  </>;
}
