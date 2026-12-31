import type { EditorialEntity } from "./editorialTagForms";
import type {
  Category,
  ExportJob,
  ImportDecision,
  ImportJob,
  ImportRow,
  Organization,
  OrganizationImageCandidate,
  OrganizationImageSearchContext,
  OrganizationImageSearchResult,
  OrganizationImageState,
  ProcessedOrganizationImage,
  OrganizationPerson,
  Paginated,
  PersonContact,
  Person,
  Subcategory,
  Tag,
  Tenant,
  TenantMembership,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";
export const AUTH_ERROR_EVENT = "editor:auth-error";
type AuthUser = {
  id: number;
  username: string;
  display_name?: string;
  can_access_admin?: boolean;
  is_superuser: boolean;
  memberships: TenantMembership[];
};
export type AuthSession = { authenticated: boolean; user: AuthUser | null };
export type AuthErrorDetail = { status: number; path: string };

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(status: number, message: string, data: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function isPaginated<T>(data: T[] | Paginated<T>): data is Paginated<T> {
  return !!data && typeof data === "object" && "results" in data;
}

async function request<T>(path: string, init?: RequestInit, options?: { forbiddenIsLocal?: boolean; preserveReview?:boolean }): Promise<T> {
  const method = (init?.method ?? "GET").toUpperCase();
  const writes = !["GET", "HEAD", "OPTIONS"].includes(method);
  const csrfToken = method === "GET" || method === "HEAD" ? null : getCsrfCookie();
  const isFormData = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const response = await fetch(`${API_BASE}${path}`, {
    credentials: "same-origin",
    ...init,
    headers: {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    const contentType = response.headers.get("content-type") ?? "";
    let data: unknown = null;
    let message = `API ${response.status}: ${response.statusText}`;

    if (contentType.includes("application/json")) {
      data = await response.json();
      message = `API ${response.status}`;
    } else {
      const text = await response.text();
      data = text;
      message = `API ${response.status}: ${text || response.statusText}`;
    }

    // A rejected write must leave the form and its confirmed IDs mounted.
    // Read-side auth checks still return an expired session to the login flow.
    if (!writes && !options?.preserveReview && (response.status === 401 || (response.status === 403 && !options?.forbiddenIsLocal))) {
      notifyAuthError({ status: response.status, path });
    }
    throw new ApiError(response.status, message, data);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

async function requestBlob(path: string, payload: object): Promise<Blob> {
  const csrfToken = getCsrfCookie();
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
    },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    const contentType = response.headers.get("content-type") ?? "";
    const data: unknown = contentType.includes("application/json") ? await response.json() : await response.text();
    if (response.status === 401 || response.status === 403) {
      notifyAuthError({ status: response.status, path });
    }
    throw new ApiError(response.status, `API ${response.status}`, data);
  }
  return response.blob();
}

function notifyAuthError(detail: AuthErrorDetail) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent<AuthErrorDetail>(AUTH_ERROR_EVENT, { detail }));
}

export function onAuthError(listener: (detail: AuthErrorDetail) => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  const handler = (event: Event) => {
    const custom = event as CustomEvent<AuthErrorDetail>;
    listener(custom.detail);
  };
  window.addEventListener(AUTH_ERROR_EVENT, handler);
  return () => window.removeEventListener(AUTH_ERROR_EVENT, handler);
}

function getCsrfCookie(): string | null {
  const match = document.cookie
    .split("; ")
    .find((part) => part.startsWith("csrftoken="));
  return match ? decodeURIComponent(match.split("=")[1]) : null;
}

export async function ensureCsrf(): Promise<void> {
  await request("/api/auth/csrf/");
}

export async function getSession(): Promise<AuthSession> {
  return request<AuthSession>("/api/auth/session/");
}

export async function loginSession(username: string, password: string): Promise<AuthSession> {
  await ensureCsrf();
  return request<AuthSession>("/api/auth/login/", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function logoutSession(): Promise<AuthSession> {
  await ensureCsrf();
  return request<AuthSession>("/api/auth/logout/", {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function getTenants(): Promise<Tenant[]> {
  const data = await request<Tenant[] | Paginated<Tenant>>("/api/tenants/");
  return isPaginated(data) ? data.results : data;
}

export async function getOrganizations(tenantId: number): Promise<Organization[]> {
  const data = await request<Organization[] | Paginated<Organization>>(
    `/api/tenants/${tenantId}/organizations/`,
  );
  return isPaginated(data) ? data.results : data;
}

export async function getInternalTags(tenantId: number): Promise<Pick<Tag, "id" | "name" | "slug">[]> {
  // A private permission denial is not proof that the legacy Editor session expired.
  // Only this optional dictionary treats 403 locally; a genuine 401 still expires it.
  const data = await request<Tag[] | Paginated<Tag>>(`/api/tenants/${tenantId}/internal-tags/`, undefined, { forbiddenIsLocal: true });
  return isPaginated(data) ? data.results : data;
}

export async function getTags(tenantId: number): Promise<Tag[]> {
  const data = await request<Tag[] | Paginated<Tag>>(`/api/tenants/${tenantId}/tags/`);
  return isPaginated(data) ? data.results : data;
}

export async function createTag(
  tenantId: number,
  payload: Pick<Tag, "name">,
): Promise<Tag> {
  return request<Tag>(`/api/tenants/${tenantId}/tags/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getCategories(): Promise<Category[]> {
  const data = await request<Category[] | Paginated<Category>>("/api/categories/");
  return isPaginated(data) ? data.results : data;
}

export async function getSubcategories(categoryId?: number): Promise<Subcategory[]> {
  const suffix = categoryId ? `?category=${categoryId}` : "";
  const data = await request<Subcategory[] | Paginated<Subcategory>>(`/api/subcategories/${suffix}`);
  return isPaginated(data) ? data.results : data;
}

export async function getPersons(tenantId: number): Promise<Person[]> {
  const data = await request<Person[] | Paginated<Person>>(`/api/tenants/${tenantId}/persons/`);
  return isPaginated(data) ? data.results : data;
}

export async function createPerson(
  tenantId: number,
  payload: PersonPayload,
): Promise<Person> {
  return request<Person>(`/api/tenants/${tenantId}/persons/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function patchPerson(
  tenantId: number,
  personId: number,
  payload: Partial<PersonPayload>,
): Promise<Person> {
  return request<Person>(`/api/tenants/${tenantId}/persons/${personId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deletePerson(tenantId: number, personId: number): Promise<void> {
  await request(`/api/tenants/${tenantId}/persons/${personId}/`, {
    method: "DELETE",
  });
}

export async function deleteOrganization(tenantId: number, organizationId: number): Promise<void> {
  await request(`/api/tenants/${tenantId}/organizations/${organizationId}/`, { method: "DELETE" });
}

export async function getOrganizationPeople(tenantId: number): Promise<OrganizationPerson[]> {
  const data = await request<OrganizationPerson[] | Paginated<OrganizationPerson>>(
    `/api/tenants/${tenantId}/organization-people/`,
  );
  return isPaginated(data) ? data.results : data;
}

export async function getPersonContacts(
  tenantId: number,
  personId?: number,
): Promise<PersonContact[]> {
  const suffix = personId ? `?person=${personId}` : "";
  const data = await request<PersonContact[] | Paginated<PersonContact>>(
    `/api/tenants/${tenantId}/person-contacts/${suffix}`,
  );
  return isPaginated(data) ? data.results : data;
}

export type OrganizationPatch = Pick<
  Organization,
  | "name"
  | "org_number"
  | "email"
  | "phone"
  | "municipalities"
  | "note"
  | "description"
  | "is_published"
  | "publish_phone"
  | "website_url"
  | "facebook_url"
  | "instagram_url"
  | "tiktok_url"
  | "linkedin_url"
  | "youtube_url"
> & {
  phone_region: string | null;
  tag_ids: number[];
  internal_tag_names?: string[];
  category_ids: number[];
  subcategory_ids: number[];
};

export type PersonPayload = {
  relation_changes?: import("./relationTitles").RelationChange[];
  full_name: string;
  title: string | null;
  email: string | null;
  phone: string | null;
  phone_region: string | null;
  municipality: string;
  note: string | null;
  website_url: string | null;
  instagram_url: string | null;
  tiktok_url: string | null;
  linkedin_url: string | null;
  facebook_url: string | null;
  youtube_url: string | null;
  tag_ids: number[];
  internal_tag_names?: string[];
  category_ids: number[];
  subcategory_ids: number[];
};

export async function patchOrganization(
  tenantId: number,
  organizationId: number,
  payload: OrganizationPatch,
): Promise<Organization> {
  return request<Organization>(`/api/tenants/${tenantId}/organizations/${organizationId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function refreshOrganizationPreview(
  tenantId: number,
  organizationId: number,
): Promise<Organization> {
  return request<Organization>(`/api/tenants/${tenantId}/organizations/${organizationId}/refresh-preview/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

type ActorImageDraft = { managed?: boolean; draft_id: string; name: string; website_url: string; municipalities: string };
export type ActorImageDraftChoice = {
  draft_id: string;
  approval_ref: string;
  rights_confirmed: true;
  alt_text: string;
  public_credit: string;
};
export type ImageApiMode = "legacy" | "managed" | ActorImageDraft;

function draftFields(mode: ImageApiMode) {
  if (typeof mode !== "object") return {};
  const {draft_id, name, website_url, municipalities} = mode;
  return {draft_id, name, website_url, municipalities};
}

function draftRead(mode: ImageApiMode) {
  return typeof mode === "object" ? { method: "POST", body: JSON.stringify(draftFields(mode)) } : undefined;
}

function organizationImagePath(tenantId: number, organizationId: number, action: string, mode: ImageApiMode = "legacy"): string {
  if (typeof mode === "object") {
    const path = mode.managed ? "managed-image-drafts" : "organizations/image-drafts";
    return `/api/tenants/${tenantId}/${path}/${action}/`;
  }
  return mode === "managed" ? `/api/tenants/${tenantId}/managed-images/${organizationId}/${action}/` : `/api/tenants/${tenantId}/organizations/${organizationId}/images/${action}/`;
}

export async function discoverOfficialImages(tenantId: number,
  organizationId: number,
  mode: ImageApiMode = "legacy",
): Promise<OrganizationImageCandidate[]> {
  const result = await request<{ candidates: OrganizationImageCandidate[] }>(
    organizationImagePath(tenantId, organizationId, "discover", mode),
    { method: "POST", body: JSON.stringify(draftFields(mode)) },
  );
  return result.candidates;
}

export async function getLegacyImageCandidates(tenantId: number,
  organizationId: number,
  mode: ImageApiMode = "legacy",
): Promise<OrganizationImageCandidate[]> {
  if (typeof mode === "object") return [];
  const result = await request<{ candidates: OrganizationImageCandidate[] }>(
    organizationImagePath(tenantId, organizationId, "legacy-candidates", mode),
  );
  return result.candidates;
}

export async function getImageSearchContext(tenantId: number,
  organizationId: number,
  mode: ImageApiMode = "legacy",
): Promise<OrganizationImageSearchContext> {
  return request(organizationImagePath(tenantId, organizationId, "search-context", mode), draftRead(mode));
}

export async function searchBraveImages(tenantId: number,
  organizationId: number,
  payload: {
    query: string;
    municipality?: string | null;
    category_id?: number | null;
    person_id?: number | null;
    query_edited?: boolean;
  },
  mode: ImageApiMode = "legacy",
): Promise<OrganizationImageSearchResult> {
  return request(organizationImagePath(tenantId, organizationId, "brave-search", mode), {
    method: "POST",
    body: JSON.stringify({ ...draftFields(mode), ...payload }),
  });
}

export async function createDirectUrlCandidate(tenantId: number,
  organizationId: number,
  imageUrl: string,
  mode: ImageApiMode = "legacy",
): Promise<OrganizationImageCandidate> {
  const result = await request<{ candidate: OrganizationImageCandidate }>(
    organizationImagePath(tenantId, organizationId, "url-candidate", mode),
    { method: "POST", body: JSON.stringify({ ...draftFields(mode), image_url: imageUrl }) },
  );
  return result.candidate;
}

export async function getCandidatePreview(tenantId: number,
  organizationId: number,
  candidateRef: string,
  options: { original?: boolean } = {},
  mode: ImageApiMode = "legacy",
): Promise<Blob> {
  return requestBlob(organizationImagePath(tenantId, organizationId, "candidate-preview", mode), {
    ...draftFields(mode),
    candidate_ref: candidateRef,
    ...(options.original ? { original: true } : {}),
  });
}

export async function processOrganizationImage(tenantId: number,
  organizationId: number,
  payload: {
    candidate_ref: string;
    image_kind: "photo" | "logo";
    focus_x?: number;
    focus_y?: number;
    zoom?: number;
  },
  mode: ImageApiMode = "legacy",
): Promise<ProcessedOrganizationImage> {
  return request<ProcessedOrganizationImage>(organizationImagePath(tenantId, organizationId, "process", mode), {
    method: "POST",
    body: JSON.stringify({ ...draftFields(mode), ...payload }),
  });
}

export async function processUploadedOrganizationImage(tenantId: number,
  organizationId: number,
  payload: {
    file: File;
    image_kind: "photo" | "logo";
    focus_x?: number;
    focus_y?: number;
    zoom?: number;
  },
  mode: ImageApiMode = "legacy",
): Promise<ProcessedOrganizationImage> {
  const form = new FormData();
  if (typeof mode === "object") for (const [key, value] of Object.entries(draftFields(mode))) form.append(key, String(value));
  form.append("file", payload.file);
  form.append("image_kind", payload.image_kind);
  if (typeof payload.focus_x === "number") form.append("focus_x", String(payload.focus_x));
  if (typeof payload.focus_y === "number") form.append("focus_y", String(payload.focus_y));
  if (typeof payload.zoom === "number") form.append("zoom", String(payload.zoom));
  return request<ProcessedOrganizationImage>(organizationImagePath(tenantId, organizationId, "upload-process", mode), {
    method: "POST",
    body: form,
  });
}

export async function getRenditionPreview(tenantId: number,
  organizationId: number,
  previewRef: string,
  variant: "square" | "landscape" | "share",
  mode: ImageApiMode = "legacy",
): Promise<Blob> {
  return requestBlob(organizationImagePath(tenantId, organizationId, "rendition-preview", mode), {
    preview_ref: previewRef,
    variant,
  });
}

async function imageDecision<T>(tenantId: number, organizationId: number, action: string, payload: object, mode: ImageApiMode): Promise<T> {
  if (mode === "legacy") return request<T>(organizationImagePath(tenantId, organizationId, action), {method:"POST", body:JSON.stringify(payload)});
  const operationId = crypto.randomUUID();
  try {
    return await request<T>(organizationImagePath(tenantId, organizationId, action, mode), {
      method:"POST", headers:{"X-Image-Operation-ID":operationId}, body:JSON.stringify(payload),
    });
  } catch (error) {
    // Never replay an image decision after an unknown COMMIT outcome.
    try {
      const receipt = await request<{committed:boolean; current:boolean; result:T}>(organizationImagePath(tenantId, organizationId, "read-back", mode), {method:"POST",body:JSON.stringify({operation_id:operationId})});
      if (receipt.committed && receipt.current) return receipt.result;
    } catch { /* Keep the original failure and let the panel refresh state. */ }
    throw error;
  }
}

export async function approveOrganizationImage(tenantId: number,
  organizationId: number,
  payload: {
    approval_ref: string;
    expected_revision: number;
    alt_text: string;
    public_credit: string;
    rights_confirmed: boolean;
  },
  mode: ImageApiMode = "legacy",
): Promise<{ selection_id: number; revision: number; status: string; event_id: number }> {
  return imageDecision(tenantId, organizationId, "approve", payload, mode);
}

export async function getOrganizationImageState(tenantId: number,
  organizationId: number,
  mode: ImageApiMode = "legacy",
): Promise<OrganizationImageState> {
  return request(organizationImagePath(tenantId, organizationId, "state", mode), draftRead(mode));
}

export async function completeOrganizationImage(tenantId: number, organizationId: number, expectedRevision: number,
  mode: ImageApiMode = "legacy",
) {
  return imageDecision<{release_id: string; revision: number}>(tenantId, organizationId, "complete", {expected_revision:expectedRevision,confirmed:true}, mode);
}

export async function publishOrganizationImage(tenantId: number, organizationId: number, expectedRevision: number,
  mode: ImageApiMode = "legacy",
) {
  return request<{release_id: string; revision: number}>(organizationImagePath(tenantId, organizationId, "publish", mode), {
    method: "POST", body: JSON.stringify({expected_revision: expectedRevision, confirmed: true}),
  });
}

export async function useOrganizationImageFallback(tenantId: number, organizationId: number, expectedRevision: number,
  mode: ImageApiMode = "legacy",
) {
  return imageDecision(tenantId, organizationId, "fallback", {expected_revision:expectedRevision,confirmed:true}, mode);
}

export async function createOrganization(
  tenantId: number,
  payload: OrganizationPatch & { image_draft?: ActorImageDraftChoice },
): Promise<Organization> {
  return request<Organization>(`/api/tenants/${tenantId}/organizations/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type OrganizationPersonCreate = Pick<
  OrganizationPerson,
  "organization" | "person" | "status" | "publish_person" | "title" | "role"
>;

export async function createOrganizationPerson(
  tenantId: number,
  payload: OrganizationPersonCreate,
): Promise<OrganizationPerson> {
  return request<OrganizationPerson>(`/api/tenants/${tenantId}/organization-people/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type OrganizationPersonPatch = Partial<
  Pick<OrganizationPerson, "status" | "publish_person">
>;

export async function patchOrganizationPerson(
  tenantId: number,
  linkId: number,
  payload: OrganizationPersonPatch,
): Promise<OrganizationPerson> {
  return request<OrganizationPerson>(`/api/tenants/${tenantId}/organization-people/${linkId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteOrganizationPerson(tenantId: number, linkId: number): Promise<void> {
  await request(`/api/tenants/${tenantId}/organization-people/${linkId}/`, {
    method: "DELETE",
  });
}

export type PersonContactPayload = {
  person: number;
  type: "EMAIL" | "PHONE";
  value: string;
  phone_region?: string | null;
  is_primary: boolean;
  is_public: boolean;
};

export async function createPersonContact(
  tenantId: number,
  payload: PersonContactPayload,
): Promise<PersonContact> {
  return request<PersonContact>(`/api/tenants/${tenantId}/person-contacts/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function patchPersonContact(
  tenantId: number,
  contactId: number,
  payload: Partial<Omit<PersonContactPayload, "person">>,
): Promise<PersonContact> {
  return request<PersonContact>(`/api/tenants/${tenantId}/person-contacts/${contactId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deletePersonContact(
  tenantId: number,
  contactId: number,
): Promise<void> {
  await request(`/api/tenants/${tenantId}/person-contacts/${contactId}/`, {
    method: "DELETE",
  });
}

export type ImportJobCreatePayload = {
  source_type: ImportJob["source_type"];
  import_mode: ImportJob["import_mode"];
  phone_region?: string | null;
};

export async function getImportJobs(tenantId: number): Promise<ImportJob[]> {
  const data = await request<ImportJob[] | Paginated<ImportJob>>(`/api/tenants/${tenantId}/import-jobs/`);
  return isPaginated(data) ? data.results : data;
}

export async function createImportJob(tenantId: number, payload: ImportJobCreatePayload): Promise<ImportJob> {
  return request<ImportJob>(`/api/tenants/${tenantId}/import-jobs/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getImportJob(tenantId: number, importJobId: number): Promise<ImportJob> {
  return request<ImportJob>(`/api/tenants/${tenantId}/import-jobs/${importJobId}/`);
}

export async function uploadImportJobFile(tenantId: number, importJobId: number, file: File): Promise<ImportJob> {
  await ensureCsrf();
  const form = new FormData();
  form.append("file", file);
  return request<ImportJob>(`/api/tenants/${tenantId}/import-jobs/${importJobId}/upload/`, {
    method: "POST",
    body: form,
  });
}

export async function previewImportJob(tenantId: number, importJobId: number): Promise<ImportJob> {
  return request<ImportJob>(`/api/tenants/${tenantId}/import-jobs/${importJobId}/preview/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export async function generateImportJobAi(
  tenantId: number,
  importJobId: number,
  payload: { retry_failed?: boolean; batch_size?: number } = {},
): Promise<ImportJob> {
  return request<ImportJob>(`/api/tenants/${tenantId}/import-jobs/${importJobId}/generate-ai/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export type ImportRowsQuery = {
  status?: string;
  action?: string;
  search?: string;
  page?: number;
};

export async function getImportRows(
  tenantId: number,
  importJobId: number,
  query: ImportRowsQuery = {},
): Promise<Paginated<ImportRow>> {
  const params = new URLSearchParams();
  if (query.status) params.set("status", query.status);
  if (query.action) params.set("action", query.action);
  if (query.search) params.set("search", query.search);
  if (query.page) params.set("page", String(query.page));
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return request<Paginated<ImportRow>>(`/api/tenants/${tenantId}/import-jobs/${importJobId}/rows/${suffix}`);
}

export type ImportDecisionPayload = {
  row_id: number;
  decisions: Array<{
    decision_type: ImportDecision["decision_type"];
    payload_json?: Record<string, unknown>;
  }>;
};

export async function saveImportJobDecisions(
  tenantId: number,
  importJobId: number,
  rows: ImportDecisionPayload[],
): Promise<{ results: Array<{ row_id: number; decisions: ImportDecision[] }> }> {
  return request(`/api/tenants/${tenantId}/import-jobs/${importJobId}/decisions/`, {
    method: "POST",
    body: JSON.stringify({ rows }),
  });
}

export async function commitImportJob(
  tenantId: number,
  importJobId: number,
  skipUnresolved: boolean,
): Promise<ImportJob> {
  return request<ImportJob>(`/api/tenants/${tenantId}/import-jobs/${importJobId}/commit/`, {
    method: "POST",
    body: JSON.stringify({ skip_unresolved: skipUnresolved }),
  });
}

export function getImportJobErrorReportUrl(tenantId: number, importJobId: number): string {
  return `${API_BASE}/api/tenants/${tenantId}/import-jobs/${importJobId}/error-report/`;
}

export type ExportJobCreatePayload = {
  export_type: ExportJob["export_type"];
  format: ExportJob["format"];
  filters_json: Record<string, unknown>;
  selected_fields_json: string[];
};

export async function getExportJobs(tenantId: number, managed=false): Promise<ExportJob[]> {
  const data = await request<ExportJob[] | Paginated<ExportJob>>(`/api/tenants/${tenantId}/${managed?"managed-":""}export-jobs/`);
  return isPaginated(data) ? data.results : data;
}

export async function createExportJob(tenantId: number, payload: ExportJobCreatePayload, managed=false): Promise<ExportJob> {
  return request<ExportJob>(`/api/tenants/${tenantId}/${managed?"managed-":""}export-jobs/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getExportJob(tenantId: number, exportJobId: number, managed=false): Promise<ExportJob> {
  return request<ExportJob>(`/api/tenants/${tenantId}/${managed?"managed-":""}export-jobs/${exportJobId}/`);
}

export function getExportJobFileUrl(fileUrl: string | null): string | null {
  if (!fileUrl) return null;
  if (fileUrl.startsWith("http://") || fileUrl.startsWith("https://")) return fileUrl;
  return `${API_BASE}${fileUrl}`;
}

export type ManagementMembership = { username: string; role: string; is_active: boolean; expected_updated_at: string | null };
export type ManagementContext = {
  enabled: boolean;
  published_agreements: {id: number; domain_id: number; version: number; text: string; effective_at: string; legal_approval_reference: string}[];
  memberships: {tenant_id: number; tenant_name: string; domain_id: number; role: string;
    agreement: null | {id: number; version: number; text: string; effective_at: string}}[];
  grants: {action: string; tenant_id: number | null; tenant_name: string | null; domain_id: number; domain_name: string}[];
  acceptances: {id: number; agreement_id: number; domain_id: number; version: number; revoked: boolean}[];
};
export const getManagementContext = () => request<ManagementContext>("/api/auth/access-management/");
export const getManagedMemberships = (domain: number, tenant: number) =>
  request<ManagementMembership[]>(`/api/auth/access-management/domains/${domain}/tenants/${tenant}/memberships/`);
export const saveManagedMembership = (domain: number, tenant: number, data: ManagementMembership) =>
  request<ManagementMembership>(`/api/auth/access-management/domains/${domain}/tenants/${tenant}/memberships/`, {method: "POST", body: JSON.stringify(data)});
export const publishSharingAgreement = (domain: number, data: {version: number; text: string; effective_at: string; legal_approval_reference: string; approved: boolean}) =>
  request(`/api/auth/access-management/domains/${domain}/agreements/`, {method: "POST", body: JSON.stringify(data)});
export const acceptSharingAgreement = (domain: number, tenant: number, agreement: number) =>
  request(`/api/auth/access-management/domains/${domain}/acceptances/`, {method: "POST", body: JSON.stringify({tenant_id: tenant, agreement_id: agreement, confirmed: true})});
export const revokeSharingAcceptance = (id: number) =>
  request(`/api/auth/access-management/acceptances/${id}/revoke/`, {method: "POST", body: "{}"});

export type EditorialTag = { id: number; name: string; slug: string; kind: "shared_editorial" | "internal" };
export type EditorialTagContext = { mode: "legacy" | "unavailable" | "shared"; enabled: boolean; profile_journey?: boolean; contact_journey?: boolean; shared_catalog?: EditorialTag[]; can_create_shared?: boolean };
export type ProfileEditorialTags = {
  shared: EditorialTag[]; internal: EditorialTag[]; internal_catalog: EditorialTag[];
  revision: string; can_write_shared: boolean; can_write_internal: boolean;
};
export function getEditorialTagContext(tenant: number) {
  return request<EditorialTagContext>(`/api/tenants/${tenant}/editorial-tags/`, undefined, { forbiddenIsLocal: true });
}
export function getProfileEditorialTags(tenant: number, kind: "organization" | "person", id: number) {
  return request<ProfileEditorialTags>(`/api/tenants/${tenant}/editorial-tags/${kind}/${id}/`, undefined, { forbiddenIsLocal: true });
}
export function createSharedEditorialTag(tenant: number, name: string) {
  return request<EditorialTag>(`/api/tenants/${tenant}/editorial-tags/`, {method:"POST",body:JSON.stringify({kind:"shared_editorial",name})});
}
export function saveProfileEditorialTags(tenant: number, kind: "organization" | "person", id: number, payload: {revision: string; shared_ids: number[]; internal_names: string[]; operation_id: string}) {
  return request<{revision:string;saved:boolean}>(`/api/tenants/${tenant}/editorial-tags/${kind}/${id}/`, {method:"PUT",body:JSON.stringify(payload)});
}
export function readBackEditorialTags(tenant: number, kind: "organization" | "person", id: number, before_revision: string, operation_id: string) {
  return request<{committed:boolean;current:boolean;revision:string}>(`/api/tenants/${tenant}/editorial-tags/${kind}/${id}/read-back/`, {method:"POST",body:JSON.stringify({before_revision,operation_id})});
}

export type ManagedCardChannel = {id:number; type:"EMAIL"|"PHONE"; value:string; is_primary:boolean;
  phone_dial_uri:string|null; phone_country_calling_code_hint:string|null};
export type ManagedCardRelation = ContactRelation & {actor_published:boolean; organization_name:string};
export type ManagedCardTag = {category_id?:number;id:number; name:string; slug:string};
export type ManagedProfileRow = {id:number; org_number?:string|null; website_url?:string|null; place_text?:string;
  place_names?:string[]; place_search?:string;phone?:string|null; phone_dial_uri?:string|null;phone_country_calling_code_hint?:string|null;publish_phone?:boolean;
  facebook_url?:string|null;instagram_url?:string|null;tiktok_url?:string|null;linkedin_url?:string|null;youtube_url?:string|null;
  categories?:ManagedCardTag[]; subcategories?:ManagedCardTag[]; contacts?:ManagedCardChannel[]; relations?:ManagedCardRelation[]; name?:string; full_name?:string; description?:string|null; email?:string|null; is_published?:boolean; note:string|null; note_state:string; tags:EditorialTag[]; internal_tags:EditorialTag[]; image?:{kind:string;square:{url:string}}|null};
export type ManagedValues = Record<string,string|boolean|number[]|null>;
export type ActorPreview = {places:string[]; image:{url:string;alt:string;credit?:string}|null;
  people:{person_id?:number;municipality?:string;full_name:string;title?:string;role?:string;public_contacts:{type:string;value:string;dial_uri?:string|null}[]}[]};
export type ActorContactCommand={person_id:number;revision:string;relation:ContactRelationPatch};
export type ManagedProfile = {shared_names?:string[];publication?:{revision:string;tag_names?:string[];people:(ActorPreview["people"][number]&{person_id:number;municipality?:string})[]}|null;preview?:ActorPreview;core:ManagedValues; note:{state:string;value:string|null;revision:number}; revision:string; can_write_core:boolean;can_publish:boolean;can_write_private:boolean};
export function getManagedProfiles(tenant:number,entity:EditorialEntity) {
  return request<ManagedProfileRow[]>(`/api/tenants/${tenant}/managed-profiles/${entity}/`,undefined,{forbiddenIsLocal:true});
}
export function getManagedProfile(tenant:number,entity:EditorialEntity,id:number) {
  return request<ManagedProfile>(`/api/tenants/${tenant}/managed-profiles/${entity}/${id}/`,undefined,{forbiddenIsLocal:true});
}
export function saveManagedProfile(tenant:number,entity:EditorialEntity,id:number,payload:{actor_contacts?:ActorContactCommand[];publication_revision?:string;revision:string;operation_id:string;values:ManagedValues;note_patch:{action:"set";value:string|null}|{action:"delete"}|null;tag_patch:{shared_ids:number[];internal_names:string[]}|null;confirmed_public:boolean}) {
  return request<{saved:boolean;revision:string}>(`/api/tenants/${tenant}/managed-profiles/${entity}/${id}/`,{method:"PUT",body:JSON.stringify(payload)});
}
export function readBackManagedProfile(tenant:number,entity:EditorialEntity,id:number,before_revision:string,operation_id:string) {
  return request<{committed:boolean;current:boolean;revision:string}>(`/api/tenants/${tenant}/managed-profiles/${entity}/${id}/read-back/`,{method:"POST",body:JSON.stringify({before_revision,operation_id})});
}

export type ImageHomeRevision={organization_id:number;assignment_id:number;tenant_id:number;revision:number};
export type ImageHomeContext={revision:ImageHomeRevision;home_tenant_name:string;targets:{assignment_id:number;tenant_id:number;name:string}[];can_write_private_image:boolean};
export function getImageHome(tenant:number,id:number){return request<ImageHomeContext>(`/api/tenants/${tenant}/image-home/${id}/`,undefined,{forbiddenIsLocal:true});}
export function transferImageHome(tenant:number,id:number,payload:{expected_revision:ImageHomeRevision;target_assignment_id:number;operation_id:string;confirmed:boolean}){return request<ImageHomeRevision>(`/api/tenants/${tenant}/image-home/${id}/`,{method:"PUT",body:JSON.stringify(payload)});}
export function readBackImageHome(tenant:number,id:number,operation_id:string){return request<{committed:boolean;current:boolean}>(`/api/tenants/${tenant}/image-home/${id}/read-back/`,{method:"POST",body:JSON.stringify({operation_id})});}

export type ContactChannel = {id:number;type:"EMAIL"|"PHONE";value:string;normalization_region:string|null;is_primary:boolean};
export type ContactRelation = {id?:number;organization_id:number;organization_name?:string;title:string|null;role:string|null;status:"ACTIVE"|"INACTIVE";publish_person:boolean;preferred_email_ids?:number[];public_contact_ids:number[]};
export type ContactProfile = {public_places?:string[];full_name:string;contacts:ContactChannel[];relations:ContactRelation[];revision:string;can_write:boolean;actors:{id:number;name:string;is_published:boolean}[]};
export type ContactDraftRow = {key:string;id:number|null;type:"EMAIL"|"PHONE";value:string;region:string|null;is_primary:boolean;action:"SET"|"KEEP"|"DELETE"};
export type ContactRelationPatch = {action:"SET"|"DELETE"|"PERSON";preferred_email_keys?:string[];organization_id:number;role?:string|null;title?:string|null;status?:"ACTIVE"|"INACTIVE";publish_person?:boolean;public_contact_keys?:string[]};
export type PersonPatch=Pick<Parameters<typeof saveManagedProfile>[3],"values"|"note_patch"|"tag_patch"> & {revision:string|null};
export type ContactPayload = {profile_patch?:PersonPatch;expected_public?:{id:number;name:string}[];place?:{id:number;revision_token:string};revision:string;operation_id:string;full_name:string;contact_patch:{action:"KEEP"}|{action:"EDIT";rows:ContactDraftRow[]};relation_patch:ContactRelationPatch[];confirmed_public:boolean};
export type ContactPreview = {actor_published:boolean;draft:true;people:{person_id?:number;municipality?:string;full_name:string;title?:string;role?:string;public_contacts:{type:string;value:string;dial_uri:string|null}[]}[]};
const contactPath=(tenant:number,person:number)=>`/api/tenants/${tenant}/contact-profiles/${person}/`;
export const getContactProfile=(tenant:number,person:number)=>request<ContactProfile>(contactPath(tenant,person),undefined,{forbiddenIsLocal:true});
export const saveContactProfile=(tenant:number,person:number,payload:ContactPayload)=>request<{saved:true;revision:string}>(contactPath(tenant,person),{method:"PUT",body:JSON.stringify(payload)});
export const readBackContact=(tenant:number,person:number,before_revision:string,operation_id:string)=>request<{committed:boolean;current:boolean}>(contactPath(tenant,person)+"read-back/",{method:"POST",body:JSON.stringify({before_revision,operation_id})});
export const previewContact=(tenant:number,person:number,payload:unknown)=>request<ContactPreview>(contactPath(tenant,person)+"preview/",{method:"POST",body:JSON.stringify(payload)});
export const createContactPerson=(tenant:number,actor:number|null,payload:Omit<ContactPayload,"revision">)=>request<{person_id:number;saved:true}>(`/api/tenants/${tenant}/contact-persons/${actor===null?"new":"at/"+actor}/`,{method:"POST",body:JSON.stringify(payload)});
export const readBackContactCreation=(tenant:number,operation_id:string)=>request<{committed:boolean;current:boolean;person_id:number|null}>(`/api/tenants/${tenant}/contact-persons/read-back/`,{method:"POST",body:JSON.stringify({operation_id})});
export const previewNewContact=(tenant:number,actor:number,payload:unknown)=>request<ContactPreview>(`/api/tenants/${tenant}/contact-persons/at/${actor}/preview/`,{method:"POST",body:JSON.stringify(payload)});
export const getActorContacts=(tenant:number,actor:number)=>request<{person_id:number;person__full_name:string;title:string|null;role:string|null;status:string;publish_person:boolean}[]>(`/api/tenants/${tenant}/contact-actors/${actor}/`,undefined,{forbiddenIsLocal:true});

export type PlaceRecord={id:number;name:string;country_code:string;kind:string;region:string;municipality:string;locality:string;status:string;revision?:number;revision_token?:string};
export type CatalogPlace=PlaceSource & {key:string;source_digest:string};
export type PlaceSource={draft_source?:CatalogPlace;key?:string;confirmation_token?:string;place_type?:string;name:string;country_code:string;kind:string;region:string;municipality:string;namespace:string;external_id:string;version:string;current?:boolean;attribution:string;source_url:string};
export type PlaceContext={enabled:boolean;can_create:boolean;provider_lookup?:boolean;geographic_suggestions?:boolean};
export type PlaceDraftRow={key:string;id:number|null;place_id:number;role:string;is_primary:boolean;is_public:boolean;active:boolean;raw_text:string;action:"SET"|"KEEP"|"REMOVE"};
export type PlaceProfile={entity_id:number;entity_type:"organization"|"person";name:string;revision:string;legacy_text:string|null;can_write:boolean;rows:(Omit<PlaceDraftRow,"key"|"action">&{id:number;place:PlaceRecord})[]};
export type PlaceAdvice={suggestions:{tenant_id:number;name:string;reasons:{place_id:number;label:string;namespace:string;code:string;source_version:string;ruleset_version:number}[]}[];fallbacks:{place_id:number;reason:string}[];advisory_only:true;writes:0};
const placesPath=(tenant:number)=>`/api/tenants/${tenant}/places/`;
const placeProfilePath=(tenant:number,kind:string,id:number)=>`/api/tenants/${tenant}/place-profiles/${kind}/${id}/`;
export const getPlaceContext=(tenant:number)=>request<PlaceContext>(placesPath(tenant)+"context/",undefined,{forbiddenIsLocal:true});
export const searchPlaces=(tenant:number,q:string,country:string)=>request<{places:PlaceRecord[];history:PlaceRecord[];sources:PlaceSource[];countries:Record<string,string>}>(placesPath(tenant)+`?q=${encodeURIComponent(q)}&country_code=${encodeURIComponent(country)}`,undefined,{forbiddenIsLocal:true});
export const lookupPlaceSource=(tenant:number,query:string)=>request<{sources:PlaceSource[]}>(placesPath(tenant)+"source-lookup/",{method:"POST",body:JSON.stringify({query})},{forbiddenIsLocal:true});
export const createPlace=(tenant:number,payload:unknown)=>request<{place:PlaceRecord;created:boolean}>(placesPath(tenant),{method:"POST",body:JSON.stringify(payload)},{forbiddenIsLocal:true});
export const readBackPlace=(tenant:number,operation_id:string)=>request<{committed:boolean;current:boolean;place?:PlaceRecord}>(placesPath(tenant)+"read-back/",{method:"POST",body:JSON.stringify({operation_id})},{forbiddenIsLocal:true});
export const getPlaceProfile=(tenant:number,kind:string,id:number)=>request<PlaceProfile>(placeProfilePath(tenant,kind,id),undefined,{forbiddenIsLocal:true});
export const savePlaceProfile=(tenant:number,kind:string,id:number,payload:{revision:string;operation_id:string;rows:PlaceDraftRow[];confirmed_public:boolean})=>request(placeProfilePath(tenant,kind,id),{method:"PUT",body:JSON.stringify(payload)},{forbiddenIsLocal:true});
export const readBackPlaceProfile=(tenant:number,kind:string,id:number,before_revision:string,operation_id:string)=>request<{committed:boolean;current:boolean}>(placeProfilePath(tenant,kind,id)+"read-back/",{method:"POST",body:JSON.stringify({before_revision,operation_id})},{forbiddenIsLocal:true});
export const getPlaceAdvice=(tenant:number,place_ids:number[],chosen_tenant_id?:number)=>request<PlaceAdvice>(placesPath(tenant)+"geography/suggestions/",{method:"POST",body:JSON.stringify({place_ids,...(chosen_tenant_id?{chosen_tenant_id}:{})})},{forbiddenIsLocal:true});

export type ImportV2Candidate = {tag_rule_fields?:string[];original_fields?: Record<string,string>;key:string;type:string;source_id:string;fields:Record<string,unknown>;conflicts:Record<string,unknown[]>;contacts:Record<string,unknown>[];contact_choices?:{contact_source_id:string;publish_contact?:boolean;conflicts?:boolean[]}[];refs:unknown[];problems:{code:string;field?:string}[]};
export type ImportV2Settings = {name:string;reviewer_id:number;phone_country:string;enrichment:string};
export type ImportPhoneOwner = "actor"|"person"|"omit";
export type ImportProfileType = "actor" | "person" | "mixed";
export type ImportContactMapping = {column:string;kind:"PHONE"|"EMAIL";owners:"actor"|"person"|Record<string,ImportPhoneOwner>};
export type ImportCardSummary = {main_cards?:number;link_example?:{actor:string|null;person:string|null}|null};
export type ImportRowMeaning = {link_rows?:boolean;row_groups?:Record<string,boolean>};
export type ImportMappingPreview = ImportCardSummary & {
  groups_pending?:boolean;
  row_groups?:{sheet:string;key:string;name:string;kind:"actor"|"person";rows:number[]}[];
  basis:string; correction:boolean; unchanged:boolean; before:Record<string,number>; counts:Record<string,number>;
  contacts:number; retained_rules:number; removed_rules:string[]; removed_exclusions:number; new_selection:boolean;
  reviewed:number; images:number; analyzed:boolean;
};
export type ImportV2Mapping = Record<string,ImportRowMeaning & {profile_type?:ImportProfileType;contacts?:ImportContactMapping[];phone?:{column:string;owners:"actor"|"person"|Record<string,ImportPhoneOwner>};place_owner?:"actor"|"person";entities:Record<string,Record<string,string>>;ignored:string[];deferred:string[]}>;
export type ImportV2Selection = {scope:string;type?:string|null;filter?:string|null;keys?:string[];selection_key?:string;target_keys?:string[]};
export type ImportV2State = {id:number;status?:string;revision:number;review_started?:boolean;operation_id:string;source_id:string;source_availability:string;source_version:number;source_format:string;payload:{settings:ImportV2Settings;branch:string;mapping:ImportV2Mapping;mapping_complete:boolean;candidates:ImportV2Candidate[];excluded_candidate_keys?:string[];rules:{selection_key:string;target_keys:string[];field:string;mode:string;value:unknown}[];selection:ImportV2Selection};summary:ImportCardSummary & {missing_place_scope?:{total:number;missing:number;sourced:number;excluded:number;already_set:number};counts:Record<string,number>;enrichment_counts?:Record<string,number>;selection_count:number;candidate_problems:number;effects:{field:string;selection_key:string;count:number;place_values:number;profiles?:number}[];applied_effects:{field:string;count:number;place_values:number;profiles?:number}[];analysis_available:false}};
export type ImportV2Context = {enabled:boolean;google_client_id?:string;analysis_available?:boolean;analysis_dashboard?:boolean;review_available?:boolean;reviewers?:{id:number;name:string}[];countries?:string[];calling_codes?:Record<string,number>;contract?:{version:string;sheets:Record<string,string[]>;types:Record<string,string>;categories:Record<string,string>;subcategories:Record<string,string[]>}};
export type ImportV2Source = {suggestions:Record<string,{column:string;channel?:"PHONE"|"EMAIL";phones?:{row:number;value:string}[];target:[string,string]|null;status:string;samples:string[]}[]>;sheets:Record<string,{headers:string[];rows_count:number;suggested_profile?:ImportProfileType|null}>};
const importV2Path=(tenant:number)=>`/api/tenants/${tenant}/import-v2/`;
export const getImportV2Context=(tenant:number)=>request<ImportV2Context>(importV2Path(tenant)+"context/",undefined,{forbiddenIsLocal:true});
export type ImportJobSummary={id:number;name:string;revision:number;status:string;is_owner?:boolean;delete_after?:string|null};
export const changeImportRetention=(tenant:number,id:number,action:"resume"|"cancel",revision:number)=>
  request<{status:"CANCELLED"|"DRAFT"}>(importV2Path(tenant)+`jobs/${id}/retention/`,{
    method:"POST",body:JSON.stringify({action,expected_revision:revision}),
  },{forbiddenIsLocal:true});
export const listImportV2Jobs=(tenant:number)=>request<{jobs:ImportJobSummary[]}>(importV2Path(tenant)+"jobs/",undefined,{forbiddenIsLocal:true});
export const readImportV2=(tenant:number,id:number)=>request<ImportV2State>(importV2Path(tenant)+`jobs/${id}/`,undefined,{forbiddenIsLocal:true});
export const importV2Source=(tenant:number,id:number)=>request<ImportV2Source>(importV2Path(tenant)+`jobs/${id}/source/`,undefined,{forbiddenIsLocal:true});
export const previewImportMapping=(tenant:number,id:number,expected_revision:number,mapping:ImportV2Mapping,signal:AbortSignal)=>
  request<ImportMappingPreview>(importV2Path(tenant)+"jobs/"+id+"/source/",{method:"POST",body:JSON.stringify({expected_revision,mapping}),signal},{forbiddenIsLocal:true});
export const importMappingColumn=(tenant:number,id:number,sheet:string,column:string,signal:AbortSignal)=>
  request<{values:{row:number;value:string}[]}>(importV2Path(tenant)+"jobs/"+id+"/source/",{method:"POST",body:JSON.stringify({sheet,column}),signal},{forbiddenIsLocal:true});
export const createImportV2=(tenant:number,data:FormData)=>request<ImportV2State>(importV2Path(tenant)+"jobs/",{method:"POST",body:data});
export const saveImportV2=(tenant:number,id:number,data:unknown)=>request<ImportV2State>(importV2Path(tenant)+`jobs/${id}/`,{method:"PUT",body:JSON.stringify(data)});
export const readBackImportV2=(tenant:number,id:number,op:string)=>request<{committed:boolean;current:boolean;ack_revision:number|null;current_revision:number}>(importV2Path(tenant)+`jobs/${id}/read-back/`,{method:"POST",body:JSON.stringify({operation_id:op})});
export const readBackImportV2Create=(tenant:number,op:string)=>request<{committed:boolean;job?:ImportV2State}>(importV2Path(tenant)+"create-read-back/",{method:"POST",body:JSON.stringify({operation_id:op})});
export const importV2Download=(tenant:number,artifact:string)=>`${API_BASE}${importV2Path(tenant)}download/${artifact}/`;

export type ImportAnalysisStatus = {
  id: number;
  revision: number;
  current_revision: number;
  mode: "BASIS_CHECK" | "MATCHING" | "ENRICHMENT" | "ENRICHMENT_AND_IMAGES" | "INTEGRATED";
  analysis_version?: number;
  source_rows?: number;
  source_issues?: number;
  proposed_review_actions?: number;
  enrichment_outcomes?: Record<string,number>;
  candidates?: number;
  reviewed?: number;
  approved?: number;
  candidate_groups?: Record<ImportAnalysisGroup,number>;
  stages?: Record<string,Partial<Record<"WAITING"|"LEASED"|"SUCCEEDED"|"FAILED"|"STOPPED",number>>>;
  status: "WAITING" | "RUNNING" | "COMPLETED" | "FAILED" | "STALE" | "ACCESS_REVOKED" | "SOURCE_UNAVAILABLE";
  total: number;
  waiting: number;
  running: number;
  completed: number;
  failed: number;
  stopped: number;
};
const analysisPath = (tenant: number, job: number) => importV2Path(tenant) + `jobs/${job}/analysis/`;
export const getImportAnalysisStatus = (tenant: number, job: number, signal?: AbortSignal) =>
  request<{analysis: ImportAnalysisStatus | null}>(analysisPath(tenant, job), {signal}, {forbiddenIsLocal: true});
export type SearchConsent={basis:string;ordinals:number[];model?:{basis:string;ordinals:number[];verified_context?:true}};
export type SearchOverview={available:false}|{available:true;revision:number;basis:string;rows:{ordinal:number;name:string;place?:string}[];remaining:number;
  registry_only?:boolean;
  brave_available?:boolean;model?:{model_id:string;basis:string;ordinals:number[];tasks:string[];remaining:number;warning:boolean;selectable:boolean;
    research?:boolean;automatic?:boolean;simulated?:boolean;verified_context?:boolean;max_usd?:number;max_tools?:number}};
export type SearchPurpose="REGISTRY"|"OFFICIAL"|"SOCIAL"|"IMAGE"|"PAGE";
export type SearchOffer={status:string;remaining?:number;contact_status?:"EMPTY"|"FAILED"|"FOUND";selectable?:boolean;warning?:boolean;tasks?:Record<string,string>;hits?:RegistrySearchHit[];domains?:{domain:string;name_in_title:boolean;url?:string}[];sources?:ImportReviewDetail["sources"]};
export const importSearchOverview=(tenant:number,job:number,signal?:AbortSignal)=>
  request<SearchOverview>(analysisPath(tenant,job)+"selection/",{signal},{forbiddenIsLocal:true});
export const importSearchOffer=(tenant:number,job:number,revision:number,ordinal:number,expected_revision:number,purpose:SearchPurpose|"MODEL",feedback?:string)=>
  request<SearchOffer>(analysisPath(tenant,job)+"selection/",{method:"POST",signal:reviewSignal(),
    body:JSON.stringify({ordinal,revision,expected_revision,purpose,feedback})},{forbiddenIsLocal:true});
export const readImportModel=(tenant:number,job:number,revision:number,ordinal:number,expected:number,signal:AbortSignal)=>
  request<SearchOffer>(importReviewPath(tenant,job)+ordinal+"/model/?revision="+revision+"&expected_revision="+expected,
    {signal:reviewSignal(signal)},{preserveReview:true});
export const startImportAnalysis = (tenant: number, job: number, revision: number, operation: string, selection?:SearchConsent) =>
  request<ImportAnalysisStatus>(analysisPath(tenant, job), {
    method: "POST",
    body: JSON.stringify({expected_revision: revision, operation_id: operation,selection}),
  }, {forbiddenIsLocal: true});
export const readBackImportAnalysis = (tenant: number, job: number, operation: string) =>
  request<{committed: boolean; analysis: ImportAnalysisStatus | null}>(analysisPath(tenant, job) + "read-back/", {
    method: "POST",
    body: JSON.stringify({operation_id: operation}),
  }, {forbiddenIsLocal: true});

export type ImportAnalysisGroup = "READY" | "NEEDS_CHOICE" | "BLOCKED" | "SKIPPED";
export type ImportAnalysisResult = {
  ordinal: number;
  candidate_kind: "actor" | "person" | "link" | "place";
  outcome: string;
  data: {targets: {id:number; label?:string; signals:string[]; conflicts?:string[]}[];
    source_duplicates: {ordinal:number; signals:string[]}[]; problems:string[]};
  review?: {group:ImportAnalysisGroup; problems:string[]; proposed_action:string; place_outcome:string|null};
  enrichment?: {level:string; outcome:string; sources:{operation:number; outcome:string; data:{provider?:string; source?:{url:string}; values?:Record<string,unknown>; model_proposal?:{description:string}}}[]};
  image?: {outcome:string; count:number; organization_id:number|null};
};
export const getImportAnalysisResults = (tenant:number, job:number, revision:number, offset:number, group:ImportAnalysisGroup|"", signal?:AbortSignal) => {
  const params = new URLSearchParams({revision:String(revision),offset:String(offset)});
  if (group) params.set("group",group);
  return request<{results:ImportAnalysisResult[];next_offset:number|null}>(`${analysisPath(tenant,job)}results/?${params}`,{signal},{forbiddenIsLocal:true});
};
export type ImportImageScope = {revision:number; organization_id:number|null};
export type ImportPreparedImage = {id:number; ordinal:number; kind:string; rendition_set_id:number|null; status:"PREPARED"; operation_id:string};
export type ImportApprovedImage = {id:number; operation_id?:string; revision:number; status:"APPROVED"; preparation:ImportPreparedImage};
export type ImportImageState = {expires_in_ms?:number|null;keep_preview_url?:string|null;image:ImportApprovedImage|null; prepared:ImportPreparedImage|null; revision:number; rights_text:string; network_available:boolean; keep_status:string|null; stale_image:boolean; image_error:string|null;
  suggestions?:{status:string;provider:string|null;website:boolean;can_renew:boolean;remaining:number;exhausted:boolean;
    can_fallback?:boolean;can_search?:boolean;svg_only?:boolean};
  candidates:{ref:string;provider:string;domain:string;suggested_kind?:"photo"|"logo"|null}[]};
const importImagePath = (tenant:number,job:number,ordinal:number) => analysisPath(tenant,job)+`images/${ordinal}/`;
const scopeQuery = ({revision,organization_id}:ImportImageScope) => new URLSearchParams({revision:String(revision),organization_id:organization_id===null?"":String(organization_id)});
export const getImportImageState = (tenant:number,job:number,ordinal:number,scope:ImportImageScope,signal?:AbortSignal) =>
  request<ImportImageState>(importImagePath(tenant,job,ordinal)+`?${scopeQuery(scope)}`,{signal},{forbiddenIsLocal:true});
export const renewImportImages = (tenant:number,job:number,ordinal:number,scope:ImportImageScope,operationId:string,
  options?:{failed_refs:string[]}|{query:string}) =>
  request<ImportImageState>(importImagePath(tenant,job,ordinal)+"renew/",{
    method:"POST",body:JSON.stringify({...scope,operation_id:operationId,...options}),
  },{forbiddenIsLocal:true});
export const prepareImportImage = (tenant:number,job:number,ordinal:number,command:Record<string,unknown>,file?:File) => {
  const payload = new FormData();
  if (file) { payload.set("command",JSON.stringify(command)); payload.set("file",file); }
  return request<ImportPreparedImage>(importImagePath(tenant,job,ordinal),{method:"POST",body:file?payload:JSON.stringify(command)},{forbiddenIsLocal:true});
};
export const approveImportImage = (tenant:number,job:number,ordinal:number,command:Record<string,unknown>) =>
  request<ImportApprovedImage>(importImagePath(tenant,job,ordinal)+"approve/",{method:"POST",body:JSON.stringify(command)},{forbiddenIsLocal:true});
export const importImagePreview = (tenant:number,job:number,ordinal:number,prepared:number,variant:string,scope:ImportImageScope) =>
  `${API_BASE}${importImagePath(tenant,job,ordinal)}preview/${prepared}/${variant}/?${scopeQuery(scope)}`;
export const importImageCandidatePreview = (tenant:number,job:number,ordinal:number,reference:string,scope:ImportImageScope) =>
  `${API_BASE}${importImagePath(tenant,job,ordinal)}candidate-preview/${encodeURIComponent(reference)}/?${scopeQuery(scope)}`;

export function importJobStatusLabel(code:string) {
  const labels:Record<string,string>={DRAFT:"Utkast",CANCELLED:"Avbrutt",ANALYSIS_RECORDED:"Analyse registrert",WAITING:"Venter",RUNNING:"Behandler",COMPLETED:"Fullført",ANALYZED:"Analysert",FAILED:"Feilet",
    STALE:"Utdatert",ACCESS_REVOKED:"Tilgang endret",SOURCE_UNAVAILABLE:"Kilde utilgjengelig"};
  return labels[code]??"Ukjent status";
}

export type OfficeGroup = {filter: `GEO_${string}`; name:string; count:number; reasons:string[]};
export type ImportReviewFilter = OfficeGroup["filter"] | "ALL" | "NEEDS_CHOICE" | "NOT_REVIEWED" | "REVIEWED";
export type ImportReviewStatus = "OPEN" | "APPROVED" | "UNRESOLVED" | "SKIPPED" | "STALE";
export type ImportReviewProblem = {
  id: string;
  code: string;
  section: string;
  field: string | null;
  refs: {sheet: string; row: number; column?: string}[];
  dependency: {key: string; ordinal: number | null} | null;
  contact_choice_key?: string;
  contact_source_id?: string;
  severity: "BLOCKING" | "REQUIRED" | "ADVISORY";
};
export type MatchStatus = "CONFIRMED" | "POSSIBLE" | "MULTIPLE" | "NONE" | "STALE";
export type ImportReviewRow = {
  search_pending?:SearchPurpose[]; model_pending?:boolean; automatic_research?:boolean;
  search_approved?:boolean; model_approved?:boolean; match_status?:MatchStatus; person_count?:number;
  office_filters?:string[];
  ordinal: number; kind: string; label: string; status: ImportReviewStatus; group: ImportAnalysisGroup;
  revision: number; problem_count: number;
};
export type ImportReviewQueue = {
  actors_only?:boolean;
  office_advice?: {version?: number|null; groups?:OfficeGroup[]; unavailable?:boolean};
  analysis_id: number; analysis_revision: number; total: number; offset: number;
  next_offset: number | null; previous_offset: number | null; previous: number | null; next: number | null; anchor: number | null;
  anchor_in_filter: boolean; focus:number|null; reviewed: number; approved: number;
  candidate_groups: Record<ImportAnalysisGroup, number>; rows: ImportReviewRow[];
};
type ResearchProvider="DIRECTORY"|"MODEL"|"OFFICIAL"|"BRREG";
export type ResearchUnit={
  number:string;name:string;kind:"enhet"|"underenhet";url:string;municipality:string;
  parent_number?:string;parent_name?:string;
};
type ResearchOffer={
  value:string|string[];url:string;urls:string[];provider:ResearchProvider;confirm?:boolean;review?:boolean;
};
export type ImportResearch={
  units?:ResearchUnit[];
  alternatives?:ImportResearch["fields"];
  place?:{name:string;kind:"MUNICIPALITY"|"CITY"|"LOCALITY";country_code:"NO";source_url:string;option?:PlaceRecord|CatalogPlace};

  stamp:string; model_id:string; expires_at:string;
  fields:Record<string,ResearchOffer&{options?:ResearchOffer[]}>;
  abstentions:Record<string,string>;
};
export type ImportReviewFieldChoice = {mode: "IMPORT" | "KEEP" | "SOURCE_OPTION" | "VALUE"; index?: number; value?: unknown; source_id?:number;official_id?:number;model_id?:number;model_url?:string;
  model_urls?:string[];model_source?:ResearchProvider;model_edited?:boolean};
export type OfficialSiteResult = {status:string;automatic?:boolean;contact_status?:"EMPTY"|"FAILED"|"FOUND";website:string;remaining:number;sources:ImportReviewDetail["sources"]};
export const readImportOfficialSite = (tenant:number, job:number, revision:number, ordinal:number, website:string, expected_revision:number) =>
  request<OfficialSiteResult>(`${importReviewPath(tenant,job)}${ordinal}/official-site/`,
    {method:"POST",body:JSON.stringify({revision,expected_revision,website,confirmed:true})},{forbiddenIsLocal:true});
export type SiteResults = {status:string; domains:{domain:string; name_in_title:boolean; url?:string}[]; remaining?:number};
export type RegistrySearchHit = {
  name:string; org_number:string; unit_type:"enhet"|"underenhet"; municipalities?:string; website_url?:string;
};
export type RegistryResults = {status:string; hits:RegistrySearchHit[]};
export type WebPurpose="OFFICIAL"|"SOCIAL"|"REFINED";
type PublicSearchOption = {name:string; status:string; confirmed?:boolean;
  purposes?:Partial<Record<"SOCIAL"|"REFINED",string>>; remaining?:number};
export const searchImportRegistry = (tenant:number, job:number, revision:number, ordinal:number, public_name:string, expected_revision:number) =>
  request<RegistryResults>(`${importReviewPath(tenant,job)}${ordinal}/registry-search/`,
    {method:"POST",body:JSON.stringify({revision,public_name,expected_revision})},{forbiddenIsLocal:true});
export const searchImportSite = (tenant:number, job:number, revision:number, ordinal:number, public_name:string, expected_revision:number, purpose?:WebPurpose) =>
  request<SiteResults>(`${importReviewPath(tenant,job)}${ordinal}/site-search/`,
    {method:"POST",body:JSON.stringify({revision,public_name,expected_revision,purpose})},{forbiddenIsLocal:true});

export const lookupImportPlace=(tenant:number,job:number,revision:number,ordinal:number,expected_revision:number,query:string)=>
  request<{sources:PlaceSource[]}>(`${importReviewPath(tenant,job)}${ordinal}/place-lookup/`,
    {method:"POST",body:JSON.stringify({revision,expected_revision,query,public_place:true})},{forbiddenIsLocal:true});

export type ImportPlaceDecision = {
  unresolved?:string; evidence_url?:string;
  catalog?:CatalogPlace; selected?:PlaceRecord; is_public?:boolean; existing?:boolean; problem?:string|null; origin?:"USER"|"RULE";
};
export type ImportPlaceRelation = ImportPlaceDecision & {
  catalog_options?:CatalogPlace[]; catalog_offer?:CatalogPlace|null;
  offer?:PlaceRecord|null; ordinal:number; label:string; revision?:number; status?:ImportReviewStatus; excluded?:boolean;
  query?:string; options?:PlaceRecord[]; fields?:Record<string,string>;
};

export type ImportReviewDetail = {
  job_id?:number; model_trial?:boolean;
  official_site?:OfficialSiteResult|null;
  match_status?:MatchStatus;
  matches_truncated?:boolean;
  external_restricted?:boolean;
  enrichment_status?:string|null;
  card?:{discovery?:boolean;stamp:string;image_revision:number;contacts:{person:ImportReviewDetail;link:ImportReviewDetail;also_at:string[]}[];research?:ImportResearch;simulated?:boolean;research_status?:"PENDING"|"UNAVAILABLE"};
  link_preview?:{
    existing:boolean;email_stamp:string;
    actor_name:string;person_name:string;title:string;status:string;actor_published:boolean;
    publish_person:boolean;visible:boolean;problem:string|null;preferred_keys:string[];
    omitted_publications?:{key:string;value:string}[];
    channels:{key:string;type:"EMAIL"|"PHONE";value:string;selected:boolean;primary:boolean;preferred:boolean}[];
    public_contacts:{type:string;value:string}[];
  }|null;
  site_search?: PublicSearchOption | null;
  brreg_search?: PublicSearchOption | null;
  analysis_id: number; analysis_revision: number; source_id: string; candidate: ImportV2Candidate; label:string;
  review: Omit<ImportReviewRow, "label" | "problem_count"> & {
    problems: ImportReviewProblem[];
    decisions: {identity?: {mode: "CREATE" | "EXISTING"; target_id?: number; stamp?: string};
      fields?: Record<string, ImportReviewFieldChoice>; skip_reason?: string;
      place?: {mode: "SELECT" | "OMIT" | "CATALOG"; place_id?: number; revision?: number};
      contacts?: Record<string, {mode: string; source_id: string | null; contact_id: number | null; kind?:string; country?:string|null;
        raw?: string; normalized?: string; primary?: boolean}>;
      channels?: Record<string, boolean|null>};
  };
  proposed_identity: "CREATE" | null;
  crm_field_stamps: Record<string,string>;
  crm_link: Record<string, unknown>|null;
  matches: {id: number; assigned?:boolean; stamp: string; signals: string[]; conflicts: string[]; label?: string;
    profile?: Record<string, unknown>}[];
  existing_contacts: {id:number;type:string;value:string;is_primary:boolean;normalization_region:string|null;stamp:string}[];
  sources: {id:number;provider:string;outcome?:string;url:string;industry?:string;music?:string[];
    unit_type?:"enhet"|"underenhet";municipality?:string;fields:Record<string,string>}[];
  related_places: ImportPlaceRelation[];
  additional_place?:ImportPlaceDecision|null;
  linked_places?:PlaceRecord[];
  place_available?:boolean;
  can_reuse_fields: string[];
};
export type ImportReviewCommand = {type: string; [key: string]: unknown};
export type ImportReviewWrite = {revision: number; expected_revision: number; operation_id: string; command: ImportReviewCommand};
export type ImportReviewReceipt = ImportReviewDetail & {committed_revision: number | null; committed?: boolean};

const importReviewPath = (tenant: number, job: number) => importV2Path(tenant) + `jobs/${job}/review/`;
export const findImportProfile = (tenant:number,job:number,detail:ImportReviewDetail,query:string) =>
  request<{matches:ImportReviewDetail["matches"];truncated:boolean}>(
    importReviewPath(tenant,job)+detail.review.ordinal+"/crm-search/", {
      method:"POST",body:JSON.stringify({query,revision:detail.analysis_revision,expected_revision:detail.review.revision})
    },{forbiddenIsLocal:true});
// A timed-out PUT is ambiguous. Review always reads its receipt before retrying.
const reviewSignal=(caller?:AbortSignal)=>{
  const deadline=AbortSignal.timeout(20000);
  return caller&&AbortSignal.any ? AbortSignal.any([caller,deadline]):deadline;
};
export const getImportReviewQueue = (tenant: number, job: number, options: {
  revision: number; filter: ImportReviewFilter; q: string; offset: number; anchor?: number; locate?: number; direction?:"previous"|"next";
}, signal?: AbortSignal) => {
  const query = new URLSearchParams();
  Object.entries(options).forEach(([key, value]) => { if (value !== undefined) query.set(key, String(value)); });
  query.set("cards","1");
  return request<ImportReviewQueue>(`${importReviewPath(tenant, job)}?${query}`, {signal:reviewSignal(signal)}, {preserveReview:true});
};
export const getImportReviewDetail = (tenant: number, job: number, revision: number, ordinal: number, signal?: AbortSignal) =>
  request<ImportReviewDetail>(`${importReviewPath(tenant, job)}${ordinal}/?card=1&revision=${revision}`, {signal:reviewSignal(signal)}, {preserveReview:true});
export const saveImportReview = (tenant: number, job: number, ordinal: number, command: ImportReviewWrite) =>
  request<ImportReviewReceipt>(`${importReviewPath(tenant, job)}${ordinal}/?card=1`, {method: "PUT", signal:reviewSignal(), body: JSON.stringify(command)}, {forbiddenIsLocal: true});
export const readBackImportReview = (tenant: number, job: number, revision: number, ordinal: number, operationId: string) =>
  request<ImportReviewReceipt>(`${importReviewPath(tenant, job)}${ordinal}/read-back/?card=1`,
    {method: "POST", signal:reviewSignal(), body: JSON.stringify({revision, operation_id: operationId})}, {forbiddenIsLocal: true});

export type PriorJob = {id:number;name:string;status:string;created_at:string;updated_at:string;committed_at:string|null;
  source_available:boolean;preview_available:boolean;error_available:boolean;row_count:number};
export type PriorDetail = {summary:Record<string,unknown>;rows:ImportRow[];next:number|null};
export const priorJobs=(tenant:number)=>request<PriorJob[]>(importV2Path(tenant)+"history/",undefined,{forbiddenIsLocal:true});
export const priorDetail=(tenant:number,id:number,after:number)=>request<PriorDetail>(
  importV2Path(tenant)+`history/${id}/?after=${after}`,undefined,{forbiddenIsLocal:true});
export const priorReport=(tenant:number,id:number,kind:string)=>`${API_BASE}${importV2Path(tenant)}history/${id}/${kind}/`;

// The server's plan covers the entire job, including relationships outside the current review page.
export type ImportPublicImage = {
  kind:string; square?:string; preparation?:number; organization_id?:number|null; alt?:string; credit?:string;
};
export type ImportPublicView = Record<string,unknown> & {
  name?:string; full_name?:string; image?:ImportPublicImage|null; phone?:string|null;
  public_contacts?:{type:string;value:string}[]; places?:(string|{label:string;place_id:number})[];
  structured_places?:{label:string;place_id:number}[]; municipality?:string;
};
export type ImportPublicChange = {
  ordinal:number; kind:"actor"|"person"; actor?:string; before:ImportPublicView|null; after:ImportPublicView|null;
};
export type ImportContactSettings = {
  actor_name:string; person_name:string; title:string|null; status:"ACTIVE"|"INACTIVE";
  actor_published:boolean; publish_person:boolean; visible:false;
  selected_contacts:{type:"EMAIL"|"PHONE"; value:string}[];
};
export type ImportFinalCounts = {approved:number;unresolved:number;skipped:number;approved_links?:number;approved_places?:number};
export type ImportFinalRow = ImportReviewRow & {actions:string[]};
export type ImportFinalPlan = {
  model_trial?:boolean;
  contract:number; job_id:number; revision:number; run_id:number; counts:ImportFinalCounts; rows:ImportFinalRow[];
  public_changes:ImportPublicChange[]; contact_settings?:ImportContactSettings[]; version:string|null;
};
export type ImportFinishCommand = {
  revision:number; operation_id:string; version:string; public_confirmation:string|null;
};
export type ImportCompletionReceipt = {
  committed:true; expired?:boolean; job_id:number; revision?:number; operation_id?:string; version?:string; saved_at:string; counts:ImportFinalCounts;
  pending:number[]; public_changes:ImportPublicChange[]; contact_settings?:ImportContactSettings[];
  profiles:{ordinal:number;kind:"actor"|"person";id:number;created:boolean;assignment_id:number;label?:string;actions?:string[]}[];
};
const completionPath = (tenant:number,job:number) => importV2Path(tenant)+`jobs/${job}/`;
export const getImportFinalPlan = (tenant:number,job:number,revision:number,signal?:AbortSignal) =>
  request<ImportFinalPlan>(completionPath(tenant,job)+`final/?revision=${revision}`,{signal},{forbiddenIsLocal:true});
export const finishImport = (tenant:number,job:number,command:ImportFinishCommand) =>
  request<ImportCompletionReceipt>(completionPath(tenant,job)+"final/",{method:"POST",body:JSON.stringify(command)},{forbiddenIsLocal:true});
export const getImportResult = (tenant:number,job:number,signal?:AbortSignal) =>
  request<ImportCompletionReceipt|{committed:false}>(completionPath(tenant,job)+"result/",{signal},{forbiddenIsLocal:true});
export const deliverImportResult = (tenant:number,job:number,ordinal:number) =>
  request<ImportCompletionReceipt>(completionPath(tenant,job)+"result/",{method:"POST",body:JSON.stringify({ordinal})},{forbiddenIsLocal:true});
export const importReportUrl = (tenant:number,job:number) => API_BASE+completionPath(tenant,job)+"report/";
export const readImportReport = (tenant:number,job:number) =>
  request<{job_id:number;rows:ImportFinalRow[]}>(completionPath(tenant,job)+"report/",{},{forbiddenIsLocal:true});

export type RegistryCandidate = {
  legal_form?: string;
  status?: "BANKRUPT" | "CLOSING" | "REGISTERED";
  org_number: string;
  name: string;
  unit_type: "enhet" | "underenhet";
  municipalities?: string;
  website_url?: string;
};

export function lookupOrganizationRegistry(
  tenantId: number, query: { org_number: string } | { name: string }, signal: AbortSignal,
  managedId?: number | null,
) {
  if (managedId !== undefined) {
    return request<{ candidates: RegistryCandidate[] }>(`/api/tenants/${tenantId}/managed-profiles/organization/brreg/`, {
      method: "POST", body: JSON.stringify({organization_id:managedId,query}), signal,
    }, { forbiddenIsLocal: true });
  }
  return request<{ candidates: RegistryCandidate[] }>(`/api/tenants/${tenantId}/organizations/brreg/`, {
    method: "POST", body: JSON.stringify(query), signal,
  });
}

export function createManagedActor(tenant: number, command: {
  operation_id: string;
  values: ManagedValues;
  note: string;
  tags: { shared_ids: number[]; internal_names: string[] };
  image_draft: ActorImageDraftChoice | null;
  place: {id:number; revision_token:string} | null;
}) {
  return request<{entity_id:number; operation_id:string}>(`/api/tenants/${tenant}/managed-profiles/organization/new/`, {
    method:"POST", body:JSON.stringify(command),
  }, {forbiddenIsLocal:true});
}

export function readManagedActorCreation(tenant:number, operation_id:string) {
  return request<{committed:boolean; entity_id:number|null; entity_type:string|null}>(`/api/tenants/${tenant}/canonical-assignment-read-back/`, {
    method:"POST", body:JSON.stringify({operation_id}),
  }, {forbiddenIsLocal:true});
}

export type ArchiveImpact = {
  id: number; name: string; basis: string; archived: boolean; published: boolean;
  contacts: number; other_active: boolean; has_images: boolean;
  protected_assignment: boolean; protected_release: boolean; can_delete: boolean;
};
export type ArchiveAction = "archive" | "restore" | "delete";
export function getArchive(tenantId: number) {
  return request<{id:number;name:string}[]>(`/api/tenants/${tenantId}/actor-archive/`, undefined, {forbiddenIsLocal:true});
}
export function getArchiveImpact(tenantId: number, id: number) {
  return request<ArchiveImpact>(`/api/tenants/${tenantId}/actor-archive/${id}/`, undefined, {forbiddenIsLocal:true});
}
export function applyArchiveAction(tenantId: number, impact: ArchiveImpact, action: ArchiveAction) {
  return request<{deleted?:boolean;archived?:boolean}>(`/api/tenants/${tenantId}/actor-archive/${impact.id}/`, {
    method: "POST", body: JSON.stringify({basis:impact.basis, action, confirmed:true, operation_id:crypto.randomUUID()}),
  });
}
