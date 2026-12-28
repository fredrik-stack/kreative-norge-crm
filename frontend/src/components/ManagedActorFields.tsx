import {PublicSwitch} from "./PublicSwitch";
import { sortedCategories, filterSubcategoriesForCategory } from "../editorTaxonomy";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import type { ActorPreview, ManagedValues } from "../api";
import { useEditor } from "../context/EditorContext";
import { Field } from "./Field";
import { OrganizationNumberField } from "./OrganizationNumberField";
import { PhoneRegionSelect } from "./PhoneRegionSelect";
import { ProfileSection } from "./ProfileSection";
import { linkFields } from "./ManagedCards";

type Props = {
  tenantId: number;
  id: number | null;
  values: ManagedValues;
  change: (patch: ManagedValues) => void;
  disabled: boolean;
  canPublish: boolean;
  placeEnabled: boolean;
  placeText?: string;
  placeQuery: string;
  suggestPlace: (name: string) => void;
  placePicker?: ReactNode;
  tags: ReactNode;
  tagSummary?: string;
  tagError?: string;
  note: ReactNode;
  hasNote: boolean;
  error?: string;
  errorField?: string;
};

export function ManagedActorFields(props: Props) {
  const {tenantId,id,values,change,disabled,error} = props;
  const {tenants} = useEditor();
  const value = (key:string) => String(values[key] ?? "");
  const defaultRegion=tenants.find(t=>t.id===tenantId)?.default_phone_region || "";
  const [pendingRegion,setPendingRegion]=useState<string>();
  const international=value("phone").trim().startsWith("+");
  const region=international ? "" : !value("phone").trim() ? pendingRegion??defaultRegion : values.phone_normalization_region===null ? "" :
    value("phone_normalization_region") || defaultRegion;
  const fieldError=(key:string)=>props.errorField===key?error:undefined;
  const linkError=linkFields.some(([key])=>key===props.errorField)?error:undefined;
  return <>
    <fieldset className="profile-fields" disabled={disabled}>
      <div className="grid two">
        <Field label="Navn" name="name" error={fieldError("name")}>
          <input required maxLength={255} value={value("name")} onChange={e=>change({name:e.target.value})}/>
        </Field>
        <OrganizationNumberField tenantId={tenantId} managedId={id} placeEnabled={props.placeEnabled}
          draft={{name:value("name"),org_number:value("org_number"),website_url:value("website_url"),municipalities:props.placeQuery}}
          error={fieldError("org_number")}
          change={({municipalities,...fields})=>{
            if(municipalities)props.suggestPlace(municipalities);
            change(fields);
          }}/>
      </div>
      <div className="grid two">
        <Field label="E-post" name="email" error={fieldError("email")}>
          <input type="email" value={value("email")} onChange={e=>change({email:e.target.value||null})}/>
        </Field>
        <Field label="Telefon" name="phone" error={fieldError("phone")}>
          <div className="contact-inline-input">
            <PhoneRegionSelect disabled={international} value={region}
              onChange={r=>value("phone").trim()?change({phone_normalization_region:r||null}):setPendingRegion(r)}/>
            <input aria-label="Telefon" type="tel" value={value("phone")} onChange={e=>change({
              phone:e.target.value||null,phone_normalization_region:!e.target.value.trim()||e.target.value.trim().startsWith("+")
                ? null : (international ? defaultRegion : region)||null,
            })}/>
          </div>
          <small className="meta">Velg land hvis nummeret ikke starter med +.</small>
        </Field>
      </div>
      {props.placePicker}
      {id && props.placeEnabled && <div className="field">
        <span className="field-label">Sted</span>
        <div>{props.placeText||"Ingen steder valgt"} · <Link to={`/organizations/${id}/places`}
          state={{municipality:props.placeQuery}}>Se og rediger steder</Link></div>
        {props.placeQuery && <p>Kommuneforslag fra BRREG. Finn «{props.placeQuery}» i Steder og velg riktig kobling der.</p>}
      </div>}
      <Field label="Beskrivelse">
        <textarea rows={3} value={value("description")} onChange={e=>change({description:e.target.value||null})}
          placeholder="En kort beskrivelse til den offentlige aktørsiden."/>
      </Field>
    </fieldset>
    <ProfileClassification {...props}/>
    <ProfileSection title="Internt notat" summary={props.hasNote?"Notat for eget Musikkontor":"Ingen interne notater"}>
      {props.note}
    </ProfileSection>
    <ProfileSection title="Lenker og sosiale medier" summary={value("website_url")||"Nettside og sosiale profiler"} errors={[linkError]}>
      <div className="grid two">{linkFields.map(([key,label])=>
        <Field label={label} name={key} key={key} error={fieldError(key)}>
          <input type="url" pattern="https?://.+" placeholder="https://" value={value(key)} disabled={disabled}
            onChange={e=>change({[key]:e.target.value||null})}/>
        </Field>)}</div>
    </ProfileSection>
    <div className="toggle-grid">
      <PublicSwitch label="Vis aktøren offentlig" checked={values.is_published===true}
        disabled={!id||!props.canPublish} onChange={is_published=>change({is_published})}
        hint={!id?"Nye aktører opprettes upublisert. Åpne den lagrede aktøren for å publisere.":!props.canPublish?"Du kan ikke endre publisering her.":"Publiser aktørsiden med offisielle kontaktopplysninger."}/>
      <PublicSwitch label="Vis telefon offentlig" checked={values.publish_phone===true}
        disabled={!props.canPublish||disabled} onChange={publish_phone=>change({publish_phone})}
        hint="Gjelder når aktøren er offentlig."/>
    </div>
  </>;
}

export function ActorDraftPreview({values,tags,preview}:{values:ManagedValues;tags?:string;preview?:ActorPreview}) {
  const {categories,subcategories}=useEditor();
  return <ProfileSection title="Forhåndsvisning" summary="Se opplysningene før publisering">
    <h3>{String(values.name||"Ny aktør")}</h3>
    <p>{values.is_published?"Publisert ved lagring":"Ikke publisert"}</p>
    <div className="meta-row">
      {categories.filter(c=>Array.isArray(values.category_ids)&&values.category_ids.includes(c.id))
        .map(c=><span className="mini-pill category" key={c.id}>{c.name}</span>)}
      {subcategories.filter(c=>Array.isArray(values.subcategory_ids)&&values.subcategory_ids.includes(c.id))
        .map(c=><span className="mini-pill subcategory" key={c.id}>{c.name}</span>)}
      {tags}
    </div>
    {preview?.image && <figure>
      <img width={90} height={90} src={preview.image.url} alt={preview.image.alt}/>
      {preview.image.credit && <figcaption>{preview.image.credit}</figcaption>}
    </figure>}
    {preview?.places.length ? <p><strong>Sted</strong> {preview.places.join(" · ")}</p> : null}
    {[["description","Beskrivelse"],["email","E-post"],...(values.publish_phone?[["phone","Telefon"]]:[]),
      ["org_number","Org.nr"],...linkFields].map(([key,label])=>values[key]?
      <p key={key}><strong>{label}</strong> {String(values[key])}</p>:null)}
    {preview?.people.length ? <section>
      <h4>Kontaktpersoner</h4>
      {preview.people.map((person,i)=><div key={i}>
        <strong>{person.full_name}</strong> {[person.title,person.role,person.municipality].filter(Boolean).join(" · ")}
        {person.public_contacts.map((channel,k)=><p key={k}>{channel.type==="EMAIL"?"E-post":"Telefon"} {channel.value}</p>)}
      </div>)}
    </section> : null}
    <small>Utkast med egne feltvalg og lagrede offentlige steder. Kontaktpersoner følger valgene i utkastet. Bare publiserte bilder vises.</small>
  </ProfileSection>;
}

export function ProfileClassification(props:Pick<Props,"values"|"change"|"disabled"|"tags"|"tagSummary"|"tagError"|"errorField"|"error">) {
  const {categories,subcategories}=useEditor();
  const {values,change,disabled}=props;
  const ids = (key:string) => Array.isArray(values[key]) ? values[key] as number[] : [];
  const main = ids("category_ids"), sub = ids("subcategory_ids");
  const allowed=sortedCategories(categories);
  const children=allowed.filter(c=>main.includes(c.id)).flatMap(parent=>
    filterSubcategoriesForCategory(subcategories.filter(c=>c.category.id===parent.id),parent.slug)).filter(c=>!sub.includes(c.id));
  const summary = [...categories.filter(c=>main.includes(c.id)),...subcategories.filter(c=>sub.includes(c.id))]
    .map(c=>c.name).concat(props.tagSummary||"").filter(Boolean).join(" · ");
  return (<ProfileSection title="Kategorisering og tags" summary={summary||"Ingen kategorier eller tags valgt"}
      errors={[props.tagError,props.errorField==="classification"?props.error:undefined]}>
      <div className="classification-heading"><strong>Kategori og underkategori</strong><small className="meta">Velg hovedkategori, deretter underkategori.</small></div>
      <div className="grid two">
        <Field label="Hovedkategori">
          <select disabled={disabled} value="" onChange={e=>{
            const key=Number(e.target.value);
            if(key)change({category_ids:[...main,key]});
          }}>
            <option value="">Velg hovedkategori</option>
            {allowed.filter(c=>!main.includes(c.id)).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <div className="meta-row">{categories.filter(c=>main.includes(c.id)).map(c=>
            <button type="button" key={c.id} className="mini-pill category" disabled={disabled}
              aria-label={"Fjern hovedkategori "+c.name} onClick={()=>change({
                category_ids:main.filter(k=>k!==c.id),
                subcategory_ids:sub.filter(k=>!subcategories.some(t=>t.id===k && t.category.id===c.id)),
              })}>{c.name} ×</button>)}</div>
        </Field>
        <Field label="Underkategori">
          <select disabled={disabled||!children.length} value="" onChange={e=>{
            const key=Number(e.target.value);
            if(key)change({subcategory_ids:[...sub,key]});
          }}>
            <option value="">{main.length?"Velg underkategori":"Velg hovedkategori først"}</option>
            {children
              .map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <div className="meta-row">{subcategories.filter(c=>sub.includes(c.id)).map(c=>
            <button type="button" key={c.id} className="mini-pill subcategory" disabled={disabled}
              aria-label={"Fjern underkategori "+c.name}
              onClick={()=>change({subcategory_ids:sub.filter(k=>k!==c.id)})}>{c.name} ×</button>)}</div>
        </Field>
      </div>
      {props.tags}
    </ProfileSection>);
}
