"""Private, revision-bound analysis work. Stage commits share the original lease and scope fence."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from time import monotonic
from uuid import UUID
from django.conf import settings
from django.db import connection
from django.db.models import Case, Count, F, Q, Value, When
from django.db.models.functions import Now
from crm.models import (
    ImportAnalysisAttempt as Attempt,
    ImportAnalysisResult as Result,
    ImportAnalysisRun as Run,
    ImportAnalysisTask as Task,
    ImportDraftRevision,
    ImportDraftState,
    Organization, Person,
)
from crm.services.domain_backfill import database_identity
from crm.services import sharing_access
from . import enrichment, jobs, matching, review_basis, rules, sources, storage

MAX_ATTEMPTS = 3
LEASE = timedelta(seconds=60)
RETRY_DELAY = timedelta(seconds=5)


class AnalysisError(jobs.DraftError):
    pass


@dataclass(frozen=True)
class Reservation:
    task_id: int
    token: UUID


@dataclass(frozen=True)
class Work:
    ordinal: int
    candidate_kind: str
    kind: str
    draft_id: int
    basis_digest: str
    tenant_id: int
    domain_id: int
    run_id: int
    operation: int
    attempt_number: int
    transport_deadline: float | None
    analysis_version: int
    actor_id: int


def enabled():
    if settings.IMPORT_V2_ANALYSIS_ENABLED is not True:
        raise AnalysisError("IMPORT_V2_DISABLED")
    jobs.enabled()


def clock():
    with connection.cursor() as cursor:
        cursor.execute("SELECT clock_timestamp()")
        return cursor.fetchone()[0]


def _scope(job_id, user_id, tenant_id, *, payload=False, lock_reviewer=False):
    domain, decision = jobs.authorize(
        user_id=user_id, tenant_id=tenant_id, reviewer_for_job=job_id if lock_reviewer else None,
    )
    state = (
        ImportDraftState.objects.select_for_update()
        .select_related("job", "source")
        .filter(job_id=job_id, job__tenant_id=tenant_id, job__workflow_version=2, sharing_domain=domain)
        .first()
    )
    if state is None:
        raise AnalysisError("JOB_NOT_FOUND")
    if state.job.status != "DRAFT":
        raise AnalysisError("JOB_CLOSED")
    revisions = ImportDraftRevision.objects.filter(job_id=job_id, revision=state.revision, source_id=state.source_id)
    if payload:
        draft = revisions.values("id", "payload", "payload__settings__reviewer_id").get()
    else:
        draft = revisions.values("id", "payload__settings__reviewer_id").get()
    if user_id not in (state.job.created_by_id, draft["payload__settings__reviewer_id"]):
        raise AnalysisError("JOB_NOT_FOUND")
    return state, draft, decision


def _source_available(source, *, worker_proof=False):
    try:
        with storage.storage_lock(shared=True):
            if source.availability != "READY":
                return False
            return storage.verify_worker_source(source) if worker_proof else storage.verify(source) == "READY"
    except (storage.StorageError, OSError):
        return False


def _existing(job_id, user_id, op):
    return (
        Run.objects.filter(draft__job_id=job_id, requested_by_id=user_id, operation_id=op)
        .annotate(draft_number=F("draft__revision")).first()
    )


def _status(run, current_revision, draft_revision=None, *, source_available=True, context=None):
    revision = draft_revision if draft_revision is not None else run.draft_number
    terminal_reason = (
        "STALE" if revision != current_revision
        else "SOURCE_UNAVAILABLE" if not source_available
        else run.stop_code
    )
    counts = {}
    if not terminal_reason or run.analysis_version == 1:
        observed = Case(
            When(status=Task.Status.LEASED, due_at__lte=Now(), then=Value(Task.Status.WAITING)),
            default=F("status"),
        )
        counts = dict(run.tasks.values(observed=observed).annotate(count=Count("id")).values_list("observed", "count"))
    waiting, leased, succeeded, failed, stopped = (counts.get(s, 0) for s in Task.Status.values)
    status = terminal_reason or ("RUNNING" if leased else "WAITING" if waiting else "FAILED" if failed else "COMPLETED")
    return {
        "id": run.pk,
        "revision": revision,
        "current_revision": current_revision,
        "status": status,
        "total": sum(counts.values()),
        "waiting": waiting,
        "running": leased,
        "completed": succeeded,
        "failed": failed,
        "stopped": stopped,
        "mode": {1: "BASIS_CHECK", 2: "MATCHING", 3: "ENRICHMENT", 4: "ENRICHMENT_AND_IMAGES"}.get(run.analysis_version, "INTEGRATED"),
        "analysis_version": run.analysis_version,
    } | (_dashboard(run, context) if run.analysis_version >= 5 and not terminal_reason
          and (context is not None or status in {"WAITING", "RUNNING"}) else {})


def _stale_website_ordinals(run, *, tenant_id, domain_id, ordinals=None):
    sources = Result.objects.filter(
        task__run=run, task__kind=Task.Kind.PROVIDER, task__status=Task.Status.SUCCEEDED,
        task__operation__range=(3, 8), outcome="FOUND",
    )
    if ordinals is not None:
        sources = sources.filter(ordinal__in=ordinals)
    used_plans = {
        (ordinal, Task.Kind.IMAGE_PLAN if operation == 8 else Task.Kind.ENRICH_PLAN)
        for ordinal, operation in sources.values_list("ordinal", "task__operation")
    }
    if not used_plans:
        return set()
    by_stage = {Task.Kind.ENRICH_PLAN: {}, Task.Kind.IMAGE_PLAN: {}}
    planned = Result.objects.filter(
        task__run=run, task__kind__in=by_stage, task__status=Task.Status.SUCCEEDED,
        ordinal__in={ordinal for ordinal, _ in used_plans},
    ).values_list("ordinal", "task__kind", "data")
    for ordinal, stage, data in planned:
        if (ordinal, stage) in used_plans:
            by_stage[stage][ordinal] = data
    stale = set()
    for plans in by_stage.values():
        stale.update(_stale_known_sites(plans, domain_id, tenant_id=tenant_id))
    return stale


def _live_stale_ordinals(run, *, tenant_id, domain_id):
    rows = Result.objects.filter(task__run=run, task__kind=Task.Kind.MATCH, task__status=Task.Status.SUCCEEDED)
    records = [dict(ordinal=ordinal, candidate_kind=kind, data={"targets": targets})
               for ordinal, kind, targets in rows.values_list("ordinal", "candidate_kind", "data__targets").iterator() if targets]
    changed = matching.changed_targets(records, tenant_id=tenant_id, domain_id=domain_id)
    stale_matches = {record["ordinal"] for record in records if any(
        (record["candidate_kind"], target["id"]) in changed for target in record["data"]["targets"]
    )}
    return stale_matches | _stale_website_ordinals(run, tenant_id=tenant_id, domain_id=domain_id)


def _dashboard(run, context):
    grouped = defaultdict(dict)
    stage = Case(
        When(kind=Task.Kind.PROVIDER, operation__gte=8, then=Value("IMAGE_PROVIDER")),
        When(kind=Task.Kind.PROVIDER, then=Value("ENRICH_PROVIDER")), default=F("kind"),
    )
    observed = Case(When(status=Task.Status.LEASED, due_at__lte=Now(), then=Value(Task.Status.WAITING)), default=F("status"))
    for key, status, count in run.tasks.values(stage=stage, observed=observed).annotate(count=Count("id")).values_list("stage", "observed", "count"):
        grouped[key][status] = count
    result_rows = run.tasks.filter(kind=Task.Kind.REVIEW_PREP, status=Task.Status.SUCCEEDED)
    groups = {}
    review_counts = {}
    provider_outcomes = {}
    if context is not None:
        groups = dict(result_rows.values("results__outcome").annotate(count=Count("results__id"))
                      .values_list("results__outcome", "count"))
        if groups.get("READY"):
            stale = _live_stale_ordinals(run, **context)
            moved = Result.objects.filter(task__in=result_rows, outcome="READY", ordinal__in=stale).count()
            groups["READY"] -= moved
            groups["NEEDS_CHOICE"] = groups.get("NEEDS_CHOICE", 0) + moved
        if settings.IMPORT_V2_REVIEW_ENABLED is True and result_rows.exists():
            from . import review_queue
            review_counts = review_queue.summary(review_queue.snapshot(run, **context))
            groups = review_counts.pop("candidate_groups")
        provider_steps = run.tasks.filter(
            kind=Task.Kind.PROVIDER, operation__lte=7, status=Task.Status.SUCCEEDED, results__isnull=False,
        )
        provider_outcomes = dict(provider_steps.values("results__outcome").annotate(count=Count("results__id"))
                                 .values_list("results__outcome", "count"))
        if not provider_outcomes:
            profile_plans = run.tasks.filter(kind=Task.Kind.ENRICH_PLAN, status=Task.Status.SUCCEEDED)
            provider_outcomes = dict(profile_plans.exclude(results__outcome__isnull=True).values("results__outcome")
                                     .annotate(count=Count("results__id")).values_list("results__outcome", "count"))
    return {
        "source_rows": run.source_row_count, "source_issues": run.source_issue_count, "candidates": run.candidate_count,
        "candidate_groups": {key: groups.get(key, 0) for key in review_basis.GROUPS},
        "proposed_review_actions": sum(groups.get(key, 0) for key in ("READY", "NEEDS_CHOICE")),
        "stages": dict(grouped), "enrichment_outcomes": provider_outcomes, **review_counts,
    }


def _version():
    if settings.IMPORT_V2_MATCHING_ENABLED is not True:
        return 1
    if settings.IMPORT_V2_ENRICHMENT_ENABLED is not True:
        return 2
    if settings.IMPORT_V2_IMAGE_PREP_ENABLED is not True:
        return 3
    return 5 if settings.IMPORT_V2_DASHBOARD_ENABLED is True else 4


def start(*, job_id, user_id, tenant_id, expected_revision, operation_id, selection=None):
    enabled()
    op = jobs.operation(operation_id)
    if type(expected_revision) is not int or expected_revision < 1:
        raise AnalysisError("INVALID_DRAFT_COMMAND")
    request_digest = jobs.digest({"expected_revision": expected_revision,
                                  **({"selection": selection} if selection is not None else {})})

    def validate_start(*, payload):
        state, draft, decision = _scope(job_id, user_id, tenant_id, payload=payload, lock_reviewer=True)
        existing = _existing(job_id, user_id, op)
        if existing:
            if existing.request_digest != request_digest:
                raise AnalysisError("OPERATION_CONTENT_CONFLICT")
            _authorize_run_status(state, draft, existing, user_id)
            return state, draft, decision, existing
        if state.revision != expected_revision:
            raise AnalysisError("STALE_REVISION")
        if Run.objects.filter(draft_id=draft["id"]).exists():
            raise AnalysisError("ANALYSIS_ALREADY_STARTED")
        return state, draft, decision, None

    with jobs.boundary():
        state, draft, decision, existing = validate_start(payload=True)
    if existing:
        return status(job_id=job_id, user_id=user_id, tenant_id=tenant_id, operation_id=op)["analysis"]
    if not draft["payload"]["mapping_complete"]:
        raise AnalysisError("ANALYSIS_MAPPING_REQUIRED")
    if not _source_available(state.source):
        raise AnalysisError("IMPORT_FILE_UNAVAILABLE")
    basis = rules.effective(draft["payload"])
    if not basis:
        raise AnalysisError("ANALYSIS_NO_CANDIDATES")
    basis_digest = jobs.digest(basis)
    version = _version()
    source_rows = source_issues = 0
    if version >= 5:
        parsed = sources.inspect(storage.read(state.source), state.source.source["format"])
        source_rows = sum(len(sheet["rows"]) for sheet in parsed["sheets"].values())
        source_issues = len(draft["payload"]["source_problems"])
    with jobs.boundary():
        current, current_draft, current_decision, existing = validate_start(payload=False)
        if existing:
            source_is_available = existing.analysis_version == 1 or current.source.availability == "READY"
            replay = _status(existing, current.revision, source_available=source_is_available)
            if existing.analysis_version >= 2 and replay["status"] in {"COMPLETED", "FAILED"}:
                raise AnalysisError("WRITE_OUTCOME_REQUIRES_READBACK")
            return replay
        if current.source.availability != "READY" or current.source_id != state.source_id:
            raise AnalysisError("IMPORT_FILE_UNAVAILABLE")
        if current_decision.agreement_id != decision.agreement_id or current_draft["id"] != draft["id"]:
            raise AnalysisError("ACCESS_DENIED")
        _reviewer_allowed(current, current_draft)
        if _version() != version:
            raise AnalysisError("IMPORT_V2_DISABLED")
        matching_enabled = version >= 2
        if matching_enabled:
            _authorize_match(user_id, current, decision.agreement_id)
            _authorize_match(current_draft["payload__settings__reviewer_id"], current, decision.agreement_id)
        run = Run.objects.create(
            draft_id=draft["id"], requested_by_id=user_id, agreement_id=decision.agreement_id,
            operation_id=op, request_digest=request_digest, basis_digest=basis_digest,
            analysis_version=version, candidate_count=len(basis), source_row_count=source_rows, source_issue_count=source_issues,
        )
        from . import search_selection
        search_selection.record(run, draft["payload"], basis, selection)
        due = clock()
        if matching_enabled:
            Task.objects.create(run=run, kind=Task.Kind.MATCH, ordinal=0, candidate_kind="batch", due_at=due)
        else:
            Task.objects.bulk_create(
                [Task(run=run, ordinal=i, candidate_kind=c["type"], due_at=due) for i, c in enumerate(basis)],
                batch_size=500,
            )
        return _status(run, current.revision, expected_revision)


def _authorize_run_status(state, draft, run, user_id):
    if run and run.analysis_version >= 2 and run.draft_number == state.revision:
        _reviewer_allowed(state, draft)
        _match_scope(run, state, draft, user_id)


def status(*, job_id, user_id, tenant_id, operation_id=None):
    enabled()
    op = jobs.operation(operation_id) if operation_id is not None else None

    def validate():
        state, draft, _ = _scope(job_id, user_id, tenant_id, lock_reviewer=settings.IMPORT_V2_MATCHING_ENABLED is True)
        if op is not None:
            run = _existing(job_id, user_id, op)
        else:
            run = Run.objects.filter(draft__job_id=job_id).annotate(draft_number=F("draft__revision")).order_by("-draft_number").first()
        _authorize_run_status(state, draft, run, user_id)
        return state, run

    def receipt(value):
        response = {"analysis": value}
        if op is not None:
            response.update(committed=value is not None, operation_id=str(op))
        return response

    with jobs.boundary():
        state, run = validate()
        if run is None:
            return receipt(None)
        value = _status(run, state.revision, source_available=run.analysis_version == 1 or state.source.availability == "READY")
        if run.analysis_version == 1 or value["status"] not in {"COMPLETED", "FAILED"}:
            return receipt(value)

    # Completed results and task totals require a current file proof. Active
    # polling uses the stored availability marker and avoids repeated full hashes.
    available = _source_available(state.source)
    with jobs.boundary():
        current, confirmed = validate()
        if confirmed is None or (confirmed.pk, current.revision, current.source_id) != (run.pk, state.revision, state.source_id):
            raise AnalysisError("STALE_REVISION")
        return receipt(_status(
            confirmed, current.revision, source_available=available and current.source.availability == "READY",
            context={"tenant_id": tenant_id, "domain_id": current.sharing_domain_id},
        ))


def _reviewer_allowed(state, draft):
    decision = sharing_access.assess_access(
        user_id=draft["payload__settings__reviewer_id"],
        tenant_id=state.job.tenant_id,
        sharing_domain_id=state.sharing_domain_id,
        capability=sharing_access.Capability.MANAGE_IMPORT_DRAFT,
    )
    if not decision.allowed:
        raise AnalysisError("REVIEWER_ACCESS_DENIED")


def _authorize_match(user_id, state, agreement_id):
    decision = sharing_access.assess_access(
        user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id,
        capability=sharing_access.Capability.SHARED_MATCH,
    )
    if not decision.allowed or decision.agreement_id != agreement_id:
        raise AnalysisError("ACCESS_DENIED")


def _match_scope(run, state, draft, user_id):
    if settings.IMPORT_V2_MATCHING_ENABLED is not True or (
        run.analysis_version >= 3 and settings.IMPORT_V2_ENRICHMENT_ENABLED is not True
    ) or (run.analysis_version >= 4 and settings.IMPORT_V2_IMAGE_PREP_ENABLED is not True) or (
        run.analysis_version >= 5 and settings.IMPORT_V2_DASHBOARD_ENABLED is not True
    ):
        raise AnalysisError("ACCESS_DENIED")
    for participant in {user_id, run.requested_by_id, draft["payload__settings__reviewer_id"]}:
        _authorize_match(participant, state, run.agreement_id)


def result_page(*, job_id, user_id, tenant_id, revision, offset=0, group=None, kind=None):
    enabled()
    if settings.IMPORT_V2_MATCHING_ENABLED is not True:
        raise AnalysisError("IMPORT_V2_DISABLED")
    if type(revision) is not int or revision < 1 or type(offset) is not int or not 0 <= offset <= 20_000:
        raise AnalysisError("INVALID_DRAFT_COMMAND")
    if (group is not None and group not in review_basis.GROUPS) or (kind is not None and kind not in ("actor", "person", "link", "place")):
        raise AnalysisError("INVALID_ANALYSIS_FILTER")

    def validate():
        state, draft, decision = _scope(job_id, user_id, tenant_id, lock_reviewer=True)
        if state.revision != revision:
            raise AnalysisError("STALE_REVISION")
        run = Run.objects.filter(draft_id=draft["id"], analysis_version__gte=2).first()
        if run is None:
            raise AnalysisError("JOB_NOT_FOUND")
        if decision.agreement_id != run.agreement_id or run.stop_code == Run.Stop.ACCESS_REVOKED:
            raise AnalysisError("ACCESS_DENIED")
        _reviewer_allowed(state, draft)
        _match_scope(run, state, draft, user_id)
        if state.source.availability != "READY" or run.stop_code == Run.Stop.SOURCE_UNAVAILABLE:
            raise AnalysisError("IMPORT_FILE_UNAVAILABLE")
        return state, run

    with jobs.boundary():
        state, _ = validate()
    if not _source_available(state.source):
        raise AnalysisError("IMPORT_FILE_UNAVAILABLE")
    with jobs.boundary():
        state, run = validate()
        matches = Result.objects.filter(task__run=run, task__kind=Task.Kind.MATCH, task__status=Task.Status.SUCCEEDED)
        review = Result.objects.filter(task__run=run, task__kind=Task.Kind.REVIEW_PREP, task__status=Task.Status.SUCCEEDED)
        if group:
            filters = Q(outcome=group)
            if run.analysis_version >= 5 and group in ("READY", "NEEDS_CHOICE"):
                stale = _live_stale_ordinals(run, tenant_id=tenant_id, domain_id=state.sharing_domain_id)
                if group == "READY":
                    filters &= ~Q(ordinal__in=stale)
                else:
                    filters |= Q(outcome="READY", ordinal__in=stale)
            matches = matches.filter(ordinal__in=review.filter(filters).values("ordinal"))
        if kind:
            matches = matches.filter(candidate_kind=kind)
        rows = list(matches.order_by("ordinal").values("ordinal", "candidate_kind", "version", "outcome", "data")[offset:offset + 51])
        changed = matching.changed_targets(rows[:50], tenant_id=tenant_id, domain_id=state.sharing_domain_id)
        for row in rows[:50]:
            if any((row["candidate_kind"], target["id"]) in changed for target in row["data"]["targets"]):
                row["outcome"] = "STALE_CONTEXT"
                row["data"].update(targets=[], targets_truncated=False, proposed_action="REVIEW_IDENTITY")
            for target in row["data"]["targets"]:
                target.pop("context_stamp", None)
        if run.analysis_version >= 3:
            stages = Result.objects.filter(
                task__run=run, task__kind__in=[Task.Kind.ENRICH_PLAN, Task.Kind.PROVIDER],
                task__status=Task.Status.SUCCEEDED, task__operation__lte=7, ordinal__in=[row["ordinal"] for row in rows[:50]],
            ).order_by("task__operation").values("ordinal", "task__operation", "outcome", "data")
            by_ordinal = {row["ordinal"]: row for row in rows[:50]}
            stages = list(stages)
            plans = {stage["ordinal"]: stage["data"] for stage in stages if stage["task__operation"] == 0}
            stale_sites = _stale_known_sites(plans, state.sharing_domain_id, tenant_id=state.job.tenant_id)
            for stage in stages:
                row = by_ordinal[stage["ordinal"]]
                if not stage["task__operation"]:
                    row["enrichment"] = dict(level=stage["data"]["level"], outcome=stage["outcome"], sources=[])
                else:
                    operation = stage["task__operation"]
                    if operation >= 3 and stage["ordinal"] in stale_sites:
                        stage = _stale_source(operation)
                    data = {key: value for key, value in stage["data"].items() if key != "official_links"}
                    row["enrichment"]["sources"].append(dict(operation=operation, outcome=stage["outcome"], data=data))
        if run.analysis_version >= 4:
            ordinals = {row["ordinal"]: row for row in rows[:50]}
            image_stages = Result.objects.filter(
                Q(task__kind__in=[Task.Kind.IMAGE_PLAN, Task.Kind.IMAGE_KEEP]) | Q(task__kind=Task.Kind.PROVIDER, task__operation__gte=8),
                task__run=run, task__status=Task.Status.SUCCEEDED, ordinal__in=ordinals,
            ).order_by("task_id").values("ordinal", "outcome", "data", "task__kind", "task__operation")
            image_stages = list(image_stages)
            plans = {stage["ordinal"]:stage["data"] for stage in image_stages if stage["task__kind"] == Task.Kind.IMAGE_PLAN}
            stale_sites = _stale_known_sites(plans, state.sharing_domain_id, tenant_id=state.job.tenant_id)
            from crm.models import ImportImageRenewal
            refreshed = ImportImageRenewal.objects.filter(
                run=run, ordinal__in=ordinals, reviewer_id=user_id,
            ).order_by("ordinal", "-number").distinct("ordinal")
            observed_at = clock()
            for row in refreshed:
                observed = row.outcome
                if observed == "SVG_ONLY":
                    observed = "NO_RESULT"
                if observed == "LEASED":
                    observed = "PLANNED" if row.lease_until > observed_at else "PROVIDER_ERROR"
                image_stages.append(dict(
                    ordinal=row.ordinal, outcome=observed,
                    task__operation=9 if row.provider == "BRAVE" else 8,
                    data={"cache_id": row.cache_id, "organization_id": plans.get(row.ordinal, {}).get("organization_id")},
                ))
            for stage in image_stages:
                data = stage["data"]
                outcome = stage["outcome"]
                count = data.get("candidate_count", 0)
                if outcome == "KEEP_AVAILABLE":
                    # The image endpoint rechecks locked selection and checksum before offering KEEP.
                    outcome = "KEEP_CHECK_REQUIRED"
                if stage["task__operation"] == 8 and stage["ordinal"] in stale_sites:
                    outcome, count = "CONFLICT", 0
                elif outcome == "FOUND":
                    from . import image_preparation, transient_image
                    try:
                        count = len(transient_image.list_candidates(run.pk, stage["ordinal"], data.get("cache_id")))
                        if not count:
                            outcome = "CANDIDATES_EXPIRED"
                    except image_preparation.ImagePreparationError:
                        outcome, count = "CANDIDATES_EXPIRED", 0
                ordinals[stage["ordinal"]]["image"] = {
                    "outcome": outcome, "count": count,
                    "organization_id": data.get("organization_id"),
                }
        if run.analysis_version >= 5:
            ordinals = {row["ordinal"]: row for row in rows[:50]}
            for kind_value, model, label in (("actor", Organization, "name"), ("person", Person, "full_name")):
                targets = [target for row in ordinals.values() if row["candidate_kind"] == kind_value for target in row["data"]["targets"]]
                names = {(pk, str(stamp)): name for pk, stamp, name in model.objects.filter(
                    sharing_domain_id=state.sharing_domain_id, pk__in=[target["id"] for target in targets],
                ).values_list("pk", "canonical_write_stamp", label)}
                for target in targets:
                    identity = target["id"], target["stamp"]
                    if identity in names:
                        target["label"] = names[identity]
            stale_website = _stale_website_ordinals(run, tenant_id=tenant_id, domain_id=state.sharing_domain_id, ordinals=ordinals)
            for outcome in review.filter(ordinal__in=ordinals).values("ordinal", "outcome", "data"):
                row = ordinals[outcome["ordinal"]]
                row["review"] = {"group": outcome["outcome"], **outcome["data"]}
                if row["review"]["group"] == "SKIPPED":
                    continue
                problems = set(row["review"]["problems"])
                if outcome["ordinal"] in stale_website:
                    problems.add("STALE_SOURCE_CONTEXT")
                    row["review"]["proposed_action"] = "REVIEW_SOURCE"
                if row["outcome"] == "STALE_CONTEXT":
                    problems.add("STALE_MATCH_CONTEXT")
                    row["review"]["proposed_action"] = "REVIEW_IDENTITY"
                if problems != set(row["review"]["problems"]):
                    row["review"]["problems"] = sorted(problems)
                    if row["review"]["group"] == "READY":
                        row["review"]["group"] = "NEEDS_CHOICE"
        return {
            "analysis_id": run.pk, "analysis_version": run.analysis_version, "revision": revision,
            "source_id": str(state.source_id), "next_offset": offset + 50 if len(rows) == 51 else None,
            "results": rows[:50],
        }


def _worker_scope(run):
    # Decide staleness even if the old reviewer has ceased to be the current reviewer.
    try:
        state, draft, decision = _scope(run.draft.job_id, run.requested_by_id, run.tenant_id, lock_reviewer=True)
        if state.revision != run.draft.revision or draft["id"] != run.draft_id:
            return Run.Stop.STALE
        if decision.agreement_id != run.agreement_id:
            return Run.Stop.ACCESS_REVOKED
        _reviewer_allowed(state, draft)
        if run.analysis_version >= 2:
            _match_scope(run, state, draft, run.requested_by_id)
        if state.source.availability != "READY":
            return Run.Stop.SOURCE_UNAVAILABLE
    except jobs.DraftError as exc:
        if str(exc) not in ("ACCESS_DENIED", "REVIEWER_ACCESS_DENIED", "JOB_NOT_FOUND"):
            raise
        return Run.Stop.ACCESS_REVOKED
    return ""


def _run(run_id):
    return (Run.objects.select_related("draft__source").defer("draft__payload")
            .annotate(tenant_id=F("draft__job__tenant_id"), domain_id=F("draft__job__v2_draft__sharing_domain_id"), reviewer_id=F("draft__payload__settings__reviewer_id"))
            .get(pk=run_id))


def _stop(run, reason, now):
    run.stop_code = reason
    run.save(update_fields=["stop_code"])
    active = run.tasks.filter(status__in=[Task.Status.WAITING, Task.Status.LEASED])
    Attempt.objects.filter(task__in=active, outcome=Attempt.Outcome.LEASED).update(
        outcome=Attempt.Outcome.STOPPED, finished_at=now,
    )
    active.update(status=Task.Status.STOPPED, due_at=None)


def _transport_allowed(run, ordinal, operation):
    from . import research_clearance
    if operation in (1, 2):
        payload = run.draft.payload
        return research_clearance.registry_basis(payload, payload["candidates"][ordinal])
    return research_clearance.network(run, ordinal)


def _provider_available(task, synthetic_transport):
    if task.kind != Task.Kind.PROVIDER:
        return ""
    provider = enrichment.OPERATIONS[task.operation]
    is_live_fetch = (settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True if task.operation >= 8
                     else provider != enrichment.MODEL and enrichment.enabled(provider))
    return provider if synthetic_transport or is_live_fetch else ""


def _reserved_providers(now):
    from crm.models import ImportModelOffer, ImportOfficialLookup
    from . import model_trial
    reserved = Attempt.objects.exclude(provider="").filter(lease_until__gt=now).filter(
        Q(outcome=Attempt.Outcome.LEASED) | Q(outcome=Attempt.Outcome.STOPPED, transport_started_at__isnull=False),
    )
    from crm.models import BraveTrialReservation, ImportImageRenewal, ImportSiteSearch, ImportRegistrySearch
    web = [enrichment.BRAVE] if ImportSiteSearch.objects.filter(outcome="LEASED", lease_until__gt=now).exists() else []
    if ImportRegistrySearch.objects.filter(outcome="LEASED", lease_until__gt=now).exists():
        web.append(enrichment.BRREG)
    if ImportOfficialLookup.objects.filter(outcome="LEASED", lease_until__gt=now).exists():
        web.append(enrichment.OFFICIAL)
    manual = ImportImageRenewal.objects.filter(outcome="LEASED", lease_until__gt=now)
    providers = web + list(reserved.values_list("provider", flat=True)[:2]) + list(manual.values_list("provider", flat=True)[:2])
    if ImportModelOffer.objects.filter(status="SENT", started_at__gt=now-model_trial.LEASE).exists():
        providers.append(enrichment.MODEL)
    # A worker or renewal already holds a slot for its own paid image call.
    if enrichment.BRAVE not in providers and BraveTrialReservation.objects.filter(outcome="LEASED", lease_until__gt=now).exists():
        providers.append(enrichment.BRAVE)
    return providers


def _provider_seat(provider):
    # Serialize seat allocation in this short transaction; leases, not locks,
    # account for calls in progress after commit and after worker death.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(73623, 1)")
    providers = _reserved_providers(clock())
    return len(providers) < 2 and provider not in providers


def claim(*, synthetic_transport=False):
    enabled()
    due = Task.objects.filter(due_at__lte=Now())
    if synthetic_transport or settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED is True or settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True:
        providers = _reserved_providers(Now())
        blocked = [slot for slot, provider in enrichment.OPERATIONS.items() if len(providers) >= 2 or provider in providers]
        due = due.exclude(kind=Task.Kind.PROVIDER, operation__in=blocked)
    next_task = due.order_by("due_at", "id").values_list("id", "run_id").first()
    if not next_task:
        return None
    task_id, run_id = next_task
    run = _run(run_id)
    with jobs.boundary():
        reason = _worker_scope(run)
        run = Run.objects.select_for_update().get(pk=run_id)
        task = Task.objects.select_for_update().get(pk=task_id)
        now = clock()
        if task.due_at is None or task.due_at > now:
            return None
        if reason:
            _stop(run, reason, now)
            return None
        if task.status == Task.Status.LEASED:
            Attempt.objects.filter(task=task, outcome=Attempt.Outcome.LEASED).update(
                outcome=Attempt.Outcome.EXPIRED, finished_at=now,
            )
        # A worker may have disappeared after dispatch but before recording
        # the result. A fresh lease must never repeat that paid image search.
        sent = task.kind == Task.Kind.PROVIDER and task.operation == 9 and task.attempts.filter(
            transport_started_at__isnull=False,
        ).exists()
        if sent:
            # The lease expired, so only the provider outcome is unknown.
            # A missing optional image must not block profile review.
            _save_step(run, task, [dict(
                ordinal=task.ordinal, candidate_kind="actor", outcome="PROVIDER_ERROR",
                data={"provider": enrichment.BRAVE, "candidate_count": 0},
            )], [], now)
            task.status, task.due_at = Task.Status.SUCCEEDED, None
            task.save(update_fields=["status", "due_at"])
            _maybe_review(run, now)
            return None
        if task.attempt_count >= MAX_ATTEMPTS:
            task.status, task.due_at = Task.Status.FAILED, None
            task.save(update_fields=["status", "due_at"])
            _maybe_review(run, now)
            return None
        provider = _provider_available(task, synthetic_transport)
        if provider and not _transport_allowed(run, task.ordinal, task.operation):
            provider = ""
        if provider and not _provider_seat(provider):
            return None
        task.attempt_count += 1
        task.due_at = now + LEASE
        task.status = Task.Status.LEASED
        task.save(update_fields=["attempt_count", "due_at", "status"])
        attempt = Attempt.objects.create(
            task=task, number=task.attempt_count, lease_until=task.due_at,
            database_identity=database_identity(), provider=provider,
        )
        return Reservation(task_id, attempt.token)


def _check(reservation, outcome=None, records=None, next_tasks=()):
    enabled()
    initial = Task.objects.only("run_id").get(pk=reservation.task_id)
    run = _run(initial.run_id)
    # Source hashing and task execution sit outside the short database transactions.
    source_available = _source_available(run.draft.source, worker_proof=run.analysis_version >= 3)
    with jobs.boundary():
        reason = _worker_scope(run)
        Run.objects.select_for_update().only("pk").get(pk=initial.run_id)
        task = Task.objects.select_for_update().get(pk=reservation.task_id)
        now = clock()
        attempt = Attempt.objects.filter(task=task, token=reservation.token, outcome=Attempt.Outcome.LEASED).first()
        if (attempt is None or task.status != Task.Status.LEASED or attempt.number != task.attempt_count
                or attempt.lease_until <= now or attempt.database_identity != database_identity()):
            return None
        if reason or not source_available:
            _stop(run, reason or Run.Stop.SOURCE_UNAVAILABLE, now)
            return None
        if outcome is None:
            deadline = None
            if attempt.provider:
                remaining = (attempt.lease_until - now).total_seconds() - 2
                if attempt.transport_started_at or remaining <= enrichment.TIMEOUT[attempt.provider]:
                    return None
                deadline = monotonic() + remaining
                attempt.transport_started_at = now
                attempt.save(update_fields=["transport_started_at"])
            return Work(task.ordinal, task.candidate_kind, task.kind, run.draft_id, run.basis_digest,
                        run.tenant_id, run.domain_id, run.pk, task.operation, attempt.number, deadline, run.analysis_version,
                        run.reviewer_id)
        if outcome == Attempt.Outcome.SUCCEEDED and task.kind == Task.Kind.MATCH:
            if records is None or len(records) != run.candidate_count:
                raise ValueError("A matching result must cover the immutable basis")
            if matching.changed_targets(records, tenant_id=run.tenant_id, domain_id=run.domain_id):
                outcome = Attempt.Outcome.RETRY
            else:
                _save_step(run, task, records, next_tasks, now)
        elif outcome == Attempt.Outcome.SUCCEEDED and task.kind in (Task.Kind.ENRICH_PLAN, Task.Kind.IMAGE_PLAN, Task.Kind.IMAGE_KEEP, Task.Kind.PROVIDER, Task.Kind.REVIEW_PREP):
            if records is None:
                raise ValueError("An enrichment step requires its results")
            if task.kind == Task.Kind.PROVIDER and 3 <= task.operation <= 8:
                plan_kind = Task.Kind.IMAGE_PLAN if task.operation == 8 else Task.Kind.ENRICH_PLAN
                plan = Result.objects.values_list("data", flat=True).get(task__kind=plan_kind, task__run=run, ordinal=task.ordinal)
                if _stale_known_sites({task.ordinal: plan}, run.domain_id, tenant_id=run.tenant_id):
                    records = [dict(ordinal=task.ordinal, candidate_kind="actor", **_stale_source(task.operation))]
                    next_tasks = []
            _save_step(run, task, records, next_tasks, now)
        elif records is not None or next_tasks:
            raise ValueError("Unexpected analysis results")
        attempt.outcome = outcome
        attempt.finished_at = now
        attempt.save(update_fields=["outcome", "finished_at"])
        if outcome == Attempt.Outcome.SUCCEEDED:
            task.status, task.due_at = Task.Status.SUCCEEDED, None
        elif outcome == Attempt.Outcome.RETRY and task.attempt_count < MAX_ATTEMPTS:
            task.status, task.due_at = Task.Status.WAITING, now + RETRY_DELAY
        else:
            task.status, task.due_at = Task.Status.FAILED, None
        task.save(update_fields=["status", "due_at"])
        _maybe_review(run, now)
        return True


def _maybe_review(run, now):
    # The run row is locked. Wait for the last register step before scheduling
    # the image batch so an independently confirmed website is available.
    if (run.analysis_version >= 4 and not run.stop_code and not run.tasks.filter(kind=Task.Kind.IMAGE_PLAN).exists()
            and run.tasks.filter(kind=Task.Kind.ENRICH_PLAN, status__in=[Task.Status.SUCCEEDED, Task.Status.FAILED]).exists()
            and not run.tasks.filter(kind=Task.Kind.PROVIDER, operation__in=(1, 2),
                                     status__in=[Task.Status.WAITING, Task.Status.LEASED]).exists()):
        Task.objects.create(run=run, due_at=now, **_batch_task(Task.Kind.IMAGE_PLAN))
    if run.analysis_version < 5 or run.stop_code:
        return
    if run.tasks.filter(Q(kind=Task.Kind.REVIEW_PREP) | Q(status__in=[Task.Status.LEASED, Task.Status.WAITING])).exists():
        return
    if run.tasks.filter(kind=Task.Kind.MATCH, status=Task.Status.SUCCEEDED).exists():
        Task.objects.create(run=run, due_at=now, **_batch_task(Task.Kind.REVIEW_PREP))


def _save_step(run, task, records, next_tasks, now):
    Result.objects.bulk_create([Result(task_id=task.pk, **record) for record in records], batch_size=500)
    if next_tasks:
        Task.objects.bulk_create([Task(run_id=run.pk, due_at=now, **spec) for spec in next_tasks], batch_size=500)


def begin(reservation):
    return _check(reservation)


def finish(reservation, outcome, *, records=None, next_tasks=()):
    if outcome not in (Attempt.Outcome.SUCCEEDED, Attempt.Outcome.RETRY, Attempt.Outcome.PERMANENT_FAILURE):
        raise ValueError("Invalid analysis outcome")
    return bool(_check(reservation, outcome, records, next_tasks))


def check_basis(work):
    """A real internal work unit with no matching, enrichment, provider or CRM effects."""
    if work.kind != Task.Kind.CHECK_BASIS or work.ordinal < 0:
        return Attempt.Outcome.PERMANENT_FAILURE
    return Attempt.Outcome.SUCCEEDED


def _batch_task(kind):
    return dict(kind=kind, candidate_kind="batch", ordinal=0)


def _operation_task(ordinal, operation):
    return dict(kind=Task.Kind.PROVIDER, candidate_kind="actor", ordinal=ordinal, operation=operation)


def _run_basis(reservation, work):
    payload = ImportDraftRevision.objects.values_list("payload", flat=True).get(pk=work.draft_id)
    basis = rules.effective(payload)
    if jobs.digest(basis) != work.basis_digest:
        finish(reservation, Attempt.Outcome.PERMANENT_FAILURE)
        return
    if work.kind == Task.Kind.MATCH:
        records = matching.evaluate(basis, tenant_id=work.tenant_id, domain_id=work.domain_id)
        next_tasks = [_batch_task(Task.Kind.ENRICH_PLAN)] if work.analysis_version >= 3 else []
    else:
        records, next_tasks = [], []
        matches = {row["ordinal"]: row for row in Result.objects.filter(task__run_id=work.run_id, task__kind=Task.Kind.MATCH)
                   .values("ordinal", "outcome", "data")}
        if work.kind == Task.Kind.IMAGE_PLAN:
            from . import image_discovery, site_search
            private_terms = site_search.sensitive_terms(payload)
            planned_images = set()
            registrations = {row.ordinal: row for row in Result.objects.filter(
                task__run_id=work.run_id, task__kind=Task.Kind.PROVIDER, task__operation__in=(1, 2),
                task__status=Task.Status.SUCCEEDED, outcome="FOUND", data__provider=enrichment.BRREG,
            )}
            discovery = image_discovery.context(matches, tenant_id=work.tenant_id, domain_id=work.domain_id, actor_id=work.actor_id)
        if work.kind == Task.Kind.REVIEW_PREP:
            records = _review_results(work, basis, matches, payload["source_problems"])
            finish(reservation, Attempt.Outcome.SUCCEEDED, records=records)
            return
        from crm.models import ImportSearchSelection
        approved = ImportSearchSelection.objects.filter(run_id=work.run_id).values_list("ordinals", flat=True).first()
        approved = set(approved) if approved is not None else None
        from . import research_clearance
        run = _run(work.run_id)
        for ordinal, candidate in enumerate(basis):
            if candidate["type"] not in ("actor", "person") or candidate.get("excluded"):
                continue
            grouped = (approved is not None and candidate["type"] == "actor" and
                       candidate["fields"].get("enrichment") == "EXTENDED")
            if grouped and ordinal not in approved:
                outcome, data = "DISABLED", {}
            elif work.kind == Task.Kind.IMAGE_PLAN:
                if candidate["type"] != "actor":
                    continue
                outcome, data = image_discovery.plan(candidate, matches[ordinal], discovery, registrations.get(ordinal), private_terms=private_terms,
                                                     planned_images=planned_images,
                                                     actor_basis=(site_search.actor_search_basis(payload, candidate)
                                                                  and research_clearance.network(run, ordinal)))
                if outcome == "CHECK_KEEP":
                    if grouped:
                        data = dict(data, deferred=True)
                    next_tasks.append(dict(kind=Task.Kind.IMAGE_KEEP, candidate_kind="actor", ordinal=ordinal))
                elif outcome == "PLANNED":
                    if grouped:
                        data = dict(data, deferred=True)
                    else:
                        next_tasks.append(_operation_task(ordinal, image_discovery.lookup_operation(data)))
            else:
                outcome, data = enrichment.plan(candidate, matches[ordinal])
                if grouped and "known_site" in data:
                    # A file/domain match alone cannot authorize a CRM page request.
                    # PAGE rechecks the selected identity and publication during review.
                    data.pop("known_site")
                    if not data.get("organization_number"):
                        outcome = "NO_BASIS"
                if outcome == "PLANNED":
                    op = enrichment.next_operation(data, {})
                    if _transport_allowed(run, ordinal, op):
                        next_tasks.append(_operation_task(ordinal, op))
                    else:
                        outcome, data = "NO_BASIS", {"level":data["level"]}
            records.append(dict(ordinal=ordinal, candidate_kind=candidate["type"], outcome=outcome, data=data))
    finish(reservation, Attempt.Outcome.SUCCEEDED, records=records, next_tasks=next_tasks)


def _stale_known_sites(plans, domain_id, *, tenant_id=None):
    known = {ordinal: plan for ordinal, plan in plans.items() if plan.get("known_site")}
    if not known:
        return set()
    matching_actors = Organization.objects.filter(
        sharing_domain_id=domain_id, pk__in={plan["known_site"]["id"] for plan in known.values()},
    )
    from crm.services.organization_archive import unavailable_ids
    matching_actors = matching_actors.exclude(pk__in=unavailable_ids(tenant_id))
    current = {pk: (str(stamp), enrichment.website_host(enrichment.official_root(url)))
               for pk, stamp, url in matching_actors.values_list("pk", "canonical_write_stamp", "website_url")}
    restricted = {plan["known_site"]["id"] for plan in known.values() if plan["known_site"].get("requires_visibility")}
    visible = set()
    if restricted and tenant_id is not None:
        visible = set(matching_actors.filter(
            Q(tenant_assignments__tenant_id=tenant_id) | Q(is_published=True), pk__in=restricted,
        ).values_list("pk", flat=True))
    return {ordinal for ordinal, plan in known.items() if current.get(plan["known_site"]["id"]) != (
        plan["known_site"]["stamp"], enrichment.website_host(plan["official_root"]),
    ) or (plan["known_site"].get("requires_visibility") and plan["known_site"]["id"] not in visible)}


def _stale_source(operation):
    return {"outcome": "CONFLICT", "data": {"provider": enrichment.OPERATIONS[operation], "problems": ["STALE_WEBSITE_IDENTITY"]}}


def _review_results(work, basis, matches, source_problems):
    outcomes = defaultdict(list)
    sources = Result.objects.filter(
        Q(task__operation__lte=7) | Q(task__operation=8, outcome="CONFLICT"),
        task__run_id=work.run_id, task__kind=Task.Kind.PROVIDER,
    )
    for ordinal, outcome in sources.values_list("ordinal", "outcome"):
        outcomes[ordinal].append(outcome)
    failed = set()
    for kind, ordinal in Task.objects.filter(run_id=work.run_id, status=Task.Status.FAILED).values_list("kind", "ordinal"):
        if kind in (Task.Kind.IMAGE_PLAN, Task.Kind.ENRICH_PLAN):
            failed.update(range(len(basis)))
        else:
            failed.add(ordinal)
    return list(review_basis.prepare(basis, matches, outcomes, failed, source_problems))


def _run_provider(reservation, work, runner):
    rows = Result.objects.filter(
        task__run_id=work.run_id, task__kind__in=(Task.Kind.ENRICH_PLAN, Task.Kind.PROVIDER), ordinal=work.ordinal,
        task__operation__lte=7,
    ).values("task__operation", "outcome", "data")
    completed = {row["task__operation"]: row for row in rows}
    plan = completed.pop(0)["data"]
    provider = enrichment.OPERATIONS[work.operation]
    if work.transport_deadline is None or not _transport_allowed(_run(work.run_id), work.ordinal, work.operation):
        outcome, data = "DISABLED", {}
    elif work.transport_deadline - monotonic() <= enrichment.TIMEOUT[provider]:
        outcome, data = "RETRYABLE_ERROR", {"code": "LEASE_WINDOW"}
    elif provider in (enrichment.OFFICIAL, enrichment.MODEL) and _stale_known_sites({work.ordinal: plan}, work.domain_id, tenant_id=work.tenant_id):
        outcome, data = "CONFLICT", {"problems": ["STALE_WEBSITE_IDENTITY"]}
    else:
        argument = enrichment.operation_argument(work.operation, plan, completed)
        outcome, data = runner(provider, slot=work.operation - 1, argument=argument)
    if outcome == "RETRYABLE_ERROR":
        if work.attempt_number < MAX_ATTEMPTS:
            finish(reservation, Attempt.Outcome.RETRY)
            return
        outcome = "PROVIDER_ERROR"
    outcome, data = enrichment.compare_source(plan, outcome, data)
    data["provider"] = provider
    record = dict(ordinal=work.ordinal, candidate_kind="actor", outcome=outcome, data=data)
    completed[work.operation] = record
    successor = enrichment.next_operation(plan, completed)
    next_tasks = ([_operation_task(work.ordinal, successor)]
                  if successor and _transport_allowed(_run(work.run_id), work.ordinal, successor) else [])
    finish(reservation, Attempt.Outcome.SUCCEEDED, records=[record], next_tasks=next_tasks)


def _run_image(reservation, work, runner):
    from . import image_discovery, site_search, transient_image
    from .image_preparation import ImagePreparationError

    plan = Result.objects.values_list("data", flat=True).get(task__run_id=work.run_id, task__kind=Task.Kind.IMAGE_PLAN,
                                                              ordinal=work.ordinal)
    next_tasks = []
    if work.kind == Task.Kind.IMAGE_KEEP:
        outcome = image_discovery.verify_keep(plan, work.tenant_id)
        data = {"organization_id": plan["organization_id"]}
        replacement = image_discovery.lookup_operation(plan)
        if outcome in ("NO_BASIS", "IMAGE_DENIED") and replacement and not plan.get("deferred"):
            next_tasks.append(_operation_task(work.ordinal, replacement))
    else:
        provider = enrichment.OPERATIONS[work.operation]
        data = {"provider": provider, "candidate_count": 0}
        if "organization_id" in plan:
            data["organization_id"] = plan["organization_id"]
        try:
            transient_image.root()
        except ImagePreparationError:
            outcome = "TRANSIENT_UNAVAILABLE"
        else:
            if work.transport_deadline is None:
                outcome = "DISABLED"
            elif work.transport_deadline - monotonic() <= enrichment.TIMEOUT[provider]:
                outcome = "RETRYABLE_ERROR"
            elif (not site_search.frozen_actor_basis(work.draft_id, work.ordinal)
                  or not _transport_allowed(_run(work.run_id), work.ordinal, work.operation)):
                # Paused jobs may predate explicit source typing.
                outcome = "DISABLED"
            elif work.operation == image_discovery.BRAVE_OPERATION and plan.get("brave_name_checked") is not True:
                # Do not dispatch a paused plan made before the privacy check.
                outcome = "DISABLED"
            elif work.operation == image_discovery.WEB_OPERATION and _stale_known_sites({work.ordinal: plan}, work.domain_id, tenant_id=work.tenant_id):
                outcome, data = "CONFLICT", _stale_source(work.operation)["data"]
            else:
                field = f"payload__candidates__{work.ordinal}__fields__name"
                name = ImportDraftRevision.objects.values_list(field, flat=True).get(pk=work.draft_id)
                argument = {"name": " ".join((name or "").split())[:160]}
                if work.operation == image_discovery.WEB_OPERATION:
                    argument["website"] = plan["official_root"]
                else:
                    argument["actor_id"] = work.actor_id
                outcome, hits = runner(provider, slot=work.operation, argument=argument)
                if outcome == "SVG_ONLY":
                    data["svg_only"] = True
                    outcome = "NO_RESULT"
                if hits:
                    try:
                        data["cache_id"], data["candidate_count"] = transient_image.write(work.run_id, work.ordinal, hits)
                    except ImagePreparationError:
                        outcome = "TRANSIENT_UNAVAILABLE"
        if outcome == "RETRYABLE_ERROR":
            if work.operation != image_discovery.BRAVE_OPERATION and work.attempt_number < MAX_ATTEMPTS:
                finish(reservation, Attempt.Outcome.RETRY)
                return
            outcome = "PROVIDER_ERROR"
        if outcome in {"NO_RESULT", "NOT_FOUND", "PROVIDER_ERROR"} and work.operation == 8 and plan.get("brave_available"):
            next_tasks.append(_operation_task(work.ordinal, 9))
    record = dict(ordinal=work.ordinal, candidate_kind="actor", outcome=outcome, data=data)
    finish(reservation, Attempt.Outcome.SUCCEEDED, records=[record], next_tasks=next_tasks)


def run_one(*, provider_runner=None):
    reservation = claim(synthetic_transport=provider_runner is not None)
    if not reservation:
        return False
    work = begin(reservation)
    if not work:
        return True
    if work.kind in (Task.Kind.MATCH, Task.Kind.ENRICH_PLAN, Task.Kind.IMAGE_PLAN, Task.Kind.REVIEW_PREP):
        _run_basis(reservation, work)
    elif work.kind == Task.Kind.IMAGE_KEEP or (work.kind == Task.Kind.PROVIDER and work.operation >= 8):
        from .image_discovery import invoke
        _run_image(reservation, work, provider_runner or invoke)
    elif work.kind == Task.Kind.PROVIDER:
        _run_provider(reservation, work, provider_runner or enrichment.invoke)
    else:
        finish(reservation, check_basis(work))
    return True
