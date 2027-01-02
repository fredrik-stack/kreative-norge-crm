"""Independently authorized business and directory pages. Never consume search results."""
from collections import Counter
from dataclasses import dataclass, field
import json
import re
from urllib.parse import urlsplit

from django.conf import settings

from crm.services import brave_budget
from crm.services.images.fetch import SecureImageFetchError
from crm.services.phone_normalization import normalize_phone
from .research_trace import mark
from . import enrichment, model_package, official_site
from .profile_sources import profile_key, same_name
from .research_clearance import RESTRICTED

# A role mailbox on the confirmed domain. Never construct an address from a name.
_MAIL = re.compile(r"(?<![\w.@+-])((?:post|info|kontakt|contact|hei|hello|postmottak|kontor|kontoret|office|"
                   r"fellespost|administrasjon|administrasjonen|sekretariat|sekretariatet|resepsjon|resepsjonen)"
                   r"@(?:[a-z0-9-]+\.)+[a-z]{2,63})(?![\w@+-]|\.\w)", re.I)
_NUMBER = r"((?:(?:\+47|0047|\(\+47\))[ .-]?)?[23567](?:[ .-]?[0-9]){7})"
_BOARD = re.compile(r"(?:sentralbord(?:et)?|switchboard|hovednummer)\s*:?\s*" + _NUMBER, re.I)
_PHONE = re.compile(r"(?:telefon|tlf\.?)\s*:?\s*" + _NUMBER, re.I)
_PHONE_LABEL = re.compile(r"(?:telefon|tlf\.?)\s*:?", re.I)
_PHONE_PAGE = {"telefon og adresse", "telefon og adresser"}
_MAIL_LABEL = re.compile(r"(?:e-?post(?:adresse)?|post|fellespost|felles e-post|mail|ta kontakt|send e-post)\s*:?", re.I)
_HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_SECTIONS = {"header", "nav", "footer", "section", "main", "article", "address"}
_BREAKS = _SECTIONS | _HEADINGS | {"div", "li", "p", "br", "tr", "dt", "dd", "th", "td", "title"}
_NOT_GENERAL = re.compile(r"\b(?:mobil|privat|ansatt\w*|direkte|daglig leder|personlig|avdeling\w*|"
                          r"presse\w*|billet\w*|booking\w*|staff|employee|department|press)\b", re.I)
_COMMON = re.compile(
    r"(?:fellespost(?:kasse)?|hovedadresse|generelle henvendelser|sentral e-post|postmottak|"
    r"felles e-post(?:adresse)?|e-post til (?:kontoret|administrasjonen))\s*:?\s*"
    r"([a-z]{2,20}@(?:[a-z0-9-]+\.)+[a-z]{2,63})(?:\s+\1)?[.]?", re.I)
_ENTITY_TITLE = re.compile(r"(?:\b(?:as|asa|enk|sa|da|ans|nuf|avdeling|stiftelse|kommune|foretak)|"
                           r"museum|festival|kulturhus|teater|klubb|scene|skole|orkester|forening)$", re.I)
def _neutral_profile_label(label, field=None):
    # A matching handle cannot override an unknown owner in the link text.
    plain = " ".join(label.casefold().split())
    match = re.fullmatch(
        r"(?:(?:følg oss|follow us|besøk oss)(?: på| on)? ?)?"
        r"(?:(facebook|fb|instagram|ig|linkedin|youtube|tiktok)(?:[- ](?:side|profil|kanal))?)?", plain)
    if not match:
        return False
    channel = {"fb": "facebook", "ig": "instagram"}.get(match[1], match[1])
    return not channel or not field or field == channel + "_url"


# A descriptive phrase is neither proof of identity nor another organisation.
# Only a matching heading AND independent site metadata may support it.
_TAGLINE = re.compile(r"(?:[Mm]usikk|[Jj]azz|[Kk]unst|[Kk]ultur|[Kk]onserter) (?:ved|i|på|for) [a-zæøå]{2,32}(?: [a-zæøå]{2,32})?")

# A closed descriptive vocabulary, never a wildcard for another owner's name.
_CULTURAL_DESCRIPTION = re.compile(
    r"Norges (?:første|eneste|eldste) (?:profesjonelle )?(?:teater|scene|festival|kulturhus|museum)"
    r"(?: (?:med|som har) (?:tegnspråk|nynorsk|samisk|norsk) som scenespråk)?[.!]?"
)


_PAGE_LABEL = re.compile(r"(?:kontakt(?: oss|informasjon)?|om(?: oss| museet| festivalen| klubben)?|"
                         r"åpningstider|informasjon|musikk|aktuelt|nyheter|velkommen|forside|"
                         r"(?:kommende )?(?:arrangementer|konserter|utstillinger|program))", re.I)


def _branded(value, host, name):
    """A role address must identify the branch, not just its parent."""
    label = host.split(".")[0]
    return bool(re.fullmatch(r"[a-z]{4,40}\.(?:no|museum|example)", host)
                and name.casefold().split(" ")[0] == label
                and re.fullmatch(re.escape(label) + r"\.post@[a-z][a-z-]{2,39}\.(?:no|example)", value))


def mailbox(value, host, source_url, *, name=""):
    """Structural guard for trusted local extraction. Context is verified on the page itself."""
    if not isinstance(value, str) or not host or enrichment.website_host(source_url) != host:
        return False
    if not value.lower().endswith("@" + host):
        return _branded(value, host, name)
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
        self.mail = ""
        self.link_depth = 0
        self.link_title = ""
        self.specialized = False
        self.shared = bool(branch and not (branch == "/no" and name))
        self.local = not self.shared
        self.container = []
        self.general = True
        self.previous_mail_heading = False
        self.named_contact = False
        self.pending = ""
        # In-memory evidence for checking a cited sentence. Never persist page text.
        self.evidence = ""
        self.site_name = ""
        self.descriptive_metadata = False
        self.other_metadata = False
        self.exact_title = False
        self.program_label = ""
        self.identity_conflict = False
        self.title_seen = False
        self.neutral_title = False
        self.edition_title = False
        self.branded_profile = False
        self.named_heading = False
        self.named_title = False
        self.denied_channels = set()
        self.business_links = {}
        self.secondary_links = {}
        self.secondary_owner = False
        self.secondary_conflict = False
        self.footer = None

    def _check_label(self, tag, text):
        """A title mentioning this branch cannot override conflicting ownership."""
        # Internal name matching ignores business suffixes. For external
        # evidence an explicit sole trader identity overrides that equivalence.
        if RESTRICTED.search(text):
            self.identity_conflict = True
            return
        if not self.name:
            return
        if tag == "title":
            if self.title_seen:
                self.exact_title = False
                self.secondary_conflict = True
                return
            self.title_seen = True
            self.exact_title = bool(re.fullmatch(
                r"(?:forside [–—|-] )?" + re.escape(self.name.casefold()), text.strip().casefold()))
        # Never infer a programme from the number of headings. Only the
        # matching text of a local event link inside this heading qualifies.
        heading = " ".join(text.casefold().split())
        program = (tag == "h1" and "main" in self.sections and not self.blocked
                   and self.descriptive_metadata and self.exact_title and (
                       heading == self.program_label or re.fullmatch(
                           r"(?:kommende|aktuelle|våre|tidligere|vårens|høstens) forestillinger", heading)))
        parts = [" ".join(p.split()) for p in re.split(r"\s+[|–—-]\s+", text) if p.strip()]
        if tag == "title" and not self.shared:
            if (not self.branch and not urlsplit(self.url).path.strip("/")
                    and re.fullmatch(re.escape(self.name.casefold()) + r" 20[0-9]{2}", text.strip().casefold())):
                # The year is only admissible on a corroborated festival
                # homepage. Resolve after reading metadata and visible links.
                self.edition_title = True
                return
            # An explicit owner followed by a short descriptive suffix.
            # Never split off another organisation or a branch as a slogan.
            head, sep, tail = text.partition(": ")
            if sep and same_name(self.name, head):
                if not _TAGLINE.fullmatch(tail.strip()) and not _PAGE_LABEL.fullmatch(tail.strip()):
                    self.identity_conflict = True
                    return
                parts = [head, tail]
            elif len(parts) == 1 and not same_name(self.name, text) and (
                    _PAGE_LABEL.fullmatch(text) or _TAGLINE.fullmatch(text)):
                self.neutral_title = True
                return
        for part in parts:
            subject = re.sub(r"^(?:kontakt|om|velkommen til|opplev) ", "", part, flags=re.I)
            # Extra routes must name this business and cannot share a
            # page title or primary heading with a different owner.
            actor = same_name(self.name, subject)
            if actor:
                self.secondary_owner = True
                if tag == "title":
                    self.named_title = True
                elif same_name(self.name, part):
                    self.named_heading = True
            elif not (program or _PAGE_LABEL.fullmatch(part) or part.casefold() in _PHONE_PAGE
                      or self._practical_label(part.casefold())):
                self.secondary_conflict = True
            if actor or _PAGE_LABEL.fullmatch(part) or self._practical_label(part.casefold()):
                continue
            # A municipality may own a specifically scoped path. This never
            # authorizes its general contact block or social profiles.
            if self.shared and tag == "title" and part.casefold().endswith(" kommune"):
                continue
            if (re.search(r"\b(?:avd\.?|avdeling|filial)\b", part, re.I)
                    or re.match(r"^(?:stiftelsen|stiftinga|foreningen|foreininga)\b", subject, re.I)
                    or _ENTITY_TITLE.search(part)
                    or same_name(self.host.split(".")[0], part)
                    or tag == "h1" and re.match(r"^(?:kontakt|om) ", part, re.I)
                    or tag == "title" and len(parts) == 1 and not same_name(self.name, part)):
                self.identity_conflict = True

    def _practical_label(self, label):
        return (not self.shared and label == "praktisk informasjon"
                and urlsplit(self.url).path.rstrip("/") == "/informasjon/praktisk-informasjon")

    def _check_organization(self):
        if not self.structured or len(self.structured) > 65536:
            return
        try:
            obj = json.loads(self.structured)
        except (ValueError, RecursionError):
            return
        items = obj.get("@graph", [obj]) if isinstance(obj, dict) else obj
        if not isinstance(items, list):
            return
        for item in items[:64]:
            if (not isinstance(item, dict) or item.get("@type") not in
                    ("Organization", "MusicGroup", "PerformingGroup", "Museum", "Corporation")):
                continue
            if any(RESTRICTED.search(str(item.get(key, ""))) for key in ("name", "legalName", "alternateName")):
                self.identity_conflict = True
            url = item.get("url") or self.url
            if (isinstance(url, str) and enrichment.website_host(url) == self.host
                    and item.get("name") and not same_name(self.name, item["name"])):
                self.identity_conflict = True

    def _footer_contact(self):
        # Only a complete, adjacent, explicitly named first-party block.
        # Never construct a value. The visible role address must equal its
        # mailto target and both contacts must belong to the same block.
        lines, mailto = self.footer
        self.footer = None
        if len(lines) not in (5, 8) or not mailto or not _branded(mailto, self.host, self.name):
            return
        if not re.fullmatch(re.escape(self.name) + r"(?: [–—-] det nasjonale museet for "
                            r"(?:musikk|populærmusikk|kunst|arkitektur|design|kulturhistorie))?", lines[0], re.I):
            return
        if any(_NOT_GENERAL.search(line) or enrichment._UNRELATED.search(line) for line in lines):
            return
        # No open-ended text between the actor and the contacts. An optional
        # postal block must be complete. Do not retain the address.
        if len(lines) == 8 and not (
                lines[1].casefold().strip(" :") in {"adresse", "besøksadresse"}
                and re.fullmatch(r"[a-zæøåé -]{1,48}(?:allé|alle|gate|gata|veg|veien|vegen|vei|kaia|kai|"
                                 r"plass|plassen|brygge|brygga) [1-9][0-9]{0,3}[a-z]?", lines[2], re.I)
                and re.fullmatch(r"[0-9]{4} [a-zæøå-]{2,32}", lines[3], re.I)):
            return
        labels = {lines[i].casefold().strip(" :"): lines[i+1] for i in (-4, -2)}
        if (not re.fullmatch(_NUMBER, labels.get("telefon", "")) or labels.get("e-post", "").lower() != mailto):
            return
        phone = normalize_phone(labels["telefon"], "NO").e164
        if phone:
            self.contacts["phone"].add(phone)
            self.contacts["email"].add(mailto)

    def _profile(self, link):
        field = enrichment.SOCIAL_FIELDS.get(urlsplit(link).hostname.removeprefix("www."))
        if self.specialized or RESTRICTED.search(self.anchor_label) or _NOT_GENERAL.search(self.anchor_label):
            self.denied_channels.add(field)
            mark("site", field, "denied")
            return
        # For automated proposals, a person-like URL on its own is not evidence.
        # Organization.sameAs has already been scoped separately.
        if self.name:
            slug = urlsplit(link).path.strip("/").split("/")[-1].lstrip("@")
            # Conflicting labels cannot be overridden by an identical slug.
            # A business label alone cannot promote an arbitrary handle.
            named = same_name(self.name, self.anchor_label)
            channel = {"facebook_url": "facebook", "instagram_url": "instagram"}.get(field)
            invitations = set()
            branded = ""
            if (channel and self.general and not self.shared and same_name(self.name, slug)
                    and self.host.split(".")[0].casefold() == slug.casefold()):
                branded = f"besøk {self.name.casefold()} på {channel}"
                invitations = {branded, f"kontakt oss på {channel}", f"{self.name.casefold()} på {channel}"}
            # The title can contradict the visible label, never replace it.
            for label in (self.link_title, self.anchor_label):
                if not (_neutral_profile_label(label, field) or same_name(self.name, label)
                        or " ".join(label.casefold().split()) in invitations):
                    self.denied_channels.add(field)
                    mark("site", field, "wrong_owner")
                    return
            if branded and " ".join(self.anchor_label.casefold().split()) == branded:
                self.branded_profile = True
            if not (same_name(self.name, slug)
                    or named and same_name(self.host.split(".")[0], slug)
                    or not self.shared and same_name(self.host.split(".")[0], slug)
                    and (same_name(self.site_name, self.name)
                         or not any(same_name(part, slug) for part in self.name.split()))):
                mark("site", field, "unproven")
                return
        super()._profile(link)

    def _flush(self, *, heading=False):
        text, tel, mail = " ".join(self.line.split()), self.tel, self.mail
        self.line = self.tel = self.mail = ""
        # A block or line break inside a link splits its label. Don't treat
        # either fragment as a separate, unlinked contact after a flush.
        if self.link_depth:
            mail = tel = self.mail = self.tel = "invalid"
        # A run of equally scoped, labelled headings is a list of options.
        # Don't reopen general contact reading for the intervening body.
        heading_scope = self.general or (heading and self.previous_mail_heading)
        if text or tel or mail or heading:
            self.previous_mail_heading = False
        if "@" in text or mail and mail != "invalid":
            visible = _MAIL.search(text)
            # Only an empty mailto query is eligible. The visible line must
            # independently supply the same role address, never just a label.
            if mail.endswith("?"):
                mail = mail[:-1] if visible and visible[1].lower() == mail[:-1] else "invalid"
            if not heading_scope or not self.local or _NOT_GENERAL.search(text) or (
                    visible and not visible[1].lower().endswith("@"+self.host)):
                mark("site", "email", "wrong_owner")
            elif mail == "invalid" or not visible and not mail:
                mark("site", "email", "invalid")
            elif visible and mail and visible[1].lower() != mail:
                mark("site", "email", "disagree")
            else:
                mark("site", "email", "observed")
        if not text:
            if heading or tel or mail:
                self.pending = ""
                self.named_contact = False
            return
        pending, self.pending = self.pending, ""
        named_contact, self.named_contact = self.named_contact, False
        # Department and ticket-desk labels can be paragraphs, not just
        # headings. They also disqualify subsequent "contact us" links.
        specialized = _NOT_GENERAL.search(text) or re.match(r"^(?:avd\.?|filial)\s", text, re.I)
        if len(text) > 300 or enrichment._UNRELATED.search(text) or specialized:
            if (heading or _NOT_GENERAL.fullmatch(text.strip(" :"))
                    or (specialized and "@" not in text and not (mail or tel) and not re.search(_NUMBER, text))
                    or named_contact and not re.fullmatch(r"[^@\s]+@[^@\s]+", text)):
                self.general = False
                if specialized:
                    self.specialized = True
            return
        # A label can wrap a heading, a definition term or the first table
        # cell. Only adjacent, recognizable contact lines retain the scope
        # of a heading naming this exact actor.
        if named_contact and (_PHONE_LABEL.fullmatch(text) or _MAIL_LABEL.fullmatch(text)) and not (tel or mail):
            self.named_contact = True
            self.pending = text
            return
        if heading:
            # A heading changes the audience for all following lines in its
            # section. A generic "Telefon" label cannot establish ownership.
            label = text.casefold().strip(" :")
            actor = self.name.casefold()
            # Some sites style the entire contact line as a heading. Accept
            # just this visible role address. The heading still ends the
            # preceding context and cannot authorize the next line.
            if (heading_scope and self.local and actor and not self.shared and not tel
                    and not self.ignore_links and self.partner_section is None
                    and (box := _MAIL.search(text)) and box.end() == len(text)
                    and re.fullmatch(r"(?:e-?post|skjermbrev)\s*:", text[:box.start()].strip(), re.I)
                    and box[1].lower().endswith("@" + self.host)
                    and (not mail or mail == box[1].lower())):
                self.contacts["email"].add(box[1].lower())
                self.previous_mail_heading = True
            named = bool(actor and label in {f"kontakt {actor}", f"{actor} kontakt",
                                             f"kontaktinformasjon {actor}"})
            support = label in {"sentralbord", "sentralbordet", "switchboard", "hovednummer"}
            # The matching section heading can retain general context, but
            # cannot establish ownership, reopen a blocked section or turn
            # an unlabelled number into a switchboard.
            phone_page = (label in _PHONE_PAGE and self.secondary_owner and not self.secondary_conflict
                          and not self.shared and urlsplit(self.url).path.rstrip("/").rsplit("/", 1)[-1]
                          == label.replace(" ", "-"))
            about = (bool(actor) and not self.shared and self.secondary_owner
                     and not self.secondary_conflict and self._compact_about(urlsplit(self.url).path, label))
            self.general = (named or label == actor or self.general and
                            (support or phone_page or about or self._practical_label(label) or
                             label in {"kontakt", "kontakt oss", "kontaktinformasjon", "contact"}))
            self.named_contact = named
            if not support:
                return
        if not self.general:
            return
        if re.fullmatch(r"(?:sentralbord(?:et)?|switchboard|hovednummer)\s*:?", text, re.I):
            self.pending = text
            self.named_contact = named_contact
            return
        # A shared line may contain exactly two labelled, independently
        # checkable contacts. Never extract substrings from staff listings.
        if not self.shared and not heading and self.name and "@" in text:
            parts = re.split(r"\s*[·|•/]\s*|\s+[–-]\s+", text)
            if len(parts) == 2:
                for address, number in (parts, reversed(parts)):
                    box = _MAIL.search(address)
                    board = _BOARD.fullmatch(number) or (named_contact and _PHONE.fullmatch(number))
                    if (not box or not board or box.end() != len(address)
                            or box.start() and not _MAIL_LABEL.fullmatch(address[:box.start()].strip())):
                        continue
                    value = box[1].lower()
                    phone = normalize_phone(board[1], "NO").e164
                    if (value.endswith("@" + self.host) and (not mail or mail == value)
                            and phone and (not tel or re.fullmatch(_NUMBER, tel)
                                           and normalize_phone(tel, "NO").e164 == phone)):
                        self.contacts["email"].add(value)
                        self.contacts["phone"].add(phone)
                        self.named_contact = named_contact
                    return
        if pending and not _MAIL_LABEL.fullmatch(pending) and (
                number := re.fullmatch(_NUMBER, text) or _PHONE.fullmatch(text)):
            text = pending + " " + number[1]
        # Check the visible address against the target. Appending a mailto
        # value to the visible text can incorrectly corroborate the target
        # when the displayed address is different.
        if mail and mail != "invalid" and _MAIL_LABEL.fullmatch(text):
            text = mail
        match = _MAIL.search(text)
        if match and not tel and (not mail or mail == match[1].lower()) and match[1].lower().endswith("@" + self.host):
            prefix = text[:match.start()].strip()
            footer_contact = (self.name and not self.shared and any(t[0] == "footer" for t in self.container)
                              and re.fullmatch(r"kontakt oss\s*:?", prefix, re.I))
            if (not prefix or _MAIL_LABEL.fullmatch(prefix) or footer_contact) and text[match.end():] in ("", "."):
                self.contacts["email"].add(match[1].lower())
                self.named_contact = named_contact
                return
        common = _COMMON.fullmatch(text)
        if (common and not tel and not self.shared and (not mail or mail == common[1].lower())
                and mailbox(common[1], self.host, self.url)):
            self.contacts["email"].add(common[1].lower())
            self.named_contact = named_contact
            return
        number = _BOARD.fullmatch(text)
        if not number and named_contact and not self.shared:
            number = _PHONE.fullmatch(text)
        if number and not mail:
            phone = normalize_phone(number[1], "NO").e164
            if phone and (not tel or re.fullmatch(_NUMBER, tel) and normalize_phone(tel, "NO").e164 == phone):
                self.contacts["phone"].add(phone)
                self.named_contact = named_contact
        elif named_contact and "@" not in text:
            self.general = False

    def handle_data(self, data):
        super().handle_data(data)
        if self.partner_section and not self.ignore_links and "@" in data and _MAIL.search(data):
            mark("site", "email", "wrong_owner")
        if self.footer is not None and data.strip() and not self.ignore_links:
            if len(self.footer[0]) >= 14 or len(data) > 180:
                self.footer = None
            else:
                self.footer[0].append(" ".join(data.split()))
        if (self.name and not self.blocked and not self.ignore_links and not self.partner_section
                and len(self.evidence) < enrichment.MAX_SOURCE_CHARS):
            self.evidence += " " + data[:enrichment.MAX_SOURCE_CHARS - len(self.evidence) - 1]
        if self.local and not self.ignore_links and not self.partner_section and len(self.line) <= 300:
            self.line += data[:301]

    def handle_endtag(self, tag):
        if tag == "a":
            self.link_depth = max(0, self.link_depth - 1)
        if tag in ("title", "h1") and self.identity_text:
            self._check_label(tag, self.identity_text)
        if tag == "title":
            self.line = ""
        if tag == "script" and self.name and self.structured:
            self._check_organization()
        if tag in {"div", "footer"} and self.footer is not None:
            self._footer_contact()
        if tag in _BREAKS:
            self._flush(heading=tag in _HEADINGS)
        if tag in {"p", "h1", "h2", "h3", "title"} and self.evidence and len(self.evidence) < enrichment.MAX_SOURCE_CHARS:
            self.evidence += "\n"
        if tag == "a" and self.navigation and not self.ignore_links:
            self._business_link()
        super().handle_endtag(tag)
        if self.container and self.container[-1][0] == tag:
            _, self.local, self.general, self.specialized = self.container.pop()
            self.previous_mail_heading = False
            self.named_contact = False
            self.pending = ""

    def _compact_about(self, path, label):
        # An actual first-party link, never a generated path or a model citation.
        brand = self.host.split(".")[0]
        return (len(brand) >= 4 and path.rstrip("/") == "/om" + brand
                and same_name(self.name, brand) and label == "om " + self.name.casefold())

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
        # Additional navigation for a named, independent home page only.
        # Never synthesize a path or accept a URL from a search result here.
        if not self.branch and not urlsplit(self.url).path.strip("/") and self.partner_section is None:
            label = " ".join(self.anchor_label.casefold().split())
            if (self.identity_text is not None and "main" in self.sections
                    and parent in {"/forestilling", "/forestillinger", "/produksjoner", "/nyhet", "/nyheter", "/program"}
                    and re.fullmatch("[a-z0-9-]{1,96}", leaf)):
                self.program_label = label
            kind = None
            if self._compact_about(urlsplit(url).path, label):
                kind = "ABOUT"
            if (parent == "/informasjon" and leaf == "praktisk-informasjon"
                    and label == "praktisk informasjon"):
                kind = "CONTACT"
            if parent in {"/nb", "/nn", "/no"}:
                if leaf in {"kontakt", "kontakt-oss"} and label in {"kontakt", "kontakt oss", "kontaktinformasjon"}:
                    kind = "CONTACT"
                elif leaf == "om-oss" and label == "om oss":
                    kind = "ABOUT"
            if (parent in {"", "/om-oss", "/informasjon"} and leaf in {"telefon-og-adresser", "telefon-og-adresse"}
                    and label in {"telefon og adresser", "telefon og adresse", "kontakt", "kontakt oss"}):
                kind = "CONTACT"
            if kind:
                self.secondary_links.setdefault(kind, set()).add(url)
        if parent not in {self.branch, self.branch+"/om-oss", self.branch+"/om", self.branch+"/besok-oss",
                          self.branch+"/om-museet", self.branch+"/om-festivalen", self.branch+"/informasjon",
                          self.branch+"/om-"+self.host.split(".")[0]}:
            return
        if leaf in {"kontakt-oss", "kontakt", "kontaktinformasjon"}:
            self.business_links.setdefault("CONTACT", url)
        elif leaf in {"om-oss", "om-museet", "om-festivalen", "om-klubben", "om-skolen"}:
            self.business_links.setdefault("ABOUT", url)

    def handle_starttag(self, tag, attrs):
        if tag == "h1":
            self.program_label = ""
        if tag == "a":
            self.link_depth += 1
            if self.link_depth > 1 or sum(k == "href" for k, _ in attrs) > 1:
                self.mail = self.tel = "invalid"
        if tag in _BREAKS:
            self._flush()
            if (self.evidence and not self.evidence.endswith("\n")
                    and len(self.evidence) < enrichment.MAX_SOURCE_CHARS):
                self.evidence += "\n"
        data = dict(attrs)
        if (tag == "meta" and (data.get("property") or "").lower() == "og:site_name"
                and not self.ignore_links):
            value = data.get("content") or ""
            if RESTRICTED.search(value):
                self.identity_conflict = True
            # The plain spelling and its description can coexist. They
            # are one label, not independent confirmations of the owner.
            exact = value.casefold() == self.name.casefold()
            if self.descriptive_metadata and not exact:
                self.identity_conflict = True
            if self.name and value and not self.shared and not same_name(self.name, value):
                parts = re.split(r" [–—-] ", value, maxsplit=1)
                if (not self.other_metadata and not self.branch and not urlsplit(self.url).path.strip("/")
                        and len(parts) == 2 and parts[0].casefold() == self.name.casefold()
                        and _CULTURAL_DESCRIPTION.fullmatch(parts[1])):
                    self.descriptive_metadata = True
                else:
                    self.identity_conflict = True
            self.other_metadata |= not exact
            self.site_name = self.site_name or value[:180]
        if tag in _SECTIONS:
            self.previous_mail_heading = False
            self.container.append((tag, self.local, self.general, self.specialized))
            if tag != "address":
                self.named_contact = False
            self.pending = ""
            if tag in {"header", "nav"} or tag == "footer" and self.shared:
                self.local = False
            elif tag in {"main", "article", "section"} and not self.container[:-1]:
                self.local = True
        href = data.get("href") or ""
        if _person_scope(attrs) or any(_NOT_GENERAL.search(v) for k,v in attrs if v and
                                        k in {"id", "class", "title", "aria-label"}):
            # Inline employee names can introduce the next block's number.
            self.pending = ""
            self.general = self.named_contact = False
            self.previous_mail_heading = False
            attrs = [*attrs, ("hidden", "")]
        try:
            super().handle_starttag(tag, attrs)
        except ValueError:
            self.anchor = None
            return
        if self.ignore_links or self.partner_section:
            self.previous_mail_heading = False
        if tag == "div" and self.footer is not None:
            self._footer_contact()
        if self.footer is not None and (self.ignore_links or self.partner_section or tag in _HEADINGS or tag in _SECTIONS):
            self.footer = None
        if (tag == "strong" and self.footer is None and self.name and not self.shared and self.local
                and not self.ignore_links and not self.partner_section and self.container
                and self.container[-1][0] == "footer" and self.general):
            self.footer = [[], ""]
        if self.footer is not None and tag == "a" and href:
            if href.lower().startswith("mailto:") and len(href) <= 128 and not self.footer[1]:
                self.footer[1] = href[7:].lower()
            else:
                self.footer = None
        if not self.local and (self.shared or not self.name):
            self.anchor = None
        if tag == "a":
            self.link_title = data.get("title") or ""
        if "?" in href:
            self.navigation = ""
        if tag != "a" or not href or self.ignore_links or self.partner_section:
            return
        if href.lower().startswith("mailto:"):
            if self.local:
                value = href[7:].lower()
                target = value
                if (self.name and not self.shared and value.endswith("?")
                        and _MAIL.fullmatch(value[:-1])):
                    target = value[:-1]
                self.mail = value if not self.mail and mailbox(target, self.host, self.url) else "invalid"
                if self.mail == "invalid":
                    mark("site", "email", "invalid")
            return
        if href.lower().startswith("tel:"):
            if self.local:
                self.tel = href[4:] if not self.tel and 4 < len(href) <= 68 else "invalid"
            return
        if self.local:
            # A contact value displayed on an unrelated link is not evidence.
            self.mail = self.tel = "invalid"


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
        # A description cannot be an owner credential on its own.
        if page.descriptive_metadata and not (
                page.exact_title and not page.secondary_conflict
                and same_name(name, page.host.split(".")[0])
                and len(page.contacts["email"]) == 1
                and all(_MAIL.fullmatch(address) and address.endswith("@" + page.host)
                        for address in page.contacts["email"])):
            page.identity_conflict = True
        if page.edition_title:
            if (not page.secondary_conflict and page.branded_profile and page.site_name.casefold() == name.casefold()
                    and same_name(name, page.host.split(".")[0]) and not page.identity_conflict):
                page.identity = True
            else:
                page.identity_conflict = True
    return page


def _read(url, branch, *, name="", directory_name=""):
    try:
        language = bool(name and not branch and urlsplit(url).path == "/")
        policy = {"allow_norwegian_home": True} if language else {}
        source = "directory" if directory_name else "site"
        mark(source, "website", "attempt")
        response = official_site._fetch_page(url, expected="html", max_bytes=1_000_000,
                                             max_redirects=1, canonical_site_only=True, **policy)
        mark(source, "website", "fetched")
        if url != response.final_url:
            mark(source, "website", "redirected")
        final = _confirmed_url(response.final_url)
        changed = language and urlsplit(final).path in ("/no", "/no/")
        if (not final or enrichment.website_host(final) != enrichment.website_host(url)
                or not changed and urlsplit(final).path.rstrip("/") != urlsplit(url).path.rstrip("/")):
            mark(source, "website", "redirect")
            return "CONFLICT", None
        page = _parse(final, "/no" if changed else branch,
                      response.body.decode("utf-8", errors="replace"), name=name, directory_name=directory_name)
        mark(source, "website", "parsed")
        if changed and not page.identity:
            mark(source, "identity", "unproven")
            return "CONFLICT", None
        return "FOUND", page
    except SecureImageFetchError as error:
        reason = {404:"not_found", 429:"rate"}.get(error.http_status) or {
            "response_too_large":"large", "invalid_redirect":"redirect", "too_many_redirects":"redirect",
            "https_downgrade":"downgrade", "content_type":"content", "html_mismatch":"content",
            "http_error":"http", "timeout":"timeout", "empty_response":"empty",
            "connection_failed":"network", "dns_failed":"network",
        }.get(error.code, "blocked")
        mark(source, "website", reason)
        if error.code == "response_too_large":
            return "TOO_LARGE", None
        return {404: "NOT_FOUND", 429: "RATE_LIMITED"}.get(error.http_status, "FAILED"), None
    except (OSError, ValueError, RecursionError, AssertionError) as exc:
        mark(source, "website", "timeout" if isinstance(exc, TimeoutError) else
             "network" if isinstance(exc, OSError) else "decoding")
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


def secondary_navigation(page):
    if not page.identity or page.shared:
        return {}
    extra = {}
    for kind in ("CONTACT", "ABOUT"):
        candidates = page.secondary_links.get(kind, ())
        if kind not in page.links and len(candidates) == 1:
            extra[kind], = candidates
    return extra


def _official(website, *, authorize, name, read, discover=False, reserve_listing=False):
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
            routes = secondary_navigation(page) if discover else {}
            routes.update(page.links)
            mark("home", "email", "candidate" if "CONTACT" in routes else "no_contact")
            # A verified contact path outranks an about or programme page.
            # Keep room for a cited directory within the four-page limit.
            priority = ("CONTACT", "ABOUT") if reserve_listing else ("CONTACT", "ABOUT", "MUSIC")
            urls.extend(dict.fromkeys(routes[key] for key in priority
                                      if key in routes and routes[key] != page.url))
        for field, values in page.contacts.items():
            mark("home" if url == first else "child", field, "found" if values else "absent")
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
            if name and discover and len(candidates) <= 8:
                role = "MAILBOX" if field == "email" else "SWITCHBOARD"
                result.setdefault("options", {})[field] = [
                    dict(value=value, url=url, role=role) for value, url in sorted(candidates.items())
                ]
            else:
                result["conflicts"].append(field)
            continue
        value, source = next(iter(candidates.items()))
        if field == "phone":
            result["fields"]["phone_country"] = dict(value="NO", url=source, role="SWITCHBOARD")
        result["fields"][field] = dict(value=value, url=source, role="MAILBOX" if field == "email" else "SWITCHBOARD")
    limit = 8 if name and discover else 1
    result["conflicts"].extend(k for k, v in result["profiles"].items() if len(v) > limit)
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
        self.references = Counter()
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
        if tag == "a" and (key := profile_key(dict(attrs).get("href") or "")):
            self.references[key] += 1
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
    boundary: bool = False
    selected: bool | None = None
    links: set[str] = field(default_factory=set)


class _Directory(enrichment.OfficialPage):
    """Keep only a single closed entry with an exact heading and named business link.

    No page-global JSON-LD, address, phone, text or site-owner links are evidence
    of the listed business. A name match alone is never an identity decision.
    """
    single_entry = True
    _ENTRIES = {"main", "section", "article", "li", "tr", "p"}
    _LABELS = {"h1", "h2", "h3", "h4", "h5", "h6", "strong", "th"}

    def __init__(self, url, name):
        super().__init__(url)
        self.actor = name
        self.entries = []
        self.div_members = []
        self.references = Counter()
        self.attributed = Counter()
        self.matched = 0
        self.title_tag = ""
        self.title_text = ""

    def handle_starttag(self, tag, attrs):
        # An artist listing can be authorized for this performer. Its enclosing
        # site cannot. Keep sponsor/partner and hidden-element filtering active.
        classes = set((dict(attrs).get("class") or "").lower().split())
        member = tag == "div" and bool(classes & {"member", "member-card", "medlem", "medlemskort"})
        if tag == "div":
            self.div_members.append(member)
        if tag in self._ENTRIES or member:
            self.entries.append(_Entry(tag, boundary=member or tag in {"article", "tr"}))
            attrs = [(k, re.sub(r"\bartist\b", "", v, flags=re.I) if k == "class" and v else v)
                     for k, v in attrs]
        if tag in ("footer", "header", "nav") or _person_scope(attrs):
            attrs = [*attrs, ("hidden", "")]
        if tag == "a":
            # Account for the entire list, including neighbours and publisher
            # navigation. A second owner vetoes only this canonical target.
            key = profile_key(dict(attrs).get("href") or "")
            if key:
                self.references[key] += 1
            title = dict(attrs).get("title") or ""
            field = enrichment.SOCIAL_FIELDS.get(urlsplit(key).hostname) if key else None
            if not (_neutral_profile_label(title, field) or same_name(self.actor, title)):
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
        field = enrichment.SOCIAL_FIELDS.get(urlsplit(link).hostname.removeprefix("www."))
        if not self.entries or self.title_tag or RESTRICTED.search(self.anchor_label):
            mark("directory", field, "denied")
            return
        slug = urlsplit(link).path.strip("/").split("/")[-1].lstrip("@")
        if enrichment._UNRELATED.search(slug) or _NOT_GENERAL.search(slug):
            return
        named_anchor = same_name(self.actor, self.anchor_label)
        if not (named_anchor or _neutral_profile_label(self.anchor_label, field) and same_name(self.actor, slug)):
            mark("directory", field, "unproven")
            return
        if named_anchor and all(entry.selected is None for entry in self.entries):
            self.entries[-1].selected = True
        for entry in reversed(self.entries):
            if entry.selected is False or entry.boundary and not entry.selected:
                mark("directory", field, "wrong_owner")
                return
            if entry.selected:
                self.attributed[profile_key(link)] += 1
                if len(entry.links) < 32:
                    entry.links.add(link)
                return

    def handle_endtag(self, tag):
        super().handle_endtag(tag)
        if tag == self.title_tag and self.entries:
            self.title_tag = ""
            entry = self.entries[-1]
            entry.selected = (entry.selected is None and not RESTRICTED.search(self.title_text)
                              and same_name(self.actor, self.title_text))
        if tag == "div" and (not self.div_members or not self.div_members.pop()):
            return
        if self.entries and tag == self.entries[-1].tag:
            entry = self.entries.pop()
            if entry.selected:
                self.matched += 1
                self.social.update(entry.links)

    def close(self):
        super().close()
        disputes = self.references - self.attributed
        self.social = {link for link in self.social if profile_key(link) not in disputes}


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
        mark("directory", "identity", "multiple" if page.matched else "no_entry")
        return {**result, "status": "CONFLICT" if page.matched else "NO_RESULT"}
    mark("directory", "identity", "confirmed")
    _profiles(result, page.social, page.url)
    # Multiple individually attributed links in this one bounded entry
    # can be shown as alternatives. Distinct readings of a page cannot.
    if getattr(page, "single_entry", False):
        result["single_entry"] = True
    else:
        result["conflicts"] = [field for field, links in result["profiles"].items() if len(links) > 1]
    result["status"] = "FOUND" if result["profiles"] else "NO_RESULT"
    return result
