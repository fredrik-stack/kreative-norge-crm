"""Resolve two registry collections for a cleared business, never its contacts."""
import re
from urllib.parse import urlencode

from crm.services import editor_brreg
from crm.services.images.fetch import SecureImageFetchError
from .research_trace import mark
from . import enrichment, matching, site_search

# Limit the returned record to public business identity and the municipality.
# Do not emit a register result as a phone, an email or a person proposal.
_MAX_HITS = 5
_UNIT = re.compile(r"\s+(?:avd\.?|avdeling|afdeling)\s+", re.I)
_LABEL = re.compile(r"[\w &+.,()'’/–-]{1,180}")
_KINDS = {"enhet": "enheter", "underenhet": "underenheter"}


def _number(number):
    return (isinstance(number, str) and re.fullmatch(r"[89][0-9]{8}", number)
            and matching.organization_number(number) == number)


def _label(text, private):
    return (isinstance(text, str) and _LABEL.fullmatch(text) and text.strip() == text and text
            and not re.search(r"\d{5}|(?:https?|www)[.:/]", text, re.I)
            and not site_search.private_overlap(private, text))


def validate_unit(row, private):
    if (type(row) is not dict or set(row) != {"name", "number", "kind", "url", "municipality",
                                             "parent_number", "parent_name"}
            or not _number(row["number"]) or not isinstance(row["kind"], str) or row["kind"] not in _KINDS
            or row["url"] != f'{enrichment.BRREG_ROOT}/{_KINDS[row["kind"]]}/{row["number"]}'
            or not _label(row["name"], private)
            or row["municipality"] != "" and not _label(row["municipality"], private)
            or row["parent_name"] != "" and not _label(row["parent_name"], private)
            or row["kind"] == "enhet" and (row["parent_number"] != "" or row["parent_name"] != "")
            or row["kind"] == "underenhet" and (
                not _number(row["parent_number"]) or row["parent_number"] == row["number"])):
        raise ValueError("invalid_registry_identity")


def _match(public_name, item, collection, private, *, verified_parent=False):
    if not isinstance(item, dict) or not isinstance(item.get("organisasjonsform"), dict):
        return None
    if (item["organisasjonsform"].get("kode") not in {
                "AS", "ASA", "SA", "ANS", "DA", "NUF", "STI", "FLI", "IKS", "KF", "FKF", "SF", "STAT",
                "KOMM", "FYLK", "BEDR", "AAFY"}
            or item.get("konkurs") or item.get("underAvvikling") or item.get("underTvangsavviklingEllerTvangsopplosning")):
        return None
    name = item.get("navn")
    if not _label(name, private):
        return None
    sub = collection == "underenheter"
    if not enrichment.same_name(public_name, name):
        # Only an explicit department separates a legal owner from a brand.
        # A shared first word, an address or a venue alone cannot do this.
        parts = _UNIT.split(name)
        if (not sub or len(parts) != 2 or not enrichment.same_name(public_name, parts[-1])
                or not re.search(r"\b(?:AS|ASA|SA|STIFTELSE\w*|KOMMUNE|FORENING\w*)\b|stiftelsen\b", parts[0], re.I)):
            return None
    # Do not pass a credentialled or otherwise malformed registry URL to the
    # normalizing parser, which discards query parameters for ordinary display.
    home = item.get("hjemmeside")
    if isinstance(home, str) and not enrichment.registry_profile(home):
        if re.search(r"[#?%\\@\s]|[\x00-\x1f]", home):
            item = {**item, "hjemmeside": ""}
        elif home.startswith("http://"):
            item = {**item, "hjemmeside": "https://" + home[7:]}
    row = editor_brreg._candidate(item, collection, None, preserve_path=True, verified_parent=verified_parent)
    if not row:
        return None
    municipality = ""
    address = item.get("beliggenhetsadresse" if sub else "forretningsadresse")
    if isinstance(address, dict) and address.get("landkode") == "NO" and _label(row.get("municipalities"), private):
        municipality = row["municipalities"].title()
    number = row["org_number"]
    unit = dict(name=name, number=number, kind=row["unit_type"], municipality=municipality,
                url=f"{enrichment.BRREG_ROOT}/{collection}/{number}",
                parent_number=item.get("overordnetEnhet", "") if sub else "", parent_name="")
    validate_unit(unit, private)
    return unit, row


def lookup(name, place, private, authorize, *, clearance=None):
    """No DB writes or provider retries. The grant owner bounds the two calls."""
    # BRREG's default can match a common word anywhere, exhausting the bounded
    # page before local identity checks. Narrow the two original requests.
    params = {"navn": name, "size": _MAX_HITS}
    if len(name.split()) > 1:
        params["navnMetodeForSoek"] = "FORTLOEPENDE"
    query = urlencode(params)
    from .research_clearance import approved_name, matches
    rows = {}
    outcomes = []
    for collection in _KINDS.values():
        source = "unit" if collection == "underenheter" else "main"
        if not authorize():
            raise PermissionError()
        try:
            payload = editor_brreg._read(f"{enrichment.BRREG_ROOT}/{collection}?{query}", exact=False)
            count = payload["page"]["totalElements"]
            if type(count) is not int or count < 0:
                raise ValueError()
            hits = payload["_embedded"][collection] if count else []
            if not isinstance(hits, list) or len(hits) != min(count, _MAX_HITS):
                raise ValueError()
            mark(source, "org_number", "empty" if not count else "truncated" if count > len(hits) else "found")
            for item in hits:
                sub = collection == "underenheter"
                # The operator attests to the relationship, not to a field value.
                # Reacquire the actual identity and verify legal form independently.
                if clearance:
                    if not isinstance(item, dict):
                        raise ValueError()
                    number = item.get("organisasjonsnummer")
                    if not matches(clearance["unit_digest"], number):
                        mark(source, "org_number", "unmatched")
                        continue
                    if (sub != (clearance["kind"] == "underenhet")
                            or not approved_name(clearance, item.get("navn"))):
                        mark(source, "identity", "conflict")
                        return dict(conflict=True, units=[], confirmed=False)
                    form = item["organisasjonsform"]["kode"]
                    if sub:
                        parent = item.get("overordnetEnhet")
                        if form not in ("BEDR", "AAFY") or not matches(clearance["parent_digest"], parent):
                            mark(source, "identity", "conflict")
                            return dict(conflict=True, units=[], confirmed=False)
                        if not authorize():
                            raise PermissionError()
                        owner = editor_brreg._read(f"{enrichment.BRREG_ROOT}/enheter/{parent}", exact=True)
                        if (not isinstance(owner, dict) or owner.get("organisasjonsnummer") != parent
                                or not isinstance(owner.get("organisasjonsform"), dict)
                                or owner["organisasjonsform"].get("kode") != clearance["form"]
                                or not _match(owner.get("navn"), owner, "enheter", private)):
                            mark(source, "identity", "conflict")
                            return dict(conflict=True, units=[], confirmed=False)
                    elif form != clearance["form"]:
                        mark(source, "identity", "conflict")
                        return dict(conflict=True, units=[], confirmed=False)
                target = name
                if clearance and clearance["kind"] == "operator":
                    target = item["navn"]
                elif clearance and not sub:
                    # A pin alone must not make a changed legal name an identity proof.
                    registered = item.get("navn", "")
                    if (isinstance(registered, str) and registered.upper().endswith(" " + form)
                            and enrichment.same_name(name, registered.rsplit(" ", 1)[0])):
                        target = registered
                    elif (form == "STI" and clearance["kind"] == "enhet"
                          and registered.casefold() in {"stiftinga " + name.casefold(),
                                                       "stiftelsen " + name.casefold()}):
                        # Only after the exact legal name, number and form
                        # matched the clearance. Do not normalize brands globally.
                        target = registered
                match = _match(target, item, collection, private,
                               verified_parent=bool(sub and clearance))
                if clearance and not match:
                    mark(source, "identity", "conflict")
                    return dict(conflict=True, units=[], confirmed=False)
                if match:
                    unit, original = match
                    rows[unit["number"]] = unit, original
            outcomes.append("TRUNCATED" if count > len(hits) else "OK")
        except SecureImageFetchError as error:
            mark(source, "org_number", "failed")
            outcomes.append("FAILED")
            if error.http_status == 429:
                break
        except (ValueError, OSError, RecursionError, KeyError, TypeError):
            mark(source, "org_number", "failed")
            outcomes.append("FAILED")
    if not authorize():
        raise PermissionError()
    if clearance and ("FAILED" in outcomes or len(outcomes) != 2):
        return dict(conflict=True, units=[], confirmed=False, outcomes=outcomes)
    units = [unit for unit, _ in rows.values()]
    for unit in units:
        if unit["parent_number"] in rows and rows[unit["parent_number"]][0]["kind"] == "enhet":
            unit["parent_name"] = rows[unit["parent_number"]][0]["name"]
    result = dict(units=units, confirmed=False, outcomes=outcomes)
    if not units:
        mark("register", "org_number", "none")
        return result
    if clearance and clearance["kind"] == "operator":
        mark("register", "identity", "parent")
        # No inheritance from a brand's operator, including location and channels.
        return dict(units=[], confirmed=False, outcomes=outcomes,
                    **({"operator": units[0]} if len(units) == 1 and outcomes == ["OK", "OK"] else {}))
    options = units
    if place:
        regional = [u for u in units if enrichment.same_name(u["municipality"], place)]
        if regional:
            options = regional
        elif any(u["municipality"] for u in units):
            mark("register", "place", "conflict")
            return dict(result, conflict=True)
    owners = {u["parent_number"] or u["number"] for u in options}
    if len(owners) > 1:
        mark("register", "identity", "ambiguous")
        return dict(result, conflict=True)
    # Partial and truncated searches are useful context, never unique proof.
    if outcomes != ["OK", "OK"]:
        return result
    unit = next((u for u in options if u["kind"] == "enhet"), None)
    if len(options) == 1:
        unit = options[0]
    if not unit:
        mark("register", "identity", "multiple")
        return result
    mark("register", "identity", "branch" if unit["kind"] == "underenhet" else "owner")
    mark("register", "place", "found" if unit["municipality"] else "absent")
    row = rows[unit["number"]][1]
    result.update(selected=unit, website=row.get("website_url", ""))
    if unit["kind"] == "enhet":
        result.update(confirmed=True, value=unit["number"], url=unit["url"],
                      profiles={key:row[key] for key in enrichment.SOCIAL_FIELDS.values() if key in row})
    return result
