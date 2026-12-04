"""Private, revision-bound analysis work. Stage commits share the original lease and scope fence."""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID
from django.conf import settings
from django.db import connection
from django.db.models import Case, Count, F, Value, When
from django.db.models.functions import Now
from crm.models import (
    ImportAnalysisAttempt as Attempt,
    ImportAnalysisResult as Result,
    ImportAnalysisRun as Run,
    ImportAnalysisTask as Task,
    ImportDraftRevision,
    ImportDraftState,
)
from crm.services.domain_backfill import database_identity
from crm.services import sharing_access
from . import jobs, matching, rules, storage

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
    revisions = ImportDraftRevision.objects.filter(job_id=job_id, revision=state.revision, source_id=state.source_id)
    if payload:
        draft = revisions.values("id", "payload", "payload__settings__reviewer_id").get()
    else:
        draft = revisions.values("id", "payload__settings__reviewer_id").get()
    if user_id not in (state.job.created_by_id, draft["payload__settings__reviewer_id"]):
        raise AnalysisError("JOB_NOT_FOUND")
    return state, draft, decision


def _source_available(source):
    try:
        with storage.storage_lock(shared=True):
            return source.availability == "READY" and storage.verify(source) == "READY"
    except (storage.StorageError, OSError):
        return False


def _existing(job_id, user_id, op):
    return (
        Run.objects.filter(draft__job_id=job_id, requested_by_id=user_id, operation_id=op)
        .annotate(draft_number=F("draft__revision")).first()
    )


def _status(run, current_revision, draft_revision=None):
    observed = Case(
        When(status=Task.Status.LEASED, due_at__lte=Now(), then=Value(Task.Status.WAITING)),
        default=F("status"),
    )
    counts = dict(run.tasks.values(observed=observed).annotate(count=Count("id")).values_list("observed", "count"))
    waiting, leased, succeeded, failed, stopped = (counts.get(s, 0) for s in Task.Status.values)
    revision = draft_revision if draft_revision is not None else run.draft_number
    if revision != current_revision:
        status = "STALE"
    elif run.stop_code:
        status = run.stop_code
    elif leased:
        status = "RUNNING"
    elif waiting:
        status = "WAITING"
    elif failed:
        status = "FAILED"
    else:
        status = "COMPLETED"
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
        "mode": "MATCHING" if run.analysis_version >= 2 else "BASIS_CHECK",
        "analysis_version": run.analysis_version,
    }


def start(*, job_id, user_id, tenant_id, expected_revision, operation_id):
    enabled()
    op = jobs.operation(operation_id)
    if type(expected_revision) is not int or expected_revision < 1:
        raise AnalysisError("INVALID_DRAFT_COMMAND")
    request_digest = jobs.digest({"expected_revision": expected_revision})

    def validate_start(*, payload):
        state, draft, decision = _scope(job_id, user_id, tenant_id, payload=payload, lock_reviewer=True)
        existing = _existing(job_id, user_id, op)
        if existing:
            if existing.request_digest != request_digest:
                raise AnalysisError("OPERATION_CONTENT_CONFLICT")
            return state, draft, decision, existing
        if state.revision != expected_revision:
            raise AnalysisError("STALE_REVISION")
        if Run.objects.filter(draft_id=draft["id"]).exists():
            raise AnalysisError("ANALYSIS_ALREADY_STARTED")
        return state, draft, decision, None

    with jobs.boundary():
        state, draft, decision, existing = validate_start(payload=True)
        if existing:
            return _status(existing, state.revision)
    if not draft["payload"]["mapping_complete"]:
        raise AnalysisError("ANALYSIS_MAPPING_REQUIRED")
    if not _source_available(state.source):
        raise AnalysisError("IMPORT_FILE_UNAVAILABLE")
    basis = rules.effective(draft["payload"])
    if not basis:
        raise AnalysisError("ANALYSIS_NO_CANDIDATES")
    basis_digest = jobs.digest(basis)
    with jobs.boundary():
        current, current_draft, current_decision, existing = validate_start(payload=False)
        if existing:
            return _status(existing, current.revision)
        if current.source.availability != "READY" or current.source_id != state.source_id:
            raise AnalysisError("IMPORT_FILE_UNAVAILABLE")
        if current_decision.agreement_id != decision.agreement_id or current_draft["id"] != draft["id"]:
            raise AnalysisError("ACCESS_DENIED")
        _reviewer_allowed(current, current_draft)
        matching_enabled = settings.IMPORT_V2_MATCHING_ENABLED is True
        if matching_enabled:
            _authorize_match(user_id, current, decision.agreement_id)
            _authorize_match(current_draft["payload__settings__reviewer_id"], current, decision.agreement_id)
        run = Run.objects.create(
            draft_id=draft["id"], requested_by_id=user_id, agreement_id=decision.agreement_id,
            operation_id=op, request_digest=request_digest, basis_digest=basis_digest,
            analysis_version=2 if matching_enabled else 1, candidate_count=len(basis),
        )
        due = clock()
        if matching_enabled:
            Task.objects.create(run=run, kind=Task.Kind.MATCH, ordinal=0, candidate_kind="batch", due_at=due)
        else:
            Task.objects.bulk_create(
                [Task(run=run, ordinal=i, candidate_kind=c["type"], due_at=due) for i, c in enumerate(basis)],
                batch_size=500,
            )
        return _status(run, current.revision, expected_revision)


def status(*, job_id, user_id, tenant_id, operation_id=None):
    enabled()
    op = jobs.operation(operation_id) if operation_id is not None else None
    with jobs.boundary():
        state, _, _ = _scope(job_id, user_id, tenant_id)
        if op is not None:
            run = _existing(job_id, user_id, op)
            return {
                "committed": run is not None,
                "operation_id": str(op),
                "analysis": _status(run, state.revision) if run else None,
            }
        run = (Run.objects.filter(draft__job_id=job_id)
               .annotate(draft_number=F("draft__revision")).order_by("-draft_number").first())
        return {"analysis": _status(run, state.revision) if run else None}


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
    if settings.IMPORT_V2_MATCHING_ENABLED is not True:
        raise AnalysisError("ACCESS_DENIED")
    for participant in {user_id, run.requested_by_id, draft["payload__settings__reviewer_id"]}:
        _authorize_match(participant, state, run.agreement_id)


def result_page(*, job_id, user_id, tenant_id, revision, offset=0):
    enabled()
    if settings.IMPORT_V2_MATCHING_ENABLED is not True:
        raise AnalysisError("IMPORT_V2_DISABLED")
    if type(revision) is not int or revision < 1 or type(offset) is not int or not 0 <= offset <= 20_000:
        raise AnalysisError("INVALID_DRAFT_COMMAND")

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
        rows = list(Result.objects.filter(task__run=run, task__kind=Task.Kind.MATCH, task__status=Task.Status.SUCCEEDED)
                    .order_by("ordinal").values("ordinal", "candidate_kind", "version", "outcome", "data")[offset:offset + 51])
        changed = matching.changed_targets(rows[:50], tenant_id=tenant_id, domain_id=state.sharing_domain_id)
        for row in rows[:50]:
            if any((row["candidate_kind"], target["id"]) in changed for target in row["data"]["targets"]):
                row["outcome"] = "STALE_CONTEXT"
                row["data"].update(targets=[], targets_truncated=False, proposed_action="REVIEW_IDENTITY")
            for target in row["data"]["targets"]:
                target.pop("context_stamp", None)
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
            .annotate(tenant_id=F("draft__job__tenant_id"), domain_id=F("draft__job__v2_draft__sharing_domain_id"))
            .get(pk=run_id))


def _stop(run, reason, now):
    run.stop_code = reason
    run.save(update_fields=["stop_code"])
    active = run.tasks.filter(status__in=[Task.Status.WAITING, Task.Status.LEASED])
    Attempt.objects.filter(task__in=active, outcome=Attempt.Outcome.LEASED).update(
        outcome=Attempt.Outcome.STOPPED, finished_at=now,
    )
    active.update(status=Task.Status.STOPPED, due_at=None)


def claim():
    enabled()
    next_task = (
        Task.objects.filter(due_at__lte=Now()).order_by("due_at", "id").values_list("id", "run_id").first()
    )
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
        if task.attempt_count >= MAX_ATTEMPTS:
            task.status, task.due_at = Task.Status.FAILED, None
            task.save(update_fields=["status", "due_at"])
            return None
        task.attempt_count += 1
        task.due_at = now + LEASE
        task.status = Task.Status.LEASED
        task.save(update_fields=["attempt_count", "due_at", "status"])
        attempt = Attempt.objects.create(
            task=task, number=task.attempt_count, lease_until=task.due_at,
            database_identity=database_identity(),
        )
        return Reservation(task_id, attempt.token)


def _check(reservation, outcome=None, records=None):
    enabled()
    initial = Task.objects.only("run_id").get(pk=reservation.task_id)
    run = _run(initial.run_id)
    # Source hashing and task execution sit outside the short database transactions.
    source_available = _source_available(run.draft.source)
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
            return Work(task.ordinal, task.candidate_kind, task.kind, run.draft_id, run.basis_digest,
                        run.tenant_id, run.domain_id)
        if outcome == Attempt.Outcome.SUCCEEDED and task.kind == Task.Kind.MATCH:
            if records is None or len(records) != run.candidate_count:
                raise ValueError("A matching result must cover the immutable basis")
            if matching.changed_targets(records, tenant_id=run.tenant_id, domain_id=run.domain_id):
                outcome = Attempt.Outcome.RETRY
            else:
                Result.objects.bulk_create([Result(task_id=task.pk, **record) for record in records], batch_size=500)
        elif records is not None:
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
        return True


def begin(reservation):
    return _check(reservation)


def finish(reservation, outcome, *, records=None):
    if outcome not in (Attempt.Outcome.SUCCEEDED, Attempt.Outcome.RETRY, Attempt.Outcome.PERMANENT_FAILURE):
        raise ValueError("Invalid analysis outcome")
    return bool(_check(reservation, outcome, records))


def check_basis(work):
    """A real internal work unit with no matching, enrichment, provider or CRM effects."""
    if work.kind != Task.Kind.CHECK_BASIS or work.ordinal < 0:
        return Attempt.Outcome.PERMANENT_FAILURE
    return Attempt.Outcome.SUCCEEDED


def run_one():
    reservation = claim()
    if reservation:
        work = begin(reservation)
        if work and work.kind == Task.Kind.MATCH:
            payload = ImportDraftRevision.objects.values_list("payload", flat=True).get(pk=work.draft_id)
            basis = rules.effective(payload)
            if jobs.digest(basis) != work.basis_digest:
                finish(reservation, Attempt.Outcome.PERMANENT_FAILURE)
            else:
                records = matching.evaluate(basis, tenant_id=work.tenant_id, domain_id=work.domain_id)
                finish(reservation, Attempt.Outcome.SUCCEEDED, records=records)
        elif work:
            finish(reservation, check_basis(work))
    return reservation is not None
