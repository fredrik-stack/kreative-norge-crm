from __future__ import annotations

from dataclasses import dataclass, field, replace
import http.client
import json
import re
import socket
import ssl
import time
from typing import Callable
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model

from crm.models import Organization, OrganizationPerson

from .fetch import SecureImageFetchError, normalize_external_url
from .discovery import UNRELATED, _tokens, best_pair_first, campaign_hint, classify, image_key, suitability
from crm.services.open_graph import ImageCandidate


BRAVE_API_HOST = "api.search.brave.com"
BRAVE_API_PATH = "/res/v1/images/search"
BRAVE_RESULT_COUNT = 200
BRAVE_RESPONSE_MAX_BYTES = 2 * 1024 * 1024
BRAVE_TIMEOUT_SECONDS = 10.0
MAX_QUERY_LENGTH = 400
MAX_QUERY_WORDS = 50

QUERY_SOURCE_ORGANIZATION = "organization_name"
QUERY_SOURCE_MUNICIPALITY = "municipality"
QUERY_SOURCE_CATEGORY = "category"
QUERY_SOURCE_PERSON = "person"
QUERY_SOURCE_MANUAL_EDIT = "manual_edit"


class BraveImageSearchError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class BraveSearchContext:
    suggested_query: str
    query_sources: tuple[str, ...]
    municipalities: tuple[str, ...]
    categories: tuple[dict[str, object], ...]
    people: tuple[dict[str, object], ...]


@dataclass(frozen=True, slots=True)
class PreparedBraveQuery:
    query: str
    query_sources: tuple[str, ...]
    selected_municipality: str | None
    selected_category: str | None
    selected_person: str | None


@dataclass(frozen=True, slots=True)
class BraveImageResult:
    image_url: str | None
    thumbnail_url: str | None
    source_page_url: str | None
    source_domain: str | None
    title: str | None
    publisher: str | None
    width: int | None
    height: int | None
    provider_index: int
    campaign_hint: bool = field(default=False, compare=False, repr=False)


BraveTransport = Callable[[str, dict[str, str], float], tuple[int, str, bytes]]


def brave_user_allowed(actor) -> bool:
    owner_id = getattr(settings, "BRAVE_IMAGE_SEARCH_USER_ID", None)
    return bool(
        type(owner_id) is int and owner_id > 0
        and actor is not None and getattr(actor, "is_authenticated", False)
        and actor.pk == owner_id
        and get_user_model().objects.filter(pk=owner_id, is_active=True).exists()
    )


def require_brave_user(actor) -> None:
    if not brave_user_allowed(actor):
        raise BraveImageSearchError("brave_not_authorized", "Bildesøk er begrenset til prosjekteierens autoriserte konto.")


def search_brave_images(query, *, actor=None, transport=None):
    from crm.services import brave_budget
    require_brave_user(actor)
    exact = _validate_query(query)
    if not str(settings.BRAVE_IMAGE_SEARCH_API_KEY or "").strip():
        raise BraveImageSearchError("brave_not_configured", "Bildesøk er ikke konfigurert i dette miljøet.")
    seat = brave_budget.reserve_image()
    started = time.monotonic()
    try:
        hits = _search_brave_images(exact, transport=transport or _default_transport)
    except BraveImageSearchError as error:
        outcome = "RATE_LIMITED" if error.code == "provider_rate_limited" else "FAILED"
        brave_budget.finish_image(seat, outcome, started)
        raise
    brave_budget.finish_image(seat, "FOUND" if hits else "EMPTY", started, len(hits))
    return hits


def _default_transport(
    path: str,
    headers: dict[str, str],
    timeout: float,
) -> tuple[int, str, bytes]:
    connection = http.client.HTTPSConnection(
        BRAVE_API_HOST,
        port=443,
        timeout=timeout,
        context=ssl.create_default_context(),
    )
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        content_type = (response.getheader("Content-Type") or "").split(";", 1)[0].strip().casefold()
        content_length = response.getheader("Content-Length")
        if content_length:
            try:
                declared_size = int(content_length)
            except ValueError as error:
                raise BraveImageSearchError(
                    "provider_malformed",
                    "Bildesøket returnerte en ugyldig respons.",
                ) from error
            if declared_size < 0 or declared_size > BRAVE_RESPONSE_MAX_BYTES:
                raise BraveImageSearchError(
                    "provider_malformed",
                    "Bildesøket returnerte en for stor respons.",
                )
        body = response.read(BRAVE_RESPONSE_MAX_BYTES + 1)
        if len(body) > BRAVE_RESPONSE_MAX_BYTES:
            raise BraveImageSearchError(
                "provider_malformed",
                "Bildesøket returnerte en for stor respons.",
            )
        return response.status, content_type, body
    finally:
        connection.close()


def _clean_optional_text(value: object, *, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split())
    if not cleaned:
        return None
    return cleaned[:max_length]


def _positive_int(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _safe_external_url(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return normalize_external_url(value)
    except SecureImageFetchError:
        return None


def parse_municipalities(value: str | None) -> tuple[str, ...]:
    if not isinstance(value, str):
        return ()
    results: list[str] = []
    seen: set[str] = set()
    for raw_part in value.split(","):
        municipality = " ".join(raw_part.split())
        normalized = municipality.casefold()
        if municipality and normalized not in seen:
            seen.add(normalized)
            results.append(municipality)
    return tuple(results)


def _validate_query(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BraveImageSearchError("invalid_query", "Søketeksten kan ikke være tom.")
    if len(value) > MAX_QUERY_LENGTH:
        raise BraveImageSearchError("invalid_query", "Søketeksten er for lang.")
    if len(value.split()) > MAX_QUERY_WORDS:
        raise BraveImageSearchError("invalid_query", "Søketeksten inneholder for mange ord.")
    if any(ord(character) < 32 and character not in {"\t"} for character in value):
        raise BraveImageSearchError("invalid_query", "Søketeksten inneholder ugyldige tegn.")
    if ("@" in value or re.search(r"(?i)\bkn[\W_]+eierprøve", value)
            or re.search(r"(?<!\d)(?:\d[\s.()-]*){8,}", value)):
        raise BraveImageSearchError("invalid_query", "Bruk bare offentlig aktørnavn og sted i bildesøket.")
    return value


def query_suggestions(organization: Organization) -> tuple[dict[str, str], ...]:
    """Visible, opt-in alternatives using only actor name/public social fields."""
    name = organization.name.strip()
    words = " ".join(word for word in name.split() if any(c.isalpha() for c in word)) or name
    suggestions = [
        {"label": "Eksakt navn", "query": '"' + name.replace('"', ' ') + '"'},
        {"label": "Navn med ord", "query": words},
        {"label": "Logo", "query": words + " logo"},
        {"label": "Profilbilde", "query": words + " profilbilde"},
    ]
    for field, label in (("facebook_url", "Kjent Facebook-profil"), ("instagram_url", "Kjent Instagram-profil")):
        value = getattr(organization, field, None)
        if value:
            try:
                url = urlsplit(normalize_external_url(value))
                # Discard query/fragment; never send a token-bearing URL/refinement.
                domain = "facebook.com" if field == "facebook_url" else "instagram.com"
                host = (url.hostname or "").lower().rstrip(".")
                if (host == domain or host.endswith("." + domain)) and url.path.strip("/"):
                    suggestions.append({"label": label, "query": words + " " + url.netloc + url.path})
            except (SecureImageFetchError, ValueError):
                pass
    seen = set()
    unique = []
    for item in suggestions:
        query = item["query"]
        if query.strip() and len(query) <= MAX_QUERY_LENGTH and len(query.split()) <= MAX_QUERY_WORDS and query not in seen:
            seen.add(query)
            unique.append(item)
    return tuple(unique)


def search_municipalities(organization):
    # Draft and legacy free text on shared profiles have no public place
    # decision attached. Do not send either as an automatic refinement.
    if not organization.pk or organization.sharing_domain_id:
        return ()
    return parse_municipalities(organization.municipalities)


def build_search_context(organization: Organization,*,include_people: bool = True) -> BraveSearchContext:
    municipalities = search_municipalities(organization)
    suggested_parts = [organization.name]
    query_sources = [QUERY_SOURCE_ORGANIZATION]
    if len(municipalities) == 1:
        suggested_parts.append(municipalities[0])
        query_sources.append(QUERY_SOURCE_MUNICIPALITY)

    categories = tuple(
        {"id": category.pk, "name": category.name}
        for category in organization.categories.all().order_by("name", "pk")
    ) if organization.pk else ()
    people = tuple(
        {"id": link.person_id, "name": link.person.full_name}
        for link in organization.org_people.filter(status="ACTIVE")
        .select_related("person")
        .order_by("person__full_name", "person_id")
    ) if include_people else ()
    return BraveSearchContext(
        suggested_query=" ".join(suggested_parts),
        query_sources=tuple(query_sources),
        municipalities=municipalities,
        categories=categories,
        people=people,
    )


def prepare_search_query(
    organization: Organization,
    *,
    query: object,
    municipality: object = None,
    category_id: object = None,
    person_id: object = None,
    query_edited: bool = False,
) -> PreparedBraveQuery:
    exact_query = _validate_query(query)
    if query_edited:
        refinements = (municipality, category_id, person_id)
        if any(value is not None and value != "" for value in refinements):
            raise BraveImageSearchError(
                "invalid_refinement",
                "Manuelt redigerte søk kan ikke ha skjulte strukturerte tillegg.",
            )
        return PreparedBraveQuery(
            query=exact_query,
            query_sources=(QUERY_SOURCE_MANUAL_EDIT,),
            selected_municipality=None,
            selected_category=None,
            selected_person=None,
        )

    municipalities = search_municipalities(organization)

    selected_municipality = None
    if municipality is not None and municipality != "":
        if not isinstance(municipality, str):
            raise BraveImageSearchError("invalid_refinement", "Valgt kommune er ugyldig.")
        municipality_by_key = {item.casefold(): item for item in municipalities}
        selected_municipality = municipality_by_key.get(municipality.strip().casefold())
        if selected_municipality is None:
            raise BraveImageSearchError(
                "invalid_refinement",
                "Valgt kommune finnes ikke på aktøren.",
            )
    elif not query_edited and len(municipalities) == 1:
        selected_municipality = municipalities[0]

    selected_category = None
    if category_id is not None and category_id != "":
        if isinstance(category_id, bool):
            raise BraveImageSearchError("invalid_refinement", "Valgt kategori er ugyldig.")
        try:
            category_pk = int(category_id)
        except (TypeError, ValueError) as error:
            raise BraveImageSearchError("invalid_refinement", "Valgt kategori er ugyldig.") from error
        category = organization.categories.filter(pk=category_pk).first()
        if category is None:
            raise BraveImageSearchError(
                "invalid_refinement",
                "Valgt kategori finnes ikke på aktøren.",
            )
        selected_category = category.name

    selected_person = None
    if person_id is not None and person_id != "":
        if isinstance(person_id, bool):
            raise BraveImageSearchError("invalid_refinement", "Valgt person er ugyldig.")
        try:
            person_pk = int(person_id)
        except (TypeError, ValueError) as error:
            raise BraveImageSearchError("invalid_refinement", "Valgt person er ugyldig.") from error
        link = (
            OrganizationPerson.objects.filter(
                organization=organization,
                tenant_id=organization.tenant_id,
                person_id=person_pk,
                status="ACTIVE",
            )
            .select_related("person")
            .first()
        )
        if link is None:
            raise BraveImageSearchError(
                "invalid_refinement",
                "Valgt person er ikke aktivt tilknyttet aktøren.",
            )
        selected_person = link.person.full_name

    expected_parts = [organization.name]
    query_sources = [QUERY_SOURCE_ORGANIZATION]
    if selected_municipality:
        expected_parts.append(selected_municipality)
        query_sources.append(QUERY_SOURCE_MUNICIPALITY)
    if selected_category:
        expected_parts.append(selected_category)
        query_sources.append(QUERY_SOURCE_CATEGORY)
    if selected_person:
        expected_parts.append(selected_person)
        query_sources.append(QUERY_SOURCE_PERSON)
    expected_query = " ".join(expected_parts)
    if exact_query != expected_query:
        raise BraveImageSearchError(
            "query_mismatch",
            "Søketeksten må markeres som redigert når den avviker fra forslaget.",
        )

    return PreparedBraveQuery(
        query=exact_query,
        query_sources=tuple(query_sources),
        selected_municipality=selected_municipality,
        selected_category=selected_category,
        selected_person=selected_person,
    )


def _parse_result(item: object, provider_index: int) -> BraveImageResult | None:
    if not isinstance(item, dict):
        return None
    properties = item.get("properties") if isinstance(item.get("properties"), dict) else {}
    thumbnail = item.get("thumbnail") if isinstance(item.get("thumbnail"), dict) else {}
    meta_url = item.get("meta_url") if isinstance(item.get("meta_url"), dict) else {}

    image_url = _safe_external_url(properties.get("url"))
    if image_url is None:
        return None
    source_page_url = _safe_external_url(item.get("url"))
    source_domain = _clean_optional_text(meta_url.get("hostname"), max_length=255)
    if source_domain:
        source_domain = source_domain.rstrip(".").casefold()
        if any(character.isspace() for character in source_domain):
            source_domain = None
    if source_domain is None and source_page_url:
        source_domain = urlsplit(source_page_url).hostname
    return BraveImageResult(
        image_url=image_url,
        thumbnail_url=_safe_external_url(thumbnail.get("src")),
        source_page_url=source_page_url,
        source_domain=source_domain,
        title=_clean_optional_text(item.get("title"), max_length=500),
        publisher=_clean_optional_text(item.get("source"), max_length=255),
        width=_positive_int(properties.get("width")),
        height=_positive_int(properties.get("height")),
        provider_index=provider_index,
    )


def _search_brave_images(
    query: str,
    *,
    transport: BraveTransport = _default_transport,
) -> tuple[BraveImageResult, ...]:
    exact_query = _validate_query(query)
    api_key = str(getattr(settings, "BRAVE_IMAGE_SEARCH_API_KEY", "") or "").strip()
    if not api_key:
        raise BraveImageSearchError(
            "brave_not_configured",
            "Bildesøk er ikke konfigurert i dette miljøet.",
        )

    parameters = urlencode(
        {
            "q": exact_query,
            "country": "NO",
            "search_lang": "nb",
            "safesearch": "strict",
            "spellcheck": "false",
            "count": str(BRAVE_RESULT_COUNT),
        }
    )
    path = f"{BRAVE_API_PATH}?{parameters}"
    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "identity",
        "User-Agent": "KreativeNorgeImageSearch/1.0",
        "X-Subscription-Token": api_key,
    }
    try:
        status_code, content_type, body = transport(path, headers, BRAVE_TIMEOUT_SECONDS)
    except BraveImageSearchError:
        raise
    except (TimeoutError, socket.timeout) as error:
        raise BraveImageSearchError(
            "provider_timeout",
            "Bildesøket brukte for lang tid.",
        ) from error
    except (http.client.HTTPException, OSError, ssl.SSLError) as error:
        raise BraveImageSearchError(
            "provider_unavailable",
            "Bildesøket er midlertidig utilgjengelig.",
        ) from error

    if status_code == 429:
        raise BraveImageSearchError(
            "provider_rate_limited",
            "Bildesøket har nådd en midlertidig grense.",
        )
    if status_code < 200 or status_code >= 300:
        raise BraveImageSearchError(
            "provider_unavailable",
            "Bildesøket er midlertidig utilgjengelig.",
        )
    if content_type != "application/json":
        raise BraveImageSearchError(
            "provider_malformed",
            "Bildesøket returnerte en ugyldig respons.",
        )
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BraveImageSearchError(
            "provider_malformed",
            "Bildesøket returnerte en ugyldig respons.",
        ) from error
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise BraveImageSearchError(
            "provider_malformed",
            "Bildesøket returnerte en ugyldig respons.",
        )

    results: list[BraveImageResult] = []
    seen: set[str] = set()
    campaigns = set()
    for provider_index, raw_result in enumerate(payload["results"]):
        result = _parse_result(raw_result, provider_index)
        if result is None or result.image_url is None:
            continue
        if campaign_hint(result.image_url, result.title):
            campaigns.add(image_key(result.image_url))
        if result.image_url in seen:
            continue
        seen.add(result.image_url)
        results.append(result)
        if len(results) == BRAVE_RESULT_COUNT:
            break
    return tuple(replace(item, campaign_hint=True) if image_key(item.image_url) in campaigns else item
                 for item in results)


def brave_kind(result: BraveImageResult, *, import_review=False) -> str | None:
    if not result.image_url:
        return None
    if import_review and (result.campaign_hint or campaign_hint(result.image_url, result.title)):
        return None
    return classify(ImageCandidate(result.image_url, "brave", result.width, result.height, result.title))


def rank_brave_results(
    results: tuple[BraveImageResult, ...],
    *,
    organization: Organization,
    prepared_query: PreparedBraveQuery,
) -> tuple[BraveImageResult, ...]:
    return rank_for_actor(results, organization.name, registered_domain(organization), prepared_query)


def registered_domain(organization):
    if not organization.pk or not organization.website_url:
        return ""
    try:
        return urlsplit(normalize_external_url(organization.website_url)).hostname or ""
    except (SecureImageFetchError, ValueError):
        return ""


def _identity(result, name, official_domain):
    """Never infer an actor match from the shared type of business alone."""
    host = (result.source_domain or "").casefold().removeprefix("www.")
    if official_domain and host == official_domain.casefold().removeprefix("www."):
        return 3
    words = _tokens(name).split()
    if len(words) > 1 and words[-1] in ("as", "asa", "sa"):
        words.pop()
    key = "".join(words)
    if len(key) < 3:
        return 0
    title = _tokens(result.title or "")
    if " " + " ".join(words) + " " in " " + title + " ":
        return 2
    # Do not count a search term repeated in a referring page's query string.
    for part in (title, result.publisher, host, urlsplit(result.image_url or "").path,
                 urlsplit(result.source_page_url or "").path):
        if part and len(key) >= 6 and re.search(r"\b" + " *".join(key) + r"\b", _tokens(part)):
            return 1
    return 0


def suggestion(result, name, official_domain="", *, import_review=False):
    return brave_kind(result, import_review=import_review) if _identity(result, name, official_domain) else None


def rank_for_actor(results, name, official_domain="", prepared_query=None, *, import_review=False):
    refinements = () if prepared_query is None else tuple(
        value.casefold() for value in (
            prepared_query.selected_municipality, prepared_query.selected_category,
            prepared_query.selected_person,
        ) if value
    )
    def rank(result):
        searchable = " ".join(value for value in (result.title, result.publisher) if value).casefold()
        return (
            _identity(result, name, official_domain),
            sum(1 for refinement in refinements if refinement in searchable),
            suitability(searchable + " " + urlsplit(result.image_url or "").path,
                        result.width, result.height) if import_review else 0,
            -result.provider_index,
        )

    seen, known, uncertain = set(), [], []
    ordered = sorted(results, key=rank, reverse=True)
    campaigns = {image_key(i.image_url) for i in ordered
                 if i.image_url and (i.campaign_hint or campaign_hint(i.image_url, i.title))} if import_review else set()
    for result in ordered:
        kind = brave_kind(result)
        if not kind:
            continue
        identified = _identity(result, name, official_domain)
        if kind == "logo" and (not identified or UNRELATED.search(_tokens(urlsplit(result.source_page_url or "").path))):
            continue
        key = image_key(result.image_url)
        if key in seen:
            continue
        seen.add(key)
        if key in campaigns:
            uncertain.append(replace(result, campaign_hint=True))
        else:
            (known if identified else uncertain).append(result)
    return tuple(best_pair_first(known, brave_kind) + uncertain)
