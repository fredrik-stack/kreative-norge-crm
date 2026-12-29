"""Small inactive canonical creation/matching/own-assignment contract."""
from uuid import UUID
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from crm.models import (Organization,Person,OrganizationTenantAssignment,PersonTenantAssignment,
    OrganizationImageHome,CanonicalAssignmentAudit,SharingDomainAuthority,Tenant,TenantMembership)
from crm.services import image_home as homes,canonical_writer as core,shared_editorial_tags as locks,sharing_access as access

class AssignmentError(Exception):pass


def _context(ctx,capability):
    homes.enabled()
    _,decision=locks.lock_context(ctx,capability,False)
    if not SharingDomainAuthority.objects.filter(sharing_domain_id=ctx['sharing_domain_id']).exists():raise AssignmentError('AUTHORITY_REQUIRED')
    return decision


def _match_rows(*,entity_type,tenant_id,sharing_domain_id):
    """Minimal Editor projection. Caller must authorize SHARED_MATCH first."""
    model=Organization if entity_type=='organization' else Person
    name='name' if model is Organization else 'full_name'
    columns=['id',name,'canonical_write_stamp']+(['org_number'] if model is Organization else [])
    rows=model.objects.filter(sharing_domain_id=sharing_domain_id)
    if model is Organization:
        from .organization_archive import unavailable_ids
        rows=rows.exclude(pk__in=unavailable_ids(tenant_id))
    return rows.only(*columns).order_by(name,'pk')


def match_existing(*,query,entity_type='organization',**ctx):
    if entity_type not in ('organization','person') or not isinstance(query,str) or not 2<=len(query.strip())<=255:raise AssignmentError('INVALID_QUERY')
    with core._boundary():
        _context(ctx,access.Capability.SHARED_MATCH)
        name='name' if entity_type=='organization' else 'full_name'
        # Deliberately no private fields, assignment counts or provider matching.
        rows=_match_rows(entity_type=entity_type,tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'])
        rows=rows.filter(**{name+'__icontains':query.strip()})[:50]
        return [{'id':r.pk,'name':getattr(r,name),'org_number':r.org_number if entity_type=='organization' else None,'write_stamp':str(r.canonical_write_stamp)} for r in rows]


def add_to_own_tenant(*,entity_type,entity_id,expected_stamp,operation_id,**ctx):
    operation_id=locks.operation_uuid(operation_id)
    if entity_type not in ('organization','person') or type(entity_id) is not int or entity_id<=0:raise AssignmentError('INVALID_SCOPE')
    try:expected_stamp=UUID(str(expected_stamp))
    except ValueError:raise AssignmentError('INVALID_REVISION') from None
    with core._boundary():
        return _add_to_own_tenant_locked(entity_type, entity_id, expected_stamp, operation_id, ctx)


def _add_to_own_tenant_locked(entity_type, entity_id, expected_stamp, operation_id, ctx):
    _context(ctx,access.Capability.SHARED_MATCH)
    decision=access.assess_access(**ctx,capability=access.Capability.ADD_TO_OWN_TENANT,entity_type=entity_type,entity_id=entity_id)
    if not decision.allowed:raise AssignmentError(decision.code)
    model,assignment,field= (Organization,OrganizationTenantAssignment,'organization_id') if entity_type=='organization' else (Person,PersonTenantAssignment,'person_id')
    entity=model.objects.select_for_update().only('pk','sharing_domain_id','canonical_write_stamp').filter(pk=entity_id,sharing_domain_id=ctx['sharing_domain_id']).first()
    if not entity:raise AssignmentError('INVALID_SCOPE')
    if entity.canonical_write_stamp!=expected_stamp:raise AssignmentError('STALE_REVISION')
    if CanonicalAssignmentAudit.objects.filter(operation_id=operation_id).exists():raise AssignmentError('OPERATION_ALREADY_COMMITTED')
    if assignment.objects.filter(tenant_id=ctx['tenant_id'],**{field:entity_id}).exists():raise AssignmentError('ALREADY_ASSIGNED')
    if entity_type=='organization':homes._home(entity)
    row=assignment(tenant_id=ctx['tenant_id'],**{field:entity_id})
    models.QuerySet(model=assignment).bulk_create([row])
    CanonicalAssignmentAudit.objects.create(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=row.pk,sharing_domain_id=ctx['sharing_domain_id'],agreement_id=decision.agreement_id,entity_type=entity_type,entity_id=entity_id,action='add_to_own_tenant',tenant_ids=[ctx['tenant_id']],expected_write_stamp=expected_stamp,occurred_at=timezone.now())
    homes._flush_constraints()
    return {'entity_type':entity_type,'entity_id':entity_id,'assignment_id':row.pk}


def create_organization(*,values,tenant_ids,home_tenant_id,operation_id,**ctx):
    operation_id=locks.operation_uuid(operation_id)
    if type(values) is not dict or set(values)-{'name','description','email'} or not isinstance(values.get('name'),str) or not values['name'].strip():raise AssignmentError('INVALID_FIELDS')
    if not isinstance(tenant_ids,list) or not tenant_ids or any(type(t) is not int or t<=0 for t in tenant_ids) or len(set(tenant_ids))!=len(tenant_ids) or ctx.get('tenant_id') not in tenant_ids:raise AssignmentError('INVALID_TENANT_SCOPE')
    if len(tenant_ids)==1:
        if home_tenant_id not in (None,tenant_ids[0]):raise AssignmentError('INVALID_IMAGE_HOME')
        home_tenant_id=tenant_ids[0]
    elif type(home_tenant_id) is not int or home_tenant_id not in tenant_ids:raise AssignmentError('EXPLICIT_IMAGE_HOME_REQUIRED')
    try:
        for name,value in values.items():
            if value is not None and not isinstance(value,str):raise ValidationError('Invalid type')
            Organization._meta.get_field(name).clean(value,None)
    except ValidationError:raise AssignmentError('INVALID_VALUES') from None
    with core._boundary():
        return _create_organization_locked(values, tenant_ids, home_tenant_id, operation_id, ctx)


def _create_organization_locked(values, tenant_ids, home_tenant_id, operation_id, ctx, *, matching_number=None):
    decision=_context(ctx,access.Capability.CREATE_SHARED_ORGANIZATION)
    if CanonicalAssignmentAudit.objects.filter(operation_id=operation_id).exists():raise AssignmentError('OPERATION_ALREADY_COMMITTED')
    # Platform status only narrows multi-assignment creation. Every selected
    # tenant still requires the actor's explicit editor membership/acceptance.
    if len(tenant_ids)>1 and not get_user_model().objects.filter(pk=ctx['user_id'],is_active=True,is_staff=True,is_superuser=True).exists():raise AssignmentError('MULTI_ASSIGNMENT_OPERATOR_REQUIRED')
    for tenant_id in sorted(tenant_ids):
        locks.lock_context({**ctx,'tenant_id':tenant_id},access.Capability.CREATE_SHARED_ORGANIZATION,False)
    from .organization_archive import archived_match
    # Managed creation and Import set the number through a later writer
    # in the same transaction. Include it in the identity check here too.
    if archived_match(ctx["tenant_id"], values["name"], matching_number or values.get("org_number")):
        raise AssignmentError("ARCHIVED_MATCH")
    entity=Organization(tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],is_published=False,**values)
    models.QuerySet(model=Organization).bulk_create([entity])
    rows=[OrganizationTenantAssignment(tenant_id=t,organization_id=entity.pk) for t in sorted(tenant_ids)]
    models.QuerySet(model=OrganizationTenantAssignment).bulk_create(rows)
    own=next(a for a in rows if a.tenant_id==ctx['tenant_id']);chosen=next(a for a in rows if a.tenant_id==home_tenant_id)
    CanonicalAssignmentAudit.objects.create(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=own.pk,sharing_domain_id=ctx['sharing_domain_id'],agreement_id=decision.agreement_id,entity_type='organization',entity_id=entity.pk,action='create_organization',tenant_ids=sorted(tenant_ids),home_assignment_id=chosen.pk,occurred_at=timezone.now())
    chosen.tenant=Tenant.objects.get(pk=home_tenant_id)
    home=OrganizationImageHome.objects.create(organization=entity,assignment=chosen,revision=1)
    homes._record({**ctx,'entity_type':'organization','entity_id':entity.pk,'assignment_id':own.pk},decision,operation_id=operation_id,action='create',home=home)
    homes._flush_constraints()
    return {'entity_id':entity.pk,'assignment_id':own.pk,'home':homes.asdict(homes.revision(home))}


def read_operation(*,operation_id,**ctx):
    operation_id=locks.operation_uuid(operation_id)
    with core._boundary():
        _context(ctx,access.Capability.SHARED_MATCH)
        row=CanonicalAssignmentAudit.objects.filter(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id']).first()
        return {'committed':row is not None,'entity_type':row.entity_type if row else None,'entity_id':row.entity_id if row else None,'assignment_id':row.assignment_id if row else None}
