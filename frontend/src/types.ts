export type Tenant = {
  image_asset_feature_enabled?: boolean;
  id: number;
  name: string;
  slug: string;
  default_phone_region: string | null;
  created_at: string;
  current_user_role: "superadmin" | "gruppeadmin" | "redigerer" | "leser" | null;
};

export type TenantMembership = {
  id: number;
  tenant: number;
  user: number;
  role: "superadmin" | "gruppeadmin" | "redigerer" | "leser";
  created_at: string;
  updated_at: string;
};

export type Tag = {
  id: number;
  tenant: number;
  name: string;
  slug: string;
  created_at: string;
};

export type Category = {
  id: number;
  name: string;
  slug: string;
  created_at: string;
};

export type Subcategory = {
  id: number;
  name: string;
  slug: string;
  created_at: string;
  category: Category;
};

export type OrganizationPersonNested = {
  id: number;
  status: "ACTIVE" | "INACTIVE";
  publish_person: boolean;
  title?: string | null;
  role?: string | null;
  created_at: string;
  person?: {
    id: number;
    full_name: string;
    title?: string | null;
    municipality: string;
    public_contacts: Array<{
      id?: number;
      type: string;
      value: string;
      phone_dial_uri: string | null;
      phone_country_calling_code_hint?: string | null;
      is_primary?: boolean;
    }>;
  };
};

export type Person = {
  id: number;
  tenant: number;
  full_name: string;
  title: string | null;
  email: string | null;
  phone: string | null;
  phone_region_used: string | null;
  phone_dial_uri: string | null;
  phone_country_calling_code_hint: string | null;
  municipality: string;
  note: string | null;
  website_url: string | null;
  instagram_url: string | null;
  tiktok_url: string | null;
  linkedin_url: string | null;
  facebook_url: string | null;
  youtube_url: string | null;
  tags: Tag[];
  internal_tags?: Pick<Tag, "id" | "name" | "slug">[];
  categories: Category[];
  subcategories: Subcategory[];
  created_at: string;
  updated_at: string;
  contacts?: PersonContact[];
};

export type OrganizationPerson = {
  id: number;
  tenant: number;
  organization: number;
  person: number;
  status: "ACTIVE" | "INACTIVE";
  publish_person: boolean;
  title?: string | null;
  role?: string | null;
  created_at: string;
};

export type PersonContact = {
  id: number;
  type: "EMAIL" | "PHONE";
  value: string;
  phone_region_used: string | null;
  phone_dial_uri: string | null;
  phone_country_calling_code_hint: string | null;
  is_primary: boolean;
  is_public: boolean;
  created_at: string;
  tenant?: number;
  person?: number;
};

export type Organization = {
  id: number;
  tenant: number;
  name: string;
  org_number: string | null;
  email: string | null;
  phone: string | null;
  phone_region_used: string | null;
  phone_dial_uri: string | null;
  phone_country_calling_code_hint: string | null;
  municipalities: string;
  note: string | null;
  description: string | null;
  is_published: boolean;
  publish_phone: boolean;
  website_url: string | null;
  facebook_url: string | null;
  instagram_url: string | null;
  tiktok_url: string | null;
  linkedin_url: string | null;
  youtube_url: string | null;
  og_title: string | null;
  og_description: string | null;
  og_image_url: string | null;
  thumbnail_image_url: string | null;
  auto_thumbnail_url: string | null;
  og_last_fetched_at: string | null;
  primary_link: string | null;
  primary_link_field: string | null;
  preview_image_url: string | null;
  preview_image_kind?: "asset" | "system_fallback" | "legacy";
  image_asset_feature_enabled: boolean;
  tags: Tag[];
  internal_tags?: Pick<Tag, "id" | "name" | "slug">[];
  categories: Category[];
  subcategories: Subcategory[];
  created_at: string;
  updated_at: string;
  active_people?: OrganizationPersonNested[];
};

export type OrganizationImageCandidateSource =
  | "official_website"
  | "open_graph"
  | "website_image"
  | "brave_image_search"
  | "pasted_url";

export type OrganizationImageCandidate = {
  suggested_kind?: "photo" | "logo" | null;
  candidate_ref: string;
  source_type: OrganizationImageCandidateSource;
  source_label: string;
  source_domain: string | null;
  source_title: string | null;
  source_publisher: string | null;
  provider: string | null;
  width: number | null;
  height: number | null;
  technical_status: string;
  source_key?: string | null;
};

export type OrganizationImageQuerySource =
  | "organization_name"
  | "municipality"
  | "category"
  | "person"
  | "manual_edit";

export type OrganizationImageSearchContext = {
  query_suggestions?: Array<{ label: string; query: string }>;
  suggested_query: string;
  query_sources: OrganizationImageQuerySource[];
  municipalities: string[];
  categories: Array<{ id: number; name: string }>;
  people: Array<{ id: number; name: string }>;
  tags?: Array<{ id: number; name: string }>;
};

export type OrganizationImageSearchResult = {
  search_query: string;
  query_sources: OrganizationImageQuerySource[];
  candidates: OrganizationImageCandidate[];
};

export type ProcessedOrganizationImage = {
  approval_ref: string;
  variants: Array<"square" | "landscape" | "share">;
  warnings: string[];
} & (
  | { status: "created" | "reused"; rendition_preview_ref: string; asset_id: number; rendition_set_id: number }
  | { status: "draft"; draft_preview: string }
);

export type OrganizationImageState = {
  website_registered?: boolean;
  external_images_allowed?: boolean;
  brave_default_query?: string | null;
  editor_preview_image_url?: string | null;
  editor_preview_image_kind?: "asset" | "system_fallback" | "legacy";
  image_use?: { pending: boolean; ready: boolean };
  brave_search_enabled: boolean;
  approval_text: string;
  public_image: {
    enabled: boolean;
    kind: "asset" | "system_fallback";
    reason: string;
    image: null | {
      kind: "asset" | "system_fallback";
      alt_text: string;
      credit: string | null;
      square: {url: string; width: number; height: number};
      landscape?: {url: string; width: number; height: number};
      share?: {url: string; width: number; height: number};
    };
  };
  expected_revision: number;
  active_selection: null | {
    id: number;
    revision: number;
    status: "active";
    kind: "asset" | "system_fallback";
    alt_text: string;
    public_credit: string;
    rendition_preview_ref: string | null;
    variants: Array<"square" | "landscape" | "share">;
  };
};

export type Paginated<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type ImportJob = {
  id: number;
  tenant: number;
  created_by: number;
  source_type: "CSV" | "XLSX" | "GOOGLE_SHEET" | "CHECKIN" | "MAILMOJO" | "MANUAL_API";
  import_mode: "COMBINED" | "ORGANIZATIONS_ONLY" | "PEOPLE_ONLY";
  status:
    | "DRAFT"
    | "UPLOADED"
    | "PARSED"
    | "PREVIEW_READY"
    | "AWAITING_REVIEW"
    | "COMMITTING"
    | "COMPLETED"
    | "FAILED"
    | "CANCELLED";
  filename: string;
  file: string | null;
  summary_json: Record<string, unknown>;
  config_json: Record<string, unknown>;
  preview_report_file: string | null;
  error_report_file: string | null;
  committed_at: string | null;
  created_at: string;
  updated_at: string;
  rows_count?: number;
};

export type ImportDecision = {
  id: number;
  import_row: number;
  decided_by: number;
  decision_type:
    | "USE_EXISTING_ORGANIZATION"
    | "CREATE_NEW_ORGANIZATION"
    | "USE_EXISTING_PERSON"
    | "CREATE_NEW_PERSON"
    | "MAP_CATEGORY"
    | "MAP_SUBCATEGORY"
    | "ACCEPT_NEW_TAG"
    | "ACCEPT_AI_SUGGESTION"
    | "IGNORE_AI_SUGGESTION"
    | "SKIP_ROW";
  payload_json: Record<string, unknown>;
  created_at: string;
};

export type ImportRow = {
  id: number;
  import_job: number;
  row_number: number;
  raw_payload_json: Record<string, unknown>;
  normalized_payload_json: Record<string, unknown>;
  detected_entities_json: Record<string, unknown>;
  match_result_json: Record<string, unknown>;
  ai_suggestions_json: Record<string, unknown>;
  validation_errors_json: string[];
  warnings_json: string[];
  row_status: "VALID" | "INVALID" | "REVIEW_REQUIRED" | "SKIPPED" | "COMMITTED" | "COMMIT_FAILED";
  proposed_action: "CREATE" | "UPDATE" | "LINK_ONLY" | "SKIP";
  decision_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  decisions: ImportDecision[];
};

export type ExportJob = {
  id: number;
  tenant: number;
  created_by: number;
  export_type: "SEARCH_RESULTS" | "ADMIN_FULL" | "PERSONS_ONLY" | "ORGANIZATIONS_ONLY";
  format: "CSV" | "XLSX";
  filters_json: Record<string, unknown>;
  selected_fields_json: string[];
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  file: string | null;
  summary_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};
