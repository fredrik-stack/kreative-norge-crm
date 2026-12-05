"""Authorized review decisions for the current immutable analysis candidate."""

from contextlib import contextmanager
from copy import deepcopy
import json

from django.conf import settings
from django.db import connection

from crm.models import ImportAnalysisResult, ImportAnalysisRun, ImportAnalysisTask, ImportReviewRevision
from crm.services import sharing_access
from . import analysis, jobs, matching, review_basis, rules, schema, storage


class ReviewError(jobs.DraftError):
    pass


class ReviewBlocked(ReviewError):
    def __init__(self, problems):
        super().__init__("REVIEW_PROBLEMS_REMAIN")
        self.problems = problems


ADVISORY = frozenset({
    *review_basis.SOURCE_PROBLEMS.values(), "STALE_SOURCE_CONTEXT",
})
IDENTITY_PROBLEMS = frozenset({"IDENTITY_REQUIRES_CHOICE", "STALE_MATCH_CONTEXT"})
CONTACT_PROBLEMS = frozenset({
    "CONTACT_VALUE_CONFLICT", "CONTACT_ID_OWNER_CONFLICT", "CONFLICTING_CONTACT_PUBLICATION",
    "CONTACT_REFERENCE_REQUIRED", "CONTACT_REFERENCE_WRONG_PERSON",
})
FIELDS = {schema.TYPES[sheet]: frozenset(fields) - {schema.IDENTITIES[sheet]} for sheet, fields in schema.SHEETS.items()}
INPUT_LIMIT = 4000
SECTIONS = ("identity", "core", "contacts", "relationships", "places", "classification", "visibility", "sources")


def enabled():
    analysis.enabled()
    if settings.IMPORT_V2_REVIEW_ENABLED is not True or settings.IMPORT_V2_DASHBOARD_ENABLED is not True:
        raise ReviewError("IMPORT_V2_DISABLED")


def _scope(*, job_id, user_id, tenant_id, revision):
    state, draft, decision = analysis._scope(job_id, user_id, tenant_id, lock_reviewer=True)
    if type(revision) is not int or revision != state.revision:
        raise ReviewError("STALE_REVISION")
    if user_id != draft["payload__settings__reviewer_id"]:
        raise ReviewError("REVIEWER_ACCESS_DENIED")

    run = ImportAnalysisRun.objects.filter(draft_id=draft["id"], analysis_version__gte=5).first()
    if run is None:
        raise ReviewError("REVIEW_ANALYSIS_REQUIRED")
    if decision.agreement_id != run.agreement_id or run.stop_code in ("ACCESS_REVOKED", "STALE"):
        raise ReviewError("ACCESS_DENIED")
    analysis._reviewer_allowed(state, draft)
    analysis._match_scope(run, state, draft, user_id)
    if state.source.availability != "READY" or run.stop_code == "SOURCE_UNAVAILABLE":
        raise ReviewError("IMPORT_FILE_UNAVAILABLE")
    if not run.tasks.filter(kind=ImportAnalysisTask.Kind.REVIEW_PREP, status=ImportAnalysisTask.Status.SUCCEEDED).exists():
        raise ReviewError("REVIEW_ANALYSIS_REQUIRED")
    return state, run


@contextmanager
def _current(**scope):
    enabled()
    with jobs.boundary():
        state, run = _scope(**scope)
    try:
        # Use the same lock order as ingestion. Reverify authority after the file
        # check and keep the file fenced against coordinated removal until commit.
        with storage.storage_lock(shared=True):
            if not storage.verify_worker_source(state.source):
                raise ReviewError("IMPORT_FILE_UNAVAILABLE")
            with jobs.boundary():
                current, current_run = _scope(**scope)
                if current.source_id != state.source_id or current_run.pk != run.pk:
                    raise ReviewError("STALE_REVISION")
                yield current, current_run
    except (storage.StorageError, OSError):
        raise ReviewError("IMPORT_FILE_UNAVAILABLE") from None


def _candidate(run, ordinal):
    if type(ordinal) is not int or not 0 <= ordinal < run.candidate_count:
        raise ReviewError("JOB_NOT_FOUND")

    # PostgreSQL projects the active candidate and its frozen rules. A review
    # write does not load, assemble or send the remaining candidates.
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT active.value::text, (draft.payload->'settings')::text,
                   (draft.payload->'excluded_candidate_keys')::text,
                   (draft.payload->'rules')::text,
                   EXISTS (
                       SELECT FROM jsonb_array_elements(draft.payload->'candidates') AS related(value)
                       WHERE related.value->>'type' = 'place'
                         AND related.value->'fields'->>'entity_type' = active.value->>'type'
                         AND related.value->'fields'->>'entity_source_id' = active.value->>'source_id'
                   ),
                   (SELECT jsonb_agg(issue.value)::text
                    FROM jsonb_array_elements(draft.payload->'source_problems') AS issue(value)
                    WHERE EXISTS (
                        SELECT FROM jsonb_array_elements(issue.value->'refs') AS source(ref)
                        JOIN jsonb_array_elements(active.value->'refs') AS target(ref)
                          ON source.ref->>'sheet' = target.ref->>'sheet'
                         AND source.ref->>'row' = target.ref->>'row'
                    ))
            FROM crm_importdraftrevision AS draft
            CROSS JOIN LATERAL (SELECT draft.payload->'candidates'->%s AS value) AS active
            WHERE draft.id = %s
            """,
            (ordinal, run.draft_id),
        )
        raw, settings_value, excluded, rule_data, has_place, source_problems = cursor.fetchone()
    if raw is None:
        raise ReviewError("REVIEW_ANALYSIS_REQUIRED")
    candidate = json.loads(raw)
    candidate["source_problems"] = json.loads(source_problems or "[]")
    return rules.effective_candidate(
        candidate, settings=json.loads(settings_value), excluded=json.loads(excluded or "[]"),
        rules=json.loads(rule_data), has_place=has_place,
    )


def _results(run, ordinal):
    by_kind = {
        row.task.kind: row
        for row in ImportAnalysisResult.objects.filter(
            task__run=run, task__kind__in=("MATCH", "REVIEW_PREP"), task__status="SUCCEEDED", ordinal=ordinal,
        ).select_related("task")
    }
    if set(by_kind) != {"MATCH", "REVIEW_PREP"}:
        raise ReviewError("REVIEW_ANALYSIS_REQUIRED")
    return by_kind["REVIEW_PREP"], by_kind["MATCH"]


def _latest(result):
    return result.review_revisions.order_by("-revision").first()


def _targets(match, state):
    targets = match.data["targets"]
    if not targets:
        return [], False
    changed = matching.changed_targets(
        [{"candidate_kind": match.candidate_kind, "data": match.data}],
        tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id,
    )
    return [target for target in targets if (match.candidate_kind, target["id"]) not in changed], bool(changed)


def _proposes_create(match):
    return (
        match.outcome in ("NO_MATCH", "CONFLICT")
        and not any(match.data[key] for key in ("targets", "targets_truncated", "source_duplicates", "source_duplicates_truncated"))
    )


def _dependencies(candidate, run, state):
    keys = review_basis.references(candidate)
    if not keys:
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT item.value->>'key', item.position - 1
            FROM crm_importdraftrevision AS draft
            CROSS JOIN LATERAL jsonb_array_elements(draft.payload->'candidates')
                WITH ORDINALITY AS item(value, position)
            WHERE draft.id = %s AND item.value->>'key' = ANY(%s)
            """,
            (run.draft_id, keys),
        )
        ordinals = dict(cursor.fetchall())
    results = list(ImportAnalysisResult.objects.filter(
        task__run=run, task__kind__in=("MATCH", "REVIEW_PREP"), task__status="SUCCEEDED",
        ordinal__in=ordinals.values(),
    ).select_related("task"))
    matches = {row.ordinal: row for row in results if row.task.kind == "MATCH"}
    basis = {row.ordinal: row for row in results if row.task.kind == "REVIEW_PREP"}
    latest = {row.candidate_id: row for row in ImportReviewRevision.objects.filter(
        candidate__in=basis.values(),
    ).order_by("candidate_id", "-revision").distinct("candidate_id")}
    changed = matching.changed_targets(
        [{"candidate_kind": row.candidate_kind, "data": row.data} for row in matches.values()],
        tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id,
    )
    return dependency_states(keys, ordinals, basis, matches, latest, changed)


def dependency_states(keys, ordinals, basis, matches, latest, changed):
    dependencies = []
    for key in dict.fromkeys(keys):
        ordinal = ordinals.get(key)
        result = basis.get(ordinal)
        identity_digest = None
        if result is None:
            problem = "INVALID_REFERENCE"
        else:
            decision = latest.get(result.pk)
            if result.outcome == "SKIPPED" or decision and decision.status == "SKIPPED":
                problem = "DEPENDENCY_EXCLUDED"
            else:
                identity = decision.decisions.get("identity", {}) if decision and decision.status != "UNRESOLVED" else {}
                resolved = identity.get("mode") == "CREATE" or (
                    identity.get("mode") == "EXISTING" and ordinal in matches
                    and (result.candidate_kind, identity["target_id"]) not in changed
                )
                if resolved:
                    identity_digest = jobs.digest(identity)
                problem = None if resolved else "DEPENDENCY_REQUIRED"
        dependencies.append({"key": key, "ordinal": ordinal, "problem": problem, "identity_digest": identity_digest})
    return dependencies


def _section(kind, code, field=None):
    if code in IDENTITY_PROBLEMS or field in ("name", "full_name", "org_number"):
        return "identity"
    if field == "website" or code in ADVISORY:
        return "sources"
    if field in ("category", "subcategory", "editorial_tags", "internal_tags"):
        return "classification"
    if code in CONTACT_PROBLEMS or code in ("PHONE_COUNTRY_REQUIRED", "INVALID_PHONE") and kind == "person":
        return "contacts" if kind == "person" else "relationships"
    if kind == "place" or code == "PLACE_REQUIRES_CHOICE":
        return "places"
    if kind == "link" or code in ("INVALID_REFERENCE", "DEPENDENCY_EXCLUDED", "DEPENDENCY_REQUIRED", "DEPENDENCY_CHANGED"):
        return "relationships"
    if field in schema.BOOLS:
        return "visibility"
    return "core"


def _problem(kind, code, *, field=None, dependency=None, refs=()):
    return {
        "id": f"{code}:{field or ''}:{dependency['key'] if dependency else ''}",
        "code": code,
        "section": _section(kind, code, field),
        "field": field,
        "refs": list(refs),
        "dependency": {key: dependency[key] for key in ("key", "ordinal")} if dependency else None,
        "severity": "ADVISORY" if code in ADVISORY else "BLOCKING" if code in review_basis.HARD_PROBLEMS or code == "DEPENDENCY_REQUIRED" else "REQUIRED",
    }


def _problems(candidate, result, match, targets, changed, decisions, dependencies):
    kind = candidate["type"]
    issues = set(result.data["problems"])
    used = decisions.get("fields", {})
    if candidate["conflicts"].keys() <= used.keys():
        issues.discard("CONFLICTING_SOURCE_VALUES")
    if kind == "place":
        fields = candidate["fields"]
        if fields.get("original_place_value") and not any(fields.get(key) for key in ("region", "municipality", "locality")):
            issues.add("PLACE_REQUIRES_CHOICE")
    if kind in schema.PROFILES:
        identity = decisions.get("identity", {})
        if identity.get("mode") == "EXISTING":
            if not any(target["id"] == identity["target_id"] and target["stamp"] == identity["stamp"] for target in targets):
                issues.add("STALE_MATCH_CONTEXT")
            else:
                issues.difference_update(IDENTITY_PROBLEMS)
                chosen = next(target for target in targets if target["id"] == identity["target_id"])
                if "ORGANIZATION_NUMBER_MISMATCH" in chosen.get("conflicts", ()) and used.get("org_number", {}).get("mode") != "KEEP":
                    issues.add("ORGANIZATION_NUMBER_MISMATCH")
        elif identity.get("mode") == "CREATE":
            issues.difference_update(IDENTITY_PROBLEMS)
        elif changed:
            issues.add("STALE_MATCH_CONTEXT")
        elif _proposes_create(match):
            issues.discard("IDENTITY_REQUIRES_CHOICE")
        else:
            issues.add("IDENTITY_REQUIRES_CHOICE")
    evidence = {}
    for item in candidate["problems"] + candidate.get("source_problems", []):
        refs = evidence.setdefault(item["code"], {}).setdefault(item.get("field"), [])
        refs.extend(ref for ref in item["refs"] if ref not in refs)
    inferred_fields = {
        "NAME_REQUIRES_REVIEW": "full_name" if kind == "person" else "name",
        "INVALID_ORGANIZATION_NUMBER": "org_number",
        "ORGANIZATION_NUMBER_MISMATCH": "org_number",
    }
    structured = []
    for code in sorted(issues - {"INVALID_REFERENCE", "DEPENDENCY_EXCLUDED"}):
        fields = evidence.get(code, {None: []})
        if code == "CONFLICTING_SOURCE_VALUES":
            fields = {field: fields.get(field, []) for field in sorted(candidate["conflicts"].keys() - used.keys())}
        for field, refs in fields.items():
            structured.append(_problem(kind, code, field=field or inferred_fields.get(code), refs=refs))
    structured.extend(_problem(kind, item["problem"], dependency=item) for item in dependencies if item["problem"])
    return sorted(structured, key=lambda item: SECTIONS.index(item["section"]))


def _candidate_state(candidate, result, match, targets, changed, latest, dependencies):
    decisions = latest.decisions if latest is not None else {}
    status = latest.status if latest is not None else ImportReviewRevision.Status.OPEN
    if result.outcome == "SKIPPED" or status == ImportReviewRevision.Status.SKIPPED:
        group, problems, status = "SKIPPED", [], ImportReviewRevision.Status.SKIPPED
    else:
        problems = _problems(candidate, result, match, targets, changed, decisions, dependencies)
        if status == ImportReviewRevision.Status.APPROVED:
            approved_dependencies = decisions.get("approval_dependencies", {})
            problems.extend(
                _problem(candidate["type"], "DEPENDENCY_CHANGED", dependency=item)
                for item in dependencies
                if not item["problem"] and approved_dependencies.get(item["key"]) != item["identity_digest"]
            )
        severities = {item["severity"] for item in problems}
        group = "BLOCKED" if "BLOCKING" in severities else "NEEDS_CHOICE" if "REQUIRED" in severities else "READY"
        if status == ImportReviewRevision.Status.APPROVED and group != "READY":
            status = "STALE"
    return {
        "ordinal": result.ordinal,
        "kind": result.candidate_kind,
        "group": group,
        "status": status,
        "revision": latest.revision if latest is not None else 0,
        "decisions": decisions,
        "problems": problems,
    }


def _detail(state, run, ordinal):
    result, match = _results(run, ordinal)
    candidate = _candidate(run, ordinal)
    targets, changed = _targets(match, state)
    latest = _latest(result)
    dependencies = _dependencies(candidate, run, state)
    review = _candidate_state(candidate, result, match, targets, changed, latest, dependencies)
    return {
        "analysis_id": run.pk,
        "analysis_revision": state.revision,
        "source_id": str(state.source_id),
        "candidate": candidate,
        "review": review,
        "proposed_identity": "CREATE" if _proposes_create(match) else None,
        "matches": [{key: target[key] for key in ("id", "stamp", "signals")} | {"conflicts": target.get("conflicts", [])} for target in targets],
    }


def detail(*, ordinal, **scope):
    with _current(**scope) as (state, run):
        return _detail(state, run, ordinal)


def _new_identity(state, reviewer, kind, agreement_id):
    capability = (
        sharing_access.Capability.CREATE_SHARED_ORGANIZATION if kind == "actor"
        else sharing_access.Capability.CREATE_SHARED_PERSON
    )
    decision = sharing_access.assess_access(
        user_id=reviewer, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id, capability=capability,
    )
    if not decision.allowed or decision.agreement_id != agreement_id:
        raise ReviewError("ACCESS_DENIED")
    return {"mode": "CREATE"}


def _identity(command, candidate, state, run, reviewer, targets):
    kind = candidate["type"]
    if kind not in schema.PROFILES or set(command) != {"type", "mode", "target_id", "target_stamp"}:
        raise ReviewError("INVALID_REVIEW_COMMAND")
    if command["mode"] == "CREATE" and command["target_id"] is None and command["target_stamp"] is None:
        return _new_identity(state, reviewer, kind, run.agreement_id)
    if command["mode"] != "EXISTING" or type(command["target_id"]) is not int or not isinstance(command["target_stamp"], str):
        raise ReviewError("INVALID_REVIEW_COMMAND")
    for target in targets:
        if target["id"] == command["target_id"] and target["stamp"] == command["target_stamp"]:
            return {"mode": "EXISTING", "target_id": target["id"], "stamp": target["stamp"]}
    raise ReviewError("STALE_REVISION")


def _field_decision(command, candidate):
    field = command.get("field")
    if not isinstance(field, str) or field not in FIELDS[candidate["type"]] or set(command) != {"type", "field", "mode", "index"}:
        raise ReviewError("INVALID_REVIEW_COMMAND")
    mode, index = command["mode"], command["index"]
    if mode == "KEEP" and index is None:
        return field, {"mode": "KEEP"}
    if mode == "IMPORT" and index is None and candidate["fields"].get(field, "") != "" and field not in candidate["conflicts"]:
        return field, {"mode": "IMPORT"}
    if mode == "SOURCE_OPTION" and type(index) is int and 0 <= index < len(candidate["conflicts"].get(field, [])):
        return field, {"mode": "SOURCE_OPTION", "index": index}
    raise ReviewError("INVALID_REVIEW_COMMAND")


def save(*, ordinal, expected_revision, operation_id, command, **scope):
    if type(expected_revision) is not int or expected_revision < 0 or not isinstance(command, dict):
        raise ReviewError("INVALID_REVIEW_COMMAND")
    op = jobs.operation(operation_id)
    request_digest = jobs.digest([scope["revision"], ordinal, expected_revision, command])
    with _current(**scope) as (state, run):
        result, match = _results(run, ordinal)
        prior = ImportReviewRevision.objects.filter(job_id=state.job_id, operation_id=op).first()
        if prior is not None:
            if prior.reviewer_id != scope["user_id"] or prior.candidate_id != result.pk or prior.request_digest != request_digest:
                raise ReviewError("OPERATION_CONTENT_CONFLICT")
            return {"operation_id": str(op), "committed_revision": prior.revision, **_detail(state, run, ordinal)}
        latest = _latest(result)
        if expected_revision != (latest.revision if latest is not None else 0):
            raise ReviewError("STALE_REVISION")
        if result.outcome == "SKIPPED":
            raise ReviewError("REVIEW_CANDIDATE_EXCLUDED")

        candidate = _candidate(run, ordinal)
        targets, changed = _targets(match, state)
        decisions = deepcopy(latest.decisions) if latest is not None else {}
        status = ImportReviewRevision.Status.OPEN
        kind = command.get("type")
        if kind == "IDENTITY":
            identity = _identity(command, candidate, state, run, scope["user_id"], targets)
            if decisions.get("identity") != identity and "fields" in decisions:
                decisions["fields"] = {
                    field: choice for field, choice in decisions["fields"].items() if choice["mode"] != "KEEP"
                }
            decisions["identity"] = identity
        elif kind == "FIELD":
            field, decision = _field_decision(command, candidate)
            decisions.setdefault("fields", {})[field] = decision
        elif kind == "UNRESOLVED" and set(command) == {"type"}:
            status = ImportReviewRevision.Status.UNRESOLVED
        elif kind == "SKIP" and set(command) == {"type", "reason"} and isinstance(command["reason"], str) and 0 < len(command["reason"].strip()) <= INPUT_LIMIT:
            status = ImportReviewRevision.Status.SKIPPED
            decisions["skip_reason"] = command["reason"].strip()
        elif kind == "APPROVE" and set(command) == {"type"}:
            if candidate["type"] in schema.PROFILES and "identity" not in decisions and _proposes_create(match):
                decisions["identity"] = _new_identity(state, scope["user_id"], candidate["type"], run.agreement_id)
            dependencies = _dependencies(candidate, run, state)
            problems = _problems(candidate, result, match, targets, changed, decisions, dependencies)
            if any(item["severity"] != "ADVISORY" for item in problems):
                raise ReviewBlocked(problems)
            if dependencies:
                decisions["approval_dependencies"] = {item["key"]: item["identity_digest"] for item in dependencies}
            status = ImportReviewRevision.Status.APPROVED
        else:
            raise ReviewError("INVALID_REVIEW_COMMAND")
        if status != ImportReviewRevision.Status.SKIPPED:
            decisions.pop("skip_reason", None)

        saved = ImportReviewRevision.objects.create(
            job_id=state.job_id, candidate=result, reviewer_id=scope["user_id"], agreement_id=run.agreement_id,
            revision=expected_revision + 1, operation_id=op, request_digest=request_digest, status=status, decisions=decisions,
        )
        return {"operation_id": str(op), "committed_revision": saved.revision, **_detail(state, run, ordinal)}


def read_back(*, ordinal, operation_id, **scope):
    op = jobs.operation(operation_id)
    with _current(**scope) as (state, run):
        candidate, _ = _results(run, ordinal)
        receipt = ImportReviewRevision.objects.filter(
            job_id=state.job_id, candidate=candidate, reviewer_id=scope["user_id"], operation_id=op,
        ).values_list("revision", flat=True).first()
        return {"committed": receipt is not None, "committed_revision": receipt, **_detail(state, run, ordinal)}
