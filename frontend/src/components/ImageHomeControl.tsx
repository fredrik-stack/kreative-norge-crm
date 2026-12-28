import {useEffect,useState,useRef} from "react";
import {ApiError,getImageHome,transferImageHome,readBackImageHome,type ImageHomeContext} from "../api";
import {Field} from "./Field";

export function ImageHomeControl({tenantId,organizationId,disabled,onBusy,onContext}:{tenantId:number;organizationId:number;disabled:boolean;onBusy:(busy:boolean)=>void;onContext?:(home:ImageHomeContext|null)=>void}){
  const writing=useRef(false);
  const [home,setHome]=useState<ImageHomeContext|null>(null);const [target,setTarget]=useState(0);
  const [confirmed,setConfirmed]=useState(false);const [busy,setBusy]=useState(false);const [uncertain,setUncertain]=useState(false);
  const [message,setMessage]=useState<string|null>(null);
  useEffect(()=>{onContext?.(busy||uncertain?null:home);},[home,busy,uncertain,onContext]);
  useEffect(()=>{let active=true;setHome(null);setTarget(0);setConfirmed(false);setUncertain(false);setMessage(null);
    getImageHome(tenantId,organizationId).then(h=>{if(active)setHome(h);}).catch(()=>{if(active)setHome(null);});
    return()=>{active=false;};
  },[tenantId,organizationId]);
  const transfer=async()=>{
    if(writing.current||!home||!target||!confirmed||busy||disabled||uncertain)return;
    writing.current=true;
    setBusy(true);onBusy(true);setMessage(null);const operation_id=crypto.randomUUID();
    try{
      try{await transferImageHome(tenantId,organizationId,{expected_revision:home.revision,target_assignment_id:target,operation_id,confirmed:true});}
      catch(error){
        if(error instanceof ApiError&&error.status<500)throw error;
        const result=await readBackImageHome(tenantId,organizationId,operation_id);
        if(!result.committed||!result.current){setUncertain(true);throw error;}
      }
      setUncertain(true);const fresh=await getImageHome(tenantId,organizationId);setHome(fresh);setTarget(0);setConfirmed(false);setUncertain(false);setMessage("Bildeansvaret er overført. Historiske bilder og godkjenninger er bevart.");
    }catch(error){
      setUncertain(true);
      setMessage("Overføringen kunne ikke bekreftes. Les gjeldende status før ny handling. Ingen automatisk gjentakelse.");
    }finally{writing.current=false;setBusy(false);onBusy(false);}
  };
  const refresh=async()=>{if(writing.current||busy||disabled)return;writing.current=true;setBusy(true);onBusy(true);try{setHome(await getImageHome(tenantId,organizationId));setTarget(0);setConfirmed(false);setUncertain(false);setMessage(null);}catch{setMessage("Gjeldende bildeansvar kunne ikke hentes.");}finally{writing.current=false;setBusy(false);onBusy(false);}};
  if(!uncertain&&!message&&!home?.targets.some(t=>t.assignment_id!==home.revision.assignment_id))return null;
  return <details className="managed-image-home"><summary>Administrer bildeansvar</summary>
    <section aria-label="Bildeansvar">
    {home?<><p>Ansvarlig Musikkontor: <strong>{home.home_tenant_name}</strong></p><p className="meta">Overføring gjelder framtidige bildeendringer. Private originaler og godkjenningshistorikk deles ikke med det nye kontoret.</p>
      <Field label="Overfør bildeansvaret til"><select value={target} disabled={disabled||busy||uncertain} onChange={e=>{setTarget(Number(e.target.value));setConfirmed(false);}}><option value={0}>Velg Musikkontor</option>{home.targets.filter(t=>t.assignment_id!==home.revision.assignment_id).map(t=><option key={t.assignment_id} value={t.assignment_id}>{t.name}</option>)}</select></Field>
      {target>0?<label><input type="checkbox" checked={confirmed} disabled={disabled||busy||uncertain} onChange={e=>setConfirmed(e.target.checked)}/>Jeg bekrefter at dette Musikkontoret skal ha ansvar for framtidige bildeendringer.</label>:null}
      <button type="button" className="ghost-button" disabled={disabled||busy||uncertain||!target||!confirmed} onClick={()=>void transfer()}>Overfør bildeansvar</button>
      {uncertain?<button type="button" className="ghost-button" disabled={disabled||busy} onClick={()=>void refresh()}>Les gjeldende bildeansvar</button>:null}
    </>:null}{message?<p role="status">{message}</p>:null}
  </section></details>;
}
