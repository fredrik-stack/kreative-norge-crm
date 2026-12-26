"""One PUBLIC tag source. Legacy compatibility remains the default.

Target reads share one READ ONLY snapshot; image projection and public contact
rules remain in their existing implementations. No private overlays are read.
"""
from contextvars import ContextVar

from django.conf import settings
from django.db import connection, transaction, DatabaseError
from django.db.models import Exists, F, OuterRef, Prefetch, Q
from django.http import JsonResponse

from crm.models import (
    Organization, OrganizationPerson, OrganizationTenantAssignment, PersonContact,
    SharedEditorialTag, SharedOrganizationTag, SharingDomainAuthority,
)


class PublicProjectionUnavailable(Exception):
    pass


_mode = ContextVar("canonical_public_target", default=None)


def target_mode():
    mode = _mode.get()
    if mode is not None:
        return mode
    # A direct serializer/query caller cannot silently bypass the HTTP boundary.
    if settings.CANONICAL_PUBLIC_PROJECTION_ENABLED is True or SharingDomainAuthority.objects.exists():
        raise PublicProjectionUnavailable()
    return False


def unavailable():
    response = JsonResponse({"code": "canonical_public_unavailable"}, status=503)
    response["Cache-Control"] = "no-store, max-age=0"
    return response


def _validate_target():
    if not SharingDomainAuthority.objects.exists():
        raise PublicProjectionUnavailable()
    assignments = OrganizationTenantAssignment.objects.filter(
        organization_id=OuterRef("pk"), tenant__sharing_domain_id=OuterRef("sharing_domain_id"),
    )
    invalid = Organization.objects.filter(is_published=True).annotate(
        _assigned=Exists(assignments),
    ).filter(Q(sharing_domain__sharingdomainauthority__isnull=True) | Q(_assigned=False))
    if invalid.exists():
        raise PublicProjectionUnavailable()


def serve_public(request,get_response):
    from crm.services import place_public
    token=place_public._mode.set(settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True)
    cache_token=place_public._cache.set({'authority':{},'projections':{}})
    try:return _serve_public_context(request,get_response)
    finally:
        place_public._mode.reset(token);place_public._cache.reset(cache_token)


def _serve_public_context(request,get_response):
    from crm.services import contact_public
    from crm.models import ContactDomainAuthority
    from crm.models import PlaceDomainAuthority
    if (settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True and settings.CANONICAL_PUBLIC_PROJECTION_ENABLED is not True) or (settings.STRUCTURED_PLACE_PUBLIC_ENABLED is not True and PlaceDomainAuthority.objects.exists()):return unavailable()
    contacts_enabled=settings.CONTACT_PUBLIC_PROJECTION_ENABLED is True
    if (contacts_enabled and settings.CANONICAL_PUBLIC_PROJECTION_ENABLED is not True) or (not contacts_enabled and ContactDomainAuthority.objects.exists()):return unavailable()
    token=contact_public._mode.set(contacts_enabled)
    try:return _serve_public(request,get_response)
    finally:contact_public._mode.reset(token)


def _serve_public(request, get_response):
    """Activation drains legacy requests before recording authority and flags.

    With a marker, flag rollback never reopens a legacy reader. Target rendering
    is eager inside a single PostgreSQL snapshot, including HTML/template reads.
    """
    enabled = settings.CANONICAL_PUBLIC_PROJECTION_ENABLED is True
    contacts_enabled = settings.CONTACT_PUBLIC_PROJECTION_ENABLED is True
    if not enabled:
        if SharingDomainAuthority.objects.exists():
            return unavailable()
        token = _mode.set(False)
        try:
            return get_response(request)
        finally:
            _mode.reset(token)
    if connection.vendor != "postgresql" or connection.in_atomic_block or not connection.get_autocommit():
        return unavailable()
    try:
        with transaction.atomic(durable=True):
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                cursor.execute("SET LOCAL lock_timeout='2s'")
                cursor.execute("SET LOCAL statement_timeout='30s'")
            _validate_target()
            if contacts_enabled:
                from crm.services.contact_public import validate_target
                validate_target()
            token = _mode.set(True)
            try:
                response = get_response(request)
                if getattr(response, "streaming", False):
                    raise PublicProjectionUnavailable()
                if hasattr(response, "render") and not response.is_rendered:
                    response.render()
                response["Cache-Control"] = "no-store, max-age=0"
                return response
            finally:
                _mode.reset(token)
    except (PublicProjectionUnavailable, DatabaseError):
        return unavailable()


def prefetch_tags(queryset):
    from crm.services.place_public import prefetch_actors
    queryset=prefetch_actors(queryset)
    if not target_mode():
        return queryset.prefetch_related("tags")
    links = SharedOrganizationTag.objects.filter(
        tag__sharing_domain_id=F("organization__sharing_domain_id"),
    ).select_related("tag").order_by("tag__name", "tag_id")
    return queryset.prefetch_related(Prefetch(
        "sharedorganizationtag_set", queryset=links, to_attr="_canonical_public_tag_links",
    ))


def public_tags(actor):
    if not target_mode():
        return actor.tags.all()
    links = getattr(actor, "_canonical_public_tag_links", None)
    if links is None:
        raise PublicProjectionUnavailable()
    return [link.tag for link in links]


def public_tag_catalog():
    if not target_mode():
        raise PublicProjectionUnavailable()
    return SharedEditorialTag.objects.filter(
        sharedorganizationtag__organization__is_published=True,
        sharedorganizationtag__organization__sharing_domain_id=F("sharing_domain_id"),
    ).distinct().order_by("name", "pk")


def target_public_people():
    """Existing ACTIVE/publish_person/is_public rules; fetch only public person fields."""
    rows=OrganizationPerson.objects.filter(status="ACTIVE", publish_person=True).select_related(
        "person",
    ).only(
        "pk", "organization_id", "person_id", "status", "publish_person", "role", "title", "sharing_domain_id", "person__sharing_domain_id",
        "person__id", "person__full_name", "person__title", "person__municipality",
    ).prefetch_related(Prefetch(
        "person__contacts", queryset=PersonContact.objects.filter(is_public=True).order_by("type", "value"),
    )).order_by("person__full_name", "person_id")
    from crm.services.place_public import prefetch_person_edges
    return prefetch_person_edges(rows)


def prefetch_site_people(queryset):
    if settings.CONTACT_PUBLIC_PROJECTION_ENABLED is True:
        from crm.services.contact_public import prefetch_people
        return prefetch_people(queryset)
    if not target_mode():
        return queryset.prefetch_related("org_people__person__contacts")
    return queryset.prefetch_related(Prefetch("org_people", queryset=target_public_people()))


def filter_public(queryset, params):
    """Identical target tag/search predicates for API and HTML. No note search."""
    query = (params.get("q") or "").strip()
    tag = (params.get("tag") or "").strip()
    category = (params.get("category") or "").strip()
    subcategory = (params.get("subcategory") or "").strip()
    relation = "sharedorganizationtag__tag" if target_mode() else "tags"
    if query:
        geography=Q(municipalities__icontains=query)
        if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True:
            from crm.services.place_public import search_predicate
            queryset,geography=search_predicate(queryset,query)
        names = Q(name__icontains=query) | Q(org_number__icontains=query) | geography | Q(description__icontains=query)
        names |= Q(categories__name__icontains=query) | Q(subcategories__name__icontains=query)
        names |= Q(**{relation + "__name__icontains": query})
        if target_mode():
            people = OrganizationPerson.objects.filter(
                organization_id=OuterRef("pk"), status="ACTIVE", publish_person=True,
                person__full_name__icontains=query,
            )
            queryset = queryset.annotate(_public_person_match=Exists(people))
            names |= Q(_public_person_match=True)
        else:
            names |= Q(org_people__publish_person=True, org_people__person__full_name__icontains=query)
        queryset = queryset.filter(names)
    if tag:
        queryset = queryset.filter(**{relation + "__slug": tag})
    if category:
        queryset = queryset.filter(Q(categories__slug=category) | Q(subcategories__category__slug=category))
    if subcategory:
        queryset = queryset.filter(subcategories__slug=subcategory)
    return queryset.distinct()
