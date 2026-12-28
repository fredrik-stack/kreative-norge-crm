"""One actor, one office and exact contact revisions in the profile transaction."""
from uuid import uuid4

from .managed_actor_creation import _defer
from crm.models import PersonTenantAssignment
from . import contact_writes as contacts, managed_profiles as profiles
from . import shared_editorial_tags as tags, sharing_access as access


def write(ctx, data):
    profiles.enabled(ctx["sharing_domain_id"])
    contacts.enabled(ctx["sharing_domain_id"])
    op = contacts._operation_id(data["operation_id"])
    rows = data["actor_contacts"]
    values = data["values"]
    if (ctx.get("entity_type") != "organization" or type(data["confirmed_public"]) is not bool
            or not isinstance(rows, list) or not 1 <= len(rows) <= 100
            or not isinstance(values, dict)
            or set(values) - profiles.CORE_FIELDS["organization"] - set(profiles.CLASSIFICATION)):
        raise profiles.ManagedProfileError("INVALID_FIELDS")
    seen = set()
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"person_id", "revision", "relation"}
                or type(row["person_id"]) is not int or not 0 < row["person_id"] < 2**63
                or row["person_id"] in seen
                or not isinstance(row["revision"], str) or not isinstance(row["relation"], dict)
                or row["relation"].get("action") not in ("SET", "DELETE")
                or row["relation"].get("organization_id") != ctx["entity_id"]):
            raise contacts.ContactWriteError("INVALID_RELATION_PATCH")
        seen.add(row["person_id"])

    from .organization_archive import visible_assignments
    with tags.boundary():
        actor, _ = tags.lock_context(ctx, access.Capability.READ_PRIVATE_OVERLAY)
        if not visible_assignments().filter(pk=ctx["assignment_id"], tenant_id=ctx["tenant_id"]).exists():
            raise contacts.ContactWriteError("ACTOR_ASSIGNMENT_REQUIRED")
        before = profiles._snapshot(actor, ctx)
        if profiles._token(before) != data["revision"]:
            raise profiles.ManagedProfileError("STALE_REVISION")
        if (before["core"]["is_published"] or values.get("is_published")) and not data["confirmed_public"]:
            raise contacts.ContactWriteError("GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED")
        # Edge changes use the original published state. For a new publication
        # the profile writer checks the final state and publishing permission.
        for index, row in enumerate(rows):
            assignment = PersonTenantAssignment.objects.filter(
                tenant_id=ctx["tenant_id"], person_id=row["person_id"],
                person__sharing_domain_id=ctx["sharing_domain_id"],
            ).select_related("person").first()
            if assignment is None:
                raise contacts.ContactWriteError("INVALID_RELATION_PATCH")
            _defer()
            contacts._write_locked(
                expected_revision=row["revision"], operation_id=uuid4() if index else op,
                full_name=assignment.person.full_name, contact_patch={"action":"KEEP"},
                relation_patch=[row["relation"]], confirmed_public=data["confirmed_public"],
                **dict(ctx, entity_type="person", entity_id=row["person_id"], assignment_id=assignment.pk),
            )
        if not values and data["note_patch"] is None and data["tag_patch"] is None:
            return {"saved":True, "operation_id":str(op), "revision":data["revision"]}
        _defer()
        return profiles._write_profile_locked(
            data["revision"], op, values, data["note_patch"], data["tag_patch"],
            data["confirmed_public"], ctx,
        )
