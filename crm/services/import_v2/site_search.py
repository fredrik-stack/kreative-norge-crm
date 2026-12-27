"""Owner-requested staging trial. Source suggestions are never an identity decision."""
import hashlib
import http.client
import json
import re
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import Q
from django.utils.crypto import salted_hmac

from crm.models import ImportAnalysisResult, ImportDraftRevision, ImportSiteSearch
from crm.services.images import brave
from . import analysis, enrichment, image_renewal, matching, review

LIMIT = 20


def _enabled(user_id):
    return (
        settings.IMPORT_V2_SITE_SEARCH_ENABLED is True
        and settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"
        and settings.IMPORT_V2_ENRICHMENT_ENABLED is True
        and settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED is True
        and image_renewal._brave_enabled(user_id)
    )


def _basis(run, ordinal, candidate, user_id):
    if (candidate["type"] != "actor" or candidate.get("excluded") or candidate.get("problems")
            or candidate["fields"].get("enrichment") not in ("TARGETED", "EXTENDED")
            or user_id != run.requested_by_id or not _enabled(user_id)):
        return None
    name = " ".join((candidate["fields"].get("name") or "").split())
    if (not re.fullmatch(r"[\w '&+.,()/–-]{3,150}", name) or len(name.split()) > 30
            or re.search(r"(?:\d[ .-]*){6}|\.\w{2,}\b|^kn eierprøve", name, re.I)
            or not any(c.isalpha() for c in name)):
        return None
    job_name = ImportDraftRevision.objects.values_list("payload__settings__name", flat=True).get(pk=run.draft_id)
    if matching.normalized_name(job_name) == matching.normalized_name(name):
        return None
    rows = ImportAnalysisResult.objects.filter(task__run=run, ordinal=ordinal, task__status="SUCCEEDED")
    plan = rows.filter(task__kind="ENRICH_PLAN").first()
    if not plan or plan.outcome not in ("PLANNED", "NO_BASIS") or plan.data.get("known_site"):
        return None
    if rows.filter(task__kind="IMAGE_PLAN", data__known_site__isnull=False).exists():
        return None
    if rows.filter(task__kind="PROVIDER", task__operation__lte=7).filter(
        Q(outcome="CONFLICT") | Q(outcome="FOUND", data__values__official_website__isnull=False)
    ).exists():
        return None
    return name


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
    name = _basis(run, ordinal, candidate, user_id)
    if name:
        return {"name": name, "status": _status(_keys(run, ordinal, name, candidate))}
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
            domains.append({"domain": host, "name_in_title": matching.normalized_name(name) in title})
        return ("FOUND" if domains else "EMPTY"), domains
    except (http.client.HTTPException, OSError, ValueError, AttributeError, RecursionError):
        return "FAILED", []


def search(*, ordinal, public_name, transport=None, **scope):
    with review._current(**scope) as (_, run):
        candidate = review._candidate(run, ordinal)
        name = _basis(run, ordinal, candidate, scope["user_id"])
        if not name or public_name != name:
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
                or _basis(current, ordinal, review._candidate(current, ordinal), scope["user_id"]) != name):
            raise review.ReviewError("STALE_REVISION")
    return {"status": status, "domains": domains}
