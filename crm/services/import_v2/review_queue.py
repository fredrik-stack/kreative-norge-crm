"""One server-side queue and one problem projection for an authorized job."""

from collections import Counter

from crm.models import ImportAnalysisResult, ImportReviewRevision
from . import matching, review, review_basis, rules

PAGE_SIZE = 50
FILTERS = ("ALL", "NEEDS_CHOICE", "NOT_REVIEWED", "REVIEWED")


def _label(candidate, candidates_by_key):
    fields = candidate["fields"]
    kind = candidate["type"]
    if kind == "link":
        labels = [
            _label(candidates_by_key[key], {}) if key in candidates_by_key else key.split(":", 1)[1]
            for key in review_basis.references(candidate)
        ]
        return " · ".join(label for label in labels if label) or candidate["source_id"]
    return next((fields[key] for key in (
        "name", "full_name", "original_place_value", "locality", "municipality", "region",
    ) if isinstance(fields.get(key), str) and fields[key].strip()), candidate["source_id"])


def _reviewed(row):
    return row["status"] == "APPROVED" or row["status"] == "SKIPPED" and row["revision"] > 0


def snapshot(run, *, tenant_id, domain_id):
    candidates = rules.effective(run.draft.payload)
    ordinals = {candidate["key"]: ordinal for ordinal, candidate in enumerate(candidates)}
    by_key = {candidate["key"]: candidate for candidate in candidates}
    planned, matches = {}, {}
    for result in ImportAnalysisResult.objects.filter(
        task__run=run, task__kind__in=("MATCH", "REVIEW_PREP"), task__status="SUCCEEDED",
    ).select_related("task").order_by("ordinal"):
        (planned if result.task.kind == "REVIEW_PREP" else matches)[result.ordinal] = result
    if len(planned) != len(candidates) or len(matches) != len(candidates):
        raise review.ReviewError("REVIEW_ANALYSIS_REQUIRED")
    latest = {row.candidate_id: row for row in ImportReviewRevision.objects.filter(
        candidate__task__run=run,
    ).order_by("candidate_id", "-revision").distinct("candidate_id")}
    changed = matching.changed_targets(
        [{"candidate_kind": match.candidate_kind, "data": match.data} for match in matches.values()],
        tenant_id=tenant_id, domain_id=domain_id,
    )
    views = []
    for ordinal, candidate in enumerate(candidates):
        result, match = planned[ordinal], matches[ordinal]
        active_targets = [
            target for target in match.data["targets"] if (match.candidate_kind, target["id"]) not in changed
        ]
        dependencies = review.dependency_states(
            review_basis.references(candidate), ordinals, planned, matches, latest, changed,
        )
        current = review._candidate_state(
            candidate, result, match, active_targets, len(active_targets) != len(match.data["targets"]),
            latest.get(result.pk), dependencies,
        )
        views.append({
            "ordinal": ordinal,
            "kind": candidate["type"],
            "label": _label(candidate, by_key),
            "status": current["status"],
            "group": current["group"],
            "revision": current["revision"],
            "problem_count": sum(problem["severity"] != "ADVISORY" for problem in current["problems"]),
        })
    return views


def summary(rows):
    counts = Counter(row["group"] for row in rows)
    return {
        "candidate_groups": {group: counts[group] for group in review_basis.GROUPS},
        "reviewed": sum(_reviewed(row) for row in rows),
        "approved": sum(row["status"] == "APPROVED" for row in rows),
    }


def _matches_filter(row, filter_name):
    if filter_name == "REVIEWED":
        return _reviewed(row)
    if filter_name == "NOT_REVIEWED":
        return not _reviewed(row) and row["group"] != "SKIPPED"
    if filter_name == "NEEDS_CHOICE":
        return row["group"] == "NEEDS_CHOICE"
    return True


def page(*, query="", filter_name="ALL", offset=0, anchor=None, locate=None, **scope):
    if (not isinstance(query, str) or len(query) > 120 or filter_name not in FILTERS
            or type(offset) is not int or not 0 <= offset <= 20_000
            or any(value is not None and (type(value) is not int or not 0 <= value <= 20_000) for value in (anchor, locate))):
        raise review.ReviewError("INVALID_REVIEW_FILTER")

    with review._current(**scope) as (state, run):
        rows = snapshot(run, tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id)
        search = matching.normalized_name(query)
        filtered = [
            row for row in rows
            if _matches_filter(row, filter_name) and all(term in matching.normalized_name(row["label"]) for term in search.split())
        ]
        if locate is not None:
            position = next((index for index, row in enumerate(filtered) if row["ordinal"] == locate), None)
            if position is not None:
                offset = position // PAGE_SIZE * PAGE_SIZE
        previous = next((row["ordinal"] for row in reversed(filtered) if anchor is not None and row["ordinal"] < anchor), None)
        following = next((row["ordinal"] for row in filtered if anchor is not None and row["ordinal"] > anchor), None)
        present = any(row["ordinal"] == anchor for row in filtered)
        return {
            "analysis_id": run.pk,
            "analysis_revision": state.revision,
            "total": len(filtered),
            "offset": offset,
            "next_offset": offset + PAGE_SIZE if offset + PAGE_SIZE < len(filtered) else None,
            "previous_offset": max(0, offset - PAGE_SIZE) if offset else None,
            "previous": previous,
            "next": following,
            "anchor_in_filter": present,
            "rows": filtered[offset:offset + PAGE_SIZE],
            **summary(rows),
        }
