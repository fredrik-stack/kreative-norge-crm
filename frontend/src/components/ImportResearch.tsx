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

export function ResearchSources({provider,urls,proposal=false}:Pick<Offer,"provider"|"urls">&{proposal?:boolean}){
  return <>{proposal&&provider==="MODEL"?<strong>KI-forslag</strong>:providers[provider]}{urls.map((url,index)=>{
    const parsed=sourceLink(url);
    return parsed&&<span key={url}> · <a href={url} target="_blank" rel="noopener noreferrer">
      {proposal&&index===0?"Åpne kilde":urls.length>1?"Kilde "+(index+1):"Kilde"} · {parsed.hostname}</a></span>;
  })}</>;
}

// Only the profile value can carry Facebook's identity parameter. Evidence
// links keep the stricter source policy, including for directory profiles.
function valueLink(field:string,value:string){
  return !!sourceLink(value)||(field==="facebook_url"&&
    /^https:\/\/(?:www\.)?facebook\.com\/profile\.php\/?\?id=[1-9][0-9]{4,19}$/.test(value));
}

export function ResearchLink({field,value}:{field:string;value:unknown}){
  return typeof value==="string"&&valueLink(field,value)?
    <a href={value} target="_blank" rel="noopener noreferrer">{value}</a>:null;
}

export function ResearchAlternative({offer,field,disabled,choose}:{
  offer:Offer;field:string;disabled:boolean;choose:()=>void;
}){
  if(typeof offer.value!=="string"||!valueLink(field,offer.value)||!offer.urls.length||
      !offer.urls.every(sourceLink)||offer.urls[0]!==offer.url)return null;
  return <div className="import-review-source-value">
    <p>Alternativ · <ResearchLink field={field} value={offer.value}/> · <ResearchSources {...offer}/></p>
    <button type="button" className="ghost-button" disabled={disabled} onClick={choose}>
      {field==="website"?"Bruk nettside":"Bruk profil"}</button>
  </div>;
}

type Pair={offer:Offer;value:string;choose:()=>void};
type Option={offer:Offer;value:string;index:number;pairs?:Pair[]};
type Choice={
  field:string;offer:Offer;included:boolean;label:string;value:string;preview:boolean;
  options?:Option[];pick?:number;choose:(index:number)=>void;toggle:()=>void;
  lockParent?:boolean;pairs?:Pair[];excluded:boolean;
};
export type ResearchSelection={
  choices:Record<string,Choice>;
  included:string[];
  picks:Record<string,number>;
  category?:string;
  validParent:boolean;
  lockParent:boolean;
};

// Store only the selected index and the server stamp, never an extra copy
// of temporary proposal values. Only pending defaults can be released as a group.
export type ResearchDecisions=Record<string,{stamp:string;index:number;late?:boolean}>;

export function refreshDecisions(previous:ImportResearch|undefined,next:ImportResearch,decisions:ResearchDecisions){
  const result:ResearchDecisions={};
  for(const [key,offer] of Object.entries(next.fields)){
    const unchanged=previous&&previous.model_id===next.model_id&&previous.expires_at===next.expires_at&&
      JSON.stringify(previous.fields[key])===JSON.stringify(offer);
    const prior=decisions[key];
    if(!unchanged){
      // A new explicit alternative needs no index. Never reapply an index
      // from another source, grant, or superseded offer.
      if(!offer.confirm||offer.review&&key==="description"||prior)result[key]={stamp:next.stamp,index:-1,
        late:!prior&&!previous?.fields[key]};
    }else if(prior)result[key]=prior.stamp===previous.stamp?{...prior,stamp:next.stamp}:{stamp:next.stamp,index:-1};
  }
  return result;
}

export function releaseLate(decisions:ResearchDecisions,stamp:string):ResearchDecisions{
  return Object.fromEntries(Object.entries(decisions).filter(([,d])=>!d.late||d.stamp!==stamp));
}

function validOffer(field:string,offer:Offer){
  if(!offer?.urls?.length||!offer.urls.every(sourceLink)||offer.url!==offer.urls[0])return false;
  if(field==="org_number")return offer.provider==="BRREG";
  if(field==="email"||field==="phone")return offer.provider==="OFFICIAL";
  if(field.endsWith("_url"))return typeof offer.value==="string"&&valueLink(field,offer.value);
  return offer.provider==="MODEL"||offer.provider==="OFFICIAL";
}

// Keep the rendered choices and the CARD payload together. A provider cannot
// add a field that isn't displayed, or select a hidden parent/category pair.
export function researchSelection(
  research:ImportResearch, labels:Record<string,string>, context:ImportV2Context,
  selected:(field:string)=>unknown, available:(field:string)=>boolean,
  omitted:(field:string)=>boolean, decisions:ResearchDecisions, choose:(field:string,index:number)=>void,
):ResearchSelection{
  const choices:Record<string,Choice>={};
  const picks:Record<string,number>={};
  let category=importCategorySlug(selected("category"));
  let lockParent=false;
  const children=selected("subcategory");
  const existingChildren=Array.isArray(children)?children:children?[children]:[];
  const allowed=(slug:string|undefined)=>slug?context.contract?.subcategories[slug]??[]:[];
  for(const field of ["category","subcategory","org_number","email","phone","website","description",
    "facebook_url","instagram_url","youtube_url","linkedin_url","tiktok_url","editorial_tags"]){
    const source=research.fields[field];
    if(!source||!available(field))continue;
    if((source.options||source.review||source.provider==="DIRECTORY")&&!source.confirm)continue;
    const options:Option[]=[];
    for(const [index,offer] of (source.options??[source]).entries()){
      if(!validOffer(field,offer))continue;
      let value=Array.isArray(offer.value)?offer.value.join(", "):offer.value;
      if(!value.trim())continue;
      if(field==="category"){
        const slug=importCategorySlug(value);
        if(!slug||!context.contract?.categories[slug]||existingChildren.some(child=>!allowed(slug).includes(child)))continue;
        value=context.contract.categories[slug];
      }
      if(field==="subcategory"&&!allowed(category).includes(value))continue;
      const option:Option={index,offer,value};
      const child=research.fields.subcategory;
      if(field==="category"&&source.confirm&&child?.confirm&&available("subcategory")&&
          !omitted("subcategory")&&!decisions.subcategory){
        const slug=importCategorySlug(value);
        option.pairs=(child.options??[child]).flatMap((item,i)=>
          validOffer("subcategory",item)&&typeof item.value==="string"&&allowed(slug).includes(item.value)
            ? [{offer:item,value:item.value,choose:()=>{choose("category",index);choose("subcategory",i);}}]
            : []);
      }
      options.push(option);
    }
    if(!options.length)continue;
    const request=decisions[field];
    const index=request?(request.stamp===research.stamp?request.index:-1):source.confirm||omitted(field)?-1:0;
    const picked=options.find(option=>option.index===index);
    const {offer,value}=picked??options[0];
    if(field==="category"&&picked)category=importCategorySlug(value);
    if(field==="subcategory"&&picked&&request){
      lockParent=true;
      if(choices.category)choices.category.lockParent=true;
    }
    if(source.options&&picked)picks[field]=picked.index;
    choices[field]={field,offer,excluded:request?.index===-1,included:!!picked,label:labels[field],value,
      pairs:!source.options&&!picked?options[0].pairs:undefined,
      preview:field==="description"&&!!source.review&&!omitted(field)&&!request,
      options:source.options?options:undefined,pick:picks[field],
      choose:i=>choose(field,i),toggle:()=>choose(field,picked?-1:0)};
  }
  return {choices,category,picks,lockParent,included:Object.keys(choices).filter(field=>choices[field].included),
    validParent:!!choices.category?.included&&existingChildren.length>0};
}

function optionLabel(field:string){
  if(field==="email")return "Bruk e-post";
  if(field==="phone")return "Bruk nummer";
  if(field==="category")return "Bruk hovedkategori";
  if(field==="subcategory")return "Bruk underkategori";
  return "Bruk profil";
}

export function ResearchChoice({choice,disabled,collapsed=false}:{
  choice:Choice;disabled:boolean;collapsed?:boolean;
}){
  const {field,label,value,offer,included,toggle,options,lockParent}=choice;
  const link=field==="website"||field.endsWith("_url");
  const blocked=disabled||lockParent;
  const pairs=(parent:string,items?:Pair[])=>items?.map(item=>
    <span key={item.value}> · {parent} / {item.value} · <ResearchSources {...item.offer} proposal/>{" "}
      <button type="button" className="ghost-button" disabled={blocked} onClick={item.choose}>Bruk forslag</button>
    </span>);
  const classification=field==="category"||field==="subcategory";
  return <div className="import-review-source-value">
    {lockParent&&<small className="meta">Velg bort underkategorien før du endrer hovedkategori.</small>}
    {options&&<>
      <small className="meta">{field==="email"&&options.length===2?"To fellesadresser funnet":
        "Flere mulige valg · "+label}</small>
      {options.map(option=>option.index!==choice.pick&&<p key={option.index}>
        {link?<ResearchLink field={field} value={option.value}/>:option.value}
        <small className="meta"> · <ResearchSources {...option.offer} proposal/></small>{" "}
        <button type="button" className="ghost-button" disabled={blocked}
          onClick={()=>choice.choose(option.index)}>{optionLabel(field)}</button>
        {pairs(option.value,option.pairs)}
      </p>)}
    </>}
    {(!options||included)&&<p>
      {offer.review&&!classification&&<><strong>Sjekk formuleringen</strong>{" "}</>}
      {offer.confirm&&(!offer.review||classification&&!choice.excluded)&&!included?<>{offer.provider==="DIRECTORY"&&
        <span className="meta">Profilen står i en oversikt. Kontroller at den tilhører aktøren. </span>}
        <button type="button" className="ghost-button" onClick={toggle} disabled={blocked}>{classification&&!choice.pairs?.length?"Bruk forslag":optionLabel(field)}</button></>:
      <label className="meta"><input type="checkbox" disabled={blocked} checked={included}
        aria-label={"Ta med forslag til "+label} onChange={toggle}/>
        {" "}{included?"Ta med forslag":"Ikke tatt med"}{collapsed?" · "+label:""}</label>}
      {link?<> · <ResearchLink field={field} value={value}/></>:
        (collapsed||!included&&!choice.preview)&&<> · {value}</>}
      <small className="meta"> · <ResearchSources {...offer} proposal/></small>
      {pairs(value,choice.pairs)}
    </p>}
  </div>;
}
