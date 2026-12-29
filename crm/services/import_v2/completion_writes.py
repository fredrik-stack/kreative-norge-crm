"""Apply an already revalidated plan inside the caller's durable transaction."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connection, models

from crm.models import (Organization, OrganizationImageSelection, Person, PersonTenantAssignment,
                        SharedEditorialTag)
from crm.services import (canonical_assignments, contact_writes, managed_profiles, place_relations, places,
                          shared_editorial_tags as tags, sharing_access)
from crm.services.domain_backfill import _hash
from crm.services.images import home_access, selections
from crm.services.phone_writes import prepare_phone_write
from . import image_preparation, jobs
from .review_choices import SOCIAL_FIELDS


def _defer():
    # The individual services validate deferred SQL guards before returning.
    # Start the next aggregate with its constraints deferred again.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")


def _ctx(profile):
    return {k: profile.ctx[k] for k in ("user_id", "tenant_id", "sharing_domain_id")}


def _attach(profile):
    if not profile.attach:
        return
    receipt = canonical_assignments._add_to_own_tenant_locked(
        profile.ctx["entity_type"], profile.key, profile.entity.canonical_write_stamp, uuid4(), _ctx(profile))
    profile.ctx["assignment_id"] = receipt["assignment_id"]
    _defer()


def _image(profile):
    approval = profile.approval
    if not approval or approval.preparation.kind == "KEEP":
        return None
    prep = approval.preparation
    actor = get_user_model().objects.get(pk=profile.ctx["user_id"], is_active=True)
    operation = uuid4()
    fallback = prep.kind == "FALLBACK"
    with home_access._boundary_locked("fallback" if fallback else "approve", actor, prep.home_id,
                                      profile.entity.pk, operation, profile.ctx) as scope:
        if fallback:
            if not scope.previous_selection_id:
                return None
            selections.remove_organization_image_to_fallback(
                actor=actor, tenant_id=prep.home_id, organization_id=profile.entity.pk,
                expected_revision=scope.previous_selection_revision, fallback_alt_text="Standardbilde for aktør")
            result = None
        else:
            if approval.rights_version != selections.IMAGE_APPROVAL_TEXT_VERSION:
                raise jobs.DraftError("IMAGE_RIGHTS_REQUIRED")
            evidence = image_preparation.selection_evidence(prep.kind, prep.provenance)
            result = selections.lock_organization_image_selection(
                actor=actor, tenant_id=prep.home_id, organization_id=profile.entity.pk,
                expected_revision=scope.previous_selection_revision, selection_kind=OrganizationImageSelection.SelectionKind.ASSET,
                rendition_set_id=prep.rendition_set_id, asset_evidence=evidence, alt_text=approval.alt_text,
                public_credit=approval.credit).selection
        home_access.record_success(scope, operation_id=operation)
    _defer()
    return result


def _place_links(profile):
    if not profile.places:
        return
    places.enabled(True)
    state = place_relations._state(profile.entity, profile.ctx)
    keep = ("id", "role", "place_id", "is_primary", "is_public", "active", "raw_text")
    rows = [dict({k: item[k] for k in keep}, key=str(item["id"]), action="KEEP") for item in state["rows"]]
    for place, flags, ordinal, raw in profile.places:
        same = next((r for r in rows if r["place_id"] == place.pk and r["role"] == "BASE" and r["active"]), None)
        if same:
            if any(same[k] != v for k, v in flags.items()):
                raise jobs.DraftError("PLACE_LINK_CONFLICT")
            continue
        rows.append(dict(key=f"import-{ordinal}", action="SET", id=None, place_id=place.pk, role="BASE",
                         is_primary=flags.get("is_primary", False), is_public=flags.get("is_public", False),
                         active=True, raw_text=raw))
    if len(rows) != len(state["rows"]):
        place_relations._write_locked(_hash(state), uuid4(), rows, True, profile.ctx)
        _defer()


def _tags(profile, state):
    if not {"internal_tags", "editorial_tags"} & profile.values.keys():
        return None
    def names(key):
        value = profile.values[key]
        return value if isinstance(value, list) else [v.strip() for v in value.split(";") if v.strip()]
    shared = state["tags"]["shared"]
    private = [row[1] for row in state["tags"]["private"]]
    if "editorial_tags" in profile.values:
        shared = []
        for name in names("editorial_tags"):
            match = list(SharedEditorialTag.objects.filter(sharing_domain_id=profile.ctx["sharing_domain_id"],
                                                          name__iexact=name).values_list("pk", flat=True)[:2])
            if len(match) != 1:
                raise jobs.DraftError("UNKNOWN_EDITORIAL_TAG")
            shared.append(match[0])
    if "internal_tags" in profile.values:
        private = names("internal_tags")
    return {"shared_ids": shared, "internal_names": private}


def _profile(profile):
    values = profile.values
    patch = {}
    if profile.ctx["entity_type"] == "organization":
        for name in ("name", "email", "description", "is_published", "website", "org_number", "publish_phone", *SOCIAL_FIELDS):
            if name in values:
                patch["website_url" if name == "website" else name] = values[name]
        if "phone" in values:
            phone = prepare_phone_write(values["phone"], region=values.get("phone_country") or None)
            patch.update(phone=phone.raw_value, phone_normalized=phone.normalized_value,
                         phone_normalization_region=phone.normalization_region)
    else:
        patch.update({"website_url" if field == "website" else field: values[field]
                      for field in ("website", *SOCIAL_FIELDS) if field in values})
    state = managed_profiles._snapshot(profile.entity, profile.ctx)
    note = {"action": "set", "value": values["tenant_note"]} if "tenant_note" in values else None
    tag_patch = _tags(profile, state)
    if note or tag_patch or any(state["core"].get(k) != v for k, v in patch.items()):
        try:
            managed_profiles._write_profile_locked(managed_profiles._token(state), uuid4(), patch, note, tag_patch,
                                                   True, profile.ctx, import_fields=True)
        except managed_profiles.ManagedProfileError as error:
            if str(error) != "NO_CHANGES":
                raise
        _defer()
        profile.entity.refresh_from_db()
    _place_links(profile)


def _person(profile, ids):
    ctx = profile.ctx
    contact_writes.enabled(ctx["sharing_domain_id"])
    if profile.create:
        tags.lock_context(_ctx(profile), sharing_access.Capability.CREATE_SHARED_PERSON, False)
        person = Person(tenant_id=ctx["tenant_id"], sharing_domain_id=ctx["sharing_domain_id"],
                        full_name=profile.values["full_name"])
        models.QuerySet(model=Person).bulk_create([person])
        assignment = PersonTenantAssignment(tenant_id=ctx["tenant_id"], person=person)
        models.QuerySet(model=PersonTenantAssignment).bulk_create([assignment])
        profile.entity = person
        ctx.update(entity_id=person.pk, assignment_id=assignment.pk)
    person = profile.entity
    person.refresh_from_db()
    patch, updates, preferences = profile.contacts
    changes = [dict(row, organization_id=ids[row["organization_id"]]) for row in updates]
    name = profile.values.get("full_name", person.full_name)
    if profile.create or changes or patch["action"] != "KEEP" or name != person.full_name:
        contact_writes._write_locked(
            expected_revision=contact_writes._token(contact_writes._snapshot(person, ctx)), operation_id=uuid4(),
            full_name=name, contact_patch=patch, relation_patch=changes, confirmed_public=True,
            created_person=profile.create, **ctx)
        _defer()
        person.refresh_from_db()
    if preferences:
        # Resolve persisted IDs only after the profile and edges have been
        # written. The office-only editor command shares the same transaction.
        current = contact_writes._snapshot(person, ctx)
        by_value = {r["comparison_key"]: str(r["id"]) for r in current["contacts"] if r["type"] == "EMAIL"}
        edges = {r["organization_id"]: r for r in current["relations"]}
        local = []
        for actor, emails in preferences.items():
            if ids[actor] not in edges or any(value not in by_value for value in emails):
                raise jobs.DraftError("CONTACT_CHANNEL_CHANGED")
            local.append(dict(action="PERSON", organization_id=ids[actor], title=edges[ids[actor]]["title"],
                              preferred_email_keys=[by_value[value] for value in emails]))
        contact_writes._write_locked(
            expected_revision=contact_writes._token(current), operation_id=uuid4(), full_name=name,
            contact_patch={"action": "KEEP"}, relation_patch=local, confirmed_public=False, **ctx)
        _defer()


def apply(profiles):
    ids, deliveries, saved = {}, [], []
    for profile in sorted(profiles.values(), key=lambda p: (p.ctx["entity_type"], p.ordinal)):
        ctx = profile.ctx
        _attach(profile)
        if ctx["entity_type"] == "organization":
            if profile.create:
                tenant = ctx["tenant_id"]
                receipt = canonical_assignments._create_organization_locked(
                    {"name": profile.values["name"]}, [tenant], tenant, uuid4(), _ctx(profile),
                    matching_number=profile.values.get("org_number"))
                _defer()
                ctx.update(entity_id=receipt["entity_id"], assignment_id=receipt["assignment_id"])
                profile.entity = Organization.objects.get(pk=receipt["entity_id"])
            ids[profile.key] = profile.entity.pk
            selection = _image(profile)
            if selection:
                deliveries.append((profile.ordinal, selection))
        else:
            _person(profile, ids)
        _profile(profile)
        saved.append(dict(ordinal=profile.ordinal, kind=profile.candidate["type"], id=profile.entity.pk,
                          created=profile.create, assignment_id=ctx["assignment_id"]))
    return saved, deliveries
