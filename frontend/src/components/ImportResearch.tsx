import type {ImportResearch, ImportV2Context} from "../api";
import {importCategorySlug} from "../editorTaxonomy";

type Offer=ImportResearch["fields"][string];
const providers={DIRECTORY:"Bransjeoversikt",MODEL:"OpenAI",OFFICIAL:"Offisiell nettside",BRREG:"Brønnøysundregistrene"};

function sourceLink(url:string){
  try{
    const parsed=new URL(url);
    if(parsed.protocol==="https:"&&!parsed.username&&!parsed.password&&!parsed.port&&!parsed.search&&!parsed.hash)return parsed;
  }catch{ /* A malformed source must not become a link. */ }
}

export function ResearchSources({provider,urls}:Pick<Offer,"provider"|"urls">){
  return <>{providers[provider]}{urls.map((url,index)=>{
    const parsed=sourceLink(url);
    return parsed&&<span key={url}> · <a href={url} target="_blank" rel="noopener noreferrer">
      {urls.length>1?"Kilde "+(index+1):"Kilde"} · {parsed.hostname}</a></span>;
  })}</>;
}

export function ResearchLink({value}:{value:unknown}){
  return typeof value==="string"&&sourceLink(value)?
    <a href={value} target="_blank" rel="noopener noreferrer">{value}</a>:null;
}

export function ResearchAlternative({offer,website,disabled,choose}:{
  offer:Offer;website:boolean;disabled:boolean;choose:()=>void;
}){
  if(typeof offer.value!=="string"||!sourceLink(offer.value)||!offer.urls.length||
      !offer.urls.every(sourceLink)||offer.urls[0]!==offer.url)return null;
  return <div className="import-review-source-value">
    <p>Alternativ · <ResearchLink value={offer.value}/> · <ResearchSources {...offer}/></p>
    <button type="button" className="ghost-button" disabled={disabled} onClick={choose}>
      {website?"Bruk nettside":"Bruk profil"}</button>
  </div>;
}

type Choice={offer:Offer;included:boolean;label:string;value:string;toggle:()=>void};
export type ResearchSelection={
  choices:Record<string,Choice>;
  included:string[];
  category?:string;
  validParent:boolean;
};

// Keep the rendered choices and the CARD payload together. A provider cannot
// add a field that isn't displayed, or select a hidden parent/category pair.
export function researchSelection(
  research:ImportResearch, labels:Record<string,string>, context:ImportV2Context,
  selected:(field:string)=>unknown, available:(field:string)=>boolean,
  excluded:string[], toggle:(field:string)=>void,
):ResearchSelection{
  const choices:Record<string,Choice>={};
  let category=importCategorySlug(selected("category"));
  const children=selected("subcategory");
  const existingChildren=Array.isArray(children)?children:children?[children]:[];
  const allowed=(slug:string|undefined)=>slug?context.contract?.subcategories[slug]??[]:[];
  for(const field of ["category","subcategory","org_number","email","phone","website","description",
    "facebook_url","instagram_url","youtube_url","linkedin_url","tiktok_url","editorial_tags"]){
    const offer=research.fields[field];
    if(!offer||!available(field)||!offer.urls?.length||!offer.urls.every(sourceLink)||offer.url!==offer.urls[0])continue;
    if(field==="org_number" ? offer.provider!=="BRREG" : field==="email"||field==="phone" ?
      offer.provider!=="OFFICIAL" : field.endsWith("_url") ? (offer.provider==="DIRECTORY")!==!!offer.confirm : offer.provider!=="MODEL"&&offer.provider!=="OFFICIAL")continue;
    const included=!excluded.includes(field);
    let value=Array.isArray(offer.value)?offer.value.join(", "):offer.value;
    if(!value.trim())continue;
    if(field==="category"){
      const slug=importCategorySlug(value);
      if(!slug||!context.contract?.categories[slug]||existingChildren.some(child=>!allowed(slug).includes(child)))continue;
      value=context.contract.categories[slug];
      if(included)category=slug;
    }
    if(field==="subcategory"&&!allowed(category).includes(value))continue;
    choices[field]={offer,included,label:labels[field],value,toggle:()=>toggle(field)};
  }
  return {choices,category,included:Object.keys(choices).filter(field=>choices[field].included),
    validParent:!!choices.category?.included&&existingChildren.length>0};
}

export function ResearchChoice({choice,disabled,collapsed=false}:{
  choice:Choice;disabled:boolean;collapsed?:boolean;
}){
  const {label,value,offer,included,toggle}=choice;
  return <div className="import-review-source-value"><p>
    {offer.confirm&&!included?<><span className="meta">Profilen står i en oversikt. Kontroller at den tilhører aktøren. </span>
      <button type="button" className="ghost-button" onClick={toggle} disabled={disabled}>Bruk profil</button></>:
    <label className="meta"><input type="checkbox" disabled={disabled} checked={included}
      aria-label={"Ta med forslag til "+label} onChange={toggle}/>
      {" "}{included?"Ta med forslag":"Ikke tatt med"}{collapsed?" · "+label:""}</label>}
    {label==="Nettside"&&sourceLink(value)?<> · <ResearchLink value={value}/></>:
      (collapsed||!included)&&<> · {value}</>}
    <small className="meta"> · <ResearchSources {...offer}/></small>
  </p></div>;
}
