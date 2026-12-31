"""Ephemeral C3 evidence for one actor and one follow-up.

Only local, independent checks feed this module. Never accept evidence from
a browser, model response, Brave, or a previous invocation of the worker.
"""
from dataclasses import dataclass
from hashlib import sha256
import re

from . import enrichment, research_discovery, research_package, research_registry, site_search

ARMS = ("baseline", "context", "registry")
_ADDRESS = re.compile(r"\b(?:street|gate|vei|veg|gateadresse|postboks|ansatt|person|kontakt|telefon|"
                      r"privat|epost|mobil|innehaver|direktør|enk|enkeltpersonforetak|eier|daglig leder|"
                      r"ignore\w*|ignorer\w*|instructions?|instruks\w*|system\w*|developer|assistant|"
                      r"prompt|bruker|please|søk|search|følg|follow|visit|send|åpne|open|execute|"
                      r"print|return|repeat|forget|disregard|http\w*|www)\b|(?:\d\D*){5}", re.I)
_LABEL = re.compile(r"[\wÆØÅæøå][\w &’'–-]*")
_SHARED = {"wordpress.com", "wixsite.com", "wix.com", "facebook.com", "blogspot.com", "sites.google.com",
           "webflow.com", "google.com", "notion.site", "linktr.ee", "squarespace.com"}


def public_label(value):
    return (type(value) is str and not _ADDRESS.search(value)
            and not re.search(r"(?:\d[ .-]*){5}|\.\w{2,}|enkeltmannsforetak",value,re.I))


def _label(value, private, size):
    return (isinstance(value, str) and len(value) <= size and value == value.strip()
            and _LABEL.fullmatch(value) and "_" not in value and not _ADDRESS.search(value)
            and not site_search.private_overlap(private, value))


def _site(case, site, private):
    address = site.get("discovered")
    origin = site.get("fields", {}).get("website", {})
    if (not address or site.get("status") not in ("FOUND", "PARTIAL")
            or address not in site.get("verified_pages", ()) or origin.get("role") != "OFFICIAL"
            or origin.get("url") != address or origin.get("value") != address):
        return "", ""
    try:
        host = research_package._official(address, private)
    except (AttributeError, TypeError, ValueError):
        return "", ""
    key = research_discovery._SITE_HOST.fullmatch(host)
    if (not key or host in _SHARED or host in enrichment.SOCIAL_HOSTS
            or research_package._path(address) not in ((), ("no",))
            or not research_discovery._business_label(case["name"], key[1])
            or not _label(key[1], private, 63)):
        return "", ""
    alias = site.get("verified_alias", {})
    value = alias.get("value")
    # An independently confirmed marketing name may differ from the host.
    # Require a business-like label in addition to the explicit relationship.
    if not (_label(value, private, 80) and alias.get("url") in site["verified_pages"]
            and enrichment.website_host(alias["url"]) == host and not enrichment.same_name(case["name"], value)
            and re.search(r"(rock|jazz|teater|festival|kultur|musikk|scene|museum|kunst|galleri|"
                          r"konsert|orkester|forening|klubb|dans|studio|kino)",value,re.I)):
        value = ""
    return host, value


@dataclass(frozen=True)
class Unit:
    kind: str
    relation: str
    name: str
    number: str

    def as_data(self):
        if ((self.kind, self.relation) not in {("enhet","own"), ("underenhet","branch"), ("enhet","operator")}
                or not research_registry._number(self.number) or not _label(self.name, (), 110)):
            raise ValueError("invalid_unit")
        return dict(kind=self.kind, relation=self.relation, number=self.number, name=self.name)


def _unit(case, registry, private):
    from .research_clearance import approved_name
    basis = case["clearance"]
    kind = basis["kind"]
    operator = kind == "operator"
    item = registry.get("operator" if operator else "selected")
    if (not item or registry.get("conflict") or registry.get("outcomes") != ["OK","OK"]
            or item["kind"] != ("enhet" if operator else kind)
            or not _label(item["name"], private, 110)
            or not approved_name(basis, item["name"])
            or not (enrichment.same_name(item["name"], case["name"]) or re.search(
                r"\b(?:AS|ASA|SA|KF|IKS|NUF|KOMMUNE|AVD|AVDELING)\b|"
                r"stiftelse|kultur|museum|musikk|forening|festival|galleri|teater|scene|orkester|klubb",
                item["name"], re.I))
            or sha256(item["number"].encode()).hexdigest() != basis["unit_digest"]
            or (kind == "underenhet" and sha256(item["parent_number"].encode()).hexdigest() != basis["parent_digest"])):
        return None, ""
    # Never borrow the operator's address or name as a branch or brand.
    research_registry.validate_unit(item, private)
    municipality = item["municipality"]
    if (operator or case["place"] or not _label(municipality,private,64)
            or any(c.isdigit() for c in municipality)):
        municipality = ""
    relation = {"enhet":"own","underenhet":"branch","operator":"operator"}[kind]
    return Unit(item["kind"],relation,item["name"],item["number"]), municipality


def _binding(case, index):
    return (case["scope"],case["ordinal"],case["slot"],case["name"],case["place"],
            case["arm"],tuple(sorted(case["clearance"].items())),index)


@dataclass(frozen=True)
class Followup:
    binding: tuple
    strategy: str
    domain: str
    alias: str
    municipality: str
    unit: Unit | None

    def data(self, case, index, strategy):
        if (index not in (1,2) or _binding(case,index) != self.binding or self.strategy != strategy
                or case["arm"] not in ARMS):
            raise PermissionError()
        if self.domain and (not research_discovery._SITE_HOST.fullmatch(self.domain) or self.domain in _SHARED):
            raise ValueError("invalid_domain")
        if self.alias and not _label(self.alias, (), 80) or self.municipality and not _label(self.municipality, (), 64):
            raise ValueError("invalid_label")
        result = {key:value for key,value in (("domain", self.domain), ("alias", self.alias)) if value}
        if self.unit and case["arm"] == "registry":
            result["unit"] = self.unit.as_data()
            if self.municipality:
                result["municipality"] = self.municipality
        return {} if case["arm"] == "baseline" else result

    def available(self):
        return [k for k in ("domain","alias","municipality","unit") if getattr(self,k)]


def verified(case, index, strategy, site, registry, private):
    domain, alias = _site(case, site, private)
    unit, municipality = _unit(case, registry, private)
    if strategy in ("activity", "channels", "control"):
        # These target first-party pages, never the parent/operator.
        unit, municipality = None, ""
    return Followup(_binding(case,index), strategy,domain,alias,municipality,unit)
