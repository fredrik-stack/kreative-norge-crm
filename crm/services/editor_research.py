"""Short-lived, operator-verified Editor identities. No inference from profile fields.

The operator must verify the target, its legal form and any controlling unit
against BRREG before authorising a public name, place and website. A grant
cannot be supplied by the client, inherited from Import or used for a draft.
"""
import hashlib
import json
import re
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from .editor_brreg import COMPANY_FORMS, SUBUNIT_FORMS
from .import_v2.matching import organization_number


def _number(value):
    return (isinstance(value, str) and re.fullmatch("[89][0-9]{8}", value)
            and organization_number(value) == value)


def _verified(grant, tenant_id, entity):
    if not isinstance(grant, dict) or set(grant) != {
        "tenant", "actor", "name", "number", "form", "parent", "place", "website", "issued", "expires"
    }:
        return False
    if (type(grant["tenant"]) is not int or grant["tenant"] != int(tenant_id)
            or type(grant["actor"]) is not int or grant["actor"] != entity.pk
            or not _number(grant["number"]) or grant["number"] != entity.org_number
            or grant["name"] != entity.name or not entity.name.strip()
            or grant["website"] != (entity.website_url or "")):
        return False
    if grant["website"]:
        site = urlsplit(grant["website"])
        if (site.scheme != "https" or not site.hostname or site.username is not None
                or site.port is not None or site.query or site.fragment):
            return False
    for field in ("name", "place"):
        if (not isinstance(grant[field], str) or not re.fullmatch(r"[\w &+.,()'’/–-]{0,180}", grant[field])
                or re.search(r"\bENK\b|enkeltpersonforetak|(?:\d[ .()-]*){5}", grant[field], re.I)):
            return False
    parent = grant["parent"]
    if grant["form"] in SUBUNIT_FORMS:
        if not (isinstance(parent, dict) and set(parent) == {"number", "form"}
                and _number(parent["number"]) and grant["number"] != parent["number"]
                and parent["form"] in COMPANY_FORMS):
            return False
    elif grant["form"] not in COMPANY_FORMS or parent is not None:
        return False
    start, end = (datetime.fromisoformat(grant[key]) for key in ("issued", "expires"))
    return start <= timezone.now() < end <= start + timedelta(hours=24)


def clearance(tenant_id, entity):
    if not entity.pk:
        return None
    try:
        rows = json.loads(settings.EDITOR_IMAGE_CLEARANCES)
        if not isinstance(rows, list):
            return None
        grants = [g for g in rows if isinstance(g, dict) and g.get("tenant") == int(tenant_id)
                  and g.get("actor") == entity.pk]
        if len(grants) != 1 or not _verified(grants[0], tenant_id, entity):
            return None
        grant = grants[0]
        digest = hashlib.sha256(json.dumps(grant, sort_keys=True).encode()).hexdigest()
        return digest, grant["place"]
    except (TypeError, ValueError, OverflowError, RecursionError):
        return None


def allowed_query(name, place, query):
    # No free text, personal refinements, CRM tags or social paths leave Editor.
    return query in {name, f'"{name}"', f"{name} logo", f"{name} profilbilde",
                     f"{name} {place}" if place else name}
