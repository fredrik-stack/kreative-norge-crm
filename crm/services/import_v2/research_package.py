"""Del B. A pre-screened, short-lived owner test, independent of the paid worker.

The digest is pinned separately by operations, never submitted by the browser.
The file contains cleared field proposals, not provider output or search results.
Only approval can copy fields and citations to a draft. There is no transport here.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from crm.models import ImportDraftState, ImportJob, ImportModelOffer, SharedEditorialTag
from .research_trace import mark
from . import (enrichment, jobs, model_package, model_provider, model_trial, research_web, review,
               review_choices, rules, schema, site_search)

MODELS = (research_web.SOL, research_web.ASTRA)
FIELDS = ("website", *review_choices.SOCIAL_FIELDS, "description", "category",
          "subcategory", "editorial_tags", "email", "phone", "org_number")
REASONS = {
    "AMBIGUOUS": "Flere mulige virksomheter.",
    "INSUFFICIENT": "For svakt kildegrunnlag.",
    "NO_BASIS": "Mangler bekreftet grunnlag.",
    "UNSUITABLE": "Kilden kan ikke brukes.",
    "WRONG_ENTITY": "Treffet gjelder en annen virksomhet.",
    "NO_RESULT": "Fant ingen dokumenterte opplysninger.",
}
FIRST_NEW_JOB = 76


@dataclass(frozen=True)
class Package:
    grant: str
    model_id: str
    actors: dict
    expires: datetime
    mode: str = ""

    def preview(self):
        maximum = 3  # Del B, historical operator package
        if self.mode:
            maximum = 0 if self.mode == "fixture" else sum((a or {}).get("rounds", 1) for a in self.actors.values()) * research_web.limits(self.model_id, 8, 8192) / 1_000_000
        return dict(basis=self.grant, model_id=self.model_id, tasks=["RESEARCH"],
                    ordinals=list(self.actors), selectable=True, research=True,
                    remaining=len(self.actors), warning=False, max_usd=maximum, max_tools=8,
                    **({"verified_context": True} if any((a or {}).get("clearance") for a in self.actors.values()) else {}),
                    **({"automatic": True, "simulated": self.mode == "fixture"} if self.mode else {}))


def designated(job_id):
    from . import research_automation
    return research_automation.designated(job_id) or (type(job_id) is int and job_id >= FIRST_NEW_JOB
            and os.environ.get("IMPORT_RESEARCH_STAGING_JOB_ID") == str(job_id)
            and settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no")


def staging_job(job_id):
    # A safety designation, even when disabled, declined or expired.
    return designated(job_id) and ImportJob.objects.filter(pk=job_id, tenant__slug="musikkontoretnord").exists()


def enabled():
    from . import research_automation
    return research_automation.enabled() or (settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"
            and settings.IMPORT_WORKER_ENVIRONMENT == "staging" and settings.DEBUG is False
            and settings.IMPORT_V2_ENRICHMENT_ENABLED is True and settings.IMPORT_V2_REVIEW_ENABLED is True
            and bool(re.fullmatch(r"[a-f0-9]{64}", os.environ.get("IMPORT_RESEARCH_SHA256", ""))))


def _path(url):
    """A shared host is not an identity. Compare canonical path segments, never a raw prefix."""
    if not url or re.search(r"[\\\s%?#]", url):
        return None
    parsed = urlsplit(url if "://" in url else "https://" + url)
    if parsed.scheme != "https" or "//" in parsed.path or set(parsed.path.split("/")) & {".", ".."}:
        return None
    return tuple(parsed.path.strip("/").split("/")) if parsed.path.strip("/") else ()


def _official(url, private):
    host = enrichment.website_host(url)
    if (not host or _path(url) is None or host == "brave.com" or host.endswith(".brave.com")
            or enrichment.registry_website(url) != url or research_web._source(url) != url
            or site_search.private_overlap(private, url)):
        raise ValueError()
    return host


def _field(field, item, actor, host, private):
    if "review" in item:
        if (field not in {"description","category","subcategory"} or item["review"] is not True
                or field == "description" and item["provider"] != "MODEL"):
            raise ValueError()
        basic = _single(field, {k:v for k,v in item.items() if k != "review"}, actor, host, private)
        return dict(basic, review=True, confirm=True)
    if "options" not in item:
        return _single(field, item, actor, host, private)
    options = item["options"]
    if (field not in {"email","phone","category","subcategory",*review_choices.SOCIAL_FIELDS}
            or type(options) is not list or not 2 <= len(options) <= 8
            or options[0] != {k:v for k,v in item.items() if k != "options"}):
        raise ValueError()
    validated = [_single(field, option, actor, host, private) for option in options]
    keys = [enrichment.profile_key(o["value"]) if field in review_choices.SOCIAL_FIELDS
            else o["value"].casefold() for o in validated]
    if len(set(keys)) != len(keys):
        raise ValueError()
    return dict(validated[0], confirm=True, options=validated)


def _single(field, item, actor, host, private):
    if set(item) != {"value", "urls", "provider"} or field not in FIELDS:
        raise ValueError()
    source, urls = item["provider"], item["urls"]
    value = review_choices.validated_value(field, item["value"], kind="actor")
    if (not value or value != item["value"] or not isinstance(urls, list)
            or not 1 <= len(urls) <= 5 or len(set(urls)) != len(urls)):
        raise ValueError()
    social = field in review_choices.SOCIAL_FIELDS
    if field == "org_number":
        if source != "BRREG" or not re.fullmatch(r"[0-9]{9}", value):
            raise ValueError()
    elif field in ("email", "phone"):
        if source != "OFFICIAL" or not host:
            raise ValueError()
        if field == "phone" and not re.fullmatch(r"\+47[23567][0-9]{7}", value):
            raise ValueError()
        if field == "email":
            from .research_sources import mailbox
            if not mailbox(value, host, urls[0], name=actor.get("name", "")):
                raise ValueError()
    elif source not in ("MODEL", "OFFICIAL") and not (social and source in ("BRREG", "DIRECTORY")):
        raise ValueError()
    if field == "category" and value not in schema.CATEGORY_NAMES:
        raise ValueError()
    if field == "website" and value != actor["url"]:
        raise ValueError()
    if field == "description":
        if not enrichment._description(value):
            raise ValueError()
        model_package._text(value, private, actor["name"])
    if field in review_choices.SOCIAL_FIELDS:
        parsed = urlsplit(value)
        if enrichment.profile_url(value) != value or enrichment.SOCIAL_FIELDS.get(parsed.hostname.removeprefix("www.")) != field:
            raise ValueError()
    for text in value if isinstance(value, list) else [value]:
        if not text.isprintable() or site_search.private_overlap(private, text):
            raise ValueError()
    for url in urls:
        if (not url or research_web._source(url) != url or site_search.private_overlap(private, url)
                or _path(url) is None):
            raise ValueError()
        if social and enrichment.profile_key(url):
            raise ValueError()
        origin = enrichment.website_host(url)
        if source == "BRREG":
            number = urlsplit(url).path.split("/")[-1]
            if (not origin or not (origin == "brreg.no" or origin.endswith(".brreg.no"))
                    or not re.fullmatch(r"[89][0-9]{8}", number) or not social and number != value):
                raise ValueError()
        elif source == "DIRECTORY":
            if not origin or origin == "brave.com" or origin.endswith(".brave.com") or not _path(url):
                raise ValueError()
        else:
            branch = _path(actor["url"])
            if not host or origin != host or _path(url)[:len(branch)] != branch:
                raise ValueError()
    return dict(item, url=urls[0], **({"confirm": True} if source == "DIRECTORY" else {}))


def _compatible(parent, child):
    # Bind each label to a unique offered slug. Never choose the first
    # alternative implicitly, even if the current taxonomy has unique labels.
    parents = [p["value"] for p in parent.get("options", [parent])]
    return all(sum(c["value"] in schema.SUBCATEGORIES[p] for p in parents) == 1
               for c in child.get("options", [child]))


def _actor(item, allowed, private):
    if set(item) != {"ordinal", "name", "url", "require_website", "fields", "abstentions"}:
        raise ValueError()
    ordinal, name, url = item["ordinal"], item["name"], item["url"]
    if (type(ordinal) is not int or not name or allowed.get(ordinal) != name or not isinstance(url, str)
            or type(item["require_website"]) is not bool or item["require_website"] and not url):
        raise ValueError()
    host = _official(url, private) if url else None
    fields = {key: _field(key, value, item, host, private) for key, value in item["fields"].items()}
    reasons = {key: REASONS[value] for key, value in item["abstentions"].items()}
    if not set(reasons) <= set(FIELDS) - fields.keys() or not (fields or reasons):
        raise ValueError()
    if "subcategory" in fields:
        parent = fields.get("category")
        child = fields["subcategory"]
        if (not parent or parent.get("confirm") and not child.get("confirm")
                or not _compatible(parent, child)):
            raise ValueError()
    return dict(item, fields=fields, abstentions=reasons)


def load(scope, payload, basis):
    if (not enabled() or not staging_job(scope["job_id"])
            or payload["settings"]["reviewer_id"] != scope["user_id"]
            or settings.BRAVE_IMAGE_SEARCH_USER_ID != scope["user_id"]):
        return None
    from . import research_automation
    if research_automation.designated(scope["job_id"]):
        return research_automation.load(scope, payload, basis)
    from .search_selection import _eligible
    try:
        raw = model_provider.private_bytes(Path(os.environ["IMPORT_RESEARCH_MANIFEST"]), 1024 * 1024)
        checksum = hashlib.sha256(raw).hexdigest()
        if checksum != os.environ["IMPORT_RESEARCH_SHA256"]:
            return None
        manifest = model_provider.parse(raw)
        if (set(manifest) != model_package.SCOPE_KEYS | {"issued_at", "expires_at", "actors", "model_id"}
                or any(manifest[k] != scope[k] or type(manifest[k]) is not type(scope[k]) for k in model_package.SCOPE_KEYS)
                or manifest["model_id"] not in MODELS):
            return None
        issued, expires = (datetime.fromisoformat(manifest[k]) for k in ("issued_at", "expires_at"))
        items = manifest["actors"]
        if (not issued <= timezone.now() < expires <= issued + timedelta(hours=24)
                or not isinstance(items, list) or not 1 <= len(items) <= 5):
            return None
        allowed = dict(_eligible(payload, basis))
        private = site_search.sensitive_terms(payload)
        actors = {item["ordinal"]: _actor(item, allowed, private) for item in items}
        if len(actors) != len(items):
            return None
        tags = {tag for actor in actors.values()
                for tag in actor["fields"].get("editorial_tags", {}).get("value", [])}
        if tags:
            domain = ImportDraftState.objects.filter(job_id=scope["job_id"]).values("sharing_domain_id")
            if SharedEditorialTag.objects.filter(sharing_domain_id__in=domain, name__in=tags).count() != len(tags):
                return None
        return Package(jobs.digest(["RESEARCH", checksum]), manifest["model_id"], actors, expires)
    except (OSError, TypeError, ValueError, AttributeError, KeyError, RecursionError, OverflowError, jobs.DraftError):
        return None


def for_run(run, basis):
    if run.stop_code or jobs.digest(basis) != run.basis_digest:
        return None
    draft = run.draft
    scope = dict(job_id=draft.job_id, tenant_id=draft.job.tenant_id, revision=draft.revision,
                 basis=run.basis_digest, user_id=run.requested_by_id)
    return load(scope, draft.payload, basis)


def _profile(root, actor):
    current = root["review"]
    decisions = current["decisions"]
    if (current["status"] not in ("OPEN", "UNRESOLVED") or not (decisions.get("identity") or root["proposed_identity"])
            or any(p["code"] in review.IDENTITY_PROBLEMS | {"ORGANIZATION_NUMBER_MISMATCH"}
                   for p in current["problems"])):
        return None
    identity = model_trial._identity(decisions)
    profile = {}
    if identity["mode"] == "EXISTING":
        hit = next((m for m in root["matches"] if m["id"] == identity["target_id"]
                    and m["stamp"] == identity["stamp"] and not m.get("conflicts")), None)
        profile = (hit or {}).get("profile") or {}
        if not profile.get("is_published") or profile.get("name") != actor["name"]:
            return None
    candidate = root["candidate"]
    name, website, number = model_trial._anchors(candidate, decisions, profile)
    if name != actor["name"] or "name" in decisions.get("fields", {}):
        return None
    host = enrichment.website_host(actor["url"])
    if actor["require_website"] and not website:
        return None
    def path_matches(value):
        return (_path(value) == _path(actor["url"]) or
                actor.get("language_home") is True and {_path(value), _path(actor["url"])} == {(), ("no",)})

    if "discovery" not in actor and any(value and (not host or enrichment.website_host(value) != host or not path_matches(value))
           for value in (website, profile.get("website"), candidate["fields"].get("website"))):
        return None
    numbers = {enrichment.organization_number(value) for value in
               (number, profile.get("org_number"), candidate["fields"].get("org_number"),
                actor["fields"].get("org_number", {}).get("value")) if value}
    if None in numbers or len(numbers) > 1:
        return None
    return profile


def _available_choice(decisions, field, *, discovery=False):
    # Only omitted text can be reselected. The fresh, stamped proposal still
    # requires explicit inclusion at CARD approval. Never replace a saved value.
    choice = decisions.get("fields", {}).get(field)
    return choice is None or (
        (discovery or field not in {"category", "subcategory", "editorial_tags"}) and choice.get("mode") == "KEEP"
    )


def _same_anchor(left, right):
    # Saved website fields may omit the root slash. Do not merge branches,
    # language paths, ports or hosts when comparing dependencies.
    if not isinstance(left, str) or not left or not right or not left.startswith("https://"):
        return False
    return left.removesuffix("/") == right.removesuffix("/")


def _independent_fields(fields, website, prior, chosen):
    # Keep independent register and membership entries when a website
    # differs, without changing their confirmation rules.
    if chosen:
        if chosen["mode"] == "VALUE" and _same_anchor(chosen.get("value"), website):
            return fields
    elif not prior or _same_anchor(prior, website):
        return fields
    return {k:v for k,v in fields.items() if k == "website" or
            all(o["provider"] in {"BRREG", "DIRECTORY"} for o in v.get("options",[v]))}


def offer(run, basis, root, stamp, user_id):
    if (not enabled() or not designated(run.draft.job_id) or run.requested_by_id != user_id
            or root["candidate"]["type"] != "actor"):
        return None
    ordinal = root["review"]["ordinal"]
    row = ImportModelOffer.objects.filter(run=run, ordinal=ordinal, status="RESEARCH",
                                           expires_at__gt=timezone.now()).first()
    if not row:
        return None
    package = for_run(run, basis)
    if (not package or row.grant != package.grant or row.expires_at != package.expires
            or ordinal not in package.actors):
        return None
    actor = package.actors[ordinal]
    if package.mode:
        from . import research_automation
        actor = research_automation.read(row, actor, run.draft.payload, root=root)
        if actor is None:
            return None
    profile = _profile(root, actor)
    if profile is None:
        mark("editor", "identity", "unavailable")
        return None
    candidate, decisions = root["candidate"], root["review"]["decisions"]

    blocked = {p["field"] for p in root["review"]["problems"]
               if p["severity"] != "ADVISORY" and p["code"] != "INVALID_CATEGORY"}

    def vacant(field):
        return (field not in blocked and not profile.get(field) and not candidate["fields"].get(field)
                and _available_choice(decisions, field, discovery=context is not None) and field not in candidate["conflicts"])

    context = actor.get("discovery")
    fields = {field: item for field, item in actor["fields"].items() if vacant(field)}
    alternatives = {}
    if context is not None:
        # Competing anchors never authorize silently replacing an existing page.
        # Keep a verified alternative visible, including its independent sources.
        for key, item in actor["fields"].items():
            if key not in {"website", *review_choices.SOCIAL_FIELDS} or key in fields or key in blocked:
                continue
            previous = profile.get(key) or candidate["fields"].get(key)
            if not item.get("confirm") and previous and not _same_anchor(previous, item["value"]) and key not in decisions.get("fields", {}):
                alternatives[key] = item
        chosen = decisions.get("fields", {}).get("website")
        prior = profile.get("website") or candidate["fields"].get("website")
        fields = _independent_fields(fields, actor["url"], prior, chosen)
        alternatives = _independent_fields(alternatives, actor["url"], prior, chosen)
    if "category" in fields:
        children = review_choices.effective_value(candidate, decisions, "subcategory") or profile.get("subcategory")
        if children and ("options" in fields["category"] or not set(children if isinstance(children, list) else [children]).issubset(
                schema.SUBCATEGORIES[fields["category"]["value"]])):
            del fields["category"]
    if "subcategory" in fields and "category" not in fields:
        parent = review_choices.effective_value(candidate, decisions, "category")
        if not parent and ("category" not in decisions.get("fields", {}) or decisions["fields"]["category"]["mode"] == "KEEP"):
            parent = profile.get("category")
        parents = actor["fields"]["category"]
        if "category" in blocked or rules.category_slug(parent) not in {
                p["value"] for p in parents.get("options", [parents])}:
            del fields["subcategory"]
    abstentions = {key: reason for key, reason in actor["abstentions"].items() if vacant(key)}
    for key in actor["fields"]:
        mark("editor", key, "submitted" if key in fields else "alternatives" if key in alternatives else "blocked")
    extra = {} if context is None else dict(context, alternatives=alternatives)
    return dict(stamp=_stamp(stamp, row, fields, abstentions, extra), fields=fields, **extra,
                abstentions=abstentions, expires_at=package.expires.isoformat(), model_id=package.model_id)


def _stamp(stamp, row, fields, abstentions, proposal):
    parts = [stamp, row.pk, row.grant, fields, abstentions]
    if "units" in proposal:
        place = proposal.get("place")
        # The place picker resolves options from the current catalogue at read time.
        evidence = {k:v for k,v in place.items() if k != "option"} if place else None
        parts.extend([proposal["units"], evidence, proposal["alternatives"]])
    return jobs.digest(parts)


def selected(root, request):
    """Resolve field names on the server from the fresh, scoped card. Never take values from the client."""
    proposal = root["card"].get("research")
    if (not isinstance(request, dict) or not {"stamp","fields"} <= set(request) <= {"stamp","fields","confirmed","picks"}
            or not isinstance(request["fields"], list) or len(request["fields"]) > len(FIELDS)
            or any(not isinstance(key, str) for key in request["fields"])
            or len(set(request["fields"])) != len(request["fields"])):
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    if (not proposal or proposal["stamp"] != request["stamp"]
            or not set(request["fields"]) <= proposal["fields"].keys()):
        raise review.ReviewError("STALE_REVISION")
    required = sorted(k for k in request["fields"] if proposal["fields"][k].get("confirm"))
    if request.get("confirmed", []) != required:
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    picks = request.get("picks", {})
    multi = {k for k in required if "options" in proposal["fields"][k]}
    if not isinstance(picks, dict) or set(picks) != multi:
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    chosen = {k: _pick(proposal["fields"][k], picks.get(k)) for k in request["fields"]}
    if "subcategory" in chosen and "category" in chosen and not _compatible(chosen["category"], chosen["subcategory"]):
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    # Serialize against expiry cleanup. A stale or replaced grant cannot authorize even
    # identical values. The only persistent material will be the accepted fields.
    row = ImportModelOffer.objects.select_for_update().filter(
        run_id=root["analysis_id"], ordinal=root["review"]["ordinal"], status="RESEARCH").first()
    if (not row or row.expires_at != datetime.fromisoformat(proposal["expires_at"])
            or proposal["stamp"] != _stamp(root["card"]["stamp"], row, proposal["fields"], proposal["abstentions"], proposal)):
        raise review.ReviewError("STALE_REVISION")
    return row, proposal, root["crm_field_stamps"], chosen


def _pick(item, index):
    options = item.get("options")
    if options is None and index is None:
        return item
    if not options or type(index) is not int or not 0 <= index < len(options):
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    return options[index]


def edited(state, run, ordinal, user_id, field, edit):
    """Provenance of an edited suggestion, never a claim about the new value."""
    from . import review_cards
    if (not isinstance(edit, dict) or set(edit) not in ({"stamp"}, {"stamp","index"})
            or field not in {"email", "phone", "description", "category", "subcategory", *review_choices.SOCIAL_FIELDS}):
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    root = review_cards.detail(state, run, ordinal, user_id)
    row, proposal, _, _ = selected(root, dict(stamp=edit["stamp"], fields=[]))
    if field not in proposal["fields"] or row.expires_at <= timezone.now():
        raise review.ReviewError("STALE_REVISION")
    source = _pick(proposal["fields"][field], edit.get("index"))
    return dict(model_source=source["provider"], model_urls=source["urls"], model_edited=True)


def alternative(state, run, ordinal, user_id, candidate, decisions, command):
    """A deliberate choice of a conflicting URL, tied to the exact card and source."""
    from . import review_cards
    root = review_cards.detail(state, run, ordinal, user_id)
    field = command["field"]
    row, proposal, stamps, _ = selected(root, dict(stamp=command["stamp"], fields=[]))
    source = proposal.get("alternatives", {}).get(field)
    if not source or row.expires_at <= timezone.now() or field in decisions.get("fields", {}):
        raise review.ReviewError("STALE_REVISION")
    identity = decisions.get("identity", {})
    profile = {}
    if identity.get("target_id") is not None:
        profile = review_choices.current_profiles(
            [("actor", decisions)], tenant_id=state.job.tenant_id, domain_id=state.sharing_domain_id,
        ).get(("actor", identity["target_id"]), {})
    choice = dict(mode="VALUE", value=source["value"], model_id=row.pk * 100 + FIELDS.index(field),
                  model_name=proposal["model_id"], model_context=model_trial._context(candidate, decisions, profile),
                  model_url=source["url"], model_urls=source["urls"], model_source=source["provider"])
    decisions.setdefault("fields", {})[field] = review._bind_field(
        state, run, candidate, decisions, field, choice, stamps.get(field))


def bind(state, run, candidate, decisions, current, selection):
    row, proposal, stamps, fields = selection
    target = decisions["identity"].get("target_id")
    live = {key: review_choices.profile_stamp(target, {key: value}) for key, value in current.items()}
    if row.expires_at <= timezone.now() or live != stamps:
        raise review.ReviewError("STALE_REVISION")
    context = model_trial._context(candidate, decisions, current)
    for field, source in fields.items():
        choice = dict(mode="VALUE", value=source["value"], model_id=row.pk * 100 + FIELDS.index(field),
                      model_name=proposal["model_id"],
                      model_context=context, model_url=source["url"], model_urls=source["urls"],
                      model_source=source["provider"])
        if not _available_choice(decisions, field, discovery="units" in proposal) or current.get(field) or candidate["fields"].get(field):
            raise review.ReviewError("STALE_REVISION")
        decisions.setdefault("fields", {})[field] = review._bind_field(
            state, run, candidate, decisions, field, choice, stamps.get(field))
    if "subcategory" in fields:
        parent = review_choices.effective_value(candidate, decisions, "category")
        if not parent and decisions["fields"].get("category", {}).get("mode", "KEEP") == "KEEP":
            parent = current.get("category")
        if fields["subcategory"]["value"] not in schema.SUBCATEGORIES.get(rules.category_slug(parent), ()):
            raise review.ReviewError("INVALID_REVIEW_COMMAND")
    # A later manual edit must not silently re-select an explicitly declined
    # field. A failed group approval rolls back this consumption as well.
    model_trial.mark_trial(run.pk)
    row.delete()
