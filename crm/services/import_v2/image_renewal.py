"""Explicit reviewer refresh. Automatic discovery tasks remain immutable."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models.functions import Now

from crm.models import ImportAnalysisResult, ImportImageRenewal as Renewal
from crm.services.images import brave, fetch
from . import analysis, image_discovery, jobs, transient_image
from .image_preparation import ImagePreparationError, _current_provenance, _scope


def latest(run, ordinal):
    return Renewal.objects.filter(run=run, ordinal=ordinal).order_by("-number").first()


def _brave_enabled(user_id):
    reviewer = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    return bool(reviewer and settings.BRAVE_IMAGE_SEARCH_API_KEY and brave.brave_user_allowed(reviewer))


def suggestions(run, ordinal, reviewer_id, has_candidates):
    history = ImportAnalysisResult.objects.filter(task__run=run, ordinal=ordinal)
    plan = history.filter(task__kind="IMAGE_PLAN").values_list("data", flat=True).first()
    pending = run.tasks.filter(ordinal=ordinal, status__in=["WAITING", "LEASED"]).filter(
        kind="PROVIDER", operation__gte=8,
    ).exists() or run.tasks.filter(ordinal=ordinal, kind="IMAGE_KEEP", status__in=["WAITING", "LEASED"]).exists()
    prior = history.filter(task__kind="PROVIDER", task__operation__gte=8).order_by("-task__operation").first()
    renewal = latest(run, ordinal)
    attempts = renewal.number if renewal else 0
    # Preserve the providers chosen from the original, authorized plan. A change
    # of reviewer capability never unlocks a new source in an old analysis.
    provider = prior.data.get("provider") if prior else None
    if not provider and plan:
        provider = "OFFICIAL" if plan.get("official_root") else "BRAVE" if plan.get("brave_available") else None
    status = prior.outcome if prior else "NO_BASIS"
    if renewal:
        provider = renewal.provider
        status = renewal.outcome
        if status == "LEASED" and not Renewal.objects.filter(pk=renewal.pk, lease_until__gt=Now()).exists():
            status = "PROVIDER_ERROR"
    automatic = run.tasks.filter(ordinal=ordinal, kind="PROVIDER",
        operation=9 if provider=="BRAVE" else 8).values_list("attempt_count", flat=True).first() or 0
    remaining = max(0, min(2, analysis.MAX_ATTEMPTS - automatic) - attempts)
    if pending or plan is None or status == "LEASED":
        status = "PENDING"
    elif provider == "BRAVE" and not _brave_enabled(reviewer_id):
        status = "DISABLED"
    elif status == "FOUND" and not has_candidates:
        status = "EXPIRED"
    allowed = bool(plan and provider in {"OFFICIAL", "BRAVE"} and settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True
                   and not has_candidates and status not in {"PENDING", "CONFLICT", "DISABLED"})
    return dict(status=status, provider=provider, website=bool(plan and plan.get("official_root")),
                remaining=remaining, can_renew=allowed and remaining > 0, exhausted=allowed and remaining == 0)


def _transport(reservation, plan, name):
    # No automatic retries or signal handlers in a web-server thread. The
    # existing hardened HTML and Brave transports enforce their own timeouts.
    try:
        if reservation.provider == "BRAVE":
            hits = image_discovery.brave_image_lookup(name, reservation.reviewer_id)
        else:
            hits = image_discovery.official_image_lookup(plan["official_root"], name)
        if hits is None:
            return "DISABLED", ""
        if not hits:
            return "NO_RESULT", ""
        key, _ = transient_image.write(reservation.run_id, reservation.ordinal, hits)
        return "FOUND", key
    except (fetch.SecureImageFetchError, brave.BraveImageSearchError, OSError):
        return "PROVIDER_ERROR", ""
    except ImagePreparationError:
        return "TRANSIENT_UNAVAILABLE", ""


def renew(*, operation_id, **scope):
    from .image_preparation import _discovery_cache, current

    op = jobs.operation(operation_id)
    ordinal, user_id = scope["ordinal"], scope["user_id"]
    with jobs.boundary():
        source, run, _, initial = _scope(**scope)
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    with jobs.boundary():
        _, run, _, digest = _scope(**scope)
        if initial != digest:
            raise ImagePreparationError("STALE_REVISION")
        previous = Renewal.objects.filter(run=run, operation_id=op).first()
        if previous and previous.scope_digest != digest:
            raise ImagePreparationError("OPERATION_CONTENT_CONFLICT")
        if not previous:
            transient_image.root()
            cache, _ = _discovery_cache(run, ordinal, reviewer_id=user_id, scope_digest=digest)
            active = bool(cache and transient_image.list_candidates(run.pk, ordinal, cache))
            state = suggestions(run, ordinal, user_id, active)
            if not state["can_renew"]:
                raise ImagePreparationError("IMAGE_BUDGET_EXHAUSTED" if state["exhausted"] else "IMAGE_RENEWAL_NOT_AVAILABLE")
            plan = ImportAnalysisResult.objects.get(task__run=run, ordinal=ordinal, task__kind="IMAGE_PLAN").data
            provider = state["provider"]
            if provider == "OFFICIAL":
                _current_provenance(plan, run, ordinal)
            name = " ".join((run.draft.payload["candidates"][ordinal]["fields"].get("name") or "").split())[:160]
            if not name or not analysis._provider_seat(provider):
                raise ImagePreparationError("IMAGE_PROVIDER_BUSY")
            last = latest(run, ordinal)
            reservation = Renewal.objects.create(
                operation_id=op, run=run, ordinal=ordinal, reviewer_id=user_id, scope_digest=digest,
                provider=provider, number=last.number + 1 if last else 1, lease_until=analysis.clock()+analysis.LEASE,
            )
    if previous:
        return current(**scope)
    outcome, key = _transport(reservation, plan, name)
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    with jobs.boundary():
        _, run, _, confirmed = _scope(**scope)
        if confirmed != initial or reservation.lease_until <= analysis.clock():
            raise ImagePreparationError("STALE_REVISION")
        if reservation.provider == "OFFICIAL":
            _current_provenance(plan, run, ordinal)
        elif not _brave_enabled(user_id):
            raise ImagePreparationError("ACCESS_DENIED")
        reservation.outcome, reservation.cache_id = outcome, key
        reservation.save(update_fields=["outcome", "cache_id"])
    return current(**scope)
