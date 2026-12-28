import {useCallback, useEffect, useRef, useState, type ReactNode} from "react";

// Resolve only the pending save. The caller owns the exact draft and revision.
export function usePublicConfirmation() {
  const dialog=useRef<HTMLDialogElement>(null);
  const pending=useRef<((ok:boolean)=>void) | null>(null);
  const [detail,setDetail]=useState<ReactNode>();
  const finish=useCallback((ok:boolean)=>{
    const resolve=pending.current;
    pending.current=null;
    dialog.current?.close();
    setDetail(undefined);
    resolve?.(ok);
  },[]);
  useEffect(()=>{
    if(detail && dialog.current && !dialog.current.open) dialog.current.showModal();
  },[detail]);
  useEffect(()=>()=>{pending.current?.(false);pending.current=null;},[]);
  const ask=useCallback((content:ReactNode)=>{
    if(pending.current)return Promise.resolve(false);
    return new Promise<boolean>(resolve=>{pending.current=resolve;setDetail(content);});
  },[]);
  return {ask,confirmation:detail && <dialog className="profile-confirm" ref={dialog}
    aria-label="Endring på offentlig aktørside"
    onKeyDown={e=>{if(e.key==="Tab"||e.key==="Escape")e.stopPropagation();}}
    onCancel={e=>{e.preventDefault();finish(false);}}>
    <h2>Endring på offentlig aktørside</h2>
    {detail}
    <div className="actions">
      <button type="button" className="ghost-button" onClick={()=>finish(false)}>Avbryt</button>
      <button type="button" className="primary-button" onClick={()=>finish(true)}>Bekreft og lagre</button>
    </div>
  </dialog>};
}

export function ProfileSave({form,label,saving,error,dirty,disabled,discard,children}:{
  form:string;label:string;saving:boolean;error?:string|null;dirty:boolean;
  disabled:boolean;discard:()=>void;children?:ReactNode;
}){
  return <div className="contact-save-actions profile-save">
    <span role={error?"alert":"status"} className={error?"field-error":""}>
      {saving?"Lagrer …":error||(dirty?"Ulagrede endringer":"Alt er lagret")}
    </span>
    {children}
    <button type="submit" className="primary-button" form={form} disabled={disabled||!dirty}>{label}</button>
    <button type="button" className="ghost-button" disabled={disabled||!dirty} onClick={discard}>Forkast endringer</button>
  </div>;
}
