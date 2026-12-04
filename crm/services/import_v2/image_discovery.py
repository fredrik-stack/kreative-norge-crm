"""Private, separately budgeted candidate discovery. Never download a candidate image here."""
import signal

from django.conf import settings
from django.contrib.auth import get_user_model

from crm.models import ImageReviewEvent, OrganizationImageHome, OrganizationImageSelection
from crm.services.images import brave, candidates, fetch, publication, safety_guards
from crm.services.open_graph import MetaParser
from . import enrichment, transient_image


WEB_OPERATION = 8
BRAVE_OPERATION = 9


def plan(candidate, match, *, tenant_id, domain_id, actor_id):
    from .image_preparation import ImagePreparationError

    identity = next((target for target in match["data"]["targets"] if "ORGANIZATION_NUMBER" in target["signals"]), None)
    if match["outcome"] != "IDENTITY_CONTEXT":
        identity = None
    if identity:
        home = OrganizationImageHome.objects.filter(organization_id=identity["id"], organization__sharing_domain_id=domain_id,
                                                   assignment__tenant_id=tenant_id, assignment__organization_id=identity["id"]).first()
        if home:
            selection = OrganizationImageSelection.objects.filter(organization_id=identity["id"], status="active", tenant_id=tenant_id,
                                                                  selection_kind="asset").select_related("rendition_set__asset").first()
            if selection and publication._has_actor_image_approval(selection):
                return "CHECK_KEEP", {"organization_id": identity["id"], "selection_id": selection.pk, "selection_revision": selection.revision}
    if settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is not True:
        return "DISABLED", {}
    try:
        transient_image.root()
    except ImagePreparationError:
        return "TRANSIENT_UNAVAILABLE", {}
    fields = candidate["fields"]
    website = enrichment.official_root(fields.get("website"))
    corroborated = [hit for hit in match["data"]["targets"] if "WEBSITE_DOMAIN" in hit["signals"]
                    and {"NAME", "ORGANIZATION_NUMBER"}.intersection(hit["signals"]) and not hit.get("conflicts")]
    root = website if len(corroborated) == 1 and match["outcome"] in {"PROBABLE", "IDENTITY_CONTEXT"} else ""
    actor = get_user_model().objects.filter(pk=actor_id, is_active=True).first()
    can_brave = bool(actor and brave.brave_user_allowed(actor) and settings.BRAVE_IMAGE_SEARCH_API_KEY)
    data = {"official_root": root}
    if root:
        data["known_site"] = {key: corroborated[0][key] for key in ("id", "stamp")}
    if can_brave and not candidate["problems"] and isinstance(fields.get("name"), str):
        data["brave_available"] = True
    return ("PLANNED" if root or data.get("brave_available") else "NO_BASIS"), data


def verify_keep(data, tenant_id):
    selection = OrganizationImageSelection.objects.filter(pk=data["selection_id"], revision=data["selection_revision"],
                                                           status="active", tenant_id=tenant_id).select_related("rendition_set__asset").first()
    if not selection or not publication._has_actor_image_approval(selection):
        return "NO_BASIS"
    try:
        safety_guards.require_source_checksum_allowed(tenant_id=tenant_id, source_checksum_sha256=selection.rendition_set.asset.checksum_sha256)
    except safety_guards.ImageSourceChecksumDenied:
        return "IMAGE_DENIED"
    except safety_guards.ImageSafetyGuardUnavailable:
        return "SAFETY_UNAVAILABLE"
    return "KEEP_AVAILABLE"


def official_image_lookup(url):
    page = fetch.fetch_external_resource(url, expected="html", max_bytes=candidates.MAX_DISCOVERY_HTML_BYTES, max_redirects=0)
    parser = MetaParser()
    parser.feed(page.body.decode("utf-8", errors="replace"))
    hits = []
    for image in parser.image_candidates:
        if image.source not in {"og:image", "twitter:image"}:
            continue
        url = candidates._normalized_candidate_url(page.final_url, image.url)
        if url and all(hit["url"] != url for hit in hits):
            hits.append(dict(url=url, page=page.final_url, source_type=ImageReviewEvent.SourceType.OPEN_GRAPH, provider="OFFICIAL"))
            if len(hits) == 6:
                break
    return hits


def brave_image_lookup(query, leader_id):
    actor = get_user_model().objects.filter(pk=leader_id, is_active=True).first()
    if not actor or not brave.brave_user_allowed(actor):
        return None
    images = brave.search_brave_images(query, actor=actor)
    return [dict(url=image.image_url, source_type=ImageReviewEvent.SourceType.BRAVE_IMAGE_SEARCH, provider="BRAVE")
            for image in images[:6]]


def invoke(provider, *, slot, argument):
    previous = signal.signal(signal.SIGALRM, enrichment._timeout)
    signal.setitimer(signal.ITIMER_REAL, enrichment.TIMEOUT[provider])
    try:
        if slot == WEB_OPERATION:
            hits = official_image_lookup(argument["website"])
        else:
            hits = brave_image_lookup(argument["name"], argument["actor_id"])
        if hits is None:
            return "DISABLED", []
        return ("FOUND" if hits else "NO_RESULT"), hits
    except enrichment.ProviderTimeout:
        return "RETRYABLE_ERROR", []
    except brave.BraveImageSearchError as error:
        status = "RETRYABLE_ERROR" if error.code in {"provider_timeout", "provider_unavailable", "provider_rate_limited"} else "PROVIDER_ERROR"
        return status, []
    except fetch.SecureImageFetchError as error:
        if error.http_status in enrichment.RETRY_HTTP or error.code in enrichment.RETRY_TRANSPORT:
            return "RETRYABLE_ERROR", []
        if error.http_status == 404:
            return "NOT_FOUND", []
        return "PROVIDER_ERROR", []
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
