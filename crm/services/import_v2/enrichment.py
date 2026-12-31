"""Bounded, source-backed enrichment. No provider is enabled by default."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import signal
from urllib.parse import urljoin, urlsplit, urlunsplit

from django.conf import settings

from crm.services.images.fetch import SecureImageFetchError, fetch_external_resource, normalize_external_url
from .matching import organization_number, website_host
from .profile_sources import SOCIAL_FIELDS, organization_links, profile_key, profile_url, same_name

BRREG = "BRREG"
OFFICIAL = "OFFICIAL"
MODEL = "MODEL"
BRAVE = "BRAVE"
TIMEOUT = {BRREG: 10, OFFICIAL: 5, MODEL: 20, BRAVE: 10}
MAX_DESCRIPTION = 400
MAX_SOURCE_CHARS = 8000
MAX_OUTPUT_TOKENS = 1200
BRREG_ROOT = "https://data.brreg.no/enhetsregisteret/api"
SITE_LINK_LABELS = {
    "kontakt-oss": "CONTACT", "contact-us": "CONTACT", "about-us": "ABOUT",
    "about": "ABOUT", "om": "ABOUT", "om-oss": "ABOUT", "kontakt": "CONTACT", "contact": "CONTACT",
    "musikk": "MUSIC", "music": "MUSIC", "prosjekter": "MUSIC", "projects": "MUSIC",
}
MUSIC_HOSTS = {"soundcloud.com", "spotify.com", "open.spotify.com"}
SOCIAL_HOSTS = MUSIC_HOSTS | SOCIAL_FIELDS.keys()
RETRY_HTTP = frozenset({408, 425, 429, 500, 502, 503, 504})
RETRY_TRANSPORT = frozenset({"timeout", "connection_failed", "dns_failed"})


class ProviderTimeout(Exception):
    pass


def _timeout(*_args):
    raise ProviderTimeout()


def _safe_text(value, maximum):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:maximum]


def _url(value):
    if not isinstance(value, str) or not value:
        return ""
    try:
        parsed = urlsplit(normalize_external_url(value if "://" in value else "https://" + value))
    except (ValueError, SecureImageFetchError):
        return ""
    if parsed.scheme != "https" or parsed.port not in (None, 443):
        return ""
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", "", ""))


def official_root(value):
    url = _url(value)
    if not website_host(url):
        return ""
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme, parsed.netloc, "/", "", ""))


def registry_website(value):
    """A selectable registry address is distinct from the root allowed for crawling."""
    url = _url(value)
    if not official_root(url) or len(url) > 200 or re.search(r"[\\\s]", url):
        return ""
    return url


def _profile_path(path):
    return bool(re.fullmatch(r"/[a-zA-Z0-9_@.-][a-zA-Z0-9_@./-]{0,119}", path)
                and not {".", ".."}.intersection(path.split("/"))
                and path.strip("/").split("/")[0].lower() not in {
                    "", "share", "share.php", "sharer", "sharer.php", "intent", "login", "watch",
                    "dialog", "reel", "reels", "p", "posts", "stories", "shorts", "playlist", "profile.php"
                })


# Only for new hints. Manual person links and frozen choices have their own contract.
def organization_profile(host, path):
    if host in MUSIC_HOSTS:
        return _profile_path(path)
    return bool(profile_url("https://" + host + path))


def registry_profile(value):
    if not isinstance(value, str):
        return {}
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    profile = profile_url(value)
    if not profile:
        return {}
    return {SOCIAL_FIELDS[urlsplit(profile).hostname.removeprefix("www.")]: profile}


_UNRELATED = re.compile(
    r"sponsor|partner|samarbeid|spillested|arenaens|billett|ticket|støttespiller|"
    r"artist|utøver|medarbeider|ansatt|personlig|privat|staff|fan[-_. ]?(?:page|site|side|club)|"
    r"(?:^|[\s_-])(?:person|band|guest|employee|author|management|booking)(?:$|[\s_-])", re.I)
_HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0\b", re.I)


def page_label(url, text=""):
    """Bounded paths only. A CMS link also needs a matching navigation label."""
    segment = urlsplit(url).path.rstrip("/").split("/")[-1].lower()
    if segment in SITE_LINK_LABELS:
        return SITE_LINK_LABELS[segment]
    label = " ".join(text.lower().split())
    if (re.fullmatch(r"kontakt(?:-oss)?\.[0-9]{1,10}\.(?:no|nb|nn)\.html", segment)
            and label in ("", "kontakt", "kontakt oss", "kontaktinformasjon")):
        return "CONTACT"
    stem = re.fullmatch(r"om-([a-z0-9-]{2,60})(?:\.[0-9]{1,10}\.(?:no|nb|nn)\.html)?", segment)
    if stem and (not label or same_name("om " + stem[1], label)):
        return "ABOUT"
    return None


def navigation(url, href, label, branch, name):
    if (not href or re.search(r"[#@\\%\s]", href) or {".", ".."} & set(href.split("/"))
            or _UNRELATED.search(href) or _UNRELATED.search(label)):
        return None
    try:
        target = registry_website(urljoin(url, href))
    except ValueError:
        return None
    if not target or website_host(url) != website_host(target):
        return None
    path = urlsplit(target).path.rstrip("/")
    parent, _, segment = path.rpartition("/")
    if parent not in (branch, branch + "/info", branch + "/informasjon"):
        return None
    if not label.strip() and segment.lower() not in SITE_LINK_LABELS:
        return None
    kind = page_label(target, label)
    if kind == "ABOUT" and segment.lower() not in SITE_LINK_LABELS:
        slug = segment.lower().split(".")[0].removeprefix("om-")
        host_name = website_host(url).split(".")[0]
        # Dynamic About links may name a staff member. Only the site's own
        # business label or an approved actor's name can authorize following one.
        if not (slug == host_name or len(slug) >= 4 and host_name.startswith(slug)
                or same_name(name, slug)):
            return None
    if kind:
        return kind, target


_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
         "param", "source", "track", "wbr"}


def _description(text):
    value = " ".join(text.split())
    if (len(value) > MAX_DESCRIPTION or re.search(
            r"[@<>]|https?://|(?:\d[ .()+-]*){6}|\b(?:cookies?|samtykke|godta|personvern|"
            r"kjøp|bestill|billetter?\w*|abonner|sponsor\w*|tilbud|kampanje|nyhetsbrev|"
            r"direktør|daglig leder|ansatte|booking|kontakt|telefon|e-post|i kveld|konsert med|"
            r"programmet|20[0-9]{2}|ignorer|instruks\w*|ignore|prompt|system)\b", value, re.I)):
        return ""
    return value


class OfficialPage(HTMLParser):
    def __init__(self, url, *, name="", branch=""):
        super().__init__(convert_charrefs=True)
        self.url = url
        self.branch = branch
        self.name = name
        self.identity = False
        self.identity_text = None
        self.structured = None
        self.navigation = ""
        self.description = ""
        self.links = {}
        self.social = set()
        self.ignore_links = []
        self.sections = []
        self.partner_section = None
        self.heading = None
        self.anchor = None
        self.anchor_label = ""
        self.about = page_label(url) == "ABOUT"
        self.paragraph = None
        self.text_tag = None
        self.excerpt = ""
        self.blocked = []

    def handle_data(self, data):
        if self.structured is not None:
            self.structured = (self.structured + data[:65537])[:65537]
        if self.identity_text is not None and not self.ignore_links:
            self.identity_text = (self.identity_text + data[:512])[:512]
        if self.heading is not None and not self.ignore_links:
            self.heading = (self.heading + data[:256])[:256]
        if (self.anchor or self.navigation) and not self.ignore_links:
            self.anchor_label += data[:256]
            if len(data) > 256 or len(self.anchor_label) > 256 or _UNRELATED.search(self.anchor_label):
                self.anchor = None
                self.navigation = ""
        if self.paragraph is not None and not self.blocked and len(self.paragraph) <= MAX_DESCRIPTION:
            self.paragraph += data[:MAX_DESCRIPTION+1]

    def _about_statement(self, text):
        if not (55 <= len(text) <= MAX_DESCRIPTION and text.endswith(".")):
            return False
        if re.search(r"\b[A-ZÆØÅ][a-zæøå]+ [A-ZÆØÅ][a-zæøå]+\b", text):
            return False
        if self.text_tag == "p":
            return bool(re.search(r"\b(?:festival\w*|konsert\w*|kulturhus|musikkscene|arrangør\w*|jazzklubb|tilskuddsordning|fond|musikkontor\w*)\b", text, re.I))
        # Some sites put the entire introduction in a heading. Require
        # direct self-description and an exact first-party site label.
        host = (urlsplit(self.url).hostname or "").removeprefix("www.")
        if not re.fullmatch(r"[a-z]{4,63}\.[a-z]{2,12}", host):
            return False
        label = host.split(".")[0]
        return bool(re.fullmatch(
            re.escape(label)+r" er (?:(?:en|et|ei) )?(?:festival|konsertarrangør|kulturhus|musikkscene|"
            r"jazzklubb|musikkontor|tilskuddsordning)\w* [^.!?]+\.", text, re.I))

    def _profile(self, link):
        self.social.add(link)

    def _business_profile(self, link):
        # The ordinary lookup has no separately cleared actor name. Require
        # an organization identifier on this host, never a numeric personal
        # Facebook account, an unscoped shared site or an arbitrary slug.
        parsed = urlsplit(link)
        if parsed.hostname.removeprefix("www.") in MUSIC_HOSTS:
            return True
        slug = parsed.path.strip("/").split("/")[-1].lstrip("@")
        host = (urlsplit(self.url).hostname or "").removeprefix("www.")
        return bool(not self.branch and not slug.isnumeric() and slug != "profile.php"
                    and same_name(host.split(".")[0], slug))

    def handle_endtag(self, tag):
        if tag == "script" and self.structured is not None:
            if len(self.structured) <= 65536:
                for link in organization_links(self.structured, self.name, self.url):
                    if len(self.social) >= 32:
                        break
                    self.identity = True
                    self.social.add(link)
            self.structured = None
        if tag in ("title", "h1") and self.identity_text is not None:
            title = re.split(r"\s+[|–—-]\s+", self.identity_text)
            self.identity |= any(same_name(self.name, part) for part in title)
            self.identity_text = None
        if self.heading is not None and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            depth, level = len(self.sections), int(tag[1])
            # A subheading (e.g. a sponsor tier) belongs to the outer list.
            if self.partner_section is not None:
                outer_depth, outer_level = self.partner_section
                if depth == outer_depth and level <= outer_level:
                    self.partner_section = None
            if self.partner_section is None and _UNRELATED.search(self.heading):
                self.partner_section = (depth, level)
            self.heading = None
        if self.sections and tag == self.sections[-1]:
            if self.partner_section is not None and self.partner_section[0] == len(self.sections):
                self.partner_section = None
            self.sections.pop()
        if tag == "a":
            if self.navigation and not self.ignore_links:
                entry = navigation(self.url, self.navigation, self.anchor_label, self.branch, self.name)
                if entry:
                    self.links.setdefault(*entry)
            self.navigation = ""
            if self.anchor and not self.ignore_links:
                self._profile(self.anchor)
            self.anchor = None
        if self.ignore_links and self.ignore_links[-1] == tag:
            self.ignore_links.pop()
        if self.blocked and self.blocked[-1] == tag:
            self.blocked.pop()
        if tag == self.text_tag and self.paragraph is not None:
            text = _description(self.paragraph)
            self.paragraph = None
            if not self.blocked and not self.excerpt and self._about_statement(text):
                self.excerpt = text
            self.text_tag = None

    def handle_starttag(self, tag, attrs):
        hidden = any(attr in {"hidden", "inert"} or attr == "aria-hidden" and str(value).strip().lower() == "true"
                     for attr, value in attrs)
        attributes = dict(attrs)
        hidden = hidden or _HIDDEN.search(attributes.get("style") or "")
        labels = " ".join(v for k, v in attrs if v and k in {"id", "class", "title", "aria-label", "alt"})
        if tag == "a":
            self.anchor = None
            self.navigation = ""
            self.anchor_label = attributes.get("aria-label") or ""
        if self.name and not hidden and not self.ignore_links and self.partner_section is None and not _UNRELATED.search(labels):
            if tag == "script" and (attributes.get("type") or "").lower() == "application/ld+json":
                self.structured = ""
            if tag in ("title", "h1"):
                self.identity_text = ""
        ignore = (hidden or tag in {"script", "style", "aside", "form", "noscript", "template"}
                  or _UNRELATED.search(labels))
        if tag in {"section", "article", "aside", "div", "main", "footer", "header", "nav"}:
            self.sections.append(tag)
        if not ignore and not self.ignore_links and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading = ""
        if ignore:
            # A decorative hidden SVG must not suppress its visible parent link.
            if _UNRELATED.search(labels):
                self.anchor = None
                self.navigation = ""
            self.paragraph = None
        if tag not in _VOID and (ignore or self.ignore_links and self.ignore_links[-1] == tag):
            self.ignore_links.append(tag)
        if (tag in {"script", "style", "nav", "footer", "aside", "form", "noscript", "template"}
                or hidden or self.blocked and tag == self.blocked[-1]):
            if tag not in _VOID:
                self.blocked.append(tag)
            self.paragraph = None
        if self.partner_section is not None:
            return
        if tag in {"p", "h2", "h3"} and self.about and not self.blocked and not self.ignore_links:
            self.text_tag = tag
            self.paragraph = ""
        if tag == "meta" and not ignore and not self.ignore_links and (attributes.get("name") or attributes.get("property") or "").lower() in ("description", "og:description"):
            if not self.description:
                self.description = _description(attributes.get("content") or "")
        if tag != "a" or ignore or self.ignore_links or not attributes.get("href"):
            return
        try:
            address = urljoin(self.url, attributes["href"])
        except ValueError:
            return
        target = _url(address)
        if not target:
            return
        parsed = urlsplit(target)
        host = parsed.hostname.removeprefix("www.")
        if website_host(self.url) and website_host(self.url) == website_host(target):
            self.navigation = attributes["href"]
        elif len(self.social) < 32:
            if host in MUSIC_HOSTS and organization_profile(host, parsed.path):
                self.anchor = target
            elif profile := profile_url(address):
                self.anchor = profile


def _provenance(response):
    return {"url": _url(response.final_url), "retrieved_at": datetime.now(timezone.utc).isoformat()}


def brreg_lookup(number, slot, *, fetch=fetch_external_resource):
    if organization_number(number) != number or not number or number == "000000000" or slot not in (0, 1):
        return "NO_BASIS", {}
    collection = ("enheter", "underenheter")[slot]
    response = fetch(f"{BRREG_ROOT}/{collection}/{number}", expected="brreg_json", max_bytes=64 * 1024, max_redirects=0)
    payload = json.loads(response.body)
    if type(payload) is not dict or payload.get("organisasjonsnummer") != number:
        return "CONFLICT", {"source": _provenance(response)}
    name = _safe_text(payload.get("navn"), 255)
    if payload.get("slettedato") or payload.get("nedleggelsesdato"):
        return "UNAVAILABLE", {"source": _provenance(response), "deleted": True}
    if not name:
        return "INVALID_RESPONSE", {}
    registry = {"unit_type": "enhet" if slot == 0 else "underenhet"}
    from .research_clearance import FORMS
    legal = payload.get("organisasjonsform")
    form = legal.get("kode") if isinstance(legal, dict) else None
    if not isinstance(form, str):
        form = ""
    if slot or form not in FORMS or any(payload.get(key) for key in
            ("konkurs", "underAvvikling", "underTvangsavviklingEllerTvangsopplosning")):
        registry.update(legal_form=form if isinstance(form, str) and re.fullmatch("[A-Z]{2,8}", form) else "",
                        active=not any(payload.get(k) for k in ("konkurs", "underAvvikling", "underTvangsavviklingEllerTvangsopplosning")))
        return "FOUND", {"source": _provenance(response), "registry":registry,
                         "values":dict(official_name=name, organization_number=number)}
    address = payload.get("forretningsadresse" if slot == 0 else "beliggenhetsadresse")
    if isinstance(address, dict) and (municipality := _safe_text(address.get("kommune"), 255)):
        registry["municipality"] = municipality
    values = {"official_name": name, "organization_number": number}
    industry = payload.get("naeringskode1")
    if type(industry) is dict and re.fullmatch(r"[0-9]{2}\.[0-9]{2,3}", str(industry.get("kode", ""))):
        values["industry"] = {"code": industry["kode"], "label": _safe_text(industry.get("beskrivelse"), 120)}
    profiles = registry_profile(payload.get("hjemmeside"))
    if profiles:
        registry["profiles"] = profiles
    site = "" if profiles else official_root(payload.get("hjemmeside"))
    if site:
        values["official_website"] = site
        registry["website"] = registry_website(payload.get("hjemmeside"))
    return "FOUND", {"source": _provenance(response), "values": values, "registry": registry}


def official_lookup(url, *, fetch=fetch_external_resource):
    if _url(url) != url or not official_root(url):
        return "NO_BASIS", {}
    response = fetch(url, expected="html", max_bytes=1_000_000, max_redirects=1, canonical_site_only=True)
    parser = OfficialPage(response.final_url, branch=urlsplit(url).path.rstrip("/"))
    parser.feed(response.body.decode("utf-8", errors="replace"))
    parser.close()
    values = {}
    if parser.excerpt or parser.description:
        values["description"] = parser.excerpt or parser.description
    confirmed = sorted(link for link in parser.social if parser._business_profile(link))
    if confirmed:
        values["social_links"] = confirmed
    data = {"source": _provenance(response), "values": values, "official_links": parser.links}
    return ("FOUND" if values else "NO_RESULT"), data


def supported_links(values):
    links, music = {}, []
    for url in values.get("social_links", ()):
        # Retain the previous manual-link contract for frozen choices and person links.
        if (not url or len(url) > 200 or
                (profile_url(url) != url and (_url(url) != url or not _profile_path(urlsplit(url).path)))):
            continue
        host = urlsplit(url).hostname.removeprefix("www.")
        field = SOCIAL_FIELDS.get(host)
        if field:
            links.setdefault(field, {}).setdefault(profile_key(url) or url, url)
        elif host in MUSIC_HOSTS:
            music.append(url)
    return {field: next(iter(urls.values())) for field, urls in links.items() if len(urls) == 1}, music


def supported_category(values):
    # Require explicit words in the register's description of the registered activity.
    label = values.get("industry", {}).get("label", "").casefold()
    matches = [category for word, category in (("musikk", "musikk"), ("film", "film"),
               ("scenekunst", "scenekunst"), ("litteratur", "litteratur")) if word in label]
    return matches[0] if len(matches) == 1 else None


def structure_sources(sources, adapter):
    """The model may choose excerpts already present in the projected source."""
    excerpts = []
    remaining = MAX_SOURCE_CHARS
    for slot, values in sources:
        excerpt = _safe_text(values.get("description"), min(MAX_DESCRIPTION, remaining)) if remaining else ""
        if excerpt:
            excerpts.append({"source_slot": slot, "description": excerpt})
            remaining -= len(excerpt)
    if not excerpts:
        return "NO_BASIS", {}
    if adapter is None:
        return "DISABLED", {}
    answer = adapter(excerpts=tuple(excerpts), max_output_tokens=MAX_OUTPUT_TOKENS, timeout=TIMEOUT[MODEL])
    if type(answer) is not dict or set(answer) != {"excerpt_index"} or type(answer["excerpt_index"]) is not int:
        return "INVALID_RESPONSE", {}
    index = answer["excerpt_index"]
    if not 0 <= index < len(excerpts):
        return "INVALID_RESPONSE", {}
    selected = excerpts[index]
    return "FOUND", {"source_slot": selected["source_slot"], "model_proposal": {"description": selected["description"]}}


def enabled(provider):
    return provider == MODEL or settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED is True


def invoke(provider, *, slot, argument, model_adapter=None, brreg=brreg_lookup, official=official_lookup):
    """Production worker runs this serially on the main thread with a hard wall-clock deadline."""
    if not enabled(provider) or (provider == MODEL and model_adapter is None):
        return "DISABLED", {}
    previous = signal.signal(signal.SIGALRM, _timeout)
    signal.setitimer(signal.ITIMER_REAL, TIMEOUT[provider])
    try:
        if provider == BRREG:
            return brreg(argument, slot)
        if provider == OFFICIAL:
            return official(argument)
        return structure_sources(argument, model_adapter)
    except ProviderTimeout:
        return "RETRYABLE_ERROR", {"code": "TIMEOUT"}
    except SecureImageFetchError as error:
        if error.http_status == 404:
            return "NOT_FOUND", {}
        if error.http_status == 410:
            return "UNAVAILABLE", {}
        if error.http_status in RETRY_HTTP or error.code in RETRY_TRANSPORT:
            return "RETRYABLE_ERROR", {"code": "TRANSPORT"}
        return "PROVIDER_ERROR", {"code": "SOURCE_REJECTED"}
    except (ValueError, RecursionError):
        return "INVALID_RESPONSE", {}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


OPERATIONS = {1: BRREG, 2: BRREG, 3: OFFICIAL, 4: OFFICIAL, 5: OFFICIAL, 6: OFFICIAL, 7: MODEL, 8: OFFICIAL, 9: BRAVE}


def plan(candidate, match):
    fields = candidate["fields"]
    level = fields["enrichment"]
    data = {"level": level}
    if level == "NONE":
        return "NOT_REQUESTED", data
    if candidate["type"] != "actor" or candidate["problems"]:
        return "NO_BASIS", data
    number = organization_number(fields.get("org_number"))
    website = official_root(fields.get("website"))
    if number:
        data["organization_number"] = number
    known = [target for target in match["data"]["targets"]
             if "WEBSITE_DOMAIN" in target["signals"] and not target.get("conflicts")]
    if website:
        data["official_root"] = website
    if website and len(known) == 1 and match["outcome"] in {"IDENTITY_CONTEXT", "PROBABLE"}:
        target = known[0]
        if {"NAME", "ORGANIZATION_NUMBER"}.intersection(target["signals"]):
            data["known_site"] = {"id": target["id"], "stamp": target["stamp"]}
    if level == "TARGETED" and number and data.get("known_site") and all(
            fields.get(field) for field in ("category", "description", "email", "phone")):
        return "NO_GAP", data
    return ("PLANNED" if number or data.get("known_site") else "NO_BASIS"), data


def review_status(run, ordinal, candidate):
    """Describe the frozen enrichment plan, never infer a lookup from a CRM hit."""
    from crm.models import ImportAnalysisResult

    if candidate["type"] != "actor" or candidate.get("excluded"):
        return None
    status = ImportAnalysisResult.objects.filter(
        task__run=run, task__kind="ENRICH_PLAN", task__status="SUCCEEDED", ordinal=ordinal,
    ).values_list("outcome", flat=True).first()
    if not status:
        return "NOT_PLANNED"
    if status == "NO_BASIS" and candidate.get("problems"):
        return "SOURCE_CONFLICT"
    return status


def next_operation(plan_data, completed):
    """One deterministic successor. Only actual, allowed logical lookups are scheduled."""
    level = plan_data["level"]
    if any("STALE_WEBSITE_IDENTITY" in result["data"].get("problems", ()) for result in completed.values()):
        return None
    number = plan_data.get("organization_number")
    if number and 1 not in completed:
        return 1
    if number and completed.get(1, {}).get("outcome") == "NOT_FOUND" and 2 not in completed:
        return 2
    if any(completed.get(slot, {}).get("outcome") == "CONFLICT" for slot in (1, 2)):
        return None
    register = next((completed[slot]["data"].get("values", {}) for slot in (1, 2)
                     if completed.get(slot, {}).get("outcome") == "FOUND"), {})
    registered_root = register.get("official_website")
    submitted_root = plan_data.get("official_root")
    if registered_root and submitted_root and website_host(registered_root) != website_host(submitted_root):
        # Competing website identities require review before making an HTTPS request.
        return None
    if (registered_root or (submitted_root and plan_data.get("known_site"))) and 3 not in completed:
        return 3
    official_links = completed.get(3, {}).get("data", {}).get("official_links", {})
    for slot, name in ((4, "ABOUT"), (5, "CONTACT"), (6, "MUSIC")):
        if level == "TARGETED" and any(index in completed for index in (4, 5, 6)):
            break
        if slot not in completed and name in official_links:
            return slot
    if 7 not in completed and any(value["data"].get("values", {}).get("description") for value in completed.values()):
        return 7
    return None


def operation_argument(operation, plan_data, completed):
    if operation in (1, 2):
        return plan_data["organization_number"]
    if operation == 3:
        for slot in (1, 2):
            site = completed.get(slot, {}).get("data", {}).get("values", {}).get("official_website")
            if site:
                return site
        return plan_data["official_root"]
    if operation == 7:
        return [(slot, value["data"].get("values", {})) for slot, value in sorted(completed.items()) if 3 <= slot <= 6]
    return completed[3]["data"]["official_links"][{4: "ABOUT", 5: "CONTACT", 6: "MUSIC"}[operation]]


def compare_source(plan_data, outcome, data):
    values = data.get("values", {})
    source_root = values.get("official_website")
    submitted_root = plan_data.get("official_root")
    if source_root and submitted_root and website_host(source_root) != website_host(submitted_root):
        return "CONFLICT", {**data, "problems": ["WEBSITE_IDENTITY_CONFLICT"]}
    return outcome, data
