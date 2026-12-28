import {createContactPerson, saveContactProfile, saveManagedProfile, readBackContact,
  readBackManagedProfile, readBackContactCreation, type ContactPayload, type ContactProfile,
  type ManagedProfile, type ManagedValues, type PersonPatch, type PlaceRecord} from "../api";
import {makeDraft,type PersonDraft} from "../components/PersonFields";
import type {EditorialTagForm} from "../editorialTagForms";

export type PersonState={contacts:ContactProfile;profile:ManagedProfile};
const same=(a:unknown,b:unknown)=>JSON.stringify(a)===JSON.stringify(b);

export function personChange(state:PersonState,draft:PersonDraft,values:ManagedValues,note:string,removeNote:boolean,
                             tags:EditorialTagForm|null,person:number|null,actor:number|null,place?:PlaceRecord) {
  const {profile,contacts}=state;
  const old=makeDraft(contacts);
  const changed=Object.fromEntries(Object.entries(values).filter(([k,v])=>!same(profile.core[k],v)));
  const fields:PersonPatch={values:changed,revision:person?profile.revision:null,
    note_patch:removeNote?{action:"delete"}:note!==(profile.note.value??"")?{action:"set",value:note}:null,
    tag_patch:tags?.dirty&&tags.profilePatch?tags.profilePatch:null};
  const extra=Boolean(Object.keys(changed).length||fields.note_patch||fields.tag_patch);
  const channels=!same(old.rows,draft.rows);
  const name=contacts.full_name!==draft.full_name;
  const edges=draft.relations.filter((r,i)=>!same(r,old.relations[i]));
  const touched=new Set(edges.filter(r=>old.relations.find(t=>t.organization_id===r.organization_id)?.title!==r.title)
    .map(r=>r.organization_id));
  if(name||channels)contacts.relations.filter(r=>r.publish_person&&r.status==="ACTIVE").forEach(r=>touched.add(r.organization_id));
  if(actor)touched.add(actor);
  const affected=contacts.actors.filter(a=>touched.has(a.id)&&a.is_published)
    .map(({id,name})=>({id,name})).sort((a,b)=>a.id-b.id);
  const contactChange=name||channels||edges.length>0;
  const dirty=Boolean(extra||contactChange||place);
  const rows=draft.rows.map((row,i)=>row.action==="KEEP"&&!same(old.rows[i],row)?{...row,action:"SET" as const}:row);
  const details=affected.map(a=>{
    const edge=contacts.relations.find(r=>r.organization_id===a.id);
    const next=draft.relations.find(r=>r.organization_id===a.id);
    const before:string[]=[],after:string[]=[];
    if(edge?.publish_person&&edge.status==="ACTIVE"){
      before.push(old.full_name,edge.title||"");
      after.push(draft.full_name,next?.title||"");
      for(const c of old.rows.filter(c=>c.id&&edge.public_contact_ids.includes(c.id))){
        before.push(c.value);
        const current=rows.find(r=>r.id===c.id&&r.action!=="DELETE");
        if(current)after.push(current.value);
      }
    }
    return {actor:a.name,before:before.filter(Boolean).join(" · "),after:after.filter(Boolean).join(" · ")};
  });
  function operation(tenant:number) {
    const operation_id=crypto.randomUUID();
    const combined=!person||contactChange;
    async function write(){
      if(person&&!combined){
        await saveManagedProfile(tenant,"person",person,{...fields,revision:profile.revision,operation_id,confirmed_public:false});
        return person;
      }
      const payload:ContactPayload={
        operation_id,revision:contacts.revision,full_name:draft.full_name,
        confirmed_public:affected.length>0,expected_public:affected,
        contact_patch:channels||!person?{action:"EDIT",rows}:{action:"KEEP"},
        relation_patch:actor?[{action:"SET",organization_id:actor,status:"ACTIVE",title:draft.relations[0]?.title??null,
          role:null,publish_person:false,public_contact_keys:[]}]:
          edges.map(r=>({...r,action:"PERSON" as const,preferred_email_keys:r.preferred_email_keys.filter(k=>
            rows.some(row=>row.key===k&&row.action!=="DELETE"))})),
        ...(extra?{profile_patch:fields}:{}),
      };
      if(person){await saveContactProfile(tenant,person,payload);return person;}
      const {revision:_,...creation}=payload;
      if(place)creation.place={id:place.id,revision_token:place.revision_token??""};
      return (await createContactPerson(tenant,actor,creation)).person_id;
    }
    async function check(){
      if(!person){
        const receipt=await readBackContactCreation(tenant,operation_id);
        return receipt.committed&&receipt.current?receipt.person_id:null;
      }
      const receipt=combined?await readBackContact(tenant,person,contacts.revision,operation_id):
        await readBackManagedProfile(tenant,"person",person,profile.revision,operation_id);
      return receipt.committed&&receipt.current?person:null;
    }
    return {write,check};
  }
  return {dirty,details,operation};
}
