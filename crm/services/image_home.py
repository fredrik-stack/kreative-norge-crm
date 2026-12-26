"""Explicit future image-write ownership; never re-associate historical images."""
import re
from dataclasses import dataclass,asdict
from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from crm.models import OrganizationImageHome,ImageHomeAudit,OrganizationTenantAssignment,SharingDomainAuthority
from crm.services import canonical_writer as core,shared_editorial_tags as locks,sharing_access as access

class ImageHomeError(Exception):pass

@dataclass(frozen=True)
class HomeRevision:
    organization_id:int
    assignment_id:int
    tenant_id:int
    revision:int


def enabled():
    if not all(getattr(settings,n) is True for n in ('STRICT_TENANT_ACCESS_ENABLED','SHARING_ACCESS_ENABLED','CANONICAL_WRITER_ENABLED')):
        raise ImageHomeError('IMAGE_HOME_DISABLED')


def _scope(ctx):
    enabled()
    if ctx.get('entity_type')!='organization':raise ImageHomeError('INVALID_SCOPE')
    return locks.lock_context(ctx,access.Capability.TRANSFER_IMAGE_HOME)


def _managed(domain):
    return SharingDomainAuthority.objects.filter(sharing_domain_id=domain).exists()


def _home(entity):
    row=OrganizationImageHome.objects.select_for_update().select_related('assignment__tenant').filter(organization_id=entity.pk).first()
    if not row or row.assignment.organization_id!=entity.pk or row.assignment.tenant.sharing_domain_id!=entity.sharing_domain_id:
        raise ImageHomeError('INVALID_IMAGE_HOME')
    return row


def revision(row):
    return HomeRevision(row.organization_id,row.assignment_id,row.assignment.tenant_id,row.revision)


def parse_revision(value):
    if not isinstance(value,dict) or set(value)!={'organization_id','assignment_id','tenant_id','revision'} or any(type(v) is not int or v<=0 for v in value.values()):raise ImageHomeError('INVALID_REVISION')
    return HomeRevision(**value)


def _record(ctx,decision,*,operation_id,action,home,previous=None,approval_reference='',code_baseline='',confirmed=False):
    ImageHomeAudit.objects.create(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=ctx['assignment_id'],sharing_domain_id=ctx['sharing_domain_id'],agreement_id=decision.agreement_id,organization_id=ctx['entity_id'],previous_home_assignment_id=previous.assignment_id if previous else None,home_assignment_id=home.assignment_id,home_tenant_id=home.assignment.tenant_id,previous_revision=previous.revision if previous else 0,revision=home.revision,action=action,confirmed=confirmed,approval_reference=approval_reference,code_baseline=code_baseline,occurred_at=timezone.now())


def establish_legacy_home(*,expected_stamp,operation_id,approval_reference,code_baseline,**ctx):
    """Operator-only initial metadata. A later separately authorized data window."""
    operation_id=locks.operation_uuid(operation_id)
    if not isinstance(approval_reference,str) or not approval_reference.strip() or len(approval_reference)>200 or not re.fullmatch('[0-9a-f]{40}',code_baseline or ''):raise ImageHomeError('EXPLICIT_BACKFILL_MANDATE_REQUIRED')
    try:expected_stamp=UUID(str(expected_stamp))
    except ValueError:raise ImageHomeError('INVALID_REVISION') from None
    with core._boundary():
        entity,decision=_scope(ctx)
        if _managed(ctx['sharing_domain_id']):raise ImageHomeError('BACKFILL_ALREADY_MANAGED')
        if not get_user_model().objects.filter(pk=ctx['user_id'],is_active=True,is_staff=True,is_superuser=True).exists():raise ImageHomeError('EXPLICIT_OPERATOR_REQUIRED')
        if entity.tenant_id!=ctx['tenant_id'] or entity.canonical_write_stamp!=expected_stamp:raise ImageHomeError('LEGACY_SCOPE_OR_REVISION_MISMATCH')
        if ImageHomeAudit.objects.filter(operation_id=operation_id).exists():raise ImageHomeError('OPERATION_ALREADY_COMMITTED')
        if OrganizationImageHome.objects.filter(organization_id=entity.pk).exists():raise ImageHomeError('IMAGE_HOME_ALREADY_EXISTS')
        assignment=OrganizationTenantAssignment.objects.select_for_update().select_related('tenant').get(pk=ctx['assignment_id'])
        home=OrganizationImageHome.objects.create(organization=entity,assignment=assignment,revision=1)
        _record(ctx,decision,operation_id=operation_id,action='establish',home=home,approval_reference=approval_reference,code_baseline=code_baseline)
        _flush_constraints()
        return asdict(revision(home))


def transfer_home(*,expected_revision,target_assignment_id,operation_id,confirmed,**ctx):
    operation_id=locks.operation_uuid(operation_id)
    expected=parse_revision(expected_revision)
    if type(target_assignment_id) is not int or target_assignment_id<=0:raise ImageHomeError('INVALID_ASSIGNMENT')
    if confirmed is not True:raise ImageHomeError('TRANSFER_CONFIRMATION_REQUIRED')
    with core._boundary():
        entity,decision=_scope(ctx)
        if not _managed(ctx['sharing_domain_id']):raise ImageHomeError('AUTHORITY_REQUIRED')
        home=_home(entity);before=revision(home)
        if expected!=before:raise ImageHomeError('STALE_REVISION')
        if ImageHomeAudit.objects.filter(operation_id=operation_id).exists():raise ImageHomeError('OPERATION_ALREADY_COMMITTED')
        from .organization_archive import visible_assignments
        target=visible_assignments().select_for_update().select_related('tenant').filter(pk=target_assignment_id,organization_id=entity.pk,tenant__sharing_domain_id=ctx['sharing_domain_id']).first()
        if target is None:raise ImageHomeError('INVALID_ASSIGNMENT')
        if target.pk==home.assignment_id:raise ImageHomeError('NO_CHANGES')
        home.assignment=target;home.revision+=1;home.save(update_fields=['assignment','revision'])
        _record(ctx,decision,operation_id=operation_id,action='transfer',home=home,previous=before,confirmed=True)
        _flush_constraints()
        return asdict(revision(home))


def home_context(**ctx):
    with core._boundary():
        entity,_=_scope(ctx)
        if not _managed(ctx['sharing_domain_id']):raise ImageHomeError('AUTHORITY_REQUIRED')
        home=_home(entity)
        from .organization_archive import visible_assignments
        targets=list(visible_assignments().filter(organization_id=entity.pk,tenant__sharing_domain_id=ctx['sharing_domain_id']).order_by('tenant__name','pk').values('id','tenant_id','tenant__name'))
        return {'revision':asdict(revision(home)),'home_tenant_name':home.assignment.tenant.name,'targets':[{'assignment_id':r['id'],'tenant_id':r['tenant_id'],'name':r['tenant__name']} for r in targets],'can_write_private_image':access.assess_access(**ctx,capability=access.Capability.WRITE_IMAGE_HOME).allowed}


def read_home_operation(*,operation_id,**ctx):
    operation_id=locks.operation_uuid(operation_id)
    with core._boundary():
        entity,_=_scope(ctx);home=OrganizationImageHome.objects.select_related('assignment').filter(organization_id=entity.pk).first()
        receipt=ImageHomeAudit.objects.filter(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=ctx['assignment_id'],sharing_domain_id=ctx['sharing_domain_id'],organization_id=entity.pk).first()
        return {'committed':receipt is not None,'current':bool(receipt and home and home.revision==receipt.revision and home.assignment_id==receipt.home_assignment_id)}


def _flush_constraints():
    from django.db import connection
    with connection.cursor() as cursor:cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
