"""Name-only discovery for a scoped staging trial. A lead is never a fetch permission."""
import os
import re
from types import SimpleNamespace

from . import (enrichment, matching, research_build, research_package, research_registry, research_sources,
               site_search)


def context(site, registry):
    """Only independently checked register metadata may accompany editable fields."""
    registry = registry or {}
    unit = registry.get("selected")
    place = None
    if unit and unit["municipality"]:
        place = dict(name=unit["municipality"], kind="MUNICIPALITY", country_code="NO", source_url=unit["url"])
    return dict(units=registry.get("units", []), place=place)


def validate_context(value, private):
    if (not isinstance(value, dict) or set(value) != {"units", "place"}
            or not isinstance(value["units"], list) or len(value["units"]) > 10):
        raise ValueError("invalid_discovery")
    for unit in value["units"]:
        research_registry.validate_unit(unit, private)
    by_number = {u["number"]:u for u in value["units"]}
    if len(by_number) != len(value["units"]):
        raise ValueError("invalid_units")
    for unit in value["units"]:
        if unit["parent_name"]:
            parent = by_number.get(unit["parent_number"])
            if not parent or parent["kind"] != "enhet" or parent["name"] != unit["parent_name"]:
                raise ValueError("invalid_parent")
    if value["place"] is not None and not any(
            u["municipality"] and value["place"] == context({}, {"selected":u})["place"]
            for u in value["units"]):
        raise ValueError("invalid_municipality")
    return value


# A model cannot choose arbitrary hosts, paths, queries or subdomains. Only the
# disclosed business label can open a bounded, same-site identity check.
_SITE_HOST = re.compile(r"([a-z0-9][a-z0-9-]{1,61}[a-z0-9])\.(no|org|com|net|museum|art|music|example)")
_MUNICIPAL = re.compile(r"([a-z0-9-]{3,63})\.kommune\.no")
_GENERIC = {"festival", "kultur", "kulturhus", "kulturfond", "rock", "musikk", "teater", "museum",
            "galleri", "stiftelsen", "foreningen", "norsk", "norges", "det", "den"}
_FOLD = str.maketrans({"æ":"ae", "ø":"o", "å":"a"})


def _business_label(name, label):
    if enrichment.same_name(name, label):
        return True
    parts = re.findall(r"[a-z0-9]+", name.casefold().translate(_FOLD))
    key = label.replace("-", "")
    if not parts or not key or key in _GENERIC:
        return False
    if any(key == part and len(part) >= 5 for part in parts):
        return True
    # Compound brands may use the first stems of two words. This admits a
    # candidate only. The retrieved page still has to identify the full name.
    return bool(len(parts) == 2 and len(key) >= 8 and parts[0] not in _GENERIC
                and any(parts[0].startswith(key[:n]) and parts[1].startswith(key[n:])
                        for n in range(4, len(key) - 3)))


def _candidate(name, url, private, *, registered=False):
    try:
        host = research_package._official(url, private)
    except (ValueError, TypeError, AttributeError):
        return False
    route = research_package._path(url)
    if not route or route == ("no",):
        match = _SITE_HOST.fullmatch(host)
        return bool(match and (registered or _business_label(name, match[1])))
    # A shared host needs a specific, named branch. No arbitrary endpoints.
    if len(route) > 5 or not all(re.fullmatch("[a-z0-9-]{1,60}", p) for p in route):
        return False
    if any(re.search(r"\d{5}|login|admin|ansatt|kontaktperson|personvern|passord", p) for p in route):
        return False
    municipal = _MUNICIPAL.fullmatch(host)
    if municipal:
        return bool(_business_label(name, municipal[1])
                    and (enrichment.same_name(name, route[-1]) or any(
                        len(w) >= 6 and route[-1] in {w, w+"n", w+"en", w+"et"} for w in name.casefold().split())))
    return bool(registered and _SITE_HOST.fullmatch(host) and enrichment.same_name(name, route[-1]))


def _website(name, registry, leads, private, evidence):
    registered = registry.get("website", "")
    if registered and not _candidate(name, registered, private, registered=True):
        registered = ""
    hint = leads.get("website", {})
    proposed = hint.get("value", "")
    if hint.get("provider") == "MODEL" and _candidate(name, proposed, private):
        base = research_package._path(proposed)
        if any(enrichment.website_host(url) == enrichment.website_host(proposed)
               and research_package._path(url) is not None and research_package._path(url)[:len(base)] == base
               for url in hint["urls"]):
            if registered and not _same_site(registered, proposed):
                evidence["site_conflict"] = True
                return ""
            return registered or proposed
    if registered or hint:
        return registered
    # If the model omitted the website line, two independent field citations
    # may identify the exact same brand host. Only the homepage may be probed.
    candidates = {}
    for field in ("name", "brand", "description", "category"):
        for url in leads.get(field, {}).get("urls", ()):
            host = enrichment.website_host(url)
            if host and enrichment.same_name(name, host.split(".")[0]) and _candidate(name, url, private):
                candidates.setdefault(host, {})[field] = url
    homes = [values for values in candidates.values() if len(values) >= 2]
    return next(iter(homes[0].values())) if len(homes) == 1 else ""


def _same_site(left, right):
    host, branch = research_build._location(left)
    other, alternate = research_build._location(right)
    return host == other and (branch == alternate or {branch, alternate} == {(), ("no",)})


def _catalogues(name, leads, private):
    # The same domain policy applies to the entire cohort. Never consume a list
    # of actor-specific destinations. Read a particular cited entry only.
    allowed = {host.strip().lower() for host in os.environ.get("IMPORT_C2_DIRECTORY_HOSTS", "").split(",") if host}
    entries, listings = {}, {}
    for field in (*enrichment.SOCIAL_FIELDS.values(), "name", "brand"):
        for url in leads.get(field, {}).get("urls", ()):
            if url in entries or url in listings or not allowed:
                continue
            try:
                host = research_package._official(url, private)
            except (ValueError, TypeError, AttributeError):
                continue
            route = research_package._path(url)
            if host not in allowed or not route or len(route) > 3:
                continue
            # A supported listing or an actor-specific entry, not a profile,
            # back office, unbounded crawl or any third party linked by the page.
            regional = len(route) == 1 and re.fullmatch(r"(?:klubber|festivaler)-i-[a-z-]{2,45}", route[0])
            if not regional and route[0] not in {"artister", "artists", "lineup", "lineup-archive", "program",
                                                "medlemmer", "klubber", "arrangorer", "festivaler", "kulturhus",
                                                "medlemsklubber"}:
                continue
            if len(route) > 1 and not (enrichment.same_name(name, route[-1])
                    or route[0] == "medlemmer" and len(route) == 2 and route[1] in {
                        "klubber", "festivaler", "medlemsklubber"}):
                continue
            if len(route) == 3 and not re.fullmatch(r"20\d\d", route[1]):
                continue
            if len(route) > 1 and enrichment.same_name(name, route[-1]):
                entries[url] = None
            elif field in enrichment.SOCIAL_FIELDS.values():
                listings[url] = None
    yield from entries
    yield from listings


def _about_links(page, leads):
    # Permit only a bounded about-page on this already confirmed branch.
    # Never accept a free path, the model's proposed contact or social profile.
    root = research_package._path(page.url)
    for link in leads.get("description", {}).get("urls", ()):
        path = research_package._path(link)
        if (not path or path[:len(root)] != root
                or enrichment.website_host(link) != enrichment.website_host(page.url)
                or research_sources._confirmed_url(link) != link):
            continue
        suffix = path[len(root):]
        if len(suffix) not in (1, 2) or len(suffix) == 2 and suffix[0] not in {"om", "om-oss", "informasjon"}:
            continue
        entry = enrichment.navigation(page.url, link, "", page.branch, page.name)
        if not (suffix[-1] in {"om", "om-oss", "om-museet", "om-festivalen", "om-klubben", "om-skolen"}
                or entry and entry[0] == "ABOUT"):
            continue
        # Prefer the cited, approved about path to a generic navigation page.
        # A cached landing page can participate in the next round.
        page.links["ABOUT"] = link
        return


def _read_once(memo, address, branch, **kwargs):
    """Per-actor memory for one authorized worker invocation, including failures.

    Retain no HTML, request headers, model output, or parser state. A canonical
    redirect and the address first requested point to the same checked page.
    Never promote a directory read to a business page or vice versa.
    """
    role = "listing" if kwargs.get("directory_name") else "official"
    pages = memo.setdefault("pages", {})
    key = research_build._location(address)
    if not key:
        return "CONFLICT", None
    if key not in pages:
        if memo.get("page_count", 0) >= 4:
            return "LIMIT", None
        memo["page_count"] = memo.get("page_count", 0) + 1
        status, page = research_sources._read(address, branch, **kwargs)
        if page:
            keep = ("matched", "entries") if role == "listing" else (
                "identity", "identity_conflict", "shared", "site_name", "business_links", "links", "contacts",
                "name", "branch", "excerpt", "description", "evidence")
            page = SimpleNamespace(**{k:getattr(page, k) for k in ("url", "social", *keep)})
            if role == "official":
                remaining = max(0, enrichment.MAX_SOURCE_CHARS - memo.get("text_count", 0))
                page.evidence = page.evidence[:remaining]
                memo["text_count"] = memo.get("text_count", 0) + len(page.evidence)
            else:
                page.entries = bool(page.entries)
            pages[research_build._location(page.url)] = role, status, page
        pages[key] = role, status, page
    original_role, status, page = pages[key]
    if original_role != role:
        return "CONFLICT", None
    return status, page


def _verified_site(name, url, leads, authorize, private, memo, *, reserve_listing=False):
    if not url:
        return {}
    evidence = {}
    activity_pages = set()

    def read(address, branch, **kwargs):
        if site_search.private_overlap(private, address):
            return "CONFLICT", None
        status, page = _read_once(memo, address, branch, **kwargs)
        if page:
            if page.identity_conflict:
                return "CONFLICT", None
            if address == url:
                if not page.identity and not (not page.shared and enrichment.same_name(name, page.site_name)
                        and matching.normalized_name(name) in matching.normalized_name(page.evidence)):
                    return "CONFLICT", None
                for label, target in page.business_links.items():
                    page.links.setdefault(label, target)
                _about_links(page, leads)
                activity_pages.add(page.url)
                if page.links.get("ABOUT"):
                    activity_pages.add(page.links["ABOUT"])
            evidence[page.url] = page.evidence
        return status, page

    site = research_sources._official(url, authorize=authorize, name=name, read=read, discover=True,
                                      reserve_listing=reserve_listing)
    if site.get("status") in {"REVOKED", "DISABLED"}:
        raise PermissionError()
    if site.get("status") in {"PARTIAL", "FOUND"}:
        site["discovered"] = site["fields"]["website"]["url"]
        site["_proof"] = evidence
        summary = _local_summary(name, evidence, activity_pages)
        if summary:
            site["summary"] = summary
        aliases = {}
        for source, text in evidence.items():
            for sentence in re.split(r"[.!?\n]", text):
                match = re.fullmatch(re.escape(name) + r" (?:bruker markedsnavnet|er profilert som) "
                                     r"([a-zæøå][a-zæøå-]{2,39})", " ".join(sentence.split()), re.I)
                if match and not site_search.private_overlap(private, match[1]):
                    aliases.setdefault(match[1].casefold(), dict(value=match[1], url=source))
        if len(aliases) == 1:
            site["verified_alias"] = next(iter(aliases.values()))
    return site


_PREDICATE = r"(?:arrangerer|driver|tilbyr|formidler|viser|presenterer|produserer|samler|forvalter|har|er|ligger)"
_UNSAFE_CLAIM = re.compile(
    r"\b(?:aldri|ikke|ingen|ingensteder|uten|tidligere|historisk\w*|gjest\w*|samarbeid\w*|"
    r"partner\w*|planlegg\w*|sjelden|avlyst|nedlagt|fram til|før|var|hadde|kunne|vil|skal|"
    r"størst\w*|eldst\w*|alltid|eneste|bare|dessverre|sluttet|unntatt|unngår|neppe|ikke lenger)\b")


def _local_summary(name, evidence, activity_pages):
    """Render only closed, named, present-tense facts from home/about pages.

    No free source fragments, marketing adjectives, event calendars, inference
    from a company name or attribution of a parent's activities to a branch.
    """
    facts = {}
    for url, text in evidence.items():
        if url not in activity_pages:
            continue
        for part in re.split(r"(?<=[.!?])\s+|\n", text):
            sentence = " ".join(part.split()).casefold()
            if not sentence.startswith(name.casefold() + " ") or len(sentence) > 350:
                continue
            body = sentence[len(name.casefold())+1:]
            # Discard a repeated site title and a separate ownership clause.
            body = re.sub(r" [|–—-] " + re.escape(name.casefold()) + "$", "", body)
            body = re.split(r" [–—,-] og (?:er )?en del av ", body)[0].rstrip(".")
            body = body.replace("er norges største museum for ", "er et museum for ")
            if _UNSAFE_CLAIM.search(body):
                continue
            concert = re.fullmatch(r"arrangerer (konserter|festivaler|utstillinger|forestillinger)", body)
            museum = re.fullmatch(r"er (?:det nasjonale museet|et museum) for "
                                  r"(populærmusikk|musikk|kunst|arkitektur|design|musikkhistorie|"
                                  r"kunst, arkitektur og design|kulturhistorie|samtidskunst)", body)
            if concert:
                value = f"{name} er arrangør av {concert[1]}."
            elif museum:
                value = f"{name} er et museum med {museum[1]} som fagområde."
            else:
                continue
            if research_build._description(value, " ".join(evidence.values())):
                facts.setdefault(value, url)
    if len(facts) == 1:
        value, url = next(iter(facts.items()))
        return dict(value=value, url=url)


def _claims(name, text, *, source):
    """Require intact subject/predicate/object clauses. Never join bags of words."""
    actor = matching.normalized_name(name)
    text = matching.normalized_name(text)
    if len(text) > 700 or _UNSAFE_CLAIM.search(text):
        return ()
    if text.startswith(actor + " "):
        body = text[len(actor)+1:]
    elif source and text.startswith("vi "):
        body = text[3:]
    else:
        # Only a venue of this kind can refer to itself this way.
        noun = next((noun for stem, noun in (("museum", "museet"), ("kulturhus", "kulturhuset"),
                    ("festival", "festivalen"), ("klubb", "klubben"), ("scene", "scenen"))
                    if actor.endswith((stem, noun))), None)
        if not noun:
            return ()
        if text.startswith(noun + " "):
            body = text[len(noun)+1:]
        elif source and (match := re.fullmatch(r"på " + noun + r" (" + _PREDICATE + r") vi (.+)", text)):
            body = match[1] + " " + match[2]
        else:
            return ()
    parts = re.split(r" og (?=" + _PREDICATE + r" )", body)
    if not all(re.fullmatch(_PREDICATE + r" .+", part) for part in parts):
        return ()
    return parts


def _supports(name, value, excerpts):
    """Check descriptive claims against cited, visible first-party text only."""
    if not enrichment._description(value) or not research_build._description(value, " ".join(excerpts)):
        return False
    supported = set()
    for excerpt in excerpts:
        for sentence in re.split(r"[.!?\n]", excerpt):
            for clause in _claims(name, sentence, source=True):
                supported.add(clause)
                # A neutral summary may omit nonessential size adjectives.
                supported.add(re.sub(r"\b(?:store|små) (?=(?:saler|scener|rom|lokaler)\b)", "", clause))
    for sentence in value[:-1].split(". "):
        claims = _claims(name, sentence, source=False)
        if not claims or not set(claims) <= supported:
            return False
    return True


def _verified_leads(name, leads, site):
    proof = site.pop("_proof", {})
    verified = {research_build._location(url):url for url in proof}
    accepted = {}
    for field, lead in leads.items():
        sources = list(dict.fromkeys(verified[loc] for url in lead["urls"]
                                     if (loc := research_build._location(url)) and loc in verified))
        if not sources:
            continue
        if field == "description" and not _supports(name, lead["value"], [proof[url] for url in sources]):
            continue
        accepted[field] = dict(lead, urls=sources)
    return accepted


def discover(case, research, authorize, private):
    """One bounded, revocable call path shared by Editor and isolated measurement."""
    name, place = case["name"], case["place"]
    if (not authorize() or case.get("discover") is not True or case.get("site") or case.get("registry")
            or case.get("directories") or site_search.private_overlap(private, name + " " + place)):
        raise PermissionError()
    memo = case.get("_evidence", {})
    scope = (name, place, case.get("ordinal"), frozenset(private))
    if type(memo) is not dict or memo.setdefault("scope", scope) != scope:
        raise PermissionError()
    status, leads = research
    if status == "AMBIGUOUS" or memo.get("ambiguous"):
        memo["ambiguous"] = True
        return ("AMBIGUOUS", {}), {}, [], None
    if status != "LEADS":
        leads = {}
    if "registry" not in memo:
        memo["registry"] = research_registry.lookup(name, place, private, authorize)
    registry = memo["registry"]
    if registry.get("conflict"):
        return ("AMBIGUOUS", {}), {}, [], registry
    url = _website(name, registry, leads, private, memo)
    if url and not _same_site(memo.setdefault("site", url), url):
        memo["site_conflict"] = True
    url = "" if memo.get("site_conflict") else memo.get("site", "")
    catalogue_urls = list(_catalogues(name, leads, private))
    site = _verified_site(name, url, leads, authorize, private, memo,
                          reserve_listing=bool(catalogue_urls))
    directories = []
    # An earlier verified listing takes precedence over any later lead.
    # Different platform ordering must not displace already checked evidence.
    listings = memo.setdefault("listings", [])
    for address in catalogue_urls:
        if address not in listings:
            listings.append(address)
    deferred = site.get("outcomes", ()).count("LIMIT")
    for address in listings:
        if memo.get("page_count", 0) >= 4 and research_build._location(address) not in memo["pages"]:
            deferred += 1
            continue
        directory = research_sources._directory(address, name=name, authorize=authorize,
            read=lambda *args, **kwargs: _read_once(memo, *args, **kwargs))
        if directory["status"] in {"REVOKED", "DISABLED"}:
            raise PermissionError()
        directories.append(directory)
    site.update(pages_used=memo.get("page_count", 0), deferred_pages=deferred)
    if not authorize():
        raise PermissionError()
    return (status, _verified_leads(name, leads, site)), site, directories, registry
