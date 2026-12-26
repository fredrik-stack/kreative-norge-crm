from __future__ import annotations
from image_safety.timing import timed, span

from dataclasses import asdict, dataclass

from django.db.models import Prefetch, QuerySet
from django.urls import reverse

from crm.models import (
    Organization,
    OrganizationImageRelease,
    OrganizationImageSelection,
)

from .bridge_client import ImageSafetyBridgeClient, ImageSafetyBridgeError
from .home_scope import annotate_history,selection_scope_valid
from .public_urls import build_public_fallback_url, build_public_media_url
from .release_validation import (
    PublicReleaseMappingInvalid,
    PublicReleaseScopeInactive,
    validated_release_mappings,
)


@dataclass(frozen=True)
class PublicImageVariant:
    url: str
    width: int
    height: int


@dataclass(frozen=True)
class PublicImageProjection:
    kind: str
    alt_text: str
    credit: str | None
    square: PublicImageVariant
    landscape: PublicImageVariant | None = None
    share: PublicImageVariant | None = None

    def as_dict(self) -> dict[str, object]:
        data = asdict(self)
        for variant in ("landscape", "share"):
            if data[variant] is None:
                del data[variant]
        return data


@dataclass(frozen=True)
class PublicImageProjectionResult:
    projection: PublicImageProjection
    reason: str
    authorize_count: int = 0
    safety_cursor: int | None = None


_FALLBACK_DIMENSIONS = {
    "square": (512, 512),
    "landscape": (800, 450),
    "share": (1200, 630),
}


def prefetch_public_image_projection(queryset: QuerySet) -> QuerySet:
    """Prefetch all projection DB state in fixed queries for a catalog queryset."""

    releases = OrganizationImageRelease.objects.select_related(
        "tenant", "organization", "selection", "rendition_set__asset"
    ).defer("organization__note").prefetch_related("renditions__rendition")
    releases=annotate_history(releases,release=True)
    selections = OrganizationImageSelection.objects.filter(
        status=OrganizationImageSelection.Status.ACTIVE
    ).select_related("tenant", "organization", "rendition_set").defer("organization__note").prefetch_related(
        Prefetch("public_releases", queryset=releases, to_attr="_projection_releases")
    )
    selections=annotate_history(selections)
    return queryset.prefetch_related(
        Prefetch(
            "image_selections",
            queryset=selections,
            to_attr="_public_image_projection_selections",
        )
    )


def _fallback(reason: str, *, authorize_count: int = 0) -> PublicImageProjectionResult:
    variants = {
        variant: PublicImageVariant(
            url=build_public_fallback_url(variant),
            width=dimensions[0],
            height=dimensions[1],
        )
        for variant, dimensions in _FALLBACK_DIMENSIONS.items()
    }
    return PublicImageProjectionResult(
        projection=PublicImageProjection(
            kind="system_fallback",
            # Production fallback v1 is generic decoration, not actor content.
            alt_text="",
            credit=None,
            square=variants["square"],
            landscape=variants.get("landscape"),
            share=variants.get("share"),
        ),
        reason=reason,
        authorize_count=authorize_count,
    )


def _active_selections(
    organization: Organization,
) -> tuple[OrganizationImageSelection, ...]:
    prefetched = getattr(organization, "_public_image_projection_selections", None)
    if prefetched is not None:
        return tuple(prefetched)
    releases = OrganizationImageRelease.objects.select_related(
        "tenant", "organization", "selection", "rendition_set__asset"
    ).defer("organization__note").prefetch_related("renditions__rendition")
    releases=annotate_history(releases,release=True)
    return tuple(annotate_history(
        organization.image_selections.filter(
            status=OrganizationImageSelection.Status.ACTIVE
        )
        .select_related("tenant", "organization", "rendition_set")
        .defer("organization__note")
        .prefetch_related(
            Prefetch(
                "public_releases",
                queryset=releases,
                to_attr="_projection_releases",
            )
        )
    ))


def _selection_releases(
    selection: OrganizationImageSelection,
) -> tuple[OrganizationImageRelease, ...]:
    prefetched = getattr(selection, "_projection_releases", None)
    if prefetched is not None:
        return tuple(prefetched)
    return tuple(selection.public_releases.all())


def _projection_scope(organization: Organization, *, for_editor=False,private_tenant_id=None):
    """One shared DB/scope contract for individual and batched projection."""
    if not organization.is_published and not for_editor:
        return _fallback("organization_unpublished")

    selections = _active_selections(organization)
    if not selections:
        return _fallback("no_active_selection")
    if len(selections) != 1:
        return _fallback("selection_scope_mismatch")
    selection = selections[0]
    if (
        not selection_scope_valid(selection,organization)
        or selection.organization_id != organization.pk
    ):
        return _fallback("selection_scope_mismatch")
    if for_editor and not organization.is_published and selection.tenant_id!=(private_tenant_id if private_tenant_id is not None else organization.tenant_id):
        return _fallback("private_history_unavailable")
    if (
        selection.selection_kind
        == OrganizationImageSelection.SelectionKind.SYSTEM_FALLBACK
    ):
        return _fallback("selection_system_fallback")
    if selection.selection_kind != OrganizationImageSelection.SelectionKind.ASSET:
        return _fallback("selection_scope_mismatch")

    releases = _selection_releases(selection)
    if not releases:
        return _fallback("release_missing")
    if len(releases) != 1:
        return _fallback("release_mapping_invalid")
    release = releases[0]
    try:
        mappings = validated_release_mappings(release, require_published=not for_editor)
    except PublicReleaseScopeInactive:
        return _fallback("release_scope_inactive")
    except PublicReleaseMappingInvalid:
        return _fallback("release_mapping_invalid")

    return selection, release, mappings


def _authorization_payload(release, mapping, variant):
    return dict(
        release_id=str(release.release_id), tenant_id=release.tenant_id,
        organization_id=release.organization_id, variant=variant,
        public_storage_key=mapping.public_storage_key,
        artifact_checksum_sha256=mapping.artifact_checksum_sha256_snapshot,
        source_checksum_sha256=release.rendition_set.asset.checksum_sha256,
    )


@timed('projection')
def project_public_image(
    organization: Organization,
    *,
    bridge: ImageSafetyBridgeClient | None = None,
    for_editor: bool = False,
    managed_editor: bool = False,
    private_tenant_id: int | None = None,
) -> PublicImageProjectionResult:
    """Resolve one fail-closed image without storage or state mutation.

    Default is PUBLIC. Only trusted authenticated Editor serialization opts into
    unpublished scope, with URLs to its separately authorized byte endpoint.
    """
    scope = _projection_scope(organization, for_editor=for_editor,private_tenant_id=private_tenant_id)
    if isinstance(scope, PublicImageProjectionResult):
        return scope
    selection, release, mappings = scope

    bridge = bridge or ImageSafetyBridgeClient(timeout=5.0)
    cursors: list[int] = []
    authorize_count = 0
    for variant in sorted(mappings):
        mapping = mappings[variant]
        authorize_count += 1
        try:
            authorization = bridge.authorize(**_authorization_payload(release, mapping, variant))
        except ImageSafetyBridgeError:
            return _fallback("safety_unavailable", authorize_count=authorize_count)
        if not authorization.authorized:
            reason = f"safety_{authorization.category}"
            return _fallback(reason, authorize_count=authorize_count)
        cursors.append(authorization.read_cursor)

    variants = {}
    for variant in mappings:
        mapping = mappings[variant]
        rendition = mapping.rendition
        variants[variant] = PublicImageVariant(
            url=(reverse("managed-organization-image-active-preview" if managed_editor else "tenant-organizations-active-image-preview", kwargs={
                "tenant_id": selection.tenant_id, **({"entity_id":organization.pk} if managed_editor else {"pk":organization.pk}),
                "revision": selection.revision, "variant": variant,
            }) if for_editor and not organization.is_published else build_public_media_url(mapping.public_storage_key)),
            width=rendition.width,
            height=rendition.height,
        )
    credit = selection.public_credit or None
    return PublicImageProjectionResult(
        projection=PublicImageProjection(
            kind="asset",
            alt_text=selection.alt_text,
            credit=credit,
            square=variants["square"],
            landscape=variants.get("landscape"),
            share=variants.get("share"),
        ),
        reason="asset",
        authorize_count=authorize_count,
        safety_cursor=min(cursors) if cursors else None,
    )


@timed('projection_catalog')
def project_public_image_catalog(organizations, *, bridge=None, for_editor=False,managed_editor=False,private_tenant_id=None):
    """Request-local batch transport around the same authoritative projector.

    Querysets must use prefetch_public_image_projection. No persisted grant or
    cache: serving authorizes again. An old/unavailable bridge fails closed.
    """
    organizations = tuple(organizations)
    payloads = []
    for organization in organizations:
        scope = _projection_scope(organization, for_editor=for_editor,private_tenant_id=private_tenant_id)
        if not isinstance(scope, PublicImageProjectionResult):
            _, release, mappings = scope
            payloads.extend(_authorization_payload(release, mappings[v], v)
                            for v in sorted(mappings))
    decisions = {}
    key = lambda payload: tuple(sorted(payload.items()))
    for start in range(0, len(payloads), 24):
        bridge = bridge or ImageSafetyBridgeClient(timeout=5.0)
        chunk = payloads[start:start + 24]
        try:
            results = bridge.authorize_many(chunk)
            if len(results) != len(chunk):
                raise ImageSafetyBridgeError("safety_unavailable", "Incomplete safety batch.", retryable=True)
            decisions.update((key(payload), result) for payload, result in zip(chunk, results))
        except ImageSafetyBridgeError as error:
            # One unavailable bridge must not multiply its timeout per page.
            decisions.update((key(payload), error) for payload in payloads[start:])
            break

    class RequestAuthorization:
        def authorize(self, **payload):
            decision = decisions.get(key(payload))
            if decision is None or isinstance(decision, ImageSafetyBridgeError):
                raise ImageSafetyBridgeError("safety_unavailable", "Safety batch unavailable.", retryable=True)
            return decision

    authority = RequestAuthorization()
    return {organization.pk: project_public_image(organization, bridge=authority, for_editor=for_editor,managed_editor=managed_editor,private_tenant_id=private_tenant_id)
            for organization in organizations}
