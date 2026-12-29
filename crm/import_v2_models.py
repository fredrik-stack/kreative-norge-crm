"""Private ADR-013 history, additive to the unconverted legacy ImportJob."""
import uuid
from django.conf import settings
from django.db import models


class ImportFileSnapshot(models.Model):
    class Kind(models.TextChoices):
        ORIGINAL = 'ORIGINAL'
        REPORT = 'REPORT'
    class Availability(models.TextChoices):
        READY = 'READY'
        MISSING = 'MISSING'
        CORRUPT = 'CORRUPT'
        DELETED = 'DELETED'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey('ImportJob', on_delete=models.PROTECT, related_name='file_snapshots')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    manifest_version = models.PositiveSmallIntegerField(default=1)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    version = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=160, unique=True)
    sha256 = models.CharField(max_length=64)
    size = models.PositiveBigIntegerField()
    source = models.JSONField(default=dict)
    availability = models.CharField(max_length=12, choices=Availability.choices, default=Availability.READY)
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True)
    deletion_receipt = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['job','kind','version'], name='import_file_version_unique'),
            models.CheckConstraint(condition=models.Q(manifest_version=1, version__gte=1), name='import_file_manifest_v1'),
            models.CheckConstraint(condition=models.Q(kind__in=['ORIGINAL','REPORT']), name='import_file_kind'),
            models.CheckConstraint(condition=models.Q(availability__in=['READY','MISSING','CORRUPT','DELETED']), name='import_file_availability'),
            models.CheckConstraint(condition=(models.Q(availability='DELETED',deleted_at__isnull=False)&~models.Q(deletion_receipt={}))|( ~models.Q(availability='DELETED')&models.Q(deleted_at__isnull=True,deletion_receipt={})), name='import_file_deletion_receipt'),
        ]


class ImportDraftState(models.Model):
    job = models.OneToOneField('ImportJob', on_delete=models.PROTECT, related_name='v2_draft')
    sharing_domain = models.ForeignKey('SharingDomain', on_delete=models.PROTECT)
    source = models.ForeignKey(ImportFileSnapshot, on_delete=models.PROTECT)
    create_operation = models.UUIDField(unique=True)
    create_digest = models.CharField(max_length=64)
    revision = models.PositiveIntegerField(default=0)


class ImportDraftRevision(models.Model):
    job = models.ForeignKey('ImportJob', on_delete=models.PROTECT, related_name='draft_revisions')
    source = models.ForeignKey(ImportFileSnapshot, on_delete=models.PROTECT)
    revision = models.PositiveIntegerField()
    operation_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    agreement = models.ForeignKey('SharingAgreement', on_delete=models.PROTECT)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['job','revision'],name='import_draft_revision_unique'),
            models.UniqueConstraint(fields=['job','operation_id'],name='import_draft_operation_unique'),
            models.CheckConstraint(condition=models.Q(revision__gte=1),name='import_draft_positive_revision'),
        ]


class ImportAnalysisRun(models.Model):
    class Stop(models.TextChoices):
        STALE = "STALE"
        ACCESS_REVOKED = "ACCESS_REVOKED"
        SOURCE_UNAVAILABLE = "SOURCE_UNAVAILABLE"

    draft = models.OneToOneField(ImportDraftRevision, on_delete=models.PROTECT)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    agreement = models.ForeignKey("SharingAgreement", on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    basis_digest = models.CharField(max_length=64)
    analysis_version = models.PositiveSmallIntegerField(default=1)
    candidate_count = models.PositiveIntegerField(default=0)
    source_row_count = models.PositiveIntegerField(default=0)
    source_issue_count = models.PositiveIntegerField(default=0)
    stop_code = models.CharField(max_length=24, choices=Stop.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["requested_by", "operation_id"], name="import_analysis_operation")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(stop_code__in=["", "STALE", "ACCESS_REVOKED", "SOURCE_UNAVAILABLE"]),
                name="import_analysis_stop_code",
            ),
        ]


class ImportAnalysisTask(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING"
        LEASED = "LEASED"
        SUCCEEDED = "SUCCEEDED"
        FAILED = "FAILED"
        STOPPED = "STOPPED"

    class Kind(models.TextChoices):
        CHECK_BASIS = "CHECK_BASIS"
        MATCH = "MATCH"
        ENRICH_PLAN = "ENRICH_PLAN"
        IMAGE_PLAN = "IMAGE_PLAN"
        IMAGE_KEEP = "IMAGE_KEEP"
        REVIEW_PREP = "REVIEW_PREP"
        PROVIDER = "PROVIDER"

    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT, related_name="tasks")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.CHECK_BASIS)
    ordinal = models.PositiveIntegerField()
    operation = models.PositiveSmallIntegerField(default=0)
    candidate_kind = models.CharField(max_length=8)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.WAITING)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    due_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [
            models.Index(fields=["due_at", "id"], condition=models.Q(due_at__isnull=False), name="import_analysis_due"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["run", "kind", "ordinal", "operation"], name="import_analysis_task_operation"),
            models.CheckConstraint(condition=models.Q(attempt_count__lte=3), name="import_analysis_attempt_budget"),
            models.CheckConstraint(
                condition=models.Q(status__in=["WAITING", "LEASED"], due_at__isnull=False)
                | models.Q(status__in=["SUCCEEDED", "FAILED", "STOPPED"], due_at__isnull=True),
                name="import_analysis_task_due",
            ),
            models.CheckConstraint(
                condition=models.Q(kind="CHECK_BASIS", candidate_kind__in=["actor", "person", "link", "place"], operation=0)
                | models.Q(kind__in=["MATCH", "ENRICH_PLAN", "IMAGE_PLAN", "REVIEW_PREP"], candidate_kind="batch", ordinal=0, operation=0)
                | models.Q(kind="IMAGE_KEEP", candidate_kind="actor", operation=0)
                | models.Q(kind="PROVIDER", candidate_kind="actor", operation__gte=1, operation__lte=9),
                name="import_analysis_task_kind",
            ),
        ]


class ImportAnalysisAttempt(models.Model):
    class Outcome(models.TextChoices):
        LEASED = "LEASED"
        SUCCEEDED = "SUCCEEDED"
        RETRY = "RETRY"
        PERMANENT_FAILURE = "PERMANENT_FAILURE"
        EXPIRED = "EXPIRED"
        STOPPED = "STOPPED"

    task = models.ForeignKey(ImportAnalysisTask, on_delete=models.PROTECT, related_name="attempts")
    number = models.PositiveSmallIntegerField()
    token = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    database_identity = models.CharField(max_length=112)
    lease_until = models.DateTimeField()
    provider = models.CharField(max_length=12, blank=True)
    transport_started_at = models.DateTimeField(null=True)
    outcome = models.CharField(max_length=20, choices=Outcome.choices, default=Outcome.LEASED)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["lease_until"], condition=~models.Q(provider=""), name="import_provider_lease")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(provider__in=["BRREG", "OFFICIAL", "MODEL", "BRAVE"])
                | models.Q(provider="", transport_started_at__isnull=True),
                name="import_analysis_provider_kind",
            ),
            models.UniqueConstraint(fields=["task", "number"], name="import_analysis_attempt_number"),
            models.UniqueConstraint(fields=["task"], condition=models.Q(outcome="LEASED"), name="import_analysis_one_lease"),
            models.CheckConstraint(
                condition=models.Q(number__gte=1, number__lte=3), name="import_analysis_attempt_range",
            ),
            models.CheckConstraint(
                condition=models.Q(outcome="LEASED", finished_at__isnull=True)
                | models.Q(outcome__in=["SUCCEEDED", "RETRY", "PERMANENT_FAILURE", "EXPIRED", "STOPPED"], finished_at__isnull=False),
                name="import_analysis_attempt_outcome",
            ),
        ]


class ImportAnalysisResult(models.Model):
    """Private stage result linked to its task and immutable draft candidate ordinal."""

    task = models.ForeignKey(ImportAnalysisTask, on_delete=models.PROTECT, related_name="results")
    ordinal = models.PositiveIntegerField()
    candidate_kind = models.CharField(max_length=8)
    version = models.PositiveSmallIntegerField(default=1)
    outcome = models.CharField(max_length=24)
    data = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["task", "ordinal"], name="import_analysis_result_ordinal"),
            models.CheckConstraint(
                condition=models.Q(candidate_kind__in=["actor", "person", "link", "place"], version__gte=1),
                name="import_analysis_result_identity",
            ),
        ]


class ImportReviewRevision(models.Model):
    """An append-only candidate decision, separate from the frozen draft."""

    class Status(models.TextChoices):
        OPEN = "OPEN"
        APPROVED = "APPROVED"
        UNRESOLVED = "UNRESOLVED"
        SKIPPED = "SKIPPED"

    job = models.ForeignKey("ImportJob", on_delete=models.PROTECT, related_name="review_revisions")
    candidate = models.ForeignKey(ImportAnalysisResult, on_delete=models.PROTECT, related_name="review_revisions")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    agreement = models.ForeignKey("SharingAgreement", on_delete=models.PROTECT)
    revision = models.PositiveIntegerField()
    operation_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status.choices)
    decisions = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["candidate", "revision"], name="import_review_candidate_revision"),
            models.UniqueConstraint(fields=["job", "operation_id"], name="import_review_job_operation"),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="import_review_positive_revision"),
            models.CheckConstraint(
                condition=models.Q(status__in=["OPEN", "APPROVED", "UNRESOLVED", "SKIPPED"]),
                name="import_review_valid_status",
            ),
        ]


class ImportImageRenewal(models.Model):
    """One explicit reviewer reservation. No values from a result or search text."""
    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT, related_name="image_renewals")
    ordinal = models.PositiveIntegerField()
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation_id = models.UUIDField()
    scope_digest = models.CharField(max_length=64)
    provider = models.CharField(max_length=12)
    number = models.PositiveSmallIntegerField()
    lease_until = models.DateTimeField()
    outcome = models.CharField(max_length=24, default="LEASED")
    cache_id = models.CharField(max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["lease_until"], name="import_image_renew_lease")]
        constraints = [
            models.UniqueConstraint(fields=["run", "operation_id"], name="import_image_renew_operation"),
            models.UniqueConstraint(fields=["run", "ordinal", "number"], name="import_image_renew_budget"),
            models.CheckConstraint(condition=models.Q(number__range=(0, 2), provider__in=["OFFICIAL", "BRAVE"]),
                                   name="import_image_renew_range"),
        ]


class ImportImagePreparation(models.Model):
    class Kind(models.TextChoices):
        UPLOAD = "UPLOAD"
        DIRECT_URL = "DIRECT_URL"
        DISCOVERED = "DISCOVERED"
        KEEP = "KEEP"
        FALLBACK = "FALLBACK"

    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT, related_name="image_preparations")
    ordinal = models.PositiveIntegerField()
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    home = models.ForeignKey("Tenant", on_delete=models.PROTECT)
    organization = models.ForeignKey("Organization", null=True, on_delete=models.PROTECT)
    asset = models.ForeignKey("ImageAsset", null=True, on_delete=models.PROTECT)
    rendition_set = models.ForeignKey("ImageRenditionSet", null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    operation_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    scope_digest = models.CharField(max_length=64)
    provenance = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "operation_id"], name="import_image_prep_operation"),
            models.CheckConstraint(
                condition=models.Q(kind="FALLBACK", asset__isnull=True, rendition_set__isnull=True)
                | models.Q(kind__in=["UPLOAD", "DIRECT_URL", "DISCOVERED", "KEEP"], asset__isnull=False, rendition_set__isnull=False),
                name="import_image_prep_asset",
            ),
        ]


class ImportPreparedImageApproval(models.Model):
    preparation = models.ForeignKey(ImportImagePreparation, on_delete=models.PROTECT)
    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT, related_name="image_approvals")
    ordinal = models.PositiveIntegerField()
    revision = models.PositiveIntegerField()
    operation_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    rights_version = models.CharField(max_length=64)
    alt_text = models.CharField(max_length=500, blank=True)
    credit = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "ordinal", "revision"], name="import_image_approval_revision"),
            models.UniqueConstraint(fields=["run", "operation_id"], name="import_image_approval_operation"),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="import_image_approval_positive"),
        ]


class ImportCompletion(models.Model):
    """Private immutable receipt and exact plan. Detailed data follows work retention."""
    job = models.OneToOneField("ImportJob", on_delete=models.PROTECT, related_name="completion")
    run = models.OneToOneField(ImportAnalysisRun, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.BigIntegerField(editable=False)
    request_digest = models.CharField(max_length=64)
    plan = models.JSONField()
    result = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)


class ImportDelivery(models.Model):
    completion = models.ForeignKey(ImportCompletion, on_delete=models.PROTECT, related_name="deliveries")
    ordinal = models.IntegerField()  # -1 is the job report
    selection = models.OneToOneField("OrganizationImageSelection", on_delete=models.PROTECT, null=True)
    completed_at = models.DateTimeField(null=True)
    report = models.JSONField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["completion", "ordinal"], name="import_delivery_once"),
        ]


class ImportInactivityNotice(models.Model):
    job = models.OneToOneField('ImportJob', on_delete=models.PROTECT)
    sent_at = models.DateTimeField()


class ImportErasureReceipt(models.Model):
    """Original snapshot UUID, never the file key, content hash or uploader."""
    reference = models.UUIDField(unique=True)
    erased_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=[(x,x) for x in ('COMPLETED','CANCELLED','INACTIVE')])
    version = models.PositiveSmallIntegerField(default=1)
    files = models.PositiveIntegerField()
    revisions = models.PositiveIntegerField()
    transaction_id = models.BigIntegerField(editable=False)


class ImportOriginal(models.Model):
    asset = models.OneToOneField('ImageAsset', on_delete=models.PROTECT)


class ImportRenditions(models.Model):
    rendition_set = models.OneToOneField('ImageRenditionSet', on_delete=models.PROTECT)


class ImportSiteSearch(models.Model):
    """One irreversible trial seat. No source, query, actor, job FK or provider response."""
    id = models.PositiveSmallIntegerField(primary_key=True)
    candidate = models.CharField(max_length=64, unique=True)
    name_key = models.CharField(max_length=64, unique=True)
    number_key = models.CharField(max_length=64, null=True, unique=True)
    lease_until = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    outcome = models.CharField(max_length=16, default="LEASED")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id__gte=1, id__lte=20), name="import_site_trial_twenty")
        ]


class ImportRegistrySearch(models.Model):
    """One name lookup per analysis and business. No query or response text."""
    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT)
    ordinal = models.PositiveIntegerField()
    name_key = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    lease_until = models.DateTimeField()
    outcome = models.CharField(max_length=16, default="LEASED")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "ordinal"], name="import_registry_ordinal"),
            models.UniqueConstraint(fields=["run", "name_key"], name="import_registry_name"),
        ]
        indexes = [
            models.Index(fields=["lease_until"], condition=models.Q(outcome="LEASED"), name="import_registry_lease"),
        ]


class ImportOfficialLookup(models.Model):
    """One spent page on a confirmed site. Only extracted official fields survive."""
    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT)
    ordinal = models.PositiveIntegerField()
    slot = models.PositiveSmallIntegerField()
    source_key = models.CharField(max_length=64)
    context_key = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    lease_until = models.DateTimeField()
    outcome = models.CharField(max_length=24, default="LEASED")
    proposal = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(slot__gte=1, slot__lte=4), name="import_official_page_limit"),
            models.UniqueConstraint(fields=["run", "ordinal", "slot"], name="import_official_slot"),
            models.UniqueConstraint(fields=["run", "ordinal", "source_key"], name="import_official_source"),
        ]
        indexes = [
            models.Index(fields=["lease_until"], condition=models.Q(outcome="LEASED"), name="import_official_lease"),
        ]


class ImportSearchSelection(models.Model):
    """Explicit reviewer's selection within one immutable analysis. No search text."""
    run = models.OneToOneField(ImportAnalysisRun, on_delete=models.PROTECT)
    ordinals = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class ImportSearchAttempt(models.Model):
    """One prefetch attempt per approved candidate and purpose. Results stay transient."""
    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT)
    ordinal = models.PositiveIntegerField()
    purpose = models.CharField(max_length=16)
    created_at = models.DateTimeField(auto_now_add=True)
    elapsed_ms = models.PositiveIntegerField(null=True)
    outcome = models.CharField(max_length=24, default="STARTED")
    offered = models.PositiveSmallIntegerField(default=0)
    feedback = models.CharField(max_length=12, default="")

    class Meta:
        constraints = [models.UniqueConstraint(fields=("run", "ordinal", "purpose"), name="import_one_prefetch")]


class BraveTrialReservation(models.Model):
    """One committed debit per call. No job, user, query, response or result URL."""
    id = models.PositiveSmallIntegerField(primary_key=True)
    purpose = models.CharField(max_length=12)
    candidate = models.CharField(max_length=64, null=True)
    name_key = models.CharField(max_length=64, null=True)
    number_key = models.CharField(max_length=64, null=True)
    query_key = models.CharField(max_length=64, unique=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    lease_until = models.DateTimeField()
    outcome = models.CharField(max_length=16, default="LEASED")
    elapsed_ms = models.PositiveIntegerField(null=True)
    offered = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(id__gte=1, id__lte=5000), name="brave_trial_limit"),
            models.CheckConstraint(condition=(
                models.Q(purpose="IMAGE", candidate__isnull=True, name_key__isnull=True, number_key__isnull=True,
                         query_key__isnull=True)
                | models.Q(purpose__in=("OFFICIAL", "SOCIAL", "REFINED"), candidate__isnull=False,
                           name_key__isnull=False, query_key__isnull=False)
            ), name="brave_trial_scope"),
            models.UniqueConstraint(fields=("candidate", "purpose"), name="brave_trial_candidate"),
            models.UniqueConstraint(fields=("name_key", "purpose"), name="brave_trial_name"),
            models.UniqueConstraint(fields=("number_key", "purpose"), name="brave_trial_number"),
        ]


class ImportModelOffer(models.Model):
    """An explicit grant, consumed at most once. No input, provider text or credentials."""
    run = models.ForeignKey(ImportAnalysisRun, on_delete=models.PROTECT)
    ordinal = models.PositiveIntegerField()
    grant = models.CharField(max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    review_revision = models.PositiveIntegerField(null=True)
    context_key = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=20, default="READY")
    queued_at = models.DateTimeField(null=True)
    started_at = models.DateTimeField(null=True)
    elapsed_ms = models.PositiveIntegerField(null=True)
    choices = models.JSONField(default=dict)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("run", "ordinal"), name="import_model_once")]
        indexes = [models.Index(fields=["status", "queued_at"], name="import_model_queue")]


class ImportModelBudget(models.Model):
    """Non-identifying cumulative buckets survive erasure. Charges are in micro-USD."""
    tier = models.CharField(max_length=12, unique=True)
    calls = models.PositiveIntegerField(default=0)
    reserved = models.PositiveIntegerField(default=0)
    accounted = models.PositiveIntegerField(default=0)
    confirmed = models.PositiveIntegerField(default=0)
    halted = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(
                # Grandfather the full 0076 EXCERPT envelope without rewriting spent balances.
                models.Q(tier="EXCERPT", calls__lte=100, reserved__lte=500000)
                | models.Q(tier__in=("IDENTITY", "CATEGORY"), calls__lte=5, reserved__lte=2_000_000)
            ), name="import_model_tier_cap"),
            models.CheckConstraint(condition=models.Q(confirmed__lte=models.F("calls")), name="import_model_accounting"),
        ]
