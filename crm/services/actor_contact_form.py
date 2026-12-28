"""One actor, one office and exact contact revisions in the profile transaction."""
from uuid import uuid4

from .managed_actor_creation import _defer
from crm.models import PersonTenantAssignment
from . import contact_writes as contacts, managed_profiles as profiles
from . import shared_editorial_tags as tags, sharing_access as access


def publication_basis(ctx, actor):
    """Only contacts already selected for publication, within this office."""
    from copy import copy
    from django.conf import settings
    from crm.models import ContactDomainAuthority
    from . import contact_public, place_public
    from .domain_backfill import _hash
    if (not settings.CONTACT_PUBLIC_PROJECTION_ENABLED or not settings.CONTACT_WRITER_ENABLED
            or not ContactDomainAuthority.objects.filter(sharing_domain_id=ctx["sharing_domain_id"]).exists()
            or not access.assess_access(**ctx, capability=access.Capability.PUBLISH).allowed):
        return None
    assigned = PersonTenantAssignment.objects.filter(tenant_id=ctx["tenant_id"]).values("person_id")
    selected = contact_public.target_edges().filter(organization=actor)
    if selected.exclude(person_id__in=assigned).exists():
        return None
    proposed = copy(actor)
    proposed.is_published = True
    result = []
    for edge in selected:
        channels = sorted(edge._contact_target_publications, key=lambda p: contact_public.html_order_key(
            p.contact.type, p.contact.is_primary, p.contact_id))
        row = dict(full_name=edge.person.full_name, status=edge.status, publish_person=edge.publish_person,
                   title=edge.title, role=edge.role, selected_contacts=[
                       dict(type=p.contact.type, value=p.contact.value, comparison_key=p.contact.comparison_key,
                            normalized_value=p.contact.normalized_value)
                       for p in channels if p.contact.person_id == edge.person_id])
        try:
            row.update(place_public.preview_person(edge.person, proposed, row))
        except contacts.ContactWriteError:
            return None
        person, = contact_public.project_people(actor_published=True, rows=[row], ordered=True)
        result.append(dict(person_id=edge.person_id, **person))
    from crm.models import OrganizationPlace
    places = []
    if place_public.authoritative(actor):
        if not settings.STRUCTURED_PLACE_PUBLIC_ENABLED or not settings.PLACE_READ_ENABLED:
            return None
        links = place_public.link_query(OrganizationPlace).filter(
            organization=actor, sharing_domain_id=ctx["sharing_domain_id"])
        places = [p["label"] for p in place_public.project_links(ctx["sharing_domain_id"], links)]
    _, _, link, field = tags.CASES["organization"][:4]
    names = list(link.objects.filter(**{field:actor.pk}, tag__sharing_domain_id=ctx["sharing_domain_id"])
                 .order_by("tag_id").values_list("tag__name", flat=True))
    return {"revision": _hash([result, places, names]), "people":result, "tag_names":names}


def write(ctx, data):
    profiles.enabled(ctx["sharing_domain_id"])
    contacts.enabled(ctx["sharing_domain_id"])
    op = contacts._operation_id(data["operation_id"])
    rows = data.get("actor_contacts", [])
    values = data["values"]
    if (ctx.get("entity_type") != "organization" or type(data["confirmed_public"]) is not bool
            or not isinstance(rows, list) or len(rows) > 100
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
        if "is_published" in values:
            basis = publication_basis(ctx, actor)
            if not basis or data.get("publication_revision") != basis["revision"]:
                raise profiles.ManagedProfileError("STALE_REVISION")
        if not rows:
            return profiles._write_profile_locked(
                data["revision"], op, values, data["note_patch"], data["tag_patch"],
                data["confirmed_public"], ctx,
            )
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
        result = profiles._write_profile_locked(
            data["revision"], op, values, data["note_patch"], data["tag_patch"],
            data["confirmed_public"], ctx, completing_contact=True,
        )
        return result or {"saved":True, "operation_id":str(op), "revision":data["revision"]}
