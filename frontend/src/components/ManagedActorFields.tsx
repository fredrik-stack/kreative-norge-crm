import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { ManagedValues } from "../api";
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
};

export function ManagedActorFields(props: Props) {
  const {tenantId,id,values,change,disabled,error} = props;
  const {tenants,categories,subcategories} = useEditor();
  const value = (key:string) => String(values[key] ?? "");
  const ids = (key:string) => Array.isArray(values[key]) ? values[key] as number[] : [];
  const main = ids("category_ids"), sub = ids("subcategory_ids");
  const region = values.phone_normalization_region===null && values.phone ? "" :
    value("phone_normalization_region") || tenants.find(t=>t.id===tenantId)?.default_phone_region || "";
  const summary = [...categories.filter(c=>main.includes(c.id)),...subcategories.filter(c=>sub.includes(c.id))]
    .map(c=>c.name).concat(props.tagSummary||"").filter(Boolean).join(" · ");
  const linkError=error?.includes("nettadresse")?error:undefined;
  return <>
    <fieldset className="profile-fields" disabled={disabled}>
      <div className="grid two">
        <Field label="Navn" name="name" error={error?.includes("navn")?error:undefined}>
          <input required maxLength={255} value={value("name")} onChange={e=>change({name:e.target.value})}/>
        </Field>
        <OrganizationNumberField tenantId={tenantId} managedId={id} placeEnabled={props.placeEnabled}
          draft={{name:value("name"),org_number:value("org_number"),website_url:value("website_url"),municipalities:props.placeQuery}}
          error={error?.toLowerCase().includes("organisasjonsnummer")?error:undefined}
          change={({municipalities,...fields})=>{
            if(municipalities)props.suggestPlace(municipalities);
            change(fields);
          }}/>
      </div>
      <div className="grid two">
        <Field label="E-post" name="email" error={error?.includes("e-post")?error:undefined}>
          <input type="email" value={value("email")} onChange={e=>change({email:e.target.value||null})}/>
        </Field>
        <Field label="Telefon" name="phone" error={error?.includes("telefon")?error:undefined}>
          <div className="contact-inline-input">
            <PhoneRegionSelect value={region} onChange={r=>change({phone_normalization_region:r||null})}/>
            <input aria-label="Telefon" type="tel" value={value("phone")} onChange={e=>change({
              phone:e.target.value||null,phone_normalization_region:e.target.value?region||null:null,
            })}/>
          </div>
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
    <ProfileSection title="Kategorisering og tags" summary={summary||"Ingen kategorier eller tags valgt"}
      errors={[props.tagError,error?.includes("kategori")?error:undefined]}>
      <div className="grid two">
        <Field label="Hovedkategori">
          <select disabled={disabled} value="" onChange={e=>{
            const key=Number(e.target.value);
            if(key)change({category_ids:[...main,key]});
          }}>
            <option value="">Velg hovedkategori</option>
            {categories.filter(c=>!main.includes(c.id)).map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <div className="meta-row">{categories.filter(c=>main.includes(c.id)).map(c=>
            <button type="button" key={c.id} className="mini-pill category" disabled={disabled}
              aria-label={"Fjern hovedkategori "+c.name} onClick={()=>change({
                category_ids:main.filter(k=>k!==c.id),
                subcategory_ids:sub.filter(k=>!subcategories.some(t=>t.id===k && t.category.id===c.id)),
              })}>{c.name} ×</button>)}</div>
        </Field>
        <Field label="Underkategori">
          <select disabled={disabled||!main.length} value="" onChange={e=>{
            const key=Number(e.target.value);
            if(key)change({subcategory_ids:[...sub,key]});
          }}>
            <option value="">{main.length?"Velg underkategori":"Velg hovedkategori først"}</option>
            {subcategories.filter(c=>main.includes(c.category.id)&&!sub.includes(c.id))
              .map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <div className="meta-row">{subcategories.filter(c=>sub.includes(c.id)).map(c=>
            <button type="button" key={c.id} className="mini-pill subcategory" disabled={disabled}
              aria-label={"Fjern underkategori "+c.name}
              onClick={()=>change({subcategory_ids:sub.filter(k=>k!==c.id)})}>{c.name} ×</button>)}</div>
        </Field>
      </div>
      {props.tags}
    </ProfileSection>
    <ProfileSection title="Internt notat" summary={props.hasNote?"Notat for eget Musikkontor":"Ingen interne notater"}>
      {props.note}
    </ProfileSection>
    <ProfileSection title="Lenker og sosiale medier" summary={value("website_url")||"Nettside og sosiale profiler"} errors={[linkError]}>
      <div className="grid two">{linkFields.map(([key,label])=>
        <Field label={label} name={key} key={key}>
          <input type="url" pattern="https?://.+" placeholder="https://" value={value(key)} disabled={disabled}
            onChange={e=>change({[key]:e.target.value||null})}/>
        </Field>)}</div>
    </ProfileSection>
    <div className="toggle-grid">
      {id && <label className="toggle-card"><input type="checkbox" checked={values.is_published===true}
        disabled={!props.canPublish} onChange={e=>change({is_published:e.target.checked})}/>
        <div><strong>Publiser aktør</strong><p>Vis aktøren offentlig.</p></div></label>}
      <label className="toggle-card"><input type="checkbox" checked={values.publish_phone===true}
        disabled={!props.canPublish||disabled} onChange={e=>change({publish_phone:e.target.checked})}/>
        <div><strong>Publiser telefon</strong><p>Vis telefon når aktøren er offentlig.</p></div></label>
    </div>
  </>;
}

export function ActorDraftPreview({values,tags}:{values:ManagedValues;tags?:string}) {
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
    {["description","email",...(values.publish_phone?["phone"]:[]),"org_number",...linkFields.map(([key])=>key)]
      .map(key=>values[key]?<p key={key}>{String(values[key])}</p>:null)}
    <small>Utkast til aktøropplysninger. Bilder, steder og kontaktpersoner har egne publiseringsvalg.</small>
  </ProfileSection>;
}
