import {useCallback,useEffect,useState} from "react";
import {getImportImageState,type ImportImageState} from "../api";

type Receipt = Pick<ImportImageState,"image"|"revision"|"keep_preview_url"> & {key:string};

// Only keep the receipt outside the panel. The expiring source list and
// any unapproved crop belong exclusively to the editor for this card.
export function useImportImageReceipt(tenant:number,job:number,revision:number,ordinal:number|null,
                                      target:number|null,minimum:number,expanded:boolean) {
  const key=JSON.stringify([tenant,job,revision,ordinal,target]);
  const [receipt,setReceipt]=useState<Receipt>();
  const [failure,setFailure]=useState<string>();
  const [attempt,retry]=useState(0);
  const accept=useCallback(({image,revision:version,keep_preview_url}:ImportImageState)=>{
    setReceipt(previous=>previous?.key===key && previous.revision>version ? previous :
      {key,image,revision:version,keep_preview_url});
    setFailure(undefined);
  },[key]);
  useEffect(()=>{
    // The expanded panel reads the same endpoint. Never race it with
    // an earlier read started while the heading alone was visible.
    if(ordinal===null || expanded)return;
    const controller=new AbortController();
    void getImportImageState(tenant,job,ordinal,{revision,organization_id:target},controller.signal)
      .then(result=>{if(!controller.signal.aborted)accept(result);})
      .catch(()=>{if(!controller.signal.aborted)setFailure(key);});
    return ()=>controller.abort();
  },[tenant,job,revision,ordinal,target,expanded,key,minimum,attempt,accept]);
  const current=ordinal!==null && receipt?.key===key && receipt.revision>=minimum ? receipt : undefined;
  const failed=ordinal!==null && (failure===key||Boolean(current?.revision&&!current.image));
  return {key,accept,current,failed,attempt,previewFailed:()=>setFailure(key),reload:()=>retry(n=>n+1)};
}
