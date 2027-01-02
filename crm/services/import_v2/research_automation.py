"""C1 staging grant. Contains independent clearance, never an answer or a Brave lead."""
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
from time import monotonic

from django.conf import settings
from django.utils import timezone

from crm.models import ImportModelOffer as Offer, SharedEditorialTag
from . import (enrichment, jobs, model_provider, research_build, research_campaign as billing, research_context,
               research_package as package, research_sources, research_web as web, review, rules, site_search)

FIRST_JOB = 77
FIRST_VERIFIED_JOB = 81
ROOT = Path("/run/kn-c1")
READY = "C1_READY"
WAIT = "C1_WAIT"
AWAIT_IDENTITY = "C1_IDENTITY"
ACTIVE = "C1_ACTIVE"
FAILED = "C1_STOP"


def designated(job_id):
    return (type(job_id) is int and job_id >= FIRST_JOB
            and settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"
            and str(job_id) == os.environ.get("IMPORT_C1_JOB_ID"))


def isolated(job_id):
    return designated(job_id) and os.environ.get("IMPORT_C1_MODE") != "live"


def enabled():
    return (settings.IMPORT_WORKER_ENVIRONMENT == "staging" and settings.DEBUG is False
            and settings.IMPORT_V2_REVIEW_ENABLED is True and settings.IMPORT_V2_ENRICHMENT_ENABLED is True
            and os.environ.get("IMPORT_C1_MODE") in ("fixture", "live")
            and bool(re.fullmatch(r"[a-f0-9]{64}", os.environ.get("IMPORT_C1_SHA256", ""))))


def annotate(card, run, ordinal, user_id):
    if run.requested_by_id != user_id or not designated(run.draft.job_id):
        return
    if isolated(run.draft.job_id):
        card["simulated"] = True
    if discovery_allowed(run, ordinal, user_id):
        card["discovery"] = True
    if card.get("research"):
        return
    row = Offer.objects.filter(run=run, ordinal=ordinal, expires_at__gt=timezone.now()).first()
    if row and row.status == "RESEARCH" and card.get("discovery"):
        card["research_status"] = "UNAVAILABLE"
    if row and row.status in (WAIT, ACTIVE, FAILED):
        card["research_status"] = "PENDING" if enabled() and row.status != FAILED else "UNAVAILABLE"


def load(scope, payload, basis):
    """Pin inputs, not outputs. The browser can only narrow the independently cleared set."""
    from .search_selection import _eligible
    if not enabled() or not designated(scope["job_id"]):
        return None
    try:
        raw = model_provider.private_bytes(ROOT / "grant.json", 32768)
        checksum = hashlib.sha256(raw).hexdigest()
        grant = model_provider.parse(raw)
        mode = os.environ["IMPORT_C1_MODE"]
        batch = billing.batch_for(grant, checksum, "editor")
        slots = batch.initial if batch else range(106, 111)
        fields = {*scope, "cases", "mode", "issued", "expires", "agreement"}
        if batch:
            fields.add("batch")
        discover = "discovery" in grant
        # A C1/C2 operator file cannot be used as a new grant, even when
        # its pin is still correct. The offline fixture has no transport.
        if mode == "live" and (not discover or scope["job_id"] < FIRST_VERIFIED_JOB):
            return None
        if discover:
            if not batch or grant["discovery"] != "verified-v1" or mode != "live":
                return None
            fields.update({"discovery", "rounds"})
        if (checksum != os.environ["IMPORT_C1_SHA256"] or grant["mode"] != mode
                or set(grant) != fields or type(grant["agreement"]) is not int
                or not isinstance(grant["cases"], list) or batch and len(grant["cases"]) != len(slots)
                or any(type(grant[k]) is not type(v) or grant[k] != v for k, v in scope.items())
                or jobs.digest(basis) != scope["basis"] or scope["user_id"] != settings.BRAVE_IMAGE_SEARCH_USER_ID
                or scope["user_id"] != payload["settings"]["reviewer_id"]
                or not 1 <= len(grant["cases"]) <= (12 if discover else 5)):
            return None
        issued, expires = [datetime.fromisoformat(grant[k]) for k in ("issued", "expires")]
        if not issued <= timezone.now() < expires <= issued + timedelta(hours=24):
            return None
        private = site_search.sensitive_terms(payload)
        eligible = dict(_eligible(payload, basis))
        actors = {}
        for item in grant["cases"]:
            if discover:
                from .research_clearance import valid
                if (set(item) != {"ordinal", "slot", "name", "place", "arm", "clearance"}
                        or item["arm"] not in research_context.ARMS or not valid(item["clearance"])):
                    return None
                item = dict(item, site="", directories=[], registry="")
                if not all(research_context.public_label(item[k]) for k in ("name", "place")):
                    return None
            expected = {"ordinal", "slot", "name", "place", "site", "directories", "registry"}
            if discover:
                expected.update({"clearance", "arm"})
            if set(item) != expected:
                return None
            i, slot = item["ordinal"], item["slot"]
            name, place, site = item["name"], item["place"], item["site"]
            if (type(i) is not int or not name or eligible.get(i) != name or i in actors
                    or type(slot) is not int or slot not in slots
                    or any(old["slot"] == slot or old["name"] == name for old in actors.values())
                    or not isinstance(item["directories"], list) or len(item["directories"]) > 3
                    or len(set(item["directories"])) != len(item["directories"]) or site in item["directories"]
                    or site_search.private_overlap(private, name + " " + place)):
                return None
            web.request(name, place, model=web.ASTRA, tools=8)
            for url in [*item["directories"], *([site] if site else [])]:
                host = package._official(url, private)
                if mode == "fixture" and not host.endswith(".example.org"):
                    return None
            if item["registry"] and (mode == "fixture" or not re.fullmatch("[89][0-9]{8}", item["registry"])):
                return None
            if discover:
                from .research_clearance import compatible
                if not compatible(item["clearance"], basis[i]):
                    return None
                item.update(discover=True, rounds=batch.rounds, scope=checksum)
            actors[i] = dict(item, agreement=grant["agreement"], batch=batch)
        return package.Package(jobs.digest(["C1", checksum]), web.ASTRA, actors, expires, mode)
    except (OSError, TypeError, ValueError, AttributeError, KeyError, RecursionError, OverflowError, jobs.DraftError):
        return None


def discovery_allowed(run, ordinal, user_id):
    if not designated(run.draft.job_id) or user_id != run.requested_by_id or run.stop_code:
        return False
    plan = package.for_run(run, rules.effective(run.draft.payload))
    return bool(plan and plan.mode == "live" and plan.actors.get(ordinal, {}).get("discover")
                and plan.actors[ordinal]["agreement"] == run.agreement_id
                and Offer.objects.filter(run=run, ordinal=ordinal, grant=plan.grant,
                    expires_at=plan.expires, status__in=[READY, WAIT, AWAIT_IDENTITY, ACTIVE, FAILED, "RESEARCH"]).exists())


def source_window(run, ordinal, user_id):
    """An expired trial can still show receipts, never fund a fresh lookup."""
    from . import search_selection
    if not designated(run.draft.job_id):
        return not Offer.objects.filter(run=run).exists()
    if isolated(run.draft.job_id) or not search_selection.permitted(run, ordinal, user_id):
        return False
    plan = package.for_run(run, rules.effective(run.draft.payload))
    return bool(plan and plan.mode == "live" and ordinal in plan.actors
                and plan.actors[ordinal]["agreement"] == run.agreement_id)


def _path(row):
    return ROOT / ("offer-" + str(row.pk) + ".json")


def read(row, case, payload, *, root=None):
    """Only validated proposals in the volatile volume, never raw responses or draft copies."""
    try:
        raw = model_provider.private_bytes(_path(row), 65536)
        if row.context_key != hashlib.sha256(raw).hexdigest():
            return None
        item = model_provider.parse(raw)
        language_home = item.pop("language_home", False)
        private = site_search.sensitive_terms(payload)
        context = item.pop("discovery", None)
        if case.get("discover") and (not root or item.pop("identity", None) != _identity(root)):
            return None
        actor = package._actor(item, {row.ordinal:case["name"]}, private)
        if case.get("discover"):
            from . import research_discovery
            actor["discovery"] = research_discovery.validate_context(context, private)
        elif context is not None:
            return None
        return dict(actor, language_home=language_home)
    except (OSError, TypeError, ValueError, AttributeError, KeyError, RecursionError, jobs.DraftError):
        return None


def request(state, run, ordinal, expected, *, enqueue):
    # C1 uses explicit visit dispatch. A scoped C2 selection is already
    # queued at approval. Polling and reopening never create another attempt.
    row = Offer.objects.select_for_update().filter(run=run, ordinal=ordinal,
        expires_at__gt=timezone.now()).first()
    if not enabled() or not row:
        return "UNAVAILABLE"
    if row.status == READY:
        if not enqueue:
            return "AVAILABLE"
        detail = review._detail(state, run, ordinal, run.requested_by_id)
        if detail["review"]["revision"] != expected or detail["review"]["status"] != "OPEN":
            return "STALE"
        row.context_key = _identity(detail)
        row.queued_at = timezone.now()
        row.status = WAIT
        row.review_revision = expected
        row.save(update_fields=["status", "queued_at", "review_revision", "context_key"])
    if row.status in (WAIT, ACTIVE):
        return "PENDING"
    return "FOUND" if row.status == "RESEARCH" else "UNAVAILABLE"


def resolved_identity(run, ordinal, user_id):
    # Called only on the explicit identity write, in its transaction.
    if discovery_allowed(run, ordinal, user_id):
        Offer.objects.filter(run=run, ordinal=ordinal, status=AWAIT_IDENTITY,
            started_at__isnull=True, context_key="", expires_at__gt=timezone.now()).update(
                status=WAIT, queued_at=timezone.now())


def _identity(detail):
    # Local edits to unrelated fields need not abandon an otherwise valid
    # request. A changed target must never inherit another identity's work.
    identity = detail["review"]["decisions"].get("identity")
    return jobs.digest(identity or {"mode": detail["proposed_identity"]})


def _context(row, scope, status):
    with review._current(**scope) as (state, run):
        offer = Offer.objects.select_for_update().get(pk=row.pk, run=run, status=status)
        payload = run.draft.payload
        plan = package.for_run(run, rules.effective(payload))
        if not plan or not plan.mode or offer.grant != plan.grant or offer.expires_at != plan.expires:
            raise PermissionError()
        case = plan.actors[row.ordinal]
        detail = review._detail(state, run, row.ordinal, run.requested_by_id)
        actor = dict(name=case["name"], url=case["site"], fields={}, require_website=False)
        if case.get("discover"):
            actor["discovery"] = {}
        if case["registry"]:
            actor["fields"]["org_number"] = dict(value=case["registry"])
        if case["agreement"] != run.agreement_id or detail["review"]["status"] != "OPEN":
            raise PermissionError()
        profile = package._profile(detail, actor)
        if profile is not None and case.get("discover"):
            # A changed registration (including one selected from CRM) must
            # never inherit clearance for a different underlying business.
            from . import matching, model_trial
            candidate = detail["candidate"]
            _, _, current = model_trial._anchors(candidate, detail["review"]["decisions"], profile)
            for number in (current, candidate["fields"].get("org_number"), profile.get("org_number")):
                if number:
                    clean = matching.organization_number(number)
                    if not clean or hashlib.sha256(clean.encode()).hexdigest() != case["clearance"]["unit_digest"]:
                        raise PermissionError()
        if profile is None:
            if (status == WAIT and case.get("discover") and not offer.context_key and not offer.started_at
                    and any(p["code"] in review.IDENTITY_PROBLEMS for p in detail["review"]["problems"])):
                offer.status = AWAIT_IDENTITY
                offer.save(update_fields=["status"])
                return None
            raise PermissionError()
        if status == WAIT and case.get("discover") and not offer.context_key:
            # The first possible identity snapshot is after REVIEW_PREP.
            # Bind it under lock before making any external request.
            offer.context_key = _identity(detail)
            offer.review_revision = detail["review"]["revision"]
        if offer.context_key != _identity(detail):
            raise PermissionError()
        if status == WAIT:
            row.context_key = offer.context_key
            offer.status = ACTIVE
            offer.started_at = timezone.now()
            offer.save(update_fields=["status", "started_at", "context_key", "review_revision"])
        tags = list(SharedEditorialTag.objects.filter(sharing_domain_id=state.sharing_domain_id)
                    .values_list("name", flat=True))
        return case, plan.mode, site_search.sensitive_terms(payload), tags


def _paid(case, authorize, index=0, focus=None):
    from .research_clearance import valid
    batch = case.get("batch")
    if (os.environ.get("IMPORT_C1_PAID") != "owner" or not authorize() or not valid(case.get("clearance"))
            or not batch or batch.kind != "editor" or batch.pin != case.get("scope")
            or case.get("arm") not in research_context.ARMS or not case.get("discover")):
        raise PermissionError()
    billing.verify_baseline()
    key = model_provider.credential()
    if not key:
        raise PermissionError()
    if bool(index) != (focus is not None) or index and not case.get("discover"):
        raise PermissionError()
    slot = case["batch"].slot(case["slot"], index) if case["batch"] else case["slot"]
    body = web.request(case["name"], case["place"], model=web.ASTRA, tools=8, focus=focus, case=case, index=index)
    if not authorize():
        raise PermissionError()
    ticket, warning = billing.reserve(billing.PATH, slot, web.ASTRA, 8, 8192,
                                      c1=True, batch=case["batch"])
    if warning:
        print("C1_BUDGET_75", flush=True)
    # From here any uncertain result keeps the debit and halts further paid work.
    if not authorize():
        raise PermissionError()
    start = monotonic()
    response = model_provider.send(body, key, timeout=240, research=True)
    metrics = web.account(response, model=web.ASTRA, tools=8)
    metrics["elapsed_ms"] = round((monotonic()-start)*1000)
    result = web.read(response)
    billing.settle(billing.PATH, ticket, result[0], metrics)
    return result


def _gather(case, mode, authorize, *, private=None):
    if mode == "fixture":
        from .research_fixture import simulate
        return simulate(case)
    return check_sources(case, _paid(case, authorize), authorize, private=private)


def check_sources(case, research, authorize, *, private=None):
    """Same controlled discovery rules for the operator and Editor."""
    def permitted():
        return research_sources.enabled() and authorize()

    if not permitted():
        raise PermissionError()
    if case.get("discover") is True:
        from . import research_discovery
        return research_discovery.discover(case, research, permitted, private)
    if research[0] == "AMBIGUOUS":
        return research, {}, [], None
    registry = None
    number = case["registry"]
    if number:
        status, data = enrichment.brreg_lookup(number, 0)
        if status == "FOUND" and enrichment.same_name(case["name"], data["values"]["official_name"]):
            registry = dict(confirmed=True, value=number, url=data["source"]["url"],
                            profiles=data["registry"].get("profiles", {}))
    site = research_sources.official(case["site"], authorize=authorize, name=case["name"]) if case["site"] else {}
    # In an automatic job a plausible URL is insufficient. The cited page
    # must have survived the independent first-party fetch in this run.
    pages = set(site.get("verified_pages", ()))
    research = (research[0], {field:lead for field, lead in research[1].items()
                            if lead.get("urls") and set(lead["urls"]) <= pages})
    allowance = max(0, 4 - site.get("pages", 0))
    directories = [research_sources.directory(url, authorize=authorize, name=case["name"])
                   for url in case["directories"][:allowance]]
    return research, site, directories, registry


def process(row):
    draft = row.run.draft
    scope = dict(job_id=draft.job_id, user_id=row.run.requested_by_id,
                 tenant_id=draft.job.tenant_id, revision=draft.revision)
    start = monotonic()
    claimed = False
    try:
        context = _context(row, scope, WAIT)
        if context is None:
            return
        case, mode, private, tags = context
        claimed = True

        def authorize():
            return _context(row, scope, ACTIVE)[:2] == (case, mode)

        if case.get("discover"):
            from . import research_adaptive, research_trace
            rounds = []

            def measure(index, focus, status, proposal, evidence, leads, site, registry):
                # No prompt, URLs, values or reviewer data in the trial counters.
                before = focus.verified if focus else None
                visible = proposal["fields"]
                choices = {k:len(v.get("options",[v])) for k,v in visible.items()
                           if v.get("review") or v.get("options") or v["provider"] == "DIRECTORY"}
                rounds.append(dict(trace=research_trace.drain(), index=index, strategy=focus.strategy if focus else "baseline", status=status,
                    fields={k:v["provider"] for k,v in visible.items() if k not in choices},
                    choices=choices, assessment=site.get("assessment", {}), gaps=evidence,
                    # Compare to the frozen reference and the last visible values in this grant only.
                    checks={k:jobs.digest([case["scope"],row.ordinal,k,v["value"]])
                            for k,v in visible.items() if k not in choices},
                    available=before.available() if before else [],
                    sent=sorted(before.data(case,index,focus.strategy)) if before else [],
                    pages=site.get("pages_used", site.get("pages", 0)), deferred=site.get("deferred_pages", 0),
                    elapsed_ms=int((monotonic()-start)*1000)))

            with research_trace.capture():
                try:
                    actor = research_adaptive.investigate(case, authorize, private, tags,
                        lambda index, focus: _paid(case, authorize, index, focus), observe=measure)
                except Exception:
                    # Even a stopped register check has a first cause. Never
                    # expose a partial offer, request, or exception in metrics.
                    if stopped := research_trace.drain():
                        with (ROOT / f"metrics-{case['slot']}.json").open("x", encoding="utf-8") as stream:
                            os.fchmod(stream.fileno(), 0o600)
                            json.dump([*rounds, dict(index=len(rounds), status="FAILED", trace=stopped)], stream)
                    raise
            if not authorize():
                raise PermissionError()
            with (ROOT / f"metrics-{case['slot']}.json").open("x", encoding="utf-8") as stream:
                os.fchmod(stream.fileno(), 0o600)
                json.dump(rounds,stream)
            actor["identity"] = row.context_key
        else:
            research, site, directories, registry = _gather(case, mode, authorize, private=private)
            if not authorize():
                raise PermissionError()
            actor = research_build.build_actor(ordinal=row.ordinal, name=case["name"], website=case["site"],
                identity_confirmed=True, research=research, official=site, tags=tags, private=private,
                registry=registry, directories=directories)
            actor["language_home"] = site.get("language_home", False)
        raw = json.dumps(actor, ensure_ascii=False).encode()
        with _path(row).open("xb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            stream.write(raw)
        if not authorize():
            raise PermissionError()
        Offer.objects.filter(pk=row.pk, status=ACTIVE, expires_at__gt=timezone.now()).update(
            status="RESEARCH", context_key=hashlib.sha256(raw).hexdigest(), elapsed_ms=int((monotonic()-start)*1000))
    except Offer.DoesNotExist:
        return
    except Exception:
        # No provider text or request fragments in logs. No retry after dispatch.
        Offer.objects.filter(pk=row.pk, status=ACTIVE if claimed else WAIT).update(status=FAILED)
        print("C1_RESEARCH_STOP", flush=True)


def run_one():
    if not enabled() or not os.environ.get("IMPORT_C1_JOB_ID", "").isdecimal():
        return False
    row = Offer.objects.filter(status=WAIT, expires_at__gt=timezone.now(),
        run__draft__job_id=os.environ.get("IMPORT_C1_JOB_ID"),
        run__tasks__kind="REVIEW_PREP", run__tasks__status="SUCCEEDED"
    ).select_related("run__draft__job").order_by("pk").first()
    if not row:
        return False
    process(row)
    return True
