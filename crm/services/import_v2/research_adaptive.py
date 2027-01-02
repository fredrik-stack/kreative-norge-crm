"""One measured baseline and at most two distinct, revocable evidence requests."""
from dataclasses import dataclass, replace
import os
from urllib.parse import urlsplit

from .research_trace import mark
from . import enrichment, research_build, research_context, research_discovery, research_sources, research_web, site_search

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
    verified: research_context.Followup | None = None

    def instruction(self):
        if (type(self.strategy) is not str or self.strategy not in STRATEGIES or type(self.missing) is not tuple
                or not self.missing or any(type(k) is not str or k not in research_web.FIELD_NAMES for k in self.missing)
                or len(set(self.missing)) != len(self.missing)):
            raise ValueError("invalid_followup")
        # Even excerpts of earlier results are untrusted. Only closed vocabulary
        # describing the unmet need is allowed in the next instructions.
        return ("\nFollow-up. Do not repeat a general name search. " + STRATEGIES[self.strategy]
                + " Prioritise these outstanding fields: " + ", ".join(self.missing) + ".")


def merge(previous, incoming, rejected=()):
    """Union citations without letting a new value replace a checked value."""
    combined = dict(previous)
    for field, lead in incoming.items():
        old = previous.get(field)
        # Unsupported earlier copy cannot monopolise the slot. This only
        # changes candidates for the next independent check, never a user
        # decision or a verified anchor.
        if not old or (field in rejected and field in (*ACTIVITY, *SOCIAL, "tags")
                       and old["value"] != lead["value"]):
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
        item = fields.get(key, {})
        if item.get("options") or item.get("review") or item.get("provider") == "DIRECTORY":
            results[key] = "EDITOR_CHOICE"
        elif (key in fields or key == "place" and actor["discovery"]["place"]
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


def _unsupported(key, lead, name):
    # This classification can only select a strategy. Never transfer the
    # rejected value or citations into a prompt, field or account binding.
    if not lead or lead.get("provider") != "MODEL" or not lead.get("urls"):
        return False
    value = lead["value"]
    if not value or research_web._value(key, value) != value:
        return False
    slug = urlsplit(value).path.strip("/")
    return bool(slug and not slug.isnumeric() and "/" not in slug
                and (not name or enrichment.same_name(name, slug)))


def choose(status, gaps, leads, registry, tried, *, control=False, listing_slots=MAX_PAGES,
           about_open=True, name="", allow_listing=True):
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
    channels = missing(PRIMARY) + missing(tuple(k for k in SOCIAL if k not in PRIMARY))
    brand = leads.get("brand", {}).get("value")
    legal = leads.get("legal", {}).get("value")
    if gaps["website"] == "NOT_FOUND" and not tried.intersection({"website", "identity", "municipal"}):
        if brand and legal and not enrichment.same_name(brand, legal):
            available.append(("identity", ("website", "brand", "legal")))
        elif gaps["place"] == "NOT_FOUND" and registry.get("units") and not registry.get("selected"):
            available.append(("municipal", ("website", "place", *channels)))
        elif registry.get("selected") or registry.get("operator") or registry.get("units"):
            available.append(("website", ("website", *channels)))
    if gaps["website"] == "VERIFIED":
        if missing(PRIMARY) and about_open:
            available.append(("channels", channels))
    # A catalogue pass is relevant only if the worker can check that type of
    # source. The provider never receives the configured catalogue hosts.
    unproven = tuple(key for key in PRIMARY if gaps[key] == "REJECTED_LOCALLY"
                     and _unsupported(key, leads.get(key), name))
    if ((missing(PRIMARY) or unproven) and allow_listing and listing_slots > 0
            and not any(gaps[key] == "CONFLICT" for key in PRIMARY)
            and any(h.strip() for h in os.environ.get("IMPORT_C2_DIRECTORY_HOSTS", "").split(","))):
        listing = ("directory", (*unproven, *channels))
        # With an independent channel already present, a new listing can
        # resolve the single remaining gap even if there is no brand site.
        if unproven and any(gaps[key] in ("VERIFIED", "EDITOR_CHOICE") for key in PRIMARY):
            available.insert(0, listing)
        else:
            available.append(listing)
    if control and about_open and (gaps["website"] == "VERIFIED" or registry.get("selected")):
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
    scoped = "clearance" in case or "arm" in case or "scope" in case
    if scoped:
        from . import research_clearance
        if (not research_clearance.valid(case.get("clearance")) or case.get("arm") not in research_context.ARMS
                or not case.get("scope") or not authorize() or not research_sources.enabled()):
            raise PermissionError()
        registry = research_clearance.lookup(case, private, authorize)
        if registry.get("conflict") or "FAILED" in registry.get("outcomes", ()):
            raise PermissionError()
        working["_evidence"]["registry"] = registry
    leads, tried, focus, rejected = {}, set(), None, set()
    seen = set()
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
        combined = merge(leads, additions, rejected) if status == "LEADS" else {}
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
        rejected = {k for k, state in evidence.items() if state == "REJECTED_LOCALLY"}
        if "tags" in leads and "editorial_tags" not in actor["fields"]:
            rejected.add("tags")
        if memo.get("site_conflict") and status != "AMBIGUOUS":
            evidence["website"] = "CONFLICT"
        if not authorize():
            raise PermissionError()
        if observe:
            observe(index, focus, status, actor, evidence, leads, site, registry)
        if index + 1 >= limit or index and not changed or _halt(status, site, registry, memo):
            break
        # Changes to an unsupported model value alone cannot justify another
        # paid round. Require new independently usable evidence after round two.
        signal = {("field", key) for key, state in evidence.items() if state in ("VERIFIED", "EDITOR_CHOICE")}
        signal.update(("page", url) for url in site.get("verified_pages", ()))
        if site.get("verified_alias"):
            signal.add(("alias", site["verified_alias"]["value"]))
        if index and not signal.difference(seen):
            break
        seen.update(signal)
        if (memo.get("denied_channels", set()).intersection(PRIMARY)
                or any(entry.get("status") == "CONFLICT" for entry in directories)
                or any(evidence[key] == "CONFLICT" for key in PRIMARY)
                or any(site_search.private_overlap(private, value)
                       for key in PRIMARY if key in leads
                       for value in [leads[key]["value"], *leads[key]["urls"]])):
            break
        allowed = {host.strip() for host in os.environ.get("IMPORT_C2_DIRECTORY_HOSTS", "").split(",")
                   if host.strip()}
        visited = {enrichment.website_host(address) for address in memo.get("listings", ())}
        focus = choose(status, evidence, leads, registry, tried, control=control,
                       name=case["name"], allow_listing=bool(allowed - visited),
                       listing_slots=MAX_PAGES-memo.get("page_count", 0),
                       about_open=not site.get("about_checked"))
        if not focus:
            break
        if scoped:
            verified = research_context.verified(case,index+1,focus.strategy,site,registry,private)
            focus = replace(focus, verified=verified)
    return actor
