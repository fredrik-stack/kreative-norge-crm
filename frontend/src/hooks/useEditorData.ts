import type { EditorialEntity,EditorialTagForm } from "../editorialTagForms";
import { editorSearchText, editorTagChoices, editorTagLabel, matchesEditorTag } from "../editorTagFilter";
import { parseInternalTags } from "../editor-utils";
import { usePersonForm } from "./usePersonForm";
import { appliedTitle, relationText } from "../relationTitles";
import type { FormEvent } from "react";
import { useCallback, useDeferredValue, useEffect, useMemo, useRef, useState, useTransition } from "react";
import {
  ApiError,
  type ActorImageDraftChoice,
  createTag,
  createOrganization,
  getCategories,
  getEditorialTagContext,
  createOrganizationPerson,
  createPerson,
  createPersonContact,
  getSubcategories,
  deleteOrganizationPerson,
  deletePerson,
  deleteOrganization,
  getOrganizations,
  getOrganizationPeople,
  getPersons,
  getPersonContacts,
  patchPersonContact,
  getTags,
  getInternalTags,
  getTenants,
  patchOrganization,
  patchOrganizationPerson,
  refreshOrganizationPreview,
  type OrganizationPatch,
  type PersonPayload,
} from "../api";
import type { SaveState } from "../editor-utils";
import { initialPhoneRegion } from "../components/PhoneRegionSelect";
import type {
  Category,
  Organization,
  OrganizationPerson,
  Person,
  Subcategory,
  Tag,
  Tenant,
} from "../types";

export type LinkedPersonDraft = {
  role: string;
  full_name: string;
  title: string;
  municipality: string;
  email: string;
  phone: string;
  phone_region: string | null;
  publish_email: boolean;
  publish_phone: boolean;
  publish_person: boolean;
  status: "ACTIVE" | "INACTIVE";
};
type FormFieldErrors = Partial<
  Record<
    | "name"
    | "org_number"
    | "email"
    | "phone"
    | "website_url"
    | "facebook_url"
    | "instagram_url"
    | "tiktok_url"
    | "linkedin_url"
    | "youtube_url"
    | "internal_tag_names",
    string
  >
>;
type PersonFieldErrors = Partial<
  Record<
    | "full_name"
    | "email"
    | "phone"
    | "website_url"
    | "instagram_url"
    | "tiktok_url"
    | "linkedin_url"
    | "facebook_url"
    | "youtube_url",
    string
  >
>;
type LinkedPersonFieldErrors = Partial<Record<"full_name" | "email" | "phone", string>>;

const emptyDraft: OrganizationPatch = {
  name: "",
  org_number: "",
  email: "",
  phone: "",
  phone_region: null,
  municipalities: "",
  note: "",
  description: "",
  is_published: false,
  publish_phone: false,
  website_url: "",
  facebook_url: "",
  instagram_url: "",
  tiktok_url: "",
  linkedin_url: "",
  youtube_url: "",
  tag_ids: [],
  category_ids: [],
  subcategory_ids: [],
};

const emptyPersonDraft: PersonPayload = {
  full_name: "",
  title: "",
  email: "",
  phone: "",
  phone_region: null,
  municipality: "",
  note: "",
  website_url: "",
  instagram_url: "",
  tiktok_url: "",
  linkedin_url: "",
  facebook_url: "",
  youtube_url: "",
  tag_ids: [],
  category_ids: [],
  subcategory_ids: [],
};

const emptyLinkedPersonDraft: LinkedPersonDraft = {
  role: "",
  full_name: "",
  title: "",
  municipality: "",
  email: "",
  phone: "",
  phone_region: null,
  publish_email: false,
  publish_phone: false,
  publish_person: false,
  status: "ACTIVE",
};

export function useEditorData(accessRevision = 0) {
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [managedMode,setManagedMode]=useState<"checking"|"legacy"|"shared"|"blocked">("checking");
  const [contactJourney,setContactJourney]=useState(false);
  const [tenantId, setTenantId] = useState<number | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const currentTenantId = useRef(tenantId);
  currentTenantId.current = tenantId;
  const [persons, setPersons] = useState<Person[]>([]);
  const [tags, setTags] = useState<Tag[]>([]);
  const [internalTagCatalog, setInternalTagCatalog] = useState<{ tenantId: number; tags: Pick<Tag, "id" | "name" | "slug">[] } | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [subcategories, setSubcategories] = useState<Subcategory[]>([]);
  const [organizationPeople, setOrganizationPeople] = useState<OrganizationPerson[]>([]);
  const [newActorImage, setNewActorImage] = useState<{ id: string; choice?: ActorImageDraftChoice; preview?: string }>({ id: "" });
  const [newActorImageBusy, setNewActorImageBusy] = useState(false);
  const [selectedOrgId, setSelectedOrgId] = useState<number | "new" | null>(null);
  const [selectedPersonId, setSelectedPersonId] = useState<number | "new" | null>(null);
  const [draft, setDraft] = useState<OrganizationPatch>(emptyDraft);
  const [editorialTagForms,setEditorialTagForms]=useState<Partial<Record<EditorialEntity,EditorialTagForm>>>({});
  const registerEditorialTagForm=useCallback((entity:EditorialEntity,form:EditorialTagForm|null)=>{
    setEditorialTagForms(current=>{
      if((current[entity]??null)===form)return current;
      const next={...current};if(form)next[entity]=form;else delete next[entity];return next;
    });
  },[]);
  const [organizationTagInput, setOrganizationTagInput] = useState("");
  const [organizationInternalTagInput, setOrganizationInternalTagInput] = useState("");
  const [overviewQuery, setOverviewQuery] = useState("");
  const [overviewCategorySlug, setOverviewCategorySlug] = useState("");
  const [overviewSubcategorySlug, setOverviewSubcategorySlug] = useState("");
  const [overviewTagKey, setOverviewTagKey] = useState("");
  const [query, setQuery] = useState("");
  const [personQuery, setPersonQuery] = useState("");
  const deferredOverviewQuery = useDeferredValue(overviewQuery);
  const deferredQuery = useDeferredValue(query);
  const deferredPersonQuery = useDeferredValue(personQuery);
  const organizationWriting = useRef(false);
  const [organizationDeleting, setOrganizationDeleting] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [error, setError] = useState<string | null>(null);
  const [linkPersonId, setLinkPersonId] = useState<number | null>(null);
  const [linkStatus, setLinkStatus] = useState<"ACTIVE" | "INACTIVE">("ACTIVE");
  const [linkPublishPerson, setLinkPublishPerson] = useState(false);
  const [linkedPersonDraft, setLinkedPersonDraft] = useState<LinkedPersonDraft>(emptyLinkedPersonDraft);
  const [linkedPersonSaveState, setLinkedPersonSaveState] = useState<SaveState>("idle");
  const [organizationFieldErrors, setOrganizationFieldErrors] = useState<FormFieldErrors>({});
  const [linkedPersonFieldErrors, setLinkedPersonFieldErrors] = useState<LinkedPersonFieldErrors>({});
  const [organizationLastSavedAt, setOrganizationLastSavedAt] = useState<string | null>(null);
  const [previewRefreshState, setPreviewRefreshState] = useState<SaveState>("idle");
  const [tenantDataError, setTenantDataError] = useState<string | null>(null);
  const [tenantDataLoaded, setTenantDataLoaded] = useState(false);
  const [tenantDataLoading, setTenantDataLoading] = useState(false);
  const [isPending, startTransition] = useTransition();

  useEffect(() => {
    let cancelled = false;
    setError(null);
    Promise.all([getTenants(), getCategories(), getSubcategories()])
      .then(([tenantData, categoryData, subcategoryData]) => {
        if (cancelled) return;
        setTenants(tenantData);
        setCategories(categoryData);
        setSubcategories(subcategoryData);
        if (tenantData.length > 0) setTenantId((current) => current ?? tenantData[0].id);
      })
      .catch((err: Error) => {
        if (!cancelled) {
          setManagedMode("blocked");
          setError(err.message);
          setTenantDataError(err.message);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!tenantId) return;
    let cancelled = false;

    setError(null);
    setSaveState("idle");
    setTenantDataError(null);
    setTenantDataLoaded(false);
    setTenantDataLoading(true);

    let legacyConfirmed=false;
    setManagedMode("checking");
    setContactJourney(false);
    getEditorialTagContext(tenantId).then(ctx=>{
      if(cancelled)return null;
      setContactJourney(ctx.contact_journey===true);
      if(ctx.mode==="shared"&&ctx.profile_journey===true) {setManagedMode("shared");setTenantDataLoaded(true);setTenantDataLoading(false);return null;}
      if(ctx.mode!=="legacy") {setManagedMode("blocked");throw new Error("Tilgangen er midlertidig utilgjengelig.");}
      legacyConfirmed=true;setManagedMode("legacy");
      return Promise.all([getOrganizations(tenantId),getPersons(tenantId),getTags(tenantId),getOrganizationPeople(tenantId)]);
    })
      .then(data => {
        if (cancelled||data===null) return;
        const [orgs,people,tenantTags,links]=data;
        setOrganizations(orgs);
        setPersons(people);
        setTags(tenantTags);
        setOrganizationPeople(links);
        setSelectedPersonId((current) => current ?? people[0]?.id ?? "new");
        setLinkPersonId((current) => current ?? people[0]?.id ?? null);
        startTransition(() => {
          const first = orgs[0];
          if (!first) {
            setSelectedOrgId("new");
            setDraft({ ...emptyDraft, phone_region: selectedTenant?.default_phone_region ?? null });
            return;
          }
          setSelectedOrgId((current) => {
            if (current === "new") return "new";
            return typeof current === "number" ? current : first.id;
          });
        });
        setTenantDataLoaded(true);
        setTenantDataLoading(false);
      })
      .catch((err: Error) => {
        if (!cancelled) {
          setManagedMode(legacyConfirmed?"legacy":"blocked");
          setError(err.message);
          setTenantDataError(err.message);
          setTenantDataLoaded(true);
          setTenantDataLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [tenantId, accessRevision]);

  // Private suggestions must neither block ordinary Editor loading nor cross a tenant switch.
  useEffect(() => {
    let cancelled = false;
    setInternalTagCatalog(null);
    if (tenantId && managedMode==="legacy") void getInternalTags(tenantId)
      .then(tags => { if (!cancelled) setInternalTagCatalog({ tenantId, tags }); })
      .catch(() => { /* Authorized profile values remain available as suggestions. */ });
    return () => { cancelled = true; };
  }, [tenantId,managedMode]);

  const selectedOrganization =
    typeof selectedOrgId === "number"
      ? organizations.find((org) => org.id === selectedOrgId) ?? null
      : null;

  const selectedTenant = tenants.find((tenant) => tenant.id === tenantId) ?? null;
  const canDraftImage = selectedOrgId === "new" && Boolean(selectedTenant?.image_asset_feature_enabled);
  useEffect(() => {
    setNewActorImage({ id: canDraftImage ? crypto.randomUUID() : "" });
  }, [tenantId, canDraftImage]);

  const selectedPerson =
    typeof selectedPersonId === "number"
      ? persons.find((person) => person.id === selectedPersonId) ?? null
      : null;

  useEffect(() => {
    setLinkedPersonDraft({
      ...emptyLinkedPersonDraft,
      phone_region: selectedTenant?.default_phone_region ?? null,
    });
    setLinkPublishPerson(false);
    setLinkStatus("ACTIVE");
    setLinkedPersonFieldErrors({});
    setLinkedPersonSaveState("idle");
  }, [tenantId, selectedOrgId, selectedTenant?.default_phone_region]);

  const organizationFormState = JSON.stringify(selectedOrganization
    ? { ...selectedOrganization, active_people: undefined, preview_image_url: undefined, preview_image_kind: undefined } : null);

  useEffect(() => {
    if (selectedOrgId === "new") {
      setDraft({ ...emptyDraft, phone_region: selectedTenant?.default_phone_region ?? null });
      setOrganizationTagInput("");
      setOrganizationInternalTagInput("");
      if (!organizationWriting.current) setSaveState("idle");
      setOrganizationFieldErrors({});
      return;
    }
    if (!selectedOrganization) return;

    setDraft({
      name: selectedOrganization.name ?? "",
      org_number: selectedOrganization.org_number ?? "",
      email: selectedOrganization.email ?? "",
      phone: selectedOrganization.phone ?? "",
      phone_region: initialPhoneRegion(
        selectedOrganization.phone,
        selectedOrganization.phone_region_used,
        selectedTenant?.default_phone_region,
      ),
      municipalities: selectedOrganization.municipalities ?? "",
      note: selectedOrganization.note ?? "",
      description: selectedOrganization.description ?? "",
      is_published: selectedOrganization.is_published,
      publish_phone: selectedOrganization.publish_phone,
      website_url: selectedOrganization.website_url ?? "",
      facebook_url: selectedOrganization.facebook_url ?? "",
      instagram_url: selectedOrganization.instagram_url ?? "",
      tiktok_url: selectedOrganization.tiktok_url ?? "",
      linkedin_url: selectedOrganization.linkedin_url ?? "",
      youtube_url: selectedOrganization.youtube_url ?? "",
      tag_ids: (selectedOrganization.tags ?? []).map((tag) => tag.id),
      category_ids: deriveCategoryIds((selectedOrganization.categories ?? []), (selectedOrganization.subcategories ?? [])),
      subcategory_ids: (selectedOrganization.subcategories ?? []).map((item) => item.id),
    });
    setOrganizationTagInput(formatTagInput(selectedOrganization.tags ?? []));
    setOrganizationInternalTagInput((selectedOrganization.internal_tags ?? []).map(tag => tag.name).join(", "));
    if (!organizationWriting.current) setSaveState("idle");
    setOrganizationFieldErrors({});
    // A fresh server-derived image must not reset unsaved profile fields.
    // organizationFormState includes all persisted fields except the preview and separately saved contacts.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedOrgId, organizationFormState, selectedTenant?.default_phone_region]);

  const visibleOrganizations = useMemo(() => {
    const q = deferredQuery.trim().toLowerCase();
    if (!q) return organizations;
    return organizations.filter(
      (org) =>
        org.name.toLowerCase().includes(q) ||
        (org.org_number ?? "").toLowerCase().includes(q) ||
        (org.municipalities ?? "").toLowerCase().includes(q),
    );
  }, [organizations, deferredQuery]);

  const personsById = useMemo(() => new Map(persons.map((person) => [person.id, person])), [persons]);

  const filteredOverviewSubcategories = useMemo(() => {
    if (!overviewCategorySlug) return subcategories;
    return subcategories.filter((subcategory) => subcategory.category.slug === overviewCategorySlug);
  }, [overviewCategorySlug, subcategories]);

  const overviewTagChoices = useMemo(() => editorTagChoices(
    tags.filter(tag => tag.tenant === tenantId),
    [
      ...(internalTagCatalog?.tenantId === tenantId ? internalTagCatalog.tags : []),
      ...organizations.filter(profile => profile.tenant === tenantId).flatMap(profile => profile.internal_tags ?? []),
      ...persons.filter(profile => profile.tenant === tenantId).flatMap(profile => profile.internal_tags ?? []),
    ],
  ), [tenantId, tags, internalTagCatalog, organizations, persons]);
  const overviewTagLabel = editorTagLabel(overviewTagChoices.find(choice => choice.key === overviewTagKey));

  const filteredOverviewOrganizations = useMemo(() => {
    return organizations.filter((organization) =>
      matchesOrganizationOverviewFilter({
        organization,
        query: deferredOverviewQuery,
        categorySlug: overviewCategorySlug,
        subcategorySlug: overviewSubcategorySlug,
        tagKey: overviewTagKey,
      }),
    );
  }, [deferredOverviewQuery, organizations, overviewCategorySlug, overviewSubcategorySlug, overviewTagKey]);

  const filteredOverviewPersons = useMemo(() => {
    const linkedOrganizationsByPersonId = new Map<number, string[]>();
    for (const link of organizationPeople) {
      const organization = organizations.find((item) => item.id === link.organization);
      if (!organization) continue;
      const current = linkedOrganizationsByPersonId.get(link.person) ?? [];
      current.push(organization.name, relationText(link, personsById.get(link.person)?.title));
      linkedOrganizationsByPersonId.set(link.person, current);
    }
    return persons.filter((person) =>
      matchesPersonOverviewFilter({
        person,
        query: deferredOverviewQuery,
        categorySlug: overviewCategorySlug,
        subcategorySlug: overviewSubcategorySlug,
        tagKey: overviewTagKey,
        linkedOrganizationNames: linkedOrganizationsByPersonId.get(person.id) ?? [],
      }),
    );
  }, [deferredOverviewQuery, organizationPeople, organizations, overviewCategorySlug, overviewSubcategorySlug, overviewTagKey, persons, personsById]);

  const visiblePersons = useMemo(() => {
    const q = deferredPersonQuery.trim().toLowerCase();
    if (!q) return persons;
    return persons.filter(
      (person) =>
        person.full_name.toLowerCase().includes(q) ||
        (person.email ?? "").toLowerCase().includes(q) ||
        (person.phone ?? "").toLowerCase().includes(q) ||
        (person.municipality ?? "").toLowerCase().includes(q),
    );
  }, [deferredPersonQuery, persons]);

  const selectedOrganizationLinks = useMemo(() => {
    if (typeof selectedOrgId !== "number") return [];
    return organizationPeople
      .filter((link) => link.organization === selectedOrgId)
      .sort((a, b) => {
        const aName = personsById.get(a.person)?.full_name ?? "";
        const bName = personsById.get(b.person)?.full_name ?? "";
        return aName.localeCompare(bName, "nb");
      });
  }, [organizationPeople, personsById, selectedOrgId]);

  const availablePersonsForLink = useMemo(() => {
    if (typeof selectedOrgId !== "number") return [];
    const linkedIds = new Set(
      organizationPeople
        .filter((link) => link.organization === selectedOrgId)
        .map((link) => link.person),
    );
    return persons.filter((person) => !linkedIds.has(person.id));
  }, [organizationPeople, persons, selectedOrgId]);

  useEffect(() => {
    if (typeof selectedOrgId !== "number") return;
    setLinkPersonId((current) =>
      current && availablePersonsForLink.some((person) => person.id === current) ? current : null,
    );
  }, [availablePersonsForLink, selectedOrgId]);

  const organizationLegacyHasUnsavedChanges = useMemo(() => {
    const baseline =
      selectedOrgId === "new"
        ? { ...emptyDraft, phone_region: selectedTenant?.default_phone_region ?? null }
        : selectedOrganization
          ? {
              name: selectedOrganization.name ?? "",
              org_number: selectedOrganization.org_number ?? "",
              email: selectedOrganization.email ?? "",
              phone: selectedOrganization.phone ?? "",
              phone_region: initialPhoneRegion(
                selectedOrganization.phone,
                selectedOrganization.phone_region_used,
                selectedTenant?.default_phone_region,
              ),
              municipalities: selectedOrganization.municipalities ?? "",
              note: selectedOrganization.note ?? "",
              description: selectedOrganization.description ?? "",
              is_published: selectedOrganization.is_published,
              publish_phone: selectedOrganization.publish_phone,
              website_url: selectedOrganization.website_url ?? "",
              facebook_url: selectedOrganization.facebook_url ?? "",
              instagram_url: selectedOrganization.instagram_url ?? "",
              tiktok_url: selectedOrganization.tiktok_url ?? "",
              linkedin_url: selectedOrganization.linkedin_url ?? "",
              youtube_url: selectedOrganization.youtube_url ?? "",
              tag_ids: (selectedOrganization.tags ?? []).map((tag) => tag.id),
              category_ids: deriveCategoryIds((selectedOrganization.categories ?? []), (selectedOrganization.subcategories ?? [])),
              subcategory_ids: (selectedOrganization.subcategories ?? []).map((item) => item.id),
            }
          : emptyDraft;
    const baselineTagInput = formatTagInput(selectedOrganization?.tags ?? []);
    return (
      !isEqualShallowOrganizationDraft(normalizeDraft(draft), normalizeDraft(baseline)) ||
      isDifferentTagInput(organizationTagInput, baselineTagInput) ||
      organizationInternalTagInput !== (selectedOrganization?.internal_tags ?? []).map(tag => tag.name).join(", ")
    );
  }, [draft, organizationTagInput, organizationInternalTagInput, selectedOrgId, selectedOrganization, selectedTenant?.default_phone_region]);

  const organizationHasUnsavedChanges = organizationLegacyHasUnsavedChanges || Boolean(editorialTagForms.organization?.dirty)
    || (canDraftImage && Boolean(newActorImage.choice));

  const personForm = usePersonForm({
    tenantId, selectedId: selectedPersonId, person: selectedPerson,
    hasRelations: organizationPeople.some(link => link.person === selectedPersonId),
    rememberTitles: changes => setOrganizationPeople(current => current.map(link => {
      const change = changes.find(item => link.id === item.id && link.person === selectedPersonId);
      return change ? appliedTitle(link, change) : link;
    })),
    region: selectedTenant?.default_phone_region ?? null, empty: emptyPersonDraft,
    normalize: normalizePersonDraft, validate: validatePersonDraft,
    editorialTags: editorialTagForms.person,
    resolveTags: (id, input) => resolveTagIdsForInput(id, input, setTags), select: setSelectedPersonId, setError,
    remember: (saved) => setPersons(current => current.some(item => item.id === saved.id)
      ? current.map(item => item.id === saved.id ? saved : item) : [...current, saved]),
  });
  const { peopleHasUnsavedChanges:legacyPeopleHasUnsavedChanges, personDraftHasUnsavedChanges:legacyPersonDraftHasUnsavedChanges, submitPersonDraft, onResetPersonDraft } = personForm;
  const personDraftHasUnsavedChanges=legacyPersonDraftHasUnsavedChanges||Boolean(editorialTagForms.person?.dirty);
  const peopleHasUnsavedChanges=legacyPeopleHasUnsavedChanges||Boolean(editorialTagForms.person?.dirty);

  const hasUnsavedChanges = organizationHasUnsavedChanges || peopleHasUnsavedChanges;

  useEffect(() => {
    if (!hasUnsavedChanges) return;

    function handleBeforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = "";
    }

    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => {
      window.removeEventListener("beforeunload", handleBeforeUnload);
    };
  }, [hasUnsavedChanges]);

  function updateOrganizationImagePreview(expectedTenantId: number, organizationId: number, url: string | null, kind?: Organization["preview_image_kind"]) {
    if (currentTenantId.current !== expectedTenantId) return;
    setOrganizations(current => current.map(organization =>
      organization.id === organizationId && organization.tenant === expectedTenantId && (organization.preview_image_url !== url || (kind !== undefined && organization.preview_image_kind !== kind))
        ? { ...organization, preview_image_url: url, ...(kind !== undefined ? {preview_image_kind: kind} : {}) } : organization));
  }

  async function reloadOrganizations(nextSelectedId?: number | "new") {
    if (!tenantId) return;
    const data = await getOrganizations(tenantId);
    if (currentTenantId.current !== tenantId) return;
    setOrganizations(data);
    if (nextSelectedId !== undefined) {
      setSelectedOrgId(nextSelectedId);
      return;
    }
    if (typeof selectedOrgId === "number" && data.some((org) => org.id === selectedOrgId)) return;
    setSelectedOrgId(data[0]?.id ?? "new");
  }

  async function reloadPeopleAndLinks() {
    if (!tenantId) return;
    const [people, links] = await Promise.all([getPersons(tenantId), getOrganizationPeople(tenantId)]);
    if (currentTenantId.current !== tenantId) return;
    setPersons(people);
    setOrganizationPeople(links);
    setLinkPersonId((current) => {
      if (current && people.some((person) => person.id === current)) return current;
      return people[0]?.id ?? null;
    });
    setSelectedPersonId((current) => {
      if (current === "new") return current;
      if (current && people.some((person) => person.id === current)) return current;
      return people[0]?.id ?? "new";
    });
  }

  async function submitOrganizationDraft(): Promise<boolean> {
    if (organizationWriting.current) return false;
    if (canDraftImage && newActorImageBusy) {
      setError("Vent til bildebehandlingen er fullført, eller fortsett uten bilde.");
      return false;
    }
    if (!tenantId) return false;
    const tags=editorialTagForms.organization;
    if(tags){
      if(tags.mode!=="shared"||organizationLegacyHasUnsavedChanges){
        setError("Profilendringen kan ikke lagres gjennom den gamle inngangen. Utkastet er beholdt.");return false;
      }
      setSaveState("saving");const ok=await tags.save();setSaveState(ok?"saved":"error");
      if(ok)setOrganizationLastSavedAt(new Date().toISOString());return ok;
    }
    const nextErrors = validateOrganizationDraft(draft);
    setOrganizationFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      setSaveState("error");
      setError("Rett feltene markert i rødt før du lagrer aktøren.");
      return false;
    }
    organizationWriting.current = true;
    setSaveState("saving");
    setError(null);
    try {
      const resolvedTagIds = await resolveTagIdsForInput(tenantId, organizationTagInput);
      const payload = normalizeDraft({ ...draft, tag_ids: resolvedTagIds });
      const internalNames = parseInternalTags(organizationInternalTagInput);
      if (organizationInternalTagInput !== (selectedOrganization?.internal_tags ?? []).map(tag => tag.name).join(", ")) {
        payload.internal_tag_names = internalNames;
      }
      if (selectedOrgId === "new") {
        const created = await createOrganization(tenantId, {
          ...payload,
          ...(canDraftImage && newActorImage.choice ? { image_draft: newActorImage.choice } : {}),
        });
        await reloadOrganizations(created.id);
      } else if (typeof selectedOrgId === "number") {
        await patchOrganization(tenantId, selectedOrgId, payload);
        await reloadOrganizations(selectedOrgId);
      } else {
        throw new Error("Ingen organisasjon valgt");
      }
      setDraft((current) => ({ ...current, tag_ids: resolvedTagIds }));
      setTags(await getTags(tenantId));
      setOrganizationTagInput(normalizeTagInput(organizationTagInput));
      setSaveState("saved");
      setOrganizationLastSavedAt(new Date().toISOString());
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.status === 400) {
        setOrganizationFieldErrors((current) => ({
          ...current,
          ...pickFieldErrors(err.data, ["org_number", "email", "phone", "internal_tag_names"]),
          ...pickFieldErrors(err.data, [
            "website_url",
            "facebook_url",
            "instagram_url",
            "tiktok_url",
            "linkedin_url",
            "youtube_url",
          ]),
        }));
      }
      setSaveState("error");
      setError(apiErrorMessage(err, "Kunne ikke lagre organisasjon"));
      return false;
    } finally { organizationWriting.current = false; }
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await submitOrganizationDraft();
  }

  async function onRefreshOrganizationPreview() {
    if (!tenantId || typeof selectedOrgId !== "number") return;
    setPreviewRefreshState("saving");
    setError(null);
    try {
      const updated = await refreshOrganizationPreview(tenantId, selectedOrgId);
      setOrganizations((current) => current.map((org) => (org.id === updated.id ? updated : org)));
      setPreviewRefreshState("saved");
    } catch (err) {
      setPreviewRefreshState("error");
      setError(apiErrorMessage(err, "Kunne ikke oppdatere preview"));
    }
  }

  async function onCreateLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!tenantId || typeof selectedOrgId !== "number" || !linkPersonId) return;
    try {
      setError(null);
      const form = new FormData(event.currentTarget);
      await createOrganizationPerson(tenantId, {
        organization: selectedOrgId,
        person: linkPersonId,
        title: String(form.get("link_title") ?? "").trim(),
        role: String(form.get("link_role") ?? "").trim(),
        status: linkStatus,
        publish_person: linkPublishPerson,
      });
      await reloadPeopleAndLinks();
      setLinkPublishPerson(false);
      setLinkStatus("ACTIVE");
    } catch (err) {
      setError(apiErrorMessage(err, "Kunne ikke opprette kobling"));
    }
  }

  async function onCreateLinkedPerson(event: FormEvent) {
    event.preventDefault();
    if (!tenantId || typeof selectedOrgId !== "number") return;

    const nextErrors = validateLinkedPersonDraft(linkedPersonDraft);
    setLinkedPersonFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      setLinkedPersonSaveState("error");
      setError("Rett feltene markert i rødt før du oppretter kontaktpersonen.");
      return;
    }

    const fullName = linkedPersonDraft.full_name.trim();
    setLinkedPersonSaveState("saving");
    setError(null);

    try {
      const createdPerson = await createPerson(tenantId, {
        ...emptyPersonDraft,
        full_name: fullName,
        title: null,
        municipality: linkedPersonDraft.municipality.trim(),
        email: nullableString(linkedPersonDraft.email),
        phone: nullableString(linkedPersonDraft.phone),
        phone_region: nullableString(linkedPersonDraft.phone_region),
      });

      const initialContacts = await getPersonContacts(tenantId, createdPerson.id);
      const initialContactChoices = [
        {
          type: "EMAIL" as const,
          value: linkedPersonDraft.email.trim(),
          isPublic: linkedPersonDraft.publish_email,
        },
        {
          type: "PHONE" as const,
          value: linkedPersonDraft.phone.trim(),
          phoneRegion: linkedPersonDraft.phone_region,
          isPublic: linkedPersonDraft.publish_phone,
        },
      ];
      for (const choice of initialContactChoices) {
        if (!choice.value) continue;
        const primary = initialContacts.find((contact) => contact.type === choice.type && contact.is_primary);
        if (primary) {
          if (primary.is_public !== choice.isPublic) {
            await patchPersonContact(tenantId, primary.id, { is_public: choice.isPublic });
          }
          continue;
        }
        await createPersonContact(tenantId, {
          person: createdPerson.id,
          type: choice.type,
          value: choice.value,
          ...(choice.type === "PHONE" ? { phone_region: choice.phoneRegion } : {}),
          is_primary: true,
          is_public: choice.isPublic,
        });
      }

      await createOrganizationPerson(tenantId, {
        organization: selectedOrgId,
        person: createdPerson.id,
        title: linkedPersonDraft.title.trim(),
        role: linkedPersonDraft.role.trim(),
        status: linkedPersonDraft.status,
        publish_person: linkedPersonDraft.publish_person,
      });

      await reloadPeopleAndLinks();
      setLinkedPersonDraft({
        ...emptyLinkedPersonDraft,
        phone_region: selectedTenant?.default_phone_region ?? null,
      });
      setLinkPublishPerson(false);
      setLinkStatus("ACTIVE");
      setLinkedPersonFieldErrors({});
      setLinkedPersonSaveState("saved");
      setSelectedPersonId(createdPerson.id);
    } catch (err) {
      if (err instanceof ApiError && err.status === 400) {
        setLinkedPersonFieldErrors((current) => ({
          ...current,
          ...pickFieldErrors(err.data, ["full_name", "email", "phone"]),
        }));
      }
      setLinkedPersonSaveState("error");
      setError(apiErrorMessage(err, "Kunne ikke opprette og knytte kontaktperson"));
    }
  }

  async function onDeletePerson() {
    if (!tenantId || typeof selectedPersonId !== "number") return;
    try {
      setError(null);
      await deletePerson(tenantId, selectedPersonId);
      setOrganizations(current => current.map(actor => ({
        ...actor, active_people: actor.active_people?.filter(link => link.person?.id !== selectedPersonId),
      })));
      await reloadPeopleAndLinks();

    } catch (err) {
      setError(apiErrorMessage(err, "Kunne ikke slette person"));
    }
  }

  async function reloadAfterArchive() {
    if (!tenantId) return;
    const [actors, links] = await Promise.all([getOrganizations(tenantId), getOrganizationPeople(tenantId)]);
    if (currentTenantId.current !== tenantId) return;
    setOrganizations(actors);
    setOrganizationPeople(links);
    if (typeof selectedOrgId === "number" && !actors.some(actor=>actor.id===selectedOrgId)) {
      setSelectedOrgId(null);
      setDraft(emptyDraft);
      setOrganizationTagInput("");
      setOrganizationInternalTagInput("");
      setOrganizationFieldErrors({});
      setSaveState("idle");
    }
  }

  async function onDeleteOrganization(): Promise<boolean> {
    if (!tenantId || typeof selectedOrgId !== "number" || !canDelete || organizationWriting.current) return false;
    organizationWriting.current = true;
    setOrganizationDeleting(true);
    setError(null);
    const deletedId = selectedOrgId;
    try {
      await deleteOrganization(tenantId, deletedId);
      // Only a confirmed DELETE clears the profile and its local links.
      setOrganizations(current => current.filter(org => org.id !== deletedId));
      setOrganizationPeople(current => current.filter(link => link.organization !== deletedId));
      setSelectedOrgId(null);
      setDraft(emptyDraft);
      setOrganizationTagInput("");
      setOrganizationInternalTagInput("");
      setOrganizationFieldErrors({});
      setSaveState("idle");
      return true;
    } catch (err) {
      setError(apiErrorMessage(err, "Sletting ikke bekreftet. Kontroller lagret resultat før du prøver igjen."));
      return false;
    } finally {
      organizationWriting.current = false;
      setOrganizationDeleting(false);
    }
  }

  async function updateLink(
    linkId: number,
    payload: Partial<Pick<OrganizationPerson, "status" | "publish_person">>,
  ) {
    if (!tenantId) return;
    try {
      setError(null);
      const updated = await patchOrganizationPerson(tenantId, linkId, payload);
      setOrganizationPeople((current) => current.map((link) => (link.id === linkId ? updated : link)));
    } catch (err) {
      setError(apiErrorMessage(err, "Kunne ikke oppdatere kobling"));
    }
  }

  async function removeLink(linkId: number) {
    if (!tenantId) return;
    try {
      setError(null);
      await deleteOrganizationPerson(tenantId, linkId);
      setOrganizations(current => current.map(actor => ({
        ...actor, active_people: actor.active_people?.filter(link => link.id !== linkId),
      })));
      setOrganizationPeople((current) => current.filter((link) => link.id !== linkId));
    } catch (err) {
      setError(apiErrorMessage(err, "Kunne ikke slette kobling"));
    }
  }

  function onResetOrganizationDraft() {
    editorialTagForms.organization?.discard();
    if (saveState === "saving") return;
    if (selectedOrgId === "new") {
      if (canDraftImage) setNewActorImage({ id: crypto.randomUUID() });
      setDraft({ ...emptyDraft, phone_region: selectedTenant?.default_phone_region ?? null });
      setOrganizationFieldErrors({});
      setOrganizationTagInput("");
      setOrganizationInternalTagInput("");
      setSaveState("idle");
      return;
    }
    if (!selectedOrganization) return;
    setDraft({
      name: selectedOrganization.name ?? "",
      org_number: selectedOrganization.org_number ?? "",
      email: selectedOrganization.email ?? "",
      phone: selectedOrganization.phone ?? "",
      phone_region: initialPhoneRegion(
        selectedOrganization.phone,
        selectedOrganization.phone_region_used,
        selectedTenant?.default_phone_region,
      ),
      municipalities: selectedOrganization.municipalities ?? "",
      note: selectedOrganization.note ?? "",
      description: selectedOrganization.description ?? "",
      is_published: selectedOrganization.is_published,
      publish_phone: selectedOrganization.publish_phone,
      website_url: selectedOrganization.website_url ?? "",
      facebook_url: selectedOrganization.facebook_url ?? "",
      instagram_url: selectedOrganization.instagram_url ?? "",
      tiktok_url: selectedOrganization.tiktok_url ?? "",
      linkedin_url: selectedOrganization.linkedin_url ?? "",
      youtube_url: selectedOrganization.youtube_url ?? "",
      tag_ids: (selectedOrganization.tags ?? []).map((tag) => tag.id),
      category_ids: deriveCategoryIds((selectedOrganization.categories ?? []), (selectedOrganization.subcategories ?? [])),
      subcategory_ids: (selectedOrganization.subcategories ?? []).map((item) => item.id),
    });
    setOrganizationTagInput(formatTagInput(selectedOrganization.tags ?? []));
    setOrganizationInternalTagInput((selectedOrganization.internal_tags ?? []).map(tag => tag.name).join(", "));
    setSaveState("idle");
    setOrganizationFieldErrors({});
  }

  async function saveAllPendingChanges(): Promise<boolean> {
    let ok = true;
    if (organizationHasUnsavedChanges) {
      ok = (await submitOrganizationDraft()) && ok;
      if (!ok) return false;
    }
    if (personDraftHasUnsavedChanges) {
      ok = (await submitPersonDraft()) && ok;
      if (!ok) return false;
    }
    return ok;
  }

  function discardAllPendingChanges() {
    onResetOrganizationDraft();
    onResetPersonDraft();
    setLinkedPersonDraft({
      ...emptyLinkedPersonDraft,
      phone_region: selectedTenant?.default_phone_region ?? null,
    });
    setLinkedPersonFieldErrors({});
    setLinkedPersonSaveState("idle");
    setOrganizationFieldErrors({});
    setSaveState("idle");
    setError(null);
  }

  function applyTenantSelection(nextTenantId: number | null) {
    if (nextTenantId === tenantId) return;
    // Do not leave private cards, counts or previous search terms visible during a switch or a failed load.
    resetOverviewFilters();
    setManagedMode("checking");
    setOrganizations([]);
    setPersons([]);
    setTags([]);
    setOrganizationPeople([]);
    setInternalTagCatalog(null);
    setTenantId(nextTenantId);
    setSelectedOrgId(null);
    setSelectedPersonId(null);
  }

  function resetOverviewFilters() {
    setOverviewQuery("");
    setOverviewCategorySlug("");
    setOverviewSubcategorySlug("");
    setOverviewTagKey("");
  }

  const currentTenant = tenants.find((tenant) => tenant.id === tenantId) ?? null;
  const currentTenantRole = currentTenant?.current_user_role ?? null;
  const canWrite =
    currentTenantRole === "superadmin" ||
    currentTenantRole === "gruppeadmin" ||
    currentTenantRole === "redigerer";
  const canDelete = currentTenantRole === "superadmin" || currentTenantRole === "gruppeadmin";
  const canImportExport = canWrite && managedMode==="legacy";
  const isReadOnly = currentTenantRole === "leser";

  return {
    ...personForm,
    peopleHasUnsavedChanges,
    personDraftHasUnsavedChanges,
    personContacts: selectedPerson?.contacts ?? [],
    tenants,
    tenantId,
    currentTenantRole,
    canWrite,
    canDelete,
    canImportExport,
    isReadOnly,
    setTenantId,
    applyTenantSelection,
    organizations,
    persons,
    organizationPeople,
    tags,
    categories,
    subcategories,
    selectedOrgId,
    setSelectedOrgId,
    newActorImage,
    setNewActorImage,
    setNewActorImageBusy,
    canDraftImage,
    selectedPersonId,
    setSelectedPersonId,
    draft,
    setDraft,
    organizationTagInput,
    setOrganizationTagInput,
    organizationInternalTagInput,
    setOrganizationInternalTagInput,
    overviewQuery,
    setOverviewQuery,
    overviewCategorySlug,
    setOverviewCategorySlug,
    overviewSubcategorySlug,
    setOverviewSubcategorySlug,
    overviewTagKey,
    setOverviewTagKey,
    overviewTagChoices,
    overviewTagLabel,
    resetOverviewFilters,
    filteredOverviewSubcategories,
    filteredOverviewOrganizations,
    filteredOverviewPersons,
    query,
    setQuery,
    personQuery,
    setPersonQuery,
    saveState,
    previewRefreshState,
    error,
    setError,
    linkPersonId,
    setLinkPersonId,
    linkStatus,
    setLinkStatus,
    linkPublishPerson,
    setLinkPublishPerson,
    linkedPersonDraft,
    setLinkedPersonDraft,
    linkedPersonSaveState,
    linkedPersonFieldErrors,
    organizationFieldErrors,
    organizationLastSavedAt,
    organizationHasUnsavedChanges,
    managedMode,
    contactJourney,
    editorialTagForms,
    registerEditorialTagForm,
    editorialTagsSaving: Boolean(editorialTagForms.organization?.saving||editorialTagForms.person?.saving),
    hasUnsavedChanges,
    saveAllPendingChanges,
    discardAllPendingChanges,
    overviewSearchPending: overviewQuery !== deferredOverviewQuery,
    tenantDataError,
    tenantDataLoaded,
    tenantDataLoading,
    isPending,
    visibleOrganizations,
    visiblePersons,
    personsById,
    selectedOrganization,
    selectedOrganizationLinks,
    availablePersonsForLink,
    onSubmit,
    onRefreshOrganizationPreview,
    updateOrganizationImagePreview,
    onCreateLink,
    onCreateLinkedPerson,
    onDeletePerson,
    reloadAfterArchive,
    onDeleteOrganization,
    organizationDeleting,
    updateLink,
    removeLink,
    onResetOrganizationDraft,
  };
}

export type EditorData = ReturnType<typeof useEditorData>;

function validateOrganizationDraft(draft: OrganizationPatch): FormFieldErrors {
  const errors: FormFieldErrors = {};
  if (!draft.name?.trim()) errors.name = "Navn er påkrevd.";
  const orgNumber = (draft.org_number ?? "").trim();
  const email = (draft.email ?? "").trim();
  const phone = (draft.phone ?? "").trim();
  const websiteUrl = (draft.website_url ?? "").trim();
  const facebookUrl = (draft.facebook_url ?? "").trim();
  const instagramUrl = (draft.instagram_url ?? "").trim();
  const tiktokUrl = (draft.tiktok_url ?? "").trim();
  const linkedinUrl = (draft.linkedin_url ?? "").trim();
  const youtubeUrl = (draft.youtube_url ?? "").trim();

  if (orgNumber && !/^\d{9}$/.test(orgNumber.replace(/\s+/g, ""))) {
    errors.org_number = "Org.nr må være 9 sifre.";
  }
  if (email && !isValidEmail(email)) {
    errors.email = "Ugyldig e-postadresse.";
  }
  if (phone && !isLikelyValidPhone(phone)) {
    errors.phone = "Ugyldig telefonnummer.";
  }
  if (websiteUrl && !isLikelyValidHttpUrl(websiteUrl)) {
    errors.website_url = "Ugyldig URL.";
  }
  if (facebookUrl && !isLikelyValidHttpUrl(facebookUrl)) {
    errors.facebook_url = "Ugyldig URL.";
  }
  if (instagramUrl && !isLikelyValidHttpUrl(instagramUrl)) {
    errors.instagram_url = "Ugyldig URL.";
  }
  if (tiktokUrl && !isLikelyValidHttpUrl(tiktokUrl)) {
    errors.tiktok_url = "Ugyldig URL.";
  }
  if (linkedinUrl && !isLikelyValidHttpUrl(linkedinUrl)) {
    errors.linkedin_url = "Ugyldig URL.";
  }
  if (youtubeUrl && !isLikelyValidHttpUrl(youtubeUrl)) {
    errors.youtube_url = "Ugyldig URL.";
  }
  return errors;
}

function validatePersonDraft(draft: PersonPayload): PersonFieldErrors {
  const errors: PersonFieldErrors = {};
  if (!draft.full_name.trim()) errors.full_name = "Fullt navn er påkrevd.";
  const email = (draft.email ?? "").trim();
  const phone = (draft.phone ?? "").trim();
  const websiteUrl = (draft.website_url ?? "").trim();
  const instagramUrl = (draft.instagram_url ?? "").trim();
  const tiktokUrl = (draft.tiktok_url ?? "").trim();
  const linkedinUrl = (draft.linkedin_url ?? "").trim();
  const facebookUrl = (draft.facebook_url ?? "").trim();
  const youtubeUrl = (draft.youtube_url ?? "").trim();
  if (email && !isValidEmail(email)) {
    errors.email = "Ugyldig e-postadresse.";
  }
  if (phone && !isLikelyValidPhone(phone)) {
    errors.phone = "Ugyldig telefonnummer.";
  }
  if (websiteUrl && !isLikelyValidHttpUrl(websiteUrl)) {
    errors.website_url = "Ugyldig URL.";
  }
  if (instagramUrl && !isLikelyValidHttpUrl(instagramUrl)) {
    errors.instagram_url = "Ugyldig URL.";
  }
  if (tiktokUrl && !isLikelyValidHttpUrl(tiktokUrl)) {
    errors.tiktok_url = "Ugyldig URL.";
  }
  if (linkedinUrl && !isLikelyValidHttpUrl(linkedinUrl)) {
    errors.linkedin_url = "Ugyldig URL.";
  }
  if (facebookUrl && !isLikelyValidHttpUrl(facebookUrl)) {
    errors.facebook_url = "Ugyldig URL.";
  }
  if (youtubeUrl && !isLikelyValidHttpUrl(youtubeUrl)) {
    errors.youtube_url = "Ugyldig URL.";
  }
  return errors;
}

function validateLinkedPersonDraft(draft: LinkedPersonDraft): LinkedPersonFieldErrors {
  const errors: LinkedPersonFieldErrors = {};
  const fullName = draft.full_name.trim();
  const email = draft.email.trim();
  const phone = draft.phone.trim();

  if (!fullName) {
    errors.full_name = "Navn er påkrevd.";
  }
  if (email && !isValidEmail(email)) {
    errors.email = "Ugyldig e-postadresse.";
  }
  if (phone && !isLikelyValidPhone(phone)) {
    errors.phone = "Ugyldig telefonnummer.";
  }

  return errors;
}

function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
}

function isLikelyValidPhone(value: string): boolean {
  const normalized = value.replace(/[^\d+]/g, "");
  const digits = normalized.replace(/\D/g, "");
  return digits.length >= 8 && digits.length <= 15;
}

function isLikelyValidHttpUrl(value: string): boolean {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:";
  } catch {
    return false;
  }
}

function pickFieldErrors<T extends string>(
  data: unknown,
  fields: T[],
): Partial<Record<T, string>> {
  if (!data || typeof data !== "object" || Array.isArray(data)) return {};
  const source = data as Record<string, unknown>;
  const out: Partial<Record<T, string>> = {};

  for (const field of fields) {
    const message = normalizeBackendFieldMessage(source[field]);
    if (message) out[field] = message;
  }
  return out;
}

function normalizeBackendFieldMessage(value: unknown): string | null {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    return Object.values(value).map(normalizeBackendFieldMessage).filter(Boolean).join(" ") || null;
  }
  if (typeof value === "string") return value;
  if (Array.isArray(value)) {
    const parts = value
      .map((item) => (typeof item === "string" ? item : null))
      .filter((item): item is string => Boolean(item));
    return parts.length > 0 ? parts.join(" ") : null;
  }
  return null;
}

function apiErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return extractApiBannerMessage(error.data) ?? fallback;
  }
  return error instanceof Error ? error.message : fallback;
}

function extractApiBannerMessage(data: unknown): string | null {
  if (!data) return null;
  if (typeof data === "string" && data.trim()) return data.trim();
  if (typeof data !== "object" || Array.isArray(data)) return null;

  const source = data as Record<string, unknown>;
  const imageError = normalizeBackendFieldMessage(source.image_draft);
  if (imageError) return imageError;
  const detail = normalizeBackendFieldMessage(source.detail);
  if (detail) return detail;

  const nonField = normalizeBackendFieldMessage(source.non_field_errors);
  if (nonField) return nonField;

  for (const [field, value] of Object.entries(source)) {
    const message = normalizeBackendFieldMessage(value);
    if (message) {
      return `${field}: ${message}`;
    }
  }

  return null;
}

function normalizeDraft(draft: OrganizationPatch): OrganizationPatch {
  return {
    ...draft,
    name: draft.name.trim(),
    org_number: nullableString(draft.org_number),
    email: nullableString(draft.email),
    phone: nullableString(draft.phone),
    phone_region: nullableString(draft.phone_region)?.toUpperCase() ?? null,
    municipalities: draft.municipalities.trim(),
    note: nullableString(draft.note),
    description: nullableString(draft.description),
    website_url: nullableString(draft.website_url),
    facebook_url: nullableString(draft.facebook_url),
    instagram_url: nullableString(draft.instagram_url),
    tiktok_url: nullableString(draft.tiktok_url),
    linkedin_url: nullableString(draft.linkedin_url),
    youtube_url: nullableString(draft.youtube_url),
    tag_ids: uniqueSortedIds(draft.tag_ids),
    category_ids: uniqueSortedIds(draft.category_ids),
    subcategory_ids: uniqueSortedIds(draft.subcategory_ids),
  };
}

function normalizePersonDraft(draft: PersonPayload): PersonPayload {
  return {
    full_name: draft.full_name.trim(),
    title: nullableString(draft.title),
    email: nullableString(draft.email),
    phone: nullableString(draft.phone),
    phone_region: nullableString(draft.phone_region)?.toUpperCase() ?? null,
    municipality: draft.municipality.trim(),
    note: nullableString(draft.note),
    website_url: nullableString(draft.website_url),
    instagram_url: nullableString(draft.instagram_url),
    tiktok_url: nullableString(draft.tiktok_url),
    linkedin_url: nullableString(draft.linkedin_url),
    facebook_url: nullableString(draft.facebook_url),
    youtube_url: nullableString(draft.youtube_url),
    tag_ids: uniqueSortedIds(draft.tag_ids),
    category_ids: uniqueSortedIds(draft.category_ids),
    subcategory_ids: uniqueSortedIds(draft.subcategory_ids),
  };
}

function isEqualShallowOrganizationDraft(a: OrganizationPatch, b: OrganizationPatch): boolean {
  return (
    a.name === b.name &&
    a.org_number === b.org_number &&
    a.email === b.email &&
    a.phone === b.phone &&
    a.phone_region === b.phone_region &&
    a.municipalities === b.municipalities &&
    a.note === b.note &&
    a.description === b.description &&
    a.is_published === b.is_published &&
    a.publish_phone === b.publish_phone &&
    a.website_url === b.website_url &&
    a.facebook_url === b.facebook_url &&
    a.instagram_url === b.instagram_url &&
    a.tiktok_url === b.tiktok_url &&
    a.linkedin_url === b.linkedin_url &&
    a.youtube_url === b.youtube_url &&
    isEqualIdList(a.tag_ids, b.tag_ids) &&
    isEqualIdList(a.category_ids, b.category_ids) &&
    isEqualIdList(a.subcategory_ids, b.subcategory_ids)
  );
}

function nullableString(value: string | null): string | null {
  if (value == null) return null;
  const trimmed = value.trim();
  return trimmed === "" ? null : trimmed;
}

function uniqueSortedIds(values: number[]): number[] {
  return [...new Set(values)].sort((a, b) => a - b);
}

function deriveCategoryIds(
  categories: Array<{ id: number }> | undefined,
  subcategories: Array<{ category: { id: number } }> | undefined,
): number[] {
  if (categories && categories.length > 0) {
    return uniqueSortedIds(categories.map((category) => category.id));
  }
  if (subcategories && subcategories.length > 0) {
    return uniqueSortedIds(subcategories.map((subcategory) => subcategory.category.id));
  }
  return [];
}

async function resolveTagIdsForInput(
  tenantId: number,
  rawInput: string,
  onResolved?: (tags: Tag[]) => void,
): Promise<number[]> {
  const names = parseTagNames(rawInput);
  if (names.length > 5) {
    throw new Error("Du kan legge inn maks 5 tags.");
  }
  if (names.length === 0) return [];

  const existing = await getTags(tenantId);
  const byLowerName = new Map(existing.map((tag) => [tag.name.trim().toLowerCase(), tag]));
  const resolved: Tag[] = [];

  for (const name of names) {
    const lower = name.toLowerCase();
    const existingTag = byLowerName.get(lower);
    if (existingTag) {
      resolved.push(existingTag);
      continue;
    }
    const created = await createTag(tenantId, { name });
    existing.push(created);
    byLowerName.set(lower, created);
    resolved.push(created);
  }

  onResolved?.(existing);
  return uniqueSortedIds(resolved.map((tag) => tag.id));
}

function parseTagNames(value: string): string[] {
  return [...new Set(
    value
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean),
  )].slice(0, 5);
}

function normalizeTagInput(value: string): string {
  return parseTagNames(value).join(", ");
}

function formatTagInput(tags: Array<{ name: string }>): string {
  return normalizeTagInput(tags.map((tag) => tag.name).join(", "));
}

function isDifferentTagInput(a: string, b: string): boolean {
  return normalizeTagSetInput(a) !== normalizeTagSetInput(b);
}

function normalizeTagSetInput(value: string): string {
  return parseTagNames(value)
    .map((item) => item.toLocaleLowerCase("nb"))
    .sort((left, right) => left.localeCompare(right, "nb"))
    .join(",");
}

function isEqualIdList(a: number[], b: number[]): boolean {
  if (a.length !== b.length) return false;
  const normalizedA = uniqueSortedIds(a);
  const normalizedB = uniqueSortedIds(b);
  return normalizedA.every((value, index) => value === normalizedB[index]);
}

function matchesOrganizationOverviewFilter(input: {
  organization: Organization;
  query: string;
  categorySlug: string;
  subcategorySlug: string;
  tagKey: string;
}): boolean {
  const { organization, query, categorySlug, subcategorySlug, tagKey } = input;
  if (categorySlug==="none" ? organization.categories?.length : categorySlug && !(organization.categories ?? []).some((category) => category.slug === categorySlug)) {
    return false;
  }
  if (subcategorySlug && !(organization.subcategories ?? []).some((subcategory) => subcategory.slug === subcategorySlug)) {
    return false;
  }
  if (!matchesEditorTag(organization, tagKey)) {
    return false;
  }

  const normalizedQuery = editorSearchText(query);
  if (!normalizedQuery) return true;

  const haystack = editorSearchText([
    organization.name,
    organization.org_number ?? "",
    organization.email ?? "",
    organization.phone ?? "",
    organization.municipalities ?? "",
    organization.note ?? "",
    organization.description ?? "",
    organization.website_url ?? "",
    organization.instagram_url ?? "",
    organization.tiktok_url ?? "",
    organization.linkedin_url ?? "",
    organization.facebook_url ?? "",
    organization.youtube_url ?? "",
    organization.primary_link ?? "",
    ...(organization.tags ?? []).map((tag) => tag.name),
    ...(organization.internal_tags ?? []).map((tag) => tag.name),
    ...(organization.categories ?? []).map((category) => category.name),
    ...(organization.subcategories ?? []).map((subcategory) => subcategory.name),
    ...((organization.active_people ?? []).map((link) => link.person?.full_name ?? "")),
    ...((organization.active_people ?? []).flatMap((link) =>
      (link.person?.public_contacts ?? []).map((contact) => contact.value ?? ""),
    )),
  ].join(" "));

  return haystack.includes(normalizedQuery);
}

function matchesPersonOverviewFilter(input: {
  person: Person;
  query: string;
  categorySlug: string;
  subcategorySlug: string;
  tagKey: string;
  linkedOrganizationNames: string[];
}): boolean {
  const { person, query, categorySlug, subcategorySlug, tagKey, linkedOrganizationNames } = input;
  if (categorySlug==="none" ? person.categories?.length : categorySlug && !(person.categories ?? []).some((category) => category.slug === categorySlug)) {
    return false;
  }
  if (subcategorySlug && !(person.subcategories ?? []).some((subcategory) => subcategory.slug === subcategorySlug)) {
    return false;
  }
  if (!matchesEditorTag(person, tagKey)) {
    return false;
  }

  const normalizedQuery = editorSearchText(query);
  if (!normalizedQuery) return true;

  const haystack = editorSearchText([
    person.full_name,
    linkedOrganizationNames.length ? "" : person.title ?? "",
    person.email ?? "",
    person.phone ?? "",
    ...(person.contacts ?? []).map(contact => contact.value),
    person.municipality ?? "",
    person.note ?? "",
    person.website_url ?? "",
    person.instagram_url ?? "",
    person.tiktok_url ?? "",
    person.linkedin_url ?? "",
    person.facebook_url ?? "",
    person.youtube_url ?? "",
    ...(person.tags ?? []).map((tag) => tag.name),
    ...(person.internal_tags ?? []).map((tag) => tag.name),
    ...(person.categories ?? []).map((category) => category.name),
    ...(person.subcategories ?? []).map((subcategory) => subcategory.name),
    ...linkedOrganizationNames,
  ].join(" "));

  return haystack.includes(normalizedQuery);
}
