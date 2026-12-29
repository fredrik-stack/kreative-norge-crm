import {useState} from "react";
import {importImagePreview, type ImportContactSettings, type ImportFinalPlan, type ImportPublicChange, type ImportPublicView} from "../api";
import {ImportTip} from "./ImportTip";

const fieldLabels: Record<string,string> = {
  facebook_url:"Facebook", instagram_url:"Instagram", youtube_url:"YouTube", linkedin_url:"LinkedIn", tiktok_url:"TikTok",
  name:"Aktørnavn", full_name:"Personnavn", description:"Beskrivelse", org_number:"Organisasjonsnummer",
  category:"Hovedkategori", subcategory:"Underkategori", editorial_tags:"Redaksjonelle tags", website:"Nettside",
  email:"E-post", phone:"Telefon", image:"Bilde", municipality:"Kommune", places:"Steder", structured_places:"Steder",
  title:"Tittel", role:"Rolle", public_contacts:"Kontaktkanaler",
};

export function publicName(item: ImportPublicChange) {
  const view=item.after??item.before;
  return (view?.name||view?.full_name||"Uten navn")+(item.actor?" hos "+item.actor:"");
}

export function publicEffect(item: ImportPublicChange) {
  const subject=item.kind==="actor"?"Aktørside":"Personvisning";
  return subject+(!item.after?" fjernes":!item.before?" blir offentlig":" oppdateres");
}

export function ContactValues({items}:{items?:ImportPublicView["public_contacts"]}) {
  return <>{items?.map(({type,value},i)=>
    <div className="meta" key={i}>{type==="PHONE"?"Telefon":"E-post"} · {value}</div>)}</>;
}

export function HiddenContacts({settings}:{settings?:ImportContactSettings[]}) {
  if(!settings?.length)return null;
  return <>
    <h3>Skjulte kontaktvalg</h3>
    <p>De valgte opplysningene kan bli synlige når aktøren er offentlig, tilknytningen er aktiv og personen vises på aktørsiden.</p>
    <ul className="import-result-list">{settings.map((row,i)=>
      <li key={i}><div>
        <strong>{row.person_name} hos {row.actor_name}</strong>
        {row.title&&<div>{row.title}</div>}
        <div className="meta">{[
          !row.actor_published&&"Upublisert aktør",
          row.status==="INACTIVE"&&"Inaktiv tilknytning",
          !row.publish_person&&"Skjult person",
        ].filter(Boolean).join(" · ")}</div>
        <ContactValues items={row.selected_contacts}/>
      </div></li>)}</ul>
  </>;
}

function text(value:unknown):string {
  if(Array.isArray(value)) return value.map(text).filter(Boolean).join(" · ");
  if(value&&typeof value==="object") {
    const item=value as Record<string,unknown>;
    return String(item.value??item.label??item.name??"");
  }
  return String(value??"");
}
type Context={tenant:number;job:number;revision:number};

function Square({view,context,ordinal}:{view:ImportPublicView;context:Context;ordinal:number}) {
  const [broken,setBroken]=useState(false);
  const image=view.image;
  const prepared=image?.kind==="FALLBACK"?undefined:image?.preparation;
  const src=prepared?importImagePreview(context.tenant,context.job,ordinal,prepared,"square",{
    revision:context.revision, organization_id:image?.organization_id??null,
  }):image?.square;
  return src&&!broken?<img className="import-public-square" src={src} alt={image?.alt??""} onError={()=>setBroken(true)}/>
    :<span className="import-public-square" title={broken?"Forhåndsvisning er utilgjengelig":undefined}
       aria-hidden="true">{(view.name??view.full_name??"–").slice(0,1)}</span>;
}

function Snapshot({view,context,ordinal}:{view:ImportPublicView|null;context:Context;ordinal:number}) {
  if(!view)return <p className="meta">Ikke offentlig</p>;
  return <dl>{Object.entries(fieldLabels).map(([key,label])=>{
    if(key==="image")return view.image&&<div key={key}>
      <dt>{label}</dt><dd>
        <Square view={view} context={context} ordinal={ordinal}/>
        {view.image.kind==="FALLBACK"&&<p>Standardbilde</p>}
        {view.image.alt&&<p>Alternativ tekst · {view.image.alt}</p>}
        {view.image.credit&&<p>Kreditering · {view.image.credit}</p>}
      </dd>
    </div>;
    const value=text(view[key]);
    return value&&<div key={key}><dt>{label}</dt><dd>{value}</dd></div>;
  })}</dl>;
}

function PublicRow({change,context,disabled,onEdit}:{
  change:ImportPublicChange;context:Context;disabled:boolean;onEdit:(ordinal:number)=>void;
}) {
  const [open,setOpen]=useState(false);
  const view=change.after??change.before;
  const changed=Object.keys(fieldLabels).filter(field=>
    JSON.stringify(change.before?.[field])!==JSON.stringify(change.after?.[field]));
  const tags=[["category","category"],["subcategory","subcategory"],["editorial_tags","tag"]]
    .filter(([field])=>text(view?.[field]));
  const detail=change.before&&change.after?changed.map(key=>fieldLabels[key]).join(", ")
    :text(view?.places)||view?.municipality||text(view?.title)||text(view?.role);
  return <li>
    <div className="import-public-row">
      {view&&<Square context={context} view={view} ordinal={change.ordinal}/>}
      <div className="import-public-summary">
        <strong title={publicName(change)}>{publicName(change)}</strong>
        <div className="meta" title={detail}>{detail}</div>
        <div>{tags.map(([field,style])=><span key={field} className={"mini-pill "+style}>{text(view?.[field])}</span>)}</div>
      </div>
      <div className="import-public-controls">
        <span className="import-choice-pill">{publicEffect(change)}</span>
        <button type="button" className="ghost-button" aria-expanded={open} onClick={()=>setOpen(!open)}>
          {open?"Skjul sammenligning":"Se før og etter"}
        </button>
        <button type="button" className="ghost-button" disabled={disabled} onClick={()=>onEdit(change.ordinal)}>Endre</button>
      </div>
    </div>
    {open&&<div className="import-public-compare">
      <section><h3>Før</h3><Snapshot view={change.before} context={context} ordinal={change.ordinal}/></section>
      <section><h3>Etter</h3><Snapshot view={change.after} context={context} ordinal={change.ordinal}/></section>
    </div>}
  </li>;
}

export function ImportPublicCheck({plan,tenant,confirmed,disabled,onConfirm,onEdit,onFinish}:{
  plan:ImportFinalPlan;tenant:number;confirmed:boolean;disabled:boolean;onConfirm:(checked:boolean)=>void;
  onEdit:(ordinal:number)=>void;onFinish:()=>void;
}) {
  const changes=plan.public_changes;
  const actors=changes.filter(change=>change.kind==="actor");
  const visible=actors.filter(item=>item.after);
  const withImage=visible.filter(item=>item.after?.image&&item.after.image.kind.toUpperCase()!=="FALLBACK");
  const phones=changes.reduce((sum,{after})=>sum+Number(Boolean(after?.phone))+
    (after?.public_contacts?.filter(channel=>channel.type==="PHONE").length??0),0);
  const places=changes.reduce((sum,{after})=>sum+(after?.places?.length??Number(Boolean(after?.municipality))),0);
  return <div className="import-final-layout">
    <section className="panel">
      <h2>{changes.length} {changes.length===1?"offentlig endring":"offentlige endringer"}</h2>
      <p>Aktørsider og personvisninger hos aktører, samlet før fullføring.</p>
      <HiddenContacts settings={plan.contact_settings}/>
      <ul className="import-public-list">{changes.map((change,index)=>
        <PublicRow key={index} change={change} context={{tenant,job:plan.job_id,revision:plan.revision}} disabled={disabled} onEdit={onEdit}/>)}</ul>
      <div className="import-step-actions">
        <span className="meta">Endrede valg krever ny bekreftelse.</span>
        <button type="button" className="primary-button" disabled={disabled||!confirmed} onClick={onFinish}>Fullfør import</button>
      </div>
    </section>
    <aside className="import-dashboard-details">
      <section className="panel">
        <h2>Offentlig oppsummering</h2>
        <dl>
          <div><dt>Aktørsider med endring</dt><dd>{actors.length}</dd></div>
          <div><dt>Personvisninger med endring</dt><dd>{changes.length-actors.length}</dd></div>
          <div><dt>Telefoner etter endringene</dt><dd>{phones}</dd></div>
          <div><dt>Steder etter endringene</dt><dd>{places}</dd></div>
        </dl>
      </section>
      <section className="panel">
        <h2>Bilder og interne opplysninger</h2>
        <dl>
          <div><dt>Med godkjent bilde</dt><dd>{withImage.length}</dd></div>
          <div><dt>Uten godkjent bilde</dt><dd>{visible.length-withImage.length}</dd></div>
        </dl>
        <ImportTip>Interne tags og notater publiseres ikke.</ImportTip>
      </section>
      <section className="panel import-public-confirm">
        <label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>onConfirm(e.target.checked)}/>
          <strong>Jeg har kontrollert endringene som blir offentlige</strong></label>
        <p className="meta">Bekreftelsen gjelder hele listen.</p>
      </section>
    </aside>
  </div>;
}
