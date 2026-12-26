import {useCallback,useEffect,useMemo,useRef,useState} from "react";
import {Link,useNavigate,useParams,useSearchParams} from "react-router-dom";
import {ApiError,getContactProfile,saveContactProfile,readBackContact,previewContact,createContactPerson,readBackContactCreation,previewNewContact,getManagedProfiles,type ContactProfile,type ContactDraftRow,type ContactRelationPatch,type ContactPayload,type ContactPreview} from "../api";
import type {ManagedForm} from "./ManagedProfilesPage";
import {Field} from "../components/Field";
import {PhoneRegionSelect} from "../components/PhoneRegionSelect";

type RelationDraft={organization_id:number;role:string;title:string;status:"ACTIVE"|"INACTIVE";publish_person:boolean;public_contact_keys:string[];deleted:boolean};
type Draft={full_name:string;rows:ContactDraftRow[];relations:RelationDraft[]};
function relationDraft(actor:number):RelationDraft{return {organization_id:actor,role:"",title:"",status:"ACTIVE",publish_person:false,public_contact_keys:[],deleted:false};}
function draftFrom(profile:ContactProfile,actor:number|null):Draft {
  const relations:RelationDraft[]=profile.relations.map(r=>({organization_id:r.organization_id,role:r.role??"",title:r.title??"",status:r.status,publish_person:r.publish_person,public_contact_keys:r.public_contact_ids.map(String),deleted:false}));
  if(actor&&profile.can_write&&!relations.some(r=>r.organization_id===actor))relations.push(relationDraft(actor));
  return {full_name:profile.full_name,rows:profile.contacts.map(c=>({key:String(c.id),id:c.id,type:c.type,value:c.value,region:c.normalization_region,is_primary:c.is_primary,action:"SET"})),relations};
}
const errorMessage=(error:unknown)=>{
  const code=error instanceof ApiError?(error.data as {code?:string})?.code:undefined;
  if(code==="STALE_REVISION")return "Personen er endret av noen andre. Utkastet er beholdt. Last inn nytt grunnlag før du prøver igjen.";
  if(code==="CONTACT_IN_USE")return "Kontaktkanalen er fortsatt valgt hos en aktør. Fjern det offentlige valget på koblingen før kanalen slettes.";
  if(code==="DUPLICATE_CONTACT")return "Samme e-post eller telefon finnes flere ganger. Behold én rad per kontaktkanal.";
  if(code==="INVALID_CONTACT_VALUE")return "Kontroller e-post og telefon. Nasjonale telefonnumre trenger valgt land/region.";
  return "Endringen kunne ikke bekreftes. Utkastet er beholdt. Ingen automatisk gjentakelse.";
};

export function ContactProfilePage({tenantId,register}:{tenantId:number;register:(form:ManagedForm|null)=>void}) {
  const params=useParams();const [search]=useSearchParams();const navigate=useNavigate();
  const person=Number(params.personId)||null;const actor=Number(params.orgId??(person?search.get("actor"):null))||null;
  const [profile,setProfile]=useState<ContactProfile|null>(null);const [draft,setDraft]=useState<Draft|null>(null);const [baseline,setBaseline]=useState("");
  const [actors,setActors]=useState<ContactProfile["actors"]>([]);const [chosenActor,setChosenActor]=useState("");
  const [navigateAfterSave,setNavigateAfterSave]=useState<number|null>(null);
  const [saving,setSaving]=useState(false);const [uncertain,setUncertain]=useState(false);const [confirmed,setConfirmed]=useState(false);
  const [error,setError]=useState<string|null>(null);const [status,setStatus]=useState<string|null>(null);const [preview,setPreview]=useState<ContactPreview|null>(null);const [previewBusy,setPreviewBusy]=useState(false);
  const busy=useRef(false);const generation=useRef(0);
  const pendingOperation=useRef<{operation_id:string;before_revision:string;person:number|null}|null>(null);
  const apply=useCallback((state:ContactProfile)=>{const next=draftFrom(state,null);setProfile(state);setDraft(next);setBaseline(JSON.stringify(next));setActors(state.actors);setConfirmed(false);setUncertain(false);setPreview(null);},[]);
  useEffect(()=>{const current=++generation.current;setNavigateAfterSave(null);busy.current=false;pendingOperation.current=null;setSaving(false);setPreviewBusy(false);setProfile(null);setDraft(null);setError(null);setStatus(null);setPreview(null);setUncertain(false);setConfirmed(false);
    if(person)void getContactProfile(tenantId,person).then(state=>{if(current!==generation.current)return;const base=draftFrom(state,null);const next=draftFrom(state,actor);setProfile(state);setDraft(next);setBaseline(JSON.stringify(base));setActors(state.actors);}).catch(()=>{if(current===generation.current)setError("Kontakter kunne ikke hentes. Ingen annen kontaktkilde brukes.");});
    else if(params.personId==="new"){
      const next:Draft={full_name:"",rows:[],relations:[]};
      setDraft(next);setBaseline(JSON.stringify(next));setActors([]);
    }
    else if(actor)void getManagedProfiles(tenantId,"organization").then(rows=>{if(current!==generation.current)return;const list=rows.map(r=>({id:r.id,name:r.name??"Aktør",is_published:r.is_published===true}));if(!list.some(a=>a.id===actor))throw new Error("scope");setActors(list);const next={full_name:"",rows:[],relations:[relationDraft(actor)]};setDraft(next);setBaseline(JSON.stringify(next));}).catch(()=>{if(current===generation.current)setError("Aktørtilgangen kunne ikke bekreftes.");});
    return()=>{generation.current++;};
  },[tenantId,person,actor]);
  const dirty=Boolean(draft&&JSON.stringify(draft)!==baseline)||uncertain;
  const publicEffect=Boolean(draft&&draft.relations.some(r=>actors.some(a=>a.id===r.organization_id&&a.is_published)));
  const disabled=saving||uncertain||previewBusy||navigateAfterSave!==null||(profile?.can_write===false);
  const patch=useCallback(():ContactPayload|null=>draft?{revision:profile?.revision??"",operation_id:crypto.randomUUID(),full_name:draft.full_name,contact_patch:{action:"EDIT",rows:draft.rows},relation_patch:draft.relations.map((r):ContactRelationPatch=>r.deleted?{action:"DELETE",organization_id:r.organization_id}:{action:"SET",organization_id:r.organization_id,role:r.role||null,title:r.title||null,status:r.status,publish_person:r.publish_person,public_contact_keys:r.public_contact_keys}),confirmed_public:confirmed}:null,[draft,profile,confirmed]);
  const discard=useCallback(()=>{if(busy.current||uncertain||!draft)return;pendingOperation.current=null;if(profile)apply(profile);else{setDraft({full_name:"",rows:[],relations:actor?[relationDraft(actor)]:[]});setUncertain(false);setError(null);}setPreview(null);},[profile,apply,draft,actor,uncertain]);
  const save=useCallback(async()=>{
    const payload=patch();if(!payload||busy.current||uncertain||previewBusy)return false;
    if(!dirty)return true;
    if(publicEffect&&!confirmed){setError("Bekreft endringen på den offentlige aktørsiden før du lagrer.");return false;}
    busy.current=true;setSaving(true);setError(null);setStatus(null);const current=generation.current;
    pendingOperation.current={operation_id:payload.operation_id,before_revision:payload.revision,person};
    try {
      let savedPerson=person;
      try {if(person)await saveContactProfile(tenantId,person,payload);else {const {revision:_,...creation}=payload;savedPerson=(await createContactPerson(tenantId,actor,creation)).person_id;}}
      catch(error){if(error instanceof ApiError&&error.status<500)throw error;
        if(person){const receipt=await readBackContact(tenantId,person,payload.revision,payload.operation_id);if(!receipt.committed||!receipt.current)throw new Error("unknown");}
        else {const receipt=await readBackContactCreation(tenantId,payload.operation_id);if(!receipt.committed||!receipt.current||!receipt.person_id)throw new Error("unknown");savedPerson=receipt.person_id;}
      }
      if(current!==generation.current)return true;
      setStatus("Person, kontakter og aktørkoblinger er lagret.");
      if(savedPerson){try{apply(await getContactProfile(tenantId,savedPerson));pendingOperation.current=null;if(!person)setNavigateAfterSave(savedPerson);}catch{setUncertain(true);setError("Lagringen er bekreftet. Les gjeldende status før neste endring.");}}
      return true;
    } catch(error){if(current===generation.current){if(!(error instanceof ApiError&&error.status<500))setUncertain(true);setError(errorMessage(error));}return false;}
    finally {if(current===generation.current){busy.current=false;setSaving(false);}}
  },[patch,person,actor,tenantId,dirty,publicEffect,confirmed,uncertain,previewBusy,apply,navigate]);
  const handle=useMemo(()=>({dirty,saving:saving||previewBusy,save,discard}),[dirty,saving,previewBusy,save,discard]);
  useEffect(()=>{register(handle);return()=>register(null);},[register,handle]);
  useEffect(()=>{if(navigateAfterSave&&!dirty&&!saving&&!uncertain){const timer=setTimeout(()=>navigate(`/people/${navigateAfterSave}/contacts`,{replace:true}),0);return()=>clearTimeout(timer);}},[navigateAfterSave,dirty,saving,uncertain,navigate]);
  function update(next:(d:Draft)=>Draft){setDraft(d=>d?next(d):d);setPreview(null);setConfirmed(false);setStatus(null);}
  function editRow(key:string,values:Partial<ContactDraftRow>){update(d=>({...d,rows:d.rows.map(r=>r.key===key?{...r,...values}:r)}));}
  function editRelation(id:number,values:Partial<RelationDraft>){update(d=>({...d,relations:d.relations.map(r=>r.organization_id===id?{...r,...values}:r)}));}
  async function showPreview(relation:RelationDraft){if(!draft||previewBusy)return;setPreviewBusy(true);setError(null);const current=generation.current;try{const {deleted:_,...r}=relation;const payload={full_name:draft.full_name,contact_patch:{action:"EDIT",rows:draft.rows},relation:r};const result=person?await previewContact(tenantId,person,payload):await previewNewContact(tenantId,relation.organization_id,payload);if(current===generation.current)setPreview(result);}catch(error){if(current===generation.current)setError(errorMessage(error));}finally{if(current===generation.current)setPreviewBusy(false);}}
  async function readCurrent(){
    if(!person||busy.current||!window.confirm("Forkast utkastet og hent gjeldende lagrede kontaktdata?"))return;
    const current=generation.current;busy.current=true;setSaving(true);
    try{const fresh=await getContactProfile(tenantId,person);if(current!==generation.current)return;apply(fresh);pendingOperation.current=null;setError(null);}
    catch{if(current===generation.current)setError("Gjeldende status kunne ikke hentes. Utkastet er beholdt.");}
    finally{if(current===generation.current){busy.current=false;setSaving(false);}}
  }
  async function checkOutcome(){
    const pending=pendingOperation.current;if(!pending||busy.current)return;
    const current=generation.current;busy.current=true;setSaving(true);
    try{let savedPerson=pending.person;
      if(savedPerson){const receipt=await readBackContact(tenantId,savedPerson,pending.before_revision,pending.operation_id);if(!receipt.committed||!receipt.current)throw new Error("unknown");}
      else{const receipt=await readBackContactCreation(tenantId,pending.operation_id);if(!receipt.committed||!receipt.current||!receipt.person_id)throw new Error("unknown");savedPerson=receipt.person_id;}
      const fresh=await getContactProfile(tenantId,savedPerson);if(current!==generation.current)return;
      apply(fresh);pendingOperation.current=null;setError(null);setStatus("Lagringen er bekreftet.");if(!person)setNavigateAfterSave(savedPerson);
    }catch{if(current===generation.current)setError("Lagringen er fortsatt uavklart eller nyere endringer finnes. Utkastet er beholdt; ingen ny skriving er sendt.");}
    finally{if(current===generation.current){busy.current=false;setSaving(false);}}
  }
  return <section className="contact-profile-page">
    <Link className="ghost-button" to={actor?`/organizations/${actor}`:person?`/people/${person}`:"/people"}>Tilbake til profilen</Link>
    <h1>{person?"Person og kontakter":actor?"Ny kontaktperson":"Ny person"}</h1>
    <p>Kontaktkanalene brukes internt. Offentlig visning velges separat hos hver aktør.</p>
    {error?<p role="alert" className="banner error">{error}</p>:null}{status?<p role="status">{status}</p>:null}
    {!draft?<p role="status">Henter kontaktgrunnlag…</p>:<form onSubmit={e=>{e.preventDefault();void save();}}>
      <Field label="Navn"><input required value={draft.full_name} disabled={disabled} onChange={e=>update(d=>({...d,full_name:e.target.value}))}/></Field>
      <fieldset disabled={disabled}><legend>Interne kontaktkanaler</legend>
        {(["EMAIL","PHONE"] as const).map(type=><section key={type} aria-label={type==="EMAIL"?"E-postadresser":"Telefonnumre"}>
          <h2>{type==="EMAIL"?"E-post":"Telefon"}</h2>
          {draft.rows.filter(r=>r.type===type).map((row,i)=><div className="contact-edit-row" key={row.key}>
            {row.action==="DELETE"?<><p>{row.value} · fjernes ved lagring</p><button type="button" className="ghost-button" onClick={()=>editRow(row.key,{action:"SET"})}>Angre fjerning</button></>:<>
              <Field label={`${type==="EMAIL"?"E-post":"Telefon"} ${i+1}`}><input type={type==="EMAIL"?"email":"tel"} required value={row.value} onChange={e=>editRow(row.key,{value:e.target.value})}/></Field>
              {type==="PHONE"?<PhoneRegionSelect value={row.region??""} ariaLabel={`Land/region telefon ${i+1}`} onChange={region=>editRow(row.key,{region:region||null})}/>:null}
              <label><input type="radio" name={`primary-${type}`} checked={row.is_primary} onChange={()=>update(d=>({...d,rows:d.rows.map(r=>r.type===type?{...r,is_primary:r.key===row.key}:r)}))}/>Primær intern</label>
              <span className="meta">{draft.relations.some(r=>!r.deleted&&r.status==="ACTIVE"&&r.publish_person&&r.public_contact_keys.includes(row.key)&&actors.some(a=>a.id===r.organization_id&&a.is_published))?"Valgt for offentlig visning":"Kun intern"}</span>
              <button type="button" className="ghost-button" onClick={()=>update(d=>({...d,rows:row.id?d.rows.map(r=>r.key===row.key?{...r,action:"DELETE",is_primary:false}:r):d.rows.filter(r=>r.key!==row.key),relations:d.relations.map(r=>({...r,public_contact_keys:r.public_contact_keys.filter(k=>k!==row.key)}))}))}>Fjern kanal</button>
            </>}
          </div>)}
          <label><input type="radio" name={`primary-${type}`} checked={!draft.rows.some(r=>r.type===type&&r.action!=="DELETE"&&r.is_primary)} onChange={()=>update(d=>({...d,rows:d.rows.map(r=>r.type===type?{...r,is_primary:false}:r)}))}/>Ingen primær {type==="EMAIL"?"e-post":"telefon"}</label>
          <button type="button" className="ghost-button" onClick={()=>update(d=>({...d,rows:[...d.rows,{key:crypto.randomUUID(),id:null,type,value:"",region:null,is_primary:!d.rows.some(r=>r.type===type&&r.action!=="DELETE"),action:"SET"}]}))}>Legg til {type==="EMAIL"?"e-post":"telefon"}</button>
        </section>)}
      </fieldset>
      <fieldset disabled={disabled}><legend>Rolle og offentlig kontakt hos aktører</legend>
        {draft.relations.map(relation=><section className="contact-relation" key={relation.organization_id}>
          <h2>{actors.find(a=>a.id===relation.organization_id)?.name??"Aktør"}</h2>
          {relation.deleted?<><p>Koblingen fjernes ved lagring.</p><button type="button" className="ghost-button" onClick={()=>editRelation(relation.organization_id,{deleted:false})}>Angre fjerning av kobling</button></>:<>
            <div className="contact-relation-fields"><Field label="Rolle hos aktøren"><input value={relation.role} onChange={e=>editRelation(relation.organization_id,{role:e.target.value})}/></Field><Field label="Tittel hos aktøren"><input value={relation.title} onChange={e=>editRelation(relation.organization_id,{title:e.target.value})}/></Field></div>
            <label><input type="checkbox" checked={relation.status==="ACTIVE"} onChange={e=>editRelation(relation.organization_id,{status:e.target.checked?"ACTIVE":"INACTIVE"})}/>Aktiv kobling</label>
            <label><input type="checkbox" checked={relation.publish_person} onChange={e=>editRelation(relation.organization_id,{publish_person:e.target.checked})}/>Vis personen offentlig hos denne aktøren</label>
            <p>Velg kanaler for denne aktørsiden. Primær intern kontakt påvirker ikke valget.</p>
            {draft.rows.filter(r=>r.action!=="DELETE").map(row=><label className="contact-public-choice" key={row.key}><input type="checkbox" checked={relation.public_contact_keys.includes(row.key)} onChange={e=>editRelation(relation.organization_id,{public_contact_keys:e.target.checked?[...relation.public_contact_keys,row.key]:relation.public_contact_keys.filter(k=>k!==row.key)})}/>{row.value||"Ny kontaktkanal"}</label>)}
            {(!relation.publish_person||relation.status!=="ACTIVE")?<p className="meta">Personen vises ikke offentlig med disse innstillingene.</p>:null}
            <button type="button" className="ghost-button" onClick={()=>void showPreview(relation)}>Forhåndsvis denne kontaktpersonen</button>
            <button type="button" className="ghost-button" onClick={()=>profile?.relations.some(r=>r.organization_id===relation.organization_id)?editRelation(relation.organization_id,{deleted:true}):update(d=>({...d,relations:d.relations.filter(r=>r.organization_id!==relation.organization_id)}))}>Fjern aktørkobling</button>
          </>}
        </section>)}
        {person||actor?<><Field label="Koble personen til en annen aktør"><select value={chosenActor} onChange={e=>setChosenActor(e.target.value)}><option value="">Velg aktør</option>{actors.filter(a=>!draft.relations.some(r=>r.organization_id===a.id)).map(a=><option value={a.id} key={a.id}>{a.name}</option>)}</select></Field><button type="button" className="ghost-button" disabled={!chosenActor} onClick={()=>{update(d=>({...d,relations:[...d.relations,relationDraft(Number(chosenActor))]}));setChosenActor("");}}>Legg til aktørkobling</button></>:<p>Du kan velge aktør og tittel etter at personen er opprettet.</p>}
      </fieldset>
      {preview?<aside className="contact-preview" aria-label="Offentlig kontaktforhåndsvisning"><h2>Offentlig forhåndsvisning · utkast</h2>{!preview.actor_published?<p>Aktøren er ikke publisert.</p>:preview.people.length===0?<p>Kontaktpersonen vises ikke offentlig.</p>:preview.people.map((p,i)=><article key={i}><strong>{p.full_name}</strong>{p.title?<p>{p.title}</p>:null}{p.role?<p>{p.role}</p>:null}{p.public_contacts.map((c,j)=><p key={j}>{c.value}</p>)}{p.public_contacts.length===0?<p>Ingen offentlige kontaktkanaler.</p>:null}</article>)}</aside>:null}
      {publicEffect&&dirty?<label><input type="checkbox" checked={confirmed} disabled={disabled} onChange={e=>setConfirmed(e.target.checked)}/>Jeg bekrefter at endringen kan påvirke kontaktpersonen på offentlige aktørsider.</label>:null}
      <div className="profile-form-actions contact-save-actions"><span role="status">{saving?"Lagrer…":uncertain?"Utfallet må avklares":dirty?"Ulagrede endringer":"Alt er lagret"}</span><button className="primary-button" disabled={disabled||!dirty}>Lagre person og kontakter</button><button type="button" className="ghost-button" disabled={saving||uncertain||!dirty} onClick={discard}>Forkast endringer</button></div>
      {uncertain&&pendingOperation.current?<button type="button" className="ghost-button" disabled={saving} onClick={()=>void checkOutcome()}>Kontroller lagringsutfall</button>:null}
      {error&&person?<button type="button" className="ghost-button" disabled={saving} onClick={()=>void readCurrent()}>Last inn gjeldende status</button>:null}
    </form>}
  </section>;
}
