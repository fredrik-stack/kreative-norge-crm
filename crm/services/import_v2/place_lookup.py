"""Explicit, scoped SSR lookups. Only an editor-confirmed source may survive in the draft."""
from django.core import signing

from crm.services import place_sources
from . import jobs, profile_places, research_automation, review, site_search

SALT = "import-ssr-draft-v1"


def _binding(run, ordinal, reviewer, revision):
    # The confirmation cannot be replayed in another draft, row or user session.
    return [run.pk, run.agreement_id, ordinal, reviewer, revision]


def _authorize(ordinal, query, expected_revision, scope):
    with review._current(**scope) as (state, run):
        result, _ = review._results(run, ordinal)
        latest = review._latest(result)
        if type(expected_revision) is not int or (latest.revision if latest else 0) != expected_revision:
            raise jobs.DraftError("STALE_REVISION")
        ctx = dict(user_id=scope["user_id"], tenant_id=scope["tenant_id"], sharing_domain_id=state.sharing_domain_id)
        if (result.candidate_kind != "actor" or result.outcome == "SKIPPED"
                or latest and latest.status == "SKIPPED" or not profile_places.permitted(ctx, run.agreement_id)
                or not research_automation.discovery_allowed(run, ordinal, scope["user_id"])):
            raise jobs.DraftError("ACCESS_DENIED")
        if site_search.private_overlap(site_search.sensitive_terms(run.draft.payload), query):
            raise jobs.DraftError("INVALID_PLACE_QUERY")
        return _binding(run, ordinal, scope["user_id"], expected_revision)


def search(*, ordinal, query, expected_revision, public_place, **scope):
    if (public_place is not True or not isinstance(query, str) or not 2 <= len(query.strip()) <= 100
            or not query[0].isalpha() or any(not c.isalpha() and c not in " -’'" for c in query)):
        raise jobs.DraftError("INVALID_PLACE_QUERY")
    binding = _authorize(ordinal, query, expected_revision, scope)
    try:
        records = place_sources._ssr_records(query, variants=True)
    except (place_sources.SourceError, AttributeError, TypeError, KeyError, ValueError):
        raise jobs.DraftError("PLACE_PROVIDER_UNAVAILABLE") from None
    if binding != _authorize(ordinal, query, expected_revision, scope):
        raise jobs.DraftError("STALE_REVISION")
    results = []
    for record in records:
        item = {key: record[key] for key in ("namespace", "external_id", "version", "name", "kind",
                "country_code", "region", "municipality", "source_url", "attribution")}
        item.update(key=place_sources.record_key(record), place_type=record.get("place_type", ""))
        results.append(dict(item, confirmation_token=signing.dumps([binding, item], salt=SALT, compress=True)))
    return dict(sources=results)


def confirmed(run, ordinal, reviewer, token):
    result, _ = review._results(run, ordinal)
    latest = review._latest(result)
    if not isinstance(token, str) or len(token) > 8000:
        raise jobs.DraftError("INVALID_PLACE_CHOICE")
    try:
        binding, source = signing.loads(token, salt=SALT, max_age=900)
    except signing.BadSignature:
        raise jobs.DraftError("PLACE_CHANGED") from None
    if (result.candidate_kind != "actor" or binding != _binding(run, ordinal, reviewer, latest.revision if latest else 0)
            or not research_automation.discovery_allowed(run, ordinal, reviewer)):
        raise jobs.DraftError("PLACE_CHANGED")
    return source
