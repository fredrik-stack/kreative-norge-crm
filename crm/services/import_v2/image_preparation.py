"""Private image choices bound to an authorized import candidate and its image home."""
from hashlib import sha256
from io import BytesIO
from urllib.parse import urlsplit, urlunsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.storage import storages
from django.db import connection
from django.http import FileResponse, HttpResponse

from crm.models import (
    ImageAsset, ImageRendition, ImageReviewEvent, ImportAnalysisResult, ImportAnalysisRun,
    ImportImagePreparation as Preparation, ImportPreparedImageApproval as Approval,
    OrganizationImageHome, OrganizationImageSelection, Tenant,
)
from crm.services import sharing_access as access
from crm.services.images import brave, candidates, fetch, ingest, processing, publication, safety_guards, selections
from . import analysis, enrichment, jobs


class ImagePreparationError(jobs.DraftError):
    pass


def _enabled():
    analysis.enabled()
    if settings.IMPORT_V2_IMAGE_PREP_ENABLED is not True or settings.IMAGE_ASSET_FEATURE_ENABLED is not True:
        raise ImagePreparationError("IMPORT_V2_DISABLED")


def _scope(*, job_id, tenant_id, user_id, revision, ordinal, organization_id):
    _enabled()
    state, draft, decision = analysis._scope(job_id, user_id, tenant_id, lock_reviewer=True)
    if type(revision) is not int or state.revision != revision:
        raise ImagePreparationError("STALE_REVISION")
    if user_id != draft["payload__settings__reviewer_id"]:
        raise ImagePreparationError("REVIEWER_ACCESS_DENIED")
    run = ImportAnalysisRun.objects.filter(draft_id=draft["id"], analysis_version__gte=4).first()
    if not run or run.agreement_id != decision.agreement_id or run.stop_code:
        raise ImagePreparationError("ACCESS_DENIED")
    analysis._match_scope(run, state, draft, user_id)
    if state.source.availability != "READY":
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    match = ImportAnalysisResult.objects.filter(task__run=run, task__kind="MATCH", task__status="SUCCEEDED",
                                                ordinal=ordinal, candidate_kind="actor").first()
    if match is None:
        raise ImagePreparationError("JOB_NOT_FOUND")
    review = None
    if settings.IMPORT_V2_REVIEW_ENABLED is True and run.analysis_version >= 5:
        from crm.models import ImportReviewRevision
        review = ImportReviewRevision.objects.filter(
            candidate__task__run=run, candidate__ordinal=ordinal,
        ).order_by("-revision").only("decisions", "status").first()
        if review is not None:
            identity = review.decisions.get("identity")
            if review.status == "SKIPPED" or identity and identity.get("target_id") != organization_id:
                raise ImagePreparationError("STALE_REVISION")
            if identity and organization_id is not None:
                from . import live_matches
                match = live_matches.selected(match, review)
                changed = live_matches.changed({ordinal: match}, tenant_id=tenant_id, domain_id=state.sharing_domain_id)
                if (ordinal, organization_id) in changed:
                    raise ImagePreparationError("STALE_REVISION")
    context = dict(user_id=user_id, tenant_id=tenant_id, sharing_domain_id=state.sharing_domain_id)
    if organization_id is None:
        allowed = access.assess_access(**context, capability=access.Capability.CREATE_SHARED_ORGANIZATION)
        if not allowed.allowed or allowed.agreement_id != decision.agreement_id:
            raise ImagePreparationError("ACCESS_DENIED")
        home = {"tenant_id": tenant_id}
        selection = None
    else:
        reviewed_registration = review and review.decisions.get("fields", {}).get("org_number", {}).get("mode") == "KEEP"
        visible = next((target for target in match.data["targets"] if target["id"] == organization_id
                        and (not target.get("conflicts") or reviewed_registration)), None)
        if visible is None:
            raise ImagePreparationError("ACCESS_DENIED")
        image_home = OrganizationImageHome.objects.select_related("assignment", "organization").filter(
            organization_id=organization_id, organization__sharing_domain_id=state.sharing_domain_id,
            assignment__organization_id=organization_id, assignment__tenant_id=tenant_id,
        ).first()
        if image_home is None:
            raise ImagePreparationError("IMAGE_HOME_ACCESS_DENIED")
        if str(image_home.organization.canonical_write_stamp) != visible["stamp"]:
            raise ImagePreparationError("STALE_REVISION")
        allowed = access.assess_access(**context, capability=access.Capability.WRITE_IMAGE_HOME,
                                       entity_type="organization", entity_id=organization_id,
                                       assignment_id=image_home.assignment_id)
        if not allowed.allowed or allowed.agreement_id != decision.agreement_id:
            raise ImagePreparationError("IMAGE_HOME_ACCESS_DENIED")
        selection = OrganizationImageSelection.objects.filter(organization_id=organization_id, status="active").first()
        if selection and selection.tenant_id != tenant_id:
            raise ImagePreparationError("IMAGE_HOME_ACCESS_DENIED")
        home = dict(tenant_id=tenant_id, assignment_id=image_home.assignment_id, revision=image_home.revision,
                    stamp=visible["stamp"], selection_id=selection.pk if selection else None,
                    selection_revision=selection.revision if selection else 0)
    digest = jobs.digest(dict(run=run.pk, analysis_version=run.analysis_version, source=str(state.source_id),
                              ordinal=ordinal, reviewer=user_id, organization_id=organization_id, home=home))
    return state.source, run, selection, digest


def _deny_check(tenant_id, checksum):
    try:
        safety_guards.require_source_checksum_allowed(tenant_id=tenant_id, source_checksum_sha256=checksum)
    except safety_guards.ImageSourceChecksumDenied:
        raise ImagePreparationError("IMAGE_SOURCE_DENIED") from None
    except safety_guards.ImageSafetyGuardUnavailable:
        raise ImagePreparationError("IMAGE_SAFETY_UNAVAILABLE") from None


def _receipt(row):
    return {"id": row.pk, "ordinal": row.ordinal, "kind": row.kind, "organization_id": row.organization_id,
            "rendition_set_id": row.rendition_set_id, "status": "PREPARED", "operation_id": str(row.operation_id)}


def _approved(row):
    return {"id": row.pk, "revision": row.revision, "operation_id": str(row.operation_id),
            "preparation": _receipt(row.preparation), "status": "APPROVED"}


def _options(options):
    if type(options) is not dict or set(options) != {"image_kind", "focus_x", "focus_y", "zoom"}:
        raise ImagePreparationError("INVALID_IMAGE_OPTIONS")
    try:
        candidates._validate_processing_options(**options)
    except (ValueError, TypeError):
        raise ImagePreparationError("INVALID_IMAGE_OPTIONS") from None
    return dict(fit_mode="cover" if options["image_kind"] == "photo" else "contain", focus_x=options["focus_x"],
                focus_y=options["focus_y"], zoom=options["zoom"])


def _evidence_url(url):
    try:
        parsed = urlsplit(fetch.normalize_external_url(url))
    except fetch.SecureImageFetchError:
        raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE") from None
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", "", ""))


def selection_evidence(kind, origin):
    source = {Preparation.Kind.UPLOAD: ImageReviewEvent.SourceType.UPLOAD,
              Preparation.Kind.DIRECT_URL: ImageReviewEvent.SourceType.PASTED_URL}.get(kind) or origin.get("source_type")
    evidence = selections.AssetApprovalEvidence(
        source_type=source, source_url=origin.get("source_url", ""),
        source_page_url=origin.get("source_page_url", ""), provider=origin.get("provider", ""))
    try:
        selections.validate_asset_approval_evidence(evidence)
    except selections.ImageSelectionError:
        raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE") from None
    return evidence


def _current_provenance(binding, run, ordinal):
    if binding and "register_result" in binding and not ImportAnalysisResult.objects.filter(
            pk=binding["register_result"], task__run=run, task__kind="PROVIDER", task__operation__in=(1, 2),
            task__status="SUCCEEDED", ordinal=ordinal, outcome="FOUND", data__provider="BRREG",
            data__values__official_website=binding["official_root"]).exists():
        raise ImagePreparationError("STALE_REVISION")
    if binding and analysis._stale_known_sites(
        {ordinal: binding}, run.draft.job.v2_draft.sharing_domain_id, tenant_id=run.draft.job.tenant_id,
    ):
        raise ImagePreparationError("STALE_REVISION")


def _discovery_cache(run, ordinal, *, reviewer_id, scope_digest):
    from .image_renewal import latest
    from .site_search import frozen_actor_basis
    # Old image plans may still have transient hits even after discovery was disabled.
    from . import research_clearance
    if not research_clearance.network(run, ordinal) or not frozen_actor_basis(run.draft_id, ordinal):
        return None, None
    renewal = latest(run, ordinal)
    if renewal and (renewal.scope_digest != scope_digest or renewal.outcome != "FOUND"):
        return None, None
    result = ImportAnalysisResult.objects.filter(
        task__run=run, task__kind="PROVIDER", task__operation__gte=8, task__status="SUCCEEDED",
        ordinal=ordinal, outcome="FOUND",
    ).order_by("-task__operation").values("task__operation", "data__cache_id").first()
    if renewal:
        result = {"task__operation": 9 if renewal.provider == "BRAVE" else 8, "data__cache_id": renewal.cache_id}
    if not result:
        return None, None
    if result["task__operation"] == 9:
        reviewer = get_user_model().objects.filter(pk=reviewer_id, is_active=True).first()
        if not reviewer or not brave.brave_user_allowed(reviewer) or not settings.BRAVE_IMAGE_SEARCH_API_KEY:
            return None, None
    binding = None
    if result["task__operation"] == 8:
        plan = ImportAnalysisResult.objects.values_list("data", flat=True).get(
            task__kind="IMAGE_PLAN", task__run=run, ordinal=ordinal,
        )
        binding = {key:plan[key] for key in ("known_site", "official_root", "register_result") if key in plan}
        if not binding.get("official_root") or not (binding.get("known_site") or binding.get("register_result")):
            raise ImagePreparationError("STALE_REVISION")
        _current_provenance(binding, run, ordinal)
    return result["data__cache_id"], binding


def _keep_asset(selection, tenant_id):
    if selection is None or selection.selection_kind != "asset" or not publication._has_actor_image_approval(selection):
        raise ImagePreparationError("IMAGE_KEEP_UNAVAILABLE")
    rendition, asset = selection.rendition_set, selection.rendition_set.asset
    if asset.tenant_id != tenant_id or rendition.tenant_id != tenant_id:
        raise ImagePreparationError("IMAGE_HOME_ACCESS_DENIED")
    _deny_check(tenant_id, asset.checksum_sha256)
    return asset, rendition


def prepare(*, operation_id, kind, options=None, upload=None, url=None, candidate_ref=None, **scope):
    if kind not in Preparation.Kind.values:
        raise ImagePreparationError("INVALID_IMAGE_SOURCE")
    if kind == Preparation.Kind.UPLOAD and (type(upload) is not bytes or not 0 < len(upload) <= processing.MAX_SOURCE_BYTES):
        raise ImagePreparationError("INVALID_IMAGE_SOURCE")
    operation = jobs.operation(operation_id)
    digest = jobs.digest(dict(kind=kind, organization_id=scope["organization_id"], revision=scope["revision"],
                              ordinal=scope["ordinal"], options=options, url=url, candidate_ref=candidate_ref,
                              upload=sha256(upload).hexdigest() if upload is not None else None))
    tenant_id = scope["tenant_id"]

    def replay(run, current_scope):
        previous = Preparation.objects.select_related("asset").filter(
            run=run, operation_id=operation, reviewer_id=scope["user_id"],
        ).first()
        if previous and previous.request_digest != digest:
            raise ImagePreparationError("OPERATION_CONTENT_CONFLICT")
        if previous and previous.scope_digest != current_scope:
            raise ImagePreparationError("STALE_REVISION")
        if previous:
            _current_provenance(previous.provenance.get("official_identity"), run, previous.ordinal)
        return previous

    def validated_receipt(previous):
        if previous.asset_id:
            _deny_check(tenant_id, previous.asset.checksum_sha256)
        with jobs.boundary():
            _, checked_run, _, checked_scope = _scope(**scope)
            if checked_scope != initial_scope:
                raise ImagePreparationError("STALE_REVISION")
            confirmed = replay(checked_run, checked_scope)
            if confirmed is None:
                raise ImagePreparationError("STALE_REVISION")
            return _receipt(confirmed)

    with jobs.boundary():
        source, run, selection, initial_scope = _scope(**scope)
        previous = replay(run, initial_scope)
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    if previous:
        return validated_receipt(previous)
    asset_id, rendition_id = None, None
    provenance = {"source_type": kind}
    if kind == Preparation.Kind.KEEP:
        asset, rendition = _keep_asset(selection, tenant_id)
        asset_id, rendition_id = asset.pk, rendition.pk
        provenance["selection_revision"] = selection.revision
    elif kind != Preparation.Kind.FALLBACK:
        render_options = _options(options)
        if kind in (Preparation.Kind.DIRECT_URL, Preparation.Kind.DISCOVERED):
            from . import research_clearance
            if (settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is not True
                    or not research_clearance.network(run, scope["ordinal"])):
                raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE")
            if kind == Preparation.Kind.DISCOVERED:
                from . import transient_image
                cache_id, binding = _discovery_cache(run, scope["ordinal"], reviewer_id=scope["user_id"], scope_digest=initial_scope)
                candidate = transient_image.select(run.pk, scope["ordinal"], cache_id, candidate_ref)
                url = candidate["url"]
                provenance = {"source_type": candidate["source_type"], "provider": candidate["provider"]}
                if binding:
                    provenance["official_identity"] = binding
                if candidate["provider"] != "BRAVE":
                    provenance["source_page_url"] = enrichment._url(candidate.get("page", ""))
            try:
                fetched = fetch.fetch_external_resource(url, expected="image", max_redirects=0)
            except fetch.SecureImageFetchError as error:
                if error.code == "content_type":
                    raise ImagePreparationError("INVALID_IMAGE_FORMAT") from None
                raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE") from None
            upload = fetched.body
            if provenance.get("provider") != "BRAVE":
                provenance["source_url"] = _evidence_url(fetched.final_url)
            selection_evidence(kind, provenance)
        try:
            processed = processing.process_uploaded_image(BytesIO(upload), **render_options)
        except processing.ImageProcessingError as error:
            if error.code in {"unsupported_format", "decoder_format_mismatch", "animated_not_supported"}:
                raise ImagePreparationError("INVALID_IMAGE_FORMAT") from None
            raise ImagePreparationError("INVALID_IMAGE_SOURCE") from None
        except (ValueError, OSError):
            raise ImagePreparationError("INVALID_IMAGE_SOURCE") from None
        _deny_check(tenant_id, processed.source.checksum_sha256)

    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    with jobs.boundary():
        _, run, _, current_scope = _scope(**scope)
        if current_scope != initial_scope:
            raise ImagePreparationError("STALE_REVISION")
        if kind == Preparation.Kind.DISCOVERED:
            fresh, _ = _discovery_cache(run, scope["ordinal"], reviewer_id=scope["user_id"], scope_digest=current_scope)
            if fresh != cache_id:
                raise ImagePreparationError("STALE_REVISION")
            transient_image.select(run.pk, scope["ordinal"], fresh, candidate_ref)
        _current_provenance(provenance.get("official_identity"), run, scope["ordinal"])
        previous = replay(run, current_scope)
        if previous is None:
            if kind not in (Preparation.Kind.KEEP, Preparation.Kind.FALLBACK):
                # Match the managed image metadata guard after the second scope check.
                # The rendition set and its children must belong to this operation.
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('crm.image_operation_id',%s,true)", [str(operation)])
                stored = ingest._persist_processed_image(tenant=Tenant(pk=tenant_id), processed=processed)
                asset_id, rendition_id = stored.asset_id, stored.rendition_set_id
                # Ownership never follows a checksum match or an existing CRM image.
                from crm.models import ImportOriginal, ImportRenditions
                if stored.original_storage_created and stored.asset_created:
                    ImportOriginal.objects.get_or_create(asset_id=asset_id)
                if stored.set_created and all(stored.artifact_storage_created):
                    ImportRenditions.objects.get_or_create(rendition_set_id=rendition_id)
            row = Preparation.objects.create(
                run=run, ordinal=scope["ordinal"], reviewer_id=scope["user_id"], home_id=tenant_id,
                organization_id=scope["organization_id"], asset_id=asset_id, rendition_set_id=rendition_id,
                kind=kind, operation_id=operation, request_digest=digest, scope_digest=current_scope, provenance=provenance,
            )
            return _receipt(row)
    return validated_receipt(previous)


def approve(*, preparation_id, operation_id, expected_revision, rights, alt_text, credit, **scope):
    operation = jobs.operation(operation_id)
    if type(expected_revision) is not int or expected_revision < 0 or type(preparation_id) is not int:
        raise ImagePreparationError("INVALID_DRAFT_COMMAND")
    if type(rights) is not bool or any(not isinstance(text, str) or len(text) > 500 for text in (alt_text, credit)):
        raise ImagePreparationError("INVALID_IMAGE_APPROVAL")
    digest = jobs.digest(dict(preparation_id=preparation_id, expected_revision=expected_revision,
                              rights=rights, alt_text=alt_text, credit=credit))

    def validate():
        source, run, _, scope_digest = _scope(**scope)
        row = Preparation.objects.select_related("asset", "rendition_set").filter(
            pk=preparation_id, run=run, ordinal=scope["ordinal"], reviewer_id=scope["user_id"], home_id=scope["tenant_id"],
        ).first()
        if row is None or row.scope_digest != scope_digest:
            raise ImagePreparationError("STALE_REVISION")
        _current_provenance(row.provenance.get("official_identity"), run, row.ordinal)
        replay = Approval.objects.select_related("preparation").filter(
            run=run, operation_id=operation, preparation__reviewer_id=scope["user_id"],
        ).first()
        if replay:
            if replay.request_digest != digest:
                raise ImagePreparationError("OPERATION_CONTENT_CONFLICT")
            return source, run, row, replay
        latest = Approval.objects.filter(run=run, ordinal=row.ordinal).order_by("-revision").values_list("revision", flat=True).first() or 0
        if latest != expected_revision:
            raise ImagePreparationError("STALE_REVISION")
        if row.asset_id and row.kind != Preparation.Kind.KEEP:
            selection_evidence(row.kind, row.provenance)
        if row.asset_id and not rights:
            raise ImagePreparationError("IMAGE_RIGHTS_REQUIRED")
        return source, run, row, None

    with jobs.boundary():
        source, _, row, _ = validate()
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    if row.asset_id:
        _deny_check(row.home_id, row.asset.checksum_sha256)
    with jobs.boundary():
        _, run, row, replay = validate()
        if replay:
            return _approved(replay)
        approval = Approval.objects.create(
            preparation=row, run=run, ordinal=row.ordinal, revision=expected_revision + 1, operation_id=operation,
            request_digest=digest, rights_version=selections.IMAGE_APPROVAL_TEXT_VERSION if row.asset_id else "",
            alt_text=alt_text, credit=credit,
        )
        return _approved(approval)


def current(**scope):
    import time
    from django.urls import reverse
    from urllib.parse import urlsplit
    from . import transient_image

    def validate():
        source, run, selection, scope_digest = _scope(**scope)
        latest = Approval.objects.select_related("preparation__asset").filter(run=run, ordinal=scope["ordinal"]).order_by("-revision").first()
        revision = latest.revision if latest else 0
        row = latest if latest and latest.preparation.scope_digest == scope_digest else None
        prepared = Preparation.objects.select_related("asset").filter(
            run=run, ordinal=scope["ordinal"], scope_digest=scope_digest,
        ).order_by("-pk").first()
        stale_image = False
        if row:
            try:
                _current_provenance(row.preparation.provenance.get("official_identity"), run, scope["ordinal"])
            except ImagePreparationError:
                row, stale_image = None, True
        if prepared:
            try:
                _current_provenance(prepared.provenance.get("official_identity"), run, scope["ordinal"])
            except ImagePreparationError:
                prepared, stale_image = None, True
        return source, scope_digest, run, row, revision, prepared, selection, stale_image

    with jobs.boundary():
        source, scope_digest, run, row, revision, prepared, selection, stale_image = validate()
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    image_errors = {}
    for preparation in (row.preparation if row else None, prepared):
        if preparation and preparation.asset_id and preparation.asset_id not in image_errors:
            try:
                _deny_check(preparation.home_id, preparation.asset.checksum_sha256)
            except ImagePreparationError as error:
                image_errors[preparation.asset_id] = str(error)
            else:
                image_errors[preparation.asset_id] = None
    row_error = image_errors.get(row.preparation.asset_id) if row else None
    prepared_error = image_errors.get(prepared.asset_id) if prepared else None
    keep_status = None
    if selection is not None and selection.selection_kind == "asset":
        try:
            _keep_asset(selection, scope["tenant_id"])
            keep_status = "KEEP_AVAILABLE"
        except ImagePreparationError as error:
            keep_status = str(error)
    candidates, expires_at = [], None
    try:
        cache_id, binding = _discovery_cache(run, scope["ordinal"], reviewer_id=scope["user_id"], scope_digest=scope_digest)
        if cache_id and settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True:
            candidates, expires_at = transient_image.candidate_window(run.pk, scope["ordinal"], cache_id)
    except ImagePreparationError:
        candidates = []
    with jobs.boundary():
        _, confirmed, _, latest, latest_revision, confirmed_prepared, _, confirmed_stale = validate()
        if (confirmed != scope_digest or latest_revision != revision or latest != row
                or confirmed_prepared != prepared or confirmed_stale != stale_image):
            raise ImagePreparationError("STALE_REVISION")
        if candidates:
            try:
                _current_provenance(binding, run, scope["ordinal"])
            except ImagePreparationError:
                candidates = []
        expires_in_ms = max(0, int((expires_at - time.time()) * 1000)) if candidates else 0
        if not expires_in_ms:
            candidates = []
        from .image_renewal import suggestions
        from . import research_clearance
        allow_external = settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True and research_clearance.network(run, scope["ordinal"])
        discovery = suggestions(run, scope["ordinal"], scope["user_id"], candidates, selection)
    # The existing Editor endpoint rechecks the active home, revision, release
    # and delivery authorization. Never hand out a raw storage or provider URL.
    keep_preview_url = None
    if (keep_status == "KEEP_AVAILABLE" and publication.publication_enabled()
            and selection.public_releases.filter(renditions__variant="square").exists()):
        keep_preview_url = reverse("managed-organization-image-active-preview", kwargs={
            "tenant_id": scope["tenant_id"], "entity_id": selection.organization_id,
            "revision": selection.revision, "variant": "square",
        })
    return {"image": _approved(row) if row and not row_error else None, "revision": revision, "suggestions": discovery,
            "keep_preview_url": keep_preview_url, "expires_in_ms": expires_in_ms or None,
            "prepared": _receipt(prepared) if prepared and not prepared_error else None,
            "stale_image": stale_image, "image_error": prepared_error or row_error,
            "candidates": [dict(ref=c["ref"], provider=c["provider"], domain=c.get("domain") or urlsplit(c["url"]).hostname,
                                suggested_kind=c.get("suggested_kind", "photo")) for c in candidates],
            "network_available": allow_external, "keep_status": keep_status,
            "rights_text": selections.IMAGE_APPROVAL_TEXT}


def preview_candidate(*, candidate_ref, **scope):
    from . import transient_image

    if settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is not True:
        raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE")
    with jobs.boundary():
        source, run, _, digest = _scope(**scope)
        cache_id, _ = _discovery_cache(run, scope["ordinal"], reviewer_id=scope["user_id"], scope_digest=digest)
    selected = transient_image.select(run.pk, scope["ordinal"], cache_id, candidate_ref)
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    try:
        fetched = fetch.fetch_external_resource(selected.get("preview") or selected["url"], expected="image", max_redirects=0)
        _deny_check(scope["tenant_id"], sha256(fetched.body).hexdigest())
        rendered = candidates.render_ephemeral_candidate_preview(fetched.body)
    except (fetch.SecureImageFetchError, candidates.ImageCandidateFlowError):
        raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE") from None
    with jobs.boundary():
        _, run, _, confirmed = _scope(**scope)
        current_cache_id, _ = _discovery_cache(run, scope["ordinal"], reviewer_id=scope["user_id"], scope_digest=digest)
        if confirmed != digest or current_cache_id != cache_id:
            raise ImagePreparationError("STALE_REVISION")
        transient_image.select(run.pk, scope["ordinal"], cache_id, candidate_ref)
    response = HttpResponse(rendered.body, content_type=rendered.content_type)
    response["X-Content-Type-Options"] = "nosniff"
    return response


def preview(*, preparation_id, variant, **scope):
    with jobs.boundary():
        source, run, _, scope_digest = _scope(**scope)
        prepared = Preparation.objects.select_related("asset").filter(
            run=run, ordinal=scope["ordinal"], reviewer_id=scope["user_id"], scope_digest=scope_digest, pk=preparation_id,
        ).first()
        rendition = ImageRendition.objects.filter(rendition_set_id=prepared.rendition_set_id, tenant_id=scope["tenant_id"],
                                                  variant=variant).first() if prepared and prepared.rendition_set_id else None
        if rendition is None:
            raise ImagePreparationError("JOB_NOT_FOUND")
        _current_provenance(prepared.provenance.get("official_identity"), run, scope["ordinal"])
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    _deny_check(prepared.home_id, prepared.asset.checksum_sha256)
    with jobs.boundary():
        _, run, _, confirmed = _scope(**scope)
        if confirmed != scope_digest:
            raise ImagePreparationError("STALE_REVISION")
        _current_provenance(prepared.provenance.get("official_identity"), run, scope["ordinal"])
    try:
        stream = storages["image_renditions_public"].open(rendition.artifact_storage_key, "rb")
    except OSError:
        raise ImagePreparationError("IMAGE_SOURCE_UNAVAILABLE") from None
    response = FileResponse(stream, content_type=ImageAsset.FORMAT_MIME_TYPES[rendition.output_format])
    response["X-Content-Type-Options"] = "nosniff"
    return response
