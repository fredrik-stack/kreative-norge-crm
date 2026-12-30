"""Assemble one unpinned Del B proposal in memory. No IO, search, scoring key or CRM reads.

The operator must independently resolve the identity and full official URL (including
any shared-site branch) for this exact case. Use only research_web.read and
research_sources.official results for that case, never Brave-derived input.
Before pinning, verify every claim against the cited pages, social account ownership,
rights to use the material, trial scope and expiry. A valid field is not a fact check.
"""
import re
from urllib.parse import urlsplit

from . import enrichment, jobs, research_package as package, research_web, schema, site_search


def _location(url):
    """Ignore www and a final slash, but preserve path boundaries and case."""
    if not isinstance(url, str) or research_web._source(url) != url or package._path(url) is None:
        return None
    return urlsplit(url).hostname.removeprefix("www."), package._path(url)


def _catalogue(text, tags):
    names = {}
    for tag in tags:
        names.setdefault(tag.casefold(), set()).add(tag)
    result = []
    for part in re.split(r"[,;]", text):
        found = names.get(part.strip().casefold(), set())
        if len(found) == 1:
            tag = next(iter(found))
            if tag not in result:
                result.append(tag)
    return result


def _description(value, excerpt):
    # Never turn the local excerpt into generated copy. The operator still has
    # to compare the paraphrase and check each statement and its rights.
    if (not value.endswith(".") or len(value.split()) < 4 or
            re.search(r"[!?]|[.]\s|\b(?:unik\w*|fantastisk\w*|opplev|velkommen|ledende|magisk\w*)\b", value, re.I)):
        return False
    return value.casefold().rstrip(".") not in " ".join(excerpt.split()).casefold()


def build_actor(*, ordinal, name, website, identity_confirmed, research, official, tags,
                private, registry=None, require_website=False):
    """Return manifest input, not the normalized display object returned by _actor.

    research is (status, leads). private is site_search.sensitive_terms(payload).
    tags contains existing shared editorial tag names in the current domain.
    Optional registry={value, url, confirmed: True} requires a separately verified
    BRREG record AND a confirmed relationship to this brand. Never use a model
    number or a matching business name as proof of the relationship.
    """
    if (type(ordinal) is not int or ordinal < 0 or not isinstance(name, str) or not name
            or type(require_website) is not bool or site_search.private_overlap(private, name)):
        raise ValueError("invalid_basis")
    if official.get("status") in {"DISABLED", "REVOKED"}:
        raise PermissionError("source_unavailable")
    status, leads = research
    fields = {}
    reasons = dict.fromkeys(package.FIELDS, "NO_RESULT")
    actor = dict(ordinal=ordinal, name=name, url="", require_website=False, fields=fields, abstentions=reasons)
    if identity_confirmed is not True or status == "AMBIGUOUS":
        actor["abstentions"] = dict.fromkeys(package.FIELDS, "AMBIGUOUS")
        return actor
    if not website:
        actor["abstentions"] = dict.fromkeys(package.FIELDS, "NO_BASIS")
        return actor
    host = package._official(website, private)
    actor.update(url=website, require_website=require_website)
    if status != "LEADS":
        leads = {}
    local = official.get("fields", {})
    site = local.get("website", {})
    if official.get("status") in {"FOUND", "PARTIAL"}:
        if (site.get("role") != "OFFICIAL" or _location(site["value"]) != _location(website)
                or _location(site["url"]) != _location(website)):
            raise ValueError("unbound_official_site")
    else:
        local = {}
    conflicts = set(official.get("conflicts", ()))

    def propose(field, value, urls, source):
        item = dict(value=value, urls=list(urls), provider=source)
        package._field(field, item, actor, host, private)
        fields[field] = item
        del reasons[field]

    for field in package.FIELDS:
        if field in conflicts:
            reasons[field] = "AMBIGUOUS"
            continue
        try:
            if field == "website" and local:
                propose(field, website, [site["url"]], "OFFICIAL")
                continue
            if field in ("email", "phone"):
                contact = local.get(field)
                if not contact:
                    continue
                expected = "MAILBOX" if field == "email" else "SWITCHBOARD"
                if contact["role"] != expected:
                    raise ValueError()
                if field == "phone" and local.get("phone_country") != dict(
                        value="NO", url=contact["url"], role=expected):
                    raise ValueError()
                propose(field, contact["value"], [contact["url"]], "OFFICIAL")
                continue
            if field == "org_number":
                if not registry or registry.get("confirmed") is not True:
                    reasons[field] = "NO_BASIS"
                    continue
                number = registry["value"]
                if field in leads and leads[field]["value"] != number:
                    reasons[field] = "AMBIGUOUS"
                    continue
                if not re.fullmatch(r"[89][0-9]{8}", number):
                    raise ValueError()
                propose(field, number, [registry["url"]], "BRREG")
                continue

            key = "tags" if field == "editorial_tags" else field
            lead = leads.get(key)
            if not lead:
                continue
            value = lead["value"]
            if (lead["provider"] != "MODEL" or research_web._value(key, value) != value
                    or not isinstance(lead["urls"], list)):
                raise ValueError()
            if field in enrichment.SOCIAL_FIELDS.values():
                profiles = official.get("profiles", {}).get(field, []) if local else []
                if len(profiles) != 1 or _location(profiles[0]) != _location(value):
                    reasons[field] = "AMBIGUOUS" if profiles else "INSUFFICIENT"
                    continue
            elif field == "website":
                if _location(value) != _location(website):
                    reasons[field] = "WRONG_ENTITY"
                    continue
                value = website
            elif field == "description":
                if not _description(value, local.get("description", {}).get("value", "")):
                    raise ValueError()
            elif field == "subcategory":
                parent = fields.get("category", {}).get("value")
                if value not in schema.SUBCATEGORIES.get(parent, ()):
                    reasons[field] = "INSUFFICIENT"
                    continue
            elif field == "editorial_tags":
                value = _catalogue(value, tags)
                if not value:
                    raise ValueError()
            propose(field, value, lead["urls"], "MODEL")
        except (ValueError, TypeError, KeyError, AttributeError, jobs.DraftError):
            reasons[field] = "UNSUITABLE"

    package._actor(actor, {ordinal: name}, private)
    return actor
