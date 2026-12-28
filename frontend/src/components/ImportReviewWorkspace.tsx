import {formatTagInput,parseTagInput} from "../tagInput";
import {PublicSwitch} from "./PublicSwitch";
import {ImportProfilePlaces,ImportPlaceVisibility} from "./ImportProfilePlaces";
import {ImportBrregOffer} from "./ImportBrregOffer";
import {importCategorySlug} from "../editorTaxonomy";
import {ImportSiteSearch} from "./ImportSiteSearch";
import {ImportCountry} from "./ImportCountry";
import {useCallback, useEffect, useLayoutEffect, useRef, useState} from "react";
import type {ManagedForm} from "../pages/ManagedProfilesPage";
import {
  ApiError, getImportReviewDetail, getImportReviewQueue, readBackImportReview, saveImportReview,
  getImportImageState, importImagePreview,
  type ImportReviewCommand, type ImportReviewDetail, type ImportReviewFilter,
  type ImportReviewProblem, type ImportReviewQueue, type ImportReviewReceipt, type ImportReviewWrite, type ImportImageState, type ImportV2Context,
} from "../api";
import {ImportTip} from "./ImportTip";
import {Field} from "./Field";
import {EditorIcon} from "./EditorIcon";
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
  relationships: ["role", "title", "status"], places: ["original_place_value", "country_code", "region", "municipality", "locality", "is_primary"],
  classification: ["category", "subcategory", "editorial_tags", "internal_tags", "tenant_note"],
  visibility: ["is_published", "publish_phone", "publish_person", "is_public"], sources: socialFields,
};
const editableFields: Record<string, string[]> = {
  actor: ["name","org_number","email","phone","phone_country","description","category","subcategory","editorial_tags","internal_tags","tenant_note","is_published","publish_phone","website",...socialFields],
  person: ["full_name","category","subcategory","editorial_tags","internal_tags","tenant_note"],
  link: ["role","title","status","publish_person"],
  place: ["is_primary","is_public"],
};
const sectionOrder: Record<string, string[]> = {
  actor: ["identity", "core", "sources", "places", "office", "classification", "image", "visibility"],
  person: ["identity", "contacts", "places", "office", "classification"],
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
  PHONE_COUNTRY_REQUIRED: "Velg telefonland", INVALID_PHONE: "Kontroller telefonnummer", PLACE_REQUIRES_CHOICE: "Bekreft sted",
  DEPENDENCY_REQUIRED: "Avklar tilknyttet kandidat", DEPENDENCY_CHANGED: "Kontroller endret tilknytning",
  DEPENDENCY_EXCLUDED: "Tilknyttet kandidat er utelatt", INVALID_REFERENCE: "Kontroller referansen til en annen kandidat",
  INVALID_BOOLEAN: "Velg Ja eller Nei", NAME_REQUIRES_REVIEW: "Kontroller navn", CONFLICTING_SOURCE_VALUES: "Velg riktig verdi",
  SOURCE_CONFLICT: "Kildene ga motstridende forslag", SOURCE_LOOKUP_FAILED: "Kildeoppslaget feilet",
  SOURCE_INVALID_RESPONSE: "Kilden svarte med uventede data", SOURCE_UNAVAILABLE: "Kilden var utilgjengelig",
  CONTACT_CONTEXT_CHANGED: "Kontakten er endret i CRM", CONTACT_CHANNEL_UNAVAILABLE: "Velg en tilgjengelig kontaktkanal",
  CONTACT_CHANNEL_CHANGED: "Kontroller endret offentlig kontaktkanal",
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
  NAME: "Navn", ORGANIZATION_NUMBER: "Organisasjonsnummer", PLACE_CONTEXT: "Sted",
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
type SaveState = "ready" | "draft" | "saving" | "saved" | "failed" | "unknown" | "stale";
type Pending = {ordinal: number; request: ImportReviewWrite; advance: boolean; draftField?: string};
type FieldDraft = {ordinal: number; text: string; command: ImportReviewCommand};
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

export function ImportReviewWorkspace({tenantId, jobId, revision, office, jobName, position, context, register, onBack, onFinal, onRemap, editingPlan}: {
  tenantId: number; jobId: number; revision: number; office: string; jobName?: string; position: ImportReviewPosition;
  register: (form: ManagedForm | null) => void; onBack: () => void; onRemap?:()=>void; onFinal?:()=>void; editingPlan?:boolean; context:ImportV2Context;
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
  const [fieldError,setFieldError]=useState<{field:string;message:string}>();
  const [diagnostic,setDiagnostic]=useState("");
  const [saveState, setSaveState] = useState<SaveState>("ready");
  const [pending, setPending] = useState<Pending | null>(null);
  const [drafts, setDrafts] = useState<Record<string, FieldDraft>>({});
  const draftBuffer = useRef(drafts);
  const draft = Object.keys(drafts).length > 0;
  const updateDrafts = (next: Record<string, FieldDraft>) => {
    draftBuffer.current = next;
    setDrafts(next);
  };
  const [dependencyOrigin, setDependencyOrigin] = useState<{ordinal:number;label:string} | null>(null);
  const [skipReason, setSkipReason] = useState<string | null>(null);
  const [profile, setProfile] = useState<ImportReviewDetail["matches"][number] | null>(null);
  const [imageState, setImageState] = useState<{key:string;state:ImportImageState} | null>(null);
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
  const imageKey = `${activeOrdinal}:${organizationId}`;
  const acceptImage = useCallback((state:ImportImageState) => setImageState({key:imageKey,state}),[imageKey]);
  useEffect(()=>{
    if (!imageAllowed || activeOrdinal === null) return;
    const controller = new AbortController();
    void getImportImageState(tenantId,jobId,activeOrdinal,{revision,organization_id:organizationId},controller.signal)
      .then(result=>{if(!controller.signal.aborted) acceptImage(result);}).catch(()=>{});
    return ()=>controller.abort();
  },[tenantId,jobId,revision,activeOrdinal,organizationId,imageAllowed,acceptImage]);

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

  const select = useCallback(async (ordinal: number, options: {rememberOld?: boolean;reload?:boolean;afterWrite?:boolean} = {}) => {
    if (!options.afterWrite && (options.reload ? saving.current : !canLeaveCandidate())) return;
    if(!options.reload&&(loadingOrdinal.current===ordinal||activeRef.current?.review.ordinal===ordinal))return;
    if (options.rememberOld !== false) remember();
    loadingOrdinal.current=ordinal;
    setLoadingCandidate(true);
    const sequence = ++requestSequence.current;
    try {
      const result = await getImportReviewDetail(tenantId, jobId, revision, ordinal);
      if (requestSequence.current !== sequence) return;
      position.ordinal = ordinal;
      restoringFocus.current = ordinal;
      const directPlace = ["actor","person"].includes(result.candidate.type)
        && (result.related_places.some(row=>row.options?.length) || !result.related_places.length&&result.place_available);
      setOpened(position.candidates[ordinal]?.sections ?? (directPlace?["places"]:[]));
      activeRef.current = result;
      setActive(result);
      setFieldError(undefined);
      setDiagnostic("");
      setError(Object.keys(draftBuffer.current).length?"Ny revisjon hentet. Kontroller teksten din før du lagrer den på nytt.":"");
      setSaveState(Object.keys(draftBuffer.current).length ? "failed" : "ready");
      setSkipReason(null);
      setProfile(null);
    } catch {
      if (requestSequence.current === sequence) setError("Kandidaten kunne ikke åpnes. Kontroller lagret analyse og tilgangen din.");
    } finally {
      if(requestSequence.current===sequence) {
        loadingOrdinal.current=null;
        setLoadingCandidate(false);
      }
    }
  }, [tenantId, jobId, revision, position, remember, canLeaveCandidate]);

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
        await select(result.rows.find(row => row.ordinal === position.ordinal)?.ordinal ?? result.rows[0].ordinal, {rememberOld: false});
      }
      return result;
    } catch {
      if (!options.signal?.aborted&&version===queueRequest.current) setError("Kunne ikke hente gjennomgangskøen.");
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

  const required = active?.review.problems.filter(problem => problem.severity !== "ADVISORY") ?? [];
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
    await select(destination, {rememberOld: false});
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
    activeRef.current = receipt;
    setActive(receipt);
    setPending(null);
    if (operation.draftField && draftBuffer.current[operation.draftField]?.command === operation.request.command) {
      const next = {...draftBuffer.current};
      delete next[operation.draftField];
      updateDrafts(next);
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

  async function reconcile(operation: Pending) {
    setSaveState("saving");
    try {
      const receipt = await readBackImportReview(tenantId, jobId, revision, operation.ordinal, operation.request.operation_id);
      if (receipt.committed) return confirmed(receipt, operation);
      setSaveState("failed");
      setError("Serveren har ingen kvittering for dette valget. Du kan kontrollere eller prøve samme operasjon på nytt.");
    } catch (err) {
      setSaveState("unknown");
      if(err instanceof ApiError && [401,403].includes(err.status)){
        setError("Kontroller Editor-innloggingen og tilgangen i en annen fane. Hent deretter serverkvitteringen her.");
        return false;
      }
      setError("Lagringsutfallet er ukjent. Kontroller serverkvitteringen før du går videre.");
    }
    return false;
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
      if (data?.problems?.length) {
        setActive(current => current ? {...current, review: {...current.review, problems: data.problems ?? []}} : null);
        focusProblem(data.problems.find(problem => problem.severity !== "ADVISORY") ?? data.problems[0]);
        setSaveState("ready");
        setError("Avklar nødvendige valg før du godkjenner.");
      } else {
        const stale = code==="STALE_REVISION" || code==="REVIEW_ANALYSIS_REQUIRED" || code==="OPERATION_CONTENT_CONFLICT";
        const newer=operation.draftField && draftBuffer.current[operation.draftField]?.command!==command;
        if(newer && failure.status===400 && !stale){
          setSaveState("draft");
          return false;
        }
        setSaveState(stale ? "stale" : "failed");
        if(stale) setError(code==="REVIEW_ANALYSIS_REQUIRED"?"Analysen er endret. Åpne siste analyse fra importoversikten.":"En nyere revisjon finnes. Hent det lagrede valget før ny redigering.");
        else if(failure.status===401||code==="EDITOR_SESSION_REQUIRED")
          setError("Logg inn i Editor i en annen fane. Kom tilbake hit og prøv å lagre igjen. Teksten er beholdt.");
        else if(failure.status===403||failure.status===404)
          setError("Du mangler tilgang. Kontroller aktivt Musikkontor og rettigheter i Editor før du prøver igjen.");
        else if(code==="IMPORT_FILE_UNAVAILABLE")setError("Importkilden er ikke tilgjengelig. Kontakt driftsansvarlig.");
        else if(command.type==="FIELD"&&field){
          const message=field==="website"?"Skriv hele nettadressen, for eksempel https://eksempel.no":
            field==="email"?"Skriv en gyldig e-postadresse.":field==="org_number"?"Kontroller organisasjonsnummeret. Bruk ni siffer.":
            "Kontroller "+(fields[field]??"feltet").toLocaleLowerCase("nb")+".";
          setFieldError({field,message});
          setError((fields[field]??"Feltet")+" er ikke lagret. Rett feltet før du går videre.");
          const section=Object.keys(sectionFields).find(key=>sectionFields[key].includes(field));
          if(section)setOpened(list=>list.includes(section)?list:[...list,section]);
          requestAnimationFrame(()=>{
            if(activeRef.current?.review.ordinal!==operation.ordinal)return;
            const control=candidateBody.current?.querySelector<HTMLElement>(`[data-review-field="${field}"]`);
            control?.focus({preventScroll:true});
            control?.scrollIntoView?.({block:"center",inline:"nearest"});
          });
        } else if(command.type.includes("PLACE"))setError(problemNames[code]??"Velg riktig sted på nytt. Kontroller kommune og fylke.");
        else if(command.type==="CONTACT")setError("Kontroller e-post eller telefonnummer og telefonland før du prøver igjen.");
        else setError(problemNames[code]??"Valget er ikke lagret. Kontroller opplysningene og prøv igjen.");
      }
      return false;
    } finally {
      saving.current = false;
    }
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
      const current = activeRef.current;
      if (!current || entry.ordinal !== current.review.ordinal || saving.current || pending || saveState === "stale") return false;
      if (entry.command.expected_stamp !== current.crm_field_stamps[field]) {
        setSaveState("failed");
        setError("Feltgrunnlaget er endret. Kontroller den viste CRM-verdien og bekreft feltvalget.");
        return false;
      }
      const saved = await send({ordinal:current.review.ordinal,advance:false,draftField:field,request:{
        revision,expected_revision:current.review.revision,operation_id:crypto.randomUUID(),command:entry.command,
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
  function stage(field:string, entry:Omit<FieldDraft,"ordinal">|null) {
    if (activeOrdinal === null || activeRef.current?.review.ordinal !== activeOrdinal || loadingOrdinal.current!==null) return;
    const next = {...draftBuffer.current};
    if (entry) next[field] = {...entry,ordinal:activeOrdinal};
    else delete next[field];
    updateDrafts(next);
    if(saving.current)return;
    setFieldError(undefined);
    setDiagnostic("");
    setError("");
    setSaveState(Object.keys(next).length ? "draft" : "ready");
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
  const advice=queue?.office_advice;
  const officeGroups=advice?.groups??[];
  const allCount=queue?Object.values(queue.candidate_groups).reduce((a,b)=>a+b,0):0;
  const necessarySections = active ? [...new Set([...sectionOrder[active.candidate.type], ...required.map(item => item.section)])]
    .filter(section=>!(section==="visibility"&&active.candidate.type==="person")
      &&(section!=="sources"||required.some(p=>p.section==="sources")||socialFields.some(field=>
        active.sources.some(source=>source.fields[field])||active.review.decisions.fields?.[field]))) : [];
  const userState = saveState === "saving" || choiceSaving ? "Lagrer …" : choiceDirty ? "Ulagret endring"
    : saveState === "saved" ? "Lagret" : saveState === "unknown" ? "Lagringsutfallet er ukjent"
    : saveState === "failed" ? "Lagring er ikke bekreftet" : saveState === "stale" ? "Revisjonen er utdatert"
    : saveState === "draft" ? "Ulagret endring" : "";
  const approvedImage = imageState?.key === imageKey ? imageState.state.image : null;

  return <section className="import-v2 import-review" ref={shell} aria-label="Gjennomgang">
    <header className="profile-header import-review-header">
      <button type="button" className="ghost-button" disabled={navigationDisabled} onClick={() => { remember(); onBack(); }}>← {editingPlan?"Samlet sluttkontroll":"Importoversikt"}</button>
      <div className="import-review-title">
        <h1 className="sr-only">Gjennomgang</h1>
        <div>{jobName && <strong title={jobName}>{jobName}</strong>}
          {queue&&<span className="meta">{queue.reviewed} av {allCount} gjennomgått</span>}</div>
        {queue&&<progress aria-label="Gjennomgått" value={queue.reviewed} max={Math.max(1,allCount)}/>}
      </div>
      <span role="status" className="import-choice-pill">{userState||(active?states[active.review.status]:"Henter kandidater …")}</span>
    </header>
    <p className="import-review-desktop-note">Åpne gjennomgangen på laptop eller desktop for å se kandidat, kø og kilder samtidig.</p>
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
          {!queue ? <p>Henter kandidater …</p> : !queue.rows.length ? <p>Ingen kandidater i dette utvalget.</p> : queue.rows.map(row =>
            <button type="button" className="ghost-button import-review-row" key={row.ordinal} data-ordinal={row.ordinal} title={row.label}
              disabled={navigationDisabled} aria-current={activeOrdinal === row.ordinal ? "true" : undefined}
              onClick={() => { setDependencyOrigin(null); void select(row.ordinal); }}>
              <strong>{row.label}</strong><small>{kinds[row.kind]} · {row.problem_count ? `${row.problem_count} valg` : states[row.status]}</small>
              {row.office_filters?.includes("GEO_MULTIPLE") && <small>Flere kontorer</small>}
              {row.office_filters?.includes("GEO_OTHER") && <small>Avvik fra jobbkontoret</small>}
            </button>)}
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
        {error && <p role="alert" className="form-error">{error}</p>}
        {error&&diagnostic&&<details className="meta"><summary>Teknisk referanse</summary>{diagnostic}</details>}
        {pending && saveState !== "saving" && <div className="actions">
          <button type="button" className="ghost-button" onClick={() => void reconcile(pending)}>Kontroller serverkvittering</button>
          {saveState === "failed" && <button type="button" className="ghost-button" onClick={() => void send(pending)}>Prøv samme lagring</button>}
        </div>}
        {saveState === "stale" && activeOrdinal !== null && <button type="button" className="ghost-button"
          onClick={() => void select(activeOrdinal,{reload:true})}>Hent lagret revisjon</button>}
        {draft && saveState === "failed" && !pending && <div className="actions">
          <button type="button" className="ghost-button" onClick={() => void draftSaver.current()}>Prøv å lagre feltvalg</button>
          <button type="button" className="ghost-button" onClick={() => discardAction.current()}>Forkast ulagrede feltvalg</button>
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
                  src={importImagePreview(tenantId,jobId,active.review.ordinal,approvedImage.preparation.id,"square",{revision,organization_id:organizationId})}/>
                  : <EditorIcon name="actors"/>}
                <button type="button" className="ghost-button" onClick={()=>{
                  setOpened(list=>[...new Set([...list,"image"])]);
                  requestAnimationFrame(()=>candidateBody.current?.querySelector<HTMLElement>('[data-section="image"]')?.focus());
                }}>
                  {approvedImage?"Åpne bildevalg":"Velg aktørbilde"}
                </button>
              </div>}
              <div>
                <h2>{candidateName(active)}</h2><p className="meta">{[kinds[active.candidate.type],...active.related_places.map(place=>place.selected?.name??place.label),active.additional_place?.selected?.name].filter(Boolean).join(" · ")}</p>
                <Classification detail={active} context={context}/>
                <div className="import-review-action-summary">
                  <span className="meta">Planlagt handling</span>
                  <strong className="import-review-plan">{plannedAction(active)}</strong>
                  <span className={required.length ? "import-review-choice-count" : "meta"}>
                    {required.length ? `${required.length} valg gjenstår` : "Ingen nødvendige valg gjenstår"}
                  </span>
                </div>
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
                : section==="office" ? office : section==="places"&&active.additional_place?.selected?active.additional_place.selected.name
                : section==="places" && active.related_places.length
                ? active.related_places.map(place=>place.selected?.name??place.label).join(" · ")
                : section==="image" ? approvedImage?"Godkjent bildevalg":"Valgfritt bilde"
                : section==="contacts" ? `${active.candidate.contacts.length} i kilden · ${active.existing_contacts.length} i CRM`
                : summaryFields.filter(field=>field!=="tenant_note").map(field => display(selectedValue(active, field)) || fields[field]).join(" · ")
                  || ({core:"Navn, offisiell kontakt og nettsted",classification:"Kategorier, tags og internt notat",visibility:"Hva kan vises offentlig?",places:"Ingen stedsopplysninger",sources:"Lenker fra kildene",relationships:"Kobling og rolle"} as Record<string,string>)[section];
              const tableFields = (sectionFields[section] ?? []).filter(field =>
                editableFields[active.candidate.type].includes(field)
                && (!socialFields.includes(field) || active.sources.some(source=>source.fields[field])
                    || Boolean(active.review.decisions.fields?.[field]))
                && (field !== "is_public" || active.candidate.fields.entity_type === "actor"));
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
                {!opened.includes(section) && sectionSummary && <p className="meta import-review-section-summary">{sectionSummary}</p>}
                {opened.includes(section) && <div className="import-review-fields">
                  {section==="identity"&&<>
                    <div className="import-identity-actions">
                      {active.matches.map(match=><button type="button" key={match.id} className="ghost-button" disabled={navigationDisabled}
                        aria-pressed={selection?.target_id===match.id}
                        onClick={()=>change({type:"IDENTITY",mode:"EXISTING",target_id:match.id,target_stamp:match.stamp})}>
                        <strong>Bruk eksisterende {active.candidate.type==="actor"?"aktør":"person"}</strong>
                        <span>{match.label??"Kontroller treffet"}</span>
                      </button>)}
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
                    {tableFields.map(field => <ReviewField key={`${activeOrdinal}:${field}`} detail={active} field={field} context={context}
                      disabled={(disabled&&!(saveState==="saving"&&pending?.draftField)) || choiceSaving}
                      error={fieldError?.field===field?fieldError.message:undefined} writing={pending?.draftField===field}
                      draft={drafts[field]} choosingDisabled={navigationDisabled} change={change} stage={stage}/>)}
                  </div>
                  {section==="core"&&<p className="meta">Endringer i opplysningene gjelder den felles aktørprofilen.</p>}
                  {section==="office"&&<ImportTip>Ved fullføring knyttes profilen til {office}. Selve tilknytningen bevarer opplysninger og bilde.</ImportTip>}
                  {section === "contacts" && active.candidate.type==="person" && <ReviewContactChoices key={`${activeOrdinal}:${choiceEpoch}`} detail={active}
                    context={context} disabled={disabled || draft} change={change} onEditing={rememberChoice}/>}
                  {section === "contacts" && problems.filter(problem => problem.contact_choice_key).map(problem =>
                    <button type="button" className="ghost-button" key={problem.id} disabled={navigationDisabled}
                      onClick={()=>change({type:"CONTACT_CLEAR",key:problem.contact_choice_key})}>Fjern valget for endret kontakt</button>)}
                  {section === "places" && active.candidate.type==="place" && <ReviewPlaceChoice key={`${activeOrdinal}:${choiceEpoch}`} detail={active}
                    tenantId={tenantId} disabled={disabled || draft} change={change} onEditing={rememberChoice}/>}
                  {section==="places"&&["actor","person"].includes(active.candidate.type)&&<>
                    <ImportProfilePlaces key={`${activeOrdinal}:${choiceEpoch}`} tenantId={tenantId} detail={active}
                      disabled={disabled||draft} change={change} onEditing={rememberChoice}/>
                    {active.related_places.map(place=>
                      <button type="button" className="ghost-button" key={place.ordinal} data-review-field={`dependency:${place.ordinal}`} disabled={navigationDisabled} onClick={()=>jump(place.ordinal)}>
                        Åpne sted · {place.label}
                      </button>)}
                  </>}
                  {section==="visibility"&&active.candidate.type==="actor"&&<>
                    <ImportPlaceVisibility detail={active} change={change} disabled={navigationDisabled}/>
                    <ImportTip>Offentlige endringer samles i en egen sluttkontroll før importen fullføres.</ImportTip>
                  </>}
                  {section === "visibility" && active.candidate.type==="place" && active.candidate.fields.entity_type==="person"
                    && active.candidate.fields.is_public===true&&<button type="button" className="ghost-button" disabled={navigationDisabled}
                      data-review-field="is_public" onClick={()=>change({type:"FIELD",field:"is_public",mode:"VALUE",value:false})}>Behold personstedet privat</button>}
                  {section==="visibility"&&active.candidate.type==="link"&&<ImportTip>En offentlig kanal krever publisert aktør, aktiv kobling og synlig person på aktørsiden. Velg hver kanal separat.</ImportTip>}
                  {section === "visibility" && active.candidate.type==="link" && (active.candidate.contact_choices??[]).map(channel =>
                    <Field key={channel.contact_source_id} label={`Offentlig kanal · ${channel.contact_source_id}`}>
                      <select disabled={navigationDisabled}
                        value={String(active.review.decisions.channels?.[channel.contact_source_id] ?? channel.publish_contact ?? "")}
                        onChange={e=>{if(e.target.value) change({type:"CHANNEL",source_id:channel.contact_source_id,public:e.target.value==="true"});}}>
                        <option value="">Behold eksisterende</option><option value="true">Ja</option><option value="false">Nei</option>
                      </select>
                    </Field>)}
                  {section === "image" && imageAllowed && <>
                    {!approvedImage&&<ImportTip>Bilde er valgfritt. Du kan godkjenne profilen uten bilde.</ImportTip>}
                    <ImportPrivateImagePanel key={`${imageKey}:${imageEpoch}`}
                      tenantId={tenantId} jobId={jobId} revision={revision} ordinal={active.review.ordinal} organizationId={organizationId}
                      onState={acceptImage} onEditing={rememberImageEditing}/>
                    {imageEditing.dirty && !imageEditing.saving && <button type="button" className="ghost-button" onClick={()=>setImageEpoch(value=>value+1)}>
                      Forkast ulagret bildeendring
                    </button>}
                  </>}
                  {section === "image" && !imageAllowed && <p>Avklar hvilken aktør bildevalget tilhører først.</p>}
                  {section==="core" && active.site_search && <ImportSiteSearch
                    key={`${tenantId}:${jobId}:${revision}:${activeOrdinal}`} disabled={navigationDisabled}
                    tenant={tenantId} job={jobId} detail={active} confirmedPublicName={confirmedPublicName}/>}
                  {problems.filter(problem => problem.dependency?.ordinal != null && !active.related_places.some(place=>place.ordinal===problem.dependency?.ordinal)).map(problem =>
                    <button type="button" key={problem.id} className="ghost-button" data-review-field={`dependency:${problem.dependency?.ordinal}`} disabled={navigationDisabled} onClick={() => jump(problem.dependency?.ordinal)}>Åpne tilknyttet kandidat</button>)}
                </div>}
              </div>;
            })}
          </div>
          <footer className="import-review-actions">
            {skipReason !== null && <div className="actions">
              <Field label="Begrunn utelatelsen"><input autoFocus value={skipReason} onChange={e => setSkipReason(e.target.value)} disabled={disabled}/></Field>
              <button type="button" className="ghost-button" disabled={disabled || !skipReason.trim()} onClick={() => change({type: "SKIP", reason: skipReason}, true)}>Bekreft utelatelse</button>
              <button type="button" className="ghost-button" disabled={disabled} onClick={() => setSkipReason(null)}>Avbryt</button>
            </div>}
            <div className="actions">
              <button type="button" className="ghost-button" disabled={navigationDisabled || dependencyOrigin !== null} onClick={() => void move("previous")}>Forrige</button>
              <button type="button" className="ghost-button" disabled={navigationDisabled} onClick={() => setSkipReason("")}>Utelat</button>
              <button type="button" className="ghost-button" disabled={navigationDisabled} onClick={() => change({type: "UNRESOLVED"}, true)}>Uavklart</button>
              <button type="button" className="ghost-button" disabled={navigationDisabled || dependencyOrigin !== null} onClick={() => void move("next")}>Neste uten godkjenning</button>
              <button type="button" className="primary-button" disabled={navigationDisabled || active.review.status === "SKIPPED"} onClick={() => change({type: "APPROVE"}, true)}>{dependencyOrigin ? "Godkjenn og tilbake" : "Godkjenn og neste"}</button>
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
              {/^[hH][tT][tT][pP][sS]?:\/\//.test(source.url) && <a href={source.url} target="_blank" rel="noreferrer">Åpne kilde</a>}
              {source.industry && <p className="meta">Registrert næring · {source.industry}</p>}
              {source.music?.map(url=><p key={url}>Musikk · {url}</p>)}
              {Boolean(source.music?.length) && <p className="meta">Aktørkortet har ikke eget felt for slike musikklenker.</p>}
              {Object.entries(source.fields).map(([field,value]) => {
                const chosen = active.review.decisions.fields?.[field]?.source_id === source.id;
                return <div key={field} className="import-review-source-value">
                  <span className="meta">{chosen ? active.review.status === "APPROVED" ? "Godkjent forslag" : "Valgt i gjennomgangen" : "Kildeforslag"} · {fields[field] ?? field}</span>
                  <p>{value}</p>
                  <button type="button" className="ghost-button" disabled={navigationDisabled || chosen}
                    onClick={()=>change({type:"SOURCE",source_id:source.id,field,expected_stamp:active.crm_field_stamps[field]})}>
                    {chosen ? "Forslaget er valgt" : `Bruk forslag til ${fields[field] ?? field}`}
                  </button>
                </div>;
              })}
            </section>)}
            {active.review.problems.filter(problem => problem.severity === "ADVISORY").map(problem =>
              <p className="meta" key={problem.id}>{problemText(problem)}</p>)}
            <h3>Kildepolicy</h3><p className="meta">Kontroller treff mot originalkildene. Modelltolkning er et forslag. Profilen endres først ved fullføring.</p>
          </>}
        </div>
      </aside>
    </div>
  </section>;
}

function ReviewField({detail, field, context, disabled, choosingDisabled, draft, change, stage, error, writing}: {
  error?:string; writing:boolean;
  detail: ImportReviewDetail; field: string; context:ImportV2Context; disabled: boolean; draft?:FieldDraft;
  choosingDisabled:boolean;
  change: (command: ImportReviewCommand) => Promise<boolean>; stage:(field:string,entry:Omit<FieldDraft,"ordinal">|null)=>void;
}) {
  const value = detail.candidate.fields[field];
  const conflicts = detail.candidate.conflicts[field] ?? [];
  const decision = detail.review.decisions.fields?.[field];
  const existing = existingValue(detail,field);
  const booleanField = ["is_published","publish_phone","publish_person","is_primary","is_public"].includes(field);
  const category = importCategorySlug(selectedValue(detail,"category"));
  const isTag = field==="editorial_tags" || field==="internal_tags";
  const tagRule = isTag && detail.candidate.tag_rule_fields?.includes(field);
  const confirmClear = isTag && detail.review.problems.some(p=>p.code==="TAG_CLEAR_REQUIRES_CONFIRMATION" && p.field===field);
  const expected_stamp = detail.crm_field_stamps[field];
  const effective = selectedValue(detail,field);
  const text = isTag ? formatTagInput(Array.isArray(effective)?effective:display(effective).split(";").map(t=>t.trim()).filter(Boolean)) : display(effective);
  const [typed,setTyped]=useState<string|null>(null);
  const proposal=field==="website"&&!decision&&!existing&&!text&&!conflicts.length?
    detail.sources.find(source=>source.provider==="BRREG"&&source.fields.website):undefined;
  const options: [string,string][] | undefined = booleanField ? [["true","Ja"],["false","Nei"]]
    : field==="category" ? Object.entries(context.contract?.categories??{})
    : field==="subcategory" ? (context.contract?.subcategories?.[String(category)]??[]).map(label=>[label,label])
    : field==="status" ? [["ACTIVE","Aktiv"],["INACTIVE","Sluttet"]]
    : undefined;
  const apply = (value:unknown) => change({type:"FIELD",field,mode:"VALUE",value,expected_stamp});
  const selected = field==="category" && category ? category : typeof effective==="boolean" ? String(effective) : display(effective);
  const reviewAgain = decision && detail.review.problems.some(problem=>problem.code==="CRM_FIELD_CONTEXT_CHANGED" && problem.field===field);
  const confirm = () => {
    if (!decision) return;
    if (decision.source_id !== undefined) void change({type:"SOURCE",source_id:decision.source_id,field,expected_stamp});
    else if (decision.mode === "VALUE") void apply(decision.value);
    else void change({type:"FIELD",field,mode:decision.mode,index:decision.index??null,expected_stamp});
  };
  return <div className="import-review-field">
    {field==="phone_country" ? <ImportCountry review label={fields[field]} context={context}
      value={decision?.mode==="KEEP"?"":selected} disabled={choosingDisabled}
      onChange={next=>next?apply(next):change({type:"FIELD",field,mode:"KEEP",index:null,expected_stamp})}/> :
    booleanField&&field!=="is_primary"?
      <PublicSwitch label={({is_published:"Vis aktøren offentlig",publish_phone:"Vis telefon offentlig",publish_person:"Vis personen offentlig hos aktøren",is_public:"Vis sted offentlig"} as Record<string,string>)[field]}
        checked={effective===true} disabled={choosingDisabled} onChange={next=>void apply(next)}
        hint={field==="is_published"?"Publiser aktørsiden med offisielle kontaktopplysninger.":"Gjelder når aktøren er offentlig."}/>:
    <Field label={field==="name"?"Aktørnavn":fields[field] ?? field} error={error}>{options
      ? <select data-review-field={field} disabled={choosingDisabled||(field==="subcategory"&&!options.length)} value={selected} onChange={event=>{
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
          stage(field,next === text&&!writing ? null : {text:next,command:{type:"FIELD",field,mode:"VALUE",expected_stamp,
            value:isTag?parseTagInput(next):next}});
        }}/>}
    </Field>}
    {isTag&&<small className="meta">{field==="internal_tags"?"Skill interne tags med komma":"Skill tags med komma"}</small>}
    {proposal&&!draft&&<div className="actions">
      <button type="button" className="ghost-button" disabled={choosingDisabled}
        onClick={()=>change({type:"SOURCE",field,source_id:proposal.id,expected_stamp})}>Bruk foreslått nettside</button>
      <button type="button" className="ghost-button" disabled={choosingDisabled}
        onClick={()=>change({type:"FIELD",field,mode:"KEEP",index:null,expected_stamp})}>Avvis forslag</button>
    </div>}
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
      {!draft && reviewAgain && <button type="button" className="ghost-button" disabled={choosingDisabled}
        data-review-field={field} onClick={confirm}>Bekreft valget mot vist CRM-verdi</button>}
      {conflicts.map((item, index) => <button key={index} type="button" className="ghost-button" data-review-field={field}
        disabled={choosingDisabled} aria-pressed={decision?.mode === "SOURCE_OPTION" && decision.index === index}
        onClick={() => change({type: "FIELD", field, mode: "SOURCE_OPTION", index,expected_stamp})}>{display(item)}</button>)}
      {display(value) && (display(existing)||decision||draft) && field!=="publish_phone" && field!=="tenant_note" && <button type="button" className="ghost-button" data-review-field={field} disabled={choosingDisabled}
        aria-pressed={decision?.mode === "IMPORT"} onClick={() => change({type: "FIELD", field, mode: "IMPORT", index: null,expected_stamp})}>{tagRule?"Bruk merker etter jobbregel":"Bruk kildeverdi"}</button>}
      {!draft&&confirmClear&&<button type="button" className="ghost-button" data-review-field={field}
        disabled={choosingDisabled} onClick={()=>change({type:"FIELD",field,mode:"VALUE",value:[],expected_stamp,confirm_clear:true})}>
          Fjern alle {field==="internal_tags"?"interne":"redaksjonelle"} tags ved fullføring</button>}
      {(detail.review.decisions.identity?.mode==="EXISTING"||detail.crm_link||decision||conflicts.length>0||detail.review.problems.some(issue=>issue.field===field))&&
      <button type="button" className="ghost-button" data-review-field={field} disabled={choosingDisabled}
        aria-pressed={decision?.mode === "KEEP"} onClick={() => change({type: "FIELD", field, mode: "KEEP", index: null,expected_stamp})}>{display(existing)?"Behold eksisterende":isTag||booleanField?"Ingen endring":"Utelat feltet"}</button>}
    </div>
  </div>;
}
