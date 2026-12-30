"""Opt-in supplements to an immutable analysis. GET never enqueues or calls a provider."""
from datetime import UTC, datetime, timedelta
from time import monotonic

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from crm.models import ImportModelOffer as Offer
from . import analysis, enrichment, jobs, model_package, model_provider as provider, review, review_choices, rules

LEASE = timedelta(seconds=provider.TIMEOUT + 15)


def _reply(status, tasks=(), **extra):
    return dict(status=status, sources=[], tasks=dict.fromkeys(tasks, status), **extra)


def _identity(decisions):
    return decisions.get("identity") or {"mode": "CREATE"}


def _anchors(candidate, decisions, profile):
    result = []
    for field in ("name", "website", "org_number"):
        choice = decisions.get("fields", {}).get(field)
        if choice and "model_id" in choice:
            # An applied model proposal cannot become fresh input to this grant.
            value = candidate["fields"].get(field)
            choice = None
        else:
            value = review_choices.effective_value(candidate, decisions, field)
        if not value and (not choice or choice["mode"] == "KEEP"):
            value = profile.get(field)
        result.append(value or "")
    return result


def _context(candidate, decisions, profile):
    return jobs.digest([_identity(decisions), _anchors(candidate, decisions, profile)])


def current_choice(candidate, decisions, profile, choice):
    # Only STAGING_JOB may persist an explicitly selected field. Its context
    # remains checkable even after the temporary evidence package is purged.
    return choice.get("model_context") == _context(candidate, decisions, profile)


def _basis(state, run, offer, user_id, expected):
    if offer.expires_at <= timezone.now():
        return None, _reply("EXPIRED")
    package = model_package.for_run(run, rules.effective(run.draft.payload))
    if not package or offer.grant != package.grant or offer.ordinal not in package.actors:
        return None, _reply("STALE" if model_package.enabled() else "UNAVAILABLE")
    actor = package.actors[offer.ordinal]
    detail = review._detail(state, run, offer.ordinal, user_id)
    current = detail["review"]
    decisions = current["decisions"]
    identity = _identity(decisions)
    if current["revision"] != expected or current["status"] in ("STALE", "SKIPPED", "APPROVED", "UNRESOLVED"):
        return None, _reply("STALE", package.tasks)
    if (not (decisions.get("identity") or detail["proposed_identity"])
            or any(p["code"] in ("STALE_MATCH_CONTEXT", "IDENTITY_REQUIRES_CHOICE", "ORGANIZATION_NUMBER_MISMATCH")
                   for p in current["problems"])):
        return None, _reply("IDENTITY_REQUIRED", package.tasks)
    profile = {}
    if identity["mode"] == "EXISTING":
        hit = next((m for m in detail["matches"] if m["id"] == identity["target_id"]
                    and m["stamp"] == identity["stamp"] and not m.get("conflicts")), None)
        profile = (hit or {}).get("profile") or {}
        if not profile.get("is_published") or profile.get("name") != actor["name"]:
            return None, _reply("IDENTITY_REQUIRED", package.tasks)
    candidate = detail["candidate"]
    name, website, number = _anchors(candidate, decisions, profile)
    if name != actor["name"] or "name" in decisions.get("fields", {}):
        return None, _reply("STALE", package.tasks)
    host = enrichment.website_host(actor["url"])
    if any(value and enrichment.website_host(value) != host for value in (website, profile.get("website"))):
        return None, _reply("STALE", package.tasks)
    if actor["require_website"] and not website:
        return None, _reply("NO_BASIS", package.tasks)
    numbers = {enrichment.organization_number(value) for value in
               (number, profile.get("org_number"), candidate["fields"].get("org_number")) if value}
    if None in numbers or len(numbers) > 1 or any(
        "org_number" in option["fields"] and numbers and enrichment.organization_number(option["fields"]["org_number"]) not in numbers
        for option in actor["evidence"].get("IDENTITY", {}).values()
    ):
        return None, _reply("IDENTITY_REQUIRED", package.tasks)
    context = _context(candidate, decisions, profile)
    if offer.context_key and offer.context_key != context:
        return None, _reply("STALE", package.tasks)
    return (package, actor, context), None


def _found(offer, package, actor):
    tasks, sources = {}, []
    for index, task in enumerate(package.tasks):
        choice = offer.choices.get(task)
        if not choice:
            tasks[task] = "NO_BASIS"
            continue
        if not choice["key"]:
            tasks[task] = "ABSTAINED"
            continue
        value = actor["evidence"][task][choice["key"]]
        fields = {"description": value} if task == "EXCERPT" else value["fields"] if task == "IDENTITY" else value
        tasks[task] = "FOUND"
        sources.append(dict(id=offer.pk*4+index, provider="MODEL", url=actor["url"], fields=fields,
                            reason=choice["reason"], task=task))
    return dict(status="FOUND" if sources else "ABSTAINED", model_id=settings.IMPORT_MODEL_ID, sources=sources, tasks=tasks,
                selectable=package.selectable, warning=provider.budget(package.tier)["warning"])


def result(state, run, ordinal, user_id, expected, *, enqueue=False):
    if run.requested_by_id != user_id:
        raise review.ReviewError("ACCESS_DENIED")
    from . import research_automation as c1
    if c1.designated(run.draft.job_id):
        return _reply(c1.request(state, run, ordinal, expected, enqueue=enqueue))
    offer = Offer.objects.select_for_update().filter(run=run, ordinal=ordinal).exclude(status__in=("CLOSED", "RESEARCH")).exclude(status__startswith="C1_").first()
    if not offer:
        raise review.ReviewError("ACCESS_DENIED")
    basis, failure = _basis(state, run, offer, user_id, expected)
    if failure:
        return failure
    package, actor, context = basis
    if offer.status == "READY":
        if not enqueue:
            return _reply("NO_BASIS", package.tasks)
        offer.context_key = context
        offer.queued_at = analysis.clock()
        offer.review_revision = expected
        # Count a budget stop once per eligible card. Polling never changes it.
        offer.status = "QUEUED" if provider.budget(package.tier)["remaining"] else "EXHAUSTED"
        offer.save()
    if offer.status in ("QUEUED", "SENT"):
        if offer.review_revision != expected:
            return _reply("STALE", package.tasks)
        if (offer.started_at or offer.queued_at) + LEASE <= timezone.now():
            return _reply("UNAVAILABLE", package.tasks)
        return _reply("PENDING", package.tasks)
    if offer.status in ("FOUND", "ABSTAINED"):
        return _found(offer, package, actor)
    return _reply(offer.status, package.tasks)


def select(state, run, ordinal, user_id, expected, command, candidate, decisions):
    response = result(state, run, ordinal, user_id, expected)
    field = command["field"]
    source = next((s for s in response["sources"] if s["id"] == command["source_id"]), None)
    if not response.get("selectable") or not source or not isinstance(field, str) or field not in source["fields"]:
        raise review.ReviewError("STALE_REVISION")
    value = review_choices.validated_value(field, source["fields"][field])
    context = Offer.objects.get(run=run, ordinal=ordinal).context_key
    return review._bind_field(state, run, candidate, decisions, field, {
        "mode": "VALUE", "value": value, "model_id": source["id"], "model_context": context, "model_url": source["url"],
    }, command.get("expected_stamp"))


def _claim(row, scope):
    with review._current(**scope) as (state, run):
        offer = Offer.objects.select_for_update().filter(pk=row.pk, run=run, status="QUEUED").first()
        if not offer:
            return None
        now = analysis.clock()
        if offer.queued_at + LEASE <= now or offer.expires_at <= now + LEASE:
            offer.status = "EXPIRED"
        else:
            basis, failure = _basis(state, run, offer, scope["user_id"], offer.review_revision)
            if failure:
                offer.status = failure["status"]
            else:
                package, actor, _ = basis
                body = provider.request(actor["name"], package.tier, actor["evidence"])
                credential = provider.credential()
                if not body or not credential:
                    offer.status = "UNAVAILABLE"
                elif not analysis._provider_seat(enrichment.MODEL):
                    return None
                elif not provider.reserve(package.tier):
                    offer.status = "EXHAUSTED"
                else:
                    offer.status = "SENT"
                    offer.started_at = analysis.clock()
                    offer.save()
                    return package.tier, body, credential
        offer.save()
        return None


def _finish(row, scope, tier, response, elapsed):
    with review._current(**scope) as (state, run):
        offer = Offer.objects.select_for_update().filter(pk=row.pk, run=run, status="SENT").first()
        if not offer:
            return
        offer.elapsed_ms = elapsed
        basis, failure = _basis(state, run, offer, scope["user_id"], offer.review_revision)
        accounted = provider.reconcile(tier, response)
        if failure:
            offer.status = failure["status"]
        elif not accounted or elapsed > provider.TIMEOUT*1000 or analysis.clock() >= offer.started_at + LEASE:
            offer.status = "UNAVAILABLE"
        else:
            choices = provider.validate(response, basis[1]["evidence"])
            if choices:
                offer.choices = choices
                offer.status = "FOUND" if any(c["key"] for c in choices.values()) else "ABSTAINED"
            else:
                offer.status = "UNAVAILABLE"
        offer.save()


def run_one():
    """Only called by the ordinary staging worker after its database and environment checks."""
    if not model_package.enabled():
        return False
    row = Offer.objects.filter(status="QUEUED").select_related("run__draft__job").order_by("queued_at", "id").first()
    if not row:
        return False
    draft = row.run.draft
    scope = dict(job_id=draft.job_id, user_id=row.run.requested_by_id,
                 tenant_id=draft.job.tenant_id, revision=draft.revision)
    try:
        work = _claim(row, scope)
        if not work:
            return False
        tier, body, credential = work
        start = monotonic()
        response = provider.send(body, credential)
        _finish(row, scope, tier, response, int((monotonic()-start)*1000))
    except jobs.DraftError:
        Offer.objects.filter(pk=row.pk, status__in=("QUEUED", "SENT")).update(status="STALE")
    return True


def mark_trial(run_id):
    # Keep only an irreversible trial flag until job erasure. The out-of-range
    # ordinal cannot identify an actor or be used to request a new proposal.
    Offer.objects.get_or_create(
        run_id=run_id, ordinal=20000,
        defaults=dict(status="CLOSED", expires_at=datetime(1970, 1, 1, tzinfo=UTC), grant=""),
    )


@transaction.atomic
def sweep():
    now = analysis.clock()
    Offer.objects.filter(status="SENT", started_at__lte=now-LEASE).update(status="UNAVAILABLE")
    expired = Offer.objects.select_for_update().filter(expires_at__lte=now).exclude(status="CLOSED").order_by("pk")
    rows = dict(expired.values_list("pk", "run_id"))
    for run_id in set(rows.values()):
        mark_trial(run_id)
    Offer.objects.filter(pk__in=rows).delete()
