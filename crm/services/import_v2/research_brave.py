"""Del B operator trial, independent of the model trial. No calls from Editor.

Only debit counters leave this process. The optional display is synchronous
local inspection by the operator, never a callback to a service or a logger.
"""
import http.client
import json
import re
import time
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from crm.services import brave_budget
from crm.services.images import brave
from . import analysis, enrichment, matching, model_package, research_sources, site_search

SOCIAL = enrichment.SOCIAL_FIELDS
_INDIRECT = re.compile(
    r"billett|ticket|sponsor|sam[a-z]*partner|partner|nyheter|avis|wikipedia|katalog|gulesider|1881|proff\.no"
    r"|(?:\b|/)(?:nrk|vg|news|article|artikler|blogg|facebook|instagram|youtube|linkedin|tiktok|fans?)\b", re.I)
_IMAGE = {"LOGO": "logo", "PHOTO": "photo"}


def _public(value, *, place=False):
    return (isinstance(value, str) and value == " ".join(value.split())
            and re.fullmatch(r"[\w '&+.,()/–-]{1,150}", value)
            and len(value.split()) <= (5 if place else 25)
            and sum(c.isdigit() for c in value) < 6 and any(c.isalpha() for c in value)
            and not re.search(r"\.\w{2,}\b|\bkn[\W_]+eierprøve|\benk\b", value, re.I)
            and (not model_package.PERSON.search(value) or model_package.BUSINESS.search(value)))


def _queries(name, place, alternate):
    # No provider output can become query text or a second provider's input.
    basis = f"{name} {place}".strip()
    yield "OFFICIAL", basis
    if alternate:
        yield "ALTERNATE", f"{alternate} {place}".strip()
    elif place:
        yield "ALTERNATE", name
    yield "REFINED", basis + " offisiell kontakt Norge"
    for host, field in SOCIAL.items():
        yield field, f"{basis} site:{host}"
    yield "LOGO", basis + " logo"
    yield "PHOTO", basis + " pressefoto"


def _reserve(index, name, purpose, query):
    # The OFFICIAL debit is mandatory and single-use by both trial slot
    # and business. No restarts after a crash, even before the first image.
    def key(value):
        return salted_hmac("del-b.brave." + purpose, value, algorithm="sha256").hexdigest()

    with transaction.atomic(durable=True):
        if not analysis._provider_seat(enrichment.BRAVE):
            return "BUSY", None
        if purpose in _IMAGE:
            try:
                seat = brave_budget.reserve_image()
            except brave.BraveImageSearchError:
                return ("EXHAUSTED" if brave_budget.remaining() == 0 else "FAILED"), None
            return ("AVAILABLE", seat) if seat is not None else ("DISABLED", None)
        keys = {"candidate": key(str(index)), "name_key": key(matching.normalized_name(name))}
        category = ("SOCIAL" if purpose in SOCIAL.values() else
                    "OFFICIAL" if purpose == "OFFICIAL" else "REFINED")
        return brave_budget.reserve_web(keys, category, query, analysis.clock() + analysis.LEASE)


def _hint(hit, names, purpose):
    if not isinstance(hit, dict) or not isinstance(hit.get("title"), str):
        return None
    title = matching.normalized_name(hit["title"][:512])
    url = enrichment._url(hit.get("url"))
    address = urlsplit(url)
    host = (address.hostname or "").removeprefix("www.")
    if not url or len(url) > 200 or not any(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", title) for n in names):
        return None
    field = SOCIAL.get(host)
    if purpose in SOCIAL.values() and field != purpose:
        return None
    if field:
        if not enrichment.organization_profile(host, address.path) or re.search(r"fan[-_ ]?(page|site)|sponsor", title, re.I):
            return None
        return {"field": field, "url": "https://" + host + address.path.rstrip("/")}
    if (not research_sources._confirmed_url(url) or _INDIRECT.search(host + " " + address.path + " " + title)
            or len(address.path.strip("/").split("/")) > 2):
        return None
    return {"field": "website", "url": url}


def _web(query, names, purpose):
    path = "/res/v1/web/search?" + urlencode({
        "q": query, "count": 5, "country": "NO", "search_lang": "nb", "safesearch": "strict",
        "spellcheck": "false", "result_filter": "web",
    })
    headers = {"Accept": "application/json", "Accept-Encoding": "identity",
               "X-Subscription-Token": settings.BRAVE_IMAGE_SEARCH_API_KEY}
    status, media, body = brave._default_transport(path, headers, 10.0)
    if status != 200 or media != "application/json":
        return ("RATE_LIMITED" if status == 429 else "FAILED"), 0, []
    payload = json.loads(body)
    results = payload.get("web", {}).get("results", [])
    if not isinstance(results, list):
        return "FAILED", 0, []
    items = []
    for hit in results[:5]:
        hint = _hint(hit, names, purpose)
        if hint and hint not in items:
            items.append(hint)
    return ("FOUND" if items else "EMPTY"), min(5, len(results)), items


def _image(query, name):
    hits = brave._search_brave_images(query, transport=brave._default_transport)
    items = []
    for hit in brave.rank_for_actor(hits, name, import_review=True):
        kind = brave.suggestion(hit, name, import_review=True)
        source = enrichment._url(hit.source_page_url)
        image = enrichment._url(hit.image_url)
        if kind in _IMAGE.values() and source and image:
            items.append(dict(field=kind, url=image, source=source))
    return ("FOUND" if items else "EMPTY"), len(hits), items


def trial(*, user_id, index, name, authorize, place="", alternate="", known=(), display=None):
    """Run once per operator-approved business (1–40, plus 41–45 for owner).

    authorize() binds the exact approved slot, business, variant, public place,
    office, operator, revision and expiry. known contains only field names already
    covered independently on the official page, never model or answer-key signals.
    """
    calls = []

    def result(status):
        remaining = brave_budget.remaining()
        warning = remaining is not None and remaining * 4 <= brave_budget.LIMIT
        return dict(status=status, calls=calls, warning=warning, remaining=remaining)

    def allowed():
        return (research_sources.enabled() and brave_budget.enabled() and site_search._enabled(user_id)
                and settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True and authorize() is True)

    if (type(index) is not int or not 1 <= index <= 45 or type(user_id) is not int
            or not _public(name) or (place != "" and not _public(place, place=True))
            or (alternate != "" and not _public(alternate))
            or not isinstance(known, (tuple, list, set)) or not all(k in SOCIAL.values() for k in known)):
        return result("NO_BASIS")
    if not allowed():
        return result("DISABLED")
    covered = set(known)
    names = tuple(matching.normalized_name(v) for v in (name, alternate) if v)
    seen = set()
    for purpose, query in _queries(name, place, alternate):
        if purpose in covered or _IMAGE.get(purpose) in covered:
            continue
        if purpose in {"ALTERNATE", "REFINED"} and "website" in covered:
            continue
        if query.casefold() in seen:
            continue
        seen.add(query.casefold())
        if not allowed():
            return result("REVOKED")
        status, seat = _reserve(index, name, purpose, query)
        if seat is None:
            return result(status)
        image = purpose in _IMAGE
        started = time.monotonic()

        def current():
            return allowed() and (time.monotonic() - started < 30 if image else timezone.now() < seat.lease_until)

        status, count, items = "FAILED", 0, []
        try:
            if not current():
                status = "REVOKED"
            else:
                status, count, items = _image(query, name) if image else _web(query, names, purpose)
                if not current():
                    status, count, items = "REVOKED", 0, []
        except brave.BraveImageSearchError as error:
            status = "RATE_LIMITED" if error.code == "provider_rate_limited" else "FAILED"
        except (http.client.HTTPException, OSError, ValueError, AttributeError, RecursionError):
            status = "FAILED"
        finally:
            finish = brave_budget.finish_image if image else brave_budget.finish_web
            finish(seat, status, started, len(items))
        calls.append(dict(purpose=purpose, status=status, elapsed_ms=brave_budget._elapsed(started),
                          hits=count, eligible=len(items)))
        if status not in ("FOUND", "EMPTY"):
            return result(status)
        covered.update(i["field"] for i in items)
        if display and items:
            if not current():
                return result("REVOKED")
            display(purpose, items)
    return result("DONE")
