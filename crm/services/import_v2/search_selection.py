"""Explicit staging-owner grants. No response cache on disk, no provider calls on GET."""
import re
from time import monotonic
from uuid import uuid4

from crm.models import (
    BraveTrialReservation, ImportRegistrySearch, ImportReviewRevision, ImportImageRenewal, ImportAnalysisResult,
    ImportModelOffer, ImportSearchSelection as Selection, ImportSearchAttempt as Attempt,
)
from crm.services import brave_budget
from . import analysis, image_discovery, image_preparation, image_renewal, jobs, model_package, official_site, research_package, registry_search, review, rules, site_search

PURPOSES = ("IMAGE", "REGISTRY", "OFFICIAL", "SOCIAL", "PAGE", "MODEL")


def _eligible(payload, basis):
    private = site_search.sensitive_terms(payload)
    for i, c in enumerate(basis):
        if (c["type"] != "actor" or c.get("excluded") or c.get("problems") or c.get("conflicts")
                or c["fields"].get("enrichment") != "EXTENDED" or not site_search.actor_search_basis(payload, c)):
            continue
        name = " ".join((c["fields"].get("name") or "").split())
        if (not re.fullmatch(r"[\w '&+.,()/–-]{3,150}", name) or len(name.split()) > 30
                or len(re.findall(r"\d", name)) >= 6 or re.search(r"\.\w{2,}\b|^kn eierprøve", name, re.I)
                or not any(ch.isalpha() for ch in name) or site_search.private_overlap(private, name)):
            continue
        yield i, name


def _enabled(user_id):
    return brave_budget.enabled() and site_search._enabled(user_id)


def preview(*, job_id, user_id, tenant_id):
    brave = _enabled(user_id)
    if not brave and not model_package.enabled() and not (research_package.designated(job_id) and research_package.enabled()):
        return {"available": False}
    with jobs.boundary():
        state, draft, decision = analysis._scope(job_id, user_id, tenant_id, payload=True, lock_reviewer=True)
        if (draft["payload__settings__reviewer_id"] != user_id or not draft["payload"]["mapping_complete"]
                or analysis.Run.objects.filter(draft_id=draft["id"]).exists()):
            return {"available": False}
        analysis._authorize_match(user_id, state, decision.agreement_id)
        payload = draft["payload"]
        basis = rules.effective(payload)
        rows = [dict(ordinal=i, name=name) for i, name in _eligible(payload, basis)]
        digest = jobs.digest(basis)
        loader = research_package if research_package.staging_job(job_id) else model_package
        package = loader.load(dict(job_id=job_id, user_id=user_id, tenant_id=tenant_id,
                                   revision=state.revision, basis=digest), payload, basis)
        if not brave and not package:
            return {"available": False}
        if not brave:
            rows = [row for row in rows if row["ordinal"] in package.actors]
        if getattr(package, "mode", ""):
            for row in rows:
                row["place"] = package.actors.get(row["ordinal"], {}).get("place", "")
            if package.mode in ("fixture", "live"):
                brave = False
                rows = [row for row in rows if row["ordinal"] in package.actors]
        return {"available": True, "revision": state.revision, "rows": rows, "registry_only": not package,
                "remaining": brave_budget.remaining() if brave else 0, "basis": digest,
                **(dict(model=package.preview(), brave_available=brave) if package else {})}


def record(run, payload, basis, selection):
    brave = _enabled(run.requested_by_id)
    research = research_package.staging_job(run.draft.job_id)
    loader = research_package if research else model_package
    package = loader.for_run(run, basis) if loader.enabled() else None
    from . import research_automation
    if getattr(package, "mode", "") == "live":
        # C3 comparison is independent of Brave, including image prefetch.
        brave = False
    if research_automation.isolated(run.draft.job_id):
        if not package or any(c["type"] == "actor" and not c.get("excluded") and
                              c["fields"].get("enrichment") != "EXTENDED" for c in basis):
            raise analysis.AnalysisError("INVALID_DRAFT_COMMAND")
        brave = False
    approved = []
    if selection is None:
        ordinals = []
    else:
        if (not isinstance(selection, dict) or set(selection) not in ({"basis", "ordinals"}, {"basis", "ordinals", "model"})
                or selection["basis"] != run.basis_digest or run.requested_by_id != payload["settings"]["reviewer_id"]):
            raise analysis.AnalysisError("STALE_REVISION")
        ordinals = selection["ordinals"]
        if (not isinstance(ordinals, list) or any(type(i) is not int for i in ordinals)
                or len(set(ordinals)) != len(ordinals) or not set(ordinals) <= dict(_eligible(payload, basis)).keys()):
            raise analysis.AnalysisError("INVALID_DRAFT_COMMAND")
        if not brave and (ordinals or "model" not in selection):
            raise analysis.AnalysisError("ACCESS_DENIED")
        if "model" in selection:
            model = selection["model"]
            verified = getattr(package, "mode", "") == "live"
            keys = {"ordinals", "basis", "verified_context"} if verified else {"ordinals", "basis"}
            if (not package or not isinstance(model, dict) or set(model) != keys
                    or verified and model.get("verified_context") is not True
                    or model["basis"] != package.grant or not isinstance(model["ordinals"], list)
                    or any(type(i) is not int or i not in package.actors for i in model["ordinals"])
                    or len(set(model["ordinals"])) != len(model["ordinals"])):
                raise analysis.AnalysisError("ACCESS_DENIED")
            approved = model["ordinals"]
    trial = research or package is not None or model_package.staging_job(run.draft.job_id)
    if approved and getattr(package, "mode", "") == "live":
        from .research_clearance import compatible
        for ordinal in approved:
            actor = package.actors[ordinal]
            if actor["agreement"] != run.agreement_id or not compatible(actor.get("clearance"), basis[ordinal]):
                raise analysis.AnalysisError("ACCESS_DENIED")
    if approved:
        ImportModelOffer.objects.bulk_create([
            ImportModelOffer(run=run, ordinal=i, grant=package.grant, expires_at=package.expires,
                             **(dict(status=research_automation.WAIT, queued_at=analysis.clock())
                                if getattr(package, "mode", "") and package.actors[i].get("discover")
                                else dict(status=research_automation.READY if getattr(package, "mode", "")
                                          else "RESEARCH" if research else "READY")))
            for i in approved
        ])
    elif trial:
        from . import model_trial
        model_trial.mark_trial(run.pk)
    if brave_budget.enabled() or selection is not None or trial:
        Selection.objects.create(run=run, ordinals=ordinals)


def permitted(run, ordinal, user_id):
    if not _enabled(user_id) or run.requested_by_id != user_id or run.stop_code:
        return False
    selected = Selection.objects.filter(run=run).values_list("ordinals", flat=True).first()
    return bool(selected and ordinal in selected)


def _checked(state, run, ordinal, user_id, expected_revision):
    if not permitted(run, ordinal, user_id):
        raise review.ReviewError("ACCESS_DENIED")
    payload = run.draft.payload
    basis = rules.effective(payload)
    if jobs.digest(basis) != run.basis_digest or ordinal not in dict(_eligible(payload, basis)):
        raise review.ReviewError("STALE_REVISION")
    detail = review._detail(state, run, ordinal, user_id)
    current = detail["review"]
    if (current["revision"] != expected_revision or current["status"] in ("STALE", "SKIPPED", "APPROVED", "UNRESOLVED")
            or not (current["decisions"].get("identity") or detail["proposed_identity"])
            or "name" in current["decisions"].get("fields", {})
            or any(p["code"] in ("STALE_MATCH_CONTEXT", "IDENTITY_REQUIRES_CHOICE", "ORGANIZATION_NUMBER_MISMATCH")
                   for p in current["problems"])):
        raise review.ReviewError("STALE_REVISION")
    return detail


def image_basis(run, ordinal, detail, plan):
    """Only the original public identity can authorize a deferred image search."""
    decisions = detail["review"]["decisions"]
    if (not plan or not plan.get("deferred")
            or {"name", "website", "org_number", "is_published"} & decisions.get("fields", {}).keys()):
        return False
    identity = decisions.get("identity", {})
    _, frozen = review._results(run, ordinal)
    target = identity.get("target_id")
    if target is None:
        return bool(review._proposes_create(frozen) and not identity.get("comparison")
                    and not plan.get("known_site") and not detail["matches"])
    original = frozen.data["targets"]
    if (identity.get("supplement") is not None or len(original) != 1 or frozen.data.get("targets_truncated")
            or original[0].get("conflicts") or original[0]["id"] != target
            or original[0]["stamp"] != identity.get("stamp")):
        return False
    site = plan.get("known_site")
    if site and (site["id"] != target or site["stamp"] != identity["stamp"]):
        return False
    return any(hit["id"] == target and hit["stamp"] == identity["stamp"]
               and (hit.get("profile") or {}).get("is_published") for hit in detail["matches"])


def annotate(run, user_id, rows):
    from . import research_automation as c1
    if run.requested_by_id == user_id and c1.designated(run.draft.job_id) and c1.enabled():
        # A completed prefetch is still the neighbour of this card. Keep
        # its position across queue refreshes after saving unrelated fields.
        assigned = dict(ImportModelOffer.objects.filter(run=run, expires_at__gt=analysis.clock())
                        .values_list("ordinal", "status"))
        for row in rows:
            if row["ordinal"] in assigned and row["status"] == "OPEN":
                row["automatic_research"] = True
                if assigned[row["ordinal"]] == c1.READY:
                    row.update(model_approved=True, model_pending=True)
    if run.requested_by_id == user_id and model_package.enabled():
        approved = dict(ImportModelOffer.objects.filter(run=run, expires_at__gt=analysis.clock())
                        .exclude(status__in=("CLOSED", "RESEARCH")).exclude(status__startswith="C1_").values_list("ordinal", "status"))
        for row in rows:
            if row["ordinal"] in approved and row["status"] == "OPEN":
                row["model_approved"] = True
                row["model_pending"] = approved[row["ordinal"]] == "READY"
    if not _enabled(user_id) or run.requested_by_id != user_id:
        return
    selected = set(Selection.objects.filter(run=run).values_list("ordinals", flat=True).first() or [])
    package = None
    if c1.designated(run.draft.job_id):
        package = research_package.for_run(run, rules.effective(run.draft.payload))
        if not package or package.mode != "live":
            return
        selected.intersection_update(package.actors)
    elif ImportModelOffer.objects.filter(run=run).exists():
        return
    if not selected or run.stop_code:
        return
    # No provider calls on queue reads. Only unused reservations can be proposed.
    # The current card and dispatch recheck per-source eligibility and live identity.
    consumed = set(Attempt.objects.filter(run=run).values_list("ordinal", "purpose"))
    consumed.update((i, "REGISTRY") for i in ImportRegistrySearch.objects.filter(run=run).values_list("ordinal", flat=True))
    consumed.update((i, "IMAGE") for i in ImportImageRenewal.objects.filter(run=run).values_list("ordinal", flat=True))
    images = {i for i, plan in ImportAnalysisResult.objects.filter(
        task__run=run, task__kind="IMAGE_PLAN", data__deferred=True
    ).values_list("ordinal", "data") if i in selected and image_discovery.lookup_operation(plan)}
    # A manual search also spends the allowance for the next card. Match
    # the same opaque keys as the online check, without a query per actor.
    basis = rules.effective(run.draft.payload)
    remaining = brave_budget.remaining()
    changed = dict(ImportReviewRevision.objects.filter(candidate__task__run=run)
                   .order_by("candidate_id", "-revision").distinct("candidate_id")
                   .values_list("candidate__ordinal", "decisions__fields"))
    spent = set()
    for debit in BraveTrialReservation.objects.filter(purpose__in=("OFFICIAL", "SOCIAL")).values(
            "purpose", "name_key", "candidate", "number_key", "query_key"):
        purpose = debit.pop("purpose")
        spent.update((purpose, key, value) for key, value in debit.items() if value)
    for row in rows:
        i = row["ordinal"]
        if i not in selected or row["status"] != "OPEN":
            continue
        row["search_approved"] = True
        fields = basis[i]["fields"]
        edited = set(changed.get(i) or {})
        plan = []
        if remaining and not edited & {"name", "website", "org_number"}:
            name = " ".join(fields["name"].split())
            keys = site_search._keys(run, i, name, basis[i])
            for purpose in ("SOCIAL", "OFFICIAL"):
                if purpose == "OFFICIAL" and fields.get("website"):
                    continue
                if purpose == "SOCIAL" and all(fields.get(k) or k in edited for k in site_search.enrichment.SOCIAL_FIELDS.values()):
                    continue
                tokens = brave_budget._tokens(keys, site_search._query(name, purpose))
                if not any((purpose, k, v) in spent for k, v in tokens.items()):
                    plan.append(purpose)
        if not fields.get("org_number") and not edited & {"name", "org_number"}:
            plan.append("REGISTRY")
        if row.get("match_status") != "NONE":
            plan.append("PAGE")
        if remaining and i in images and not edited & {"name", "website", "org_number", "is_published"}:
            plan.append("IMAGE")
        # The independent worker owns official pages and both register searches.
        # Brave web hints are optional and never feed its verified field pipeline.
        if package and row.get("automatic_research") and package.actors[i].get("discover"):
            plan = [purpose for purpose in plan if purpose == "IMAGE"]
        from . import research_clearance
        if not research_clearance.network(run, i):
            plan = [p for p in plan if p == "REGISTRY"]
        row["search_pending"] = [purpose for purpose in plan if (i, purpose) not in consumed]


def dispatch(*, ordinal, expected_revision, purpose, feedback=None, **scope):
    if type(ordinal) is not int or not 0 <= ordinal < 20_000 or type(expected_revision) is not int or purpose not in PURPOSES:
        raise review.ReviewError("INVALID_DRAFT_COMMAND")
    with review._current(**scope) as (state, run):
        user_id = scope["user_id"]
        if purpose == "MODEL" and feedback is None:
            from . import model_trial
            return model_trial.result(state, run, ordinal, user_id, expected_revision, enqueue=True)
        if purpose == "MODEL":
            raise review.ReviewError("INVALID_DRAFT_COMMAND")
        if not permitted(run, ordinal, user_id):
            raise review.ReviewError("ACCESS_DENIED")
        key = dict(run=run, ordinal=ordinal, purpose=purpose)
        if feedback is not None:
            if feedback not in ("RELEVANT", "WRONG", "EXPIRED"):
                raise review.ReviewError("INVALID_DRAFT_COMMAND")
            if not Attempt.objects.filter(**key, offered__gt=0).update(feedback=feedback):
                raise review.ReviewError("INVALID_DRAFT_COMMAND")
            return {"status": "RECORDED"}
        detail = _checked(state, run, ordinal, user_id, expected_revision)
        name = " ".join(detail["candidate"]["fields"]["name"].split())
        opt = detail.get({"REGISTRY": "brreg_search", "PAGE": "official_site"}.get(purpose, "site_search"))
        if purpose == "IMAGE":
            plan = ImportAnalysisResult.objects.filter(task__run=run, task__kind="IMAGE_PLAN",
                ordinal=ordinal, data__deferred=True).values_list("data", flat=True).first()
            if not image_basis(run, ordinal, detail, plan) or not image_discovery.lookup_operation(plan):
                return {"status": "NOT_PLANNED"}
            organization_id = detail["review"]["decisions"].get("identity", {}).get("target_id")
            try:
                _, _, selection, _ = image_preparation._scope(**scope, ordinal=ordinal, organization_id=organization_id)
                if image_renewal.latest(run, ordinal):
                    return {"status": "USED"}
                if image_renewal._protected(run, ordinal, selection):
                    return {"status": "NOT_PLANNED"}
            except image_preparation.ImagePreparationError as exc:
                if str(exc) == "IMAGE_HOME_ACCESS_DENIED":
                    return {"status": "NOT_PLANNED"}
                raise
        elif purpose == "PAGE" and (not opt or not opt.get("automatic")):
            return {"status": "NOT_PLANNED"}
        elif not opt or (opt.get("purposes", {}).get("SOCIAL") if purpose == "SOCIAL" else opt["status"]) != "AVAILABLE":
            return {"status": "NOT_PLANNED"}
        attempt, new = Attempt.objects.get_or_create(**key)
        if not new:
            return {"status": "USED"}

    start = monotonic()
    status, offered = "UNKNOWN", 0
    try:
        args = dict(scope, ordinal=ordinal)
        if purpose == "IMAGE":
            image = image_renewal.renew(**args, prefetch=True, operation_id=uuid4(),
                                       expected_revision=expected_revision, organization_id=organization_id)
            result = {"status": image["suggestions"]["status"]}
            offered = len(image["candidates"])
        elif purpose == "PAGE":
            result = official_site.lookup(**args, expected_revision=expected_revision, website=opt["website"], confirmed=True)
            offered = len(result.get("sources", []))
        elif purpose == "REGISTRY":
            result = registry_search.search(**args, expected_revision=expected_revision, public_name=name)
            offered = len(result["hits"])
        else:
            result = site_search.search(**args, expected_revision=expected_revision, public_name=name, purpose=purpose)
            offered = len(result["domains"])
        status = result["status"]
        with review._current(**scope) as (current, active):
            if run.pk != active.pk:
                raise review.ReviewError("STALE_REVISION")
            _checked(current, active, ordinal, user_id, expected_revision)
        return result
    finally:
        Attempt.objects.filter(pk=attempt.pk).update(elapsed_ms=int((monotonic()-start)*1000),
                                                     outcome=status, offered=offered)
