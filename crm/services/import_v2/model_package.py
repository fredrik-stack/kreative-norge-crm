"""Pinned, independently cleared business material. Never project a CRM or search result outbound."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
from pathlib import Path
import re
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from crm.models import ImportJob
from . import enrichment, jobs, model_provider as provider, review_choices, schema, site_search

BAD_TEXT = re.compile(
    r"[@<>\\{}]|https?:|www\.|(?:\d[ .()+-]*){6}|\b(?:brave|cookies?|samtykke|personvern|"
    r"kjøp|bestill|sponsor\w*|billetter?|tilbud|kontakt|telefon|epost|e-post|"
    r"direktør|daglig leder|størst\w*|best\w*|ignorer|instruks\w*|ignore|prompt|system)\b", re.I)
ACTOR_KEYS = {"ordinal", "name", "url", "provenance", "require_website", "excerpts"}
SCOPE_KEYS = {"job_id", "tenant_id", "user_id", "revision", "basis"}
BUSINESS = re.compile(
    r"(?:\b(?:as|asa|stiftelse|forening|klubb|scene|festival|orkester|musikkontoret|musikk|kultur|teater|museum|galleri|studio)"
    r"|(?:scene|festival|orkester|klubb|teater|museum|galleri)(?:n|en|et)?)\b", re.I)
PERSON = re.compile(r"\b[A-ZÆØÅ][a-zæøå-]+(?: [A-ZÆØÅ][a-zæøå-]+){1,3}\b")


@dataclass(frozen=True)
class Package:
    grant: str
    tasks: list
    actors: dict
    expires: datetime
    selectable: bool

    @property
    def tier(self):
        return self.tasks[-1]

    def preview(self):
        return dict(basis=self.grant, model_id=settings.IMPORT_MODEL_ID, tasks=self.tasks,
                    ordinals=list(self.actors), selectable=self.selectable,
                    **provider.budget(self.tier))


def enabled():
    return (settings.IMPORT_MODEL_SCOPE == "STAGING_JOB"
            and settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"
            and settings.IMPORT_WORKER_ENVIRONMENT == "staging" and settings.DEBUG is False
            and settings.IMPORT_V2_ENRICHMENT_ENABLED is True and settings.IMPORT_V2_REVIEW_ENABLED is True
            and provider.configured()
            and bool(re.fullmatch(r"[a-f0-9]{64}", settings.IMPORT_MODEL_SHA256)))


def _text(value, private, name):
    if (not isinstance(value, str) or not 1 <= len(value) <= 400 or " ".join(value.split()) != value
            or not value.isprintable() or BAD_TEXT.search(value) or site_search.private_overlap(private, value)):
        raise ValueError()
    # Conservative extra rejection of possible personal names. Every
    # retained passage still needs manual independent clearance.
    if PERSON.search(value.replace(name, "")):
        raise ValueError()
    return value


def _identity(item, private, host, name):
    if set(item) != {"fields", "evidence"}:
        raise ValueError()
    _text(item["evidence"], private, name)
    fields = item["fields"]
    if not fields or not fields.keys() <= {"website", "org_number", *review_choices.SOCIAL_FIELDS}:
        raise ValueError()
    for field, value in fields.items():
        if review_choices.validated_value(field, value) != value or site_search.private_overlap(private, value):
            raise ValueError()
        if field == "website" and (enrichment.registry_website(value) != value or enrichment.website_host(value) != host):
            raise ValueError()
        if field in review_choices.SOCIAL_FIELDS:
            path = urlsplit(value).path.strip("/")
            pattern = {"linkedin_url": r"company/[\w.-]+", "youtube_url": r"(?:channel/|@)[\w.-]+",
                       "tiktok_url": r"@[\w.-]+"}.get(field, r"[\w.-]+")
            if not re.fullmatch(pattern, path):
                raise ValueError()
    return item


def _category(pair):
    if set(pair) != {"category", "subcategory"} or pair["subcategory"] not in schema.SUBCATEGORIES.get(pair["category"], ()):
        raise ValueError()
    return pair


def _actor(item, allowed, private, tasks, *, model=None):
    if not ACTOR_KEYS <= item.keys() <= ACTOR_KEYS | {"identity", "categories"}:
        raise ValueError()
    ordinal, name, url = item["ordinal"], item["name"], item["url"]
    host = enrichment.website_host(url)
    if (type(ordinal) is not int or not 0 <= ordinal < 20000 or allowed.get(ordinal) != name or not name or not host
            or host == "brave.com" or host.endswith(".brave.com")
            or (PERSON.search(name) and not BUSINESS.search(name))
            or item["provenance"] != "INDEPENDENT_PUBLIC_BUSINESS" or type(item["require_website"]) is not bool
            or enrichment.registry_website(url) != url or site_search.private_overlap(private, url)):
        raise ValueError()
    _text(name, private, name)
    evidence = {}
    for key, task, prefix, validate in (
        ("excerpts", "EXCERPT", "E", lambda v: _text(v, private, name)),
        ("identity", "IDENTITY", "I", lambda v: _identity(v, private, host, name)),
        ("categories", "CATEGORY", "C", _category),
    ):
        values = item.get(key, [])
        if not isinstance(values, list) or len(values) > 12 or (values and task not in tasks):
            raise ValueError()
        if values:
            evidence[task] = {prefix+str(i): validate(v) for i, v in enumerate(values, 1)}
    if (tasks[-1] not in evidence or "CATEGORY" in evidence and "EXCERPT" not in evidence
            or not provider.request(name, tasks[-1], evidence, model=model)):
        raise ValueError()
    return dict(name=name, url=url, require_website=item["require_website"], evidence=evidence)


def staging_job(job_id):
    # The job designation survives missing or expired material and a disabled
    # provider. It grants no read or transport rights.
    return (settings.IMPORT_MODEL_STAGING_JOB_ID == str(job_id) and job_id not in (69, 73)
            and settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"
            and ImportJob.objects.filter(pk=job_id, tenant__slug="musikkontoretnord").exists())


def load(scope, payload, basis):
    if not enabled() or scope["job_id"] in (69, 73) or payload["settings"]["reviewer_id"] != scope["user_id"]:
        return None
    # Pre-C3 manifests lack the independent non-ENK decision. Keep the
    # trial designation for old drafts but never queue another paid call.
    from . import research_clearance
    if not research_clearance.legacy_allowed() or not staging_job(scope["job_id"]):
        return None
    from .search_selection import _eligible
    try:
        raw = provider.private_bytes(Path(settings.IMPORT_MODEL_MANIFEST), 1024 * 1024)
        checksum = hashlib.sha256(raw).hexdigest()
        if checksum != settings.IMPORT_MODEL_SHA256:
            return None
        package = provider.parse(raw)
        if (set(package) != SCOPE_KEYS | {"issued_at", "expires_at", "actors", "tasks"}
                or any(package[k] != scope[k] or type(package[k]) is not type(scope[k]) for k in SCOPE_KEYS)):
            return None
        tasks = package["tasks"]
        issued, expires = (datetime.fromisoformat(package[k]) for k in ("issued_at", "expires_at"))
        items = package["actors"]
        if (not issued <= timezone.now() < expires <= issued+timedelta(hours=24)
                or tasks not in (["EXCERPT", "IDENTITY"], ["EXCERPT", "IDENTITY", "CATEGORY"])
                or tasks != settings.IMPORT_MODEL_TASKS.split(",")
                or not isinstance(items, list) or not 1 <= len(items) <= provider.LIMITS[tasks[-1]][2]):
            return None
        allowed = dict(_eligible(payload, basis))
        private = site_search.sensitive_terms(payload)
        actors = {item["ordinal"]: _actor(item, allowed, private, tasks) for item in items}
        if len(actors) != len(items):
            return None
        grant = jobs.digest([checksum, settings.IMPORT_MODEL_SCOPE, settings.IMPORT_MODEL_ID,
                             settings.IMPORT_MODEL_TARIFF, provider.INSTRUCTIONS])
        return Package(grant, tasks, actors, expires, selectable=True)
    except (OSError, TypeError, ValueError, AttributeError, KeyError, RecursionError, OverflowError, jobs.DraftError):
        return None


def for_run(run, basis):
    draft = run.draft
    scope = dict(job_id=draft.job_id, tenant_id=draft.job.tenant_id, revision=draft.revision,
                 basis=run.basis_digest, user_id=run.requested_by_id)
    if run.stop_code or jobs.digest(basis) != run.basis_digest:
        return None
    return load(scope, draft.payload, basis)
