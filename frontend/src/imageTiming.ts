/** Fixed-name opt-in diagnostic spans, no URLs, IDs, provider values or image bytes. */
const names=new Set(["approval","completion","state","perceived_total"]);
export function finishImageTiming(name:string,start:number){
 if(import.meta.env.VITE_IMAGE_TIMING_ENABLED!=="true"||!names.has(name))return;
 try {
  const duration=Math.max(0,performance.now()-start);
  performance.measure(`image_confirmation_${name}`,{start,duration});
 } catch { /* Best-effort diagnostics never replace approval/cleanup results. */ }
}
export async function measureImageTiming<T>(name:string,work:()=>Promise<T>):Promise<T>{
 const start=performance.now();try{return await work();}finally{finishImageTiming(name,start);}
}
