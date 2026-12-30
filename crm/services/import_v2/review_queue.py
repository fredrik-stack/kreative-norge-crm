"""One server-side queue and one problem projection for an authorized job."""

import re

from collections import Counter, defaultdict

from crm.services import geography, places
from crm.services.shared_editorial_tags import SharedTagError
from crm.models import ImportAnalysisResult, ImportReviewRevision
from . import live_matches, matching, profile_places, review, review_basis, review_links, rules

PAGE_SIZE = 50
FILTERS = ("ALL", "NEEDS_CHOICE", "NOT_REVIEWED", "REVIEWED")


def _label(candidate, candidates_by_key):
    fields = candidate["fields"]
    kind = candidate["type"]
    ref = next(iter(candidate.get("refs", [])), {})
    missing = "Navn mangler" + (f" · rad {ref['row']}" if ref.get("row") else "")
    if kind == "link":
        labels = [
            _label(candidates_by_key[key], {}) if key in candidates_by_key else missing
            for key in review_basis.references(candidate)
        ]
        return " · ".join(label for label in labels if label) or missing
    return next((fields[key] for key in (
        "name", "full_name", "original_place_value", "locality", "municipality", "region",
    ) if isinstance(fields.get(key), str) and fields[key].strip()), missing)


def _reviewed(row):
    return row["status"] == "APPROVED" or row["status"] == "SKIPPED" and row["revision"] > 0


def snapshot(run, *, tenant_id, domain_id, advice=None, user_id=None, card_state=None):
    payload = run.draft.payload
    candidates = rules.effective(payload)
    tag_rules = rules.tag_rules(payload["rules"])
    issues_by_row = defaultdict(list)
    for index, issue in enumerate(payload.get("source_problems", [])):
        for ref in issue["refs"]:
            issues_by_row[ref["sheet"], ref["row"]].append(index)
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
    related_places = defaultdict(list)
    for ordinal, candidate in enumerate(candidates):
        if candidate["type"] == "place":
            related_places[review_basis.references(candidate)[0]].append((planned[ordinal], candidate))
    matches = live_matches.batch(candidates, matches, planned, latest, tenant_id=tenant_id, domain_id=domain_id)
    changed = live_matches.changed(matches, tenant_id=tenant_id, domain_id=domain_id)
    link_dependencies = {
        ordinal: review.dependency_states(review_basis.references(candidate), ordinals, planned, matches, latest, changed, by_key)
        for ordinal, candidate in enumerate(candidates) if candidate["type"] == "link"
    }
    facts = review.decision_facts(
        run, ((result.candidate_kind, result.ordinal, latest[result.pk].decisions) for result in planned.values() if result.pk in latest),
        tenant_id=tenant_id, domain_id=domain_id, pairs=map(review.link_pair, link_dependencies.values()),
    )
    proposals = [
        profile_places.proposal(c, latest[planned[i].pk].decisions if planned[i].pk in latest else {}, matches[i])
        for i, c in enumerate(candidates) if "missing_place" in c
    ]
    if proposals:
        facts["places"].update(review.review_choices.current_places(proposals))
    if card_state is not None:
        ctx = dict(user_id=user_id, tenant_id=tenant_id, sharing_domain_id=domain_id)
        from . import completion_plan
        suggestions = profile_places.single_options(
            ((i, c["fields"]) for i, c in enumerate(candidates)
             if c["type"] == "place" and planned[i].outcome != "SKIPPED" and planned[i].pk not in latest),
            ctx, run.agreement_id, catalog=completion_plan.model_trial(card_state.job_id))
        offers = set()
        for siblings in related_places.values():
            selected = [profile_places.place_key(latest[row.pk].decisions.get("place", {}))
                        for row, _ in siblings if row.pk in latest and latest[row.pk].status == "APPROVED"]
            offers.update(profile_places.singular(
                {row.ordinal: suggestions[row.ordinal] for row, _ in siblings if row.ordinal in suggestions}, selected))
        queue = review_links.queue_context(card_state, link_dependencies.values(), facts)
    views = []
    for ordinal, candidate in enumerate(candidates):
        issue_indices = {
            index for ref in candidate["refs"] for index in issues_by_row[ref["sheet"], ref["row"]]
        }
        candidate["source_problems"] = [payload["source_problems"][index] for index in sorted(issue_indices)]
        result, match = planned[ordinal], matches[ordinal]
        active_targets = [
            target for target in match.data["targets"] if (ordinal, target["id"]) not in changed
        ]
        dependencies = list(link_dependencies[ordinal]) if ordinal in link_dependencies else review.dependency_states(
            review_basis.references(candidate), ordinals, planned, matches, latest, changed, {},
        )
        owner = review_basis.references(candidate)[0] if candidate["type"] == "place" else candidate["key"]
        dependencies += review.place_relations_for_candidate(
            candidate, related_places[owner], latest, facts["places"], current_ordinal=ordinal,
            owner_decisions=latest[result.pk].decisions if result.pk in latest else {},
        )
        selected = latest[result.pk].decisions if result.pk in latest else {}
        _, profile = review._crm_context(candidate["type"], selected, dependencies, facts)
        candidate = rules.review_tags(candidate, tag_rules, profile)
        preview = None
        if card_state is not None and ordinal in link_dependencies:
            for dep in dependencies:
                i = dep["ordinal"]
                if i in planned and i in matches:
                    saved = latest.get(planned[i].pk)
                    dep["_link_context"] = (candidates[i], saved.decisions if saved else {},
                                            review._proposes_create(matches[i]))
            preview = review_links.link_detail(card_state, candidate, selected, dependencies, user_id,
                                               facts["links"].get(review.link_pair(dependencies)), queue=queue)
        current = review._candidate_state(
            candidate, result, match, active_targets, len(active_targets) != len(match.data["targets"]),
            latest.get(result.pk), dependencies, facts | {"link_problem": preview["problem"]} if preview else facts,
        )
        if card_state is not None and current["status"] != "SKIPPED":
            # Mirror the editable card before grouping and paging. Finalization,
            # approval and non-card queues still use the unmodified problems.
            current["problems"] = [
                p for p in current["problems"]
                if not (p["code"] == "PLACE_REQUIRES_CHOICE" and (p["dependency"] or {}).get("ordinal") in offers)
                and not (p["code"] == "DEPENDENCY_REQUIRED" and preview and not preview["problem"])
            ]
            required = [p for p in current["problems"] if p["severity"] != "ADVISORY"]
            blocked = any(p["code"] in review_basis.HARD_PROBLEMS for p in required)
            current["group"] = "BLOCKED" if blocked else "NEEDS_CHOICE" if required else "READY"
        views.append({
            "ordinal": ordinal,
            "kind": candidate["type"],
            **live_matches.summary(match, active_targets, len(active_targets) != len(match.data["targets"]),
                                   selected.get("identity", {})),
            **({"confirmed_from_profile": True} if candidate["type"] == "place" and
               result.pk in latest and latest[result.pk].decisions.get("via_profile") and
               current["status"] in ("APPROVED", "SKIPPED") else {}),
            "label": _label(candidate, by_key),
            "status": current["status"],
            "group": current["group"],
            "revision": current["revision"],
            "problem_count": sum(problem["severity"] != "ADVISORY" for problem in current["problems"]),
        })
    if advice is not None:
        advice.update(_offices(
            run, candidates, planned, latest, views,
            user_id=user_id, tenant_id=tenant_id, sharing_domain_id=domain_id,
        ))
    return views


def _offices(run, candidates, planned, latest, views, **ctx):
    """Count each actor/person once per office. A relation never supplies a person's place."""
    owners = {}
    choices = defaultdict(list)
    revisions = {}
    for ordinal, candidate in enumerate(candidates):
        if candidate["type"] in ("actor", "person"):
            owners[candidate["key"]] = ordinal
            record = latest.get(planned[ordinal].pk)
            choice = record.decisions.get("profile_place", {}) if record else {}
            if choice.get("mode") == "SELECT" and views[ordinal]["status"] not in ("STALE", "SKIPPED"):
                choices[candidate["key"]].append(choice)
                revisions[choice["place_id"]] = max(revisions.get(choice["place_id"], 0), choice["revision"])
        elif candidate["type"] == "place":
            record = latest.get(planned[ordinal].pk)
            value = record.decisions.get("place", {}) if record and views[ordinal]["status"] not in ("STALE", "SKIPPED") else {}
            owner = review_basis.references(candidate)[0]
            if views[ordinal]["status"] == "SKIPPED" or value.get("mode") == "OMIT":
                continue
            choices[owner].append(value)
            if value.get("mode") == "SELECT":
                revisions[value["place_id"]] = max(revisions.get(value["place_id"], 0), value["revision"])
    if not owners:
        return {}
    try:
        result = geography.review_advice(revisions=revisions, agreement_id=run.agreement_id, **ctx)
    except (geography.GeographicError, places.PlaceError, SharedTagError):
        return {"unavailable": True}

    per_place = defaultdict(list)
    for office in result["suggestions"]:
        for reason in office["reasons"]:
            per_place[reason["place_id"]].append((office["tenant_id"], office["name"], reason["label"]))
    foreign = {item["place_id"] for item in result["fallbacks"] if item["reason"] == "FOREIGN"}
    groups = {}
    for owner, ordinal in owners.items():
        labels = {}
        uncertain = not choices[owner]
        for value in choices[owner]:
            pk = value.get("place_id")
            valid = pk in revisions and revisions[pk] == value.get("revision")
            if not valid or not per_place[pk]:
                if valid and pk in foreign:
                    labels["FOREIGN"] = ("Utland", {"Utenfor Norge"})
                else:
                    uncertain = True
                continue
            for tenant, name, label in per_place[pk]:
                labels.setdefault(str(tenant), (name, set()))[1].add(label)
        known = [key for key in labels if key.isdecimal()]
        if uncertain or not result["ruleset_version"]:
            labels["UNKNOWN"] = ("Uavklart", {"Mangler aktivt regelsett" if not result["ruleset_version"] else "Kontroller sted"})
        if len(known) > 1:
            labels["MULTIPLE"] = ("Flere kontorer", {"Ulike geografiske treff"})
        if any(key != str(ctx["tenant_id"]) for key in known):
            labels["OTHER"] = ("Annet enn jobbkontoret", {"Avklar tilknytningen"})
        views[ordinal]["office_filters"] = ["GEO_" + key for key in labels]
        for key, (name, reasons) in labels.items():
            item = groups.setdefault(key, {"filter": "GEO_" + key, "name": name, "count": 0, "reasons": set()})
            item["count"] += 1
            item["reasons"].update(reasons)
    return {"version": result["ruleset_version"], "groups": [
        item | {"reasons": sorted(item["reasons"])}
        for _, item in sorted(groups.items(), key=lambda pair: (not pair[0].isdecimal(), pair[1]["name"]))
    ]}


def summary(rows):
    counts = Counter(row["group"] for row in rows)
    return {
        "candidate_groups": {group: counts[group] for group in review_basis.GROUPS},
        "reviewed": sum(_reviewed(row) for row in rows),
        "approved": sum(row["status"] == "APPROVED" for row in rows),
    }


def _matches_filter(row, filter_name):
    if filter_name.startswith("GEO_"):
        return filter_name in row.get("office_filters", [])
    if filter_name == "REVIEWED":
        return _reviewed(row)
    if filter_name == "NOT_REVIEWED":
        return not _reviewed(row) and row["group"] != "SKIPPED"
    if filter_name == "NEEDS_CHOICE":
        return row["group"] == "NEEDS_CHOICE"
    return True


def page(*, cards=False, query="", filter_name="ALL", offset=0, anchor=None, locate=None, direction=None, **scope):
    if (not isinstance(query, str) or len(query) > 120 or not isinstance(filter_name, str)
            or (filter_name not in FILTERS and not re.fullmatch(r"GEO_(?:[1-9][0-9]{0,18}|MULTIPLE|OTHER|FOREIGN|UNKNOWN)", filter_name))
            or type(offset) is not int or not 0 <= offset <= 20_000
            or direction not in (None, "previous", "next") or direction is not None and anchor is None
            or any(value is not None and (type(value) is not int or not 0 <= value <= 20_000) for value in (anchor, locate))):
        raise review.ReviewError("INVALID_REVIEW_FILTER")

    with review._current(**scope) as (state, run):
        advice = {}
        rows = snapshot(run, tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id,
                        user_id=scope["user_id"], advice=advice, card_state=state if cards else None)
        if cards:
            from . import review_cards
            basis = rules.effective(run.draft.payload)
            rows = review_cards.queue(basis, rows)
            if locate is not None and not any(row["ordinal"] == locate for row in rows):
                # The final check references individual records, including nested places.
                members, owners, places = review_cards.index(basis)
                parent = next((i for i, values in places.items() if locate in values), locate)
                candidates = owners.get(parent) or {i for i, pairs in members.items()
                                                    if any(link == parent for _, link in pairs)} or {parent}
                roots = [row for row in rows if row["ordinal"] in candidates]
                if roots:
                    locate = min(roots, key=lambda row: row["status"] == "SKIPPED")["ordinal"]
            from . import search_selection
            search_selection.annotate(run, scope["user_id"], rows)
        search = matching.normalized_name(query)
        filtered = [
            row for row in rows
            if _matches_filter(row, filter_name) and all(term in matching.normalized_name(row.get("_search", row["label"])) for term in search.split())
        ]
        for row in filtered:
            row.pop("_search", None)
        previous = next((row["ordinal"] for row in reversed(filtered) if anchor is not None and row["ordinal"] < anchor), None)
        following = next((row["ordinal"] for row in filtered if anchor is not None and row["ordinal"] > anchor and not row.get("confirmed_from_profile")), None)
        focus = previous if direction == "previous" else following if direction == "next" else locate
        if focus is not None:
            position = next((index for index, row in enumerate(filtered) if row["ordinal"] == focus), None)
            if position is not None:
                offset = position // PAGE_SIZE * PAGE_SIZE
        present = any(row["ordinal"] == anchor for row in filtered)
        return {
            "analysis_id": run.pk,
            "analysis_revision": state.revision,
            **({"actors_only": bool(rows) and all(row["kind"]=="actor" for row in rows)} if cards else {}),
            "total": len(filtered),
            "offset": offset,
            "next_offset": offset + PAGE_SIZE if offset + PAGE_SIZE < len(filtered) else None,
            "previous_offset": max(0, offset - PAGE_SIZE) if offset else None,
            "previous": previous,
            "next": following,
            "anchor": anchor,
            "focus": focus,
            "anchor_in_filter": present,
            "rows": filtered[offset:offset + PAGE_SIZE],
            **({"office_advice": advice} if advice else {}),
            **summary(rows),
        }
