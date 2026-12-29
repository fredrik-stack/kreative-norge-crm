"""Explicit staging-owner grants. No response cache on disk, no provider calls on GET."""
import re
from time import monotonic
from uuid import uuid4

from crm.models import ImportAnalysisResult, ImportSearchSelection as Selection, ImportSearchAttempt as Attempt
from crm.services import brave_budget
from . import analysis, image_renewal, jobs, official_site, registry_search, review, rules, site_search

PURPOSES = ("IMAGE", "REGISTRY", "OFFICIAL", "SOCIAL", "PAGE")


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
    if not _enabled(user_id):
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
        return {"available": True, "revision": state.revision, "rows": rows,
                "remaining": brave_budget.remaining(), "basis": jobs.digest(basis)}


def record(run, payload, basis, selection):
    if not _enabled(run.requested_by_id):
        if selection is not None:
            raise analysis.AnalysisError("ACCESS_DENIED")
        return
    if selection is None:
        ordinals = []
    else:
        if (not isinstance(selection, dict) or set(selection) != {"basis", "ordinals"}
                or selection["basis"] != run.basis_digest or run.requested_by_id != payload["settings"]["reviewer_id"]):
            raise analysis.AnalysisError("STALE_REVISION")
        ordinals = selection["ordinals"]
        if (not isinstance(ordinals, list) or any(type(i) is not int for i in ordinals)
                or len(set(ordinals)) != len(ordinals) or not set(ordinals) <= dict(_eligible(payload, basis)).keys()):
            raise analysis.AnalysisError("INVALID_DRAFT_COMMAND")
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


def annotate(run, user_id, rows):
    if not _enabled(user_id) or run.requested_by_id != user_id:
        return
    selected = set(Selection.objects.filter(run=run).values_list("ordinals", flat=True).first() or [])
    for row in rows:
        if row["ordinal"] in selected and row["status"] == "OPEN":
            row["search_approved"] = True


def dispatch(*, ordinal, expected_revision, purpose, feedback=None, **scope):
    if type(ordinal) is not int or not 0 <= ordinal < 20_000 or type(expected_revision) is not int or purpose not in PURPOSES:
        raise review.ReviewError("INVALID_DRAFT_COMMAND")
    with review._current(**scope) as (state, run):
        user_id = scope["user_id"]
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
            if (not run.tasks.filter(kind="IMAGE_PLAN").exists() or
                    not ImportAnalysisResult.objects.filter(task__run=run, task__kind="IMAGE_PLAN",
                                                                   ordinal=ordinal, data__deferred=True).exists()):
                return {"status": "NOT_PLANNED"}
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
                                       organization_id=detail["review"]["decisions"].get("identity", {}).get("target_id"))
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
