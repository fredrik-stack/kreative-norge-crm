"""Budgeted refresh, explicit search and one fallback after unusable official hits."""
import re

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models.functions import Now

from crm.models import ImportAnalysisResult, ImportImageRenewal as Renewal, ImportPreparedImageApproval
from crm.services.images import brave, fetch, publication
from . import analysis, image_discovery, jobs, transient_image
from .image_preparation import ImagePreparationError, _current_provenance, _scope

_MISSING = object()


def latest(run, ordinal):
    return Renewal.objects.filter(run=run, ordinal=ordinal).order_by("-number").first()


def _brave_enabled(user_id):
    reviewer = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    return bool(reviewer and settings.BRAVE_IMAGE_SEARCH_API_KEY and brave.brave_user_allowed(reviewer))


def _protected(run, ordinal, selection):
    if selection and selection.selection_kind == "asset" and publication._has_actor_image_approval(selection):
        return True
    return ImportPreparedImageApproval.objects.filter(run=run, ordinal=ordinal).exists()


def suggestions(run, ordinal, reviewer_id, candidates, selection):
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
    svg_only = history.filter(task__kind="PROVIDER", task__operation=8, data__svg_only=True).exists()
    if renewal:
        provider = renewal.provider
        status = renewal.outcome
        if provider == "OFFICIAL":
            svg_only = status == "SVG_ONLY"
            if svg_only:
                status = "NO_RESULT"
        if status == "LEASED" and not Renewal.objects.filter(pk=renewal.pk, lease_until__gt=Now()).exists():
            status = "PROVIDER_ERROR"
    # Include retries and crashed worker calls even if the last attempt never
    # committed a result. Switching from an official hit cannot refill a budget.
    tasks = dict(run.tasks.filter(ordinal=ordinal, kind="PROVIDER", operation__in=(8, 9))
                 .values_list("operation", "attempt_count"))
    automatic = tasks.get(9, tasks.get(8, 0))
    remaining = max(0, min(2, analysis.MAX_ATTEMPTS - automatic) - attempts)
    from .site_search import frozen_actor_basis
    from . import research_automation
    from . import research_clearance
    if plan and (not research_clearance.network(run, ordinal) or not frozen_actor_basis(run.draft_id, ordinal)
                 or not research_automation.source_window(run, ordinal, reviewer_id)):
        return dict(status="DISABLED", provider=None, website=False, remaining=0, can_renew=False,
                    can_search=False, can_fallback=False, svg_only=False, exhausted=False)
    brave_allowed = bool(plan and plan.get("brave_available") and _brave_enabled(reviewer_id))
    if pending or plan is None or status == "LEASED":
        status = "PENDING"
    elif provider == "BRAVE" and not brave_allowed:
        status = "DISABLED"
    elif status == "FOUND" and not candidates:
        status = "EXPIRED"
    allowed = bool(plan and provider in {"OFFICIAL", "BRAVE"} and settings.IMPORT_V2_IMAGE_NETWORK_ENABLED is True
                   and status not in {"PENDING", "CONFLICT", "DISABLED"})
    can_search = allowed and brave_allowed and remaining > 0
    can_fallback = bool(
        can_search and plan.get("brave_name_checked") is True and not renewal and 9 not in tasks and 8 in tasks and plan.get("official_root")
        and provider == "OFFICIAL" and status == "FOUND" and candidates
        and prior.data.get("candidate_count") == len(candidates)
        and all(hit.get("provider") == "OFFICIAL" for hit in candidates)
        and not _protected(run, ordinal, selection)
    )
    return dict(status=status, provider=provider, website=bool(plan and plan.get("official_root")),
                remaining=remaining, can_renew=allowed and not candidates and remaining > 0,
                can_search=can_search, can_fallback=can_fallback, svg_only=svg_only,
                exhausted=allowed and remaining == 0)


def _transport(reservation, plan, name, query=None):
    # No automatic retries or signal handlers in a web-server thread. The
    # existing hardened HTML and Brave transports enforce their own timeouts.
    try:
        if reservation.provider == "BRAVE":
            hits = (image_discovery.brave_image_lookup(query, reservation.reviewer_id, name)
                    if query else image_discovery.brave_image_lookup(name, reservation.reviewer_id))
        else:
            hits = image_discovery.official_image_lookup(plan["official_root"], name)
        if hits is None:
            return "DISABLED", ""
        if not hits:
            return "NO_RESULT", ""
        key, _ = transient_image.write(reservation.run_id, reservation.ordinal, hits)
        return "FOUND", key
    except image_discovery.SvgOnly:
        return "SVG_ONLY", ""
    except brave.BraveImageSearchError as error:
        return ("RATE_LIMITED" if error.code == "provider_rate_limited" else "PROVIDER_ERROR"), ""
    except (fetch.SecureImageFetchError, OSError):
        return "PROVIDER_ERROR", ""
    except ImagePreparationError:
        return "TRANSIENT_UNAVAILABLE", ""


def renew(*, operation_id, failed_refs=_MISSING, query=_MISSING, prefetch=False, expected_revision=None, **scope):
    from .image_preparation import _discovery_cache, current

    op = jobs.operation(operation_id)
    fallback = failed_refs is not _MISSING
    manual = query is not _MISSING
    if fallback and (manual or type(failed_refs) is not list or not 1 <= len(failed_refs) <= 6
                     or not all(isinstance(ref, str) and re.fullmatch("[0-9a-f]{32}", ref) for ref in failed_refs)
                     or len(set(failed_refs)) != len(failed_refs)):
        raise ImagePreparationError("INVALID_DRAFT_COMMAND")
    if manual:
        try:
            query = brave._validate_query(query)
        except brave.BraveImageSearchError:
            raise ImagePreparationError("INVALID_IMAGE_QUERY") from None
    ordinal, user_id = scope["ordinal"], scope["user_id"]

    def check_prefetch(run, plan):
        from . import search_selection
        detail = search_selection._checked(run.draft.job.v2_draft, run, ordinal, user_id, expected_revision)
        if (not search_selection.image_basis(run, ordinal, detail, plan)
                or detail["review"]["decisions"].get("identity", {}).get("target_id") != scope["organization_id"]):
            raise ImagePreparationError("STALE_REVISION")

    with jobs.boundary():
        source, run, _, initial = _scope(**scope)
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    with jobs.boundary():
        _, run, selection, digest = _scope(**scope)
        if initial != digest:
            raise ImagePreparationError("STALE_REVISION")
        previous = Renewal.objects.filter(run=run, operation_id=op).first()
        if previous and previous.scope_digest != digest:
            raise ImagePreparationError("OPERATION_CONTENT_CONFLICT")
        if not previous:
            transient_image.root()
            cache, _ = _discovery_cache(run, ordinal, reviewer_id=user_id, scope_digest=digest)
            active = transient_image.list_candidates(run.pk, ordinal, cache) if cache else []
            state = suggestions(run, ordinal, user_id, active, selection)
            allowed = "can_fallback" if fallback else "can_search" if manual else "can_renew"
            if fallback and state["status"] == "EXPIRED":
                raise ImagePreparationError("IMAGE_CANDIDATE_UNAVAILABLE")
            if not state[allowed]:
                raise ImagePreparationError("IMAGE_BUDGET_EXHAUSTED" if state["exhausted"] else "IMAGE_RENEWAL_NOT_AVAILABLE")
            if fallback and set(failed_refs) != {hit["ref"] for hit in active}:
                raise ImagePreparationError("IMAGE_CANDIDATE_UNAVAILABLE")
            plan = ImportAnalysisResult.objects.get(task__run=run, ordinal=ordinal, task__kind="IMAGE_PLAN").data
            if prefetch:
                if (manual or fallback or not plan.get("deferred") or latest(run, ordinal)
                        or _protected(run, ordinal, selection) or type(expected_revision) is not int):
                    raise ImagePreparationError("IMAGE_RENEWAL_NOT_AVAILABLE")
                check_prefetch(run, plan)
            provider = "BRAVE" if fallback or manual else state["provider"]
            if plan.get("official_root"):
                _current_provenance(plan, run, ordinal)
            name = " ".join((run.draft.payload["candidates"][ordinal]["fields"].get("name") or "").split())[:160]
            if provider == "BRAVE":
                from .site_search import _private_overlap
                if _private_overlap(run.draft.payload, query if manual else name):
                    raise ImagePreparationError("INVALID_IMAGE_QUERY")
            if not name or not analysis._provider_seat(provider):
                raise ImagePreparationError("IMAGE_PROVIDER_BUSY")
            last = latest(run, ordinal)
            reservation = Renewal.objects.create(
                operation_id=op, run=run, ordinal=ordinal, reviewer_id=user_id, scope_digest=digest,
                provider=provider, number=last.number + 1 if last else (0 if prefetch else 1), lease_until=analysis.clock()+analysis.LEASE,
            )
    if previous:
        return current(**scope)
    # Replays only read current state. Edited queries live in this HTTP request
    # alone, never in the reservation, worker arguments or later renewals.
    from . import research_clearance
    if not research_clearance.network(run, ordinal):
        raise ImagePreparationError("ACCESS_DENIED")
    outcome, key = _transport(reservation, plan, name, query if manual else None)
    if not analysis._source_available(source):
        raise ImagePreparationError("IMPORT_FILE_UNAVAILABLE")
    with jobs.boundary():
        _, run, selection, confirmed = _scope(**scope)
        if confirmed != initial or reservation.lease_until <= analysis.clock():
            raise ImagePreparationError("STALE_REVISION")
        if prefetch:
            check_prefetch(run, plan)
        if fallback and _protected(run, ordinal, selection):
            raise ImagePreparationError("STALE_REVISION")
        if plan.get("official_root"):
            _current_provenance(plan, run, ordinal)
        if reservation.provider == "BRAVE" and not _brave_enabled(user_id):
            raise ImagePreparationError("ACCESS_DENIED")
        reservation.outcome, reservation.cache_id = outcome, key
        reservation.save(update_fields=["outcome", "cache_id"])
    return current(**scope)
