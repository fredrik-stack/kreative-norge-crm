"""Pure source extraction and ranking shared by authorized Editor and Import requests.

Parsing never connects to a host. A discovery result can only reach a client via
the existing private preview/selection endpoints and pinned image transport.
"""
from html.parser import HTMLParser
import json
import re
from urllib.parse import unquote, urljoin, urlsplit

from crm.services.open_graph import ImageCandidate, _candidate_score, _parse_int
from .fetch import SecureImageFetchError, normalize_external_url

LIMIT = 6
# Keep helpfully descriptive ancestor labels, e.g. header > a.brand > picture > img.
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
GENERIC = re.compile(r"\b(?:favicon|emoji|icons?|sprite|pixel|spacer|placeholder|tracking|gravatar|avatar|blank|loader)\b")
UNRELATED = re.compile(r"\b(?:sponsor\w*|partner\w*|samarbeidspartner\w*|støttespiller\w*|annons\w*|advert\w*)\b")
BRAND = re.compile(r"\b(?:logo\w*|\w+logo|logotype|brand|wordmark)\b")
SOCIAL = re.compile(r"\b(?:facebook|twitter|youtube|instagram|tiktok|linkedin|spotify)\b")
UNSUPPORTED = (".svg", ".svgz", ".gif", ".avif", ".ico", ".bmp", ".tif", ".tiff", ".pdf")
BACKGROUND = re.compile(r"""background(?:-image)?\s*:[^;{}]{0,180}?url\(\s*['"]?([^"'()\s]{1,2048})""", re.I)


def _tokens(text):
    return " ".join(re.findall(r"[^\W_]+", unquote(text).casefold()))


def _url(page, src):
    if not src or len(src) > 2048 or src.lstrip().casefold().startswith(("data:", "#")):
        return None
    try:
        return normalize_external_url(urljoin(page, src.strip()))
    except (ValueError, SecureImageFetchError):
        return None


def _srcset(value):
    """Prefer the larger supported member of each responsive source."""
    if "data:" in value.casefold():
        return ""
    options = []
    for piece in value.split(",")[:24]:
        parts = piece.split()
        if not parts or len(parts) > 2 or parts[0].split("?")[0].lower().endswith(UNSUPPORTED):
            continue
        size = 1
        if len(parts) == 2:
            if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,3})?[wx]", parts[1]):
                continue
            size = float(parts[1][:-1])
        options.append((size, parts[0]))
    return max(options, default=(0, ""))[1]


class WebsiteImages(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.images = []
        self.parents = []
        self.structured = False
        self.has_svg = False

    def add(self, src, source, attrs, hint):
        url = _url(self.page, src)
        if not url or len(self.images) >= 1024:
            return
        path = urlsplit(url).path.casefold()
        if path.endswith(UNSUPPORTED):
            if path.endswith((".svg", ".svgz")):
                self.has_svg = True
            return
        self.images.append(ImageCandidate(
            url=url, source=source, width=_parse_int(attrs.get("width")), height=_parse_int(attrs.get("height")),
            alt=(attrs.get("alt") or attrs.get("aria-label") or "")[:256], css_hint=hint,
        ))

    def handle_starttag(self, tag, attrs):
        a = {key: value for key, value in attrs if value}
        local = " ".join((tag, a.get("class", "")[:128], a.get("id", "")[:128], a.get("itemprop", "")[:64]))
        if tag not in VOID:
            self.parents.append((tag, local))
            self.parents = self.parents[-32:]
        hint = " ".join([item[1] for item in self.parents[-8:]] + [local])
        if tag == "script":
            self.structured = a.get("type", "").lower() == "application/ld+json"
        if tag == "svg":
            self.has_svg = True
        if tag == "meta":
            prop = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if prop in ("og:image", "og:image:secure_url", "og:image:url", "twitter:image", "twitter:image:src", "image", "logo"):
                self.add(a.get("content"), prop.split(":url")[0].replace(":secure_url", "").replace(":src", ""), a, prop)
        if tag == "link" and a.get("rel", "").lower() == "image_src":
            self.add(a.get("href"), "image", a, hint)
        if tag == "img" or tag == "source" and any(parent == "picture" for parent, _ in self.parents):
            for key in ("data-srcset", "srcset"):
                selected = _srcset(a.get(key, ""))
                if selected:
                    self.add(selected, "img", a, hint)
            for key in ("data-src", "data-lazy-src", "data-original", "data-lazy", "data-image", "src"):
                if key in a:
                    self.add(a[key], "img", a, hint)
        if re.search(r"logo|brand|header|hero|cover|masthead", hint, re.I):
            for match in BACKGROUND.finditer(a.get("style", "")[:4096]):
                self.add(match[1], "background", a, hint)
            for key in ("data-bg", "data-background-image"):
                if key in a:
                    self.add(a[key], "background", a, hint)

    def handle_endtag(self, tag):
        if tag == "script":
            self.structured = False
        for index in range(len(self.parents) - 1, -1, -1):
            if self.parents[index][0] == tag:
                del self.parents[index:]
                break

    def handle_data(self, data):
        if not self.structured or len(data) > 128_000:
            return
        try:
            value = json.loads(data)
        except (ValueError, RecursionError):
            return
        items = value if isinstance(value, list) else [value]
        for item in items[:100]:
            if isinstance(item, dict):
                graph = item.get("@graph")
                nodes = [item] + (graph[:100] if isinstance(graph, list) else [])
                for node in nodes:
                    if not isinstance(node, dict):
                        continue
                    logo = node.get("logo")
                    if isinstance(logo, dict):
                        logo = logo.get("url") or logo.get("contentUrl")
                    if isinstance(logo, str):
                        self.add(logo, "logo", {}, "structured logo")


def classify(image):
    path = urlsplit(image.url).path
    hints = _tokens(" ".join([path, image.alt or "", image.css_hint or ""]))
    logo = bool(BRAND.search(hints))
    if (path.casefold().endswith(UNSUPPORTED) or GENERIC.search(hints) or UNRELATED.search(hints)
            or (logo and SOCIAL.search(hints))):
        return None
    if image.width and image.height:
        short, long = sorted((image.width, image.height))
        if short < 20 or long < 96 or (not logo and (short < 100 or long > short * 3)):
            return None
    return "logo" if logo else "photo"


CAMPAIGN = re.compile(
    r"\b(?:kampanje\w*|campaign\w*|\w*plakat\w*|poster(?:s)?|flyer(?:s)?|line ?up)\b"
)


def image_key(url):
    """Responsive variants share context. Query parameters may identify different files."""
    parts = urlsplit(url)
    return parts._replace(path=re.sub(r"-\d+x\d+(?=\.[a-z]+$)", "", parts.path, flags=re.I), fragment="")


def campaign_hint(url, label, context=""):
    return bool(CAMPAIGN.search(_tokens(" ".join([urlsplit(url).path, label or "", context or ""]))))


def import_kind(image):
    """An explicit campaign hint disqualifies a recommendation, not a manual preview."""
    if image.campaign_hint or campaign_hint(image.url, image.alt, image.css_hint):
        return None
    return classify(image)


def best_pair_first(ranked, kind):
    """Limit only after finding both types. Preserve the ranking within each."""
    groups = {"logo": [], "photo": []}
    others = []
    for item in ranked:
        category = kind(item)
        if category:
            if groups[category]:
                others.append(item)
            else:
                groups[category].append(item)
    return groups["logo"] + groups["photo"] + others


def suitability(text, width, height):
    """Tie-breaker on source hints. Dimensions are not a measure of focus."""
    hints = _tokens(text)
    score = -4 if re.search(r"\b(?:19\d{2}|20\d{2}|poster|flyer|plakat\w*|kampanje\w*|campaign|lineup|line up|tickets?)\b", hints) else 0
    if re.search(r"\b(?:blur\w*|lowres|low res|thumb\w*)\b", hints):
        score -= 2
    if width and height and (min(width, height) < 180 or max(width, height) > min(width, height)*3):
        score -= 1
    return score


def website_candidates(page, body, name="", *, import_review=False):
    parser = WebsiteImages(page)
    try:
        parser.feed(body.decode("utf-8", errors="replace"))
        parser.close()
    except (ValueError, AssertionError):
        # HTMLParser rejects malformed declarations on some Python versions.
        return [], False
    domain = urlsplit(page).hostname
    org = _tokens(name)
    def rank(image):
        hints = _tokens(" ".join([image.alt or "", image.css_hint or "", urlsplit(image.url).path]))
        score = _candidate_score(image)
        if classify(image) == "logo":
            # The HTML display height is rarely indicative of source resolution for a wordmark.
            score = 200 if image.source == "logo" else 100
            if "header" in hints or "masthead" in hints:
                score += 80
            if "footer" in hints:
                score -= 60
        elif "banner" in hints:
            score -= 60
        if org and org in hints:
            score += 90
        if domain == urlsplit(image.url).hostname:
            score += 20
        if import_review:
            score += 50 * suitability(hints, image.width, image.height)
        return score

    seen = set()
    ranked = []
    uncertain = []
    campaigns = {image_key(i.url) for i in parser.images
                 if campaign_hint(i.url, i.alt, i.css_hint)} if import_review else set()
    for image in sorted(parser.images, key=rank, reverse=True):
        path = image_key(image.url)
        if path in seen or not classify(image):
            continue
        seen.add(path)
        if path in campaigns:
            image.campaign_hint = True
            uncertain.append(image)
        else:
            ranked.append(image)
    return (best_pair_first(ranked, classify) + uncertain)[:LIMIT], parser.has_svg
