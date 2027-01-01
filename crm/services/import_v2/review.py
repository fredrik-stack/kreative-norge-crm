"""Authorized review decisions for the current immutable analysis candidate."""

from contextlib import contextmanager
from copy import deepcopy
import json

from django.conf import settings
from django.db import connection

from crm.models import (ImportAnalysisResult, ImportAnalysisRun, ImportAnalysisTask, ImportOfficialLookup, ImportReviewRevision,
                        Organization, OrganizationTenantAssignment, Person, PersonContact, PersonTenantAssignment)
from crm.services import sharing_access
from . import live_matches, profile_places, review_links
from . import analysis, enrichment, jobs, matching, review_basis, review_choices, rules, schema, storage
from crm.services.phone_normalization import PhoneNormalizationStatus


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
    return _candidate_and_tag_rules(run, ordinal)[0]


def _candidate_and_tag_rules(run, ordinal):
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
    active_rules = json.loads(rule_data)
    return rules.effective_candidate(
        candidate, settings=json.loads(settings_value), excluded=json.loads(excluded or "[]"),
        rules=active_rules, has_place=has_place,
    ), rules.tag_rules(active_rules, only_key=candidate["key"])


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


def _dependencies(candidate, run, state, *, with_link_context=False):
    keys = review_basis.references(candidate)
    if not keys:
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT item.value->>'key', item.position - 1,
                   COALESCE(item.value->'fields'->>'name', item.value->'fields'->>'full_name', item.value->>'source_id')
            FROM crm_importdraftrevision AS draft
            CROSS JOIN LATERAL jsonb_array_elements(draft.payload->'candidates')
                WITH ORDINALITY AS item(value, position)
            WHERE draft.id = %s AND item.value->>'key' = ANY(%s)
            """,
            (run.draft_id, keys),
        )
        candidates = {key: (ordinal, label) for key, ordinal, label in cursor.fetchall()}
    ordinals = {key: ordinal for key, (ordinal, _) in candidates.items()}
    results = list(ImportAnalysisResult.objects.filter(
        task__run=run, task__kind__in=("MATCH", "REVIEW_PREP"), task__status="SUCCEEDED",
        ordinal__in=ordinals.values(),
    ).select_related("task"))
    matches = {row.ordinal: row for row in results if row.task.kind == "MATCH"}
    basis = {row.ordinal: row for row in results if row.task.kind == "REVIEW_PREP"}
    latest = {row.candidate_id: row for row in ImportReviewRevision.objects.filter(
        candidate__in=basis.values(),
    ).order_by("candidate_id", "-revision").distinct("candidate_id")}
    people = {key: _candidate(run, ordinal) for key, ordinal in ordinals.items()
              if candidate["type"] == "link" and key.startswith("person:")}
    for key, index in ordinals.items():
        if index in matches and index in basis:
            saved = latest.get(basis[index].pk)
            if not saved or saved.decisions.get("identity", {}).get("mode") != "EXISTING":
                matches[index] = live_matches.current(state, run, index, people.get(key) or _candidate(run, index),
                                                      matches[index], saved)
            else:
                matches[index] = live_matches.selected(matches[index], saved)
    changed = live_matches.changed(matches, tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id)
    deps = [item | {"label": candidates.get(item["key"], (None, None))[1]}
            for item in dependency_states(keys, ordinals, basis, matches, latest, changed, people)]
    if with_link_context and candidate["type"] == "link":
        for dep in deps:
            ordinal = dep["ordinal"]
            if ordinal in basis and ordinal in matches:
                saved = latest.get(basis[ordinal].pk)
                dep["_link_context"] = (people.get(dep["key"]) or _candidate(run, ordinal),
                                        saved.decisions if saved else {}, _proposes_create(matches[ordinal]))
    return deps


def dependency_states(keys, ordinals, basis, matches, latest, changed, people):
    dependencies = []
    for key in dict.fromkeys(keys):
        ordinal = ordinals.get(key)
        result = basis.get(ordinal)
        identity_digest = None
        target_id = None
        channel_choices = {}
        if result is None:
            problem = "INVALID_REFERENCE"
        else:
            decision = latest.get(result.pk)
            if key in people and result.candidate_kind == "person":
                channel_choices = review_choices.channel_choices(people[key], decision.decisions if decision else {})
            if result.outcome == "SKIPPED" or decision and decision.status == "SKIPPED":
                problem = "DEPENDENCY_EXCLUDED"
            else:
                identity = decision.decisions.get("identity", {}) if decision else {}
                resolved = ordinal in matches and (
                    identity.get("mode") == "CREATE" and identity.get("comparison") == matches[ordinal].data.get("comparison")
                    or identity.get("mode") == "EXISTING" and (ordinal, identity["target_id"]) not in changed
                    and any(item["id"] == identity["target_id"] and item["stamp"] == identity["stamp"]
                            for item in matches[ordinal].data["targets"]))
                if resolved:
                    identity_digest = jobs.digest(identity)
                    target_id = identity.get("target_id")
                problem = None if resolved else "DEPENDENCY_REQUIRED"
        dependencies.append({"key": key, "ordinal": ordinal, "problem": problem, "identity_digest": identity_digest,
                             "channel_choices": channel_choices, "target_id": target_id})
    return dependencies


def place_relations_for_candidate(candidate, place_rows, latest, versions, *, current_ordinal=None, owner_decisions=None):
    """Use only place candidates attached to the same source-local profile."""
    selected_primary = []
    seen = set()
    associated = []
    for result, place in place_rows:
        saved = latest.get(result.pk)
        label = place["fields"].get("original_place_value") or place["fields"].get("locality") or place["fields"].get("municipality") or place["fields"].get("region") or "Sted mangler"
        decisions = saved.decisions if saved else {}
        value = decisions.get("place", {})
        item = {"key": place["key"], "ordinal": result.ordinal, "label": label, "kind": "place",
                "problem": None, "identity_digest": None, "fields": place["fields"],
                "revision": saved.revision if saved else 0, "excluded": result.outcome == "SKIPPED",
                "status": saved.status if saved else "OPEN", "choice": value,
                "is_public": review_choices.effective_value(place, decisions, "is_public")}
        if result.outcome == "SKIPPED" or saved and saved.status == "SKIPPED":
            associated.append(item | {"identity_digest": jobs.digest({"mode": "OMIT"}), "choice": {}, "status": "SKIPPED"})
            continue
        if value.get("mode") == "OMIT":
            associated.append(item | {"identity_digest": jobs.digest(value)})
            continue
        if value.get("mode") not in ("SELECT", "CATALOG") or decisions.get("via_profile") and item["status"] != "APPROVED":
            associated.append(item | {"problem": "PLACE_REQUIRES_CHOICE"})
            continue
        if not profile_places.valid(value, versions):
            associated.append(item | {"problem": "PLACE_CHANGED"})
            continue
        if profile_places.place_key(value) in seen:
            associated.append(item | {"problem": "PLACE_DUPLICATE"})
            continue
        seen.add(profile_places.place_key(value))
        if (candidate["type"] in schema.PROFILES and saved and saved.status == "APPROVED"
                and decisions.get("approval_dependencies", {}).get(candidate["key"])
                != jobs.digest((owner_decisions or {}).get("identity"))):
            associated.append(item | {"problem": "PLACE_IDENTITY_CHANGED"})
            continue
        flags = {key: review_choices.effective_value(place, decisions, key) for key in ("is_primary", "is_public")}
        associated.append(item | {"identity_digest": jobs.digest([value, flags])})
        if flags["is_primary"] is True:
            selected_primary.append({k: item[k] for k in ("key", "ordinal", "kind")} | {"problem": "PLACE_PRIMARY_CONFLICT"})
    if candidate["type"] == "place":
        return [item for item in selected_primary if item["ordinal"] == current_ordinal] if len(selected_primary) > 1 else []
    return associated + (selected_primary if len(selected_primary) > 1 else [])


def _place_context(candidate, run, ordinal, owner_decisions=None):
    if candidate["type"] in schema.PROFILES:
        kind, key = candidate["type"], candidate["source_id"]
    elif candidate["type"] == "place":
        kind, key = (candidate["fields"].get(field) for field in ("entity_type", "entity_source_id"))
    else:
        return []
    if kind not in schema.PROFILES or not isinstance(key, str):
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT item.position - 1, item.value::text
            FROM crm_importdraftrevision AS draft
            CROSS JOIN LATERAL jsonb_array_elements(draft.payload->'candidates')
                WITH ORDINALITY AS item(value, position)
            WHERE draft.id = %s AND item.value->>'type' = 'place'
              AND item.value->'fields'->>'entity_type' = %s
              AND item.value->'fields'->>'entity_source_id' = %s
            """,
            (run.draft_id, kind, key),
        )
        places_by_ordinal = {index: json.loads(value) for index, value in cursor.fetchall()}
    results = list(ImportAnalysisResult.objects.filter(
        task__run=run, task__kind="REVIEW_PREP", ordinal__in=places_by_ordinal.keys(),
    ).order_by("ordinal"))
    latest = {row.candidate_id: row for row in ImportReviewRevision.objects.filter(
        candidate__in=results,
    ).order_by("candidate_id", "-revision").distinct("candidate_id")}
    return place_relations_for_candidate(
        candidate, ((result, places_by_ordinal[result.ordinal]) for result in results), latest,
        review_choices.current_places(row.decisions for row in latest.values()), current_ordinal=ordinal, owner_decisions=owner_decisions,
    )

def _section(kind, code, field=None):
    if kind=="actor" and field in ("name","website") and code not in IDENTITY_PROBLEMS:
        return "core"
    if code in IDENTITY_PROBLEMS or code in ("SAME_SOURCE_NAME", "POSSIBLE_SOURCE_DUPLICATE", "SHARED_SOURCE_CHANNEL") or field in ("name", "full_name", "org_number"):
        return "identity"
    if field in review_choices.SOCIAL_FIELDS or kind == "person" and field == "website" or code in ADVISORY:
        return "sources"
    if field in ("category", "subcategory", "editorial_tags", "internal_tags", "tenant_note"):
        return "classification"
    if kind == "person" and (field == "contact_primary" or code == "CONTACT_PRIMARY_CONFLICT"):
        return "contacts"
    if field in schema.BOOLS or field == "publish_phone":
        return "visibility"
    if code in CONTACT_PROBLEMS or code in ("PHONE_COUNTRY_REQUIRED", "INVALID_PHONE", "CONTACT_CONTEXT_CHANGED",
                                            "INVALID_CONTACT_VALUE", "CONTACT_PRIMARY_CONFLICT") and kind == "person":
        return "contacts" if kind == "person" else "relationships"
    if code == "INVALID_CATEGORY":
        return "classification"
    if kind == "place" or code.startswith("PLACE_"):
        return "places"
    if kind == "link" or code in ("INVALID_REFERENCE", "DEPENDENCY_EXCLUDED", "DEPENDENCY_REQUIRED", "DEPENDENCY_CHANGED"):
        return "relationships"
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


def link_pair(dependencies):
    targets = {value["key"].split(":", 1)[0]: value.get("target_id") for value in dependencies}
    if targets.get("actor") is not None and targets.get("person") is not None:
        return targets["actor"], targets["person"]
    return None


def decision_facts(run, records, *, tenant_id, domain_id, pairs=()):
    records = list(records)
    official = {
        field["official_id"]
        for _, _, decisions in records for field in decisions.get("fields", {}).values() if "official_id" in field
    }
    selected_sources = {
        field["source_id"]: ordinal
        for _, ordinal, decisions in records for field in decisions.get("fields", {}).values() if "source_id" in field
    }
    source_ids = set()
    if selected_sources:
        stale = analysis._stale_website_ordinals(
            run, tenant_id=tenant_id, domain_id=domain_id, ordinals=list(set(selected_sources.values())),
        )
        source_ids = set(ImportAnalysisResult.objects.filter(
            pk__in=selected_sources, task__run=run, task__kind="PROVIDER", task__status="SUCCEEDED", outcome="FOUND",
        ).exclude(ordinal__in=stale, task__operation__gte=3).values_list("pk", flat=True))
    return {
        "places": review_choices.current_places(decisions for _, _, decisions in records),
        "profiles": review_choices.current_profiles(((kind, decisions) for kind, _, decisions in records),
                                                    tenant_id=tenant_id, domain_id=domain_id),
        "contacts": review_choices.current_contacts(records, tenant_id=tenant_id, domain_id=domain_id),
        "links": review_choices.current_links(pairs, tenant_id=tenant_id, domain_id=domain_id),
        "sources": source_ids,
        "official": ImportOfficialLookup.objects.filter(run=run, outcome="FOUND").in_bulk(official) if official else {},
    }


def _crm_context(kind, decisions, dependencies, facts):
    if kind == "link":
        return facts["links"].get(link_pair(dependencies), (None, {}))
    target = decisions.get("identity", {}).get("target_id")
    return target, facts["profiles"].get((kind, target), {})


def _public_channels(candidate, decisions, dependencies):
    if candidate["type"] != "link":
        return {}
    person = next((value for value in dependencies if value["key"].startswith("person:")), {})
    choices = person.get("channel_choices", {})
    planned = decisions.get("channels", {})
    return {
        row["contact_source_id"]: choices.get(row["contact_source_id"], ("UNAVAILABLE", ""))
        for row in candidate["contact_choices"]
        if planned.get(row["contact_source_id"], row.get("publish_contact")) is True
    }


def _namesakes_only(match):
    # Only a complete, nonempty set of name-only source matches qualifies.
    others = match.data.get("source_duplicates")
    return (match.data.get("source_duplicates_truncated") is False and bool(others)
            and all(row.get("signals") in (["NAME"], ["NAME_VARIANT"]) for row in others))


def _problems(candidate, result, match, targets, changed, decisions, dependencies, facts):
    kind = candidate["type"]
    issues = set(result.data["problems"])
    if kind in schema.PROFILES:
        issue = profile_places.problem(decisions.get("profile_place", {}), facts["places"], decisions)
        if issue:
            issues.add(issue)
    used = decisions.get("fields", {})
    target_id, profile = _crm_context(kind, decisions, dependencies, facts)
    ignored = {"role"} if kind == "link" else set()
    if kind == "link" and profile and "status" not in used:
        ignored.add("status")
    if candidate["conflicts"].keys() - ignored <= used.keys():
        issues.discard("CONFLICTING_SOURCE_VALUES")
    resolved_contacts = {item["source_id"] for item in decisions.get("contacts", {}).values()}
    if all(contact["contact_source_id"] in resolved_contacts for contact in candidate["contacts"] if contact.get("conflicts")):
        issues.discard("CONTACT_VALUE_CONFLICT")
    resolved_channels = decisions.get("channels", {})
    if all(choice["contact_source_id"] in resolved_channels for choice in candidate["contact_choices"] if choice.get("conflicts")):
        issues.discard("CONFLICTING_CONTACT_PUBLICATION")
    if kind == "place":
        place = decisions.get("place", {})
        if place.get("mode") == "OMIT" or profile_places.valid(place, facts["places"]):
            issues.discard("PLACE_REQUIRES_CHOICE")
        else:
            issues.add("PLACE_REQUIRES_CHOICE")
        if (candidate["fields"].get("entity_type") == "person" and place.get("mode") != "OMIT"
                and review_choices.effective_value(candidate, decisions, "is_public") is True):
            issues.add("PERSON_PLACE_PUBLIC_REQUIRES_RELATION")
    issues.difference_update(("PHONE_COUNTRY_REQUIRED", "INVALID_PHONE"))
    phone_issues = review_choices.phone_problems(candidate, decisions)
    if kind == "link":
        # Blank means preserve, or an explicit ACTIVE proposal on a new edge.
        # Historical roles are readable but no longer an import task.
        issues.discard("LINK_FIELD_REQUIRED_ROLE")
        status = profile.get("status") if "status" in ignored else review_choices.effective_value(candidate, decisions, "status")
        if status not in (None, "ACTIVE", "INACTIVE"):
            issues.add("LINK_FIELD_REQUIRED_STATUS")
    if kind in schema.PROFILES:
        category = review_choices.effective_value(candidate, decisions, "category")
        subcategory = review_choices.effective_value(candidate, decisions, "subcategory")
        if (used.get("category", {}).get("mode") == "KEEP"
                or not category and "category" not in used and used.get("subcategory", {}).get("model_source")):
            category = profile.get("category")
        slug = rules.category_slug(category)
        subcategories = subcategory if isinstance(subcategory, list) else [subcategory] if subcategory else []
        invalid_parent = category and not slug and used.get("category", {}).get("mode") != "KEEP"
        if invalid_parent or subcategories and not all(item in schema.SUBCATEGORIES.get(slug, ()) for item in subcategories):
            issues.add("INVALID_CATEGORY")
    boolean_errors = {p.get("field") for p in candidate.get("source_problems", []) if p["code"] == "INVALID_BOOLEAN"}
    if boolean_errors and all(used.get(field, {}).get("mode") in ("KEEP", "VALUE") for field in boolean_errors):
        issues.discard("INVALID_BOOLEAN")
    if used.get("org_number", {}).get("mode") in ("KEEP", "VALUE"):
        issues.discard("INVALID_ORGANIZATION_NUMBER")
    for field, item in used.items():
        if item["mode"] in ("VALUE", "SOURCE_OPTION") and field in ("name", "full_name"):
            issues.discard("NAME_REQUIRES_REVIEW")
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
            if identity.get("comparison") != match.data.get("comparison"):
                issues.add("STALE_MATCH_CONTEXT")
        elif changed:
            issues.add("STALE_MATCH_CONTEXT")
        elif _proposes_create(match):
            issues.discard("IDENTITY_REQUIRES_CHOICE")
        else:
            issues.add("IDENTITY_REQUIRES_CHOICE")
        # A single shared phone or email can belong to different people. Require an
        # explicit identity on both rows. Retain stronger and incomplete conflicts.
        if (kind == "person" and "POSSIBLE_SOURCE_DUPLICATE" in issues
                and match.data.get("source_duplicates_truncated") is False and match.data.get("source_duplicates")
                and all(other.get("signals") in (["EMAIL"], ["PHONE"]) for other in match.data["source_duplicates"])):
            issues.discard("POSSIBLE_SOURCE_DUPLICATE")
            if identity.get("mode") not in ("CREATE", "EXISTING"):
                issues.discard("IDENTITY_REQUIRES_CHOICE")
                issues.add("SHARED_SOURCE_CHANNEL")
        if "POSSIBLE_SOURCE_DUPLICATE" in issues and _namesakes_only(match):
            issues.discard("POSSIBLE_SOURCE_DUPLICATE")
            if identity.get("mode") not in ("CREATE", "EXISTING"):
                issues.discard("IDENTITY_REQUIRES_CHOICE")
                issues.add("SAME_SOURCE_NAME")
    evidence = {}
    for item in candidate["problems"] + candidate.get("source_problems", []):
        refs = evidence.setdefault(item["code"], {}).setdefault(item.get("field"), [])
        refs.extend(ref for ref in item["refs"] if ref not in refs)
    inferred_fields = {
        "NAME_REQUIRES_REVIEW": "full_name" if kind == "person" else "name",
        "INVALID_ORGANIZATION_NUMBER": "org_number",
        "ORGANIZATION_NUMBER_MISMATCH": "org_number",
        "INVALID_CATEGORY": "category",
        "LINK_FIELD_REQUIRED_ROLE": "role",
        "LINK_FIELD_REQUIRED_STATUS": "status",
        "PERSON_PLACE_PUBLIC_REQUIRES_RELATION": "is_public",
    }
    structured = []
    for code in sorted(issues - {"INVALID_REFERENCE", "DEPENDENCY_EXCLUDED"}):
        fields = evidence.get(code, {None: []})
        if code == "CONFLICTING_SOURCE_VALUES":
            fields = {field: fields.get(field, []) for field in sorted(candidate["conflicts"].keys() - used.keys() - ignored)}
        for field, refs in fields.items():
            structured.append(_problem(kind, code, field=field or inferred_fields.get(code), refs=refs))
    structured.extend(_problem(kind, "INVALID_FIELD_VALUE", field=field, refs=candidate["refs"])
                      for field in review_choices.invalid_effective_values(candidate, decisions) if field not in ignored)
    for contact in review_choices.invalid_source_contacts(candidate, resolved_contacts):
        identifier = contact["contact_source_id"]
        item = _problem(kind, "INVALID_CONTACT_VALUE", field="contact_value", refs=contact.get("refs", ()))
        item["id"] += ":" + identifier
        item["contact_source_id"] = identifier
        structured.append(item)
    for contacts in review_choices.ambiguous_primary_contacts(candidate, decisions):
        item = _problem(kind, "CONTACT_PRIMARY_CONFLICT", field="contact_primary",
                        refs=[ref for contact in contacts for ref in contact["refs"]])
        item["contact_source_id"] = contacts[0]["contact_source_id"]
        item["id"] += ":" + item["contact_source_id"]
        structured.append(item)
    for identifier, status in phone_issues:
        code = "PHONE_COUNTRY_REQUIRED" if status == PhoneNormalizationStatus.NEEDS_REGION else "INVALID_PHONE"
        item = _problem(kind, code, field="phone_country" if code == "PHONE_COUNTRY_REQUIRED" else "phone")
        if identifier:
            item["id"] += ":" + identifier
            item["contact_source_id"] = identifier
        structured.append(item)
    for field, raw_existing in profile.items():
        if field in ignored:
            continue
        imported = review_choices.comparison_value(field, candidate["fields"].get(field))
        existing = review_choices.comparison_value(field, raw_existing)
        choice = used.get(field, {})
        stamp = choice.get("crm_stamp")
        if stamp and stamp != review_choices.profile_stamp(target_id, {field: raw_existing}):
            structured.append(_problem(kind, "CRM_FIELD_CONTEXT_CHANGED", field=field))
        elif (field in review_choices.TAG_FIELDS and existing and choice.get("mode") != "KEEP"
              and (choice or field in candidate.get("tag_rule_fields", ()))
              and not review_choices.comparison_value(field, review_choices.effective_value(candidate, decisions, field))
              and not (choice.get("confirm_clear") is True and stamp)):
            structured.append(_problem(kind, "TAG_CLEAR_REQUIRES_CONFIRMATION", field=field))
        elif choice and not stamp and choice["mode"] != "KEEP":
            selected = review_choices.comparison_value(field, review_choices.effective_value(candidate, decisions, field))
            if selected != existing:
                structured.append(_problem(kind, "CRM_FIELD_CONTEXT_CHANGED", field=field))
        elif (not choice and imported not in ("", None, set()) and existing not in ("", None, set()) and imported != existing
              and not (field == "org_number" and "ORGANIZATION_NUMBER_MISMATCH" in issues)):
            structured.append(_problem(kind, "CRM_FIELD_CONFLICT", field=field))
    for field, choice in used.items():
        if field not in profile and "crm_stamp" in choice:
            structured.append(_problem(kind, "CRM_FIELD_CONTEXT_CHANGED", field=field))
        elif (target_id is not None and field in review_choices.TAG_FIELDS
              and field not in profile and choice["mode"] != "KEEP"):
            # Attaching a profile from another office gives no prior tag basis to replace.
            structured.append(_problem(kind, "CRM_FIELD_CONFLICT", field=field))
    structured.extend(
        _problem(kind, "REVIEW_SOURCE_STALE", field=field) for field, choice in used.items()
        if "source_id" in choice and choice["source_id"] not in facts["sources"]
    )
    for field, choice in used.items():
        if "model_id" in choice:
            from . import model_trial
            if not model_trial.current_choice(candidate, decisions, profile, choice):
                structured.append(_problem(kind, "REVIEW_SOURCE_STALE", field=field))
        if "official_id" in choice:
            from . import official_site
            if not official_site.current_choice(facts["official"].get(choice["official_id"]), result.ordinal,
                                                candidate, decisions, profile, field, choice.get("value")):
                structured.append(_problem(kind, "REVIEW_SOURCE_STALE", field=field))
    person_id = decisions.get("identity", {}).get("target_id")
    for key, choice in decisions.get("contacts", {}).items():
        if choice["contact_id"] is not None and facts["contacts"].get(choice["contact_id"]) != (person_id, choice.get("existing_stamp")):
            item = _problem(kind, "CONTACT_CONTEXT_CHANGED")
            item["id"] += ":" + str(choice["contact_id"])
            item["contact_choice_key"] = key
            structured.append(item)
    channels = _public_channels(candidate, decisions, dependencies)
    for source_id, (mode, _) in channels.items():
        if mode not in ("SOURCE", "USE"):
            item = _problem(kind, "CONTACT_CHANNEL_UNAVAILABLE", field="publish_contact")
            item["id"] += ":" + source_id
            item["contact_source_id"] = source_id
            structured.append(item)
    structured.extend(_problem(kind, item["problem"], dependency=item) for item in dependencies if item["problem"])
    if facts.get("link_problem") and not any(item["code"] == facts["link_problem"] for item in structured):
        structured.append(_problem(kind, facts["link_problem"], field="publish_contact"))
    return sorted(structured, key=lambda item: SECTIONS.index(item["section"]))


def _candidate_state(candidate, result, match, targets, changed, latest, dependencies, facts):
    decisions = profile_places.proposal(candidate, latest.decisions if latest else {}, match)
    status = latest.status if latest is not None else ImportReviewRevision.Status.OPEN
    skipped_owner = candidate["type"] == "place" and any(item["problem"] == "DEPENDENCY_EXCLUDED" for item in dependencies)
    if result.outcome == "SKIPPED" or status == ImportReviewRevision.Status.SKIPPED or skipped_owner:
        group, problems, status = "SKIPPED", [], ImportReviewRevision.Status.SKIPPED
    else:
        problems = _problems(candidate, result, match, targets, changed, decisions, dependencies, facts)
        if status == ImportReviewRevision.Status.APPROVED:
            approved_dependencies = decisions.get("approval_dependencies", {})
            problems.extend(
                _problem(candidate["type"], "DEPENDENCY_CHANGED", dependency=item)
                for item in dependencies
                if not item["problem"] and approved_dependencies.get(item["key"]) != item["identity_digest"]
            )
            channels = _public_channels(candidate, decisions, dependencies)
            if channels and jobs.digest(channels) != decisions.get("approval_channels"):
                problems.append(_problem(candidate["type"], "CONTACT_CHANNEL_CHANGED", field="publish_contact"))
            target_id, profile = _crm_context(candidate["type"], decisions, dependencies, facts)
            if target_id is not None:
                changed_fields = {
                    field: value for field, value in profile.items()
                    if field in candidate["fields"] or field in decisions.get("fields", {})
                }
                if review_choices.profile_stamp(target_id, changed_fields) != decisions.get("approval_profile"):
                    problems.append(_problem(candidate["type"], "CRM_PROFILE_CONTEXT_CHANGED"))
            elif "approval_profile" in decisions and candidate["type"] == "link":
                problems.append(_problem(candidate["type"], "CRM_PROFILE_CONTEXT_CHANGED"))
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


def _visible_profile(kind, profile_id, state, user_id):
    model, assignment, _, target, fields = review_choices.PROFILE_MODELS[kind]
    entity = "organization" if kind == "actor" else "person"
    label = model.objects.filter(pk=profile_id, sharing_domain_id=state.sharing_domain_id).values_list(fields[0], flat=True).first()
    if label is None:
        return None, None
    assigned = assignment.objects.filter(tenant_id=state.job.tenant_id, **{target: profile_id}).values_list("pk", flat=True).first()
    if assigned is None:
        return label, None
    decision = sharing_access.assess_access(
        user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id,
        capability=sharing_access.Capability.READ_PRIVATE_OVERLAY, entity_type=entity,
        entity_id=profile_id, assignment_id=assigned,
    )
    if not decision.allowed:
        return label, None
    record = review_choices.current_profiles([(kind, {"identity": {"mode": "EXISTING", "target_id": profile_id}})],
                                             tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id)
    return label, record.get((kind, profile_id))


def _known_contacts(candidate, decisions, state, user_id):
    if candidate["type"] != "person" or decisions.get("identity", {}).get("mode") != "EXISTING":
        return []
    person_id = decisions["identity"]["target_id"]
    _, allowed = _visible_profile("person", person_id, state, user_id)
    if allowed is None:
        return []
    rows = PersonContact.objects.filter(person_id=person_id, tenant_id=state.job.tenant_id).order_by("type", "id").values(*review_choices.CONTACT_FIELDS)
    return [{key: row[key] for key in ("id", "type", "value", "is_primary", "normalization_region")}
            | {"stamp": review_choices.contact_stamp(row)} for row in rows]


def _source_offers(run, state, ordinal):
    if analysis._stale_website_ordinals(run, tenant_id=state.job.tenant_id,
                                        domain_id=state.sharing_domain_id, ordinals=[ordinal]):
        return []
    offers = []
    for row in ImportAnalysisResult.objects.filter(task__run=run, task__kind="PROVIDER", task__operation__lte=7,
                                                   task__status="SUCCEEDED", ordinal=ordinal).select_related("task").order_by("task__operation"):
        provider = row.data.get("provider")
        if row.outcome != "FOUND":
            # Failed or empty responses may describe status, never provide selectable fields or URLs.
            outcome = "DELETED" if provider == "BRREG" and row.data.get("deleted") else row.outcome
            offers.append({"id": row.pk, "provider": provider, "outcome": outcome, "url": "", "fields": {}})
            continue
        source = row.data.get("source", {})
        values = row.data.get("values", {})
        proposal = {}
        extra = {}
        if provider == "BRREG":
            registry = row.data.get("registry", {})
            proposal = {field: values[key] for field, key in (
                ("name", "official_name"), ("org_number", "organization_number"),
            ) if values.get(key)}
            if website := registry.get("website", values.get("official_website")):
                proposal["website"] = website
            extra["unit_type"] = registry.get("unit_type") or ("enhet" if row.task.operation == 1 else "underenhet")
            if registry.get("municipality"):
                extra["municipality"] = registry["municipality"]
            if category := enrichment.supported_category(values):
                proposal["category"] = category
                extra["industry"] = values["industry"]["label"]
        elif provider in ("OFFICIAL", "MODEL"):
            description = values.get("description") or row.data.get("model_proposal", {}).get("description")
            if description:
                proposal = {"description": description}
            links, music = enrichment.supported_links(values)
            proposal.update(links)
            if music:
                extra["music"] = music
        offers.append({"id": row.pk, "provider": provider, "url": source.get("url", ""), "fields": proposal, **extra})
    return offers


def _recoverable_fields(state, run, candidate, user_id):
    """Carry only unchanged, source-bound fields from an earlier analysis."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT review.id, task.run_id, result.ordinal,
                   draft.payload->'mapping' IS DISTINCT FROM current_draft.payload->'mapping'
            FROM crm_importreviewrevision review
            JOIN crm_importanalysisresult result ON result.id = review.candidate_id
            JOIN crm_importanalysistask task ON task.id = result.task_id
            JOIN crm_importanalysisrun old ON old.id = task.run_id
            JOIN crm_importdraftrevision draft ON draft.id = old.draft_id
            JOIN crm_importdraftrevision current_draft ON current_draft.id = %s
            WHERE review.job_id = %s AND review.reviewer_id = %s AND review.agreement_id = %s
              AND draft.source_id = %s AND task.run_id <> %s
              AND draft.payload->'candidates'->result.ordinal->>'key' = %s
            ORDER BY review.id DESC LIMIT 1
            """,
            (run.draft_id, state.job_id, user_id, run.agreement_id, state.source_id, run.pk, candidate["key"]),
        )
        previous = cursor.fetchone()
    if previous is None:
        return None
    review_id, old_run_id, old_ordinal, remapped = previous
    # A relation can still have the same ID when another sheet changed its endpoints.
    if remapped and candidate["type"] not in ("actor", "person"):
        return None
    earlier = ImportReviewRevision.objects.get(pk=review_id)
    eligible = {
        field: choice for field, choice in earlier.decisions.get("fields", {}).items()
        if choice["mode"] != "KEEP" and not {"source_id", "official_id", "model_id", "crm_stamp"} & choice.keys()
    }
    if not eligible:
        return None
    old = _candidate(ImportAnalysisRun.objects.get(pk=old_run_id), old_ordinal)
    # A row key may now point to an entirely different column after remapping.
    # Never offer earlier fields on changed identity, contact or relation evidence.
    if (old.get("refs") != candidate.get("refs") or old.get("contacts") != candidate.get("contacts")
            or any(old["fields"].get(key) != candidate["fields"].get(key)
                   for key in ("name", "full_name", "org_number", "actor_source_id", "person_source_id",
                               "entity_source_id", "entity_type"))):
        return None
    fields = {
        field: choice for field, choice in eligible.items()
        if (not remapped or field != "is_published")
        and old["fields"].get(field) == candidate["fields"].get(field)
        and old["conflicts"].get(field) == candidate["conflicts"].get(field)
    }
    return (review_id, fields) if fields else None


def _detail(state, run, ordinal, user_id):
    from . import completion_plan
    from . import official_site, registry_search, site_search, research_clearance
    result, match = _results(run, ordinal)
    candidate, tag_rules = _candidate_and_tag_rules(run, ordinal)
    latest = _latest(result)
    match = live_matches.current(state, run, ordinal, candidate, match, latest)
    targets, changed = _targets(match, state)
    dependencies = _dependencies(candidate, run, state, with_link_context=True)
    decisions = profile_places.proposal(candidate, latest.decisions if latest else {}, match)
    dependencies += _place_context(candidate, run, ordinal, decisions)
    pair = link_pair(dependencies) if candidate["type"] == "link" else None
    facts = decision_facts(run, [(candidate["type"], ordinal, decisions)], tenant_id=state.job.tenant_id,
                           domain_id=state.sharing_domain_id, pairs=(pair,))
    target_id, current = _crm_context(candidate["type"], decisions, dependencies, facts)
    field_stamps = {field: review_choices.profile_stamp(target_id, {field: value})
                    for field, value in current.items()}
    visible_matches = []
    related = getattr(match, "related_people", set())
    for target in targets:
        label, profile = _visible_profile(candidate["type"], target["id"], state, user_id)
        signals = set(target["signals"])
        if target["id"] in related:
            signals.add("ACTOR_RELATION")
        visible_matches.append({key: target[key] for key in ("id", "stamp")} | {
            "label": label, "profile": profile, "assigned": profile is not None,
            "signals": sorted(signals), "conflicts": target.get("conflicts", []),
        })
    if related:
        visible_matches.sort(key=lambda item: item["id"] not in related)
    recoverable = _recoverable_fields(state, run, candidate, user_id) if latest is None else None
    visible = next((m["profile"] for m in visible_matches if m["id"] == target_id), None)
    candidate = rules.review_tags(candidate, tag_rules, visible or {})
    preview = review_links.link_detail(state, candidate, decisions, dependencies, user_id, (target_id, current) if current else None)
    if preview:
        facts["link_problem"] = preview["problem"]
    review = _candidate_state(candidate, result, match, targets, changed, latest, dependencies, facts)
    trial = completion_plan.model_trial(state.job_id)
    return {
        "job_id": state.job_id,
        "model_trial": trial,
        "analysis_id": run.pk,
        "analysis_revision": state.revision,
        "source_id": str(state.source_id),
        "candidate": candidate,
        "label": " · ".join(item["label"] for item in dependencies if item.get("label")) if candidate["type"] == "link" else "",
        "review": review,
        "crm_field_stamps": field_stamps,
        "crm_link": current if candidate["type"] == "link" else None,
        "link_preview": preview,
        "proposed_identity": "CREATE" if _proposes_create(match) else None,
        **live_matches.summary(match, targets, changed, decisions.get("identity", {})),
        "matches": visible_matches,
        "existing_contacts": _known_contacts(candidate, decisions, state, user_id),
        "external_restricted": (candidate["type"] == "actor"
                                and candidate["fields"].get("enrichment") in ("EXTENDED", "TARGETED")
                                and not research_clearance.network(run, ordinal)),
        "enrichment_status": enrichment.review_status(run, ordinal, candidate) if candidate["type"] == "actor" else None,
        "official_site": official_site.option(state, run, ordinal, candidate, user_id) if candidate["type"] == "actor" else None,
        "site_search": site_search.option(run, ordinal, candidate, user_id),
        "brreg_search": registry_search.option(run, ordinal, candidate, user_id),
        "sources": _source_offers(run, state, ordinal) if candidate["type"] == "actor" else [],
        "related_places": [],
        **profile_places.describe(candidate, dependencies, decisions, facts, state, run, user_id,
                                  trial=trial, assigned=visible is not None),
        "can_reuse_fields": sorted(recoverable[1]) if recoverable else [],
    }


def _shown(state, run, ordinal, user_id, card):
    if card:
        from . import review_cards
        return review_cards.detail(state, run, ordinal, user_id)
    return _detail(state, run, ordinal, user_id)


def detail(*, ordinal, card=False, **scope):
    with _current(**scope) as (state, run):
        return _shown(state, run, ordinal, scope["user_id"], card)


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


def _identity(command, candidate, state, run, reviewer, targets, match, revision):
    kind = candidate["type"]
    if kind not in schema.PROFILES or set(command) != {"type", "mode", "target_id", "target_stamp"}:
        raise ReviewError("INVALID_REVIEW_COMMAND")
    if command["mode"] == "CREATE" and command["target_id"] is None and command["target_stamp"] is None:
        decision = _new_identity(state, reviewer, kind, run.agreement_id)
        if match.data.get("comparison"):
            decision["comparison"] = match.data["comparison"]
        return decision
    if command["mode"] != "EXISTING" or type(command["target_id"]) is not int or not isinstance(command["target_stamp"], str):
        raise ReviewError("INVALID_REVIEW_COMMAND")
    if command["target_stamp"].startswith("crm:"):
        return live_matches.choose(state, run, candidate, match.ordinal, reviewer, revision,
                                   command["target_id"], command["target_stamp"])
    for target in targets:
        if target["id"] == command["target_id"] and target["stamp"] == command["target_stamp"]:
            identity = {"mode": "EXISTING", "target_id": target["id"], "stamp": target["stamp"]}
            if target.get("supplemental"):
                identity["supplement"] = {k: target[k] for k in ("signals", "conflicts", "context_stamp") if k in target}
            return identity
    raise ReviewError("STALE_REVISION")


def _field_decision(command, candidate):
    field = command.get("field")
    if candidate["type"] == "link" and field == "role":
        raise ReviewError("INVALID_REVIEW_COMMAND")
    if ("confirm_clear" in command and isinstance(field, str) and field in review_choices.TAG_FIELDS
            and field in review_choices.EDITABLE[candidate["type"]] and command["confirm_clear"] is True
            and command.get("mode") == "VALUE" and command.get("value") == []
            and set(command) == {"type", "field", "mode", "value", "confirm_clear"}):
        return field, {"mode": "VALUE", "value": [], "confirm_clear": True}
    if command.get("mode") == "VALUE" and isinstance(field, str) and field in review_choices.EDITABLE[candidate["type"]] and set(command) == {"type", "field", "mode", "value"}:
        return field, {"mode": "VALUE", "value": review_choices.validated_value(field, command["value"], kind=candidate["type"])}
    if (not isinstance(field, str) or field not in FIELDS[candidate["type"]] | review_choices.EDITABLE[candidate["type"]]
            or set(command) != {"type", "field", "mode", "index"}):
        raise ReviewError("INVALID_REVIEW_COMMAND")
    mode, index = command["mode"], command["index"]
    if mode == "KEEP" and index is None:
        return field, {"mode": "KEEP"}
    if mode == "IMPORT" and index is None and candidate["fields"].get(field, "") != "" and field not in candidate["conflicts"]:
        return field, {"mode": "IMPORT"}
    if mode == "SOURCE_OPTION" and type(index) is int and 0 <= index < len(candidate["conflicts"].get(field, [])):
        return field, {"mode": "SOURCE_OPTION", "index": index}
    raise ReviewError("INVALID_REVIEW_COMMAND")


def _bind_field(state, run, candidate, decisions, field, choice, expected_stamp):
    identity = decisions.get("identity", {})
    target_id = identity.get("target_id")
    if candidate["type"] == "link":
        dependencies = _dependencies(candidate, run, state)
        pair = link_pair(dependencies)
        choice = choice | {"link_owner": review_links.owner(dependencies)}
        target_id, profile = review_choices.current_links(
            (pair,), tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id,
        ).get(pair, (None, {}))
    elif target_id is not None:
        profile = review_choices.current_profiles(
            [(candidate["type"], decisions)], tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id,
        ).get((candidate["type"], target_id), {})
    else:
        profile = {}
    if choice.get("confirm_clear") and not profile.get(field):
        raise ReviewError("INVALID_REVIEW_COMMAND")
    if field in profile:
        current = review_choices.profile_stamp(target_id, {field: profile[field]})
        if expected_stamp != current:
            raise ReviewError("STALE_REVISION")
        return choice | {"crm_stamp": current}
    if expected_stamp is not None:
        raise ReviewError("STALE_REVISION")
    return choice


def save(*, ordinal, expected_revision, operation_id, command, card=False, **scope):
    if type(expected_revision) is not int or expected_revision < 0 or not isinstance(command, dict):
        raise ReviewError("INVALID_REVIEW_COMMAND")
    op = jobs.operation(operation_id)
    request_digest = jobs.digest([scope["revision"], ordinal, expected_revision, command])
    with _current(**scope) as (state, run):
        result, _ = _results(run, ordinal)
        saved = ImportReviewRevision.objects.filter(job_id=state.job_id, operation_id=op).first()
        if saved:
            if saved.reviewer_id != scope["user_id"] or saved.candidate_id != result.pk or saved.request_digest != request_digest:
                raise ReviewError("OPERATION_CONTENT_CONFLICT")
        elif command.get("type") == "CARD":
            from . import review_cards
            saved = review_cards.apply(state, run, ordinal, scope, command, expected_revision, op, request_digest)
            card = True
        else:
            saved = _write(state, run, ordinal, scope, command, expected_revision, op, request_digest)
        return {"operation_id": str(op), "committed_revision": saved.revision,
                **_shown(state, run, ordinal, scope["user_id"], card)}


def _write(state, run, ordinal, scope, command, expected_revision, op, request_digest, *, research=None):
    """One revision under _current. The entire card shares this lock and transaction."""
    result, match = _results(run, ordinal)
    latest = _latest(result)
    if expected_revision != (latest.revision if latest is not None else 0):
        raise ReviewError("STALE_REVISION")
    if result.outcome == "SKIPPED":
        raise ReviewError("REVIEW_CANDIDATE_EXCLUDED")

    candidate, tag_rules = _candidate_and_tag_rules(run, ordinal)
    match = live_matches.current(state, run, ordinal, candidate, match, latest)
    targets, changed = _targets(match, state)
    decisions = deepcopy(latest.decisions) if latest is not None else {}
    status = ImportReviewRevision.Status.OPEN
    kind = command.get("type")
    if kind == "IDENTITY":
        identity = _identity(command, candidate, state, run, scope["user_id"], targets, match, expected_revision)
        if decisions.get("identity") != identity:
            if "fields" in decisions:
                decisions["fields"] = {
                    field: choice for field, choice in decisions["fields"].items()
                    if choice["mode"] != "KEEP" and "crm_stamp" not in choice
                    and (not {"official_id", "model_id"} & choice.keys() or identity["mode"] == "CREATE" and "identity" not in decisions)
                }
            if "contacts" in decisions:
                decisions["contacts"] = {
                    key: item for key, item in decisions["contacts"].items() if item["contact_id"] is None
                }
        decisions["identity"] = identity
    elif kind == "FIELD":
        field, decision = _field_decision({key: value for key, value in command.items() if key not in {"expected_stamp", "research_edit"}}, candidate)
        previous = decisions.get("fields", {}).get(field, {})
        if "research_edit" in command:
            if candidate["type"] != "actor" or decision["mode"] != "VALUE":
                raise ReviewError("INVALID_REVIEW_COMMAND")
            from . import research_package
            decision.update(research_package.edited(state, run, ordinal, scope["user_id"], field, command["research_edit"]))
        elif decision["mode"] == "VALUE" and previous.get("model_source") and previous.get("model_urls"):
            decision.update(model_source=previous["model_source"], model_urls=previous["model_urls"], model_edited=True)
        if candidate["type"] == "place" and decisions.get("place", {}).get("mode") == "CATALOG":
            raise ReviewError("INVALID_REVIEW_COMMAND")
        if candidate["type"] == "place" and field == "is_public" and candidate["fields"].get("entity_type") != "actor":
            if decision["mode"] != "KEEP" and not (decision["mode"] == "VALUE" and decision["value"] is False):
                raise ReviewError("INVALID_REVIEW_COMMAND")
        decisions.setdefault("fields", {})[field] = _bind_field(state, run, candidate, decisions, field, decision, command.get("expected_stamp"))
    elif (kind == "RESEARCH_ALTERNATIVE" and candidate["type"] == "actor"
          and set(command) == {"type", "stamp", "field"} and isinstance(command["field"], str)):
        from . import research_package
        research_package.alternative(state, run, ordinal, scope["user_id"], candidate, decisions, command)
    elif (kind == "MODEL_SOURCE" and {"type", "source_id", "field"} <= command.keys() <= {"type", "source_id", "field", "expected_stamp"}
          and candidate["type"] == "actor" and type(command["source_id"]) is int):
        from . import model_trial
        decision = model_trial.select(state, run, ordinal, scope["user_id"], expected_revision, command, candidate, decisions)
        decisions.setdefault("fields", {})[command["field"]] = decision
    elif (kind == "OFFICIAL_SOURCE" and {"type", "source_id", "field"} <= command.keys() <= {"type", "source_id", "field", "expected_stamp"}
          and candidate["type"] == "actor" and type(command["source_id"]) is int):
        from . import official_site
        option = official_site.option(state, run, ordinal, candidate, scope["user_id"])
        field = command["field"]
        source = next((offer for offer in (option or {}).get("sources", []) if offer["id"] == command["source_id"]), None)
        if not source or not isinstance(field, str) or field not in source["fields"]:
            raise ReviewError("STALE_REVISION")
        value = review_choices.validated_value(field, source["fields"][field])
        decisions.setdefault("fields", {})[field] = _bind_field(
            state, run, candidate, decisions, field, {"mode": "VALUE", "value": value, "official_id": source["id"]}, command.get("expected_stamp"),
        )
    elif (kind == "SOURCE" and {"type", "source_id", "field"} <= command.keys() <= {"type", "source_id", "field", "expected_stamp"}
          and candidate["type"] == "actor"):
        source = next((offer for offer in _source_offers(run, state, ordinal) if offer["id"] == command["source_id"]), None)
        field = command["field"]
        if not isinstance(field, str) or source is None or field not in source["fields"]:
            raise ReviewError("STALE_REVISION")
        value = review_choices.validated_value(field, source["fields"][field])
        decisions.setdefault("fields", {})[field] = _bind_field(
            state, run, candidate, decisions, field, {"mode": "VALUE", "value": value, "source_id": source["id"]}, command.get("expected_stamp"),
        )
    elif kind == "CONTACT":
        key, decision = review_choices.contact(command, candidate, _known_contacts(candidate, decisions, state, scope["user_id"]),
                                               decisions.get("contacts"))
        contact_choices = decisions.setdefault("contacts", {})
        if decision.get("primary"):
            for other in contact_choices.values():
                if other.get("kind") == decision["kind"]:
                    other["primary"] = False
        contact_choices[key] = decision
    elif (kind == "CONTACT_CLEAR" and set(command) == {"type", "key"} and candidate["type"] == "person"
          and isinstance(command["key"], str) and command["key"] in decisions.get("contacts", {})):
        del decisions["contacts"][command["key"]]
    elif kind == "CHANNEL":
        key, public = review_choices.channel(command, candidate, {item["contact_source_id"] for item in candidate["contact_choices"]})
        decisions.setdefault("channels", {})[key] = public
    elif kind in ("LINK_CHANNEL", "LINK_EMAIL", "LINK_RESET", "LINK_DISMISS"):
        deps = _dependencies(candidate, run, state, with_link_context=True)
        review_links.apply(command, state, candidate, decisions, deps, scope["user_id"])
    elif kind == "PROFILE_PLACE":
        profile_places.apply(command, candidate, decisions, state, run, match, scope["user_id"], op)
    elif kind == "PLACE":
        value = review_choices.place(command, candidate, state, run, scope["user_id"])
        if decisions.get("place") != value:
            # A selected row is never consent to copy public or primary flags.
            # An explicit flag selected for an earlier place cannot transfer either.
            fields = decisions.setdefault("fields", {})
            for flag in ("is_primary", "is_public"):
                if flag == "is_public" and candidate["fields"].get("entity_type") == "person":
                    continue  # Person-public source flags retain their separate privacy check.
                if "place" in decisions or flag not in fields:
                    fields[flag] = {"mode": "KEEP"}
        decisions["place"] = value
    elif kind == "REUSE_FIELDS" and set(command) == {"type"} and latest is None:
        carried = _recoverable_fields(state, run, candidate, scope["user_id"])
        if carried is None:
            raise ReviewError("STALE_REVISION")
        decisions["reused_from_revision"], decisions["fields"] = carried
    elif kind == "UNRESOLVED" and set(command) == {"type"}:
        status = ImportReviewRevision.Status.UNRESOLVED
    elif kind == "SKIP" and set(command) == {"type", "reason"} and isinstance(command["reason"], str) and 0 < len(command["reason"].strip()) <= INPUT_LIMIT:
        status = ImportReviewRevision.Status.SKIPPED
        decisions["skip_reason"] = command["reason"].strip()
    elif kind == "APPROVE" and set(command) == {"type"}:
        if candidate["type"] in schema.PROFILES and "identity" not in decisions and _proposes_create(match):
            decisions["identity"] = _new_identity(state, scope["user_id"], candidate["type"], run.agreement_id)
        dependencies = _dependencies(candidate, run, state, with_link_context=True)
        decisions = profile_places.proposal(candidate, decisions, match)
        dependencies += _place_context(candidate, run, ordinal, decisions)
        if (any(dep.get("choice", {}).get("mode") == "CATALOG" for dep in dependencies)
                or any(decisions.get(k, {}).get("mode") == "CATALOG" for k in ("place", "profile_place"))):
            from . import completion_plan
            ctx = dict(user_id=scope["user_id"], tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
            if not profile_places.permitted(ctx, run.agreement_id) or not completion_plan.model_trial(state.job_id):
                raise jobs.DraftError("ACCESS_DENIED")
        pair = link_pair(dependencies) if candidate["type"] == "link" else None
        facts = decision_facts(run, [(candidate["type"], ordinal, decisions)], tenant_id=state.job.tenant_id,
                               domain_id=state.sharing_domain_id, pairs=(pair,))
        _, current = _crm_context(candidate["type"], decisions, dependencies, facts)
        candidate = rules.review_tags(candidate, tag_rules, current)
        if research is not None:
            from . import research_package
            research_package.bind(state, run, candidate, decisions, current, research)
        if candidate["type"] == "link":
            preview = review_links.link_detail(state, candidate, decisions, dependencies, scope["user_id"], facts["links"].get(pair))
            if preview:
                facts["link_problem"] = preview["problem"]
        problems = _problems(candidate, result, match, targets, changed, decisions, dependencies, facts)
        if any(item["severity"] != "ADVISORY" for item in problems):
            raise ReviewBlocked(problems)
        if dependencies:
            decisions["approval_dependencies"] = {item["key"]: item["identity_digest"] for item in dependencies if not item["problem"]}
        channels = _public_channels(candidate, decisions, dependencies)
        if channels:
            decisions["approval_channels"] = jobs.digest(channels)
        target_id, profile = _crm_context(candidate["type"], decisions, dependencies, facts)
        if target_id is not None:
            decisions["approval_profile"] = review_choices.profile_stamp(target_id, {
                field: value for field, value in profile.items()
                if field in candidate["fields"] or field in decisions.get("fields", {})
            })
        else:
            decisions.pop("approval_profile", None)
        status = ImportReviewRevision.Status.APPROVED
    else:
        raise ReviewError("INVALID_REVIEW_COMMAND")
    if status != ImportReviewRevision.Status.SKIPPED:
        decisions.pop("skip_reason", None)

    saved = ImportReviewRevision.objects.create(
        job_id=state.job_id, candidate=result, reviewer_id=scope["user_id"], agreement_id=run.agreement_id,
        revision=expected_revision + 1, operation_id=op, request_digest=request_digest, status=status, decisions=decisions,
    )
    if kind == "IDENTITY" and candidate["type"] == "actor":
        from . import research_automation
        research_automation.resolved_identity(run, ordinal, scope["user_id"])
    return saved


def read_back(*, ordinal, operation_id, card=False, **scope):
    op = jobs.operation(operation_id)
    with _current(**scope) as (state, run):
        candidate, _ = _results(run, ordinal)
        receipt = ImportReviewRevision.objects.filter(
            job_id=state.job_id, candidate=candidate, reviewer_id=scope["user_id"], operation_id=op,
        ).values_list("revision", flat=True).first()
        return {"committed": receipt is not None, "committed_revision": receipt, **_shown(state, run, ordinal, scope["user_id"], card)}
