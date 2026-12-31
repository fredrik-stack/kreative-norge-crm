"""Owner-confirmed BRREG name lookup. Only the reservation survives the request."""
from django.db.models import Q

from crm.models import ImportRegistrySearch, ImportSiteSearch
from crm.services import editor_brreg
from . import analysis, enrichment, review, site_search


def _used(run, ordinal, name_key):
    return ImportRegistrySearch.objects.filter(Q(ordinal=ordinal) | Q(name_key=name_key), run=run).exists()


def option(run, ordinal, candidate, user_id):
    basis = site_search._basis(run, ordinal, candidate, user_id, registry=True)
    if not basis:
        return None
    from . import search_selection
    name, _ = basis
    keys = site_search._keys(run, ordinal, name, candidate)
    return {
        "name": name,
        "status": "USED" if _used(run, ordinal, keys["name_key"]) else "AVAILABLE",
        "confirmed": search_selection.permitted(run, ordinal, user_id) or ImportSiteSearch.objects.filter(**keys).exists(),
    }


def search(*, ordinal, public_name, expected_revision, **scope):
    def current_candidate(run):
        candidate = review._candidate(run, ordinal)
        basis = site_search._basis(run, ordinal, candidate, scope["user_id"], registry=True)
        if type(expected_revision) is not int or basis != (public_name, expected_revision):
            raise review.ReviewError("REGISTRY_SEARCH_ACCESS_DENIED")
        return candidate

    with review._current(**scope) as (_, run):
        candidate = current_candidate(run)
        name_key = site_search._keys(run, ordinal, public_name, candidate)["name_key"]
        free = analysis._provider_seat(enrichment.BRREG)
        if _used(run, ordinal, name_key):
            return {"status": "USED", "hits": []}
        if not free:
            return {"status": "BUSY", "hits": []}
        seat = ImportRegistrySearch.objects.create(
            run=run, ordinal=ordinal, name_key=name_key, lease_until=analysis.clock() + analysis.LEASE,
        )

    def check_scope():
        # The two collections are separate calls. Do not keep locks during transport.
        with review._current(**scope) as (_, active):
            if active.pk != run.pk or seat.lease_until <= analysis.clock():
                raise review.ReviewError("STALE_REVISION")
            current_candidate(active)

    status, hits = "FAILED", []
    try:
        hits = editor_brreg.lookup({"name": public_name}, before_request=check_scope, preserve_path=True)
        status = "FOUND" if hits else "EMPTY"
    except editor_brreg.RegistryError as exc:
        if exc.status == 429:
            status = "RATE_LIMITED"
    except OSError:
        pass
    finally:
        ImportRegistrySearch.objects.filter(pk=seat.pk).update(outcome=status)
    check_scope()
    return {"status": status, "hits": hits}
