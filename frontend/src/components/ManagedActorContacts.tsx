import {useEffect,useState} from "react";
import {Link} from "react-router-dom";
import {getManagedProfiles,getActorContacts,type ManagedProfileRow} from "../api";
import {Field} from "./Field";
export function ManagedActorContacts({tenantId,actorId,disabled=false}:{tenantId:number;actorId:number;disabled?:boolean}) {
  const [links,setLinks]=useState<Awaited<ReturnType<typeof getActorContacts>>>([]);
  const [people,setPeople]=useState<ManagedProfileRow[]>([]);const [selected,setSelected]=useState("");const [error,setError]=useState(false);
  useEffect(()=>{let active=true;setPeople([]);Promise.all([getManagedProfiles(tenantId,"person"),getActorContacts(tenantId,actorId)]).then(([rows,edges])=>{if(active){setPeople(rows);setLinks(edges);}}).catch(()=>{if(active)setError(true);});return()=>{active=false;};},[tenantId,actorId]);
  return <section aria-label="Kontaktpersoner"><h2>Kontaktpersoner</h2><p>Velg en eksisterende person eller opprett en ny. Rollen, tittelen og offentlig kontakt bestemmes hos denne aktøren.</p>
    {error?<p role="alert">Personlisten kunne ikke hentes.</p>:null}
    <ul>{links.map(link=><li key={link.person_id}><Link to={`/people/${link.person_id}/contacts?actor=${actorId}`}>{link.person__full_name}</Link>{link.title?` · ${link.title}`:""}{link.role?` · ${link.role}`:""}{link.status!=="ACTIVE"?" · inaktiv":""}</li>)}</ul>
    <Field label="Eksisterende person"><select disabled={disabled} value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Velg person</option>{people.map(p=><option value={p.id} key={p.id}>{p.full_name}</option>)}</select></Field>
    {selected&&!disabled?<Link className="ghost-button" to={`/people/${selected}/contacts?actor=${actorId}`}>Rediger kontakt hos aktøren</Link>:null}
    {!disabled?<Link className="ghost-button" to={`/organizations/${actorId}/contacts/new`}>Opprett ny kontaktperson</Link>:<p>Lagre eller forkast profilendringene før du åpner kontakter.</p>}
  </section>;
}
