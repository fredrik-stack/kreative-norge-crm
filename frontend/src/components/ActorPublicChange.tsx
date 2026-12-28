import type {ManagedProfile,ManagedValues} from "../api";
import {useEditor} from "../context/EditorContext";
import {linkFields} from "./ManagedCards";
import type {ActorContactChange} from "./ManagedActorContacts";

export function ActorPublicChange({before,values,changes,edges,tags}:{
  before:ManagedProfile;values:ManagedValues;changes:ManagedValues;edges:ActorContactChange[];
  tags?:string;
}){
  const {categories,subcategories}=useEditor();
  const labels:Record<string,string>={name:"Navn",org_number:"Org.nr",email:"E-post",description:"Beskrivelse",phone:"Telefon",
    publish_phone:"Vis telefon",phone_normalization_region:"Telefonland",category_ids:"Hovedkategori",
    subcategory_ids:"Underkategori",...Object.fromEntries(linkFields)};
  const existingTags=(before.shared_names??before.publication?.tag_names)?.join(", ")??"";
  const publishing="is_published" in changes;
  const personDetails=before.publication?.people??[];
  function visible(data:ManagedValues,key:string){
    if(!data.is_published)return "–";
    if((key==="phone"||key==="phone_normalization_region")&&!data.publish_phone)return "–";
    const v=data[key];
    if(Array.isArray(v))return (key==="category_ids"?categories:subcategories)
      .filter(c=>v.includes(c.id)).map(c=>c.name).join(", ")||"–";
    return typeof v==="boolean"?(v?"Ja":"Nei"):String(v||"–");
  }
  return <>
    <p><strong>{String(before.core.name)}</strong> · {publishing?(values.is_published?
      "Aktørsiden blir offentlig.":"Hele aktørsiden tas bort fra offentlig visning."):"Endringen gjelder den delte aktørsiden."}</p>
    <ul>{Object.keys(labels).map(key=>{
      if(!publishing&&!(key in changes)&&!(key==="phone"&&"publish_phone" in changes))return null;
      const from=visible(before.core,key),to=visible(values,key);
      return from===to?null:<li key={key}>{labels[key]} · {from} → {to}</li>;
    })}
    {publishing&&before.preview?.places.length?<li>Sted · {values.is_published?"Vises":"Fjernes"} · {before.preview.places.join(" · ")}</li>:null}
    {(publishing||tags!==undefined)&&<li>Tags · {before.core.is_published?existingTags||"–":"–"} → {values.is_published?(tags??existingTags)||"–":"–"}</li>}
    {publishing&&personDetails.filter(p=>!edges.some(e=>e.command.person_id===p.person_id)).map(p=>
      <li key={p.person_id}>{values.is_published?"Vises":"Fjernes"} · {[p.full_name,p.title,p.role,p.municipality,
        ...p.public_contacts.map(c=>c.value)].filter(Boolean).join(" · ")}</li>)}
    {edges.map(edge=>{
      const from=before.core.is_published?edge.before:"";
      const to=values.is_published?edge.after:"";
      return from===to?null:<li key={edge.command.person_id}>Kontaktperson · {from||"–"} → {to||"–"}</li>;
    })}</ul>
    <p>Kontroller valgene før du lagrer. Interne opplysninger forblir private.</p>
  </>;
}
