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
  const bar=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    const node=bar.current;
    const container=node?.closest(".managed-profiles");
    if(!node||!container)return;
    let frame=0;
    const reveal=()=>{
      cancelAnimationFrame(frame);
      frame=requestAnimationFrame(()=>{
        const active=document.activeElement;
        if(!(active instanceof HTMLElement)||!container.contains(active)||node.contains(active)
          ||active.closest("dialog")||!active.matches("input,textarea,select,button,summary,a"))return;
        const rect=active.getBoundingClientRect(),view=window.visualViewport;
        const top=view?.offsetTop??0;
        const bottom=Math.min(node.getBoundingClientRect().top,top+(view?.height??window.innerHeight));
        if(rect.bottom>bottom-8&&rect.top>top+8){
          window.scrollBy({top:Math.min(rect.bottom-bottom+12,rect.top-top-8),behavior:"instant"});
        }
      });
    };
    container.addEventListener("focusin",reveal);
    window.visualViewport?.addEventListener("resize",reveal);
    const observer=typeof ResizeObserver==="undefined"?null:new ResizeObserver(reveal);
    observer?.observe(node);
    return ()=>{
      observer?.disconnect();cancelAnimationFrame(frame);
      container.removeEventListener("focusin",reveal);
      window.visualViewport?.removeEventListener("resize",reveal);
    };
  },[]);
  return <div ref={bar} className="contact-save-actions profile-save">
    <span role={error?"alert":"status"} className={error?"field-error":""}>
      {saving?"Lagrer …":error||(dirty?"Ulagrede endringer":"Alt er lagret")}
    </span>
    {children}
    <button type="submit" className="primary-button" form={form} disabled={disabled||!dirty}>{label}</button>
    <button type="button" className="ghost-button" disabled={disabled||!dirty} onClick={discard}>Forkast endringer</button>
  </div>;
}
