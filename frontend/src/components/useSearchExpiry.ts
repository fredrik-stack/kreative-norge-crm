import {useEffect,useRef} from "react";

// Temporary web and registry hints are scoped to the open review. A suspended
// tab must not be given a fresh display period when its timers resume.
export const hintLifetime = 120_000;
export function useSearchExpiry(deadline:number|undefined, expire:()=>void) {
  const latest=useRef(expire);
  latest.current=expire;
  useEffect(()=>{
    if(deadline===undefined)return;
    let timer=0;
    const check=()=>{
      window.clearTimeout(timer);
      const delay=deadline-Date.now();
      if(!Number.isFinite(delay)||delay<=0)latest.current();
      else timer=window.setTimeout(check,delay);
    };
    check();
    document.addEventListener("visibilitychange",check);
    window.addEventListener("pageshow",check);
    return ()=>{
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange",check);
      window.removeEventListener("pageshow",check);
    };
  },[deadline]);
}
