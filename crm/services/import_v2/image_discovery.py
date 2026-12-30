"""Private, separately budgeted candidate discovery. Never download a candidate image here."""
from dataclasses import dataclass
import signal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Exists, F, OuterRef, Q

from crm.models import ImageReviewEvent, Organization, OrganizationImageSelection
from crm.services.images import brave, candidates, fetch, publication, safety_guards
from crm.services.images.discovery import import_kind, website_candidates
from . import enrichment, transient_image


WEB_OPERATION = 8
BRAVE_OPERATION = 9


class SvgOnly(Exception):
    """The official page contained SVG but no suitable raster candidates."""


@dataclass(frozen=True)
class DiscoveryContext:
    keep: dict
    known_sites: dict
    network_status: str
    brave_available: bool


def _actor_identity(match):
    if match["outcome"] == "IDENTITY_CONTEXT":
        return next((target["id"] for target in match["data"]["targets"] if "ORGANIZATION_NUMBER" in target["signals"]), None)
    return None


def context(matches, *, tenant_id, domain_id, actor_id):
    from .image_preparation import ImagePreparationError

    identities = {identity for match in matches.values() if (identity := _actor_identity(match)) is not None}
    from crm.services.organization_archive import unavailable_ids
    identities -= set(unavailable_ids(tenant_id).values_list("organization_id", flat=True))
    approvals = publication._actor_image_approval_events(tenant_id=tenant_id, organization_id=OuterRef("organization_id"),
        selection_id=OuterRef("pk"), revision=OuterRef("revision"), rendition_set_id=OuterRef("rendition_set_id"))
    locked = OrganizationImageSelection.objects.filter(
        Exists(approvals), organization_id__in=identities, status="active", tenant_id=tenant_id, selection_kind="asset",
        organization__sharing_domain_id=domain_id, organization__image_home__assignment__tenant_id=tenant_id,
        organization__image_home__assignment__organization_id=F("organization_id"),
    ).values_list("organization_id", "pk", "revision")
    keep = {pk:dict(organization_id=pk, selection_id=selection_id, selection_revision=revision)
            for pk, selection_id, revision in locked}
    if settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is not True:
        return DiscoveryContext(keep, {}, "DISABLED", False)
    try:
        transient_image.root()
    except ImagePreparationError:
        return DiscoveryContext(keep, {}, "TRANSIENT_UNAVAILABLE", False)
    actor = get_user_model().objects.filter(pk=actor_id,is_active=True).first()
    can_brave = bool(actor and brave.brave_user_allowed(actor) and settings.BRAVE_IMAGE_SEARCH_API_KEY)
    known_sites = {
        pk: (enrichment.official_root(url), str(stamp))
        for pk, url, stamp in Organization.objects.filter(
            Q(tenant_assignments__tenant_id=tenant_id) | Q(is_published=True),
            pk__in=identities, sharing_domain_id=domain_id,
        ).distinct().values_list("pk", "website_url", "canonical_write_stamp")
    }
    return DiscoveryContext(keep, known_sites, "AVAILABLE", can_brave)


def plan(candidate, match, discovery, registration=None, *, private_terms=frozenset(), planned_images=None, actor_basis=True):
    identity = _actor_identity(match)
    keep = discovery.keep.get(identity)
    if discovery.network_status != "AVAILABLE":
        return ("CHECK_KEEP", keep) if keep else (discovery.network_status, {})
    if not actor_basis:
        return ("CHECK_KEEP", keep) if keep else ("NO_BASIS", {})
    fields = candidate["fields"]
    website = enrichment.official_root(fields.get("website"))
    corroborated = [hit for hit in match["data"]["targets"] if "WEBSITE_DOMAIN" in hit["signals"]
                    and {"NAME", "ORGANIZATION_NUMBER"}.intersection(hit["signals"]) and not hit.get("conflicts")]
    root = website if len(corroborated) == 1 and match["outcome"] in {"PROBABLE", "IDENTITY_CONTEXT"} else ""
    data = {"official_root": root}
    if root:
        data["known_site"] = {key: corroborated[0][key] for key in ("id", "stamp")}
    elif not fields.get("website") and identity in discovery.known_sites:
        known_root, current_stamp = discovery.known_sites[identity]
        matched = next(target for target in match["data"]["targets"] if target["id"] == identity)
        if known_root and current_stamp == matched["stamp"] and not matched.get("conflicts"):
            root = known_root
            data["official_root"] = root
            data["known_site"] = {"id": identity, "stamp": current_stamp, "requires_visibility": True}
    if (not root and registration and not candidate["problems"]
            and match["outcome"] in {"NO_MATCH", "IDENTITY_CONTEXT", "PROBABLE"}
            and not match["data"].get("targets_truncated")):
        from .matching import normalized_name, organization_number
        source = registration.data.get("values", {})
        site = enrichment.official_root(source.get("official_website"))
        if (site and source.get("organization_number") and source["organization_number"] == organization_number(fields.get("org_number"))
                and source.get("official_name") and normalized_name(source["official_name"]) == normalized_name(fields.get("name"))
                and not any(hit.get("conflicts") for hit in match["data"]["targets"])):
            data.update(official_root=site, register_result=registration.pk)
    if discovery.brave_available and not candidate["problems"] and isinstance(fields.get("name"), str):
        from .site_search import private_overlap
        try:
            query = brave._validate_query(fields["name"])
        except brave.BraveImageSearchError:
            pass
        else:
            if len(query) <= 160 and not private_overlap(private_terms, query):
                from .matching import normalized_name, organization_number
                # Charge the opt-in manual budget and any automatic fallback
                # to one row only. Never assign another row's results to it.
                keys = {("name", normalized_name(query))}
                number = organization_number(fields.get("org_number"))
                if number:
                    keys.add(("number", number))
                if identity is not None:
                    keys.add(("actor", identity))
                if planned_images is None or planned_images.isdisjoint(keys):
                    data.update(brave_available=True, brave_name_checked=True)
                if planned_images is not None:
                    planned_images.update(keys)
    if keep:
        return "CHECK_KEEP", keep | data
    return ("PLANNED" if lookup_operation(data) else "NO_BASIS"), data


def lookup_operation(plan):
    if plan.get("official_root"):
        return WEB_OPERATION
    if plan.get("brave_available"):
        return BRAVE_OPERATION
    return None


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


def official_image_lookup(url, name=""):
    page = fetch.fetch_external_resource(url, expected="html", max_bytes=candidates.MAX_DISCOVERY_HTML_BYTES,
                                         max_redirects=1, canonical_site_only=True)
    ranked, has_svg = website_candidates(page.final_url, page.body, name, import_review=True)
    if has_svg and not ranked:
        raise SvgOnly
    hits = []
    for image in ranked:
        source_type = (ImageReviewEvent.SourceType.OPEN_GRAPH if image.source in {"og:image", "twitter:image"}
                       else ImageReviewEvent.SourceType.WEBSITE_IMAGE)
        hits.append(dict(url=image.url, page=page.final_url, source_type=source_type, provider="OFFICIAL",
                         suggested_kind=import_kind(image)))
    return hits


def brave_image_lookup(query, leader_id, actor_name=None):
    actor = get_user_model().objects.filter(pk=leader_id, is_active=True).first()
    if not actor or not brave.brave_user_allowed(actor):
        return None
    images = brave.search_brave_images(query, actor=actor)
    name = actor_name or query
    ranked = brave.rank_for_actor(images, name, import_review=True)
    return [dict(url=image.image_url, preview=image.thumbnail_url, source_type=ImageReviewEvent.SourceType.BRAVE_IMAGE_SEARCH,
                 provider="BRAVE", suggested_kind=brave.suggestion(image, name, import_review=True), domain=image.source_domain)
            for image in ranked[:6]]


def invoke(provider, *, slot, argument):
    previous = signal.signal(signal.SIGALRM, enrichment._timeout)
    signal.setitimer(signal.ITIMER_REAL, enrichment.TIMEOUT[provider])
    try:
        if slot == WEB_OPERATION:
            hits = official_image_lookup(argument["website"], argument.get("name", ""))
        else:
            hits = brave_image_lookup(argument["name"], argument["actor_id"])
        if hits is None:
            return "DISABLED", []
        return ("FOUND" if hits else "NO_RESULT"), hits
    except SvgOnly:
        return "SVG_ONLY", []
    except enrichment.ProviderTimeout:
        return "RETRYABLE_ERROR", []
    except brave.BraveImageSearchError as error:
        return ("RATE_LIMITED" if error.code == "provider_rate_limited" else "PROVIDER_ERROR"), []
    except fetch.SecureImageFetchError as error:
        if error.http_status in enrichment.RETRY_HTTP or error.code in enrichment.RETRY_TRANSPORT:
            return "RETRYABLE_ERROR", []
        if error.http_status == 404:
            return "NOT_FOUND", []
        return "PROVIDER_ERROR", []
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
