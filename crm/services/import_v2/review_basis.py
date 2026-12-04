"""Read-only proposal and problem contract for a later explicit review."""
from collections import defaultdict

from crm.services import place_parser
from crm.services.phone_normalization import normalize_phone, PhoneNormalizationStatus
from . import rules

GROUPS = ("READY", "NEEDS_CHOICE", "BLOCKED", "SKIPPED")
HARD_PROBLEMS = frozenset({"INVALID_REFERENCE", "LINK_ID_PAIR_CONFLICT", "CONTACT_ID_OWNER_CONFLICT",
                           "DEPENDENCY_EXCLUDED", "INVALID_BOOLEAN", "ANALYSIS_TASK_FAILED"})
SOURCE_PROBLEMS = {"CONFLICT": "SOURCE_CONFLICT", "INVALID_RESPONSE": "SOURCE_INVALID_RESPONSE",
                   "PROVIDER_ERROR": "SOURCE_LOOKUP_FAILED", "UNAVAILABLE": "SOURCE_UNAVAILABLE"}


def references(candidate):
    fields = candidate["fields"]
    if candidate["type"] == "link":
        return [f"actor:{fields.get('actor_source_id', '')}", f"person:{fields.get('person_source_id', '')}"]
    if candidate["type"] == "place":
        return [f"{fields.get('entity_type', '')}:{fields.get('entity_source_id', '')}"]
    return []


def _phones(candidate):
    counts = defaultdict(int)
    if candidate["type"] not in ("actor", "person"):
        return counts
    for phone, country in rules.profile_phones(candidate):
        if phone:
            result = normalize_phone(phone, country or None)
            counts[result.status.value] += 1
    return counts


def _place(candidate):
    if candidate["type"] != "place":
        return None
    fields = candidate["fields"]
    country = fields.get("country_code", "").upper()
    if country and country != "NO":
        return "FOREIGN_REVIEW"
    place = fields.get("original_place_value") or fields.get("locality") or fields.get("municipality") or fields.get("region") or ""
    if len(place) > 4000:
        return "UNRESOLVED"
    return place_parser.parse_legacy(place)["status"]


def prepare(basis, matches, provider_results, failures, source_problems=()):
    excluded = {candidate["key"] for candidate in basis if candidate.get("excluded")}
    profiles = {candidate["key"]: candidate for candidate in basis}
    by_row = defaultdict(set)
    for issue in source_problems:
        for ref in issue["refs"]:
            by_row[ref["sheet"], ref["row"]].add(issue["code"])
    for ordinal, candidate in enumerate(basis):
        match = matches[ordinal]
        if candidate.get("excluded"):
            yield dict(ordinal=ordinal, candidate_kind=candidate["type"], outcome="SKIPPED", data={
                "problems": [], "phones": {}, "proposed_action": "EXCLUDE", "place_outcome": None,
            })
            continue
        issues = set(match["data"]["problems"])
        for ref in candidate["refs"]:
            issues.update(by_row[ref["sheet"], ref["row"]])
        phones = _phones(candidate)
        if phones[PhoneNormalizationStatus.NEEDS_REGION.value]:
            issues.add("PHONE_COUNTRY_REQUIRED")
        if phones[PhoneNormalizationStatus.INVALID.value]:
            issues.add("INVALID_PHONE")
        place = _place(candidate)
        if place and place != "CURRENT_CANDIDATE":
            issues.add("PLACE_REQUIRES_CHOICE")
        related = references(candidate)
        if any(key in excluded for key in related):
            issues.add("DEPENDENCY_EXCLUDED")
        if any(key not in profiles for key in related):
            issues.add("INVALID_REFERENCE")
        if ordinal in failures:
            issues.add("ANALYSIS_TASK_FAILED")
        if match["outcome"] in ("AMBIGUOUS", "CONFLICT", "PROBABLE"):
            issues.add("IDENTITY_REQUIRES_CHOICE")
        issues.update(SOURCE_PROBLEMS[result] for result in provider_results[ordinal] if result in SOURCE_PROBLEMS)
        outcome = "BLOCKED" if issues & HARD_PROBLEMS else "NEEDS_CHOICE" if issues else "READY"
        yield dict(ordinal=ordinal, candidate_kind=candidate["type"], outcome=outcome, data={
            "problems": sorted(issues), "phones": dict(phones), "place_outcome": place,
            "proposed_action": match["data"]["proposed_action"],
        })
