import {useSearchExpiry} from "./useSearchExpiry";
import {ImportSearchWindow,offerScope,type FieldOffers} from "./ImportSearchWindow";
import {ResearchChoice,ResearchAlternative,ResearchLink,ResearchSources,researchSelection,releaseLate,refreshDecisions,type ResearchDecisions,type ResearchSelection} from "./ImportResearch";
import {formatTagInput,parseTagInput} from "../tagInput";
import {PublicSwitch} from "./PublicSwitch";
import {ImportProfilePlaces,ImportPlaceVisibility} from "./ImportProfilePlaces";
import {ImportBrregOffer} from "./ImportBrregOffer";
import {importCategorySlug} from "../editorTaxonomy";
import {ImportSiteSearch} from "./ImportSiteSearch";
import {ImportSourceField} from "./ImportOfficialSite";
import {ImportCountry} from "./ImportCountry";
import {useCallback, useEffect, useLayoutEffect, useRef, useState} from "react";
import type {ManagedForm} from "../pages/ManagedProfilesPage";
import {
  ApiError, getImportReviewDetail, getImportReviewQueue, readBackImportReview, saveImportReview,
  importImagePreview,
  type ImportReviewCommand, type ImportReviewDetail, type ImportReviewFilter,
  type ImportReviewProblem, type ImportReviewQueue, type ImportReviewReceipt, type ImportReviewWrite, type ImportV2Context,
} from "../api";
import {ImportTip} from "./ImportTip";
import {Field} from "./Field";
import {EditorIcon} from "./EditorIcon";
import {useImportImageReceipt} from "./useImportImageReceipt";
import {ImportPrivateImagePanel} from "./ImportPrivateImagePanel";
import {ReviewContactChoices, ReviewPlaceChoice} from "./ImportReviewChoices";
import "./ImportReviewWorkspace.css";

const filters: [ImportReviewFilter, string][] = [
  ["ALL", "Alle"], ["NEEDS_CHOICE", "Trenger valg"], ["NOT_REVIEWED", "Ikke gjennomgått"], ["REVIEWED", "Gjennomgått"],
];
const states = {OPEN: "Ikke gjennomgått", APPROVED: "Godkjent", UNRESOLVED: "Uavklart", SKIPPED: "Hoppet over", STALE: "Må vurderes på nytt"};
const kinds: Record<string, string> = {actor: "Aktør", person: "Person", link: "Kobling", place: "Sted"};
const socialLabels = {facebook_url:"Facebook", instagram_url:"Instagram", youtube_url:"YouTube",
  linkedin_url:"LinkedIn", tiktok_url:"TikTok"};
const socialFields=Object.keys(socialLabels);
const attributedEdits=new Set(["email","phone","description","category","subcategory",...socialFields]);
const fields: Record<string, string> = {
  ...socialLabels,
  name: "Navn", full_name: "Navn", org_number: "Organisasjonsnummer", email: "Offisiell e-post",
  phone: "Telefon", phone_country: "Land for telefonnummeret", website: "Nettside", description: "Beskrivelse",
  category: "Hovedkategori", subcategory: "Underkategori", editorial_tags: "Redaksjonelle tags",
  internal_tags: "Interne tags", is_published: "Offentlig aktør", publish_person: "Offentlig personvisning",
  role: "Rolle", title: "Tittel", status: "Status", is_primary: "Primærsted", is_public: "Offentlig sted",
  original_place_value: "Sted fra kilden", country_code: "Land", region: "Region", municipality: "Kommune", locality: "Sted",
  tenant_note: "Internt notat", publish_phone: "Offentlig telefon",
};
const sectionNames: Record<string, string> = {
  identity: "Identitet og matching", core: "Kjerneopplysninger", contacts: "Kontaktopplysninger",
  relationships: "Aktør- og personkobling", places: "Sted", office: "Musikkontor",
  classification: "Kategorier og tags", image: "Aktørbilde", visibility: "Offentlig synlighet", sources: "Sosiale lenker",
};
const sectionFields: Record<string, string[]> = {
  identity: ["full_name", "org_number"], core: ["name", "email", "website", "phone", "phone_country", "description"],
  relationships: ["title", "status"], places: ["original_place_value", "country_code", "region", "municipality", "locality", "is_primary"],
  classification: ["category", "subcategory", "editorial_tags", "internal_tags", "tenant_note"],
  visibility: ["is_published", "publish_phone", "publish_person", "is_public"], sources: socialFields,
};
const editableFields: Record<string, string[]> = {
  actor: ["name","org_number","email","phone","phone_country","description","category","subcategory","editorial_tags","internal_tags","tenant_note","is_published","publish_phone","website",...socialFields],
  person: ["full_name","website",...socialFields,"category","subcategory","editorial_tags","internal_tags","tenant_note"],
  link: ["title","status","publish_person"],
  place: ["is_primary","is_public"],
};
const sectionOrder: Record<string, string[]> = {
  actor: ["identity", "core", "sources", "places", "office", "classification", "image", "visibility"],
  person: ["identity", "contacts", "core", "sources", "places", "office", "classification"],
  link: ["relationships", "visibility"], place: ["places", "visibility"],
};
const sectionIcons: Record<string, "actors" | "people" | "import" | "map" | "admin"> = {
  identity:"actors",core:"actors",contacts:"people",relationships:"people",places:"map",
  office:"actors",classification:"admin",image:"import",visibility:"people",sources:"import",
};
const problemNames: Record<string, string> = {
  PLACE_DUPLICATE:"Stedet er allerede valgt. Endre eller fjern duplikatet.",
  PLACE_IDENTITY_CHANGED:"Profilvalget er endret. Bekreft sted på nytt.",
  PLACE_CHANGED:"Stedet er endret. Velg riktig treff på nytt.",
  INVALID_CATEGORY:"Avklar kategori",LINK_FIELD_REQUIRED_ROLE:"Velg rolle",LINK_FIELD_REQUIRED_STATUS:"Velg status",
  CRM_FIELD_CONFLICT:"Avklar forskjell",CONTACT_VALUE_CONFLICT:"Avklar kontakt", PLACE_PRIMARY_CONFLICT:"Velg primærsted",
  SAME_SOURCE_NAME: "Samme navn i filen · velg profil",
  SHARED_SOURCE_CHANNEL:"Delt kontakt i filen · avklar hvem personen er",
  POSSIBLE_SOURCE_DUPLICATE: "Mulig dublett · rett filen eller utelat raden",
  IDENTITY_REQUIRES_CHOICE: "Kontroller treff", STALE_MATCH_CONTEXT: "Kontroller endret treff",
  ORGANIZATION_NUMBER_MISMATCH: "Avklar organisasjonsnummer", INVALID_ORGANIZATION_NUMBER: "Kontroller organisasjonsnummer",
  PHONE_COUNTRY_REQUIRED: "Velg telefonland", INVALID_PHONE: "Kontroller telefonnummer", PLACE_REQUIRES_CHOICE: "Avklar sted",
  DEPENDENCY_REQUIRED: "Avklar tilknyttet kandidat", DEPENDENCY_CHANGED: "Kontroller endret tilknytning",
  DEPENDENCY_EXCLUDED: "Tilknyttet kandidat er utelatt", INVALID_REFERENCE: "Kontroller referansen til en annen kandidat",
  INVALID_BOOLEAN: "Velg Ja eller Nei", NAME_REQUIRES_REVIEW: "Kontroller navn", CONFLICTING_SOURCE_VALUES: "Velg riktig verdi",
  SOURCE_CONFLICT: "Kildene ga motstridende forslag", SOURCE_LOOKUP_FAILED: "Kildeoppslaget feilet",
  SOURCE_INVALID_RESPONSE: "Kilden svarte med uventede data", SOURCE_UNAVAILABLE: "Kilden var utilgjengelig",
  CONTACT_CONTEXT_CHANGED: "Kontakten er endret i CRM", CONTACT_CHANNEL_UNAVAILABLE: "Velg en tilgjengelig kontaktkanal",
  CONTACT_CHANNEL_CHANGED: "Kontroller endret kontaktvalg",
  CONTACT_CHANNEL_CONFLICT: "Kilden har motstridende valg for offentlig visning. Avklar kanalen.",
  CONTACT_PRIMARY_CONFLICT: "Velg én primærkontakt per kontakttype",
  CRM_FIELD_CONTEXT_CHANGED: "Feltet er endret i CRM", CRM_PROFILE_CONTEXT_CHANGED: "Kontroller endret CRM-profil",
  TAG_CLEAR_REQUIRES_CONFIRMATION:"Bekreft fjerning av alle merkene eller behold eksisterende",
  INVALID_FIELD_VALUE: "Kontroller feltverdien", INVALID_CONTACT_VALUE: "Kontroller kontaktopplysningen",
  PERSON_PLACE_PUBLIC_REQUIRES_RELATION: "Bekreft at personstedet forblir privat",
};
const sourceOutcomes: Record<string,string> = {
  DISABLED:"Kilden er ikke aktivert", UNAVAILABLE:"Tilgang til kilden mangler", NOT_FOUND:"Ingen treff",
  NO_RESULT:"Ingen relevante opplysninger", PROVIDER_ERROR:"Oppslaget feilet", INVALID_RESPONSE:"Svaret kunne ikke leses",
  CONFLICT:"Motstridende kildeopplysninger",
};
const signalNames: Record<string, string> = {
  NAME_VARIANT:"Lignende navn", CRM_SEARCH:"Funnet i CRM", NAME: "Navn", ORGANIZATION_NUMBER: "Organisasjonsnummer", PLACE_CONTEXT: "Sted",
  WEBSITE_DOMAIN: "Nettstedsdomene", EMAIL: "E-post", PHONE: "Telefon", ACTOR_RELATION: "Aktørkobling",
};
const display = (value: unknown): string => typeof value === "boolean" ? value ? "Ja" : "Nei"
  : Array.isArray(value) ? value.map(display).join(", ") : typeof value === "string" || typeof value === "number" ? String(value) : "";
const problemText = (problem: ImportReviewProblem) => problem.field === "website" ? "Velg riktig nettside"
  : problemNames[problem.code] ?? (problem.field ? `Avklar ${fields[problem.field] ?? "feltet"}` : "Kontroller kandidatgrunnlaget");
const candidateName = (detail: ImportReviewDetail) => {
  const nameField = detail.candidate.type === "actor" ? "name" : detail.candidate.type === "person" ? "full_name" : "original_place_value";
  return display(selectedValue(detail, nameField)) || (detail.label!==detail.candidate.source_id?detail.label:"")
    || "Navn mangler · rad "+((detail.candidate.refs[0] as {row?:number})?.row??"–");
};
function plannedAction(detail: ImportReviewDetail) {
  if (detail.review.status === "SKIPPED") return "Utelatt fra senere fullføring";
  if (detail.candidate.type === "link") return detail.crm_link ? "Bruk eksisterende aktør–person-kobling" : "Planlagt ny aktør–person-kobling";
  if (detail.candidate.type === "place") return detail.review.decisions.place?.mode === "SELECT" ? "Knytt til valgt sted"
    : detail.review.decisions.place?.mode === "OMIT" ? "Utelat stedsopplysningen" : "Avklar hvilket sted som skal brukes";
  const kind = detail.candidate.type === "actor" ? "aktør" : "person";
  const identity = detail.review.decisions.identity?.mode;
  return identity === "CREATE" ? `Opprett ny ${kind}` : identity === "EXISTING" ? `Bruk eksisterende ${kind}`
    : detail.proposed_identity === "CREATE" ? `Ny ${kind} foreslås` : `Avklar hvilken ${kind} dette er`;
}
function selectedValue(detail: ImportReviewDetail, field: string) {
  const choice = detail.review.decisions.fields?.[field];
  if (choice?.mode === "VALUE") return choice.value;
  if (choice?.mode === "SOURCE_OPTION") return detail.candidate.conflicts[field]?.[choice.index ?? -1];
  if (choice?.mode === "KEEP") return existingValue(detail,field);
  const source = detail.candidate.fields[field];
  return source === undefined || source === "" ? existingValue(detail,field) : source;
}
function existingValue(detail: ImportReviewDetail, field: string) {
  if (detail.candidate.type === "link") return detail.crm_link?.[field];
  const target = detail.review.decisions.identity?.target_id;
  return detail.matches.find(match => match.id === target)?.profile?.[field];
}
function sharedEdit(detail:ImportReviewDetail){
  if(detail.review.decisions.identity?.mode!=="EXISTING")return false;
  const local=new Set(["internal_tags","tenant_note","phone_country"]);
  return Object.keys(detail.crm_field_stamps).some(key=>!local.has(key)&&
    detail.review.decisions.fields?.[key]?.mode!=="KEEP"&&
    display(selectedValue(detail,key))!==display(existingValue(detail,key)));
}
function Classification({detail, context}:{detail:ImportReviewDetail;context:ImportV2Context}){
  const styles={category:"category",subcategory:"subcategory",editorial_tags:"tag",internal_tags:"internal-tag"};
  return <div className="import-review-tags">{Object.entries(styles).flatMap(([field,style])=>{
    const value=selectedValue(detail,field);
    const values=Array.isArray(value)?value:display(value).split(";");
    return values.map((entry,index)=>String(entry).trim()&&<span key={field+index} className={"mini-pill "+style}
      title={fields[field]}><span className="sr-only">{fields[field]} </span>
      {field==="category"?context.contract?.categories[String(entry)]??entry:entry}</span>);
  })}</div>;
}
const matchTitle = {CONFIRMED:"Valgt i CRM",POSSIBLE:"Mulig CRM-treff",MULTIPLE:"Flere mulige CRM-treff",NONE:"Ingen synlig CRM-match",STALE:"Treff må kontrolleres på nytt"};
function profileStatus(detail:ImportReviewDetail){
  const kind=detail.candidate.type==="actor"?"aktør":"person";
  const state=detail.match_status;
  if(state==="STALE"||detail.matches_truncated)
    return "Treff må kontrolleres på nytt. Kontroller identitet og kildeopplysninger.";
  if(state==="CONFIRMED")return "Bruker eksisterende "+kind+" i CRM";
  if(state==="MULTIPLE")return "Velg riktig "+kind;
  if(state==="POSSIBLE")return "Kan være samme "+kind;
  if(state==="NONE"&&detail.review.decisions.identity?.mode==="CREATE")return "Ny "+kind+" valgt i utkastet";
  if(state==="NONE"&&detail.proposed_identity==="CREATE")return "Ingen eksisterende "+kind+" funnet i CRM. Foreslås opprettet ved fullføring.";
  return "Kontroller identitet og kildeopplysninger";
}

function ProfileMatches({detail,disabled,change}:{
  detail:ImportReviewDetail;disabled:boolean;change:(command:ImportReviewCommand)=>Promise<boolean>;
}) {
  const selection=detail.review.decisions.identity;
  const option=(match:ImportReviewDetail["matches"][number])=>
    <button type="button" key={match.id} className="ghost-button" disabled={disabled}
      aria-pressed={selection?.target_id===match.id}
      onClick={()=>void change({type:"IDENTITY",mode:"EXISTING",target_id:match.id,target_stamp:match.stamp})}>
      <strong>Bruk eksisterende {detail.candidate.type==="actor"?"aktør":"person"}</strong>
      <span>{match.label||"Kontroller treffet"}</span>
      {match.assigned!==undefined&&<span>{match.assigned?"På mitt kontor":"Kan knyttes til kontoret"}</span>}
      <small>{match.signals.map(signal=>signalNames[signal]).filter(Boolean).join(" · ")}</small>
      {match.conflicts.includes("ORGANIZATION_NUMBER_MISMATCH")&&<strong>Ulikt organisasjonsnummer</strong>}
      <small>{["org_number","website","municipality"].map(key=>display(match.profile?.[key])).filter(Boolean).join(" · ")}</small>
    </button>;
  return <>
    {detail.matches.map(option)}
    {detail.matches_truncated&&<p role="alert">Flere mulige treff. Kontroller opplysningene før du velger.</p>}
  </>;
}

function memberOf(root:ImportReviewDetail,ordinal:number) {
  return root.review.ordinal===ordinal?root:root.card?.contacts.flatMap(c=>[c.person,c.link]).find(d=>d.review.ordinal===ordinal);
}

function remaining(detail:ImportReviewDetail){
  return detail.review.problems.filter(p=>p.severity!=="ADVISORY"
    && !(p.code==="PLACE_REQUIRES_CHOICE"&&detail.related_places.some(row=>row.ordinal===p.dependency?.ordinal&&(row.offer||row.catalog_offer)))
    && !(p.code==="DEPENDENCY_REQUIRED"&&detail.candidate.type==="link"&&detail.link_preview&&!detail.link_preview.problem));
}

type SaveState = "ready" | "draft" | "saving" | "saved" | "failed" | "unknown" | "stale";
type Pending = {owner?:number;ordinal: number; request: ImportReviewWrite; advance: boolean; draftField?: string};
type FieldDraft = {ordinal: number; text: string; command: ImportReviewCommand};
// KEEP omits just this import field. It never deletes a shared CRM value.
// Required names, contact rows, category controls and tag clearing have separate rules.
const optionalText = new Set(["email","website","phone","description","org_number","tenant_note","title",...socialFields]);
type BufferedDraft = FieldDraft & {observed:number};
export type ImportReviewPosition = {
  query: string; filter: ImportReviewFilter; offset: number; ordinal: number | null;
  bookmark?:string; queueScroll: number; candidates: Record<number, {sections: string[]; scroll: number; field?: string}>;
};
export const emptyReviewPosition = (): ImportReviewPosition => ({
  query: "", filter: "ALL", offset: 0, ordinal: null, queueScroll: 0, candidates: {},
});

// The tab remembers only a validated filter and queue index. Never persist names,
// search terms, field values, choices or provider responses in browser storage.
export function resumeReviewPosition(tenant:number,user:number|null,job:number,revision:number,pending=false) {
  const result=emptyReviewPosition();
  if(pending)result.filter="NOT_REVIEWED";
  if(!user)return result;
  result.bookmark=["import-review",tenant,user,job,revision].join(":");
  try {
    const saved=JSON.parse(sessionStorage.getItem(result.bookmark)??"null");
    if(saved&&Number.isInteger(saved.ordinal)&&saved.ordinal>=0&&saved.ordinal<=20000
      && typeof saved.filter==="string" && (filters.some(([key])=>key===saved.filter)
      || /^GEO_(?:[1-9][0-9]{0,18}|MULTIPLE|OTHER|FOREIGN|UNKNOWN)$/.test(saved.filter))) {
      result.filter=saved.filter;
      result.ordinal=saved.ordinal;
    }
  } catch { /* Browser storage can be disabled. Review still works in memory. */ }
  return result;
}

export function ImportReviewWorkspace({searchVisit,tenantId, jobId, revision, office, jobName, position, context, register, onBack, onFinal, onRemap, editingPlan}: {
  tenantId: number; jobId: number; revision: number; office: string; jobName?: string; position: ImportReviewPosition;
  searchVisit?:{run?:number}; register: (form: ManagedForm | null) => void; onBack: () => void; onRemap?:()=>void; onFinal?:()=>void; editingPlan?:boolean; context:ImportV2Context;
}) {
  const [query, setQuery] = useState(position.query);
  const [filter, setFilter] = useState(position.filter);
  const [queue, setQueue] = useState<ImportReviewQueue | null>(null);
  const [loadingCandidate,setLoadingCandidate]=useState(false);
  const [active, setActive] = useState<ImportReviewDetail | null>(null);
  useEffect(()=>{
    if(!position.bookmark||!queue||!active||!queue.rows.some(row=>row.ordinal===active.review.ordinal))return;
    try {
      sessionStorage.setItem(position.bookmark,JSON.stringify({filter,ordinal:active.review.ordinal}));
    } catch { /* Optional per-tab navigation only. */ }
  },[active,queue,filter,position]);
  const confirmedPublicName = useState("");

  const [opened, setOpened] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [fieldError,setFieldError]=useState<{field:string;message:string;ordinal:number}>();
  const [saveState, setSaveState] = useState<SaveState>("ready");
  const [slow,setSlow]=useState(false);
  useEffect(()=>{
    if(saveState!=="saving"&&!loadingCandidate){setSlow(false);return;}
    const timer=window.setTimeout(()=>setSlow(true),5000);
    return ()=>clearTimeout(timer);
  },[saveState,loadingCandidate]);
  const [diagnostic,setDiagnostic]=useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const [drafts, setDrafts] = useState<Record<string, BufferedDraft>>({});
  const draftBuffer = useRef(drafts);
  const draft = Object.keys(drafts).length > 0;
  const updateDrafts = (next: Record<string, BufferedDraft>) => {
    draftBuffer.current = next;
    setDrafts(next);
  };
  const [dependencyOrigin, setDependencyOrigin] = useState<{ordinal:number;label:string} | null>(null);
  const [skipReason, setSkipReason] = useState<string | null>(null);
  const [profile, setProfile] = useState<ImportReviewDetail["matches"][number] | null>(null);
  const [imageEditing,setImageEditing]=useState({dirty:false,saving:false});
  const [imageEpoch,setImageEpoch]=useState(0);
  const [choiceEpoch,setChoiceEpoch]=useState(0);
  const [choiceEditing,setChoiceEditing]=useState<Record<string,{dirty:boolean;saving:boolean}>>({});
  const choiceDirty = Object.values(choiceEditing).some(item => item.dirty);
  const choiceSaving = Object.values(choiceEditing).some(item => item.saving);
  const rememberChoice = useCallback((key:string,dirty:boolean,isSaving:boolean) => setChoiceEditing(current => {
    if (current[key]?.dirty === dirty && current[key]?.saving === isSaving || !current[key] && !dirty && !isSaving) return current;
    const next = {...current};
    if (dirty || isSaving) next[key] = {dirty,saving:isSaving};
    else delete next[key];
    return next;
  }), []);
  const rememberImageEditing=useCallback((dirty:boolean,saving:boolean)=>setImageEditing(current=>
    current.dirty===dirty&&current.saving===saving?current:{dirty,saving}),[]);
  const shell = useRef<HTMLElement>(null);
  const queueList = useRef<HTMLDivElement>(null);
  const candidateBody = useRef<HTMLDivElement>(null);
  const requestSequence = useRef(0);
  const queueRequest = useRef(0);
  const restoringFocus = useRef<number|null>(null);
  const loadingOrdinal=useRef<number|null>(null);
  const saving = useRef(false);
  const activeOrdinal = active?.review.ordinal ?? null;
  const activeRef = useRef(active);
  activeRef.current = active;
  const candidateLocked = useRef(false);
  candidateLocked.current = Boolean(pending || imageEditing.dirty || imageEditing.saving || choiceDirty || choiceSaving || skipReason?.trim());
  const canLeaveCandidate = useCallback(() => !saving.current && !candidateLocked.current && !Object.keys(draftBuffer.current).length, []);
  const selection = active?.review.decisions.identity;
  const imageAllowed = active?.candidate.type === "actor" && Boolean(selection || active.proposed_identity);
  const organizationId = selection?.target_id ?? null;
  const receipt=useImportImageReceipt(tenantId,jobId,revision,imageAllowed?activeOrdinal:null,organizationId,
    active?.card?.image_revision??0,opened.includes("image"));
  const {key:imageKey,current:imageState,accept:acceptImage}=receipt;

  useLayoutEffect(() => {
    const node = shell.current;
    if (!node) return;
    const resize = () => node.style.setProperty("--review-height", `${Math.floor(Math.max(360,window.innerHeight - node.getBoundingClientRect().top - 20))}px`);
    resize();
    window.addEventListener("resize", resize);
    const observer = new ResizeObserver(resize);
    if (node.parentElement?.previousElementSibling) observer.observe(node.parentElement.previousElementSibling);
    return () => { window.removeEventListener("resize", resize); observer.disconnect(); };
  }, []);

  const remember = useCallback(() => {
    const ordinal = activeRef.current?.review.ordinal;
    if (ordinal !== undefined && candidateBody.current) {
      const focus = document.activeElement instanceof HTMLElement && candidateBody.current.contains(document.activeElement)
        ? document.activeElement.dataset.reviewField : undefined;
      position.candidates[ordinal] = {sections: opened, scroll: candidateBody.current.scrollTop,
        field: focus ?? position.candidates[ordinal]?.field};
    }
    if (queueList.current) position.queueScroll = queueList.current.scrollTop;
  }, [opened, position]);

  const [decisions,setDecisions]=useState<Record<string,ResearchDecisions>>({});
  const proposalKey=useCallback((row:ImportReviewDetail|null)=>JSON.stringify([
    tenantId,jobId,row?.analysis_id,row?.review.ordinal,row?.review.decisions.identity?.mode??row?.proposed_identity,
    row?.review.decisions.identity?.target_id,
  ]),[tenantId,jobId]);
  // Remember the version seen, never the temporary values of another card.
  const visited=useRef(new Map<string,{key:string;card:string;offer?:string}>());
  const updateActive=useCallback((next:ImportReviewDetail)=>{
    const previous=activeRef.current;
    const proposal=next.card?.research,key=proposalKey(next);
    const row=JSON.stringify([next.job_id,next.analysis_id,next.review.ordinal]);
    const seen=visited.current.get(row);
    if(next.card)visited.current.set(row,{key,card:next.card.stamp,offer:proposal?.stamp??seen?.offer});
    if(proposal){
      const same=previous?.analysis_id===next.analysis_id&&previous.review.ordinal===next.review.ordinal;
      const old=same&&proposalKey(previous)===key?previous.card?.research:undefined;
      const changed=seen&&(seen.key!==key||seen.card!==next.card?.stamp||seen.offer&&seen.offer!==proposal.stamp);
      setDecisions(current=>{
        const saved=current[key]??{};
        if(same)return {...current,[key]:refreshDecisions(old,proposal,saved)};
        if(changed){
          return {...current,[key]:refreshDecisions(undefined,proposal,saved)};
        }
        if(next.review.status==="UNRESOLVED"){
          // Defer also holds implicit defaults. Retain decisions on this version.
          return {...current,[key]:{...refreshDecisions(undefined,proposal,{}),...saved}};
        }
        if(!next.review.revision&&next.review.status==="OPEN"&&Object.values(saved).every(d=>d.late))
          return {...current,[key]:releaseLate(saved,proposal.stamp)};
        return current;
      });
    }
    activeRef.current=next;
    setActive(next);
  },[proposalKey]);
  const [progression,setProgression]=useState(0);
  const select = useCallback(async (ordinal: number, options: {manualMove?:boolean;rememberOld?: boolean;reload?:boolean;afterWrite?:boolean} = {}) => {
    if (!options.afterWrite && (options.reload ? saving.current : !canLeaveCandidate())) return;
    if(!options.reload&&(loadingOrdinal.current===ordinal||activeRef.current?.review.ordinal===ordinal))return;
    if (options.rememberOld !== false) remember();
    loadingOrdinal.current=ordinal;
    setLoadingCandidate(true);
    const sequence = ++requestSequence.current;
    try {
      const result = await getImportReviewDetail(tenantId, jobId, revision, ordinal);
      if (requestSequence.current !== sequence) return;
      if((options.manualMove||options.afterWrite)&&!document.hidden&&activeRef.current&&
          activeRef.current.review.ordinal!==ordinal)setProgression(n=>n+1);
      position.ordinal = ordinal;
      restoringFocus.current = ordinal;
      const directPlace = ["actor","person"].includes(result.candidate.type)
        && (result.related_places.some(row=>row.options?.length||row.catalog_options?.length) || !result.related_places.length&&result.place_available);
      setOpened(position.candidates[ordinal]?.sections ?? (result.matches.length&&!result.review.decisions.identity?["identity"]:directPlace?["places"]:[]));
      updateActive(result);
      setFieldError(undefined);
      setDiagnostic("");
      setError(Object.keys(draftBuffer.current).length?"Ny revisjon hentet. Kontroller teksten din før du lagrer den på nytt.":"");
      setSaveState(Object.keys(draftBuffer.current).length ? "failed" : "ready");
      setSkipReason(null);
      setProfile(null);
    } catch (err) {
      if (requestSequence.current === sequence) setError(err instanceof ApiError&&err.status===401?
        "Logg inn i Editor i en annen fane og åpne kortet på nytt.":"Kandidaten kunne ikke åpnes. Kontroller lagret analyse og tilgangen din.");
    } finally {
      if(requestSequence.current===sequence) {
        loadingOrdinal.current=null;
        setLoadingCandidate(false);
      }
    }
  }, [tenantId, jobId, revision, position, remember, canLeaveCandidate, updateActive]);

  const loadQueue = useCallback(async (options: {offset?: number; anchor?: number; locate?: number; direction?:"previous"|"next"; choose?: boolean; resetActive?: boolean; signal?: AbortSignal} = {}) => {
    const version=++queueRequest.current;
    try {
      const result = await getImportReviewQueue(tenantId, jobId, {
        revision, filter, q: query, offset: options.offset ?? position.offset, anchor: options.anchor, locate: options.locate, direction:options.direction,
      }, options.signal);
      if (options.signal?.aborted||version!==queueRequest.current) return;
      if(filter.startsWith("GEO_")&&!result.office_advice?.groups?.some(group=>group.filter===filter)){
        setFilter("ALL");
        return;
      }
      position.offset = result.offset;
      setQueue(result);
      if (options.resetActive && !result.anchor_in_filter && !result.rows.length && canLeaveCandidate()) {
        remember();
        activeRef.current = null;
        setActive(null);
        position.ordinal = null;
      }
      if (options.choose && (activeRef.current === null || options.resetActive && !result.anchor_in_filter) && result.rows.length) {
        await select(result.rows.find(row => row.ordinal === (result.focus ?? position.ordinal))?.ordinal ?? result.rows[0].ordinal, {rememberOld: false});
      }
      return result;
    } catch (err) {
      if (!options.signal?.aborted&&version===queueRequest.current) setError(err instanceof ApiError&&err.status===401?
        "Logg inn i Editor i en annen fane og hent køen på nytt.":"Kunne ikke hente gjennomgangskøen.");
    }
  }, [tenantId, jobId, revision, filter, query, position, select, remember, canLeaveCandidate]);
  const loadQueueRef = useRef(loadQueue);
  loadQueueRef.current = loadQueue;

  useEffect(() => {
    const controller = new AbortController();
    const sameContext = position.query === query && position.filter === filter;
    position.query = query;
    position.filter = filter;
    if (!sameContext) { queueRequest.current++; position.offset = 0; position.queueScroll = 0; setDependencyOrigin(null); }
    const timer = window.setTimeout(() => {
      const ordinal = activeRef.current?.review.ordinal ?? position.ordinal ?? undefined;
      void loadQueueRef.current({anchor: ordinal, locate: sameContext ? ordinal : undefined, choose: true, resetActive: !sameContext, signal: controller.signal});
    }, sameContext ? 0 : 200);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [query, filter, position]);

  useLayoutEffect(() => {
    if (activeOrdinal === null || !candidateBody.current) return;
    const view = position.candidates[activeOrdinal];
    candidateBody.current.scrollTop = view?.scroll ?? 0;
  }, [activeOrdinal, position]);

  useLayoutEffect(() => {
    if (activeOrdinal === null || restoringFocus.current !== activeOrdinal || loadingCandidate || saveState === "saving" || candidateLocked.current) return;
    const view = position.candidates[activeOrdinal];
    if (view?.field) {
      const target = Array.from(candidateBody.current?.querySelectorAll<HTMLElement>("[data-review-field]") ?? []).find(node => node.dataset.reviewField === view.field);
      target?.focus({preventScroll: true});
    }
    restoringFocus.current = null;
  }, [activeOrdinal,position,loadingCandidate,saveState,pending,choiceDirty,choiceSaving,imageEditing,skipReason]);

  useLayoutEffect(() => {
    if (!queueList.current || !queue) return;
    const container = queueList.current;
    container.scrollTop = position.queueScroll;
    const item = activeOrdinal === null ? null : container.querySelector<HTMLElement>(`[data-ordinal="${activeOrdinal}"]`);
    if (item) {
      const bounds = container.getBoundingClientRect();
      const row = item.getBoundingClientRect();
      if (row.top < bounds.top) container.scrollTop -= bounds.top - row.top;
      if (row.bottom > bounds.bottom) container.scrollTop += row.bottom - bounds.bottom;
    }
  }, [queue, activeOrdinal, position]);

  const research=active?.card?.research;
  const researchKey=proposalKey(active);
  const canOmit=(field:string)=>optionalText.has(field)||!!active?.card?.discovery;
  useSearchExpiry(research?Date.parse(research.expires_at):undefined,()=>{
    if(!research)return;
    setActive(row=>row?.card?.research===research?{...row,card:{...row.card,research:undefined}}:row);
    setError(previous=>previous||"Forslagene har utløpt. Lagrede valg er bevart.");
  });
  const selectProposals=(selectionState:ResearchDecisions)=>active&&active.candidate.type==="actor"&&research&&(selection||active.proposed_identity)
    &&Date.parse(research.expires_at)>Date.now()?
    researchSelection(research,fields,context,field=>selectedValue(active,field),
      field=>!drafts[field]&&(!active.review.decisions.fields?.[field]||
        (canOmit(field)&&active.review.decisions.fields[field].mode==="KEEP"))&&!active.candidate.conflicts[field]?.length
        &&!active.review.problems.some(p=>p.field===field&&p.severity!=="ADVISORY"&&!(field==="category"&&p.code==="INVALID_CATEGORY"))
        &&!display(selectedValue(active,field))&&!display(existingValue(active,field)),
      field=>active.review.decisions.fields?.[field]?.mode==="KEEP",selectionState,
      (field,index)=>{
        // Exclusion of an automatic proposal must also survive reopening.
        if(index<0&&!research.fields[field].confirm&&canOmit(field)&&active.review.decisions.fields?.[field]?.mode!=="KEEP"){
          stage(field,{text:"",command:{type:"FIELD",field,mode:"KEEP",index:null,
            expected_stamp:active.crm_field_stamps[field]}});
          return;
        }
        setDecisions(prev=>({...prev,[researchKey]:{...prev[researchKey],[field]:{stamp:research.stamp,index}}}));
      }):undefined;
  const currentChoices=decisions[researchKey]??{};
  const proposals=selectProposals(currentChoices);
  const released=research&&Object.values(currentChoices).some(d=>d.late)
    ?releaseLate(currentChoices,research.stamp):undefined;
  const ready=released?selectProposals(released):undefined;
  const lateKeys=ready?.included.filter(k=>currentChoices[k]?.late&&!proposals?.choices[k]?.included)??[];
  function fillLate(){
    if(!active||!research||!ready||activeRef.current!==active||saving.current||loadingOrdinal.current!==null||
      Object.keys(draftBuffer.current).length||Date.parse(research.expires_at)<=Date.now())return;
    setDecisions(current=>{
      if(current[researchKey]!==currentChoices)return current;
      const next={...currentChoices};
      for(const key of lateKeys)next[key]={stamp:research.stamp,index:0};
      return {...current,[researchKey]:next};
    });
  }
  const required = active ? remaining(active).filter(p=>!(p.code==="INVALID_CATEGORY"&&proposals?.validParent)) : [];
  const openChoices=required.length+(active?.card?.contacts.reduce((count,pair)=>
    count+remaining(pair.person).length+remaining(pair.link).length,0)??0);
  function openActorVisibility(){
    setOpened(list=>list.includes("visibility")?list:[...list,"visibility"]);
    requestAnimationFrame(()=>{
      if(activeRef.current?.review.ordinal!==activeOrdinal)return;
      const section=candidateBody.current?.querySelector<HTMLElement>('[data-section="visibility"]');
      const control=section?.querySelector<HTMLInputElement>('input[role="switch"]:not(:disabled)');
      (control??section)?.focus({preventScroll:true});
      section?.scrollIntoView?.({block:"center"});
    });
  }
  const focusProblem = (problem: ImportReviewProblem) => {
    setOpened(list => list.includes(problem.section) ? list : [...list, problem.section]);
    requestAnimationFrame(() => {
      const section = candidateBody.current?.querySelector<HTMLElement>(`[data-section="${problem.section}"]`);
      const contact = problem.contact_source_id && Array.from(section?.querySelectorAll<HTMLElement>("[data-contact-source]") ?? [])
        .find(node=>node.dataset.contactSource===problem.contact_source_id);
      const controls = Array.from((contact || section)?.querySelectorAll<HTMLElement>("input,select,button,[data-review-field]") ?? []);
      const target = controls.find(control => control.dataset.reviewField === problem.field)
        ?? controls.find(control=>control.dataset.reviewField===(problem.dependency?`dependency:${problem.dependency.ordinal}`:problem.section))
        ?? controls.find(control=>control.closest(".import-review-fields")) ?? controls[0] ?? section;
      target?.focus();
    });
  };

  async function move(direction: "previous" | "next") {
    if (saving.current || loadingOrdinal.current!==null || pending || draft || choiceDirty || choiceSaving || imageEditing.dirty || imageEditing.saving || dependencyOrigin !== null || activeOrdinal === null) return;
    const page = await loadQueue({anchor:activeOrdinal,direction});
    const destination = page?.focus;
    if (destination === null || destination === undefined || activeRef.current?.review.ordinal !== activeOrdinal
        || !canLeaveCandidate()) return;
    remember();
    await select(destination, {rememberOld: false,manualMove:true});
  }
  const moveRef = useRef(move);
  moveRef.current = move;
  useEffect(() => {
    const keydown = (event: KeyboardEvent) => {
      if (!shell.current || shell.current.closest("[hidden]")) return;
      if (event.defaultPrevented || event.shiftKey || !event.altKey || event.ctrlKey || event.metaKey || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
      const target = event.target;
      if (target instanceof HTMLElement && (target.isContentEditable || target.closest("input,textarea,select,[contenteditable=true],dialog"))) return;
      event.preventDefault();
      void moveRef.current(event.key === "ArrowRight" ? "next" : "previous");
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, []);

  async function confirmed(receipt: ImportReviewReceipt, operation: Pending) {
    const committedMember=operation.ordinal;
    const written=receipt.committed_revision;
    if(operation.owner!==undefined){
      if(receipt.committed_revision!==receipt.review.revision||receipt.review.ordinal!==operation.ordinal){
        setPending(null);setSaveState("stale");setError("Tilknytningen er endret. Hent kortet på nytt.");return false;
      }
      // The write succeeded. A failed refresh is not a rejected write.
      const updated=await getImportReviewDetail(tenantId,jobId,revision,operation.owner)
        .catch(()=>{throw new Error("RECEIPT_REFRESH_REQUIRED");});
      const member=memberOf(updated,operation.ordinal);
      if(!member||member.review.revision!==receipt.committed_revision){
        setPending(null);setSaveState("stale");setError("Kortet er endret. Hent siste revisjon.");return false;
      }
      receipt={...updated,committed_revision:updated.review.revision};
      operation={...operation,ordinal:operation.owner};
    }
    const previous = activeRef.current?.review;
    if(previous?.ordinal!==operation.ordinal || receipt.review.ordinal!==operation.ordinal ||
       receipt.analysis_revision!==revision || receipt.review.revision<previous.revision) {
      setPending(null);
      setSaveState("stale");
      setError("Visningen er endret. Hent siste revisjon for å kontrollere valget.");
      return false;
    }
    setError("");
    setDiagnostic("");
    setFieldError(undefined);
    const before=activeRef.current?.card?.research;
    updateActive(receipt);
    setPending(null);
    if(operation.draftField){
      const next={...draftBuffer.current};
      if(next[operation.draftField]?.command===operation.request.command)delete next[operation.draftField];
      // Only our acknowledged write can rebase edits made on the same
      // member. A sibling revision returned by the refresh belongs to
      // somebody else, even if it came back in our own HTTP response.
      for(const [key,entry] of Object.entries(next)){
        if(written!==null&&entry.ordinal===committedMember&&entry.observed===operation.request.expected_revision)
          next[key]={...entry,observed:written};
        const edited=entry.command.research_edit;
        if(edited&&entry.ordinal===receipt.review.ordinal&&entry.observed===operation.request.expected_revision){
          const current=receipt.card?.research;
          const {research_edit,...manual}=entry.command;
          if(receipt.review.decisions.fields?.[key]?.model_edited){
            next[key].command=manual;
          }else if(before&&current&&before.fields[key]&&
              JSON.stringify(before.fields[key])===JSON.stringify(current.fields[key])){
            next[key].command={...manual,research_edit:{...edited,stamp:current.stamp}};
          }
        }
      }
      updateDrafts(next);
      if(Object.values(next).some(entry=>memberOf(receipt,entry.ordinal)?.review.revision!==entry.observed)){
        setAfterSave(null);
        setSaveState("failed");
        setError("En annen fane har endret kortet. Kontroller lagret verdi og ditt utkast før du fortsetter.");
        return false;
      }
    }
    if (receipt.committed_revision !== receipt.review.revision) {
      setSaveState("stale");
      setError("Valget ble lagret. En nyere revisjon finnes og må kontrolleres før du går videre.");
      return false;
    }
    setSkipReason(null);
    if (operation.advance || previous?.problems.length !== receipt.review.problems.length || previous?.group !== receipt.review.group || previous?.status !== receipt.review.status || ["PLACE","PROFILE_PLACE","IDENTITY"].includes(operation.request.command.type)) {
      const advance = operation.advance && dependencyOrigin === null;
      const page = await loadQueue({anchor:operation.advance && dependencyOrigin ? dependencyOrigin.ordinal : operation.ordinal, direction:advance?"next":undefined});
      if (operation.advance && dependencyOrigin && page) {
        remember();
        await select(dependencyOrigin.ordinal, {rememberOld:false,afterWrite:true});
        if (activeRef.current?.review.ordinal === dependencyOrigin.ordinal) setDependencyOrigin(null);
      }
      if (operation.advance && dependencyOrigin === null && page) {
        if (page.focus !== null) {
          remember();
          await select(page.focus, {rememberOld: false, afterWrite:true});
        } else if (!page.anchor_in_filter && page.previous!==null) {
          const prior=await loadQueue({anchor:operation.ordinal,direction:"previous"});
          if(prior?.focus!=null){
            remember();
            await select(prior.focus,{rememberOld:false,afterWrite:true});
          }
        } else if (!page.total) {
          position.ordinal = null;
          activeRef.current = null;
          setActive(null);
        }
      }
    }
    setSaveState(Object.keys(draftBuffer.current).length ? "draft" : "saved");
    return true;
  }

  const readingReceipt=useRef(false);
  async function reconcile(operation: Pending) {
    if(readingReceipt.current)return false;
    readingReceipt.current=true;
    setSaveState("saving");
    try {
      const receipt = await readBackImportReview(tenantId, jobId, revision, operation.ordinal, operation.request.operation_id);
      if (receipt.committed) return await confirmed(receipt, operation);
      setSaveState("failed");
      setError("Serveren har ingen kvittering for dette valget. Du kan kontrollere eller prøve samme operasjon på nytt.");
    } catch (err) {
      setSaveState("unknown");
      if(err instanceof ApiError && [401,403].includes(err.status)){
        setError("Kontroller Editor-innloggingen og tilgangen i en annen fane. Hent deretter serverkvitteringen her.");
        return false;
      }
      setError("Lagringsutfallet er ukjent. Kontroller serverkvitteringen før du går videre.");
    } finally { readingReceipt.current=false; }
    return false;
  }

  const advancing=useRef(false);
  function mayReveal(){
    const focused=document.activeElement;
    return advancing.current||!focused||focused===document.body||focused.matches('.import-review-section-toggle[aria-expanded="true"]');
  }
  function revealDraft(operation:Pending){
    requestAnimationFrame(()=>{
      if(!mayReveal()||activeRef.current?.review.ordinal!==(operation.owner??operation.ordinal))return;
      const scope=operation.owner===undefined?candidateBody.current:
        candidateBody.current?.querySelector<HTMLElement>('[data-member="'+operation.ordinal+'"]');
      const field=operation.request.command.field;
      const control=field?scope?.querySelector<HTMLElement>('[data-review-field="'+field+'"]'):
        Array.from(scope?.querySelectorAll<HTMLElement>("[data-contact-draft]")??[])
          .find(el=>el.dataset.contactDraft===operation.draftField)?.querySelector<HTMLElement>("input:not(:disabled),select:not(:disabled)");
      (control??scope)?.focus({preventScroll:true});
      (control??scope)?.scrollIntoView?.({block:"center",inline:"nearest"});
    });
  }

  async function send(operation: Pending) {
    if (saving.current || loadingOrdinal.current!==null) return false;
    saving.current = true;
    setPending(operation);
    setSaveState("saving");
    setError("");
    setDiagnostic("");
    setFieldError(undefined);
    try {
      return await confirmed(await saveImportReview(tenantId, jobId, operation.ordinal, operation.request), operation);
    } catch (failure) {
      setAfterSave(null);
      const {command,operation_id,expected_revision}=operation.request;
      const status=failure instanceof ApiError ? failure.status : "avbrutt";
      const field=String(command.field??"");
      const code=failure instanceof ApiError && typeof failure.data==="object" && failure.data ?
        String((failure.data as {code?:string}).code??""):"";
      setDiagnostic([operation_id.slice(0,8),command.type,field&&fields[field],`forventet revisjon ${expected_revision}`,
        status, /^[A-Z_]{1,60}$/.test(code)?code:""].filter(Boolean).join(" · "));
      if (!(failure instanceof ApiError) || failure.status >= 500 || failure.status===408) return await reconcile(operation);
      const data = failure.data as {code?: string; problems?: ImportReviewProblem[]} | undefined;
      setPending(null);
      if (data?.problems?.length&&operation.draftField){
        setSaveState("failed");
        setError(problemText(data.problems[0])+". Endringen er ikke lagret.");
        revealDraft(operation);
      } else if (data?.problems?.length) {
        setActive(current => current ? {...current, review: {...current.review, problems: data.problems ?? []}} : null);
        focusProblem(data.problems.find(problem => problem.severity !== "ADVISORY") ?? data.problems[0]);
        setSaveState("ready");
        setError("Avklar nødvendige valg før du godkjenner.");
      } else {
        const stale = failure.status===409 || code==="STALE_REVISION" || code==="REVIEW_ANALYSIS_REQUIRED" || code==="OPERATION_CONTENT_CONFLICT";
        const newer=operation.draftField && draftBuffer.current[operation.draftField]?.command!==command;
        if(newer && failure.status===400 && !stale){
          setSaveState("draft");
          return false;
        }
        setSaveState(stale ? "stale" : "failed");
        if(stale&&code.startsWith("CONTACT_")&&problemNames[code])setError(problemNames[code]+". Hent siste revisjon.");
        else if(stale) setError(code==="REVIEW_ANALYSIS_REQUIRED"?"Analysen er endret. Åpne siste analyse fra importoversikten.":"En nyere revisjon finnes. Hent det lagrede valget før ny redigering.");
        else if(failure.status===401||code==="EDITOR_SESSION_REQUIRED")
          setError("Logg inn i Editor i en annen fane. Kom tilbake hit og prøv å lagre igjen. Teksten er beholdt.");
        else if(failure.status===403||failure.status===404)
          setError("Du mangler tilgang. Kontroller aktivt Musikkontor og rettigheter i Editor før du prøver igjen.");
        else if(code==="IMPORT_FILE_UNAVAILABLE")setError("Importkilden er ikke tilgjengelig. Kontakt driftsansvarlig.");
        else if(command.type==="FIELD"&&field&&failure.status===400&&code==="INVALID_REVIEW_COMMAND"&&command.mode==="VALUE"){
          const message=field==="email"?"Kontroller e-postadressen og prøv igjen.":field==="website"?"Skriv hele nettadressen, for eksempel https://eksempel.no":
            field==="org_number"?"Kontroller organisasjonsnummeret. Bruk ni siffer.":
            "Kontroller "+(fields[field]??"feltet").toLocaleLowerCase("nb")+".";
          setFieldError({field,message,ordinal:operation.ordinal});
          setError((fields[field]??"Feltet")+" er ikke lagret. Rett feltet før du går videre.");
          const section=operation.owner===undefined&&Object.keys(sectionFields).find(key=>sectionFields[key].includes(field));
          if(section&&mayReveal())setOpened(list=>list.includes(section)?list:[...list,section]);
          revealDraft(operation);
        } else if(command.type.includes("PLACE"))setError(problemNames[code]??"Velg riktig sted på nytt. Kontroller kommune og fylke.");
        else if(code==="CONTACT_IN_USE"){
          setError("Kontaktverdien er i bruk. Kontroller aktørkoblingene i Editor før du fjerner den.");
          revealDraft(operation);
        }else if(command.type==="CONTACT"||command.type==="CONTACT_CLEAR"){
          if(operation.draftField&&failure.status===400&&code==="INVALID_REVIEW_COMMAND")
            setFieldError({field:operation.draftField,message:"Kontroller kontaktverdien.",ordinal:operation.ordinal});
          setError("Kontakten er ikke lagret. Kontroller e-post, telefonnummer og telefonland.");
          if(operation.owner===undefined&&mayReveal())setOpened(list=>list.includes("contacts")?list:[...list,"contacts"]);
          revealDraft(operation);
        }
        else setError(problemNames[code]??"Valget er ikke lagret. Kontroller opplysningene og prøv igjen.");
      }
      return false;
    } finally {
      saving.current = false;
      // A fast FIELD receipt can render before this finally releases the
      // writer. Wake a queued approval even if no more state changes follow.
      if(operation.draftField)setAfterSave(waiting=>waiting?{...waiting}:null);
    }
  }

  function editMember(detail:ImportReviewDetail,command:ImportReviewCommand){
    if(!active||pending||loadingOrdinal.current!==null||saveState==="stale"||draft)return Promise.resolve(false);
    return send({owner:active.review.ordinal,ordinal:detail.review.ordinal,advance:false,request:{
      revision,expected_revision:detail.review.revision,operation_id:crypto.randomUUID(),command,
    }});
  }

  async function change(command: ImportReviewCommand, advance = false) {
    const current = activeRef.current;
    if (!current || current.review.ordinal !== activeOrdinal || saving.current || loadingOrdinal.current!==null ||
        pending || Object.keys(draftBuffer.current).length || saveState === "stale") return false;
    return send({ordinal: current.review.ordinal, advance, request: {
      revision, expected_revision: current.review.revision, operation_id: crypto.randomUUID(), command,
    }});
  }

  const draftSaver = useRef(async () => true);
  draftSaver.current = async () => {
    for (const [field, entry] of Object.entries(draftBuffer.current)) {
      if(draftBuffer.current[field]!==entry)continue;
      const root=activeRef.current;
      const current=root&&memberOf(root,entry.ordinal);
      if(saving.current||pending||saveState==="stale")return false;
      if(!current||!root||entry.observed!==current.review.revision){
        setSaveState("failed");
        setError("Oppføringen er endret. Kontroller utkastet før ny lagring.");
        return false;
      }
      if (entry.command.type==="FIELD" && entry.command.expected_stamp !== current.crm_field_stamps[String(entry.command.field)]) {
        setSaveState("failed");
        setError("Feltgrunnlaget er endret. Kontroller den viste CRM-verdien og bekreft feltvalget.");
        return false;
      }
      // A rejected first save leaves no manual draft for CONTACT_CLEAR.
      if(entry.command.type==="CONTACT_CLEAR"&&!current.review.decisions.contacts?.[String(entry.command.key)]){
        const next={...draftBuffer.current};
        delete next[field];
        updateDrafts(next);
        if(!Object.keys(next).length)setSaveState("ready");
        continue;
      }
      // Do not send obvious partial addresses, including during slow typing.
      // The API still validates the full address and all identity constraints.
      if(entry.command.type==="FIELD"&&entry.command.field==="email"&&entry.command.mode==="VALUE"
        && !/^[^@\s]+@[^@\s]+$/.test(entry.text.trim())){
        setAfterSave(null);
        setSaveState("failed");
        setFieldError({field:"email",ordinal:entry.ordinal,message:"Skriv en gyldig e-postadresse."});
        setError("Rett e-postadressen eller angre endringen.");
        if(mayReveal()){
          setOpened(list=>list.includes("core")?list:[...list,"core"]);
          requestAnimationFrame(()=>{
            if(mayReveal())candidateBody.current?.querySelector<HTMLInputElement>('input[data-review-field="email"]')?.focus();
          });
        }
        return false;
      }
      // An expiring grant must never lock a manual edit. Keep the checked
      // revision and CRM stamp but drop stale attribution after expiry.
      if(entry.command.research_edit&&(!current.card?.research||Date.parse(current.card.research.expires_at)<=Date.now())){
        const {research_edit,...manual}=entry.command;
        const refreshed={...entry,command:manual};
        updateDrafts({...draftBuffer.current,[field]:refreshed});
      }
      const saved = await send({owner:entry.ordinal===root.review.ordinal?undefined:root.review.ordinal,ordinal:current.review.ordinal,advance:false,draftField:field,request:{
        revision,expected_revision:current.review.revision,operation_id:crypto.randomUUID(),command:draftBuffer.current[field].command,
      }});
      if (!saved) return false;
    }
    return !Object.keys(draftBuffer.current).length;
  };
  useEffect(()=>{
    if(!draft || saveState!=="draft")return;
    const timer=window.setTimeout(()=>void draftSaver.current(),450);
    return ()=>clearTimeout(timer);
  },[draft,drafts,saveState]);
  function stage(field:string, entry:Omit<FieldDraft,"ordinal">|null,ordinal=activeOrdinal,confirmedRevision?:number) {
    if (activeOrdinal === null || activeRef.current?.review.ordinal !== activeOrdinal || loadingOrdinal.current!==null) return;
    advancing.current=false;
    if(entry?.command.mode==="KEEP"&&ordinal===activeOrdinal){
      if(research)setDecisions(prev=>({...prev,[researchKey]:{...prev[researchKey],[field]:{stamp:research.stamp,index:-1}}}));
    }
    setAfterSave(null);
    const next = {...draftBuffer.current};
    const member=memberOf(activeRef.current,ordinal??activeOrdinal);
    if(entry&&!member)return;
    if (entry&&member) {
      // Continuing to type is not consent to overwrite a newer revision.
      const observed=confirmedRevision??next[field]?.observed??member.review.revision;
      next[field] = {...entry,ordinal:member.review.ordinal,observed};
    }
    else delete next[field];
    updateDrafts(next);
    if(saving.current)return;
    setFieldError(undefined);
    setDiagnostic("");
    if(Object.values(next).some(item=>memberOf(activeRef.current!,item.ordinal)?.review.revision!==item.observed)){
      setSaveState("failed");
      setError("En annen fane har endret kortet. Kontroller lagret verdi og ditt utkast før du fortsetter.");
      return;
    }
    setError("");
    setSaveState(Object.keys(next).length ? "draft" : "ready");
  }

  function omitInvalidEdit(key:string) {
    if(pending||saving.current||!active?.card||!draftBuffer.current[key]||choiceDirty||choiceSaving||
       imageEditing.dirty||imageEditing.saving||skipReason!==null||loadingCandidate)return;
    stage(key,null);
    // Leave the group unresolved, never approve automatically after a failure.
    setAfterSave({ordinal:active.review.ordinal,action:"LATER",basis:""});
    if(Object.keys(draftBuffer.current).length)void draftSaver.current();
  }

  const navAction = useRef<ManagedForm["save"]>(async () => true);
  navAction.current = async () => {
    if (choiceDirty || choiceSaving || imageEditing.dirty || imageEditing.saving || skipReason?.trim()) return false;
    if (pending) return await reconcile(pending) && !Object.keys(draftBuffer.current).length;
    if (draft) return draftSaver.current();
    return saveState !== "stale";
  };
  const discardAction = useRef<ManagedForm["discard"]>(() => {});
  discardAction.current = () => {
    setPending(null);
    updateDrafts({});
    setSkipReason(null);
    setImageEpoch(epoch=>epoch+1);
    setChoiceEpoch(epoch=>epoch+1);
    setSaveState("ready");
    if (activeOrdinal !== null) void select(activeOrdinal,{reload:true});
  };
  useEffect(() => {
    register({dirty: Boolean(pending || draft || skipReason?.trim() || imageEditing.dirty || choiceDirty) || saveState === "stale",
      saving: saveState === "saving" || imageEditing.saving || choiceSaving,
      save: () => navAction.current(), discard: () => discardAction.current()});
    return () => register(null);
  }, [register, pending, draft, skipReason, saveState, imageEditing, choiceDirty, choiceSaving]);

  function jump(target: number | null | undefined) {
    if (activeOrdinal === null || target == null || navigationDisabled) return;
    setDependencyOrigin(current => current ?? {ordinal:activeOrdinal,label:active ? candidateName(active) : "opprinnelig kandidat"});
    void select(target);
  }

  async function returnToOrigin() {
    if (!dependencyOrigin || navigationDisabled) return;
    await select(dependencyOrigin.ordinal);
    if (activeRef.current?.review.ordinal === dependencyOrigin.ordinal) setDependencyOrigin(null);
  }

  const disabled = loadingCandidate || saveState === "saving" || Boolean(pending) || saveState === "stale";
  const navigationDisabled = disabled || skipReason!==null || draft || choiceDirty || choiceSaving || imageEditing.dirty || imageEditing.saving;
  const editingBlocked=(disabled&&!(saveState==="saving"&&pending?.draftField))||choiceSaving;
  const [offers,setOffers]=useState<FieldOffers>();
  const [afterSave,setAfterSave]=useState<{ordinal:number;action:"APPROVE"|"LATER";basis:string}|null>(null);
  // Poll only for an explicitly started trial. Merge evidence, never the card or draft.
  useEffect(()=>{
    if(!active?.card||active.card.research_status!=="PENDING"||navigationDisabled||afterSave)return;
    let stopped=false;
    let timer=0;
    const poll=async()=>{
      if(!document.hidden){
        try{
          const result=await getImportReviewDetail(tenantId,jobId,revision,active.review.ordinal);
          if(stopped||activeRef.current!==active||saving.current||Object.keys(draftBuffer.current).length)return;
          if(!result.card||result.card.stamp!==active.card?.stamp||result.analysis_id!==active.analysis_id)return;
          if(result.card.research_status!=="PENDING"){
            const updated={...active,card:{...active.card!,research:result.card.research,research_status:result.card.research_status}};
            updateActive(updated);
            return;
          }
        }catch{
          if(stopped)return;
          setActive(prev=>prev===active&&prev.card?{...prev,card:{...prev.card,research_status:"UNAVAILABLE"}}:prev);
          return;
        }
      }
      if(!stopped)timer=window.setTimeout(poll,4000);
    };
    timer=window.setTimeout(poll,2500);
    return ()=>{stopped=true;window.clearTimeout(timer);};
  },[active,tenantId,jobId,revision,navigationDisabled,afterSave,updateActive]);
  const canWait=!!active?.card&&draft&&!!(saveState==="draft"||saveState==="saving"&&pending?.draftField)
    &&!choiceDirty&&!choiceSaving&&!imageEditing.dirty&&!imageEditing.saving&&skipReason===null&&!loadingCandidate;
  const conflicts=Object.entries(drafts).filter(([,entry])=>
    !active||memberOf(active,entry.ordinal)?.review.revision!==entry.observed);
  const advice=queue?.office_advice;
  const officeGroups=advice?.groups??[];
  const allCount=queue?Object.values(queue.candidate_groups).reduce((a,b)=>a+b,0):0;
  const necessarySections = active ? [...new Set([...sectionOrder[active.candidate.type], ...required.map(item => item.section)])]
    .filter(section=>!(section==="visibility"&&active.candidate.type==="person")) : [];
  const userState = afterSave ? "Venter på siste lagring …" : saveState === "saving" || choiceSaving ? "Lagrer …" : choiceDirty ? "Ulagret endring"
    : saveState === "saved" ? "Lagret" : saveState === "unknown" ? "Lagringsutfallet er ukjent"
    : saveState === "failed" ? "Lagring er ikke bekreftet" : saveState === "stale" ? "Revisjonen er utdatert"
    : saveState === "draft" ? "Ulagret endring" : "";
  // Only typed values may settle under a queued click. If the CRM context,
  // identity, proposed places, image or a different decision changes, ask again.
  function approvalBasis(root:ImportReviewDetail,keys:Set<string>){
    const rows=[root,...(root.card?.contacts.flatMap(c=>[c.person,c.link])??[])];
    // A FIELD receipt refreshes the server stamp. Compare the included
    // values and their sources, never add a proposal after the click.
    const included=proposals?.included.map(field=>[field,proposals.choices[field].offer]);
    return JSON.stringify([root.card?.image_revision,included,root.card?.research?.model_id,rows.map(d=>{
      const {fields:fieldValues,contacts,...rest}=d.review.decisions;
      const prefix=d===root?"":d.review.ordinal+":";
      return [d.review.ordinal,d.matches,d.proposed_identity,d.existing_contacts,d.related_places,d.additional_place,d.linked_places,
        d.crm_field_stamps,rest, Object.entries(fieldValues??{}).filter(([k])=>!keys.has(prefix+k)),
        Object.entries(contacts??{}).filter(([k])=>!keys.has(d.review.ordinal+":contact:"+k))];
    })]);
  }
  const waitKeys=useRef(new Set<string>());
  function afterDraft(action:"APPROVE"|"LATER"){
    if(!active)return;
    if(canWait){
      advancing.current=true;
      waitKeys.current=new Set(Object.keys(draftBuffer.current));
      setAfterSave({ordinal:active.review.ordinal,action,basis:approvalBasis(active,waitKeys.current)});
      if(!saving.current)void draftSaver.current();
    }else if(action==="APPROVE")void decide(action);
    else void change({type:"UNRESOLVED"},true);
  }
  useEffect(()=>{
    if(!afterSave)return;
    if(!active||afterSave.ordinal!==activeOrdinal||["failed","stale","unknown"].includes(saveState)){
      setAfterSave(null);return;
    }
    if(draft||pending||saving.current||navigationDisabled)return;
    setAfterSave(null);
    if(afterSave.action==="APPROVE"&&afterSave.basis!==approvalBasis(active,waitKeys.current)){
      setError("Kortet fikk nye opplysninger under lagring. Kontroller forslaget før godkjenning.");return;
    }
    afterDraft(afterSave.action);
  },[afterSave,active,activeOrdinal,saveState,draft,pending,navigationDisabled]);
  function decide(action:"APPROVE"|"SKIP"){
    if(!active)return;
    if(!active.card)return change(action==="SKIP"?{type:action,reason:skipReason}:{type:action},true);
    if(action==="APPROVE"){
      if(research&&!(Date.parse(research.expires_at)>Date.now())){
        setError("Forslagene har utløpt. Kontroller kortet før godkjenning.");return;
      }
      if(required.length){focusProblem(required[0]);return;}
      for(const {person,link} of active.card.contacts){
        const target=[person,link].find(d=>remaining(d).length);
        if(target){
          const el=candidateBody.current?.querySelector<HTMLElement>('[data-member="'+target.review.ordinal+'"]');
          const input=el?.querySelector<HTMLElement>(".import-identity-actions button:not(:disabled), input:not(:disabled),select:not(:disabled)");
          (input??el)?.focus();el?.scrollIntoView({block:"center"});setError("Avklar valgene for "+candidateName(person)+".");return;
        }
      }
    }
    return change({type:"CARD",action,stamp:active.card.stamp,
      image_revision:imageState?.revision??active.card.image_revision,
      ...(action==="APPROVE"&&proposals&&research?{research:{stamp:research.stamp,fields:proposals.included,
        ...(Object.keys(proposals.picks).length?{picks:proposals.picks}:{}),
        ...(proposals.included.some(key=>research.fields[key].confirm)?{confirmed:proposals.included.filter(key=>research.fields[key].confirm).sort()}:{})}}:{}),
      ...(action==="SKIP"?{reason:skipReason}:{})},true);
  }
  const [searchControls,setSearchControls]=useState<HTMLSpanElement|null>(null);
  const approvedImage = imageState?.image;
  const awaitingImage=Boolean(imageAllowed&&active?.card?.image_revision&&!imageState);

  return <section className="import-v2 import-review" ref={shell} aria-label="Gjennomgang">
    <header className="profile-header import-review-header">
      <button type="button" className="ghost-button" disabled={navigationDisabled} onClick={() => { remember(); onBack(); }}>← {editingPlan?"Samlet sluttkontroll":"Importoversikt"}</button>
      <div className="import-review-title">
        <h1 className="sr-only">Gjennomgang</h1>
        <div>{jobName && <strong title={jobName}>{jobName}</strong>}
          {queue&&<span className="meta">{queue.reviewed} av {allCount}{queue.actors_only?" aktører":""} gjennomgått</span>}</div>
        {queue&&<progress aria-label="Gjennomgått" value={queue.reviewed} max={Math.max(1,allCount)}/>}
      </div>
      <div><span ref={setSearchControls}/> <span role="status" className="import-choice-pill">{userState||(active?states[active.review.status]:"Henter kandidater …")}</span></div>
    </header>
    <p className="import-review-desktop-note meta">Kø og kilder ligger under kortet. Sluttkontroll og fullføring gjøres på datamaskin.</p>
    <div className="import-review-grid">
      <aside className="panel import-review-column" aria-label="Gjennomgangskø">
        <div className="import-review-controls">
          <h2>Gjennomgangskø</h2>
          <Field label="Søk oppføring" hideLabel><input placeholder="Søk oppføring …" maxLength={120} type="search" value={query} disabled={navigationDisabled} onChange={e => setQuery(e.target.value)} /></Field>
          <Field label="Filter" hideLabel><select value={filter} disabled={navigationDisabled} onChange={e => setFilter(e.target.value as ImportReviewFilter)}>
            {filters.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
            {officeGroups.map(group=><option key={group.filter} value={group.filter}>{group.name} ({group.count})</option>)}
            {filter.startsWith("GEO_")&&!officeGroups.some(group=>group.filter===filter)&&
              <option value={filter}>Ingen treff i valgt område</option>}
          </select></Field>
          {queue && <p className="meta">{queue.total} i utvalget</p>}
        </div>
        <div className="import-review-scroll" ref={queueList} onScroll={() => { if (queueList.current) position.queueScroll = queueList.current.scrollTop; }}>
          {advice && <details className="import-office-summary">
            <summary>Stedsforslag per Musikkontor</summary>
            <p>Jobbkontor · {office}</p>
            {advice.unavailable ? <p>Uavklart. Stedsforslag er ikke tilgjengelige.</p> :
              <><p>Aktører og personer med valgte steder kan ha flere treff. Kontroller også koblingene. Ingen flyttes.</p>
                {officeGroups.map(group=><p key={group.filter}><strong>{group.name} · {group.count}</strong><br/>{group.reasons.join(", ")}</p>)}
              </>}
          </details>}
          {!queue ? <p>Henter kandidater …</p> : !queue.rows.length ? <p>Ingen kandidater i dette utvalget.</p> : queue.rows.map(row => {
            const count=activeOrdinal===row.ordinal ? openChoices : row.problem_count;
            return <button type="button" className="ghost-button import-review-row" key={row.ordinal} data-ordinal={row.ordinal} title={row.label}
              disabled={navigationDisabled} aria-current={activeOrdinal === row.ordinal ? "true" : undefined}
              onClick={() => { setDependencyOrigin(null); void select(row.ordinal,{manualMove:true}); }}>
              <strong>{row.label}</strong>{!!row.person_count&&<small>{row.person_count} {row.person_count===1?"kontaktperson":"kontaktpersoner"}</small>}{row.match_status&&<small>{matchTitle[row.match_status]}</small>}<small>{kinds[row.kind]} · {count ? `${count} valg` : states[row.status]}</small>
              {row.office_filters?.includes("GEO_MULTIPLE") && <small>Flere kontorer</small>}
              {row.office_filters?.includes("GEO_OTHER") && <small>Avvik fra jobbkontoret</small>}
            </button>;
          })}
        </div>
        {queue&&(queue.previous_offset!==null||queue.next_offset!==null)&&<div className="actions import-review-pages">
          <button type="button" className="ghost-button" disabled={navigationDisabled || queue?.previous_offset == null}
            onClick={() => { position.queueScroll = 0; void loadQueue({offset: queue?.previous_offset ?? 0, anchor: activeOrdinal ?? undefined}); }}>Forrige pulje</button>
          <button type="button" className="ghost-button" disabled={navigationDisabled || queue?.next_offset == null}
            onClick={() => { position.queueScroll = 0; void loadQueue({offset: queue?.next_offset ?? 0, anchor: activeOrdinal ?? undefined}); }}>Neste pulje</button>
        </div>}
        {onRemap&&!editingPlan&&<button type="button" className="ghost-button" disabled={navigationDisabled}
          onClick={()=>{remember();onRemap();}}>Rett feltvalg</button>}
        {onFinal&&!editingPlan&&<button type="button" disabled={navigationDisabled} className="ghost-button import-review-final"
          onClick={()=>{remember();onFinal();}}>Samlet sluttkontroll →</button>}
      </aside>

      <article className="panel import-review-column" aria-label="Aktiv kandidat" aria-busy={loadingCandidate}>
        {slow&&<p role="status">Venter på svar. Ved avbrudd kontrolleres lagringen før nytt forsøk.</p>}
        {error && <p role="alert" className="form-error">{error}</p>}
        {error&&/innlogging|Logg inn/.test(error)&&<a href="/" target="_blank" rel="noopener noreferrer">Åpne Editor i ny fane</a>}
        {(choiceDirty||choiceSaving)&&<p role="status">Fullfør eller avbryt stedsvalget før du går videre.</p>}
        {(imageEditing.dirty||imageEditing.saving)&&<p role="status">Fullfør eller avbryt bildevalget før du går videre.</p>}
        {error&&!active&&<button type="button" className="ghost-button" disabled={loadingCandidate}
          onClick={()=>void loadQueue({choose:true,locate:position.ordinal??undefined})}>Hent køen på nytt</button>}
        {error&&diagnostic&&<details className="meta"><summary>Teknisk referanse</summary>{diagnostic}</details>}
        {pending && saveState !== "saving" && <div className="actions">
          <button type="button" className="ghost-button" onClick={() => void reconcile(pending)}>Kontroller serverkvittering</button>
          {saveState === "failed" && <button type="button" className="ghost-button" onClick={() => void send(pending)}>Prøv samme lagring</button>}
        </div>}
        {saveState === "stale" && activeOrdinal !== null && <button type="button" className="ghost-button"
          disabled={imageEditing.dirty||imageEditing.saving} onClick={() => void select(activeOrdinal,{reload:true})}>Hent lagret revisjon</button>}
        {draft && saveState === "failed" && !pending && <div className="actions">
          {fieldError&&active?.card&&!conflicts.length&&!choiceDirty&&!choiceSaving&&!imageEditing.dirty&&!imageEditing.saving&&
            Object.entries(drafts).filter(([key,entry])=>entry.ordinal===fieldError.ordinal&&(entry.command.field??key)===fieldError.field)
              .map(([key])=><button key={"discard-"+key} type="button" className="ghost-button"
                onClick={()=>omitInvalidEdit(key)}>Forkast endringen og gå videre</button>)}
          {!conflicts.length&&<button type="button" className="ghost-button" onClick={() => void draftSaver.current()}>Prøv å lagre feltvalg</button>}
          {conflicts.map(([key,entry])=>{
            const row=active&&memberOf(active,entry.ordinal);
            if(!row)return <p key={key}>Oppføringen er borte. Utkastet «{entry.text}» kan ikke brukes her.</p>;
            const field=String(entry.command.field??"");
            const contact=row.review.decisions.contacts?.[key.slice((entry.ordinal+":contact:").length)];
            const saved=field?display(selectedValue(row,field)):contact?.raw;
            return <div key={key}>
              <p>{candidateName(row)} · {fields[field]??"Kontakt"} · Lagret verdi {saved||"ikke angitt"} · Ditt utkast {entry.text}</p>
              <button type="button" className="ghost-button" onClick={()=>stage(key,entry,entry.ordinal,row.review.revision)}>Bruk mitt utkast på ny revisjon</button>
            </div>;
          })}
          {Object.entries(drafts).map(([key,entry])=><button key={key} type="button" className="ghost-button"
            onClick={()=>stage(key,null)}>Angre endring i {fields[String(entry.command.field)]??"kontakt"} · {active&&candidateName(memberOf(active,entry.ordinal)??active)}</button>)}
        </div>}
        {dependencyOrigin !== null && <div className="import-review-detour">
          <strong>Avklaring for {dependencyOrigin.label}</strong>
          <p className="meta">Søk, filter og plassen i gjennomgangen er bevart.</p>
          <button type="button" className="ghost-button" disabled={navigationDisabled}
            onClick={() => void returnToOrigin()}>Tilbake til {dependencyOrigin.label}</button>
        </div>}
        {!active ? <div className="import-review-scroll"><h2>Velg kandidat</h2></div> : <>
          <div className="import-review-scroll import-review-candidate" ref={candidateBody} onScroll={remember}>
            <header className="import-review-profile">
              {active.candidate.type === "actor" && <div className="import-review-image">
                {approvedImage?.preparation.rendition_set_id ? <img alt="Privat godkjent aktørbilde"
                  key={receipt.attempt} onError={receipt.previewFailed}
                  src={importImagePreview(tenantId,jobId,active.review.ordinal,approvedImage.preparation.id,"square",{revision,organization_id:organizationId})}/>
                  : imageState?.keep_preview_url?
                    <img alt="Gjeldende aktørbilde" src={imageState.keep_preview_url}/>: <EditorIcon name="actors"/>}
                <button type="button" className="ghost-button" onClick={()=>{
                  setOpened(list=>[...new Set([...list,"image"])]);
                  requestAnimationFrame(()=>candidateBody.current?.querySelector<HTMLElement>('[data-section="image"]')?.focus());
                }}>
                  {approvedImage||awaitingImage?"Åpne bildevalg":"Velg aktørbilde"}
                </button>
              </div>}
              <div>
                <h2>{candidateName(active)}</h2>{active.match_status&&<strong>{profileStatus(active)}</strong>}<p className="meta">{[kinds[active.candidate.type],...active.related_places.map(place=>place.unresolved?`${place.unresolved} · uavklart`:place.selected?.name??place.catalog?.name??place.catalog_offer?.name??place.label),active.additional_place?.selected?.name??active.additional_place?.catalog?.name].filter(Boolean).join(" · ")}</p>
                <Classification detail={active} context={context}/>
                <div className="import-review-action-summary">
                  <span className="meta">Planlagt handling</span>
                  <strong className="import-review-plan">{plannedAction(active)}</strong>
                  <span className={required.length ? "import-review-choice-count" : "meta"}>
                    {openChoices ? `${openChoices} valg gjenstår` : "Ingen nødvendige valg gjenstår"}
                  </span>
                </div>
                {active.card?.simulated&&<p className="meta">Simulert research · Ingen eksterne oppslag</p>}
                {active.card?.research_status&&<p className="meta" role="status">{active.card.research_status==="PENDING"?
                  (active.card.discovery?"Henter forslag … Du kan redigere imens.":"Undersøker kilder … Du kan redigere imens."):"Forslag er utilgjengelige. Du kan fylle ut feltene selv."}</p>}
                {lateKeys.length>0&&<button type="button" className="ghost-button" disabled={navigationDisabled||!!afterSave}
                  onClick={fillLate}>Fyll inn {lateKeys.length} {lateKeys.length===1?"nytt":"nye"} forslag</button>}
                {active.model_trial?<p className="meta">Kun i prøveutkastet</p>:
                  [active,...(active.card?.contacts.map(pair=>pair.person)??[])].some(sharedEdit)&&
                  <p className="meta">Ved fullføring endres også opplysningene for andre musikkontor.</p>}
                {active.can_reuse_fields.length>0&&<button type="button" className="ghost-button" disabled={navigationDisabled}
                  onClick={()=>change({type:"REUSE_FIELDS"})}>Gjenbruk uendrede feltvalg fra tidligere analyse</button>}
              </div>
            </header>
            {queue?.anchor === activeOrdinal && !queue?.anchor_in_filter && activeOrdinal !== null && dependencyOrigin === null &&
              <p role="status">Kandidaten står åpen. Den er utenfor gjeldende utvalg.</p>}
            {required.length > 0 && <details className="import-review-warnings">
              <summary>Vis alle nødvendige valg</summary>
              <ul aria-label="Nødvendige valg">{required.map(problem => <li key={problem.id}><button type="button" className="ghost-button" onClick={() => focusProblem(problem)}>{problemText(problem)}</button></li>)}</ul>
            </details>}
            {necessarySections.map(section => {
              const problems = required.filter(problem => problem.section === section);
              const summaryFields = (sectionFields[section] ?? []).filter(field => display(selectedValue(active, field)) || active.candidate.conflicts[field]);
              const sectionSummary = section==="core" && active.candidate.conflicts.website ? "Flere nettsider i kilden"
                : section==="office" ? office
                : section==="places"&&active.additional_place?.unresolved ? active.additional_place.unresolved+" · uavklart"
                : section==="places"&&active.additional_place?(active.additional_place.selected?.name??active.additional_place.catalog?.name??"Kontroller sted")
                : section==="places"&&active.card?.research?.place?.option ? "Forslag · "+active.card.research.place.option.name
                : section==="places" && active.related_places.length
                ? active.related_places.map(place=>place.unresolved?`${place.unresolved} · uavklart`:place.selected?.name??place.catalog?.name??place.catalog_offer?.name??place.label).join(" · ")
                : section==="image" ? approvedImage?"Bilde lagret":awaitingImage?(receipt.failed?"":"Henter lagret bilde …"):"Valgfritt bilde"
                : section==="contacts" ? `${active.candidate.contacts.length} i kilden · ${active.existing_contacts.length} i CRM`
                : summaryFields.filter(field=>field!=="tenant_note"&&!active.review.decisions.fields?.[field]?.model_source)
                  .map(field => display(selectedValue(active, field)) || fields[field]).join(" · ")
                  || ({core:"Navn, offisiell kontakt og nettsted",classification:"Kategorier, tags og internt notat",visibility:"Hva kan vises offentlig?",places:"Ingen stedsopplysninger",sources:"Lenker fra kildene",relationships:"Tittel og tilknytning"} as Record<string,string>)[section];
              const tableFields = (sectionFields[section] ?? []).filter(field =>
                editableFields[active.candidate.type].includes(field)
                && !(field==="publish_person"&&active.link_preview) && (field !== "is_public" || active.candidate.fields.entity_type === "actor"));
              return <div className="import-review-section" key={section} data-section={section} tabIndex={-1}>
                <div className="import-review-section-heading">
                  <span className="import-review-section-icon"><EditorIcon name={sectionIcons[section]??"import"}/></span>
                  <button type="button" className="import-review-section-toggle" aria-expanded={opened.includes(section)}
                    disabled={opened.includes(section) && (section==="image"&&(imageEditing.dirty||imageEditing.saving)
                      || (section==="places"||section==="contacts")&&(choiceDirty||choiceSaving))}
                    onClick={() => setOpened(current => current.includes(section) ? current.filter(item => item !== section) : [...current, section])}>
                    <span>{sectionNames[section] ?? "Avklaring"}</span>
                    <span aria-hidden="true">{opened.includes(section)?"⌄":"›"}</span>
                  </button>
                  {problems.length > 0 && <button type="button" className="ghost-button import-review-needed"
                    onClick={() => focusProblem(problems[0])}>{problemText(problems[0])}{problems.length > 1 ? ` · ${problems.length}` : ""}</button>}
                </div>
                {section==="image"&&!opened.includes(section)&&receipt.failed&&<p role="alert" className="form-error">
                  Kunne ikke vise bildet. <button type="button" className="ghost-button" onClick={receipt.reload}>Hent lagret bildestatus</button>
                </p>}
                {!opened.includes(section) && sectionSummary && <p className="meta import-review-section-summary">{sectionSummary}</p>}
                {!opened.includes(section)&&proposals&&tableFields.map(field=>proposals.choices[field]&&
                  <ResearchChoice key={field} choice={proposals.choices[field]} disabled={navigationDisabled} collapsed/>)}
                {!opened.includes(section)&&tableFields.map(field=>{
                  const saved=active.review.decisions.fields?.[field];
                  if(!saved?.model_source||!saved.model_urls?.length)return null;
                  const value=display(selectedValue(active,field));
                  return <div key={field} className="import-review-source-value"><p>
                    <strong>{fields[field]}</strong> · {field==="category"?context.contract?.categories[value]??value:
                      socialFields.includes(field)?<ResearchLink field={field} value={value}/>:value}
                    <small className="meta"> · {saved.model_edited&&"Kilde til opprinnelig forslag · "}<ResearchSources provider={saved.model_source} urls={saved.model_urls}/></small>
                  </p></div>;
                })}
                {opened.includes(section) && <div className="import-review-fields">
                  {section==="identity"&&<>
                    {active.candidate.type==="actor"&&active.matches.length>1&&!selection&&
                      <strong>Hvilken virksomhet gjelder dette?</strong>}
                    <div className="import-identity-actions">
                      <ProfileMatches key={active.review.ordinal+":"+active.review.revision} detail={active} change={change} disabled={navigationDisabled}/>
                      {active.candidate.type==="person"&&!active.matches.length&&active.proposed_identity==="CREATE"?
                        <p>En ny person opprettes ved fullføring.</p>:
                        <button type="button" className="ghost-button" data-review-field="identity" disabled={navigationDisabled}
                          aria-pressed={selection?.mode==="CREATE"} onClick={()=>change({type:"IDENTITY",mode:"CREATE",target_id:null,target_stamp:null})}>
                          <strong>{active.candidate.type==="actor"?"Opprett ny aktør":"Dette er en annen person"}</strong>
                        </button>}
                      <button type="button" className="ghost-button" disabled={navigationDisabled} onClick={()=>setSkipReason("")}>
                        <strong>Hopp over</strong><span>Utelat fra denne fullføringen.</span>
                      </button>
                    </div>
                    {active.candidate.type==="actor"&&<ImportBrregOffer key={`${tenantId}:${jobId}:${revision}:${activeOrdinal}`}
                      tenant={tenantId} job={jobId} detail={active} confirmedPublicName={confirmedPublicName}
                      disabled={navigationDisabled} onChange={change}/>}
                    {active.matches.length>0&&<ImportTip>Ingen profiler slås sammen automatisk. Velg riktig oppføring og avklar forskjellene.</ImportTip>}
                  </>}
                  <div className={section==="core"?"import-review-core":"import-review-fields"}>
                    {tableFields.map(field => <ReviewField offers={offers} proposals={proposals} key={`${activeOrdinal}:${field}`} detail={active} field={field} context={context}
                      disabled={(disabled&&!(saveState==="saving"&&pending?.draftField)) || choiceSaving}
                      error={fieldError?.ordinal===activeOrdinal&&fieldError?.field===field?fieldError.message:undefined} writing={pending?.draftField===field}
                      draft={drafts[field]} choosingDisabled={navigationDisabled} change={change} stage={stage}/>)}
                  </div>
                  {section==="office"&&<ImportTip>Ved fullføring knyttes profilen til {office}. Selve tilknytningen bevarer opplysninger og bilde.</ImportTip>}
                  {section === "contacts" && active.candidate.type==="person" && <ReviewContactChoices key={`${activeOrdinal}:${choiceEpoch}`} detail={active}
                    context={context} disabled={editingBlocked} writing={pending?.draftField} drafts={drafts} stage={stage} locked={navigationDisabled} change={change}/>}
                  {section === "contacts" && problems.filter(problem => problem.contact_choice_key).map(problem =>
                    <button type="button" className="ghost-button" key={problem.id} disabled={navigationDisabled}
                      onClick={()=>change({type:"CONTACT_CLEAR",key:problem.contact_choice_key})}>Fjern valget for endret kontakt</button>)}
                  {section === "places" && active.candidate.type==="place" && <ReviewPlaceChoice key={`${activeOrdinal}:${choiceEpoch}`} detail={active}
                    tenantId={tenantId} disabled={disabled || draft} change={change} onEditing={rememberChoice}/>}
                  {section==="places"&&["actor","person"].includes(active.candidate.type)&&<>
                    <ImportProfilePlaces key={`${activeOrdinal}:${choiceEpoch}`} tenantId={tenantId} detail={active}
                      disabled={disabled||draft} change={change} onEditing={rememberChoice}/>
                    {active.related_places.filter(place=>!place.excluded && (
                      (place.problem && place.problem!=="PLACE_REQUIRES_CHOICE")
                      || problems.some(p=>p.dependency?.ordinal===place.ordinal&&p.code!=="PLACE_REQUIRES_CHOICE")
                    )).map(place=>
                      <button type="button" className="ghost-button" key={place.ordinal} data-review-field={`dependency:${place.ordinal}`} disabled={navigationDisabled} onClick={()=>jump(place.ordinal)}>
                        Åpne sted · {place.label}
                      </button>)}
                  </>}
                  {section==="visibility"&&active.candidate.type==="actor"&&<>
                    <ImportPlaceVisibility detail={active} change={change} disabled={navigationDisabled}/>
                    <ImportTip>{active.model_trial?"I denne prøven lagres valgene bare i utkastet.":"Offentlige endringer samles i en egen sluttkontroll før importen fullføres."}</ImportTip>
                  </>}
                  {section === "visibility" && active.candidate.type==="place" && active.candidate.fields.entity_type==="person"
                    && active.candidate.fields.is_public===true&&<button type="button" className="ghost-button" disabled={navigationDisabled}
                      data-review-field="is_public" onClick={()=>change({type:"FIELD",field:"is_public",mode:"VALUE",value:false})}>Behold personstedet privat</button>}
                  {section==="visibility"&&active.candidate.type==="link"&&
                    <ContactVisibility detail={active} disabled={navigationDisabled} change={change}/>}
                  {section === "image" && imageAllowed && <>
                    {!approvedImage&&<ImportTip>Bilde er valgfritt. Du kan godkjenne profilen uten bilde.</ImportTip>}
                    <ImportPrivateImagePanel key={`${imageKey}:${imageEpoch}`}
                      tenantId={tenantId} jobId={jobId} revision={revision} ordinal={active.review.ordinal} organizationId={organizationId}
                      blocked={disabled||!!afterSave} onState={acceptImage} onEditing={rememberImageEditing}/>
                    {imageEditing.dirty && !imageEditing.saving && <button type="button" className="ghost-button" onClick={()=>setImageEpoch(value=>value+1)}>
                      Forkast ulagret bildeendring
                    </button>}
                  </>}
                  {section === "image" && !imageAllowed && <p>Avklar hvilken aktør bildevalget tilhører først.</p>}
                  {section==="core" && active.candidate.type==="actor" && <ImportSiteSearch offers={offers} change={change}
                    key={`${tenantId}:${jobId}:${revision}:${activeOrdinal}`} disabled={navigationDisabled}
                    tenant={tenantId} job={jobId} detail={active} confirmedPublicName={confirmedPublicName}/>}
                  {problems.filter(problem => problem.dependency?.ordinal != null && !active.related_places.some(place=>place.ordinal===problem.dependency?.ordinal)).map(problem =>
                    <button type="button" key={problem.id} className="ghost-button" data-review-field={`dependency:${problem.dependency?.ordinal}`} disabled={navigationDisabled} onClick={() => jump(problem.dependency?.ordinal)}>Åpne tilknyttet kandidat</button>)}
                </div>}
              </div>;
            })}
            {active.card&&<>
              {active.card.contacts.length>0&&<h3>Kontaktpersoner</h3>}
              {active.card.contacts.map(pair=>
                <ContactCard key={pair.link.review.ordinal+":"+choiceEpoch} pair={pair} tenant={tenantId} writing={pending?.draftField} actor={candidateName(active)}
                  context={context} disabled={editingBlocked} locked={navigationDisabled} edit={editMember}
                  openActorVisibility={openActorVisibility}
                  drafts={drafts} stage={stage} remember={rememberChoice} error={fieldError}/>)}
              <div className="import-review-source">
                <strong>Godkjennes i utkastet</strong>
                <p>{candidateName(active)} · {plannedAction(active)}</p>
                {proposals&&<p className="meta">{proposals.included.length} forslag tas med i utkastet. Ingen nye modellkall.</p>}
                {active.related_places.map(p=><p key={p.ordinal}>{p.unresolved?p.unresolved+" · uavklart":p.selected?.name??p.catalog?.name??p.offer?.name??p.catalog_offer?.name??p.label} · {p.catalog_offer?"foreslått sted i utkast":p.catalog?"sted i utkast":p.offer?"foreslått sted":p.status==="SKIPPED"?"utelatt":"sted"}</p>)}
                {active.card.contacts.map(({person,link})=><p key={link.review.ordinal}>
                  {candidateName(person)} · {person.review.status==="SKIPPED"?"utelatt":plannedAction(person)}
                  {link.review.status==="SKIPPED"?" · tilknytning utelatt":link.link_preview&&
                   " · "+(link.link_preview.status==="ACTIVE"?"aktiv":"inaktiv")+" · "+(link.link_preview.visible?"synlig ved publisering":"skjult")}
                </p>)}
                <p className="meta">{research||Object.values(active.review.decisions.fields??{}).some(field=>field.model_source)
                  ?"Prøven endrer ingen CRM-profiler.":"CRM endres først ved fullføring."}</p>
              </div>
            </>}
            {queue&&active.candidate.type==="actor"&&
              <ImportSearchWindow progression={progression} onResearch={scope=>{
                const current=activeRef.current;
                if(!current?.card||offerScope(current)!==scope||current.card.research_status||current.card.research)return;
                const updated:ImportReviewDetail={...current,card:{...current.card,research_status:"PENDING"}};
                activeRef.current=updated;
                setActive(updated);
              }} controls={searchControls} onFields={setOffers} searchVisit={searchVisit} key={tenantId+":"+jobId+":"+active.analysis_id} tenant={tenantId} job={jobId} detail={active} queue={queue} disabled={navigationDisabled}
                change={change} onImage={()=>{if(!imageEditing.dirty&&!imageEditing.saving)setImageEpoch(n=>n+1);}}/>}
          </div>
          <footer className="import-review-actions">
            {skipReason !== null && <div className="actions">
              {!!active.card?.contacts.length&&<p>Tilknytninger og personer som bare hører til her, utelates. Personer med andre aktører beholder egne valg.</p>}
              <Field label="Begrunn utelatelsen"><input autoFocus value={skipReason} onChange={e => setSkipReason(e.target.value)} disabled={disabled}/></Field>
              <button type="button" className="ghost-button" disabled={disabled || !skipReason.trim()} onClick={() => decide("SKIP")}>Bekreft utelatelse</button>
              <button type="button" className="ghost-button" disabled={disabled} onClick={() => setSkipReason(null)}>Avbryt</button>
            </div>}
            <div className="actions">
              <button type="button" className="ghost-button" disabled={navigationDisabled || dependencyOrigin !== null} onClick={() => void move("previous")}>Forrige</button>
              <button type="button" className="ghost-button" disabled={navigationDisabled} onClick={() => setSkipReason("")}>Utelat</button>
              <button type="button" className="ghost-button" disabled={!!afterSave||navigationDisabled&&!canWait} onClick={() => afterDraft("LATER")}>{active.card?"Ta senere":"Uavklart"}</button>
              <button type="button" className="ghost-button" disabled={navigationDisabled || dependencyOrigin !== null} onClick={() => void move("next")}>Neste uten godkjenning</button>
              {active.review.status==="SKIPPED"&&<button type="button" className="ghost-button" disabled={navigationDisabled}
                onClick={()=>change({type:"UNRESOLVED"})}>Ta med igjen</button>}
              <button type="button" className="primary-button" disabled={!!afterSave||navigationDisabled&&!canWait || active.review.status === "SKIPPED"} onClick={() => afterDraft("APPROVE")}>{dependencyOrigin ? "Godkjenn og tilbake" : active.card?"Godkjenn og gå videre":"Godkjenn og neste"}</button>
            </div>
            <small className="meta">Option / Alt + ← → følger utvalget</small>
          </footer>
        </>}
      </article>

      <aside className="panel import-review-column" aria-label="Matcher og kilder">
        <h2>Matcher og kilder</h2>
        <div className="import-review-scroll">
          {active && <>
            <h3>Mulig CRM-match</h3>
            {!active.matches.length && <p>Ingen tilgjengelige treff.</p>}
            {active.matches.map(match => <div key={match.id} className="import-review-source">
              <strong>{match.label ?? "Eksisterende profil"}</strong>
              <p className="meta">{match.signals.map(signal => signalNames[signal] ?? "Støttesignal").join(" · ")}</p>
              {match.conflicts.includes("ORGANIZATION_NUMBER_MISMATCH") && <p>Ulikt organisasjonsnummer.</p>}
              {!match.profile&&<p className="meta">Du ser bare treffgrunnlaget her. CRM-kortet krever tilgang til profilen ved dette kontoret.</p>}
              {match.profile && <button type="button" className="ghost-button" onClick={() => setProfile(match)}>Åpne eksisterende CRM-kort</button>}
            </div>)}
            {profile?.profile && <section className="import-review-source" aria-label="CRM-kort">
              <h3>{profile.label}</h3>
              {Object.entries(profile.profile).filter(([, value]) => display(value)).map(([field, value]) =>
                <p key={field}>{fields[field] ?? field} · {display(value)}</p>)}
              <button type="button" className="ghost-button" onClick={() => setProfile(null)}>Lukk CRM-kort</button>
            </section>}
            <h3>Kilder</h3>
            {active.candidate.refs.length > 0 && <section className="import-review-source import-review-file" aria-label="Importfil">
              <strong>Importfil</strong>
              {(active.candidate.refs as {sheet: string; row: number}[]).slice(0, 12).map((ref, index) =>
                <p className="meta" key={index}>{ref.sheet}, rad {ref.row}</p>)}
              {active.candidate.refs.length>12&&<details><summary>{active.candidate.refs.length-12} flere kilderader</summary>
                {(active.candidate.refs as {sheet:string;row:number}[]).slice(12).map((ref,index)=><p className="meta" key={index}>{ref.sheet}, rad {ref.row}</p>)}
              </details>}
              {Object.entries(active.candidate.original_fields??{}).map(([field,value])=>
                <p key={field}><strong>{fields[field]??field} i kilden</strong> {value}</p>)}
            </section>}
            {active.sources.filter(source=>source.provider!=="BRREG").map(source => <section key={source.id} className="import-review-source import-review-source-offer"
              aria-label={source.provider==="BRREG"?"Brønnøysundregistrene":source.provider==="OFFICIAL"?"Offisiell nettside":"Modelltolkning"}>
              <strong>{source.provider==="BRREG"?"Brønnøysundregistrene":source.provider==="OFFICIAL"?"Offisiell nettside":"Modelltolkning"}</strong>
              {source.outcome&&<p className="meta">{sourceOutcomes[source.outcome]??"Oppslaget kan ikke brukes"}</p>}
              {/^[hH][tT][tT][pP][sS]?:\/\//.test(source.url) && <a href={source.url} target="_blank" rel="noreferrer">{source.url}</a>}
              {source.industry && <p className="meta">Registrert næring · {source.industry}</p>}
              {source.music?.map(url=><p key={url}>Musikk · {url}</p>)}
              {Boolean(source.music?.length) && <p className="meta">Aktørkortet har ikke eget felt for slike musikklenker.</p>}
              {Object.keys(source.fields).map(field=>
                <ImportSourceField key={field} detail={active} disabled={navigationDisabled} change={change}
                  source={source} field={field} label={fields[field]??field}/>)}
            </section>)}
            {active.review.problems.filter(problem => problem.severity === "ADVISORY").map(problem =>
              <p className="meta" key={problem.id}>{problemText(problem)}</p>)}
            <h3>Kildepolicy</h3><p className="meta">Kontroller treff mot originalkildene. KI-vurdering krever særskilt godkjent grunnlag. Profilen endres først ved fullføring.</p>
          </>}
        </div>
      </aside>
    </div>
  </section>;
}

function ContactVisibility({detail,disabled,change,openActorVisibility}:{
  detail:ImportReviewDetail;disabled:boolean;change:(command:ImportReviewCommand)=>Promise<boolean>;
  openActorVisibility?:()=>void;
}){
  const preview=detail.link_preview;
  if(!preview)return <p>Avklar person og aktør før du velger offentlig visning.</p>;
  const blocked=disabled||!!preview.problem&&preview.problem!=="CONTACT_CHANNEL_CONFLICT";
  const blocker=!preview.actor_published?"Aktøren er skjult.":preview.status!=="ACTIVE"?"Tilknytningen er inaktiv.":
    !preview.publish_person?"Kontaktpersonen er skjult på aktørsiden.":null;
  return <>
    {preview.problem&&<p role="alert">{preview.omitted_publications?.length
      ?"Filen ber om å vise en utelatt kontaktverdi.":problemNames[preview.problem]??"Kontroller kontaktverdiene."}</p>}
    {preview.problem==="CONTACT_CHANNEL_CHANGED"&&<button type="button" className="ghost-button"
      disabled={disabled} onClick={()=>change({type:"LINK_RESET"})}>Fjern utdaterte valg</button>}
    {preview.omitted_publications?.map(item=><button key={item.key} type="button" className="ghost-button" disabled={disabled}
      onClick={()=>change({type:"LINK_DISMISS",key:item.key})}>Se bort fra publiseringsvalget{item.value?" · "+item.value:""}</button>)}
    <PublicSwitch label={"Vis "+preview.person_name+" som kontaktperson hos "+preview.actor_name} checked={preview.publish_person}
      disabled={blocked} onChange={value=>void change({type:"FIELD",field:"publish_person",mode:"VALUE",value,expected_stamp:detail.crm_field_stamps.publish_person})}/>
    {blocker&&<p>{blocker} {!preview.actor_published&&openActorVisibility&&
      <button type="button" className="ghost-button" onClick={openActorVisibility}>Gå til aktørens synlighet</button>}</p>}
    {preview.channels.filter(channel=>!blocker||channel.selected||preview.problem==="CONTACT_CHANNEL_CONFLICT").map(channel=><PublicSwitch key={channel.key}
      label={"Vis "+(channel.type==="EMAIL"?"e-post":"telefon")+" · "+channel.value}
      disabled={blocked}
      checked={channel.selected} onChange={value=>void change({type:"LINK_CHANNEL",key:channel.key,public:value})}/>)}
    <div className="import-review-source">
      <strong>Slik vil det se ut ved publisering</strong>
      {preview.visible?<><p>{[preview.person_name,preview.title].filter(Boolean).join(" · ")}</p>
        {preview.public_contacts.map(c=><p key={c.type+c.value}>{c.value}</p>)}</>:
        <p>{preview.problem?"Avklar kontaktvalgene før forhåndsvisning.":"Kontaktpersonen vil ikke vises."}</p>}
    </div>
  </>;
}

function MemberSection({label,issue,children,preventClose=false}:{
  label:string;issue:boolean;children:React.ReactNode;preventClose?:boolean;
}){
  const [open,setOpen]=useState(issue);
  useEffect(()=>{if(issue)setOpen(true);},[issue]);
  return <div className="import-review-section">
    <div className="import-review-section-heading">
      <span className="import-review-section-icon"><EditorIcon name="people"/></span>
      <button className="import-review-section-toggle" type="button" aria-expanded={open}
        disabled={open&&preventClose} onClick={()=>setOpen(value=>!value)}>
        <span>{label}</span><span aria-hidden="true">{open?"⌄":"›"}</span>
      </button>
    </div>
    <div hidden={!open}>{children}</div>
  </div>;
}

function ContactCard({pair,tenant,actor,writing,context,disabled,locked,edit,drafts,stage,remember,error,openActorVisibility}:{
  pair:NonNullable<ImportReviewDetail["card"]>["contacts"][number];tenant:number;actor:string;writing?:string;context:ImportV2Context;
  openActorVisibility:()=>void;
  disabled:boolean;locked:boolean;edit:(row:ImportReviewDetail,command:ImportReviewCommand)=>Promise<boolean>;
  drafts:Record<string,FieldDraft>;stage:(key:string,entry:Omit<FieldDraft,"ordinal">|null,ordinal:number)=>void;
  remember:(key:string,dirty:boolean,saving:boolean)=>void;error?:{field:string;message:string;ordinal:number};
}){
  const {person,link,also_at}=pair;
  const preview=link.link_preview;
  const [choosingPlace,setChoosingPlace]=useState(false);
  const name=candidateName(person);
  const personEdit=(c:ImportReviewCommand)=>edit(person,c);
  const linkEdit=(c:ImportReviewCommand)=>edit(link,c);
  const issues=remaining(person);
  const pendingLink=remaining(link);
  const rememberPerson=useCallback((key:string,dirty:boolean,saving:boolean)=>{
    setChoosingPlace(dirty||saving);
    remember(person.review.ordinal+":"+key,dirty,saving);
  },[remember,person.review.ordinal]);
  const render=(row:ImportReviewDetail,field:string)=>{
    const key=row.review.ordinal+":"+field;
    return <ReviewField key={key} detail={row} field={field} context={context} disabled={disabled}
      choosingDisabled={locked} draft={drafts[key]} writing={writing===key} error={error?.ordinal===row.review.ordinal&&error?.field===field?error.message:undefined}
      change={row===person?personEdit:linkEdit} stage={(_,entry)=>stage(key,entry,row.review.ordinal)}/>;
  };
  const emails=preview?.channels.filter(c=>c.type==="EMAIL")??[];
  const flags=preview?.preferred_keys??[];
  const selectedEmails=emails.filter(c=>flags.includes(c.key)).map(c=>c.value);
  return <section className="import-review-section" data-member={person.review.ordinal} tabIndex={-1} aria-label={name}>
    <div className="import-review-fields">
      <h3>{name}</h3>
      <p className="meta">Kontaktperson hos {actor}</p>
      <strong>{profileStatus(person)}</strong>
      {also_at.length>0&&<p>Endringer på personen gjelder også {also_at.join(", ")}. Tittel og kontaktvalg gjelder bare her.</p>}

      {person.related_places.map(p=><span key={p.ordinal}>{p.unresolved?p.unresolved+" · uavklart":p.selected?.name??p.catalog?.name??p.offer?.name??p.catalog_offer?.name??p.label}{p.catalog_offer?" · foreslått sted i utkast":p.catalog?" · sted i utkast":p.offer?" · foreslått sted":""}</span>)}
      {issues.map(p=><p key={p.id} className="form-error">{problemText(p)}</p>)}
      {person.review.status==="SKIPPED"&&<button className="ghost-button" type="button" disabled={locked}
        onClick={()=>personEdit({type:"UNRESOLVED"})}>Ta med personen igjen</button>}
      <div data-member={link.review.ordinal}>{render(link,"title")}</div>
      <strong>Kontaktopplysninger</strong>
      <ReviewContactChoices detail={person} context={context} change={personEdit} disabled={disabled}
        locked={locked} drafts={drafts} stage={stage} writing={writing}/>
      {preview&&emails.length>0&&<details>
        <summary>Velg e-post for {preview.actor_name}{selectedEmails.length>0&&" · "+selectedEmails.join(", ")}</summary>
        <fieldset disabled={locked||!!preview.problem}>
          <legend className="meta">Valgfritt for dette kontoret. Primæradresse og offentlig visning velges separat.</legend>
          {emails.map(c=><div key={c.key}><label><input type="checkbox" checked={flags.includes(c.key)}
            onChange={e=>linkEdit({type:"LINK_EMAIL",keys:e.target.checked?[...flags,c.key]:flags.filter(key=>key!==c.key),expected_stamp:preview.email_stamp})}/> {c.value}</label></div>)}
        </fieldset>
      </details>}
      <MemberSection label="Identitet og personopplysninger" preventClose={choosingPlace}
        issue={issues.some(p=>p.section!=="classification")||error?.ordinal===person.review.ordinal}>
        <div className="import-identity-actions">
          <ProfileMatches key={person.review.revision} detail={person} disabled={locked} change={personEdit}/>
          {(person.matches.length>0||!person.proposed_identity)&&<button className="ghost-button" type="button" disabled={locked}
            aria-pressed={person.review.decisions.identity?.mode==="CREATE"}
            onClick={()=>personEdit({type:"IDENTITY",mode:"CREATE",target_id:null,target_stamp:null})}>Dette er en annen person</button>}
        </div>
        {render(person,"full_name")}

        <ImportProfilePlaces detail={person} tenantId={tenant} change={personEdit} onEditing={rememberPerson} disabled={locked&&!choosingPlace}/>
        {["website",...socialFields].map(k=>render(person,k))}
      </MemberSection>
      <MemberSection label="Kategorier, tags og internt notat" issue={issues.some(p=>p.section==="classification")||
        (error?.ordinal===person.review.ordinal&&sectionFields.classification.includes(error.field))}>
        {sectionFields.classification.map(k=>render(person,k))}
      </MemberSection>
      <div className="import-review-fields" tabIndex={-1}>
        {link.review.status==="SKIPPED"&&<button type="button" className="ghost-button" disabled={locked}
          onClick={()=>linkEdit({type:"UNRESOLVED"})}>Ta med tilknytningen igjen</button>}
        {pendingLink.map(p=><p key={p.id} className="form-error">{problemText(p)}</p>)}
        {preview&&<>
          {["status","publish_person"].filter(key=>pendingLink.some(p=>p.field===key)).map(key=>render(link,key))}
          <PublicSwitch label="Aktiv tilknytning" checked={preview.status==="ACTIVE"} disabled={locked}
            hint={preview.existing?undefined:"Ny tilknytning godkjennes sammen med kortet."}
            onChange={active=>void linkEdit({type:"FIELD",field:"status",mode:"VALUE",value:active?"ACTIVE":"INACTIVE",expected_stamp:link.crm_field_stamps.status})}/>
        </>}
        <MemberSection label={"Offentlig synlighet · "+(preview?.visible?"Synlig ved publisering":"Skjult")} issue={pendingLink.length>0}>
          <ContactVisibility detail={link} disabled={locked} change={linkEdit} openActorVisibility={openActorVisibility}/>
        </MemberSection>
      </div>
    </div>
  </section>;
}

function ReviewField({offers,proposals,detail, field, context, disabled, choosingDisabled, draft, change, stage, error, writing}: {
  offers?:FieldOffers; proposals?:ResearchSelection; error?:string; writing:boolean;
  detail: ImportReviewDetail; field: string; context:ImportV2Context; disabled: boolean; draft?:FieldDraft;
  choosingDisabled:boolean;
  change: (command: ImportReviewCommand) => Promise<boolean>; stage:(field:string,entry:Omit<FieldDraft,"ordinal">|null)=>void;
}) {
  const value = detail.candidate.fields[field];
  const conflicts = detail.candidate.conflicts[field] ?? [];
  const decision = detail.review.decisions.fields?.[field];
  const existing = existingValue(detail,field);
  const booleanField = ["is_published","publish_phone","publish_person","is_primary","is_public"].includes(field);
  const category = proposals?.category??importCategorySlug(selectedValue(detail,"category"));
  const parentLocked=field==="category"&&!!proposals?.lockParent;
  const isTag = field==="editorial_tags" || field==="internal_tags";
  const tagRule = isTag && detail.candidate.tag_rule_fields?.includes(field);
  const confirmClear = isTag && detail.review.problems.some(p=>p.code==="TAG_CLEAR_REQUIRES_CONFIRMATION" && p.field===field);
  const expected_stamp = detail.crm_field_stamps[field];
  const alternative=!draft&&!decision&&detail.card?.research?.alternatives?.[field];
  const choice=proposals?.choices[field];
  const shown=choice?.included||choice?.preview;
  const effective = shown?choice.offer.value:selectedValue(detail,field);
  const researchEdit=draft?.command.research_edit??(shown&&attributedEdits.has(field)&&detail.card?.research&&!draft?
    {stamp:detail.card.research.stamp,...(choice.pick!==undefined?{index:choice.pick}:{})}:undefined);
  const reason=proposals&&!choice&&!draft&&!decision&&!display(effective)?detail.card?.research?.abstentions[field]:undefined;
  const text = isTag ? formatTagInput(Array.isArray(effective)?effective:display(effective).split(";").map(t=>t.trim()).filter(Boolean)) : display(effective);
  const [typed,setTyped]=useState<string|null>(null);
  const proposal=field==="website"&&!choice&&!decision&&!existing&&!text&&!conflicts.length?
    detail.sources.find(source=>source.provider==="BRREG"&&source.fields.website):undefined;
  const options: [string,string][] | undefined = booleanField ? [["true","Ja"],["false","Nei"]]
    : field==="category" ? Object.entries(context.contract?.categories??{})
    : field==="subcategory" ? (context.contract?.subcategories?.[String(category)]??[]).map(label=>[label,label])
    : field==="status" ? [["ACTIVE","Aktiv"],["INACTIVE","Sluttet"]]
    : undefined;
  const apply = (value:unknown) => change({type:"FIELD",field,mode:"VALUE",value,expected_stamp,
    ...(researchEdit?{research_edit:researchEdit}:{})});
  const selected = field==="category" && category ? category : typeof effective==="boolean" ? String(effective) : display(effective);
  const reviewAgain = decision && detail.review.problems.some(problem=>problem.code==="CRM_FIELD_CONTEXT_CHANGED" && problem.field===field);
  const confirm = () => {
    if (!decision) return;
    if(decision.model_id!==undefined)void change({type:"MODEL_SOURCE",source_id:decision.model_id,field,expected_stamp});
    else if(decision.official_id!==undefined)void change({type:"OFFICIAL_SOURCE",source_id:decision.official_id,field,expected_stamp});
    else if (decision.source_id !== undefined) void change({type:"SOURCE",source_id:decision.source_id,field,expected_stamp});
    else if (decision.mode === "VALUE") void apply(decision.value);
    else void change({type:"FIELD",field,mode:decision.mode,index:decision.index??null,expected_stamp});
  };
  return <div className="import-review-field">
    {field==="phone_country" ? <ImportCountry review label={fields[field]} context={context}
      value={decision?.mode==="KEEP"?"":selected} disabled={choosingDisabled}
      onChange={next=>next?apply(next):change({type:"FIELD",field,mode:"KEEP",index:null,expected_stamp})}/> :
    booleanField&&field!=="is_primary"?
      <PublicSwitch label={({is_published:"Vis "+candidateName(detail)+" offentlig",publish_phone:"Vis telefon offentlig",publish_person:"Vis personen offentlig hos aktøren",is_public:"Vis sted offentlig"} as Record<string,string>)[field]}
        checked={effective===true} disabled={choosingDisabled} onChange={next=>void apply(next)}
        hint={field==="is_published"?(detail.model_trial?"Kun forhåndsvisning i denne prøven.":"Publiser aktørsiden med offisielle kontaktopplysninger."):"Gjelder når aktøren er offentlig."}/>:
    <Field label={field==="name"?"Aktørnavn":field==="title"&&detail.link_preview?"Tittel hos "+detail.link_preview.actor_name:fields[field] ?? field} error={error}>{options
      ? <select data-review-field={field} disabled={choosingDisabled||parentLocked||(field==="subcategory"&&!options.length)} value={selected} onChange={event=>{
        const option=event.target.value;
        if(option) apply(booleanField ? option==="true" : option);
      }}>
        <option value="">Velg</option>
        {selected&&!options.some(([key])=>key===selected)&&<option value={selected} disabled>Bevart verdi · {selected}</option>}
        {options.map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select>
      : <input data-review-field={field} value={typed??draft?.text??text} readOnly={disabled}
        placeholder={proposal?String(proposal.fields.website):undefined} onBlur={()=>setTyped(null)} maxLength={field==="tenant_note"||field==="description"?4000:field==="website"?2048:socialFields.includes(field)?200:255}
        onChange={event=>{
          const next=event.target.value;
          if(isTag)setTyped(next);
          if(!next.trim()&&optionalText.has(field)){
            // A write in flight may still commit, even when the old screen was empty.
            const omit=writing||!!detail.card?.discovery||!!display(existing)||!!detail.card?.research?.fields[field]||decision?.mode==="VALUE"||decision?.mode==="IMPORT"||
              decision?.mode==="SOURCE_OPTION"||!!display(value)||!!choice?.included||conflicts.length>0;
            stage(field,omit?{text:"",command:{type:"FIELD",field,mode:"KEEP",index:null,expected_stamp}}:null);
            return;
          }
          if(!next&&choice?.included&&!writing){choice.toggle();return;}
          stage(field,next === text&&!writing ? null : {text:next,command:{type:"FIELD",field,mode:"VALUE",expected_stamp,
            ...(researchEdit?{research_edit:researchEdit}:{}),value:isTag?parseTagInput(next):next}});
        }}/>}
    </Field>}
    {draft&&!writing&&<button type="button" className="ghost-button" disabled={disabled}
      onClick={()=>{setTyped(null);stage(field,null);}}>Angre endring</button>}
    {field==="email"&&decision?.mode==="KEEP"&&!draft&&display(existing)&&<small>Beholder e-post i CRM</small>}
    {parentLocked&&!choice&&<small className="meta">Velg bort underkategorien før du endrer hovedkategori.</small>}
    {choice&&<ResearchChoice choice={choice} disabled={choosingDisabled}/>}
    {alternative&&<ResearchAlternative offer={alternative} field={field} disabled={choosingDisabled}
      choose={()=>void change({type:"RESEARCH_ALTERNATIVE",field,stamp:detail.card?.research?.stamp})}/>}
    {!draft&&(decision?.model_id!==undefined||decision?.model_edited)&&(field==="website"||socialFields.includes(field))&&<ResearchLink field={field} value={decision.value}/>}
    {reason&&<small className="meta">{reason}</small>}
    {proposals&&((draft&&draft.command.mode!=="KEEP")||decision?.mode==="VALUE"&&decision.model_id===undefined&&decision.official_id===undefined&&
      decision.source_id===undefined)&&<small className="meta">Manuelt endret</small>}
    {isTag&&<small className="meta">{field==="internal_tags"?"Skill interne tags med komma":"Skill tags med komma"}</small>}
    {proposal&&!draft&&<div className="actions">
      <button type="button" className="ghost-button" disabled={choosingDisabled}
        onClick={()=>change({type:"SOURCE",field,source_id:proposal.id,expected_stamp})}>Bruk foreslått nettside</button>
      <button type="button" className="ghost-button" disabled={choosingDisabled}
        onClick={()=>change({type:"FIELD",field,mode:"KEEP",index:null,expected_stamp})}>Avvis forslag</button>
    </div>}
    {decision?.model_source&&decision.model_urls?.length?<small className="meta">{decision.model_edited?"Kilde til opprinnelig forslag · ":"Valgt fra "}
      <ResearchSources provider={decision.model_source} urls={decision.model_urls}/></small>:
    decision?.model_id!==undefined&&<span className="meta">Valgt fra KI-vurdert kilde
      {decision.model_url?.startsWith("https://")&&<> · <a href={decision.model_url} target="_blank" rel="noreferrer">Se kilde</a></>}
    </span>}
    {!draft&&!parentLocked&&detail.candidate.type==="actor"&&<FieldSuggestions detail={detail} field={field} offers={offers} proposed={choice?.offer.value}
      disabled={choosingDisabled} change={change}/>}
    {isTag&&draft&&!parseTagInput(draft.text).length&&<small>Fjerner valgte merker ved fullføring.</small>}
    <div className="import-review-values">
      {display(existing)&&<p className="meta"><strong>I CRM</strong> {display(existing)}</p>}
      {display(value)&&(display(existing)||decision||draft||detail.candidate.original_fields?.[field])&&<p className="meta">
        <strong>{tagRule?"Etter jobbregel":"Fra kilden"}</strong> {tagRule?display(value):detail.candidate.original_fields?.[field]??display(value)}</p>}
    </div>
    <div className="actions">
      {draft && draft.command.expected_stamp!==expected_stamp &&
        <button type="button" className="ghost-button" disabled={disabled} data-review-field={field}
          onClick={()=>stage(field,{text:draft.text,command:{...draft.command,expected_stamp}})}>Bekreft utkast mot vist CRM-verdi</button>}
      {!draft && reviewAgain && (decision.model_source?<small className="meta">Rediger verdien eller behold opplysningen i CRM.</small>:
        <button type="button" className="ghost-button" disabled={choosingDisabled}
          data-review-field={field} onClick={confirm}>Bekreft valget mot vist CRM-verdi</button>)}
      {conflicts.map((item, index) => <button key={index} type="button" className="ghost-button" data-review-field={field}
        disabled={choosingDisabled} aria-pressed={decision?.mode === "SOURCE_OPTION" && decision.index === index}
        onClick={() => change({type: "FIELD", field, mode: "SOURCE_OPTION", index,expected_stamp})}>{display(item)}</button>)}
      {!parentLocked&&display(value) && (display(existing)||decision||draft) && field!=="publish_phone" && field!=="tenant_note" && <button type="button" className="ghost-button" data-review-field={field} disabled={choosingDisabled}
        aria-pressed={decision?.mode === "IMPORT"} onClick={() => change({type: "FIELD", field, mode: "IMPORT", index: null,expected_stamp})}>{tagRule?"Bruk merker etter jobbregel":"Bruk kildeverdi"}</button>}
      {!draft&&confirmClear&&<button type="button" className="ghost-button" data-review-field={field}
        disabled={choosingDisabled} onClick={()=>change({type:"FIELD",field,mode:"VALUE",value:[],expected_stamp,confirm_clear:true})}>
          Fjern alle {field==="internal_tags"?"interne":"redaksjonelle"} tags ved fullføring</button>}
      {!parentLocked&&((decision&&decision.mode!=="KEEP")||(!decision&&optionalText.has(field)&&!!display(value))||conflicts.length>0||detail.review.problems.some(issue=>issue.field===field))&&
      <button type="button" className="ghost-button" data-review-field={field} disabled={draft&&optionalText.has(field)?disabled:choosingDisabled}
        aria-pressed={decision?.mode === "KEEP"} onClick={() => {
          const command={type:"FIELD",field,mode:"KEEP",index:null,expected_stamp};
          if(draft)stage(field,{text:"",command});
          else void change(command);
        }}>{booleanField?"Angre endring":display(existing)?"Behold eksisterende":isTag?"Angre endring":"Utelat feltet"}</button>}
    </div>
  </div>;
}

// A provider can offer alternatives but cannot change the draft by arriving late.
function FieldSuggestions({detail,field,offers,proposed,disabled,change}:{
  detail:ImportReviewDetail;field:string;offers?:FieldOffers;proposed?:string|string[];disabled:boolean;
  change:(command:ImportReviewCommand)=>Promise<boolean>;
}){
  const results=offers?.scope===offerScope(detail)?offers.results:[];
  const decision=detail.review.decisions.fields?.[field];
  if(decision)return null;
  const values=new Map<string,{label:string;url?:string;command?:ImportReviewCommand}>();
  const use=(value:string,label:string,type:string,id:number,url?:string)=>{
    if(!value||values.has(value)||value===selectedValue(detail,field)||value===proposed)return;
    values.set(value,{label,url,command:{type,field,source_id:id,expected_stamp:detail.crm_field_stamps[field]}});
  };
  for(const source of detail.sources){
    if(source.provider==="OFFICIAL")use(source.fields[field],"Offisiell nettside","SOURCE",source.id,source.url);
  }
  for(const source of detail.official_site?.sources??[])
    use(source.fields[field],"Bekreftet nettside","OFFICIAL_SOURCE",source.id,source.url);
  for(const result of results){
    for(const source of result.sources??[]){
      if(source.provider==="MODEL"&&result.selectable){
        if(field==="subcategory"&&importCategorySlug(source.fields.category)!==importCategorySlug(selectedValue(detail,"category")))continue;
        use(source.fields[field],"OpenAI · valgt fra klarert kilde","MODEL_SOURCE",source.id,source.url);
      }
      if(source.provider==="OFFICIAL")use(source.fields[field],"Bekreftet nettside","OFFICIAL_SOURCE",source.id,source.url);
    }
    for(const hit of result.hits??[]){
      const value=field==="org_number"?hit.org_number:field==="website"?hit.website_url:undefined;
      if(value&&!values.has(value)&&value!==selectedValue(detail,field)&&value!==proposed)
        values.set(value,{label:"Brønnøysundregistrene · "+hit.name,command:{type:"FIELD",mode:"VALUE",field,value,
          expected_stamp:detail.crm_field_stamps[field]}});
    }
    for(const item of result.domains??[]){
      const socials:Record<string,string>={"instagram.com":"instagram_url","facebook.com":"facebook_url",
        "linkedin.com":"linkedin_url","youtube.com":"youtube_url","tiktok.com":"tiktok_url"};
      const target=item.url?socials[item.domain]:"website";
      if(target!==field)continue;
      const value=item.url||item.domain;
      if(!values.has(value))values.set(value,{label:"Kun til kontroll · Brave. Kontroller i en uavhengig kilde."});
    }
  }
  const rows=Array.from(values,([value,{label,url,command}])=>
    <div className="import-review-source-value" key={value}>
      <small className="meta">{label} {url&&<a href={url} target="_blank" rel="noreferrer">Se kilde</a>}</small>
      <p>{value}</p>
      {command&&<button type="button" disabled={disabled} className="ghost-button"
        onClick={()=>void change(command)}>Bruk i {fields[field]}</button>}
    </div>);
  return <>{rows[0]}{rows.length>1&&<details><summary>Vis alternativer</summary>{rows.slice(1)}</details>}</>;
}
