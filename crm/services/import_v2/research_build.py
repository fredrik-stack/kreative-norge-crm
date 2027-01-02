"""Assemble one unpinned Del B proposal in memory. No IO, search, scoring key or CRM reads.

The legacy paths use operator-cleared URLs. Discovery starts with an empty
URL and accepts only the independently verified first-party page for the
approved business. Never use Brave-derived input.
Before pinning, verify every claim against the cited pages, social account ownership,
rights to use the material, trial scope and expiry. A valid field is not a fact check.
"""
import re
from urllib.parse import urlsplit

from .research_trace import mark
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
    if (len(value) > 400 or value.count(".") > 2 or not value.endswith(".") or len(value.split()) < 3 or
            re.search(r"[!?]|\b(?:unik\w*|fantastisk\w*|opplev|velkommen|ledende|magisk\w*)\b", value, re.I)):
        return False
    text = " ".join(excerpt.split()).casefold()
    return all(len(sentence.split()) >= 3 and sentence.casefold() not in text
               for sentence in value[:-1].split(". "))


def build_actor(*, ordinal, name, website, identity_confirmed, research, official, tags,
                private, registry=None, require_website=False, directories=()):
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
    if official.get("status") == "CONFLICT":
        # A rejected branch cannot be rehabilitated by a model citation.
        website, leads, official = "", {}, {}
    if not website and official.get("discovered") and official.get("status") in {"FOUND", "PARTIAL"}:
        website = official["discovered"]
    if website and official.get("language_home") is True:
        final = official["fields"]["website"]["url"]
        if _location(website) == (_location(final)[0], ()) and package._path(final) == ("no",):
            website = final
    host = package._official(website, private) if website else None
    actor.update(url=website, require_website=bool(website and require_website))
    if status != "LEADS":
        leads = {k:v for k,v in leads.items() if status == "NONE" and k in ("category", "subcategory")
                 and all(o.get("provider") == "OFFICIAL" for o in v.get("options", [v]))}
    local = official.get("fields", {})
    site = local.get("website", {})
    if not website:
        local = {}
    elif official.get("status") in {"FOUND", "PARTIAL"}:
        if (site.get("role") != "OFFICIAL" or _location(site["value"]) != _location(website)
                or _location(site["url"]) != _location(website)):
            raise ValueError("unbound_official_site")
    else:
        local = {}
    conflicts = set(official.get("conflicts", ()))

    def propose(field, value, urls, source, **extras):
        item = dict(value=value, urls=list(urls), provider=source, **extras)
        package._field(field, item, actor, host, private)
        fields[field] = item
        del reasons[field]

    def alternatives(field, items):
        # Never let a single surviving item from an ambiguous set become a default.
        if not items:
            raise ValueError()
        first = items[0]
        propose(field, first["value"], first["urls"], first["provider"], options=items)

    for field in package.FIELDS:
        if field in conflicts:
            reasons[field] = "AMBIGUOUS"
            continue
        try:
            if field == "website" and local:
                propose(field, website, [site["url"]], "OFFICIAL")
                continue
            if field in ("email", "phone"):
                if local and (options := official.get("options", {}).get(field)):
                    role = "MAILBOX" if field == "email" else "SWITCHBOARD"
                    if not all(item["role"] == role for item in options):
                        raise ValueError()
                    alternatives(field, [dict(value=o["value"], urls=[o["url"]], provider="OFFICIAL")
                                         for o in options])
                    continue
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

            if field in enrichment.SOCIAL_FIELDS.values():
                # A lead alone never establishes ownership. A directory is
                # an invitation to verify, never a preselected channel.
                evidence = {}
                if local:
                    for value in official.get("profiles", {}).get(field, []):
                        url = official.get("profile_sources", {}).get(field, {}).get(value)
                        if url:
                            evidence[enrichment.profile_key(value)] = (value, url, "OFFICIAL")
                if registry and registry.get("confirmed") is True and registry.get("profiles", {}).get(field):
                    value = registry["profiles"][field]
                    if registry["url"].endswith("/" + registry["value"]):
                        evidence[enrichment.profile_key(value)] = (value, registry["url"], "BRREG")
                if not evidence:
                    for directory in directories:
                        if directory.get("status") not in ("FOUND", "PARTIAL") or field in directory.get("conflicts", ()):
                            continue
                        for value, url in directory.get("profile_sources", {}).get(field, {}).items():
                            evidence.setdefault(enrichment.profile_key(value), (value, url, "DIRECTORY"))
                if evidence:
                    if len(evidence) != 1:
                        if (len({v[2] for v in evidence.values()}) != 1
                                or any(v[2] == "DIRECTORY" for v in evidence.values())
                                and len({v[1] for v in evidence.values()}) < len(evidence)
                                and not (len(directories) == 1 and directories[0].get("single_entry") is True)):
                            # Incompatible registry and first-party ownership claims.
                            reasons[field] = "AMBIGUOUS"
                        else:
                            alternatives(field, [dict(value=v, urls=[u], provider=p)
                                                 for v,u,p in evidence.values()])
                        continue
                    value, url, provider = next(iter(evidence.values()))
                    # Divergent direct sources cannot be resolved by the model.
                    propose(field, value, [url], provider)
                    continue
            if not website:
                reasons[field] = "NO_BASIS"
                continue
            key = "tags" if field == "editorial_tags" else field
            lead = leads.get(key)
            if not lead:
                if field == "description" and local and (summary := official.get("summary")):
                    if summary["url"] not in official.get("verified_pages", ()):
                        raise ValueError()
                    propose(field, summary["value"], [summary["url"]], "OFFICIAL")
                continue
            if field in ("category", "subcategory"):
                if field == "subcategory" and ("category" not in fields or not package._compatible(fields["category"], lead)):
                    reasons[field] = "INSUFFICIENT"
                    continue
                if "options" in lead:
                    alternatives(field, lead["options"])
                    continue
            value = lead["value"]
            if (field in ("category", "subcategory") and lead["provider"] == "OFFICIAL"
                    and local and set(lead["urls"]) <= set(official.get("verified_pages", ()))):
                propose(field, value, lead["urls"], "OFFICIAL", **({"review":True} if lead.get("review") else {}))
                continue
            if (lead["provider"] != "MODEL" or research_web._value(key, value) != value
                    or not isinstance(lead["urls"], list)):
                raise ValueError()
            if field in enrichment.SOCIAL_FIELDS.values():
                profiles = official.get("profiles", {}).get(field, []) if local else []
                if len(profiles) != 1 or enrichment.profile_key(profiles[0]) != enrichment.profile_key(value):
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
            elif field == "editorial_tags":
                value = _catalogue(value, tags)
                if not value:
                    raise ValueError()
            extras = {"review": True} if field in ("description","category","subcategory") and lead.get("review") else {}
            propose(field, value, lead["urls"], "MODEL", **extras)
        except (ValueError, TypeError, KeyError, AttributeError, jobs.DraftError):
            reasons[field] = "UNSUITABLE"

    for key in ("facebook_url", "instagram_url"):
        for source, record in (("site", official), ("register", registry), *(("directory", d) for d in directories)):
            profiles = record.get("profiles", {}).get(key) if record else None
            mark(source, key, "unavailable" if not record else "absent" if not profiles else
                 "no_source" if source != "register" and not record.get("profile_sources", {}).get(key) else
                 "multiple" if isinstance(profiles, list) and len(profiles) > 1 else "found")
    if not local:
        mark("site", "email", "unavailable")
    for key in ("org_number", "website", "email", "facebook_url", "instagram_url"):
        mark("package", key, "alternatives" if fields.get(key, {}).get("options") else
             "available" if key in fields else {"UNSUITABLE":"invalid", "AMBIGUOUS":"conflict",
             "WRONG_ENTITY":"wrong_owner", "NO_BASIS":"unbound"}.get(reasons.get(key), "absent"))
    package._actor(actor, {ordinal: name}, private)
    return actor
