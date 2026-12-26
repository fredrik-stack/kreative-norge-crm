"""Single-office Editor creation under the existing assignment and profile guards."""
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import connection

from crm.models import Organization
from crm.services import canonical_assignments as assignments, canonical_writer as core, managed_profiles as profiles
from crm.services import place_relations, places, shared_editorial_tags as tags, sharing_access as access
from crm.services.domain_backfill import _hash
from crm.services.images import actor_drafts, candidates, ingest, processing, selections, storage


def _defer():
    # Each existing writer validates its aggregate before returning.
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")


def _place(entity, ctx, choice):
    places.enabled(True)
    if not isinstance(choice, dict) or set(choice) != {"id", "revision_token"} or type(choice["id"]) is not int:
        raise profiles.ManagedProfileError("INVALID_PLACE")
    selected = place_relations._lock_places({choice["id"]}).get(choice["id"])
    if not selected or selected.status != "ACTIVE" or places.revision(selected) != choice["revision_token"]:
        raise profiles.ManagedProfileError("INVALID_PLACE")
    entity.refresh_from_db()
    row = dict(key="base", action="SET", id=None, place_id=selected.pk, role="BASE", is_primary=True,
               is_public=False, active=True, raw_text=selected.name)
    place_relations._write_locked(_hash(place_relations._state(entity, ctx)), uuid4(), [row], False, ctx)
    _defer()


def create(*, actor, ctx, command):
    profiles.enabled(ctx["sharing_domain_id"])
    if actor.pk != ctx["user_id"]:
        raise profiles.ManagedProfileError("ACCESS_DENIED")
    keys = {"operation_id", "values", "note", "tags", "image_draft", "place"}
    if not isinstance(command, dict) or set(command) != keys:
        raise profiles.ManagedProfileError("INVALID_FIELDS")
    operation = tags.operation_uuid(command["operation_id"])
    values, patch, note = command["values"], command["tags"], command["note"]
    if (not isinstance(values, dict) or not {"name", "org_number", "website_url", "description", "email"} <= set(values)
            or set(values) - (profiles.CORE_FIELDS["organization"] - {"is_published"}) - set(profiles.CLASSIFICATION)
            or not isinstance(values["name"], str) or not values["name"].strip()
            or not isinstance(patch, dict) or set(patch) != {"shared_ids", "internal_names"}
            or not isinstance(patch["shared_ids"], list) or not isinstance(patch["internal_names"], list)
            or any(type(key) is not int or key < 1 for key in patch["shared_ids"])
            or any(not isinstance(label, str) for label in patch["internal_names"])
            or not isinstance(note, str)):
        raise profiles.ManagedProfileError("INVALID_FIELDS")
    try:
        for key, value in values.items():
            if key in profiles.CLASSIFICATION:
                if not isinstance(value, list):
                    raise ValidationError("classification")
                continue
            if key == "publish_phone":
                if type(value) is not bool:
                    raise ValidationError("publish_phone")
            elif value is not None and not isinstance(value, str):
                raise ValidationError("type")
            Organization._meta.get_field(key).clean(value, None)
    except ValidationError:
        raise profiles.ManagedProfileError("INVALID_VALUES") from None
    tenant = ctx["tenant_id"]
    with core._boundary():
        tags.lock_context(ctx, access.Capability.CREATE_SHARED_ORGANIZATION, object_required=False)
        initial = {key: values[key] for key in ("name", "description", "email")}
        result = assignments._create_organization_locked(initial, [tenant], tenant, operation, ctx, matching_number=values["org_number"])
        _defer()
        target = dict(ctx, entity_type="organization", entity_id=result["entity_id"], assignment_id=result["assignment_id"])
        entity, _ = tags.lock_context(target, access.Capability.READ_PRIVATE_OVERLAY)
        more = {key: value for key, value in values.items() if key not in initial and value
                and (key != "phone_normalization_region" or values.get("phone"))}
        if more or note or any(patch.values()):
            revision = profiles._token(profiles._snapshot(entity, target))
            profiles._write_profile_locked(revision, uuid4(), more, {"action": "set", "value": note} if note else None,
                                           patch if any(patch.values()) else None, False, target)
            _defer()
        if command["place"] is not None:
            _place(entity, target, command["place"])
        if command["image_draft"] is not None:
            try:
                actor_drafts.bind_managed(actor=actor, ctx=target, data=command["image_draft"])
            except (candidates.ImageCandidateFlowError, ingest.ImageIngestError, processing.ImageProcessingError,
                    selections.ImageSelectionError, storage.ImmutableImageStorageError, OSError):
                raise profiles.ManagedProfileError("INVALID_IMAGE_DRAFT") from None
        tags.lock_context(target, access.Capability.READ_PRIVATE_OVERLAY)
        return {"entity_id": result["entity_id"], "operation_id": str(operation)}
