"""Place decisions made on a profile. Frozen source candidates never change."""
from collections import defaultdict
import json
from uuid import uuid4

from django.db import connection
from django.db.models import Q

from crm.models import (ImportReviewRevision, OrganizationPlace, OrganizationTenantAssignment,
                        PersonPlace, PersonTenantAssignment, Place)
from crm.services import place_sources, places, sharing_access
from . import jobs, review_basis, review_choices, schema

DISPLAY = ("id", "name", "region", "municipality", "locality", "kind", "country_code", "revision", "status")


def permitted(ctx, agreement_id):
    try:
        places.enabled()
    except places.PlaceError:
        return False
    access = sharing_access.assess_access(**ctx, capability=sharing_access.Capability.READ_PLACES)
    return access.allowed and access.agreement_id == agreement_id


def bulk_choice(value, ctx, agreement_id):
    if not ctx or not permitted(ctx, agreement_id):
        raise jobs.DraftError("ACCESS_DENIED")
    if (not isinstance(value, dict) or set(value) != {"place_id", "place_revision"} or
            any(type(n) is not int or not 0 < n < 2**63 for n in value.values())):
        raise jobs.DraftError("INVALID_PLACE_CHOICE")
    place = Place.objects.filter(pk=value["place_id"], status="ACTIVE", revision=value["place_revision"]).values(*DISPLAY).first()
    if not place:
        raise jobs.DraftError("PLACE_CHANGED")
    return place


def proposal(candidate, decisions, match):
    """Missing at source does not imply missing from an existing CRM profile."""
    from . import review
    if "profile_place" in decisions or "missing_place" not in candidate:
        return decisions
    identity = decisions.get("identity")
    if identity == {"mode": "CREATE"} or not identity and review._proposes_create(match):
        item = candidate["missing_place"]
        return decisions | {"profile_place": {
            "mode": "SELECT", "origin": "RULE", "place_id": item["id"], "revision": item["revision"],
            "owner": jobs.digest({"mode": "CREATE"}),
        }}
    return decisions


def _owner_stamp(decisions):
    identity = decisions.get("identity")
    return jobs.digest(identity) if identity else None


def problem(choice, versions, decisions):
    if choice.get("mode") != "SELECT":
        return None
    if choice["revision"] != versions.get(choice["place_id"]):
        return "PLACE_CHANGED"
    if choice["owner"] != (_owner_stamp(decisions) or jobs.digest({"mode": "CREATE"})):
        return "PLACE_IDENTITY_CHANGED"
    return None


def _existing(candidate, decisions, state):
    target = decisions.get("identity", {}).get("target_id")
    if not target:
        return {}
    model, assignment, field = ((OrganizationPlace, OrganizationTenantAssignment, "organization_id")
                                if candidate["type"] == "actor" else (PersonPlace, PersonTenantAssignment, "person_id"))
    if not assignment.objects.filter(tenant_id=state.job.tenant_id, **{field: target}).exists():
        return {}
    return dict(model.objects.filter(sharing_domain_id=state.sharing_domain_id, **{field: target},
                                     role="BASE", active=True).values_list("place_id", "is_public"))


def _query(fields):
    value = next((fields.get(k) for k in ("locality", "original_place_value", "municipality", "region") if fields.get(k)), "")
    query = value.strip()[:100] if isinstance(value, str) else ""
    return query, place_sources.normalize(query), (fields.get("country_code") or "").upper()


def _matches(fields, name, row):
    names = {place_sources.normalize(v) for v in [row["name"], *row["aliases"]]}
    # Never propose a municipality in place of a settlement just because
    # their names coincide. A free-text type can still be resolved by hand.
    if fields.get("kind") and fields["kind"].strip().upper() != row["kind"]:
        return False
    return name in names and all(
        not fields.get(k) or place_sources.normalize(fields[k]) == place_sources.normalize(row[k])
        for k in ("region", "municipality")
    )


def _options(fields):
    query, name, country = _query(fields)
    if not name:
        return query, []
    rows = Place.objects.filter(status="ACTIVE").filter(Q(normalized_name=name) | Q(aliases__icontains=query))
    if country:
        rows = rows.filter(country_code=country)
    rows = list(rows.order_by("kind", "region", "municipality", "id").values(*DISPLAY, "aliases")[:41])
    # A truncated result can never establish an unambiguous choice.
    if len(rows) > 40:
        return query, []
    return query, [{k: row[k] for k in DISPLAY} for row in rows if _matches(fields, name, row)]


def single_options(candidates, ctx, agreement_id):
    """Find unambiguous places for the whole queue in one authorized read.

    Same preliminary filter and 41-row cutoff as _options. Ordering does not
    matter for the count since a truncated set never yields an offer.
    """
    requests = defaultdict(list)
    for ordinal, fields in candidates:
        key = _query(fields)
        if key[1]:
            requests[key].append((ordinal, fields))
    if not requests or not permitted(ctx, agreement_id):
        return set()
    keys = list(requests)
    params = [dict(i=i, query=q, name=n, country=c) for i, (q, n, c) in enumerate(keys)]
    rows = defaultdict(list)
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT req.i, p.name, p.region, p.municipality, p.kind, p.aliases::text
            FROM jsonb_to_recordset(%s::jsonb) AS req(i int, query text, name text, country text)
            JOIN LATERAL (
                SELECT name, region, municipality, kind, aliases FROM crm_place
                WHERE status='ACTIVE' AND (req.country='' OR country_code=req.country)
                  AND (normalized_name=req.name OR strpos(upper(aliases::text), upper(req.query)) > 0)
                LIMIT 41
            ) p ON true
        """, [json.dumps(params)])
        for i, name, region, municipality, kind, aliases in cursor:
            rows[i].append(dict(name=name, region=region, municipality=municipality, kind=kind, aliases=json.loads(aliases)))
    return {ordinal for i, values in rows.items() if len(values) <= 40
            for ordinal, fields in requests[keys[i]]
            if sum(_matches(fields, keys[i][1], row) for row in values) == 1}


def describe(candidate, dependencies, decisions, facts, state, run, user_id):
    if candidate["type"] not in schema.PROFILES:
        return {}
    rows = []
    ctx = dict(user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
    allowed = permitted(ctx, run.agreement_id)
    existing = _existing(candidate, decisions, state) if allowed else {}

    def selected(value, public):
        if not allowed or value.get("mode") != "SELECT":
            return {}
        record = Place.objects.filter(pk=value["place_id"], status="ACTIVE", revision=value["revision"]).values(*DISPLAY).first()
        if not record:
            return {}
        return dict(selected=record, is_public=existing.get(record["id"], public is True), existing=record["id"] in existing)

    for dep in dependencies:
        if dep.get("kind") != "place" or "fields" not in dep:
            continue
        fields = dep["fields"]
        query, options = _options(fields) if allowed and not dep["excluded"] else ("", [])
        rows.append({k: dep[k] for k in ("ordinal", "label", "revision", "status", "excluded", "problem")} | {
            "query": query, "options": options,
            "fields": {k: fields[k] for k in ("region", "municipality", "kind", "country_code") if k in fields},
        } | selected(dep["choice"], dep["is_public"]))
    optional = decisions.get("profile_place", {})
    return dict(related_places=rows, place_available=allowed, additional_place=(
        dict(origin=optional.get("origin"), problem=problem(optional, facts["places"], decisions)) |
        selected(optional, optional.get("is_public"))
        if optional.get("mode") == "SELECT" else None
    ))


def apply(command, candidate, decisions, state, run, match, user_id, operation_id):
    """Write the linked decision and its owner in the caller's locked transaction."""
    from . import review
    keys = {"type", "mode", "place_id", "place_revision", "place_ordinal", "expected_place_revision"}
    if not keys <= command.keys() <= keys | {"is_public"} or candidate["type"] not in schema.PROFILES:
        raise review_choices.invalid()
    row = command["place_ordinal"]
    revision = command["expected_place_revision"]
    switching = "is_public" in command
    if switching and (candidate["type"] != "actor" or type(command["is_public"]) is not bool or command["mode"] != "SELECT"):
        raise review_choices.invalid()
    if row is None:
        if revision is not None or review._place_context(candidate, run, None, decisions):
            raise review_choices.invalid()
        previous = proposal(candidate, decisions, match).get("profile_place", {})
    else:
        if type(row) is not int or type(revision) is not int:
            raise review_choices.invalid()
        source = review._candidate(run, row)
        if source["type"] != "place" or review_basis.references(source) != [candidate["key"]]:
            raise review_choices.invalid()
        result, place_match = review._results(run, row)
        if result.outcome == "SKIPPED":
            raise jobs.DraftError("REVIEW_CANDIDATE_EXCLUDED")
        latest = review._latest(result)
        if revision != (latest.revision if latest else 0):
            raise jobs.DraftError("STALE_REVISION")
        previous = latest.decisions.get("place", {}) if latest else {}
    value = review_choices.place({k: command[k] for k in ("type", "mode", "place_id", "place_revision")},
                                 source if row is not None else candidate, state, run, user_id)
    if value["mode"] == "SELECT":
        if "identity" not in decisions and review._proposes_create(match):
            decisions["identity"] = review._new_identity(state, user_id, candidate["type"], run.agreement_id)
        if "identity" not in decisions:
            raise review.ReviewBlocked([review._problem(candidate["type"], "IDENTITY_REQUIRES_CHOICE")])
        if switching:
            if (not all(previous.get(k) == v for k, v in value.items())
                    or row is None and previous.get("owner") != _owner_stamp(decisions)
                    or row is not None and (not latest or latest.status != "APPROVED" or
                        latest.decisions.get("approval_dependencies", {}).get(candidate["key"]) != _owner_stamp(decisions))
                    or value["place_id"] in _existing(candidate, decisions, state)):
                raise review_choices.invalid()
        if row is not None:
            for other in review._place_context(candidate, run, row, decisions):
                if other["ordinal"] != row and other.get("choice", {}).get("place_id") == value["place_id"]:
                    raise review.ReviewBlocked([review._problem(candidate["type"], "PLACE_DUPLICATE", dependency=other)])
    if row is None:
        if value["mode"] == "SELECT":
            value.update(origin="USER", owner=_owner_stamp(decisions))
            if switching:
                value["is_public"] = command["is_public"]
        decisions["profile_place"] = value
        return

    # KEEP suppresses imported flags. Only an explicit visibility action can opt in.
    fields = {"is_primary": {"mode": "KEEP"}, "is_public": {"mode": "KEEP"}}
    if switching:
        fields["is_primary"] = latest.decisions.get("fields", {}).get("is_primary", fields["is_primary"])
        fields["is_public"] = {"mode": "VALUE", "value": command["is_public"]}
    child = dict(place=value, fields=fields, via_profile=True)
    if value["mode"] == "SELECT":
        child["approval_dependencies"] = {candidate["key"]: _owner_stamp(decisions)}
        issues = review._problems(source, result, place_match, [], False, child, [],
                                  review.decision_facts(run, [("place", row, child)], tenant_id=state.job.tenant_id,
                                                        domain_id=state.sharing_domain_id))
        if any(x["severity"] != "ADVISORY" for x in issues):
            raise review.ReviewBlocked(issues)
    else:
        child["skip_reason"] = "Utelatt fra profilen"
    ImportReviewRevision.objects.create(
        job_id=state.job_id, candidate=result, reviewer_id=user_id, agreement_id=run.agreement_id,
        revision=revision + 1, operation_id=uuid4(), request_digest=jobs.digest([str(operation_id), command]),
        status="APPROVED" if value["mode"] == "SELECT" else "SKIPPED", decisions=child,
    )
