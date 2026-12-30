"""Typed review input. These decisions describe a plan without calling CRM writers."""

import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.db.models import Prefetch, Q
from django.utils.crypto import salted_hmac

from crm.models import (
    Category, InternalTag, Organization, OrganizationPerson, OrganizationPersonContactPublication,
    OrganizationTenantAssignment, Person, PersonContact,
    PersonTenantAssignment, Place, SharedOrganizationTag, SharedPersonTag, Subcategory, Tag,
)
from crm.services import managed_profiles, places, sharing_access
from crm.services.contact_identity import contact_identity
from crm.services.phone_normalization import PhoneNormalizationStatus, normalize_phone
from crm.services.phone_writes import PhoneWriteValidationError
from . import enrichment, jobs, matching, rules, schema


SOCIAL_FIELDS = tuple(enrichment.SOCIAL_FIELDS.values())
EDITABLE = {
    "actor": frozenset({
        "name", "org_number", "email", "phone", "phone_country", "category", "subcategory", "editorial_tags",
        "internal_tags", "tenant_note", "description", "website", *SOCIAL_FIELDS, "is_published", "publish_phone",
    }),
    "person": frozenset({"full_name", "category", "subcategory", "editorial_tags", "internal_tags", "tenant_note",
                          "website", *SOCIAL_FIELDS}),
    "link": frozenset({"title", "status", "publish_person"}),
    "place": frozenset({"is_primary", "is_public"}),
}
TAG_FIELDS = frozenset({"editorial_tags", "internal_tags"})
PROFILE_MODELS = {
    "actor": (Organization, OrganizationTenantAssignment, SharedOrganizationTag, "organization_id",
              ("name", "org_number", "email", "phone", "description", "website_url", *SOCIAL_FIELDS, "is_published", "publish_phone")),
    "person": (Person, PersonTenantAssignment, SharedPersonTag, "person_id", ("full_name", "website_url", *SOCIAL_FIELDS)),
}


def invalid():
    return jobs.DraftError("INVALID_REVIEW_COMMAND")


def _text(value, max_length):
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise invalid()
    return value.strip()


def validated_value(field, value, *, kind=None):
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
        if kind == "person" and field in ("website", *SOCIAL_FIELDS):
            managed_profiles.validate_person_links({"website_url" if field == "website" else field: value})
        if field in SOCIAL_FIELDS:
            if len(value) > 200:
                raise invalid()
            URLValidator(schemes=["https"])(value)
            if enrichment.supported_links({"social_links": [value]})[0].get(field) != value:
                raise invalid()
        elif field == "website":
            URLValidator(schemes=["http", "https"])(value)
        elif field == "email":
            validate_email(value)
    except (ValidationError, managed_profiles.ManagedProfileError):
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


def invalid_effective_values(candidate, decisions):
    for field in sorted(EDITABLE[candidate["type"]] - {"category", "subcategory"}):
        value = effective_value(candidate, decisions, field)
        if value in (None, ""):
            continue
        if field in TAG_FIELDS and isinstance(value, str):
            value = [tag.strip() for tag in value.split(";") if tag.strip()]
        try:
            validated_value(field, value, kind=candidate["type"])
        except jobs.DraftError:
            yield field


def invalid_source_contacts(candidate, resolved):
    for item in candidate["contacts"]:
        if item["contact_source_id"] in resolved or not item.get("contact_value") or item.get("contact_type") == "PHONE":
            continue
        try:
            contact_identity(item.get("contact_type"), item["contact_value"])
        except (ValidationError, PhoneWriteValidationError):
            yield item


def match_candidate(candidate, decisions):
    """Use the draft's current values for the local supplement only."""
    if candidate["type"] != "person" or not decisions.get("contacts"):
        return candidate
    choices = decisions["contacts"].values()
    edited = {row["source_id"] for row in choices if row["source_id"] is not None}
    contacts = [row for row in candidate["contacts"] if row["contact_source_id"] not in edited]
    contacts.extend(dict(contact_type=row["kind"], contact_value=row["raw"], contact_country=row.get("country"))
                    for row in choices if row["mode"] == "USE")
    return candidate | {"contacts": contacts}


def channel_choices(candidate, decisions):
    edited = {item["source_id"]: (item["mode"], jobs.digest(item))
              for item in decisions.get("contacts", {}).values() if item["source_id"]}
    for item in candidate["contacts"]:
        identifier = item["contact_source_id"]
        if identifier in edited:
            continue
        country = item.get("contact_country") or candidate["fields"].get("phone_country")
        try:
            if item.get("conflicts"):
                raise ValidationError("CONTACT_VALUE_CONFLICT")
            identity = contact_identity(item.get("contact_type"), item.get("contact_value"), region=country or None)
        except (ValidationError, PhoneWriteValidationError):
            edited[identifier] = ("UNAVAILABLE", "")
        else:
            edited[identifier] = ("SOURCE", jobs.digest(identity))
    return edited


def ambiguous_primary_contacts(candidate, decisions):
    choices = decisions.get("contacts", {}).values()
    resolved = {item["source_id"] for item in choices}
    primaries = {item["kind"] for item in choices if item.get("primary")}
    by_kind = {}
    for item in candidate["contacts"]:
        kind = item.get("contact_type")
        if item["contact_source_id"] not in resolved and item.get("contact_primary") is True and kind not in primaries:
            by_kind.setdefault(kind, []).append(item)
    return [items for items in by_kind.values() if len(items) > 1]


def contact(command, candidate, known_contacts, previous=None):
    required = {"type", "source_id", "contact_id", "mode", "kind", "value", "country", "primary"}
    if candidate["type"] != "person" or not required <= command.keys() <= required | {"expected_stamp", "draft_key", "confirmed", "remove_confirmed"}:
        raise invalid()
    source_id, contact_id = command["source_id"], command["contact_id"]
    if contact_id is not None and type(contact_id) is not int:
        raise invalid()
    source = next((item for item in candidate["contacts"] if item["contact_source_id"] == source_id), None)
    existing = next((item for item in known_contacts if item["id"] == contact_id), None)
    if source_id is not None and source is None:
        raise invalid()
    if contact_id is not None and (existing is None or command.get("expected_stamp") != existing["stamp"]):
        raise jobs.DraftError("STALE_REVISION")
    if contact_id is None and command.get("expected_stamp") is not None:
        raise invalid()
    mode = command["mode"]
    draft_key = command.get("draft_key")
    if "draft_key" in command:
        # One key per manual row. Editing its value must replace the same
        # decision, including legacy digest-based rows, never add a duplicate.
        if (not isinstance(draft_key, str) or mode != "USE" or source_id is not None or contact_id is not None
                or not (re.fullmatch("new:[a-f0-9]{32}", draft_key)
                        or draft_key.startswith("new:") and draft_key in (previous or {}))):
            raise invalid()
    if not isinstance(mode, str) or mode not in ("USE", "OMIT", "KEEP", "REMOVE"):
        raise invalid()
    # Old clients must still honour the explicit confirmation they send.
    # A new draft is a registration choice, never proof of number ownership.
    if "confirmed" in command and command["confirmed"] is not True:
        raise invalid()
    if "remove_confirmed" in command and (mode != "REMOVE" or command["remove_confirmed"] is not True):
        raise invalid()
    if mode == "REMOVE" and not ("remove_confirmed" in command or "confirmed" in command):
        raise invalid()
    if (mode in ("KEEP", "REMOVE") and existing is None) or (mode == "OMIT" and source is None):
        raise invalid()
    # Like the writer's PROTECT check, only after authorizing the contact
    # and checking its stamp. Never return any relationship or office details.
    if mode == "REMOVE" and OrganizationPersonContactPublication.objects.filter(contact_id=contact_id).exists():
        raise jobs.DraftError("CONTACT_IN_USE")

    if mode == "USE":
        if type(command["primary"]) is not bool or command["kind"] not in ("EMAIL", "PHONE"):
            raise invalid()
        if existing and command["kind"] != existing["type"]:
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
    key = draft_key or (f"existing:{contact_id}" if existing is not None else f"source:{source_id}" if source is not None
                        else f"new:{jobs.digest(choice)}")
    return key, choice | {"source_id": source_id, "contact_id": contact_id, "existing_stamp": existing["stamp"] if existing else None}


def channel(command, candidate, available):
    if candidate["type"] != "link" or set(command) != {"type", "source_id", "public"}:
        raise invalid()
    identifier = command["source_id"]
    if not isinstance(identifier, str) or identifier not in available or type(command["public"]) is not bool:
        raise invalid()
    return identifier, command["public"]


def place(command, candidate, state, run, reviewer):
    if (candidate["type"] != "place" and command.get("type") != "PROFILE_PLACE") or set(command) != {"type", "mode", "place_id", "place_revision"}:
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
    if not 0 < command["place_id"] < 2**63 or not 0 < command["place_revision"] < 2**63:
        raise invalid()
    place = Place.objects.filter(pk=command["place_id"], status=Place.Status.ACTIVE, revision=command["place_revision"]).first()
    if not place:
        raise jobs.DraftError("PLACE_CHANGED" if command["type"] == "PROFILE_PLACE" else "STALE_REVISION")
    return {"mode": "SELECT", "place_id": place.pk, "revision": place.revision}


def current_places(choice_sets):
    if settings.PLACE_READ_ENABLED is not True:
        return {}
    from . import profile_places
    values = [item[key] for item in choice_sets for key in ("place", "profile_place") if key in item]
    ids = {value["place_id"] for value in values if value.get("mode") == "SELECT"}
    catalog = [v for v in values if v.get("mode") == "CATALOG"]
    versions = profile_places.catalog_versions((v["source_key"] for v in catalog if "ssr" not in v),
                                               (v["ssr"] for v in catalog if "ssr" in v))
    if ids:
        versions.update(Place.objects.filter(pk__in=ids, status=Place.Status.ACTIVE).values_list("pk", "revision"))
    return versions


CONTACT_FIELDS = ("id", "person_id", "type", "value", "is_primary", "normalization_region", "normalized_value", "comparison_key")


def contact_stamp(row):
    return salted_hmac("crm.import-v2.review-contact", jobs.digest([row[field] for field in CONTACT_FIELDS]),
                       algorithm="sha256").hexdigest()


def current_contacts(records, *, tenant_id, domain_id):
    ids, people = set(), set()
    for _, _, decisions in records:
        identity = decisions.get("identity", {})
        if identity.get("mode") != "EXISTING":
            continue
        for value in decisions.get("contacts", {}).values():
            if value["contact_id"] is not None:
                ids.add(value["contact_id"])
                people.add(identity["target_id"])
    if not ids:
        return {}
    assigned = PersonTenantAssignment.objects.filter(tenant_id=tenant_id).values("person_id")
    rows = PersonContact.objects.filter(pk__in=ids, tenant_id=tenant_id, person_id__in=people,
                                        person__sharing_domain_id=domain_id).filter(person_id__in=assigned).values(*CONTACT_FIELDS)
    return {row["id"]: (row["person_id"], contact_stamp(row)) for row in rows}


def _profile_rows(kind, ids, *, tenant_id, domain_id):
    model, assignment, shared_tag, target, fields = PROFILE_MODELS[kind]
    assignments = assignment.objects.filter(tenant_id=tenant_id, tenant__sharing_domain_id=domain_id)
    if kind == "actor":
        from crm.services.organization_archive import archived_ids
        assignments = assignments.exclude(organization_id__in=archived_ids(tenant_id))
    assigned = dict(assignments.filter(**{f"{target}__in": ids}).values_list(target, "pk"))
    legacy_tags = Tag.objects.filter(tenant_id=tenant_id)
    if settings.SHARED_EDITORIAL_TAGS_ENABLED is True:
        # Mapped links are an immutable migration record. A shared tag removed
        # in Editor must not reappear when an unrelated rule appends another.
        legacy_tags = legacy_tags.filter(legacyeditorialtagmapping__isnull=True)
    records = model.objects.filter(pk__in=assigned, sharing_domain_id=domain_id).only(*fields).prefetch_related(
        Prefetch("categories", queryset=Category.objects.only("name", "slug")),
        Prefetch("subcategories", queryset=Subcategory.objects.only("name")),
        Prefetch("tags", queryset=legacy_tags.only("name")),
        Prefetch("internal_tags", queryset=InternalTag.objects.filter(tenant_id=tenant_id).only("name")),
    )
    shared_tags, notes = {}, {}
    if assigned and settings.SHARED_EDITORIAL_TAGS_ENABLED is True:
        for entity_id, name in shared_tag.objects.filter(**{f"{target}__in": assigned}, tag__sharing_domain_id=domain_id).values_list(target, "tag__name"):
            shared_tags.setdefault(entity_id, set()).add(name)
    if assigned and settings.TENANT_NOTE_OVERLAYS_ENABLED is True:
        overlay = assignment._meta.get_field("note_overlay").related_model
        notes = dict(overlay.objects.filter(assignment_id__in=assigned.values(), is_deleted=False).values_list("assignment_id", "note"))
    for record in records:
        row = {field: getattr(record, field) for field in fields}
        if "website_url" in row:
            row["website"] = row.pop("website_url")
        row["category"] = [value.slug for value in record.categories.all()]
        row["subcategory"] = [value.name for value in record.subcategories.all()]
        row["editorial_tags"] = sorted({value.name for value in record.tags.all()} | shared_tags.get(record.pk, set()))
        row["internal_tags"] = [value.name for value in record.internal_tags.all()]
        row["tenant_note"] = notes.get(assigned[record.pk])
        yield record.pk, row


def current_profiles(choices, *, tenant_id, domain_id):
    ids = {"actor": set(), "person": set()}
    for kind, decision in choices:
        identity = decision.get("identity", {})
        if identity.get("mode") == "EXISTING" and kind in ids:
            ids[kind].add(identity["target_id"])
    return {
        (kind, entity_id): record
        for kind, targets in ids.items() if targets
        for entity_id, record in _profile_rows(kind, targets, tenant_id=tenant_id, domain_id=domain_id)
    }


def current_links(pairs, *, tenant_id, domain_id):
    pairs = {pair for pair in pairs if pair is not None}
    if not pairs:
        return {}
    exact_pairs = Q(*(Q(organization_id=actor, person_id=person) for actor, person in pairs), _connector=Q.OR)
    from crm.services.organization_archive import visible_assignments
    own_actors = visible_assignments().filter(tenant_id=tenant_id).values("organization_id")
    own_people = PersonTenantAssignment.objects.filter(tenant_id=tenant_id).values("person_id")
    rows = OrganizationPerson.objects.filter(
        exact_pairs, sharing_domain_id=domain_id, organization__sharing_domain_id=domain_id, person__sharing_domain_id=domain_id,
        organization_id__in=own_actors, person_id__in=own_people,
    ).values("id", "organization_id", "person_id", "role", "title", "status", "publish_person")
    return {(row.pop("organization_id"), row.pop("person_id")): (row.pop("id"), row) for row in rows}


def comparison_value(field, value):
    if field == "category":
        items = value if isinstance(value, list) else [value]
        return {rules.category_slug(item) or item for item in items if item}
    if field in TAG_FIELDS or field == "subcategory":
        items = value if isinstance(value, list) else str(value or "").split(";")
        return {str(item).strip().casefold() for item in items if str(item).strip()}
    if field == "org_number":
        return matching.organization_number(value) if isinstance(value, str) else None
    if isinstance(value, str):
        return value.strip().casefold() if field == "email" else value.strip()
    return value


def profile_stamp(target_id, values):
    return salted_hmac("crm.import-v2.review-profile", jobs.digest([target_id, values]), algorithm="sha256").hexdigest()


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
