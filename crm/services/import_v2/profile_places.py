"""Place decisions made on a profile. Frozen source candidates never change."""
from collections import Counter, defaultdict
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


def place_key(choice):
    if choice.get("mode") == "CATALOG":
        return choice["source_key"]
    return choice.get("place_id")


def valid(choice, versions):
    if choice.get("mode") == "CATALOG":
        return versions.get(choice["source_key"]) == choice["source_digest"]
    return choice.get("mode") == "SELECT" and versions.get(choice["place_id"]) == choice["revision"]


def catalog_versions(keys):
    """An active replacement requires a fresh choice. Never quietly upgrade a draft."""
    sources = [row for key in set(keys) if (row := place_sources.draft_source(key))]
    if not sources:
        return {}
    occupied = set()
    for country, kind, name, aliases, namespace, code in Place.objects.filter(
        status="ACTIVE", country_code__in={r["country_code"] for r in sources},
        kind__in={r["kind"] for r in sources},
    ).values_list("country_code", "kind", "normalized_name", "aliases", "sources__namespace", "sources__external_id"):
        occupied.add((namespace, code))
        occupied.update((country, kind, place_sources.normalize(n)) for n in [name, *aliases])
    return {
        r["key"]: r["source_digest"] for r in sources
        if (r["namespace"], r["external_id"]) not in occupied and not any(
            (r["country_code"], r["kind"], place_sources.normalize(n)) in occupied
            for n in place_sources.source_names(r["key"]))
    }


def problem(choice, versions, decisions):
    if choice.get("mode") not in ("SELECT", "CATALOG"):
        return None
    if not valid(choice, versions):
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


def _kind(fields):
    kind = (fields.get("kind") or "").strip().upper()
    if fields.get("locality"):
        return kind if kind in ("CITY", "LOCALITY") else "LOCALITY"
    if not kind and fields.get("municipality") and not fields.get("original_place_value"):
        return "MUNICIPALITY"
    return kind


def _matches(fields, name, row):
    names = {place_sources.normalize(v) for v in [row["name"], *row["aliases"]]}
    # Never propose a municipality in place of a settlement just because
    # their names coincide. A free-text type can still be resolved by hand.
    if _kind(fields) and _kind(fields) != row["kind"]:
        return False
    return name in names and all(
        not fields.get(k) or place_sources.normalize(fields[k]) == place_sources.normalize(row[k])
        for k in ("region", "municipality")
    )


def _options(fields, rows, catalog):
    _, name, country = _query(fields)
    if not name or len(rows) > 40:
        return [], []
    places = [row for row in rows if _matches(fields, name, row)]
    drafts = []
    if catalog:
        for record in place_sources.exact_records(name):
            if country and record["country_code"] != country:
                continue
            source = place_sources.draft_source(place_sources.record_key(record))
            if source and any(r["kind"] == source["kind"] and r["country_code"] == source["country_code"] for r in places):
                continue
            if source and _matches(fields, name, dict(source, aliases=record["aliases"])):
                drafts.append(source)
    return places, drafts


def can_offer(fields):
    # A free text label, even beside a single municipality, is not a type.
    return bool(fields.get("kind") and fields["kind"].strip().upper() == _kind(fields)
                and fields.get("country_code"))


def singular(offers, selected):
    """Do not offer the same place twice on the same profile."""
    counts = Counter(offers.values())
    counts.update(selected)
    return {ordinal for ordinal, key in offers.items() if counts[key] == 1}


def single_options(candidates, ctx, agreement_id, *, catalog=False):
    """Count and card use identical matching. Never issue one query per source row."""
    requests = defaultdict(list)
    for ordinal, fields in candidates:
        key = _query(fields)
        if key[1]:
            requests[key].append((ordinal, fields))
    if not requests or not permitted(ctx, agreement_id):
        return {}
    keys = list(requests)
    params = [dict(i=i, query=q, name=n, country=c) for i, (q, n, c) in enumerate(keys)]
    rows = defaultdict(list)
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT req.i, p.id, p.name, p.region, p.municipality, p.kind, p.country_code, p.aliases::text
            FROM jsonb_to_recordset(%s::jsonb) AS req(i int, query text, name text, country text)
            JOIN LATERAL (
                SELECT id, name, region, municipality, kind, country_code, aliases FROM crm_place
                WHERE status='ACTIVE' AND (req.country='' OR country_code=req.country)
                  AND (normalized_name=req.name OR strpos(upper(aliases::text), upper(req.query)) > 0)
                LIMIT 41
            ) p ON true
        """, [json.dumps(params)])
        for i, pk, name, region, municipality, kind, country, aliases in cursor:
            rows[i].append(dict(id=pk, name=name, region=region, municipality=municipality, kind=kind,
                                country_code=country, aliases=json.loads(aliases)))
    offers, proposed = {}, {}
    for i, key in enumerate(keys):
        for ordinal, fields in requests[key]:
            if not can_offer(fields):
                continue
            active, drafts = _options(fields, rows[i], catalog)
            if len(active) + len(drafts) == 1:
                if active:
                    offers[ordinal] = active[0]["id"]
                else:
                    proposed[ordinal] = drafts[0]["key"]
    versions = catalog_versions(proposed.values())
    return offers | {i: key for i, key in proposed.items() if key in versions}


def describe(candidate, dependencies, decisions, facts, state, run, user_id, *, trial):
    if candidate["type"] not in schema.PROFILES:
        return {}
    rows = []
    ctx = dict(user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
    allowed = permitted(ctx, run.agreement_id)
    existing = _existing(candidate, decisions, state) if allowed else {}

    def selected(value, public):
        if allowed and trial and value.get("mode") == "CATALOG":
            source = place_sources.draft_source(value["source_key"])
            if source and source["source_digest"] == value["source_digest"]:
                return dict(catalog=source)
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
        query, name, country = _query(fields)
        options, drafts = [], []
        if allowed and not dep["excluded"] and name:
            records = Place.objects.filter(status="ACTIVE").filter(Q(normalized_name=name) | Q(aliases__icontains=query))
            if country:
                records = records.filter(country_code=country)
            records = list(records.order_by("kind", "region", "municipality", "id").values(*DISPLAY, "aliases")[:41])
            active, drafts = _options(fields, records, trial)
            options = [{k: row[k] for k in DISPLAY} for row in active]
            current = catalog_versions(d["key"] for d in drafts)
            drafts = [d for d in drafts if d["key"] in current]
        rows.append({k: dep[k] for k in ("ordinal", "label", "revision", "status", "excluded", "problem")} | {
            "query": query, "options": options, "catalog_options": drafts, "typed": can_offer(fields),
            "fields": {k: fields[k] for k in ("region", "municipality", "kind", "country_code") if k in fields},
        } | selected(dep["choice"], dep["is_public"]))
    optional = decisions.get("profile_place", {})
    return dict(related_places=rows, place_available=allowed, additional_place=(
        dict(origin=optional.get("origin"), problem=problem(optional, facts["places"], decisions)) |
        selected(optional, optional.get("is_public"))
        if optional.get("mode") in ("SELECT", "CATALOG") else None
    ))


def apply(command, candidate, decisions, state, run, match, user_id, operation_id):
    """Write the linked decision and its owner in the caller's locked transaction."""
    from . import review
    catalog = command.get("mode") == "CATALOG"
    keys = {"type", "mode", "place_ordinal", "expected_place_revision"}
    keys |= {"source_key", "source_digest"} if catalog else {"place_id", "place_revision"}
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
    if catalog:
        from . import completion_plan
        key = command["source_key"]
        ctx = dict(user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
        if not permitted(ctx, run.agreement_id) or not completion_plan.model_trial(state.job_id):
            raise jobs.DraftError("ACCESS_DENIED")
        if not isinstance(key, str) or len(key) > 250:
            raise review_choices.invalid()
        record = place_sources.draft_source(key)
        if not record or record["source_digest"] != command["source_digest"] or key not in catalog_versions([key]):
            raise jobs.DraftError("PLACE_CHANGED")
        if row is not None and _kind(source["fields"]) and _kind(source["fields"]) != record["kind"]:
            raise review_choices.invalid()
        value = dict(mode="CATALOG", source_key=key, source_digest=record["source_digest"],
                     kind=record["kind"], name=record["name"], country_code=record["country_code"])
    else:
        value = review_choices.place({k: command[k] for k in ("type", "mode", "place_id", "place_revision")},
                                     source if row is not None else candidate, state, run, user_id)
    if value["mode"] in ("SELECT", "CATALOG"):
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
                if other["ordinal"] != row and place_key(other.get("choice", {})) == place_key(value):
                    raise review.ReviewBlocked([review._problem(candidate["type"], "PLACE_DUPLICATE", dependency=other)])
    if row is None:
        if value["mode"] in ("SELECT", "CATALOG"):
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
    if value["mode"] in ("SELECT", "CATALOG"):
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
        status="APPROVED" if value["mode"] in ("SELECT", "CATALOG") else "SKIPPED", decisions=child,
    )
