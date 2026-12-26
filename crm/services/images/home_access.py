"""Typed private image bridge. A ContextVar is only a locked call scope, not a grant."""
from contextvars import ContextVar
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4
from django.core.exceptions import PermissionDenied
from django.db import connection,transaction
from django.utils import timezone
from crm.models import Organization,OrganizationImageSelection,Tenant,TenantMembership,ManagedImageWriteAudit
from crm.services import canonical_writer as core,shared_editorial_tags as locks,sharing_access as access,managed_profiles as profiles,image_home as homes

_scope=ContextVar('managed_private_image_operation',default=None)
ACTIONS={'approve':'approve','complete':'complete','fallback':'fallback','restore':'restore','takedown':'takedown'}
PRIVATE_READ_ACTIONS=frozenset({'state','rendition-preview','active-preview'})
PREPARATORY_ACTIONS=frozenset({'state','discover','legacy-candidates','search-context','brave-search','url-candidate','candidate-preview','process','upload-process','rendition-preview','active-preview'})

@dataclass(frozen=True)
class ImageScope:
    ctx:dict
    operation_id:object
    entity:object
    decision:object
    capability:object
    home_revision:int
    action:str
    target_tenant_id:int
    previous_selection_id:int|None
    previous_selection_revision:int


def current():return _scope.get()


def managed_tenant(tenant_id):
    return Tenant.objects.filter(pk=tenant_id,sharing_domain__sharingdomainauthority__isnull=False).exists()


def require_image_operation(tenant_id,roles,*,actor=None):
    """Only image services use this bridge; generic legacy access stays denied."""
    scope=current()
    if scope is None:
        from crm.tenant_access import require_tenant_operation
        return require_tenant_operation(tenant_id,roles) if actor is None else require_tenant_operation(tenant_id,roles,actor=actor)
    actor=actor or scope.entity._image_actor
    if (tenant_id!=scope.target_tenant_id or getattr(actor,'pk',None)!=scope.ctx['user_id']
            or not TenantMembership.objects.filter(user_id=scope.ctx['user_id'],tenant_id=scope.ctx['tenant_id'],is_active=True,role__in=roles).exists()):
        raise PermissionDenied('Image operation requires exact current home authorization.')
    fresh=access.assess_access(**scope.ctx,capability=scope.capability)
    if not fresh.allowed:raise PermissionDenied('Image authorization is no longer current.')


def image_scope_required(tenant_id,roles,*,actor):
    if current() is not None or managed_tenant(tenant_id):
        require_image_operation(tenant_id,roles,actor=actor)
        return True
    return False


def scoped_organization(tenant_id,organization_id,*,formal_takedown=False):
    scope=current()
    if scope is not None:
        if tenant_id!=scope.target_tenant_id or organization_id!=scope.entity.pk:
            raise PermissionDenied('Image object scope does not match.')
        require_image_operation(tenant_id,access.READERS if scope.capability==access.Capability.READ_IMAGE_HOME else access.EDITORS,actor=scope.entity._image_actor)
        return scope.entity
    if managed_tenant(tenant_id):raise PermissionDenied('Managed image operation required.')
    from crm.services.organization_archive import archived_ids
    if not formal_takedown and archived_ids(tenant_id).filter(organization_id=organization_id).exists():
        raise PermissionDenied("Archived actor")
    return None


@contextmanager
def boundary(*,action,actor,tenant_id,organization_id,operation_id=None):
    if action not in PREPARATORY_ACTIONS|ACTIONS.keys() or current() is not None:raise PermissionDenied('Unsupported image operation.')
    operation_id=locks.operation_uuid(str(operation_id or uuid4()))
    tenant=Tenant.objects.only('sharing_domain_id').filter(pk=tenant_id).first()
    if tenant is None or tenant.sharing_domain_id is None:raise PermissionDenied('Image domain missing.')
    ctx={'user_id':getattr(actor,'pk',None),'tenant_id':tenant_id,'sharing_domain_id':tenant.sharing_domain_id,'entity_type':'organization','entity_id':organization_id}
    from crm.models import OrganizationTenantAssignment
    ctx['assignment_id']=OrganizationTenantAssignment.objects.filter(tenant_id=tenant_id,organization_id=organization_id).values_list('pk',flat=True).first()
    with core._boundary():
        with _boundary_locked(action, actor, tenant_id, organization_id, operation_id, ctx) as scope:
            yield scope


@contextmanager
def _boundary_locked(action, actor, tenant_id, organization_id, operation_id, ctx):
    profiles.enabled(ctx['sharing_domain_id'])
    capability=access.Capability.FORMAL_IMAGE_TAKEDOWN if action=='takedown' else access.Capability.READ_IMAGE_HOME if action in PRIVATE_READ_ACTIONS else access.Capability.WRITE_IMAGE_HOME
    entity,decision=locks.lock_context(ctx,capability)
    home=homes._home(entity)
    entity._image_actor=actor
    active=OrganizationImageSelection.objects.select_for_update().filter(organization_id=organization_id,status='active').only('pk','tenant_id','revision').first()
    if action=='complete':
        from .publication import _has_actor_image_approval
        if active is None or active.tenant_id!=tenant_id or not _has_actor_image_approval(active):raise PermissionDenied('Current actor-image approval required.')
    target_tenant=tenant_id
    if action=='takedown' and (active is None or active.tenant_id!=tenant_id):raise PermissionDenied('Formal safety action requires its historical tenant scope.')
    if action=='takedown' and not TenantMembership.objects.filter(user_id=ctx['user_id'],tenant_id=tenant_id,is_active=True,role__in=('superadmin','gruppeadmin')).exists():raise PermissionDenied('Formal takedown requires the existing administrative image role.')
    scope=ImageScope(ctx,operation_id,entity,decision,capability,home.revision,action,target_tenant,active.pk if active else None,active.revision if active else 0)
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('crm.image_operation_id',%s,true),set_config('crm.image_action',%s,true)",[str(operation_id),ACTIONS.get(action,action)])
    token=_scope.set(scope)
    try:
        yield scope
        if not transaction.get_rollback():
            fresh=access.assess_access(**ctx,capability=capability)
            if not fresh.allowed:raise PermissionDenied('Image authorization expired before commit.')
    finally:_scope.reset(token)


def record_success(scope,*,operation_id=None):
    """Called after a supported canonical image command, before the same COMMIT."""
    if scope is not current() or scope.action not in ACTIONS or (operation_id is not None and operation_id!=scope.operation_id):raise PermissionDenied('Image write scope missing.')
    row=OrganizationImageSelection.objects.filter(organization_id=scope.entity.pk,status='active').first()
    if row is None:raise PermissionDenied('Image command produced no current selection.')
    release=row.public_releases.first()
    denied_release=None
    if scope.action=='takedown':
        from crm.models import ImageReviewEvent
        event=ImageReviewEvent.objects.filter(selection_id=row.pk,event_type='formal_takedown').order_by('-pk').first()
        denied_release=event.release_id_snapshot if event else None
    ManagedImageWriteAudit.objects.create(operation_id=scope.operation_id,actor_id=scope.ctx['user_id'],tenant_id=scope.ctx['tenant_id'],assignment_id=scope.ctx['assignment_id'],sharing_domain_id=scope.ctx['sharing_domain_id'],agreement_id=scope.decision.agreement_id,organization_id=scope.entity.pk,home_revision=scope.home_revision,action=ACTIONS[scope.action],target_tenant_id=scope.target_tenant_id,previous_selection_id=scope.previous_selection_id,selection_id=row.pk,selection_revision=row.revision,release_id=denied_release or (release.release_id if release else None),occurred_at=timezone.now())
    with connection.cursor() as cursor:cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
