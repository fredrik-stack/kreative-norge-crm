"""New business-link hints. A valid URL never establishes an actor or account owner."""
import json
import re
from urllib.parse import parse_qsl, unquote, urlsplit, urlunsplit

from .matching import name_variants, normalized_name, website_host

SOCIAL_FIELDS = {name+".com": name+"_url" for name in ("facebook", "instagram", "youtube", "linkedin", "tiktok")}
_TRACKING = {"utm", "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term",
             "fbclid", "igsh", "igshid", "ref", "ref_src"}
_RESERVED = {
    "share", "shares", "sharer", "intent", "login", "watch", "dialog", "reel", "reels",
    "p", "posts", "stories", "shorts", "playlist", "accounts", "events", "groups", "people",
    "pages", "marketplace", "help", "about", "explore", "direct", "videos", "photos", "live",
    "plugins", "event", "video", "photo", "search", "group", "me", "post", "hashtag",
    "permalink", "friends", "gaming", "feed", "story", "business", "sharelink", "settings",
}
_PATTERNS = {
    "linkedin.com": r"company/[a-zA-Z0-9_-]+",
    "youtube.com": r"(?:channel/|@|c/|user/)[\w.-]+",
    "tiktok.com": r"@[a-zA-Z0-9_.-]+",
    "facebook.com": r"[\w.-]+",
    "instagram.com": r"[a-zA-Z0-9_.]+",
}
_FB_ID = r"[1-9][0-9]{4,19}"


def profile_url(value):
    """Keep identity and case. Discard unknown query variants rather than changing the record."""
    if (not isinstance(value, str) or len(value) > 512 or not value.startswith("https://")
            or re.search(r"[\\\s#\x00-\x1f]", value)):
        return ""
    try:
        parts = urlsplit(value)
        query = parse_qsl(parts.query, keep_blank_values=True, strict_parsing=True, max_num_fields=8)
        path = unquote(parts.path, errors="strict")
    except ValueError:
        return ""
    netloc = parts.netloc.lower()
    if netloc in ("m.facebook.com", "nb-no.facebook.com", "no-no.facebook.com"):
        netloc = "www.facebook.com"
    host = netloc.removeprefix("www.")
    if host not in SOCIAL_FIELDS or re.search("%2f", parts.path, re.I) or set(path.split("/")) & {".", ".."}:
        return ""
    slug = path[1:].removesuffix("/")
    if (not slug or slug.casefold() in _RESERVED or slug.casefold().endswith(".php") and slug != "profile.php"
            or re.search(r"fan[-_. ]?(?:page|site|club|side|klubb)", slug, re.I)):
        return ""
    keep = [(key, v) for key, v in query if key not in _TRACKING]
    if host == "facebook.com" and slug == "profile.php":
        if len(keep) != 1 or keep[0][0] != "id" or not re.fullmatch(_FB_ID, keep[0][1]):
            return ""
    elif keep:
        return ""
    elif not (re.fullmatch(_PATTERNS[host], slug)
              or host == "facebook.com" and re.fullmatch(r"pages/[\w.-]+/" + _FB_ID, slug)):
        return ""
    url = urlunsplit(("https", netloc, path, "id=" + keep[0][1] if keep else "", ""))
    return url if len(url) <= 200 else ""


def profile_key(value):
    url = profile_url(value).removesuffix("/").replace("https://www.", "https://", 1)
    return re.sub(r"^https://facebook[.]com/(?:profile[.]php/?[?]id=|pages/[\w.-]+/)", "https://facebook.com/", url)


def same_name(expected, actual):
    return bool(expected and isinstance(actual, str) and (
        normalized_name(expected) == normalized_name(actual)
        or name_variants("actor", expected) & name_variants("actor", actual)
    ))


def organization_links(text, name, website):
    """Read bounded top-level Organization objects, never Person, author or sponsor subtrees."""
    try:
        obj = json.loads(text)
    except (ValueError, RecursionError):
        return
    items = obj.get("@graph", [obj]) if isinstance(obj, dict) else obj
    if not isinstance(items, list):
        return
    for item in items[:64]:
        if not isinstance(item, dict) or item.get("@type") not in ("Organization", "MusicGroup", "PerformingGroup"):
            continue
        url = item.get("url")
        if (not same_name(name, item.get("name")) or not isinstance(url, str) or not url.startswith("https://")
                or re.search(r"[\\\s?#@%]", url) or website_host(url) != website_host(website)
                or urlsplit(url).path.rstrip("/") != urlsplit(website).path.rstrip("/")):
            continue
        values = item.get("sameAs", [])
        if isinstance(values, str):
            values = [values]
        if isinstance(values, list):
            for value in values[:20]:
                if candidate := profile_url(value):
                    yield candidate
