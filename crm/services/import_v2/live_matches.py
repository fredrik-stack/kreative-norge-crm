"""Read-only CRM supplement. Never change the analyzed basis or schedule any work."""
from copy import copy

from django.db import connection
from django.utils.crypto import constant_time_compare, salted_hmac

from crm.models import (ImportReviewRevision, OrganizationPerson, OrganizationTenantAssignment,
                        PersonTenantAssignment)
from crm.services import canonical_assignments
from . import jobs, matching, review_choices, schema


def comparison(frozen, fresh):
    """No token needed for an unchanged analysis, including historic CREATE decisions."""
    def keys(data):
        return sorted((r["id"], r["stamp"]) for r in data["targets"]), data["targets_truncated"]
    previous, current = keys(frozen), keys(fresh)
    return None if previous == current else jobs.digest(current)


def selected(match, latest):
    """A saved supplement must still pass changed_targets, just like a frozen target."""
    identity = latest.decisions.get("identity", {}) if latest else {}
    if identity.get("mode") != "EXISTING" or "supplement" not in identity:
        return match
    target = dict(identity["supplement"], id=identity["target_id"], stamp=identity["stamp"], supplemental=True)
    others = [item for item in match.data["targets"] if item["id"] != target["id"]]
    value = copy(match)
    value.data = match.data | {"targets": [target, *others]}
    return value


def _combine(match, fresh, latest):
    value = copy(match)
    known = {row["id"] for row in match.data["targets"]}
    extra = [dict(row, supplemental=True) for row in fresh["targets"] if row["id"] not in known]
    value.data = match.data | {
        "targets": match.data["targets"] + extra,
        "targets_truncated": match.data["targets_truncated"] or fresh["targets_truncated"],
        "comparison": comparison(match.data, fresh),
    }
    return selected(value, latest)


def effective(candidate, decisions):
    """Compare authorized corrections, without editing the analysis or its source."""
    if candidate["type"] not in schema.PROFILES or not decisions:
        return candidate
    keys = ("full_name",) if candidate["type"] == "person" else ("name", "org_number", "website")
    fields = dict(candidate["fields"])
    for key in keys:
        if key in decisions.get("fields", {}):
            value = review_choices.effective_value(candidate, decisions, key)
            if isinstance(value, str) and value.strip():
                fields[key] = value
    return review_choices.match_candidate(candidate | {"fields": fields}, decisions)


def batch(candidates, matches, planned, latest, *, tenant_id, domain_id):
    projected = [effective(c, saved.decisions) if (saved := latest.get(planned[i].pk)) else c
                 for i, c in enumerate(candidates)]
    records = matching.compare(projected, tenant_id=tenant_id, domain_id=domain_id)
    return {i: _combine(match, records[i]["data"], latest.get(planned[i].pk))
            if match.candidate_kind in schema.PROFILES else match for i, match in matches.items()}


def _related(run, candidate):
    """Only the active profile's location and actor references, not other contacts."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT row.value::text FROM crm_importdraftrevision draft
              CROSS JOIN LATERAL jsonb_array_elements(draft.payload->'candidates') row(value)
             WHERE draft.id = %s AND NOT COALESCE(draft.payload->'excluded_candidate_keys' ? (row.value->>'key'), false)
               AND ((row.value->>'type' = 'place' AND row.value->'fields'->>'entity_type' = %s
                     AND row.value->'fields'->>'entity_source_id' = %s)
                 OR (%s = 'person' AND row.value->>'type' = 'link'
                     AND row.value->'fields'->>'person_source_id' = %s))
        """, (run.draft_id, candidate["type"], candidate["source_id"], candidate["type"], candidate["source_id"]))
        import json
        return [json.loads(row[0]) for row in cursor.fetchall()]


def _related_people(run, tenant_id, domain_id, related, people):
    """Only active relations to explicitly selected, still-current actors in this office."""
    keys = ["actor:" + row["fields"]["actor_source_id"] for row in related
            if row["type"] == "link" and not row["problems"] and row["fields"].get("actor_source_id")]
    if not keys or not people:
        return set()
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT position - 1 FROM crm_importdraftrevision draft
            CROSS JOIN LATERAL jsonb_array_elements(draft.payload->'candidates') WITH ORDINALITY AS src(value, position)
            WHERE draft.id = %s AND src.value->>'key' = ANY(%s)
        """, (run.draft_id, keys))
        ordinals = [row[0] for row in cursor.fetchall()]
    latest = ImportReviewRevision.objects.filter(candidate__task__run=run, candidate__ordinal__in=ordinals).order_by(
        "candidate_id", "-revision").distinct("candidate_id")
    actors = {(d.decisions["identity"]["target_id"], d.decisions["identity"]["stamp"]) for d in latest
              if d.status not in ("SKIPPED", "UNRESOLVED") and d.decisions.get("identity", {}).get("mode") == "EXISTING"}
    if not actors:
        return set()
    from crm.services.organization_archive import visible_assignments
    own_actors = visible_assignments().filter(tenant_id=tenant_id).values("organization_id")
    own_people = PersonTenantAssignment.objects.filter(tenant_id=tenant_id).values("person_id")
    edges = OrganizationPerson.objects.filter(
        sharing_domain_id=domain_id, status="ACTIVE", organization__sharing_domain_id=domain_id,
        organization_id__in=own_actors, person__sharing_domain_id=domain_id, person_id__in=own_people,
    ).filter(organization_id__in=[pk for pk, _ in actors], person_id__in=people)
    return {pk for pk, actor, stamp in edges.values_list("person_id", "organization_id", "organization__canonical_write_stamp")
            if (actor, str(stamp)) in actors}


def current(state, run, ordinal, candidate, match, latest):
    if candidate["type"] not in schema.PROFILES or match.outcome == "SOURCE_EXCLUDED":
        return match
    related = _related(run, candidate)
    tenant, domain = state.job.tenant_id, state.sharing_domain_id
    candidate = effective(candidate, latest.decisions if latest else {})
    fresh = matching.compare([candidate, *[r for r in related if r["type"] == "place"]],
                             tenant_id=tenant, domain_id=domain)[0]["data"]
    value = _combine(match, fresh, latest)
    if candidate["type"] == "person":
        ids = [r["id"] for r in value.data["targets"]]
        value.related_people = _related_people(run, tenant, domain, related, ids)
    return value


def changed(matches, **ctx):
    return matching.changed_targets([dict(candidate_kind=m.candidate_kind, ordinal=i, data=m.data)
                                     for i, m in matches.items()], per_ordinal=True, **ctx)


def summary(match, targets, changed, identity):
    if match.candidate_kind not in schema.PROFILES:
        return {}
    if identity.get("mode") == "EXISTING":
        confirmed = any(r["id"] == identity["target_id"] and r["stamp"] == identity["stamp"] for r in targets)
        status = "CONFIRMED" if confirmed else "STALE"
    elif identity.get("mode") == "CREATE" and identity.get("comparison") != match.data.get("comparison"):
        status = "STALE"
    elif changed and not identity or not targets and match.data.get("targets_truncated"):
        status = "STALE"
    elif targets:
        status = "MULTIPLE" if len(targets) > 1 or match.data["targets_truncated"] else "POSSIBLE"
    else:
        status = "NONE"
    return {"match_status": status, "match_count": len(targets), "matches_truncated": match.data["targets_truncated"]}


def _rows(state, kind):
    return canonical_assignments._match_rows(entity_type="organization" if kind == "actor" else "person",
                                            tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)


def _assigned(state, kind, ids):
    model, field = ((OrganizationTenantAssignment, "organization_id") if kind == "actor"
                    else (PersonTenantAssignment, "person_id"))
    return dict(model.objects.filter(tenant_id=state.job.tenant_id, **{field+"__in": ids}).values_list(field, "pk"))


def _proof(run, ordinal, user_id, revision, row, assignment):
    # Scope a search result to this row and revision without retaining the search string.
    basis = jobs.digest([run.pk, ordinal, user_id, revision, row.pk, str(row.canonical_write_stamp), assignment])
    return "crm:" + salted_hmac("crm.import-v2.search-choice", basis, algorithm="sha256").hexdigest()


def _conflicts(candidate, row):
    if candidate["type"] != "actor":
        return []
    given = matching.organization_number(candidate["fields"].get("org_number"))
    actual = matching.organization_number(row.org_number)
    return ["ORGANIZATION_NUMBER_MISMATCH"] if given and actual and given != actual else []


def search(*, ordinal, expected_revision, query, **scope):
    from . import review
    if (not isinstance(query, str) or not 2 <= len(query.strip()) <= 255 or "\x00" in query
            or type(expected_revision) is not int):
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    with review._current(**scope) as (state, run):
        candidate = review._candidate(run, ordinal)
        result, _ = review._results(run, ordinal)
        kind = candidate["type"]
        if kind not in schema.PROFILES or result.outcome == "SKIPPED":
            raise review.ReviewError("INVALID_REVIEW_COMMAND")
        latest = review._latest(result)
        if expected_revision != (latest.revision if latest else 0):
            raise review.ReviewError("STALE_REVISION")
        field = "name" if kind == "actor" else "full_name"
        rows = list(_rows(state, kind).filter(**{field+"__icontains": query.strip()})[:51])
        assigned = _assigned(state, kind, [row.pk for row in rows])
        results = []
        for row in rows[:50]:
            name = getattr(row, field)
            results.append(dict(id=row.pk, label=name, assigned=row.pk in assigned,
                                stamp=_proof(run, ordinal, scope["user_id"], expected_revision, row, assigned.get(row.pk)),
                                signals=["CRM_SEARCH"], conflicts=_conflicts(candidate, row),
                                profile={field: name, **({"org_number": row.org_number} if kind == "actor" else {})}))
        return {"matches": results, "truncated": len(rows) > 50}


def choose(state, run, candidate, ordinal, user_id, revision, pk, proof):
    from . import review
    kind = candidate["type"]
    if not 0 < pk < 2**63:
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    row = _rows(state, kind).filter(pk=pk).first()
    assignment = _assigned(state, kind, [pk]).get(pk)
    if not row or not constant_time_compare(_proof(run, ordinal, user_id, revision, row, assignment), proof):
        raise review.ReviewError("STALE_REVISION")
    return dict(mode="EXISTING", target_id=pk, stamp=str(row.canonical_write_stamp),
                supplement=dict(signals=["CRM_SEARCH"], conflicts=_conflicts(candidate, row)))
