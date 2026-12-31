"""Owner-requested staging trial. Source suggestions are never an identity decision."""
import hashlib
import http.client
import json
import re
import time
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils.crypto import salted_hmac

from crm.models import ImportAnalysisResult, ImportDraftRevision, ImportRegistrySearch, ImportSiteSearch, Organization
from crm.services import brave_budget
from crm.services.images import brave
from . import analysis, enrichment, image_renewal, matching, review

LIMIT = 20


def _enabled(user_id, *, registry=False):
    return (
        settings.IMPORT_V2_SITE_SEARCH_ENABLED is True
        and settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"
        and settings.IMPORT_V2_ENRICHMENT_ENABLED is True
        and settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED is True
        and (brave.brave_user_allowed(get_user_model().objects.filter(pk=user_id).first())
             if registry else image_renewal._brave_enabled(user_id))
    )


def _tokens(value):
    return tuple(re.findall(r"[^\W_]+", matching.normalized_name(value)))


def actor_search_basis(draft, candidate):
    """A saved actor type alone is not evidence that a column contains organizations."""
    if candidate.get("type") != "actor":
        return False
    refs = candidate.get("refs", [])
    if draft.get("branch") == "PACKAGE":
        return bool(refs) and all(ref.get("sheet") == "AKTØRER" for ref in refs)
    if draft.get("branch") != "CUSTOM" or not refs:
        return False
    for ref in refs:
        selection = draft.get("mapping", {}).get(ref.get("sheet"), {})
        name = ref.get("mapping", {}).get("name")
        if (selection.get("profile_type") not in ("actor", "mixed")
                or not name or selection.get("entities", {}).get("AKTØRER", {}).get("name") != name
                or re.sub(r"[ _-]", "", name.casefold()) not in {
                    "aktør", "aktørnavn", "organisasjon", "organisasjonsnavn", "firmanavn",
                    "virksomhet", "virksomhetsnavn", "organization", "organizationname", "companyname",
                }):
            return False
    return True


def frozen_actor_basis(draft_id, ordinal):
    branch, mapping, candidate = ImportDraftRevision.objects.values_list(
        "payload__branch", "payload__mapping", f"payload__candidates__{ordinal}",
    ).get(pk=draft_id)
    return actor_search_basis({"branch": branch, "mapping": mapping or {}}, candidate or {})


def sensitive_terms(draft):
    """Build once per image plan. A mixed owner column blocks automatic search."""
    terms = {_tokens(draft["settings"]["name"])}
    for rule in draft.get("rules", []):
        if rule["field"] == "internal_tags":
            terms.update(_tokens(value) for value in rule["value"])
    for selection in draft.get("mapping", {}).values():
        entities = selection.get("entities", {})
        actor = entities.get("AKTØRER", {})
        column = actor.get("name")
        if column and (column in entities.get("PERSONER", {}).values()
                       or column in (actor.get("internal_tags"), actor.get("email"), actor.get("phone"))):
            return None
    for item in draft["candidates"]:
        for key in ("full_name", "tenant_note", "internal_tags", "email", "phone"):
            values = [item["fields"].get(key), *item.get("conflicts", {}).get(key, [])]
            for value in values:
                parts = value if isinstance(value, list) else str(value or "").split(";")
                terms.update(_tokens(part) for part in parts if isinstance(part, str))
        for contact in item.get("contacts", []):
            terms.add(_tokens(contact.get("contact_value")))
            terms.update(_tokens(value) for value in contact.get("conflicts", {}).get("contact_value", []))
    terms.discard(())
    return terms


def private_overlap(terms, name):
    words = _tokens(name)
    return terms is None or any(words[i:j] in terms for i in range(len(words)) for j in range(i+1, len(words)+1))


def _private_overlap(draft, name):
    return private_overlap(sensitive_terms(draft), name)


def _basis(run, ordinal, candidate, user_id, *, registry=False, social=False):
    from . import research_automation
    if candidate["type"] != "actor" or not research_automation.source_window(run, ordinal, user_id):
        return None
    from . import research_clearance
    if not registry and not research_clearance.network(run, ordinal):
        return None
    if registry and research_automation.discovery_allowed(run, ordinal, user_id):
        return None
    if (candidate["type"] != "actor" or candidate.get("excluded") or candidate.get("problems")
            or candidate["fields"].get("enrichment") not in ("TARGETED", "EXTENDED")
            or user_id != run.requested_by_id or not _enabled(user_id, registry=registry)):
        return None
    if registry and candidate["fields"].get("org_number"):
        return None
    if not frozen_actor_basis(run.draft_id, ordinal):
        return None
    name = " ".join((candidate["fields"].get("name") or "").split())
    if (not re.fullmatch(r"[\w '&+.,()/–-]{3,150}", name) or len(name.split()) > 30
            or len(re.findall(r"\d", name)) >= 6 or re.search(r"\.\w{2,}\b|^kn eierprøve", name, re.I)
            or not any(c.isalpha() for c in name)):
        return None
    if registry:
        from crm.services.editor_brreg import business_name
        if not business_name(name) and not research_clearance.network(run, ordinal):
            return None
    result, match = review._results(run, ordinal)
    latest = review._latest(result)
    decisions = latest.decisions if latest else {}
    bound = {"name", "org_number"} if registry else {"name", "website", "org_number"}
    if (result.outcome == "SKIPPED" or (latest and latest.status in ("SKIPPED", "APPROVED"))
            or bound & decisions.get("fields", {}).keys()):
        return None
    if social and (registry or not brave_budget.enabled()):
        return None
    # Targeted, manual social searches retain the ordinary no-site checks.
    # Only extended enrichment can fill missing profiles with a known site.
    extended_social = social and candidate["fields"].get("enrichment") == "EXTENDED"
    # A hit is eligible only with a single published, unchanged exact name.
    # All rows for that actor therefore share the same name quota key.
    # A manual supplement or new CRM match cannot inherit the original
    # "no match" permission. A changed comparison requires renewed review.
    from . import live_matches
    if (decisions.get("identity", {}).get("supplement") is not None
            or review._proposes_create(match) and decisions.get("identity", {}).get("mode") == "EXISTING"):
        return None
    match = live_matches.current(run.draft.job.v2_draft, run, ordinal, candidate, match, latest)
    targets = match.data["targets"]
    if match.data.get("comparison"):
        return None
    if not review._proposes_create(match):
        if len(targets) != 1 or targets[0].get("conflicts") or match.data.get("targets_truncated"):
            return None
        target = targets[0]
        if decisions.get("identity", {}).get("target_id", target["id"]) != target["id"]:
            return None
        from crm.services.organization_archive import unavailable_ids
        if unavailable_ids(run.draft.job.tenant_id).filter(organization_id=target["id"]).exists():
            return None
        existing = Organization.objects.filter(
            pk=target["id"], is_published=True, sharing_domain_id=run.draft.job.v2_draft.sharing_domain_id,
            canonical_write_stamp=target["stamp"],
        ).values("name", "website_url", "org_number").first()
        if (not existing or not extended_social and existing["org_number" if registry else "website_url"]
                or matching.normalized_name(existing["name"]) != matching.normalized_name(name)):
            return None
    if _private_overlap(ImportDraftRevision.objects.values_list("payload", flat=True).get(pk=run.draft_id), name):
        return None
    rows = ImportAnalysisResult.objects.filter(task__run=run, ordinal=ordinal, task__status="SUCCEEDED")
    plan = rows.filter(task__kind="ENRICH_PLAN").first()
    if not plan or plan.outcome not in ("PLANNED", "NO_BASIS"):
        return None
    if registry:
        if (plan.data.get("organization_number") or match.data.get("source_duplicates")
                or match.data.get("source_duplicates_truncated")
                or run.tasks.filter(ordinal=ordinal, kind="PROVIDER", operation__in=(1, 2)).exists()):
            return None
        return name, latest.revision if latest else 0
    if social:
        # The query is still only the approved public name, never a URL or a handle.
        # Prefer direct profiles. Do not widen the domain or registry search.
        if rows.filter(task__kind="PROVIDER", outcome="CONFLICT").exists():
            return None
        from crm.models import ImportOfficialLookup
        found = set(decisions.get("fields", {}))
        found.update(k for k, v in candidate["fields"].items() if v)
        for data in rows.filter(task__kind="PROVIDER", outcome="FOUND").values_list("data", flat=True):
            found.update(enrichment.supported_links(data.get("values", {}))[0])
        for proposal in ImportOfficialLookup.objects.filter(run=run, ordinal=ordinal).values_list("proposal", flat=True):
            found.update(proposal.get("fields", {}))
        if set(enrichment.SOCIAL_FIELDS.values()) <= found:
            return None
        if extended_social:
            return name, latest.revision if latest else 0
    if plan.data.get("known_site"):
        return None
    if rows.filter(task__kind="IMAGE_PLAN", data__known_site__isnull=False).exists():
        return None
    if rows.filter(task__kind="PROVIDER", task__operation__lte=7).filter(
        Q(outcome="CONFLICT") | Q(outcome="FOUND", data__values__official_website__isnull=False)
    ).exists():
        return None
    return name, latest.revision if latest else 0


def _keys(run, ordinal, name, candidate):
    def key(kind, value):
        return salted_hmac("site-trial:" + kind, f"{run.pk}:{value}", algorithm="sha256").hexdigest()

    keys = {"candidate": hashlib.sha256(f"{run.pk}:{ordinal}".encode()).hexdigest(),
            "name_key": key("name", matching.normalized_name(name))}
    number = matching.organization_number(candidate["fields"].get("org_number"))
    if number:
        keys["number_key"] = key("number", number)
    return keys


def _status(keys):
    if ImportSiteSearch.objects.filter(Q(*keys.items(), _connector=Q.OR)).exists():
        return "USED"
    if ImportSiteSearch.objects.count() >= LIMIT:
        return "EXHAUSTED"
    return "AVAILABLE"


def _query(name, purpose):
    # The only variable text is the authorized business name. Never accept
    # search text, tags, addresses or refinements from the request.
    return name + {"OFFICIAL": "", "SOCIAL": " (" + " OR ".join("site:" + host for host in enrichment.SOCIAL_FIELDS) + ")",
                   "REFINED": " offisiell kontakt Norge"}[purpose]


def option(run, ordinal, candidate, user_id):
    basis = _basis(run, ordinal, candidate, user_id)
    social = _basis(run, ordinal, candidate, user_id, social=True) if brave_budget.enabled() else None
    if basis or social:
        name, _ = basis or social
        keys = _keys(run, ordinal, name, candidate)
        from . import search_selection
        confirmed = search_selection.permitted(run, ordinal, user_id) or ImportRegistrySearch.objects.filter(
            run=run, ordinal=ordinal, name_key=keys["name_key"]).exists()
        if brave_budget.enabled():
            terms = sensitive_terms(ImportDraftRevision.objects.values_list("payload", flat=True).get(pk=run.draft_id))
            options = {}
            for purpose in brave_budget.PURPOSES:
                if (purpose == "SOCIAL" and not social) or (purpose != "SOCIAL" and not basis):
                    continue
                query = _query(name, purpose)
                if not private_overlap(terms, query):
                    options[purpose] = brave_budget.status(keys, purpose, query)
            return {"name": name, "confirmed": confirmed, "status": options.pop("OFFICIAL", "DISABLED"),
                    "purposes": options, "remaining": brave_budget.remaining()}
        if brave_budget.paused():
            return {"name": name, "confirmed": confirmed, "status": "DISABLED"}
        return {"name": name, "status": _status(keys), "confirmed": confirmed}
    return None


def _lookup(name, transport, purpose="OFFICIAL"):
    path = "/res/v1/web/search?" + urlencode({
        "q": _query(name, purpose), "count": 5, "country": "NO", "search_lang": "nb", "safesearch": "strict",
        "spellcheck": "false", "result_filter": "web",
    })
    headers = {"Accept": "application/json", "Accept-Encoding": "identity", "X-Subscription-Token": settings.BRAVE_IMAGE_SEARCH_API_KEY}
    try:
        status, content_type, body = transport(path, headers, 10.0)
        if status != 200 or content_type != "application/json":
            return ("RATE_LIMITED" if status == 429 else "FAILED"), []
        payload = json.loads(body)
        results = payload.get("web", {}).get("results", [])
        if not isinstance(results, list):
            return "FAILED", []
        seen = set()
        domains = []
        for hit in results[:5]:
            if not isinstance(hit, dict):
                continue
            social = ""
            if purpose == "SOCIAL":
                social = enrichment.profile_url(hit.get("url"))
                if not social:
                    continue
                host = urlsplit(social).hostname.removeprefix("www.")
            else:
                host = matching.website_host(enrichment.official_root(hit.get("url")))
            if not host or (enrichment.profile_key(social) or host) in seen or len(host) > 253:
                continue
            seen.add(enrichment.profile_key(social) or host)
            title = matching.normalized_name(hit.get("title") if isinstance(hit.get("title"), str) else "")
            domains.append({"domain": host, **({"url": social} if social else {}),
                            "name_in_title": bool(re.search(r"(?<!\w)" + re.escape(matching.normalized_name(name)) + r"(?!\w)", title))})
        return ("FOUND" if domains else "EMPTY"), domains
    except (http.client.HTTPException, OSError, ValueError, AttributeError, RecursionError):
        return "FAILED", []


def search(*, ordinal, public_name, expected_revision, purpose="OFFICIAL", transport=None, **scope):
    with review._current(**scope) as (_, run):
        candidate = review._candidate(run, ordinal)
        name = public_name
        extended = brave_budget.enabled()
        if (type(expected_revision) is not int or purpose not in brave_budget.PURPOSES
                or not extended and (purpose != "OFFICIAL" or brave_budget.paused())
                or _basis(run, ordinal, candidate, scope["user_id"], social=purpose == "SOCIAL") != (name, expected_revision)):
            raise review.ReviewError("SITE_SEARCH_ACCESS_DENIED")
        query = _query(name, purpose)
        if purpose != "OFFICIAL" and _private_overlap(run.draft.payload, query):
            raise review.ReviewError("SITE_SEARCH_ACCESS_DENIED")
        keys = _keys(run, ordinal, name, candidate)
        # Same transaction lock and provider accounting as worker and manual image search.
        free = analysis._provider_seat(enrichment.BRAVE)
        status = brave_budget.status(keys, purpose, query) if extended else _status(keys)
        if status != "AVAILABLE" or not free:
            return {"status": status if status != "AVAILABLE" else "BUSY", "domains": []}
        if extended:
            status, seat = brave_budget.reserve_web(keys, purpose, query, analysis.clock() + analysis.LEASE)
            if not seat:
                return {"status": status, "domains": []}
        else:
            used = set(ImportSiteSearch.objects.values_list("id", flat=True))
            seat = ImportSiteSearch.objects.create(id=min(set(range(1, LIMIT+1)) - used),
                                                   lease_until=analysis.clock()+analysis.LEASE, **keys)

    # Commit before dispatch, never repeat a lost request. No transaction spans the network.
    from . import research_clearance
    if (not research_clearance.network(run, ordinal) or seat.lease_until <= analysis.clock() or not _enabled(scope["user_id"])
            or extended != brave_budget.enabled() or brave_budget.paused()):
        raise review.ReviewError("SITE_SEARCH_ACCESS_DENIED")
    started = time.monotonic()
    status, domains = _lookup(name, transport or brave._default_transport, purpose)
    if extended:
        brave_budget.finish_web(seat, status, started, len(domains))
    else:
        ImportSiteSearch.objects.filter(pk=seat.pk).update(outcome=status)
    with review._current(**scope) as (_, current):
        if (current.pk != run.pk or analysis.clock() >= seat.lease_until
                or _basis(current, ordinal, review._candidate(current, ordinal), scope["user_id"], social=purpose == "SOCIAL") != (name, expected_revision)):
            raise review.ReviewError("STALE_REVISION")
    return {"status": status, "domains": domains, **({"remaining": brave_budget.remaining()} if extended else {})}
