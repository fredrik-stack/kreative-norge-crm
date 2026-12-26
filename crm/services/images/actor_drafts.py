"""Private, expiring image selection before an actor has an ID.

Only the selected source is held in the private transient tmpfs.
A signed preview and per-form receipt bind it once in the create transaction.
"""
from base64 import b64encode
from dataclasses import asdict
from io import BytesIO
import os
import stat
import time
from uuid import UUID, uuid4

from django.conf import settings
from django.db import connection, transaction
from django.core.exceptions import PermissionDenied

from crm.models import (ActorImageDraftReceipt, ImageReviewEvent, Organization,
                        OrganizationImageSelection, Tenant, TenantMembership)
from . import brave, candidates, fetch, home_access, ingest, processing, safety_guards, selections
from .candidates import ActorDraft, ImageCandidateFlowError
from crm.services.import_v2 import transient_image
from crm.services.import_v2.image_preparation import ImagePreparationError

SALT = "crm.actor-image-draft.square.v1"


def _draft_id(value):
    try:
        key = UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        key = None
    if not key or key.version != 4:
        raise ImageCandidateFlowError("invalid_ref", "Utkastet mangler gyldig identitet.")
    return str(key)


def _scope(actor, tenant_id, data, *, domain_id=None):
    candidates._feature_guard()
    if home_access.managed_tenant(tenant_id) != (domain_id is not None) or not TenantMembership.objects.filter(
        user_id=actor.pk, tenant_id=tenant_id, is_active=True, role__in=selections.ALLOWED_SELECTION_ROLES
    ).exists():
        raise candidates.ImageCandidatePermissionDenied()
    key = _draft_id(data.get("draft_id"))
    fields = {}
    for field, limit in (("name", 255), ("website_url", 2048), ("municipalities", 500)):
        value = data.get(field, "")
        if not isinstance(value, str) or len(value) > limit:
            raise ImageCandidateFlowError("invalid_ref", "Kontroller feltene i aktørutkastet.")
        fields[field] = value.strip()
    draft = ActorDraft(key, Organization(tenant_id=tenant_id, **fields), domain_id)
    candidates._validate_actor(actor, tenant_id, target=draft)
    return dict(tenant_id=tenant_id, actor=actor, organization_id=draft)


def command(*, actor, tenant_id, action, data, domain_id=None):
    scope = _scope(actor, tenant_id, data, domain_id=domain_id)
    draft = scope["organization_id"]
    entity = draft.organization
    if action == "state":
        return dict(expected_revision=0, active_selection=None, approval_text=selections.IMAGE_APPROVAL_TEXT,
                    brave_search_enabled=brave.brave_user_allowed(actor) and bool(settings.BRAVE_IMAGE_SEARCH_API_KEY),
                    website_registered=bool(entity.website_url))
    if action == "discover":
        return {"candidates": [asdict(item) for item in candidates.discover_official_image_candidates(**scope)]}
    if action in ("search-context", "brave-search") and not entity.name:
        raise ImageCandidateFlowError("missing_name", "Fyll ut aktørnavnet før bildesøk.")
    if action == "search-context":
        return candidates.get_brave_search_context(**scope)
    if action == "brave-search":
        query, sources, items = candidates.discover_brave_image_candidates(
            **scope, query=data.get("query"), municipality=data.get("municipality"),
            query_edited=data.get("query_edited", False))
        return dict(search_query=query, query_sources=sources, candidates=[asdict(item) for item in items])
    if action == "url-candidate":
        return {"candidate": asdict(candidates.create_pasted_url_candidate(**scope, image_url=data.get("image_url")))}
    if action == "candidate-preview":
        return candidates.render_candidate_preview(**scope, candidate_ref=data.get("candidate_ref"),
                                                   original=data.get("original", False))
    if action in ("upload-process", "process"):
        return _stage(scope, data, upload=action == "upload-process")
    raise ImageCandidateFlowError("not_found", "Ukjent bildehandling.")


def _temporary_root():
    try:
        return transient_image.root()
    except ImagePreparationError:
        raise ImageCandidateFlowError("draft_unavailable", "Midlertidig bildelagring er utilgjengelig.") from None


def _write_temporary(original):
    transient_image.sweep()
    path = _temporary_root() / ("actor-" + uuid4().hex)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as target:
            target.write(original)
    except OSError:
        path.unlink(missing_ok=True)
        raise
    return path.name


def _read_temporary(key):
    if not transient_image.ACTOR_FILE_FORMAT.fullmatch(key):
        raise ImageCandidateFlowError("invalid_ref", "Ugyldig bildeutkast.")
    path = _temporary_root() / key
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid()
                or info.st_size > processing.MAX_SOURCE_BYTES
                or not 0 <= time.time() - info.st_mtime < transient_image.TTL_SECONDS):
            raise ImageCandidateFlowError("expired_ref", "Bildet må velges på nytt.")
        return path, source.read(processing.MAX_SOURCE_BYTES + 1)


def _stage(scope, data, *, upload):
    kind = data.get("image_kind")
    if not isinstance(kind, str):
        raise ImageCandidateFlowError("invalid_image_kind", "Velg foto eller logo.")
    crop = {key: data.get(key) for key in ("focus_x", "focus_y", "zoom")}
    candidates._validate_processing_options(image_kind=kind, **crop)
    if upload:
        source = data.get("file")
        origin = dict(source_type=ImageReviewEvent.SourceType.UPLOAD, provider="manual_upload",
                      source_url="", source_page_url="")
    else:
        item = candidates._candidate_context(**scope, candidate_ref=data.get("candidate_ref"))
        remote = fetch.fetch_external_resource(item["image_url"], expected="image")
        source = BytesIO(remote.body)
        source.content_type = remote.content_type
        private = item["source_type"] == ImageReviewEvent.SourceType.BRAVE_IMAGE_SEARCH
        origin = dict(source_type=item["source_type"], provider=item["provider"],
                      source_url="" if private else item["image_url"],
                      source_page_url="" if private else item["source_page_url"])
    selections.validate_asset_approval_evidence(selections.AssetApprovalEvidence(**origin))
    recipe = dict(fit_mode="contain" if kind == "logo" else "cover", **crop)
    image = processing.process_uploaded_image(source, **recipe)
    tenant_id = scope["tenant_id"]
    if settings.PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED:
        safety_guards.require_source_checksum_allowed(tenant_id=tenant_id, source_checksum_sha256=image.source.checksum_sha256)
    key = _write_temporary(image.source.original_bytes)
    square, = image.renditions
    ref = candidates._signed_payload(dict(
        tenant_id=tenant_id, user_id=scope["actor"].pk, organization_id=candidates._scope_id(scope["organization_id"]),
        rights=selections.IMAGE_APPROVAL_TEXT_VERSION, source_key=key, sha=image.source.checksum_sha256,
        source_type=origin["source_type"], evidence=origin, recipe=recipe, square_sha=square.checksum_sha256,
    ), SALT)
    return dict(approval_ref=ref, status="draft", variants=["square"], warnings=image.source.warnings,
                draft_preview=f"data:{square.mime_type};base64,{b64encode(square.encoded_bytes).decode('ascii')}")


def bind_managed(*, actor, ctx, data):
    """Called only from a shared create transaction after assignment and image home."""
    if (not connection.in_atomic_block or ctx["user_id"] != actor.pk or ctx["entity_type"] != "organization"
            or home_access.current() is not None):
        raise PermissionDenied()
    with home_access._boundary_locked("approve", actor, ctx["tenant_id"], ctx["entity_id"], uuid4(), ctx) as grant:
        result = bind(actor=actor, tenant_id=ctx["tenant_id"], organization=grant.entity,
                      data=data, domain_id=ctx["sharing_domain_id"])
        home_access.record_success(grant)
        return result


@transaction.atomic
def bind(*, actor, tenant_id, organization, data, domain_id=None):
    if (not isinstance(data, dict) or data.get("rights_confirmed") is not True
            or set(data) != {"draft_id", "approval_ref", "rights_confirmed", "alt_text", "public_credit"}
            or any(not isinstance(data[key], str) or len(data[key]) > 500 for key in ("alt_text", "public_credit"))):
        raise ImageCandidateFlowError("invalid_ref", "Kontroller bildevalg og rettigheter.")
    if domain_id is not None and (not home_access.current() or home_access.current().entity is not organization):
        raise PermissionDenied()
    scope = _scope(actor, tenant_id, data, domain_id=domain_id)
    payload = candidates._load_signed_payload(data["approval_ref"], salt=SALT, **scope)
    if (payload["rights"] != selections.IMAGE_APPROVAL_TEXT_VERSION
            or (domain_id is None and organization.tenant_id != tenant_id)):
        raise ImageCandidateFlowError("invalid_ref", "Godkjenn bildet på nytt.")
    _, created = ActorImageDraftReceipt.objects.get_or_create(draft_id=scope["organization_id"].draft_id)
    if not created:
        raise ImageCandidateFlowError("draft_used", "Utkastet er allerede brukt.")
    path, raw = _read_temporary(payload["source_key"])
    if processing.checksum_bytes(raw) != payload["sha"]:
        raise ImageCandidateFlowError("invalid_ref", "Bildegrunnlaget er endret.")
    image = processing.process_uploaded_image(BytesIO(raw), **payload["recipe"])
    square, = image.renditions
    if image.source.checksum_sha256 != payload["sha"] or square.checksum_sha256 != payload["square_sha"]:
        raise ImageCandidateFlowError("invalid_ref", "Bildegrunnlaget er endret.")
    transaction.on_commit(lambda: path.unlink(missing_ok=True), robust=True)
    saved = ingest._persist_processed_image(tenant=Tenant(pk=tenant_id), processed=image)
    return selections.lock_organization_image_selection(
        actor=actor, tenant_id=tenant_id, organization_id=organization.pk, expected_revision=0,
        selection_kind=OrganizationImageSelection.SelectionKind.ASSET, rendition_set_id=saved.rendition_set_id,
        asset_evidence=selections.AssetApprovalEvidence(**payload["evidence"], technical_warnings=saved.warnings),
        alt_text=data["alt_text"].strip(), public_credit=data["public_credit"].strip(),
    )
