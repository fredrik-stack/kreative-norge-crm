"""One measured baseline and at most two distinct, revocable evidence requests."""
from dataclasses import dataclass
import os

from . import enrichment, research_build, research_discovery, research_sources, research_web, schema, site_search

SOCIAL = tuple(enrichment.SOCIAL_FIELDS.values())
PRIMARY = ("facebook_url", "instagram_url")
ACTIVITY = ("description", "category", "subcategory")
MEASURE = ("website", *SOCIAL, "place", *ACTIVITY, "legal")
MAX_ROUNDS = 3
MAX_PAGES = 4
STRATEGIES = {
    "identity": "Check if the brand has its own official site via public operator or municipal pages. Do not conflate the owner with its units.",
    "municipal": "Look for the exact local branch via public municipal culture pages. Check the town and disambiguate its official website. No street address.",
    "website": "Seek a missing official homepage through public trade registers, venue listings and documented aliases.",
    "channels": "Seek direct first-party social links in the organisation's footer and about pages. Cite the exact page.",
    "directory": "Seek an independent named member or artist entry with explicit links, not a publisher's own channels.",
    "activity": "Seek permanent activities in first-party about pages. Cite that page per field for description and taxonomy.",
    "control": "Check for additional channels via press pages and industry association listings beyond the primary profiles.",
}
LOCAL_STOP = {"CONFLICT", "RATE_LIMITED", "FAILED", "TOO_LARGE", "REVOKED", "NOT_FOUND", "DISABLED", "LIMIT"}


@dataclass(frozen=True)
class Focus:
    strategy: str
    missing: tuple

    def instruction(self):
        if (type(self.strategy) is not str or self.strategy not in STRATEGIES or type(self.missing) is not tuple
                or not self.missing or any(type(k) is not str or k not in research_web.FIELD_NAMES for k in self.missing)
                or len(set(self.missing)) != len(self.missing)):
            raise ValueError("invalid_followup")
        # Even excerpts of earlier results are untrusted. Only closed vocabulary
        # describing the unmet need is allowed in the next instructions.
        return ("\nFollow-up. Do not repeat a general name search. " + STRATEGIES[self.strategy]
                + " Prioritise these outstanding fields: " + ", ".join(self.missing) + ".")


def merge(previous, incoming):
    """Union citations without letting a new value replace a checked value."""
    combined = dict(previous)
    for field, lead in incoming.items():
        old = previous.get(field)
        if not old:
            combined[field] = lead
            continue
        same = old["value"] == lead["value"]
        if field == "website" and not same:
            same = (research_build._location(lead["value"]) is not None
                    and research_build._location(old["value"]) is not None
                    and research_discovery._same_site(lead["value"], old["value"]))
            if not same:
                combined.pop(field)
        if same:
            urls = dict.fromkeys(old["urls"] + lead["urls"])
            combined[field] = dict(old, urls=list(urls)[:5])
    return combined


def gaps(leads, actor, site, registry, rounds):
    """Absence is only plausible after independent social evidence and a second pass."""
    results = {}
    fields = actor["fields"]
    selected = registry.get("selected") or {}
    for key in MEASURE:
        if (key in fields or key == "place" and actor["discovery"]["place"]
                or key == "legal" and selected.get("kind") == "enhet"):
            results[key] = "VERIFIED"
        elif (key in site.get("conflicts", ()) or actor["abstentions"].get(key) == "AMBIGUOUS"
              or key == "website" and site.get("status") == "CONFLICT"
              or key in ("place", "legal") and registry.get("conflict")):
            results[key] = "CONFLICT"
        elif (key in ("place", "legal") and "FAILED" in registry.get("outcomes", ())
                or key == "website" and site.get("status") in LOCAL_STOP):
            results[key] = "TECHNICAL_FAILURE"
        elif key in leads:
            results[key] = "REJECTED_LOCALLY"
        elif key == "website" and rounds > 1 and selected and not registry.get("website") and any(
                fields.get(k, {}).get("provider") in {"BRREG", "DIRECTORY"} for k in SOCIAL):
            results[key] = "LIKELY_ABSENT"
        else:
            results[key] = "NOT_FOUND"
    return results


def choose(status, gaps, leads, registry, tried, *, control=False):
    """Choose one unused strategy capable of supplying missing evidence.

    Registry-only place and legal fields cannot be repaired by a model call.
    A register-backed discrepancy between a brand and its legal operator may
    motivate a *website* search but never the automatic adoption of an owner.
    """
    if (status not in ("LEADS", "NONE") or registry.get("conflict")
            or "FAILED" in registry.get("outcomes", ()) or "control" in tried
            or gaps["website"] in ("CONFLICT", "TECHNICAL_FAILURE")):
        return None

    def missing(keys):
        return tuple(k for k in keys if gaps[k] == "NOT_FOUND")

    available = []
    channels = missing(SOCIAL)
    brand = leads.get("brand", {}).get("value")
    legal = leads.get("legal", {}).get("value")
    if gaps["website"] == "NOT_FOUND" and not tried.intersection({"website", "identity", "municipal"}):
        if brand and legal and not enrichment.same_name(brand, legal):
            available.append(("identity", ("website", "brand", "legal")))
        elif gaps["place"] == "NOT_FOUND" and registry.get("units") and not registry.get("selected"):
            available.append(("municipal", ("website", "place", *channels)))
        else:
            available.append(("website", ("website", *channels)))
    if gaps["website"] == "VERIFIED":
        if missing(PRIMARY):
            available.append(("channels", channels))
        activity = missing(ACTIVITY)
        category = leads.get("category", {}).get("value")
        if gaps["category"] != "NOT_FOUND" and not (
                gaps["category"] == "VERIFIED" and schema.SUBCATEGORIES.get(category)):
            activity = tuple(k for k in activity if k != "subcategory")
        available.append(("activity", activity))
    # A catalogue pass is relevant only if the worker can check that type of
    # source. The model does not receive any host, previous value or snippet.
    if missing(PRIMARY) and os.environ.get("IMPORT_C2_DIRECTORY_HOSTS", "").strip():
        available.append(("directory", channels))
    if control and (gaps["website"] == "VERIFIED" or registry.get("selected")):
        available.append(("control", channels))
    return next((Focus(strategy, fields) for strategy, fields in available if fields and strategy not in tried), None)


def _halt(status, site, registry, memo):
    if (status not in ("LEADS", "NONE") or registry.get("conflict") or "FAILED" in registry.get("outcomes", ())
            or memo.get("site_conflict") or memo.get("page_count", 0) >= MAX_PAGES):
        return True
    if site.get("status") in LOCAL_STOP or set(site.get("outcomes", ())) & LOCAL_STOP:
        return True
    return any(outcome in LOCAL_STOP for _, outcome, _ in memo.get("pages", {}).values())


def investigate(case, authorize, private, tags, call, *, observe=None, control=False):
    """The caller reserves and settles exactly one dedicated slot for each call."""
    from .research_automation import check_sources

    working = dict(case, _evidence={})
    limit = case["rounds"]
    if (type(limit) is not int or not 1 <= limit <= MAX_ROUNDS or case.get("discover") is not True
            or case.get("site") or case.get("registry") or case.get("directories") or type(control) is not bool
            or site_search.private_overlap(private, case["name"] + " " + case["place"])):
        raise PermissionError()
    leads, tried, focus = {}, set(), None
    for index in range(limit):
        if not authorize() or not research_sources.enabled():
            raise PermissionError()
        status, additions = call(index, focus)
        if not authorize() or not research_sources.enabled():
            raise PermissionError()
        if focus:
            tried.add(focus.strategy)
        if index and status not in ("LEADS", "AMBIGUOUS"):
            # A technical error or an empty result does not erase work. Measure
            # the same proposals against this round and stop, without a retry.
            if observe:
                if status == "NONE":
                    evidence = gaps(leads, actor, site, registry, index + 1)
                observe(index, focus, status, actor, evidence, leads, site, registry)
            break
        combined = merge(leads, additions) if status == "LEADS" else {}
        changed = combined != leads
        memo = working["_evidence"]
        if "website" in leads and "website" not in combined:
            memo["site_conflict"] = True
        leads = combined
        research, site, directories, registry = check_sources(
            working, (status, leads), authorize, private=private)
        registry = registry or {}
        actor = research_build.build_actor(ordinal=case["ordinal"], name=case["name"], website="",
            identity_confirmed=research[0] != "AMBIGUOUS", research=research, official=site, tags=tags, private=private,
            registry=registry, directories=directories)
        actor["language_home"] = site.get("language_home", False)
        actor["discovery"] = research_discovery.validate_context(research_discovery.context(site, registry), private)
        evidence = gaps(leads, actor, site, registry, index + 1)
        if memo.get("site_conflict") and status != "AMBIGUOUS":
            evidence["website"] = "CONFLICT"
        if not authorize():
            raise PermissionError()
        if observe:
            observe(index, focus, status, actor, evidence, leads, site, registry)
        if index + 1 >= limit or index and not changed or _halt(status, site, registry, memo):
            break
        focus = choose(status, evidence, leads, registry, tried, control=control)
        if not focus:
            break
    return actor
