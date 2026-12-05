"""Typed review input. These decisions describe a plan without calling CRM writers."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email

from crm.models import Organization, OrganizationTenantAssignment, Person, PersonTenantAssignment, Place
from crm.services import places, sharing_access
from crm.services.contact_identity import contact_identity
from crm.services.phone_normalization import PhoneNormalizationStatus, normalize_phone
from crm.services.phone_writes import PhoneWriteValidationError
from . import jobs, matching, rules, schema

EDITABLE = {
    "actor": frozenset({
        "name", "org_number", "email", "phone", "phone_country", "category", "subcategory", "editorial_tags",
        "internal_tags", "tenant_note", "description", "website", "is_published", "publish_phone",
    }),
    "person": frozenset({"full_name", "category", "subcategory", "editorial_tags", "internal_tags", "tenant_note"}),
    "link": frozenset({"role", "title", "status", "publish_person"}),
    "place": frozenset({"is_primary", "is_public"}),
}
TAG_FIELDS = frozenset({"editorial_tags", "internal_tags"})


def invalid():
    return jobs.DraftError("INVALID_REVIEW_COMMAND")


def _text(value, max_length):
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise invalid()
    return value.strip()


def validated_value(field, value):
    if field in schema.BOOLS or field == "publish_phone":
        if type(value) is not bool:
            raise invalid()
        return value
    if field in TAG_FIELDS:
        if not isinstance(value, list) or len(value) > 50:
            raise invalid()
        tags = [_text(tag, 100) for tag in value]
        if len({tag.casefold() for tag in tags}) != len(tags):
            raise invalid()
        return tags
    limit = 4000 if field in ("description", "tenant_note") else 2048 if field == "website" else 255
    value = _text(value, limit)
    if field == "phone_country" and value not in rules.SUPPORTED_REGIONS:
        raise invalid()
    if field == "org_number" and not matching.organization_number(value):
        raise invalid()
    if field == "status" and value not in ("ACTIVE", "INACTIVE"):
        raise invalid()
    if field == "category" and value not in schema.CATEGORY_NAMES:
        raise invalid()
    if field == "subcategory" and value not in {name for names in schema.SUBCATEGORIES.values() for name in names}:
        raise invalid()
    try:
        if field == "website":
            URLValidator(schemes=["http", "https"])(value)
        elif field == "email":
            validate_email(value)
    except ValidationError:
        raise invalid() from None
    return value


def effective_value(candidate, decisions, field):
    choice = decisions.get("fields", {}).get(field)
    if not choice:
        return candidate["fields"].get(field)
    if choice["mode"] == "KEEP":
        return None
    if choice["mode"] == "VALUE":
        return choice["value"]
    if choice["mode"] == "SOURCE_OPTION":
        return candidate["conflicts"][field][choice["index"]]
    return candidate["fields"].get(field)


def contact(command, candidate, known_contacts):
    if candidate["type"] != "person" or set(command) != {"type", "source_id", "contact_id", "mode", "kind", "value", "country", "primary", "confirmed"}:
        raise invalid()
    source_id, contact_id = command["source_id"], command["contact_id"]
    source = next((item for item in candidate["contacts"] if item["contact_source_id"] == source_id), None)
    existing = next((item for item in known_contacts if item["id"] == contact_id), None)
    if source_id is not None and source is None or contact_id is not None and existing is None:
        raise invalid()
    mode = command["mode"]
    if not isinstance(mode, str) or mode not in ("USE", "OMIT", "KEEP", "REMOVE") or command["confirmed"] is not True:
        raise invalid()
    if (mode in ("KEEP", "REMOVE") and existing is None) or (mode == "OMIT" and source is None):
        raise invalid()

    if mode == "USE":
        if type(command["primary"]) is not bool or command["kind"] not in ("EMAIL", "PHONE"):
            raise invalid()
        country = command["country"]
        if type(country) is not str or country and country not in rules.SUPPORTED_REGIONS:
            raise invalid()
        try:
            normalized = contact_identity(command["kind"], command["value"], region=country or None)
        except (ValidationError, PhoneWriteValidationError):
            raise invalid() from None
        choice = {
            "mode": mode, "kind": command["kind"], "raw": normalized["value"],
            "normalized": normalized["normalized_value"], "country": normalized["normalization_region"],
            "primary": command["primary"], "comparison_key": normalized["comparison_key"],
        }
    else:
        choice = {"mode": mode}
    key = f"existing:{contact_id}" if existing is not None else f"source:{source_id}" if source is not None else f"new:{jobs.digest(choice)}"
    return key, choice | {"source_id": source_id, "contact_id": contact_id}


def channel(command, candidate, available):
    if candidate["type"] != "link" or set(command) != {"type", "source_id", "public"}:
        raise invalid()
    identifier = command["source_id"]
    if not isinstance(identifier, str) or identifier not in available or type(command["public"]) is not bool:
        raise invalid()
    return identifier, command["public"]


def place(command, candidate, state, run, reviewer):
    if candidate["type"] != "place" or set(command) != {"type", "mode", "place_id", "place_revision"}:
        raise invalid()
    if command["mode"] == "OMIT" and command["place_id"] is None and command["place_revision"] is None:
        return {"mode": "OMIT"}
    if command["mode"] != "SELECT" or type(command["place_id"]) is not int or type(command["place_revision"]) is not int:
        raise invalid()
    try:
        places.enabled()
    except places.PlaceError as exc:
        raise jobs.DraftError(str(exc)) from None
    decision = sharing_access.assess_access(
        user_id=reviewer, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id,
        capability=sharing_access.Capability.READ_PLACES,
    )
    if not decision.allowed or decision.agreement_id != run.agreement_id:
        raise jobs.DraftError("ACCESS_DENIED")
    place = Place.objects.filter(pk=command["place_id"], status=Place.Status.ACTIVE, revision=command["place_revision"]).first()
    if not place:
        raise jobs.DraftError("STALE_REVISION")
    return {"mode": "SELECT", "place_id": place.pk, "revision": place.revision}


def current_places(choice_sets):
    if settings.PLACE_READ_ENABLED is not True:
        return {}
    ids = {item["place"]["place_id"] for item in choice_sets if item.get("place", {}).get("mode") == "SELECT"}
    return dict(Place.objects.filter(pk__in=ids, status=Place.Status.ACTIVE).values_list("pk", "revision")) if ids else {}


def current_profiles(choices, *, tenant_id, domain_id):
    actor_ids, person_ids = set(), set()
    for kind, decision in choices:
        identity = decision.get("identity", {})
        if identity.get("mode") == "EXISTING":
            (actor_ids if kind == "actor" else person_ids).add(identity["target_id"])
    profiles = {}
    if actor_ids:
        assigned = OrganizationTenantAssignment.objects.filter(tenant_id=tenant_id).values("organization_id")
        for row in Organization.objects.filter(pk__in=actor_ids, sharing_domain_id=domain_id).filter(pk__in=assigned).values(
            "pk", "name", "org_number", "email", "phone", "description", "website_url", "is_published", "publish_phone",
        ):
            row["website"] = row.pop("website_url")
            profiles[("actor", row.pop("pk"))] = row
    if person_ids:
        assigned = PersonTenantAssignment.objects.filter(tenant_id=tenant_id).values("person_id")
        for row in Person.objects.filter(pk__in=person_ids, sharing_domain_id=domain_id).filter(pk__in=assigned).values("pk", "full_name"):
            profiles[("person", row.pop("pk"))] = row
    return profiles


def phone_problems(candidate, decisions):
    if candidate["type"] == "actor":
        raw = effective_value(candidate, decisions, "phone")
        country = effective_value(candidate, decisions, "phone_country")
        contacts = [(None, raw, country)] if isinstance(raw, str) and raw else []
    elif candidate["type"] == "person":
        edited = {item["source_id"] for item in decisions.get("contacts", {}).values() if item["source_id"] is not None}
        contacts = [
            (item["contact_source_id"], item.get("contact_value"), item.get("contact_country") or candidate["fields"].get("phone_country"))
            for item in candidate["contacts"] if item.get("contact_type") == "PHONE" and item["contact_source_id"] not in edited
        ]
    else:
        contacts = []
    return [
        (identifier, result.status)
        for identifier, raw, country in contacts if raw
        for result in (normalize_phone(raw, country or None),)
        if result.status in (PhoneNormalizationStatus.NEEDS_REGION, PhoneNormalizationStatus.INVALID)
    ]
