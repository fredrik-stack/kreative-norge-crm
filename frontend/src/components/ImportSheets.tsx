import {useEffect,useRef,useState} from "react";
import type {ImportV2Context} from "../api";
import {Field} from "./Field";
import {ImportTip} from "./ImportTip";
import {
  googleAccount,prepareSheetsConnection,readSnapshot,readWorkbook,requestSheetsAccess,
  SheetsError,type SheetSnapshot,type Workbook,
} from "./importSheetsClient";
import "./ImportSheets.css";

type Action="connect"|"tabs"|"copy";
const labels:Record<Action,string>={connect:"Kobler til Google …",tabs:"Henter faner …",copy:"Henter kopi av valgte faner …"};

export function ImportSheets({context,disabled,picking,copy,onPick,onCopy,onTitle,onSave,onPending,saving,uncertain,error}:{
  context:ImportV2Context;disabled:boolean;picking:boolean;copy?:SheetSnapshot;
  onPick:(open:boolean)=>void;onCopy:(value?:SheetSnapshot)=>void;onTitle:(name:string)=>void;
  onSave:()=>void;onPending:(busy:boolean)=>void;saving:boolean;uncertain:boolean;error?:string;
}){
  const clientId=context.google_client_id;
  const [ready,setReady]=useState(false);
  const [scriptFailed,setScriptFailed]=useState(false);
  const [retry,setRetry]=useState(0);
  const [progress,setProgress]=useState<Action>();
  const [failure,setFailure]=useState<{action:Action;text:string}>();
  const [account,setAccount]=useState("");
  const [link,setLink]=useState("");
  const [book,setBook]=useState<Workbook>();
  const [selected,setSelected]=useState<string[]>([]);
  const pending=useRef<AbortController>();
  const token=useRef<Awaited<ReturnType<typeof requestSheetsAccess>>>();

  useEffect(()=>{
    let active=true;
    if(clientId){
      setScriptFailed(false);
      void prepareSheetsConnection().then(()=>{if(active)setReady(true);}).catch(()=>{if(active)setScriptFailed(true);});
    }
    return ()=>{active=false;pending.current?.abort();pending.current=undefined;token.current=undefined;onPending(false);};
  },[clientId,retry,onPending]);

  if(!clientId)return <div className="panel">
    <p role="status">Google Sheets er ikke tilgjengelig her. Du kan laste opp en eksportert XLSX-fil.</p>
  </div>;
  function cancel(){
    pending.current?.abort();pending.current=undefined;setProgress(undefined);onPending(false);
  }
  function forgetBook(){
    setBook(undefined);setSelected([]);onCopy(undefined);
  }
  async function run(action:Action){
    if(disabled||pending.current||!clientId)return;
    const controller=new AbortController();
    pending.current=controller;onPending(true);
    const {signal}=controller;
    setProgress(action);setFailure(undefined);
    const timeout=setTimeout(()=>{if(pending.current===controller){
      cancel();setFailure({action,text:"Google svarte ikke i tide. Prøv igjen."});
    }},action==="connect"?120000:30000);
    try{
      if(action==="connect"){
        const grant=await requestSheetsAccess(clientId,signal);
        if(signal.aborted)return;
        const email=await googleAccount(grant,signal);
        if(signal.aborted)return;
        if(account&&account!==email){forgetBook();setLink("");}
        token.current=grant;setAccount(email);onPick(true);
        return;
      }
      if(!token.current)throw new SheetsError("Koble til Google igjen.",true);
      if(action==="tabs"){
        const workbook=await readWorkbook(link,token.current,signal);
        if(signal.aborted)return;
        forgetBook();setBook(workbook);onTitle(workbook.title);
      }else if(book){
        const snapshot=await readSnapshot(book,selected,context.contract?.sheets??{},token.current,signal);
        if(!signal.aborted)onCopy(snapshot);
      }
    }catch(reason){
      if(signal.aborted)return;
      if(reason instanceof SheetsError&&reason.reconnect)token.current=undefined;
      setFailure({action,text:reason instanceof SheetsError?reason.message:"Kunne ikke koble til Google. Kontroller forbindelsen og prøv igjen."});
    }finally{
      clearTimeout(timeout);
      if(pending.current===controller){pending.current=undefined;setProgress(undefined);onPending(false);}
    }
  }
  const locked=disabled||Boolean(progress);
  const connect=<button type="button" className="primary-button" disabled={!ready||locked}
    onClick={()=>void run("connect")}>{account?"Koble til på nytt":"Koble til Google Sheets"}</button>;
  const message=<>
    {progress&&<div className="import-panel-heading"><p role="status">{labels[progress]}</p>
      <button type="button" className="ghost-button" onClick={cancel}>Avbryt</button></div>}
    {failure&&failure.action!=="tabs"&&<p role="alert" className="form-error">{failure.text}</p>}
  </>;

  if(!picking)return <section className="panel import-sheets">
    <h2>Google Sheets</h2>
    <p>Google ber om tilgang til e-postadressen din og lesetilgang til regnearkene dine.
      Du limer inn lenken til ett regneark og velger hvilke faner som skal kopieres.</p>
    <ImportTip>Importen bruker en kopi. Endringer i regnearket synkroniseres ikke.</ImportTip>
    {message}
    {scriptFailed?<div className="import-step-actions"><p role="alert">Kunne ikke laste Google-tilkoblingen.</p>
      <button type="button" className="ghost-button" onClick={()=>setRetry(value=>value+1)}>Prøv igjen</button></div>:
      <div className="import-step-actions">
        <span className="meta">{account||(!ready?"Laster tilkoblingen …":"Velg Google-konto i vinduet som åpnes.")}</span>
        {account?<button type="button" className="primary-button" disabled={locked}
          onClick={()=>onPick(true)}>Fortsett til regneark og faner</button>:connect}
      </div>}
  </section>;

  return <section className="panel import-sheets">
    <div className="import-panel-heading">
      <div><h2>Regneark</h2><p className="meta">{account}</p></div>
      {token.current?<button type="button" className="ghost-button" disabled={locked} onClick={()=>{
        token.current=undefined;setFailure(undefined);forgetBook();setLink("");setAccount("");onPick(false);
      }}>Koble fra</button>:connect}
    </div>
    <form onSubmit={event=>{event.preventDefault();if(!book)void run("tabs");}}>
      <Field label="Lenke til Google Sheets" required error={failure?.action==="tabs"?failure.text:undefined}>
        <input type="url" value={link} placeholder="https://docs.google.com/spreadsheets/d/…"
          autoComplete="off" spellCheck={false} readOnly={Boolean(book)} disabled={locked}
          onChange={event=>{setLink(event.target.value);setFailure(undefined);}}/>
      </Field>
      {book?<button type="button" className="ghost-button" disabled={locked}
        onClick={()=>{forgetBook();setLink("");setFailure(undefined);}}>Bytt regneark</button>
        :<button type="submit" className="primary-button" disabled={locked||!token.current}>Hent faner</button>}
    </form>
    {message}
    {book&&<>
      <h3>{book.title}</h3>
      <fieldset disabled={locked}>
        <legend>Velg faner</legend>
        {book.tabs.map(tab=>{
          const checked=selected.includes(tab.title);
          const count=copy?.counts.get(tab.title);
          return <label className="import-sheets-tab" key={tab.title}>
            <input type="checkbox" checked={checked} onChange={()=>{
              setFailure(undefined);onCopy(undefined);
              setSelected(checked?selected.filter(item=>item!==tab.title):[...selected,tab.title]);
            }}/>
            <span><strong>{tab.title}</strong>{tab.hidden&&" · Skjult i regnearket"}
              {count!==undefined&&<span className="meta">{count} {count===1?"datarad":"datarader"}</span>}</span>
            <span aria-hidden="true" className={checked?"import-choice-pill":"meta"}>{checked?"Valgt":"Ikke valgt"}</span>
          </label>;
        })}
      </fieldset>
      {copy?<ImportTip>{copy.branch==="PACKAGE"?"Kopien følger standardmalen. Kontroller pakken i neste steg.":
        "Kopien har eget format. Kontroller kolonnene i neste steg."} Du bruker de hentede verdiene også når jobben åpnes senere.</ImportTip>:
        <ImportTip>Første rad må ha kolonnenavn. Du ser antall datarader før kopien lagres i jobben.</ImportTip>}
      {error&&<p role="alert" className="form-error">{error}</p>}
      <div className="import-step-actions">
        <span className="meta" role="status">
          {saving?"Lagrer kopi …":uncertain?"Kontroller om kopien ble lagret.":copy?copy.total+" datarader i kopien · ikke lagret":selected.length+" av "+book.tabs.length+" faner valgt"}
        </span>
        <button type="button" className={copy?"ghost-button":"primary-button"} disabled={locked||!token.current||!selected.length}
          onClick={()=>void run("copy")}>{copy?"Hent ny kopi":"Hent kopi av valgte faner"}</button>
        {copy&&<button type="button" className="primary-button" disabled={locked} onClick={onSave}>
          {copy.branch==="PACKAGE"?"Lagre og kontroller pakken":"Lagre og gå til mapping"}</button>}
      </div>
    </>}
  </section>;
}
