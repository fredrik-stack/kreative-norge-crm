"""Del B, operator only. Read an independently confirmed business page, never search results."""
import re
from urllib.parse import urljoin, urlsplit

from django.conf import settings

from crm.services import brave_budget
from crm.services.images.fetch import SecureImageFetchError
from crm.services.phone_normalization import normalize_phone
from . import enrichment, model_package, official_site

# A role mailbox on the confirmed domain. Never construct an address from a name.
_MAIL = re.compile(r"(?<![\w.@+-])((?:post|info|kontakt|contact|hei|hello|postmottak|kontor|office)"
                   r"@(?:[a-z0-9-]+\.)+[a-z]{2,63})(?![\w@+-]|\.\w)", re.I)
_BOARD = re.compile(r"(?:sentralbord(?:et)?|switchboard)\s*:?\s*((?:(?:\+|00)47[ .-]?)?[23567](?:[ .-]?[0-9]){7})", re.I)
_LABELS = {**enrichment.SITE_LINK_LABELS, "kontakt-oss": "CONTACT", "contact-us": "CONTACT", "about-us": "ABOUT"}
_BREAKS = {"div", "li", "p", "section", "address", "br", "tr", "article", "main", "footer", "header"}
_HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0\b", re.I)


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
    return enrichment.registry_website(url)


class _Page(enrichment.OfficialPage):
    """Only visible first-party contact contexts. Keep secondary requests inside the confirmed branch."""
    def __init__(self, url, branch):
        super().__init__(url)
        self.branch = branch
        self.host = enrichment.website_host(url)
        self.pages = {}
        self.contacts = {"email": set(), "phone": set()}
        self.line = ""
        self.tel = ""
        self.local = not branch
        self.container = []
        self.about = _LABELS.get(urlsplit(url).path.rstrip("/").split("/")[-1].lower()) == "ABOUT"

    def _flush(self):
        text, tel = " ".join(self.line.split()), self.tel
        self.line = self.tel = ""
        if (len(text) > 300 or enrichment._UNRELATED.search(text)
                or re.search(r"\b(?:mobil|privat|ansatt\w*|direkte|daglig leder|personlig)\b", text, re.I)):
            return
        for match in _MAIL.finditer(text):
            if match[1].lower().split("@")[1] == self.host:
                self.contacts["email"].add(match[1].lower())
        number = _BOARD.fullmatch(text)
        if number:
            phone = normalize_phone(number[1], "NO").e164
            if phone and (not tel or normalize_phone(tel, "NO").e164 == phone):
                self.contacts["phone"].add(phone)

    def handle_data(self, data):
        super().handle_data(data)
        if self.local and not self.ignore_links and not self.partner_section and len(self.line) <= 300:
            self.line += data[:301]

    def handle_endtag(self, tag):
        if tag in _BREAKS:
            self._flush()
        super().handle_endtag(tag)
        if self.container and self.container[-1][0] == tag:
            _, self.local = self.container.pop()

    def handle_starttag(self, tag, attrs):
        if tag in _BREAKS:
            self._flush()
        data = dict(attrs)
        if tag in {"header", "nav", "footer", "section", "main", "article"}:
            self.container.append((tag, self.local))
            if tag in {"header", "nav"} or tag == "footer" and self.branch:
                self.local = False
            elif tag in {"main", "article", "section"} and not self.container[:-1]:
                self.local = True
        if _HIDDEN.search(data.get("style") or ""):
            attrs = [*attrs, ("hidden", "")]
        href = data.get("href") or ""
        try:
            super().handle_starttag(tag, attrs)
        except ValueError:
            self.anchor = None
            return
        if not self.local:
            self.anchor = None
        if tag != "a" or not href or self.ignore_links or self.partner_section:
            return
        if href.lower().startswith("mailto:"):
            if self.local and _MAIL.fullmatch(href[7:]):
                self.line += " " + href[7:] + " "
            return
        if href.lower().startswith("tel:"):
            if self.local:
                self.tel = href[4:][:64]
            return
        if re.search(r"[?#@\\%]", href) or set(href.split("/")) & {".", ".."}:
            return
        target = _confirmed_url(urljoin(self.url, href))
        if not target or enrichment.website_host(target) != self.host:
            return
        path = urlsplit(target).path.rstrip("/")
        parent, _, segment = path.rpartition("/")
        label = _LABELS.get(segment.lower())
        if label and parent == self.branch:
            self.pages.setdefault(label, target)


def _read(url, branch):
    try:
        response = official_site._fetch_page(url, expected="html", max_bytes=1_000_000,
                                             max_redirects=1, canonical_site_only=True)
        final = _confirmed_url(response.final_url)
        if (not final or enrichment.website_host(final) != enrichment.website_host(url)
                or urlsplit(final).path.rstrip("/") != urlsplit(url).path.rstrip("/")):
            return "CONFLICT", None
        page = _Page(final, branch)
        page.feed(response.body.decode("utf-8", errors="replace"))
        page.close()
        page._flush()
        return "FOUND", page
    except SecureImageFetchError as error:
        if error.code == "response_too_large":
            return "TOO_LARGE", None
        return {404: "NOT_FOUND", 429: "RATE_LIMITED"}.get(error.http_status, "FAILED"), None
    except (OSError, ValueError, RecursionError, AssertionError):
        return "FAILED", None


def official(website, *, authorize):
    """authorize() must bind the approved URL, operator, office, revision and expiry.

    Return only to the authorized process. Profiles still need independent support;
    a first-party link alone is neither a confirmed account nor a publication right.
    """
    result = dict(status="DISABLED", pages=0, fields={}, conflicts=[], profiles={}, outcomes=[])
    if not enabled() or authorize() is not True:
        return result
    first = _confirmed_url(website)
    if not first:
        return {**result, "status": "NO_BASIS"}
    branch = urlsplit(first).path.rstrip("/")
    sources = {}
    urls = [first]
    for url in urls:
        if not enabled() or authorize() is not True:
            return {**result, "status": "REVOKED", "fields": {}, "profiles": {}, "conflicts": []}
        status, page = _read(url, branch)
        result["pages"] += 1
        result["outcomes"].append(status)
        if not enabled() or authorize() is not True:
            return {**result, "status": "REVOKED", "fields": {}, "profiles": {}, "conflicts": []}
        if not page:
            if url == first:
                return {**result, "status": status}
            if status in {"RATE_LIMITED", "FAILED", "CONFLICT"}:
                break
            continue
        if url == first:
            result["fields"]["website"] = dict(value=page.url, url=page.url, role="OFFICIAL")
            urls.extend(page.pages[key] for key in ("CONTACT", "ABOUT", "MUSIC") if key in page.pages)
        for field, values in page.contacts.items():
            for value in values:
                sources.setdefault(field, {}).setdefault(value, page.url)
        description = page.excerpt or page.description
        if description and not model_package.PERSON.search(description) and (page.excerpt or url == first):
            result["fields"]["description"] = dict(value=description, url=page.url, role="EXCERPT")
        for profile in sorted(page.social):
            field = enrichment.SOCIAL_FIELDS.get(urlsplit(profile).hostname.removeprefix("www."))
            if field and len(profile) <= 200:
                values = result["profiles"].setdefault(field, [])
                if profile not in values:
                    values.append(profile)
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
