"""Independently authorized business and directory pages. Never consume search results."""
from dataclasses import dataclass, field
import re
from urllib.parse import urlsplit

from django.conf import settings

from crm.services import brave_budget
from crm.services.images.fetch import SecureImageFetchError
from crm.services.phone_normalization import normalize_phone
from . import enrichment, model_package, official_site
from .profile_sources import profile_key, same_name

# A role mailbox on the confirmed domain. Never construct an address from a name.
_MAIL = re.compile(r"(?<![\w.@+-])((?:post|info|kontakt|contact|hei|hello|postmottak|kontor|office)"
                   r"@(?:[a-z0-9-]+\.)+[a-z]{2,63})(?![\w@+-]|\.\w)", re.I)
_BOARD = re.compile(r"(?:sentralbord(?:et)?|switchboard)\s*:?\s*((?:(?:\+|00)47[ .-]?)?[23567](?:[ .-]?[0-9]){7})", re.I)
_BREAKS = {"div", "li", "p", "section", "address", "br", "tr", "article", "main", "footer", "header"}
_COMMON = re.compile(
    r"(?:fellespost(?:kasse)?|hovedadresse|generelle henvendelser|sentral e-post|postmottak|"
    r"felles e-post(?:adresse)?|e-post til (?:kontoret|administrasjonen))\s*:?\s*"
    r"([a-z]{2,10}@(?:[a-z0-9-]+\.)+[a-z]{2,63})(?:\s+\1)?[.]?", re.I)


def mailbox(value, host, source_url):
    """Structural guard for trusted local extraction. Context is verified on the page itself."""
    if (not isinstance(value, str) or not host or not value.lower().endswith("@" + host)
            or enrichment.website_host(source_url) != host):
        return False
    local = value.lower().split("@")[0]
    return bool(_MAIL.fullmatch(value) or (
        re.fullmatch(r"[a-z]{2,10}", local) and host.split(".")[0] == local
        and enrichment.page_label(source_url) == "CONTACT" and value.count("@") == 1
    ))


def enabled():
    return (settings.PUBLIC_SITE_ORIGIN == brave_budget.ORIGIN and settings.DEBUG is False
            and settings.IMPORT_WORKER_ENVIRONMENT == "staging"
            and settings.IMPORT_V2_SITE_SEARCH_ENABLED is True
            and settings.IMPORT_V2_ENRICHMENT_ENABLED is True
            and settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED is True)


def _confirmed_url(url):
    if (not isinstance(url, str) or not url.startswith("https://") or re.search(r"[\s?#@\\%\x00-\x1f]", url)
            or "//" in url[8:] or {".", ".."} & set(url[8:].split("/"))):
        return ""
    candidate = enrichment.registry_website(url)
    host = enrichment.website_host(candidate)
    if not host or host == "brave.com" or host.endswith(".brave.com"):
        return ""
    return candidate


class _Page(enrichment.OfficialPage):
    """Only visible first-party contact contexts. Keep secondary requests inside the confirmed branch."""
    def __init__(self, url, branch, *, name=""):
        super().__init__(url, branch=branch, name=name)
        self.host = enrichment.website_host(url)
        self.contacts = {"email": set(), "phone": set()}
        self.line = ""
        self.tel = ""
        self.shared = bool(branch and not (branch == "/no" and name))
        self.local = not self.shared
        self.container = []
        # In-memory evidence for checking a cited sentence. Never persist page text.
        self.evidence = ""
        self.site_name = ""
        self.business_links = {}

    def _profile(self, link):
        # For automated proposals, a person-like URL on its own is not evidence.
        # Organization.sameAs has already been scoped separately.
        if self.name:
            slug = urlsplit(link).path.strip("/").split("/")[-1].lstrip("@")
            if not (same_name(self.name, slug) or same_name(self.name, self.anchor_label)
                    or not self.shared and same_name(self.host.split(".")[0], slug)):
                return
        super()._profile(link)

    def _flush(self):
        text, tel = " ".join(self.line.split()), self.tel
        self.line = self.tel = ""
        if (len(text) > 300 or enrichment._UNRELATED.search(text)
                or re.search(r"\b(?:mobil|privat|ansatt\w*|direkte|daglig leder|personlig)\b", text, re.I)):
            return
        for match in _MAIL.finditer(text):
            if match[1].lower().split("@")[1] == self.host:
                self.contacts["email"].add(match[1].lower())
        common = _COMMON.fullmatch(text)
        if common and not self.shared and mailbox(common[1], self.host, self.url):
            self.contacts["email"].add(common[1].lower())
        number = _BOARD.fullmatch(text)
        if number:
            phone = normalize_phone(number[1], "NO").e164
            if phone and (not tel or normalize_phone(tel, "NO").e164 == phone):
                self.contacts["phone"].add(phone)

    def handle_data(self, data):
        super().handle_data(data)
        if (self.name and not self.blocked and not self.ignore_links and not self.partner_section
                and len(self.evidence) < enrichment.MAX_SOURCE_CHARS):
            self.evidence += " " + data[:enrichment.MAX_SOURCE_CHARS - len(self.evidence) - 1]
        if self.local and not self.ignore_links and not self.partner_section and len(self.line) <= 300:
            self.line += data[:301]

    def handle_endtag(self, tag):
        if tag in _BREAKS:
            self._flush()
        if tag in {"p", "h1", "h2", "h3", "title"} and self.evidence and len(self.evidence) < enrichment.MAX_SOURCE_CHARS:
            self.evidence += "\n"
        if tag == "a" and self.navigation and not self.ignore_links:
            self._business_link()
        super().handle_endtag(tag)
        if self.container and self.container[-1][0] == tag:
            _, self.local = self.container.pop()

    def _business_link(self):
        """Extra first-party navigation only for a name-bound discovery."""
        from urllib.parse import urljoin
        href = self.navigation
        if (not self.name or re.search(r"[#@%?\\\s]", href) or {"..", "."} & set(href.split("/"))
                or enrichment._UNRELATED.search(href) or enrichment._UNRELATED.search(self.anchor_label)):
            return
        url = _confirmed_url(urljoin(self.url, href))
        if not url or enrichment.website_host(url) != self.host:
            return
        parent, _, leaf = urlsplit(url).path.rstrip("/").rpartition("/")
        if parent not in {self.branch, self.branch+"/om-oss", self.branch+"/om", self.branch+"/besok-oss"}:
            return
        if leaf in {"kontakt-oss", "kontakt", "kontaktinformasjon"}:
            self.business_links.setdefault("CONTACT", url)
        elif leaf in {"om-oss", "om-museet", "om-festivalen", "om-klubben", "om-skolen"}:
            self.business_links.setdefault("ABOUT", url)

    def handle_starttag(self, tag, attrs):
        if tag in _BREAKS:
            self._flush()
        data = dict(attrs)
        if (tag == "meta" and (data.get("property") or "").lower() == "og:site_name"
                and not self.ignore_links and not self.site_name):
            self.site_name = (data.get("content") or "")[:180]
        if tag in {"header", "nav", "footer", "section", "main", "article"}:
            self.container.append((tag, self.local))
            if tag in {"header", "nav"} or tag == "footer" and self.shared:
                self.local = False
            elif tag in {"main", "article", "section"} and not self.container[:-1]:
                self.local = True
        href = data.get("href") or ""
        try:
            super().handle_starttag(tag, attrs)
        except ValueError:
            self.anchor = None
            return
        if not self.local and (self.shared or not self.name):
            self.anchor = None
        if "?" in href:
            self.navigation = ""
        if tag != "a" or not href or self.ignore_links or self.partner_section:
            return
        if href.lower().startswith("mailto:"):
            if self.local and mailbox(href[7:], self.host, self.url):
                self.line += " " + href[7:] + " "
            return
        if href.lower().startswith("tel:"):
            if self.local:
                self.tel = href[4:][:64]
            return


def _parse(final, branch, text, *, name="", directory_name=""):
    if directory_name:
        parts = urlsplit(final).path.strip("/").split("/")
        detail = len(parts) == 2 and parts[0] in {"artister", "artists", "lineup", "lineup-archive"}
        page = (_ArtistDetail if detail else _Directory)(final, directory_name)
    else:
        page = _Page(final, branch, name=name)
    page.feed(text)
    page.close()
    if not directory_name:
        page._flush()
    return page


def _read(url, branch, *, name="", directory_name=""):
    try:
        language = bool(name and not branch and urlsplit(url).path == "/")
        policy = {"allow_norwegian_home": True} if language else {}
        response = official_site._fetch_page(url, expected="html", max_bytes=1_000_000,
                                             max_redirects=1, canonical_site_only=True, **policy)
        final = _confirmed_url(response.final_url)
        changed = language and urlsplit(final).path in ("/no", "/no/")
        if (not final or enrichment.website_host(final) != enrichment.website_host(url)
                or not changed and urlsplit(final).path.rstrip("/") != urlsplit(url).path.rstrip("/")):
            return "CONFLICT", None
        page = _parse(final, "/no" if changed else branch,
                      response.body.decode("utf-8", errors="replace"), name=name, directory_name=directory_name)
        if changed and not page.identity:
            return "CONFLICT", None
        return "FOUND", page
    except SecureImageFetchError as error:
        if error.code == "response_too_large":
            return "TOO_LARGE", None
        return {404: "NOT_FOUND", 429: "RATE_LIMITED"}.get(error.http_status, "FAILED"), None
    except (OSError, ValueError, RecursionError, AssertionError):
        return "FAILED", None


def _profiles(result, links, url):
    for profile in sorted(links):
        field = enrichment.SOCIAL_FIELDS.get(urlsplit(profile).hostname.removeprefix("www."))
        if not field or not profile_key(profile):
            continue
        values = result["profiles"].setdefault(field, [])
        if len(values) < 32 and all(profile_key(profile) != profile_key(other) for other in values):
            values.append(profile)
            result["profile_sources"].setdefault(field, {})[profile] = url


def official(website, *, authorize, name=""):
    """authorize() must bind the approved URL, operator, office, revision and expiry.

    Supply the cleared exact business name for structured data and Norwegian landing
    pages. The caller must independently verify ownership of the site and branch.
    """
    return _official(website, authorize=lambda: enabled() and authorize(), name=name, read=_read)


def _official(website, *, authorize, name, read, discover=False):
    result = dict(status="DISABLED", pages=0, fields={}, conflicts=[], profiles={}, profile_sources={}, outcomes=[])
    if authorize() is not True:
        return result
    first = _confirmed_url(website)
    if not first:
        return {**result, "status": "NO_BASIS"}
    branch = urlsplit(first).path.rstrip("/")
    sources = {}
    urls = [first]
    for url in urls:
        if authorize() is not True:
            return {**result, "status": "REVOKED", "fields": {}, "profiles": {}, "profile_sources": {}, "conflicts": []}
        status, page = read(url, branch, name=name)
        result["pages"] += 1
        result["outcomes"].append(status)
        if authorize() is not True:
            return {**result, "status": "REVOKED", "fields": {}, "profiles": {}, "profile_sources": {}, "conflicts": []}
        if not page:
            if url == first:
                return {**result, "status": status}
            if status in {"RATE_LIMITED", "CONFLICT"} or status == "FAILED" and not discover:
                break
            continue
        if name:
            result.setdefault("verified_pages", []).append(page.url)
        if url == first:
            result["fields"]["website"] = dict(value=page.url, url=page.url, role="OFFICIAL")
            branch = page.branch
            if branch == "/no" and page.identity:
                result["language_home"] = True
            urls.extend(page.links[key] for key in ("CONTACT", "ABOUT", "MUSIC")
                        if key in page.links and page.links[key] != page.url)
        for field, values in page.contacts.items():
            for value in values:
                sources.setdefault(field, {}).setdefault(value, page.url)
        description = page.excerpt or page.description
        if description and not model_package.PERSON.search(description) and (page.excerpt or url == first):
            result["fields"]["description"] = dict(value=description, url=page.url, role="EXCERPT")
        _profiles(result, page.social, page.url)
    if not name:
        # A legacy two-source check has no independently named automatic authority.
        result["profile_sources"] = {}
    for field, candidates in sources.items():
        if len(candidates) > 1:
            result["conflicts"].append(field)
            continue
        value, source = next(iter(candidates.items()))
        if field == "phone":
            result["fields"]["phone_country"] = dict(value="NO", url=source, role="SWITCHBOARD")
        result["fields"][field] = dict(value=value, url=source, role="MAILBOX" if field == "email" else "SWITCHBOARD")
    result["conflicts"].extend(k for k, v in result["profiles"].items() if len(v) > 1)
    result["status"] = "FOUND" if all(s == "FOUND" for s in result["outcomes"]) else "PARTIAL"
    return result


def _person_scope(attrs):
    return any(re.search(r"(?:^|[/#:\s])person(?:[/#\s]|$)", value, re.I)
               for key, value in attrs if key in {"itemtype", "typeof"} and value)


def _detail_label(text):
    return "".join(c for c in text.casefold() if c.isalnum())


class _ArtistDetail(enrichment.OfficialPage):
    """One named performer on a cleared program page. Never infer a site-wide owner.

    Accepted boundaries: a single article with a direct or header title, or a title
    and adjacent profile strip in one wrapper. Never bubble links up the DOM.
    """
    def __init__(self, url, name):
        super().__init__(url)
        self.actor = name
        self.entries = []
        self.matched = 0
        self.headings = 0
        self.title_text = None
        self.wrapper = 0
        self.strip = 0
        self.layout = ""
        label = _detail_label(name)
        self.slugs = {label, re.sub(r"[\W_]+", "-", name.casefold()).strip("-")}
        parsed = urlsplit(url)
        self.invalid = (not label or label.isnumeric()
                        or label in {_detail_label(part) for part in parsed.hostname.split(".")}
                        or parsed.path.strip("/").split("/")[-1].casefold() not in self.slugs)

    def handle_starttag(self, tag, attrs):
        if tag == "h1":
            self.headings += 1
        if self.wrapper and self.layout != "inline" and len(self.entries) == self.wrapper:
            # Only the immediately following division belongs to this title.
            if tag == "div" and not self.strip:
                self.strip = self.wrapper + 1
            else:
                self.wrapper = 0
        labels = " ".join(v for k, v in attrs if v and k in {"id", "class", "title", "aria-label", "alt"})
        if (_person_scope(attrs) or tag in ("nav", "footer")
                or (tag == "header" and (self.entries[-1:] != ["article"] or self.wrapper))
                or re.search(r"\b(?:host|owner|arrangør|related|recommended|venue)\b", labels, re.I)):
            attrs = [*attrs, ("hidden", "")]
        if tag in {"article", "div"}:
            attrs = [(k, re.sub(r"\bartist\b", "", v, flags=re.I) if k == "class" and v else v)
                     for k, v in attrs]
        super().handle_starttag(tag, attrs)
        if tag == "h1":
            if self.entries[-2:] == ["article", "header"]:
                self.layout = "article"
            elif self.entries[-1:] == ["article"]:
                self.layout = "inline"
            elif self.entries[-2:] == ["div", "div"]:
                self.layout = "strip"
            if self.layout and not self.ignore_links and not self.partner_section:
                self.title_text = ""
        if tag in ("h2", "h3", "h4", "h5", "h6") and self.wrapper:
            self.wrapper = 0
        if tag not in enrichment._VOID:
            self.entries.append(tag)

    def handle_data(self, data):
        super().handle_data(data)
        if self.title_text is not None and not self.ignore_links:
            self.title_text = (self.title_text + data[:257])[:257]

    def _profile(self, link):
        if not self.wrapper or not self.strip or len(self.social) >= 32:
            return
        # A link must identify the same actor independently of its anchor text.
        path = self.entries[self.strip:-1]
        if path and (self.layout != "article" or any(t not in ("div", "ul", "li") for t in path)):
            return
        slug = urlsplit(link).path.strip("/").split("/")[-1].lstrip("@")
        if slug.casefold() in self.slugs:
            self.social.add(link)

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag in enrichment._VOID:
            return
        if not self.entries or self.entries.pop() != tag:
            self.invalid = True
            return
        if tag == "h1" and self.title_text is not None:
            if " ".join(self.title_text.casefold().split()) == " ".join(self.actor.casefold().split()):
                if self.layout == "inline":
                    self.strip = self.wrapper = len(self.entries)
                else:
                    self.wrapper = len(self.entries) - 1
            self.title_text = None
        if len(self.entries) < self.wrapper:
            self.wrapper = 0

    def close(self):
        super().close()
        if self.invalid or self.entries or self.headings != 1 or not self.social:
            self.social.clear()
        else:
            self.matched = 1


@dataclass
class _Entry:
    tag: str
    # None is unlabelled. False blocks association through a different heading.
    selected: bool | None = None
    links: set[str] = field(default_factory=set)


class _Directory(enrichment.OfficialPage):
    """Keep only a single closed entry with an exact heading and named business link.

    No page-global JSON-LD, address, phone, text or site-owner links are evidence
    of the listed business. A name match alone is never an identity decision.
    """
    _ENTRIES = {"main", "section", "article", "li", "tr", "p"}
    _LABELS = {"h1", "h2", "h3", "h4", "h5", "h6", "strong", "th"}

    def __init__(self, url, name):
        super().__init__(url)
        self.actor = name
        self.entries = []
        self.matched = 0
        self.title_tag = ""
        self.title_text = ""

    def handle_starttag(self, tag, attrs):
        # An artist listing can be authorized for this performer. Its enclosing
        # site cannot. Keep sponsor/partner and hidden-element filtering active.
        if tag in self._ENTRIES:
            self.entries.append(_Entry(tag))
            attrs = [(k, re.sub(r"\bartist\b", "", v, flags=re.I) if k == "class" and v else v)
                     for k, v in attrs]
        if tag in ("footer", "header", "nav") or _person_scope(attrs):
            attrs = [*attrs, ("hidden", "")]
        super().handle_starttag(tag, attrs)
        if tag in self._LABELS and self.entries and not self.ignore_links and not self.title_tag:
            self.title_tag = tag
            self.title_text = ""

    def handle_data(self, data):
        super().handle_data(data)
        if self.title_tag and not self.ignore_links and len(self.title_text) <= 256:
            self.title_text += data[:257]

    def _profile(self, link):
        if not self.entries or self.title_tag:
            return
        slug = urlsplit(link).path.strip("/").split("/")[-1].lstrip("@")
        named_anchor = same_name(self.actor, self.anchor_label)
        if not (named_anchor or same_name(self.actor, slug)):
            return
        if named_anchor and all(entry.selected is None for entry in self.entries):
            self.entries[-1].selected = True
        for entry in reversed(self.entries):
            if entry.selected is False:
                return
            if entry.selected:
                if len(entry.links) < 32:
                    entry.links.add(link)
                return

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == self.title_tag and self.entries:
            self.title_tag = ""
            entry = self.entries[-1]
            entry.selected = entry.selected is None and same_name(self.actor, self.title_text)
        if self.entries and tag == self.entries[-1].tag:
            entry = self.entries.pop()
            if entry.selected:
                self.matched += 1
                self.social.update(entry.links)


def directory(url, *, authorize, name):
    """Caller must authorize this exact directory URL and actor. Never follow links."""
    return _directory(url, authorize=lambda: enabled() and authorize(), name=name, read=_read)


def _directory(url, *, authorize, name, read):
    result = dict(status="DISABLED", profiles={}, profile_sources={}, conflicts=[])
    if authorize() is not True:
        return result
    if (not isinstance(name, str) or not name.strip() or not url or _confirmed_url(url) != url
            or not urlsplit(url).path.strip("/")):
        return {**result, "status": "NO_BASIS"}
    status, page = read(url, "", directory_name=name)
    if authorize() is not True:
        return {**result, "status": "REVOKED"}
    if not page:
        return {**result, "status": status}
    if page.matched != 1 or page.entries:
        return {**result, "status": "CONFLICT" if page.matched else "NO_RESULT"}
    _profiles(result, page.social, page.url)
    result["conflicts"] = [field for field, links in result["profiles"].items() if len(links) > 1]
    result["status"] = "FOUND" if result["profiles"] else "NO_RESULT"
    return result
