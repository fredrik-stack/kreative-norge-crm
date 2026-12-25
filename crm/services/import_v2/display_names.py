"""Editable presentation of source names. Never runs on CRM or register records."""
import re
from unicodedata import normalize

_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_ABBREVIATIONS = frozenset({
    "AS", "ASA", "SA", "BA", "DA", "ANS", "ENK", "NUF", "IKS", "KS", "KF", "HF", "SF",
    "AB", "OY", "LLC", "UK", "USA", "DJ", "NRK", "NTNU", "USN", "NMBU", "KFUM", "LO",
    "UKM", "NKA", "TONO", "IFPI", "UD", "UB", "EP", "II", "III", "IV", "VI", "VII",
})
_FIELDS = {
    "actor": ("name",),
    "person": ("full_name",),
    "place": ("original_place_value", "municipality", "region", "locality"),
}


def proposal(value, *, kind="actor"):
    # Preserve intentional mixed case such as 'dama Di' and 'iTromsø'.
    clean = normalize("NFC", value)
    if not (clean.isupper() or clean.islower()):
        return value

    def word(match):
        token = match.group()
        if (kind == "actor" and match.start() > 0 and match.end() == len(clean)
                and token.upper() in {"AS", "ASA", "ANS", "ENK", "NUF", "IKS", "KF", "SA", "DA"}):
            return token.upper()
        if kind != "place" and token.isupper() and (token in _ABBREVIATIONS or len(token) <= 2):
            return token
        return token.capitalize()

    return _WORD.sub(word, clean)


def suggest(candidate):
    for field in _FIELDS.get(candidate["type"], ()):
        value = candidate["fields"].get(field)
        if not value:
            continue
        suggested = proposal(value, kind=candidate["type"])
        if value != suggested:
            candidate.setdefault("original_fields", {})[field] = value
            candidate["fields"][field] = suggested
