import {PublicSwitch} from "./PublicSwitch";
import {useEffect,useId,useMemo,useRef,useState} from "react";
import {Link} from "react-router-dom";
import {getManagedProfiles,getActorContacts,getContactProfile,
  type ActorContactCommand,type ContactProfile,type ManagedProfile,type ActorPreview,type ManagedProfileRow} from "../api";
import {AssignedChannels} from "./ManagedCards";
import {makeDraft} from "./PersonFields";
import {visibleChannels,orderedChannels} from "../pages/personSave";
import {Field} from "./Field";

type Relation={organization_id:number;role:string|null;title:string|null;status:"ACTIVE"|"INACTIVE";publish_person:boolean;public_contact_keys:string[]};
type Draft={person:number;profile:ContactProfile;old?:Relation;value:Relation;removed:boolean;preview?:boolean};
export type ActorContactChange={command:ActorContactCommand;person?:ActorPreview["people"][number];before:string;after:string};
export type ActorContactForm={changes:ActorContactChange[];busy:boolean};
function detail(profile:ContactProfile,r?:Relation){
  if(!r||r.status!=="ACTIVE"||!r.publish_person)return "";
  return [profile.full_name,r.title,r.role,...profile.public_places??[],...visibleChannels(makeDraft(profile).rows,r.public_contact_keys)].filter(Boolean).join(" · ");
}
export function draftPreview(profile:ManagedProfile,changes:ActorContactChange[],published:boolean|undefined) {
  const saved=profile.preview;
  if(!saved||published===undefined)return saved;
  if(!published)return {...saved,people:[]};
  const base=(profile.publication?.people??saved.people)
    .filter(p=>!changes.some(e=>e.command.person_id===p.person_id));
  return {...saved,people:[...base,...changes.flatMap(e=>e.person?[e.person]:[])]
    .sort((a,b)=>a.full_name.localeCompare(b.full_name,"nb"))};
}
const clean=(s:string)=>s.normalize("NFC").toLocaleLowerCase("nb").trim();
export function ManagedActorContacts({tenantId,actorId,disabled=false,register,canPublish=true,published=false}:{
  tenantId:number;actorId:number;disabled?:boolean;canPublish?:boolean;published?:boolean;register?:(form:ActorContactForm|null)=>void;
}) {
  const [loadedScope,setScope]=useState("");
  const [links,setLinks]=useState<Awaited<ReturnType<typeof getActorContacts>>>([]);
  const [people,setPeople]=useState<ManagedProfileRow[]>([]);
  const [drafts,setDrafts]=useState<Draft[]>([]);
  const [query,setQuery]=useState("");
  const [position,setPosition]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [retry,setRetry]=useState(0);
  const generation=useRef(0);
  const scope=tenantId+":"+actorId;
  const listId=useId();
  useEffect(()=>{
    const now=++generation.current;
    setScope("");setDrafts([]);setLinks([]);setPeople([]);setQuery("");setBusy(false);setError("");
    Promise.all([getManagedProfiles(tenantId,"person"),getActorContacts(tenantId,actorId)]).then(([rows,edges])=>{
      if(now===generation.current){setPeople(rows);setLinks(edges);setScope(scope);}
    }).catch(()=>{if(now===generation.current)setError("Personlisten kunne ikke hentes.");});
    return()=>{generation.current++;};
  },[tenantId,actorId,scope,retry]);
  const ready=loadedScope===scope;
  const locked=!ready||disabled||busy;
  const changes=useMemo<ActorContactChange[]>(()=>!ready?[]:drafts.flatMap(d=>{
    if(!d.removed&&JSON.stringify(d.old)===JSON.stringify(d.value))return [];
    return [{command:{person_id:d.person,revision:d.profile.revision,relation:d.removed?
      {action:"DELETE" as const,organization_id:actorId}:{...d.value,action:"SET" as const}},
      person:!d.removed&&d.value.status==="ACTIVE"&&d.value.publish_person?{
        full_name:d.profile.full_name,role:d.value.role??undefined,title:d.value.title??undefined,
        municipality:d.profile.public_places?.join("; "),
        public_contacts:orderedChannels(makeDraft(d.profile).rows,d.value.public_contact_keys)
          .map(c=>({type:c.type,value:c.value})),
      }:undefined,
      before:detail(d.profile,d.old),after:d.removed?"":detail(d.profile,d.value)}];
  }),[drafts,actorId,ready]);
  useEffect(()=>{register?.({changes,busy});return()=>register?.(null);},[register,changes,busy]);
  const linked=new Set([...links.map(l=>l.person_id),...drafts.map(d=>d.person)]);
  const matches=ready&&query.trim()?people.filter(p=>clean([p.full_name,p.place_text,"#"+p.id,
    ...p.contacts?.map(c=>c.value)??[]].join(" ")).includes(clean(query))).slice(0,8):[];

  async function begin(person:number,existing:boolean){
    if(locked||(!existing&&linked.has(person)))return;
    const now=generation.current;
    setBusy(true);setError("");
    try{
      const profile=await getContactProfile(tenantId,person);
      if(now!==generation.current)return;
      const saved=profile.relations.find(e=>e.organization_id===actorId);
      if(!profile.can_write||existing!==!!saved||!profile.actors.some(a=>a.id===actorId))throw new Error("STALE");
      const value:Relation={organization_id:actorId,title:saved?.title??null,role:saved?.role??null,
        status:saved?.status??"ACTIVE",publish_person:saved?.publish_person??false,
        public_contact_keys:saved?.public_contact_ids.map(String)??[]};
      setDrafts(current=>[...current.filter(d=>d.person!==person),{person,profile,old:saved?value:undefined,value,removed:false}]);
      setQuery("");setPosition(0);
    }catch{if(now===generation.current)setError("Koblingen eller tilgangen er endret. Les inn aktøren på nytt før du fortsetter.");}
    finally{if(now===generation.current)setBusy(false);}
  }
  function edit(d:Draft,changes:Partial<Relation>,removed=false){
    setDrafts(items=>items.map(item=>item===d?{...d,value:{...d.value,...changes},removed,preview:undefined}:item));
  }
  function preview(d:Draft){
    setDrafts(items=>items.map(item=>item===d?{...d,preview:true}:item));
  }

  return <section aria-label="Kontaktpersoner" className="actor-links">
    <div className="actor-links-header"><h3>Personkoblinger</h3>
      {ready&&<small className="meta">{links.length+drafts.filter(d=>!d.old).length-drafts.filter(d=>d.removed).length} koblinger</small>}
    </div>
    {error&&<p role="alert">{error} {!ready&&<button type="button" className="table-link" onClick={()=>setRetry(n=>n+1)}>Prøv igjen</button>}</p>}
    {ready&&links.filter(l=>!drafts.some(d=>d.person===l.person_id)).map(link=>{
      const person=people.find(row=>row.id===link.person_id);
      const edge=person?.relations?.find(row=>row.organization_id===actorId);
      return <div className="actor-link-item" key={link.person_id}>
        <div><Link to={"/people/"+link.person_id+"/contacts?actor="+actorId}>{link.person__full_name}</Link>
          {[link.title,link.role,link.status!=="ACTIVE"?"Inaktiv":""].filter(Boolean).map((s,i)=><span key={i}> · {s}</span>)}
          {person&&edge&&<AssignedChannels person={person} edge={edge}/>}
        </div>
        <button type="button" disabled={locked} className="table-link" onClick={()=>void begin(link.person_id,true)}>Rediger kobling</button>
      </div>;
    })}
    {ready&&drafts.map(d=><fieldset key={d.person} disabled={locked} className="actor-relation">
      <legend>{d.profile.full_name}</legend>
      {d.removed?<p>Koblingen fjernes ved lagring. Personen beholdes.</p>:<>
        <div className="grid two">{(["title","role"] as const).map(k=>
          <Field key={k} label={k==="title"?"Tittel hos aktøren":"Rolle hos aktøren"}>
            <input value={d.value[k]??""} maxLength={255} onChange={e=>edit(d,{[k]:e.target.value||null})}/>
          </Field>)}</div>
        <label className="inline-check"><input type="checkbox" checked={d.value.status==="ACTIVE"}
          disabled={d.value.publish_person&&!canPublish} onChange={e=>edit(d,{status:e.target.checked?"ACTIVE":"INACTIVE"})}/>Aktiv kobling</label>
        <PublicSwitch label="Vis personen" checked={d.value.publish_person} disabled={!canPublish}
          onChange={publish_person=>edit(d,{publish_person})} hint="Gjelder ved aktiv kobling hos en offentlig aktør."/>
        <div className="person-contact-group" role="group" aria-label="Offentlige kontaktkanaler">
          <strong>Offentlige kontaktkanaler</strong>
          {[...d.profile.contacts].sort((a,b)=>a.type.localeCompare(b.type)).map(c=>{
            const k=String(c.id),keys=d.value.public_contact_keys;
            return <PublicSwitch key={k} label={c.value} checked={keys.includes(k)}
              disabled={!canPublish} onChange={show=>edit(d,{public_contact_keys:show?[...keys,k]:keys.filter(v=>v!==k)})}/>;
          })}
        </div>
        <button type="button" className="table-link" onClick={()=>void preview(d)}>Forhåndsvis denne kontaktpersonen</button>
        {d.preview&&<aside aria-label="Offentlig kontaktforhåndsvisning">
          <p>{published?(detail(d.profile,d.value)||"Personen vises ikke offentlig."):"Aktøren er ikke publisert."}</p>
        </aside>}
        {d.old&&canPublish&&<button type="button" className="table-link" onClick={()=>edit(d,{},true)}>Fjern kobling</button>}
      </>}
      <button type="button" className="table-link" onClick={()=>setDrafts(items=>items.filter(item=>item!==d))}>
        {d.removed?"Angre fjerning":"Avbryt koblingsendring"}</button>
    </fieldset>)}
    <Field label="Knytt til eksisterende person">
      <input role="combobox" aria-label="Knytt til eksisterende person" aria-expanded={matches.length>0}
        aria-controls={listId} aria-autocomplete="list" autoComplete="off" placeholder="Søk etter person"
        aria-activedescendant={matches[position]?listId+"-"+position:undefined}
        value={ready?query:""} disabled={locked||!canPublish} onChange={e=>{setQuery(e.target.value);setPosition(0);}}
        onKeyDown={e=>{
          if(e.key==="Escape"){e.preventDefault();setQuery("");}
          if(e.key==="Enter"){e.preventDefault();if(matches[position])void begin(matches[position].id,false);}
          if(matches.length&&["ArrowDown","ArrowUp"].includes(e.key)){
            e.preventDefault();setPosition(i=>(i+(e.key==="ArrowDown"?1:-1)+matches.length)%matches.length);
          }
        }}/>
    </Field>
    {ready&&query.trim()&&!matches.length&&<p role="status">Ingen treff</p>}
    <div role="listbox" id={listId} hidden={!matches.length} aria-label="Personforslag">
      {matches.map((p,i)=><button type="button" role="option" key={p.id} disabled={locked||linked.has(p.id)}
        id={listId+"-"+i} aria-selected={i===position} tabIndex={-1} onClick={()=>void begin(p.id,false)}>
        {[p.full_name,p.place_text,p.contacts?.[0]?.value,"#"+p.id,linked.has(p.id)?"Allerede tilknyttet":""].filter(Boolean).join(" · ")}
      </button>)}
    </div>
    {!locked&&canPublish&&<Link className="table-link" to={"/organizations/"+actorId+"/contacts/new"}>Opprett ny kontaktperson</Link>}
  </section>;
}
