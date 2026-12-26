// Google Identity Services runs in the browser. CRM receives only the versioned cell copy.
const spreadsheetScope="https://www.googleapis.com/auth/spreadsheets.readonly";
const sheetApi="https://sheets.googleapis.com/v4/spreadsheets/";
const dataLimit=20*1024*1024;
type TokenResponse={access_token?:string;expires_in?:number;scope?:string;error?:string};
type GoogleIdentity={
  initTokenClient:(config:{
    client_id:string;scope:string;include_granted_scopes:boolean;prompt:string;
    callback:(response:TokenResponse)=>void;error_callback:()=>void;
  })=>{requestAccessToken:()=>void};
};
type Token={value:string;expires:number};
export type Workbook={id:string;title:string;tabs:{title:string;hidden:boolean}[]};
export type SheetSnapshot={file:File;branch:"PACKAGE"|"CUSTOM";counts:Map<string,number>;total:number};

export class SheetsError extends Error{
  constructor(message:string,readonly reconnect=false){super(message);}
}

const unavailable="Kunne ikke laste Google-tilkoblingen. Prøv igjen eller bruk en eksportert XLSX-fil.";
const expired="Tilgangen til Google er utløpt. Koble til igjen for å hente flere opplysninger.";
const denied="Mangler tilgang til regnearket. Kontroller lenken og hvilken Google-konto du har valgt.";
const invalid="Google returnerte uventede data. Kontroller fanene og prøv igjen.";
const oversized="Kopien er for stor. Velg færre faner eller reduser innholdet i regnearket.";
const identity=()=>(window as Window&{google?:{accounts?:{oauth2?:GoogleIdentity}}}).google?.accounts?.oauth2;
let loading:Promise<void>|undefined;

export function prepareSheetsConnection(){
  if(identity())return Promise.resolve();
  if(!loading){
    loading=new Promise<void>((resolve,reject)=>{
      const script=document.createElement("script");
      const fail=()=>{clearTimeout(timer);script.remove();loading=undefined;reject(new SheetsError(unavailable));};
      const timer=setTimeout(fail,15000);
      script.async=true;
      script.referrerPolicy="strict-origin";
      script.src="https://accounts.google.com/gsi/client";
      script.onerror=fail;
      script.onload=()=>{if(!identity()){fail();return;}clearTimeout(timer);resolve();};
      document.head.appendChild(script);
    });
  }
  return loading;
}

// Invoke directly from a user gesture so that browsers can open the account popup.
export function requestSheetsAccess(clientId:string,signal:AbortSignal):Promise<Token>{
  return new Promise((resolve,reject)=>{
    const api=identity();
    if(!api||!clientId)return reject(new SheetsError(unavailable));
    const close=()=>reject(new SheetsError("Tilkoblingen ble avbrutt. Tillat sprettoppvinduer og prøv igjen."));
    signal.addEventListener("abort",close,{once:true});
    api.initTokenClient({
      client_id:clientId,scope:"openid email "+spreadsheetScope,
      include_granted_scopes:false,prompt:"select_account",
      error_callback:close,
      callback:response=>{
        const scopes=response.scope?.split(" ")??[];
        if(signal.aborted||response.error||!response.access_token||!scopes.includes("openid")||!scopes.includes(spreadsheetScope)||
          !scopes.some(scope=>scope==="email"||scope==="https://www.googleapis.com/auth/userinfo.email")){
          reject(new SheetsError("Tillat e-postadresse og lesetilgang til Google Sheets for å koble til."));return;
        }
        resolve({value:response.access_token,expires:Date.now()+Number(response.expires_in??0)*1000});
      },
    }).requestAccessToken();
  });
}

async function readGoogle<T>(url:string,token:Token,signal:AbortSignal):Promise<T>{
  if(!Number.isFinite(token.expires)||token.expires<=Date.now())throw new SheetsError(expired,true);
  const response=await fetch(url,{headers:{Authorization:"Bearer "+token.value},credentials:"omit",
    referrerPolicy:"no-referrer",cache:"no-store",redirect:"error",signal});
  if(response.status===401)throw new SheetsError(expired,true);
  if([403,404].includes(response.status))throw new SheetsError(denied,response.status===403);
  if(response.status===429)throw new SheetsError("Google har midlertidig begrenset oppslagene. Vent litt og prøv igjen.");
  if(!response.ok||!response.body)throw new SheetsError("Google kunne ikke hente dataene. Kontroller fanene og prøv igjen.");
  const reader=response.body.getReader();
  const decoder=new TextDecoder();
  let bytes=0,body="";
  while(true){
    const {done,value}=await reader.read();
    if(done)break;
    bytes+=value.byteLength;
    // Google's response may contain whitespace and metadata outside the actual copy.
    if(bytes>2*dataLimit){await reader.cancel();throw new SheetsError(oversized);}
    body+=decoder.decode(value,{stream:true});
  }
  return JSON.parse(body+decoder.decode());
}

export async function googleAccount(token:Token,signal:AbortSignal){
  const profile=await readGoogle<{email?:string}>("https://openidconnect.googleapis.com/v1/userinfo",token,signal);
  if(!profile.email)throw new SheetsError("Kontoen deler ingen e-postadresse. Velg en annen konto.",true);
  return profile.email;
}

export function spreadsheetId(link:string){
  const invalidLink="Lim inn en Google Sheets-lenke som begynner med https://docs.google.com/spreadsheets/.";
  let url:URL;
  try{url=new URL(link.trim());}catch{throw new SheetsError(invalidLink);}
  const id=url.pathname.match(/^\/spreadsheets\/(?:u\/\d+\/)?d\/([\w-]+)(?:\/|$)/)?.[1];
  if(url.origin!=="https://docs.google.com"||url.username||url.password||!id||id==="e")throw new SheetsError(invalidLink);
  return id;
}

export async function readWorkbook(link:string,token:Token,signal:AbortSignal):Promise<Workbook>{
  const id=spreadsheetId(link);
  type Meta={properties:{title:string};sheets:{properties:{title:string;hidden?:boolean;sheetType:string}}[]};
  const fields="properties(title),sheets(properties(title,hidden,sheetType))";
  const meta=await readGoogle<Meta>(sheetApi+id+"?fields="+encodeURIComponent(fields),token,signal);
  const tabs=meta.sheets.filter(tab=>tab.properties.sheetType==="GRID").map(({properties})=>({
    title:properties.title,hidden:Boolean(properties.hidden),
  }));
  if(!tabs.length)throw new SheetsError("Regnearket mangler vanlige faner med rader og kolonner.");
  return {id,title:meta.properties.title,tabs};
}

function valuesFromGoogle(title:string,values:unknown){
  if(!Array.isArray(values)||values.length===0)throw new SheetsError(title+" mangler overskrifter i første rad.");
  const rows=values.map(row=>{
    if(!Array.isArray(row))throw new SheetsError(invalid);
    if(row.length>80)throw new SheetsError(title+" har mer enn 80 kolonner.");
    return row.map((cell:unknown)=>{
      if(!["string","number","boolean"].includes(typeof cell))throw new SheetsError(invalid);
      const value=String(cell);
      if(value.length>8000&&Array.from(value).length>8000)throw new SheetsError(title+" har en celle med over 8 000 tegn.");
      return value;
    });
  });
  const headers=rows[0].map(value=>value.trim());
  if(!headers.length||new Set(headers).size!==headers.length||headers.some(value=>!value||value.length>160)){
    throw new SheetsError(title+" må ha én unik overskrift på opptil 160 tegn for hver kolonne.");
  }
  if(rows.some(row=>row.slice(headers.length).some(Boolean)))throw new SheetsError(title+" har verdier uten kolonneoverskrift.");
  return rows;
}

export async function readSnapshot(book:Workbook,selected:string[],contract:Record<string,string[]>,token:Token,signal:AbortSignal):Promise<SheetSnapshot>{
  const titles=book.tabs.map(tab=>tab.title).filter(title=>selected.includes(title));
  if(!titles.length||titles.length>20)throw new SheetsError("Velg mellom 1 og 20 faner.");
  const query=new URLSearchParams({majorDimension:"ROWS",valueRenderOption:"FORMATTED_VALUE"});
  for(const title of titles){
    if(Array.from(title).length>80||/[\\/:?#]/.test(title))throw new SheetsError("Kontroller navnet på fanen «"+title+"». Bruk opptil 80 tegn uten spesialtegn.");
    query.append("ranges","'"+title.split("'").join("''")+"'");
  }
  const data=await readGoogle<{valueRanges:{values?:unknown}[]}>(sheetApi+book.id+"/values:batchGet?"+query,token,signal);
  if(data.valueRanges?.length!==titles.length)throw new SheetsError(invalid);
  const counts=new Map<string,number>();
  let total=0,physical=0;
  const sheets=titles.map((title,index)=>{
    const values=valuesFromGoogle(title,data.valueRanges[index].values);
    physical+=values.length-1;
    if(physical>5000)throw new SheetsError("Velg faner med høyst 5 000 datarader til sammen, medregnet tomme rader mellom oppføringer.");
    const count=values.slice(1).filter(row=>row.some(cell=>cell.trim())).length;
    total+=count;counts.set(title,count);
    return {title,values};
  });
  if(!total)throw new SheetsError("De valgte fanene har ingen datarader under overskriftene.");
  const standard=titles.length===4&&Object.keys(contract).length===4&&sheets.every(({title,values})=>{
    if(!Object.prototype.hasOwnProperty.call(contract,title))return false;
    const headers=values[0].map(value=>value.trim());
    return headers.length===contract[title].length&&contract[title].every(header=>headers.includes(header));
  });
  const file=new File([JSON.stringify({version:1,sheets})],"sheets.json",{type:"application/json"});
  if(file.size>dataLimit)throw new SheetsError(oversized);
  return {file,branch:standard?"PACKAGE":"CUSTOM",counts,total};
}
