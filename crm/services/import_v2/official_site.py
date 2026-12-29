"""Only confirmed official pages for this actor, sharing the analysis page budget."""
from dataclasses import dataclass
from time import monotonic
from urllib.parse import urlsplit

from django.utils.crypto import salted_hmac

from crm.models import ImportAnalysisAttempt, ImportAnalysisResult, ImportOfficialLookup
from crm.services.images import fetch
from crm.services.images.fetch import SecureImageFetchError
from . import analysis, enrichment, jobs, live_matches, review, review_choices, site_search


@dataclass(frozen=True)
class Basis:
    website: str
    root: str
    revision: int
    context: str
    limit: int
    ordinal: int
    automatic: bool


def _key(value):
    return salted_hmac("import.official", jobs.digest(value), algorithm="sha256").hexdigest()


def _context(run_id, ordinal, identity, website):
    return _key([run_id, ordinal, identity.get("target_id"), identity.get("stamp"), website])


def current_choice(row, ordinal, candidate, decisions, profile, field, value):
    """Recheck a persisted choice offline at review, approval and completion."""
    if not row or row.ordinal != ordinal or row.proposal.get("fields", {}).get(field) != value:
        return False
    identity = decisions.get("identity", {})
    choice = decisions.get("fields", {}).get("website", {})
    website = review_choices.effective_value(candidate, decisions, "website")
    if identity.get("mode") == "EXISTING":
        if not profile:
            return False
        if choice.get("mode") == "KEEP" or not website and not choice:
            website = profile.get("website") if profile.get("is_published") else None
        elif not choice and profile.get("website") and profile["website"] != website:
            return False
    return bool(website and row.context_key == _context(row.run_id, ordinal, identity, website))


def _basis(state, run, ordinal, candidate, user_id):
    level = candidate["fields"].get("enrichment")
    if (candidate["type"] != "actor" or candidate.get("excluded") or candidate.get("problems")
            or level not in ("TARGETED", "EXTENDED") or user_id != run.requested_by_id
            or not site_search._enabled(user_id, registry=True)
            or not site_search.frozen_actor_basis(run.draft_id, ordinal)):
        return None
    result, frozen = review._results(run, ordinal)
    latest = review._latest(result)
    if result.outcome == "SKIPPED" or latest and latest.status == "SKIPPED":
        return None
    decisions = latest.decisions if latest else {}
    identity = decisions.get("identity", {})
    choice = decisions.get("fields", {}).get("website", {})
    website = review_choices.effective_value(candidate, decisions, "website")
    automatic = False
    if identity.get("mode") != "EXISTING" and not website:
        return None
    match = live_matches.current(state, run, ordinal, candidate, frozen, latest)
    if identity.get("mode") == "EXISTING":
        targets, _ = review._targets(match, state)
        actor = identity["target_id"]
        if not any(hit["id"] == actor and hit["stamp"] == identity["stamp"]
                   and not hit.get("conflicts") for hit in targets):
            return None
        _, profile = review._visible_profile("actor", actor, state, user_id)
        if not profile:
            return None
        existing = profile.get("website")
        if choice and choice.get("crm_stamp") != review_choices.profile_stamp(actor, {"website":existing}):
            return None
        if not choice and website and existing and website != existing:
            return None  # Competing sites must be resolved explicitly in the field.
        if choice.get("mode") == "KEEP" or not website and not choice:
            if not profile.get("is_published"):
                return None
            website = existing
        automatic = bool(profile.get("is_published") and existing and existing == website)
    elif identity.get("mode") == "CREATE":
        if identity.get("comparison") != match.data.get("comparison"):
            return None
    elif not review._proposes_create(match):
        return None
    if (not isinstance(website, str) or not website.lower().startswith("https://") or len(website)>200
            or any(ch.isspace() or ch in "?#@\\" for ch in website)):
        return None
    root = enrichment.official_root(website)
    if not root or site_search._private_overlap(run.draft.payload, urlsplit(root).hostname):
        return None
    context = _context(run.pk, ordinal, identity, website)
    return Basis(website, root, latest.revision if latest else 0, context,
                 2 if level=="TARGETED" else 4, ordinal, automatic)


def _page_key(url):
    return _key([enrichment.website_host(url), urlsplit(url).path or "/"])


def _worker_used_root(run, basis):
    # A timeout may leave no source URL. Reconstruct the root from the same
    # plan and register response the worker used, including www aliases.
    rows = ImportAnalysisResult.objects.filter(
        task__run=run, ordinal=basis.ordinal, task__kind__in=("ENRICH_PLAN", "PROVIDER"),
        task__operation__lte=3,
    ).values_list("task__operation", "data")
    data = dict(rows)
    root = (data.get(1, {}).get("values", {}).get("official_website")
            or data.get(2, {}).get("values", {}).get("official_website")
            or data.get(0, {}).get("official_root")
            or data.get(3, {}).get("source", {}).get("url"))
    return not root or enrichment.website_host(root) == enrichment.website_host(basis.root)


def _history(run, basis):
    """Charge even a lost response. Do not spend a second call on the same page."""
    original = ImportAnalysisAttempt.objects.filter(
        task__run=run, task__ordinal=basis.ordinal, task__kind="PROVIDER",
        task__operation__range=(3,6), transport_started_at__isnull=False,
    ).count()
    rows = list(ImportOfficialLookup.objects.filter(run=run, ordinal=basis.ordinal).order_by("slot"))
    active = [row for row in rows if row.context_key == basis.context]
    remaining = max(0, basis.limit-original-len(rows))
    sources = [dict(id=row.pk, provider="OFFICIAL", **row.proposal) for row in active if row.proposal]
    if active:
        status = "FOUND" if sources else active[-1].outcome
        if status == "LEASED":
            status = "BUSY" if active[-1].lease_until > analysis.clock() else "FAILED"
    elif any(row.source_key == _page_key(basis.root) for row in rows):
        status = "USED"
    elif not remaining:
        status = "EXHAUSTED"
    elif original and _worker_used_root(run, basis):
        status = "USED"
    else:
        status = "AVAILABLE"
    return dict(status=status, website=basis.website, sources=sources, remaining=remaining, automatic=basis.automatic)


def option(state, run, ordinal, candidate, user_id):
    basis = _basis(state, run, ordinal, candidate, user_id)
    if basis is None:
        return None
    result = _history(run, basis)
    if result["status"] == "AVAILABLE":
        latest = review._latest(review._results(run, ordinal)[0])
        if latest and latest.status == "APPROVED":
            return None
    return result


def _fetch_page(url, **policy):
    # The API runs on request threads. The worker's process-wide signal timer
    # would interrupt an unrelated request here. Share one deadline across
    # DNS, TLS, optional canonical redirect and read, rejecting late results.
    deadline = monotonic() + enrichment.TIMEOUT[enrichment.OFFICIAL]

    def connect(scheme, host, port, ip, connection_timeout, read_timeout):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError()
        return fetch._default_connection_factory(
            scheme, host, port, ip, min(connection_timeout, remaining), min(read_timeout, remaining),
        )

    response = fetch.fetch_external_resource(url, **policy, connection_factory=connect)
    if monotonic() >= deadline:
        raise TimeoutError()
    return response


def _read(url):
    """No raw HTML, contact collection, arbitrary paths or model in this route."""
    try:
        outcome, data = enrichment.official_lookup(url, fetch=_fetch_page)
    except SecureImageFetchError as exc:
        return ("NOT_FOUND" if exc.http_status==404 else "FAILED"), {}, []
    except (OSError, ValueError, RecursionError):
        return "FAILED", {}, []
    if outcome not in ("FOUND", "NO_RESULT"):
        return "FAILED", {}, []
    source = data["source"]["url"]
    if enrichment.website_host(source) != enrichment.website_host(url):
        return "CONFLICT", {}, []
    values = data["values"]
    fields, music = enrichment.supported_links(values)
    if values.get("description"):
        fields["description"] = values["description"][:enrichment.MAX_DESCRIPTION]
    links = data.get("official_links", {})
    pages = [links[key] for key in ("ABOUT","CONTACT","MUSIC") if key in links]
    if not fields and not music:
        return "NO_RESULT", {}, pages
    return "FOUND", dict(url=source, fields=fields, music=music), pages


def lookup(*, ordinal, expected_revision, website, confirmed, **scope):
    if confirmed is not True or type(expected_revision) is not int:
        raise review.ReviewError("OFFICIAL_SITE_ACCESS_DENIED")

    def check(state, run):
        candidate = review._candidate(run, ordinal)
        basis = _basis(state, run, ordinal, candidate, scope["user_id"])
        if basis is None or basis.website != website:
            raise review.ReviewError("OFFICIAL_SITE_ACCESS_DENIED")
        if basis.revision != expected_revision:
            raise review.ReviewError("STALE_REVISION")
        return basis

    with review._current(**scope) as (state, run):
        basis = check(state, run)
        history = _history(run,basis)
        if history["status"] != "AVAILABLE":
            return history
        latest = review._latest(review._results(run,ordinal)[0])
        if latest and latest.status == "APPROVED":
            raise review.ReviewError("OFFICIAL_SITE_ACCESS_DENIED")

    pending = [basis.root]
    while pending:
        url = pending.pop(0)
        with review._current(**scope) as (state, active):
            if run.pk != active.pk or check(state, active) != basis:
                raise review.ReviewError("STALE_REVISION")
            history = _history(active,basis)
            if url == basis.root and history["status"] != "AVAILABLE" or not history["remaining"]:
                return history
            if not analysis._provider_seat(enrichment.OFFICIAL):
                return history if history["sources"] else dict(history,status="BUSY")
            reservation = ImportOfficialLookup.objects.create(
                run=active, ordinal=ordinal, slot=basis.limit-history["remaining"]+1,
                context_key=basis.context, source_key=_page_key(url), lease_until=analysis.clock()+analysis.LEASE,
            )
        # Release database and storage locks during transport. Recheck on return
        # and before each follow-up. A lost response permanently spends its slot.
        status, proposal, pages = _read(url)
        try:
            with review._current(**scope) as (state, active):
                if active.pk != run.pk or check(state,active) != basis or analysis.clock() >= reservation.lease_until:
                    raise review.ReviewError("STALE_REVISION")
                reservation.outcome, reservation.proposal = status, proposal
                reservation.save(update_fields=("outcome","proposal"))
                history = _history(active,basis)
        except review.ReviewError:
            ImportOfficialLookup.objects.filter(pk=reservation.pk, outcome="LEASED").update(outcome="STALE")
            raise
        if status not in ("FOUND","NO_RESULT") or not history["remaining"]:
            break
        if url == basis.root:
            pending = pages[:history["remaining"]]
    return history
