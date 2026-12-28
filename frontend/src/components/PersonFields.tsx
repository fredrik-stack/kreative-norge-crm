import type {ContactDraftRow,ContactProfile} from "../api";
import {EditorIcon} from "./EditorIcon";
import {Field} from "./Field";
import {PhoneRegionSelect} from "./PhoneRegionSelect";
import {ProfileSection} from "./ProfileSection";

export type EdgeChoice={organization_id:number;title:string|null;preferred_email_keys:string[]};
export type PersonDraft={full_name:string;rows:ContactDraftRow[];relations:EdgeChoice[]};

export function makeDraft(profile:ContactProfile):PersonDraft {
  return {full_name:profile.full_name,rows:profile.contacts.map(c=>({
    key:String(c.id),id:c.id,type:c.type,value:c.value,region:c.normalization_region,is_primary:c.is_primary,action:"KEEP",
  })),relations:profile.relations.map(r=>({
    organization_id:r.organization_id,title:r.title,preferred_email_keys:(r.preferred_email_ids??[]).map(String),
  }))};
}

export function PersonChannels({draft,change}:{draft:PersonDraft;change:(draft:PersonDraft)=>void}){
  const edit=(row:ContactDraftRow,patch:Partial<ContactDraftRow>)=>{
    const rows=draft.rows.map(r=>r.key===row.key?{...r,...patch}:
      r.type===row.type&&patch.is_primary?{...r,is_primary:false}:r);
    change({...draft,rows});
  };
  return <div className="grid two person-contact-groups">
    {(["EMAIL","PHONE"] as const).map(type=>{
      const phone=type==="PHONE",title=phone?"Telefon":"E-post";
      const rows=draft.rows.filter(r=>r.type===type);
      function add(){
        change({...draft,rows:[...draft.rows,{key:crypto.randomUUID(),id:null,type,value:"",region:null,is_primary:false,action:"SET"}]});
      }
      return <section className="person-contact-group" key={type} aria-label={phone?"Telefonnumre":"E-postadresser"}>
        <h3><EditorIcon name={phone?"phone":"email"}/> {title}</h3>
        {rows.map((row,i)=>{
          const label=title+" "+(i+1);
          if(row.action==="DELETE")return <div className="contact-removal" key={row.key}>
            {row.value} · fjernes ved lagring
            <button type="button" className="table-link" onClick={()=>edit(row,{action:"KEEP"})}>Angre fjerning</button>
          </div>;
          return <div key={row.key} className="person-contact-row">
            <Field label={label} hideLabel={!i}>
              <div className={phone?"contact-inline-input":undefined}>
                {phone&&<PhoneRegionSelect ariaLabel={"Land/region "+label.toLowerCase()}
                  disabled={row.value.trim().startsWith("+")} value={row.region??""} onChange={v=>edit(row,{region:v||null})}/>}
                <input aria-label={label} type={phone?"tel":"email"} value={row.value} required
                  onChange={e=>edit(row,{value:e.target.value,...(phone&&e.target.value.trim().startsWith("+")?{region:null}:{})})}/>
              </div>
            </Field>
            <div className="person-contact-options">
              <label className="inline-check compact"><input type="checkbox" checked={row.is_primary}
                onChange={e=>edit(row,{is_primary:e.target.checked})}/>Primær</label>
              <button type="button" className="table-link contact-remove" onClick={()=>{
                if(row.id)edit(row,{action:"DELETE"});
                else change({...draft,rows:draft.rows.filter(r=>r!==row),
                  relations:draft.relations.map(r=>({...r,preferred_email_keys:r.preferred_email_keys.filter(k=>k!==row.key)}))});
              }}>Fjern</button>
            </div>
          </div>;
        })}
        <button className="table-link add-contact" type="button" onClick={add}>
          + Legg til {rows.length?"ekstra ":""}{title.toLowerCase()}</button>
        {phone&&<small className="meta">Velg land hvis nummeret ikke starter med +.</small>}
      </section>;
    })}
  </div>;
}

export function PersonEdges({draft,profile,change}:{draft:PersonDraft;profile:ContactProfile;change:(draft:PersonDraft)=>void}){
  const emails=draft.rows.filter(r=>r.type==="EMAIL"&&r.action!=="DELETE"&&r.value.trim());
  return <ProfileSection title="Aktørkoblinger" summary={draft.relations.length+" koblinger"}>
    {!draft.relations.length&&<small className="meta">Knytt personen til en aktør i Rediger aktør.</small>}
    {draft.relations.map(r=>{
      const update=(patch:Partial<EdgeChoice>)=>change({...draft,relations:draft.relations.map(t=>r===t?{...r,...patch}:t)});
      const name=profile.actors.find(a=>a.id===r.organization_id)?.name;
      return <fieldset className="actor-relation" key={r.organization_id}>
        <legend>{name}</legend>
        <div className="grid two">
          <Field label="Tittel hos aktøren"><input maxLength={255} value={r.title??""}
            onChange={e=>update({title:e.target.value||null})}/></Field>
          <fieldset className="field relation-emails">
            <legend className="field-label">E-post hos aktøren</legend>
            {!emails.length&&<small className="meta">Legg til e-post på personen først.</small>}
            {emails.map(c=><label key={c.key} className="inline-check compact">
              <input type="checkbox" checked={r.preferred_email_keys.includes(c.key)} onChange={e=>update({
                preferred_email_keys:e.target.checked?[...r.preferred_email_keys,c.key]:r.preferred_email_keys.filter(k=>k!==c.key),
              })}/>{c.value}</label>)}
          </fieldset>
        </div>
      </fieldset>;
    })}
  </ProfileSection>;
}
