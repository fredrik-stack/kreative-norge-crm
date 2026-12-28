"""Owner-requested staging trial. Source suggestions are never an identity decision."""
import hashlib
import http.client
import json
import re
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils.crypto import salted_hmac

from crm.models import ImportAnalysisResult, ImportDraftRevision, ImportRegistrySearch, ImportSiteSearch, Organization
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


def _basis(run, ordinal, candidate, user_id, *, registry=False):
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
    result, match = review._results(run, ordinal)
    latest = review._latest(result)
    decisions = latest.decisions if latest else {}
    bound = {"name", "org_number"} if registry else {"name", "website", "org_number"}
    if (result.outcome == "SKIPPED" or (latest and latest.status in ("SKIPPED", "APPROVED"))
            or bound & decisions.get("fields", {}).keys()):
        return None
    # A hit is eligible only with a single published, unchanged exact name.
    # All rows for that actor therefore share the same name quota key.
    targets = match.data["targets"]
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
        if (not existing or existing["org_number" if registry else "website_url"]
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


def option(run, ordinal, candidate, user_id):
    basis = _basis(run, ordinal, candidate, user_id)
    if basis:
        name, _ = basis
        keys = _keys(run, ordinal, name, candidate)
        return {"name": name, "status": _status(keys), "confirmed": ImportRegistrySearch.objects.filter(
            run=run, ordinal=ordinal, name_key=keys["name_key"],
        ).exists()}
    return None


def _lookup(name, transport):
    path = "/res/v1/web/search?" + urlencode({
        "q": name, "count": 5, "country": "NO", "search_lang": "nb", "safesearch": "strict",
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
            url = enrichment.official_root(hit.get("url"))
            host = matching.website_host(url)
            if not host or host in seen or len(host) > 253:
                continue
            seen.add(host)
            title = matching.normalized_name(hit.get("title") if isinstance(hit.get("title"), str) else "")
            domains.append({"domain": host, "name_in_title": bool(re.search(r"(?<!\w)" + re.escape(matching.normalized_name(name)) + r"(?!\w)", title))})
        return ("FOUND" if domains else "EMPTY"), domains
    except (http.client.HTTPException, OSError, ValueError, AttributeError, RecursionError):
        return "FAILED", []


def search(*, ordinal, public_name, expected_revision, transport=None, **scope):
    with review._current(**scope) as (_, run):
        candidate = review._candidate(run, ordinal)
        name = public_name
        if (type(expected_revision) is not int
                or _basis(run, ordinal, candidate, scope["user_id"]) != (name, expected_revision)):
            raise review.ReviewError("SITE_SEARCH_ACCESS_DENIED")
        keys = _keys(run, ordinal, name, candidate)
        # Same transaction lock and provider accounting as worker and manual image search.
        free = analysis._provider_seat(enrichment.BRAVE)
        status = _status(keys)
        if status != "AVAILABLE" or not free:
            return {"status": status if status != "AVAILABLE" else "BUSY", "domains": []}
        used = set(ImportSiteSearch.objects.values_list("id", flat=True))
        seat = ImportSiteSearch.objects.create(id=min(set(range(1, LIMIT+1)) - used),
                                               lease_until=analysis.clock()+analysis.LEASE, **keys)

    # Commit before dispatch, never repeat a lost request. No transaction spans the network.
    if seat.lease_until <= analysis.clock() or not _enabled(scope["user_id"]):
        raise review.ReviewError("SITE_SEARCH_ACCESS_DENIED")
    status, domains = _lookup(name, transport or brave._default_transport)
    ImportSiteSearch.objects.filter(pk=seat.pk).update(outcome=status)
    with review._current(**scope) as (_, current):
        if (current.pk != run.pk or analysis.clock() >= seat.lease_until
                or _basis(current, ordinal, review._candidate(current, ordinal), scope["user_id"]) != (name, expected_revision)):
            raise review.ReviewError("STALE_REVISION")
    return {"status": status, "domains": domains}
