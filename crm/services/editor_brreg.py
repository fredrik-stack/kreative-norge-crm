"""Editor-initiated lookup. Only a name or number ever leaves the server."""
import json
import re
from urllib.parse import urlencode

from crm.services.images.fetch import SecureImageFetchError, fetch_external_resource
from crm.services.import_v2.enrichment import BRREG_ROOT, official_root, registry_profile, registry_website
from crm.services.import_v2.matching import organization_number


COMPANY_FORMS = frozenset({
    "AS", "ASA", "SA", "ANS", "DA", "NUF", "STI", "FLI", "IKS", "KF", "FKF", "SF", "STAT", "KOMM", "FYLK",
})
SUBUNIT_FORMS = frozenset({"BEDR", "AAFY"})


def business_name(name):
    # Standalone Editor does not have Import's confirmed mapping/selection.
    # Require an explicit business designation before searching by name.
    return bool(re.search(
        r"[\s/](?:AS|ASA|SA|ANS|DA|NUF|STI|FLI|IKS|KF|FKF|SF)$|\b(?:ENK|enkeltpersonforetak|stiftelse(?:n)?|forening(?:en)?)\b"
        r"|(?:festival|museum|klubb|foretak|kulturhus|orkester|forening|kommune|kulturskole|teater|selskap)(?:et|en)?\b",
        name, re.I))


class RegistryError(Exception):
    def __init__(self, code, detail, status=400):
        super().__init__(detail)
        self.code = code
        self.status = status


def _read(url, *, exact):
    try:
        result = fetch_external_resource(
            url, expected="brreg_json", max_bytes=64 * 1024 if exact else 256 * 1024, max_redirects=0,
        )
    except SecureImageFetchError as exc:
        if exact and exc.http_status == 404:
            return None
        raise
    data = json.loads(result.body)
    if not isinstance(data, dict):
        raise ValueError
    return data


def _candidate(item, collection, expected_number, *, preserve_path=False, verified_parent=False):
    if not isinstance(item, dict):
        raise ValueError
    number = item.get("organisasjonsnummer")
    if (not isinstance(number, str) or number == "000000000" or organization_number(number) != number
            or (expected_number and number != expected_number)):
        raise ValueError
    if item.get("slettedato") or item.get("nedleggelsesdato"):
        if expected_number:
            raise RegistryError("deleted", "Enheten er slettet eller nedlagt i Enhetsregisteret.", 410)
        return None
    name = item.get("navn")
    if not isinstance(name, str) or not name.strip() or len(name) > 255:
        raise ValueError
    unit = collection == "enheter"
    candidate = {"name": name.strip(), "org_number": number, "unit_type": "enhet" if unit else "underenhet"}
    form = item.get("organisasjonsform")
    code = form.get("kode") if type(form) is dict else None
    if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2,6}", code):
        code = ""
    flags = (("konkurs", "BANKRUPT"), ("underAvvikling", "CLOSING"),
             ("underTvangsavviklingEllerTvangsopplosning", "CLOSING"))
    status = next((label for field, label in flags if item.get(field)), "REGISTERED")
    allowed = code in COMPANY_FORMS if unit else verified_parent and code in SUBUNIT_FORMS
    if not allowed or status != "REGISTERED":
        # Neither a name match nor a homepage resolves a subunit's parent.
        return dict(candidate, legal_form=code, status=status)
    address = item.get("forretningsadresse" if unit else "beliggenhetsadresse")
    municipality = address.get("kommune") if isinstance(address, dict) else None
    if isinstance(municipality, str) and municipality.strip() and len(municipality) <= 255:
        candidate["municipalities"] = municipality.strip()
    if profiles := registry_profile(item.get("hjemmeside")):
        candidate.update(profiles)
        return candidate
    site = (registry_website if preserve_path else official_root)(item.get("hjemmeside"))
    if site and len(site) <= 200:
        candidate["website_url"] = site
    return candidate


def lookup(data, *, before_request=None, preserve_path=False):
    if not isinstance(data, dict) or set(data) not in ({"org_number"}, {"name"}):
        raise RegistryError("invalid_request", "Oppgi enten organisasjonsnummer eller aktørnavn.")
    number = None
    if "org_number" in data:
        raw = data["org_number"]
        number = organization_number(raw) if isinstance(raw, str) and len(raw) <= 32 else None
        if not number or number == "000000000":
            raise RegistryError("invalid_number", "Kontroller organisasjonsnummeret. Det skal ha ni sifre og gyldig kontrollsiffer.")
    else:
        name = data["name"]
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 180:
            raise RegistryError("invalid_name", "Fyll ut aktørnavn på inntil 180 tegn eller oppgi organisasjonsnummer.")
        if (not re.fullmatch(r"[\w &+.,()'’/–-]+", name.strip())
                or re.search(r"(?:\d[ .()-]*){5}|(?:www|https?)\.|\b\w+\.(?:no|com|org)\b", name, re.I)
                or before_request is None and not business_name(name)):
            raise RegistryError("invalid_name", "Oppgi et tydelig foretaksnavn eller organisasjonsnummer.")
        query = urlencode({"navn": name.strip(), "size": 5})
    candidates = []
    try:
        for collection in ("enheter", "underenheter"):
            if before_request:
                before_request()
            root = f"{BRREG_ROOT}/{collection}"
            if number:
                item = _read(f"{root}/{number}", exact=True)
                if item is not None:
                    return [_candidate(item, collection, number, preserve_path=preserve_path)]
                continue
            payload = _read(f"{root}?{query}", exact=False)
            page = payload.get("page")
            if isinstance(page, dict) and page.get("totalElements") == 0:
                continue
            hits = payload["_embedded"][collection]
            if not isinstance(hits, list):
                raise ValueError
            for item in hits[:5]:
                row = _candidate(item, collection, None, preserve_path=preserve_path)
                if row:
                    candidates.append(row)
    except SecureImageFetchError as exc:
        if exc.http_status == 429 and before_request is not None:
            raise RegistryError("rate_limited", "BRREG har begrenset antall oppslag.", 429) from exc
        raise RegistryError("unavailable", "Kunne ikke hente opplysninger fra BRREG. Prøv igjen senere.", 502) from exc
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise RegistryError("unavailable", "Kunne ikke hente opplysninger fra BRREG. Prøv igjen senere.", 502) from exc
    return candidates
