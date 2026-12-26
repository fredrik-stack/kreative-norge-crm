"""Per-office working set. Never remove assignments, image history or person rows."""
from contextlib import contextmanager
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.db.models.deletion import Collector, ProtectedError
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from crm.models import (Organization, OrganizationArchiveEvent, OrganizationImageHome,
                        OrganizationImageRelease, OrganizationImageSelection, OrganizationPerson,
                        OrganizationTenantAssignment, SharingDomain, SharingDomainAuthority,
                        Tenant, TenantMembership)
from crm.permissions import DELETE_ROLES, WRITE_ROLES, get_user_tenant_role
from crm.services import canonical_writer, managed_profiles, shared_editorial_tags, sharing_access
from crm.services.domain_backfill import _hash


class ArchiveConflict(Exception):
    pass


def current_archives():
    newer = OrganizationArchiveEvent.objects.filter(
        organization_id=OuterRef("organization_id"), tenant_id=OuterRef("tenant_id"), pk__gt=OuterRef("pk")
    )
    return OrganizationArchiveEvent.objects.filter(~Exists(newer), archived=True)


def archived_ids(tenant_id):
    return current_archives().filter(tenant_id=tenant_id).values("organization_id")


def visible_assignments():
    hidden = current_archives().filter(organization_id=OuterRef("organization_id"), tenant_id=OuterRef("tenant_id"))
    return OrganizationTenantAssignment.objects.filter(~Exists(hidden))


def unavailable_ids(tenant_id):
    """Hide own archived records and entirely archived actors from shared matches."""
    return current_archives().filter(
        Q(tenant_id=tenant_id) | ~Q(organization_id__in=visible_assignments().values("organization_id"))
    ).values("organization_id")


def archived_match(tenant_id, name, org_number=None):
    """A hidden match prevents silent duplication. Never disclose its identity."""
    from crm.services.import_v2.matching import normalized_name
    tenant = Tenant.objects.only("sharing_domain_id").get(pk=tenant_id)
    scope = Q(tenant_id=tenant_id)
    if tenant.sharing_domain_id is not None:
        scope |= Q(sharing_domain_id=tenant.sharing_domain_id)
    actors = Organization.objects.filter(scope, pk__in=unavailable_ids(tenant_id))
    name = normalized_name(name)
    number = "".join((org_number or "").split()).replace(".", "")
    for previous_name, previous_number in actors.values_list("name", "org_number"):
        if number and previous_number:
            if number == "".join(previous_number.split()).replace(".", ""):
                return True
        elif name and name == normalized_name(previous_name):
            return True
    return False


@contextmanager
def locked_office(user, tenant_id):
    domain = Tenant.objects.filter(pk=tenant_id).values_list("sharing_domain_id", flat=True).first()
    shared = bool(domain and SharingDomainAuthority.objects.filter(sharing_domain_id=domain).exists())
    with canonical_writer._boundary() if shared else transaction.atomic():
        if shared:
            managed_profiles.enabled(domain)
            ctx = dict(user_id=user.pk, tenant_id=tenant_id, sharing_domain_id=domain)
            shared_editorial_tags.lock_context(ctx, sharing_access.Capability.SHARED_MATCH, False)
        else:
            # Fence a concurrent authority change and check the authenticated user again.
            if domain:
                SharingDomain.objects.select_for_update().get(pk=domain)
            tenant = Tenant.objects.select_for_update().filter(pk=tenant_id).first()
            if not tenant:
                raise NotFound()
            if (tenant.sharing_domain_id != domain or
                    SharingDomainAuthority.objects.filter(sharing_domain_id=domain).exists()):
                raise ArchiveConflict()
            user = get_user_model().objects.select_for_update().filter(pk=user.pk, is_active=True).first()
            if not user:
                raise PermissionDenied()
            list(TenantMembership.objects.select_for_update().filter(user=user, tenant_id=tenant_id))
            ctx = None
        role = get_user_tenant_role(user, tenant_id)
        if role not in WRITE_ROLES:
            raise PermissionDenied()
        yield ctx, role


def archived_list(user, tenant_id):
    with locked_office(user, tenant_id) as (ctx, _):
        qs = Organization.objects.filter(pk__in=archived_ids(tenant_id))
        if ctx:
            qs = qs.filter(sharing_domain_id=ctx["sharing_domain_id"], tenant_assignments__tenant_id=tenant_id)
        else:
            qs = qs.filter(tenant_id=tenant_id)
        return list(qs.order_by("name", "pk").values("id", "name"))


def _impact(actor, tenant_id, role, ctx):
    assignments = list(OrganizationTenantAssignment.objects.select_for_update().filter(
        organization=actor).order_by("pk").values_list("tenant_id", "pk"))
    office = dict(assignments)
    if ctx:
        assignment = office.get(tenant_id)
        if assignment is None or actor.sharing_domain_id != ctx["sharing_domain_id"]:
            raise NotFound()
        ctx.update(entity_type="organization", entity_id=actor.pk, assignment_id=assignment)
    elif actor.tenant_id != tenant_id:
        raise NotFound()
    history = list(OrganizationArchiveEvent.objects.filter(organization=actor)
                   .order_by("-pk").values_list("tenant_id", "pk", "archived"))
    hidden = set(current_archives().filter(organization=actor).values_list("tenant_id", flat=True))
    archived = tenant_id in hidden
    other_active = bool(set(office) - hidden - {tenant_id})
    edges = list(OrganizationPerson.objects.select_for_update().filter(organization=actor).order_by("pk")
                 .values_list("pk", "person_id", "status", "publish_person"))
    images = list(OrganizationImageSelection.objects.select_for_update().filter(organization=actor)
                  .order_by("pk").values_list("pk", "revision", "status"))
    releases = OrganizationImageRelease.objects.filter(organization=actor).count()
    home = OrganizationImageHome.objects.select_for_update().filter(organization=actor).values_list(
        "assignment_id", "revision").first()
    can_delete = not (ctx or assignments or actor.sharing_domain_id or images or releases or history)
    if can_delete:
        try:
            Collector(using=actor._state.db).collect([actor])
        except ProtectedError:
            can_delete = False
    result = dict(id=actor.pk, name=actor.name, archived=archived, published=actor.is_published,
                  contacts=len(edges), other_active=other_active, has_images=bool(images),
                  protected_assignment=bool(assignments), protected_release=bool(releases),
                  can_delete=can_delete and role in DELETE_ROLES)
    result["basis"] = _hash(dict(impact=result, office=tenant_id, scope=ctx,
                                 updated=actor.updated_at.isoformat(), stamp=str(actor.canonical_write_stamp),
                                 assignments=assignments, edges=edges, images=images, history=history,
                                 releases=releases, home=home))
    return result


def inspect_or_apply(user, tenant_id, actor_id, payload=None):
    with locked_office(user, tenant_id) as (ctx, role):
        actors = Organization.objects.select_for_update()
        if ctx:
            actors = actors.filter(sharing_domain_id=ctx["sharing_domain_id"],
                                   tenant_assignments__tenant_id=tenant_id)
        else:
            actors = actors.filter(tenant_id=tenant_id)
        actor = actors.filter(pk=actor_id).first()
        if not actor:
            raise NotFound()
        impact = _impact(actor, tenant_id, role, ctx)
        if payload is None:
            return impact
        if (not isinstance(payload, dict) or set(payload) != {"basis", "operation_id", "action", "confirmed"}
                or payload["confirmed"] is not True or payload["action"] not in ("archive", "restore", "delete")):
            raise ValidationError("Bekreft hva som skal skje med aktøren.")
        try:
            operation_id = UUID(str(payload["operation_id"]))
        except ValueError:
            raise ValidationError("Ugyldig operasjons-ID.") from None
        archive = payload["action"] == "archive"
        receipt = OrganizationArchiveEvent.objects.filter(operation_id=operation_id).first()
        if receipt:
            if (receipt.organization_id == actor.pk and receipt.tenant_id == tenant_id and
                    receipt.actor_id == user.pk and receipt.basis == payload["basis"] and
                    payload["action"] != "delete" and receipt.archived == archive):
                return {"archived": impact["archived"], "replayed": True}
            raise ArchiveConflict()
        if impact["basis"] != payload["basis"]:
            raise ArchiveConflict()
        if payload["action"] == "delete":
            if not impact["can_delete"]:
                raise ArchiveConflict()
            try:
                actor.delete()
            except ProtectedError:
                raise ArchiveConflict() from None
            return {"deleted": True}
        if impact["archived"] == archive:
            raise ArchiveConflict()
        unpublish = archive and actor.is_published and not impact["other_active"]
        if unpublish:
            if ctx:
                revision = managed_profiles._token(managed_profiles._snapshot(actor, ctx))
                managed_profiles._write_profile_locked(
                    revision, operation_id, {"is_published": False}, None, None, True, ctx
                )
            else:
                actor.is_published = False
                actor.save(update_fields=["is_published", "updated_at"])
        if ctx:
            decision = sharing_access.assess_access(
                **{k: ctx[k] for k in ("tenant_id", "sharing_domain_id", "user_id")},
                capability=sharing_access.Capability.SHARED_MATCH)
            if not decision.allowed:
                raise PermissionDenied()
        OrganizationArchiveEvent.objects.create(
            organization=actor, tenant_id=tenant_id, actor=user, basis=impact["basis"],
            operation_id=operation_id, archived=archive, unpublished=unpublish,
        )
        return {"archived": archive, "unpublished": unpublish}
