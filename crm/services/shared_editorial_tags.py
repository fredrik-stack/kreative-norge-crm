"""Inactive service contracts. Legacy Editor/API/import/PUBLIC never call these.

The token detects legacy M2M changes too; it is not a grant or a claim that
legacy writers are synchronized. Activation requires their explicit cutover.
Callers bind user_id from authentication and tenant/domain from trusted routing;
never pass client payloads as authorization context.
"""
import uuid
from contextlib import contextmanager
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection,transaction,DatabaseError,InterfaceError
from django.utils.text import slugify
from django.db.models import Q,Max
from crm.models import (SharedEditorialTag,SharedOrganizationTag,SharedPersonTag,
    LegacyEditorialTagMapping,EditorialTagAudit,Organization,Person,InternalTag,
    OrganizationTenantAssignment,PersonTenantAssignment,SharingDomain,TenantMembership)
from crm.services import sharing_access as access
from crm.services.domain_backfill import _hash
from crm.services.editorial_tag_mapping import NEW_TABLES,PRIVATE_TABLES

class SharedTagError(Exception):pass
CASES={'organization':(Organization,OrganizationTenantAssignment,SharedOrganizationTag,'organization_id'),
       'person':(Person,PersonTenantAssignment,SharedPersonTag,'person_id')}


def enabled():
    if settings.SHARED_EDITORIAL_TAGS_ENABLED is not True or settings.SHARING_ACCESS_ENABLED is not True:
        raise SharedTagError('TAGS_DISABLED')


@contextmanager
def boundary():
    enabled()
    if connection.vendor!='postgresql' or connection.in_atomic_block or not connection.get_autocommit():
        raise SharedTagError('OUTER_TRANSACTION_UNSUPPORTED')
    try:
        with transaction.atomic(durable=True):
            with connection.cursor() as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
                c.execute("SET LOCAL lock_timeout='2s'");c.execute("SET LOCAL statement_timeout='30s'")
                # Freeze legacy join/identity changes, including raw M2M deletes.
                for table in sorted(NEW_TABLES|set(PRIVATE_TABLES)|{'crm_tag','crm_organization_tags','crm_person_tags'}):
                    c.execute(f'LOCK TABLE "{table}" IN SHARE ROW EXCLUSIVE MODE')
            yield
    except (DatabaseError,InterfaceError):
        raise SharedTagError('WRITE_OUTCOME_REQUIRES_READBACK') from None


def lock_context(ctx,capability,object_required=True):
    keys={'user_id','tenant_id','sharing_domain_id'}
    if object_required:keys|={'entity_type','entity_id','assignment_id'}
    if set(ctx)!=keys:raise SharedTagError('INVALID_CONTEXT')
    for name in ('user_id','tenant_id','sharing_domain_id'):
        if type(ctx.get(name)) is not int or ctx[name]<=0:raise SharedTagError('INVALID_CONTEXT')
    if not SharingDomain.objects.select_for_update().filter(pk=ctx['sharing_domain_id']).exists():raise SharedTagError('ACCESS_DENIED')
    if not get_user_model().objects.select_for_update().filter(pk=ctx['user_id']).exists():raise SharedTagError('ACCESS_DENIED')
    with connection.cursor() as c:c.execute('SELECT id FROM crm_tenant WHERE id=%s FOR SHARE',[ctx['tenant_id']])
    if not TenantMembership.objects.select_for_update().filter(user_id=ctx['user_id'],tenant_id=ctx['tenant_id']).exists():raise SharedTagError('ACCESS_DENIED')
    entity=None
    if object_required:
        if ctx.get('entity_type') not in CASES or any(type(ctx.get(k)) is not int or ctx[k]<=0 for k in ('entity_id','assignment_id')):
            raise SharedTagError('INVALID_SCOPE')
        model,assignment,_,field=CASES[ctx['entity_type']]
        columns=['id','tenant_id','sharing_domain_id','canonical_write_stamp']
        if model is Organization:columns.append('is_published')
        entity=model.objects.select_for_update().only(*columns).filter(pk=ctx['entity_id']).first()
        if not entity or not assignment.objects.select_for_update().filter(pk=ctx['assignment_id'],tenant_id=ctx['tenant_id'],**{field:entity.pk}).exists():raise SharedTagError('ACCESS_DENIED')
    elif any(ctx.get(k) is not None for k in ('entity_type','entity_id','assignment_id')):raise SharedTagError('INVALID_SCOPE')
    decision=access.assess_access(**ctx,capability=capability)
    if not decision.allowed:raise SharedTagError(decision.code)
    return entity,decision


def snapshot(entity,ctx):
    _,_,link,field=CASES[ctx['entity_type']]
    revision=EditorialTagAudit.objects.filter(entity_type=ctx['entity_type'],entity_id=entity.pk).filter(
        Q(tenant_id=ctx['tenant_id'])|Q(action__in=('set_shared_tags','set_published_shared_tags','set_profile_tags','set_published_profile_tags'))).aggregate(n=Max('pk'))['n'] or 0
    return {'audit_revision':revision,'entity_type':ctx['entity_type'],'entity_id':entity.pk,'tenant_id':ctx['tenant_id'],
        'domain':ctx['sharing_domain_id'],'stamp':str(entity.canonical_write_stamp),
        'published':getattr(entity,'is_published',False),
        'legacy':list(entity.tags.order_by('pk').values_list('id','tenant_id','name','slug')),
        'shared':list(link.objects.filter(**{field:entity.pk}).order_by('tag_id').values_list('tag_id',flat=True)),
        'private':list(entity.internal_tags.filter(tenant_id=ctx['tenant_id']).order_by('pk').values_list('id','name','slug'))}


def check_legacy_baseline(entity,ctx):
    """Copied links are historical. A later legacy edit requires reconciliation.

    Never replay deleted source links into shared state as an implicit retry.
    """
    current=list(entity.tags.order_by('pk').values('id','tenant_id','name','slug'))
    if not current:return _check_deleted_source_links(entity,ctx,[])
    mappings=list(LegacyEditorialTagMapping.objects.filter(source_id__in=[r['id'] for r in current]).select_related('batch'))
    if len(mappings)!=len(current):raise SharedTagError('LEGACY_TAG_STATE_REQUIRES_CUTOVER')
    by_source={m.source_id:m for m in mappings}
    for r in current:
        m=by_source[r['id']]
        if (r['tenant_id'],r['name'],r['slug'])!=(m.source_tenant_id,m.source_name,m.source_slug):raise SharedTagError('LEGACY_TAG_STATE_REQUIRES_CUTOVER')
    _check_deleted_source_links(entity,ctx,current)


def _check_deleted_source_links(entity,ctx,current):
    # All batches whose approved scope includes this entity's legacy tenant may
    # contain deleted legacy edges. Receipts are immutable, not live grants.
    from crm.models import EditorialTagMappingBatch
    expected=set();pk=entity.pk
    for batch in EditorialTagMappingBatch.objects.filter(receipt__plan__approval__domain__id=ctx['sharing_domain_id']):
        p=batch.receipt['plan']
        if entity.tenant_id in [t['id'] for t in p['approval']['tenants']]:
            expected.update(row[1] for row in p['links'][ctx['entity_type']] if row[0]==pk)
    if expected!={r['id'] for r in current}:raise SharedTagError('LEGACY_TAG_STATE_REQUIRES_CUTOVER')


def get_revision(*,capability,**ctx):
    if capability not in (access.Capability.EDIT_SHARED_CORE,access.Capability.EDIT_PUBLISHED_CORE,access.Capability.WRITE_PRIVATE_OVERLAY):raise SharedTagError('INVALID_CAPABILITY')
    with boundary():
        entity,_=lock_context(ctx,capability)
        if capability!=access.Capability.WRITE_PRIVATE_OVERLAY:check_legacy_baseline(entity,ctx)
        return _hash(snapshot(entity,ctx))


def reserve_audit_id():
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval(pg_get_serial_sequence('crm_editorialtagaudit','id'))")
        return cursor.fetchone()[0]


def audit(ctx,decision,action,entity_type,entity_id,before='',after='',audit_id=None,operation_id=None):
    # This final statement is also a clock-dependent authorization fence. Domain,
    # user, membership and assignment remain locked against concurrent revocation.
    enabled()
    values=[audit_id or reserve_audit_id(),ctx['user_id'],ctx['sharing_domain_id'],ctx['tenant_id'],ctx.get('assignment_id'),decision.agreement_id,
        entity_type,entity_id,action,before,after,operation_id or uuid.uuid4()]
    with connection.cursor() as c:
        c.execute('''INSERT INTO crm_editorialtagaudit
            (id,actor_id,sharing_domain_id,tenant_id,assignment_id,agreement_id,entity_type,entity_id,action,before_token,after_token,operation_id,occurred_at)
            SELECT %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,statement_timestamp()
            WHERE %s=(SELECT id FROM crm_sharingagreement WHERE sharing_domain_id=%s AND effective_at<=statement_timestamp() ORDER BY effective_at DESC LIMIT 1)
            RETURNING id''',values+[decision.agreement_id,ctx['sharing_domain_id']])
        if c.fetchone() is None:raise SharedTagError('STALE_AUTHORIZATION')


def read_catalog(**ctx):
    with boundary():
        lock_context(ctx,access.Capability.SHARED_MATCH,False)
        return [dict(row,kind='shared_editorial') for row in SharedEditorialTag.objects.filter(sharing_domain_id=ctx['sharing_domain_id']).order_by('name','pk').values('id','name','slug')]


def read_internal_catalog(**ctx):
    with boundary():
        lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        return [dict(row,kind='internal') for row in InternalTag.objects.filter(tenant_id=ctx['tenant_id']).order_by('name','pk').values('id','name','slug')]


def read_profile_tags(**ctx):
    """Assigned readers get typed selections and an opaque stale token, no grant."""
    with boundary():
        entity,_=lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        check_legacy_baseline(entity,ctx)
        _,_,link,field=CASES[ctx['entity_type']]
        ids=link.objects.filter(**{field:entity.pk}).values_list('tag_id',flat=True)
        return {
            'shared':[dict(row,kind='shared_editorial') for row in SharedEditorialTag.objects.filter(
                pk__in=ids,sharing_domain_id=ctx['sharing_domain_id']).order_by('name','pk').values('id','name','slug')],
            'internal':[dict(row,kind='internal') for row in entity.internal_tags.filter(
                tenant_id=ctx['tenant_id']).order_by('name','pk').values('id','name','slug')],
            'revision':_hash(snapshot(entity,ctx)),
        }


def create_shared_tag(*,name,**ctx):
    with boundary():
        _,decision=lock_context(ctx,access.Capability.CREATE_SHARED_TAG,False)
        if not isinstance(name,str) or not name.strip() or len(name)>64:raise SharedTagError('INVALID_NAME')
        existing=SharedEditorialTag.objects.filter(sharing_domain_id=ctx['sharing_domain_id'],name=name).first()
        if existing:return existing.pk
        base=slugify(name) or 'tag';slug=base;number=2
        while SharedEditorialTag.objects.filter(sharing_domain_id=ctx['sharing_domain_id'],slug=slug).exists():
            slug=base[:72]+'-'+str(number);number+=1
        tag=SharedEditorialTag.objects.create(sharing_domain_id=ctx['sharing_domain_id'],name=name,slug=slug)
        audit(ctx,decision,'create_shared_tag','tag',tag.pk)
        return tag.pk


def replace_tags(*,expected_revision,tag_ids=None,internal_names=None,capability,**ctx):
    private=internal_names is not None
    if (private and tag_ids is not None) or (not private and tag_ids is None):raise SharedTagError('INVALID_FIELDS')
    allowed=(access.Capability.WRITE_PRIVATE_OVERLAY,) if private else (access.Capability.EDIT_SHARED_CORE,access.Capability.EDIT_PUBLISHED_CORE)
    if capability not in allowed:raise SharedTagError('INVALID_CAPABILITY')
    with boundary():
        entity,decision=lock_context(ctx,capability)
        if not private:check_legacy_baseline(entity,ctx)
        before=_hash(snapshot(entity,ctx))
        if type(expected_revision) is not str or before!=expected_revision:raise SharedTagError('STALE_REVISION')
        if private:
            if not isinstance(internal_names,list) or any(not isinstance(n,str) or not n.strip() or len(n)>64 for n in internal_names) or len(set(internal_names))!=len(internal_names):raise SharedTagError('INVALID_NAMES')
            tags=[InternalTag.objects.get_or_create(tenant_id=ctx['tenant_id'],name=n)[0] for n in internal_names]
            through=entity.internal_tags.through;field=ctx['entity_type']+'_id'
            through.objects.filter(**{field:entity.pk,'internaltag__tenant_id':ctx['tenant_id']}).delete()
            for tag in tags:through.objects.get_or_create(**{field:entity.pk,'internaltag_id':tag.pk})
        else:
            if not isinstance(tag_ids,list) or any(type(i) is not int or i<=0 for i in tag_ids) or len(set(tag_ids))!=len(tag_ids):raise SharedTagError('INVALID_TAGS')
            if SharedEditorialTag.objects.filter(pk__in=tag_ids,sharing_domain_id=ctx['sharing_domain_id']).count()!=len(tag_ids):raise SharedTagError('TAG_SCOPE_DENIED')
            _,_,link,field=CASES[ctx['entity_type']]
            link.objects.filter(**{field:entity.pk}).delete()
            for tag_id in tag_ids:link.objects.create(**{field:entity.pk,'tag_id':tag_id})
        after=_hash(snapshot(entity,ctx))
        if after==before:raise SharedTagError('NO_CHANGES')
        audit_id=reserve_audit_id();state=snapshot(entity,ctx);state['audit_revision']=audit_id;after=_hash(state)
        audit(ctx,decision,'set_internal_tags' if private else ('set_published_shared_tags' if getattr(entity,'is_published',False) else 'set_shared_tags'),ctx['entity_type'],entity.pk,before,after,audit_id)
        return after


def public_shared_tags(organization):
    """Safe future projection; never wired into current PUBLIC compatibility."""
    if settings.SHARED_EDITORIAL_TAGS_ENABLED is not True or not organization.is_published or organization.sharing_domain_id is None:return []
    try:check_legacy_baseline(organization,{'entity_type':'organization','sharing_domain_id':organization.sharing_domain_id})
    except SharedTagError:return []
    return list(SharedEditorialTag.objects.filter(sharedorganizationtag__organization_id=organization.pk,
        sharedorganizationtag__organization__is_published=True,
        sharedorganizationtag__organization__sharing_domain_id=organization.sharing_domain_id,
        sharing_domain_id=organization.sharing_domain_id).order_by('name','pk').values('id','name','slug'))


def operation_uuid(value):
    try:
        if not isinstance(value,str):raise ValueError()
        return uuid.UUID(value)
    except (ValueError,TypeError,AttributeError):raise SharedTagError('INVALID_OPERATION_ID') from None


def write_profile_tags(*, expected_revision, shared_ids, internal_names, operation_id, **ctx):
    with boundary():
        return _write_profile_tags_locked(expected_revision=expected_revision, shared_ids=shared_ids,
            internal_names=internal_names, operation_id=operation_id, **ctx)


def _write_profile_tags_locked(*, expected_revision, shared_ids, internal_names, operation_id, published_before=False, **ctx):
    """Shared atomic implementation for tag-only and complete managed profile save."""
    if (not isinstance(shared_ids, list) or any(type(i) is not int or i<=0 for i in shared_ids)
            or len(set(shared_ids))!=len(shared_ids)):
        raise SharedTagError('INVALID_TAGS')
    if (not isinstance(internal_names,list) or any(not isinstance(n,str) or not n.strip() or len(n)>64 for n in internal_names)
            or len(set(internal_names))!=len(internal_names)):
        raise SharedTagError('INVALID_NAMES')
    operation_id=operation_uuid(operation_id)
    entity,decision=lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
    if EditorialTagAudit.objects.filter(operation_id=operation_id).exists():raise SharedTagError('OPERATION_ALREADY_COMMITTED')
    check_legacy_baseline(entity,ctx)
    current=snapshot(entity,ctx);before=_hash(current)
    if type(expected_revision) is not str or expected_revision!=before:raise SharedTagError('STALE_REVISION')
    shared_changed=set(shared_ids)!=set(current['shared'])
    private_changed=set(internal_names)!={row[1] for row in current['private']}
    if not shared_changed and not private_changed:raise SharedTagError('NO_CHANGES')
    capability=access.Capability.EDIT_PUBLISHED_CORE if (published_before or getattr(entity,'is_published',False)) else access.Capability.EDIT_SHARED_CORE
    for required,changed in ((capability,shared_changed),(access.Capability.WRITE_PRIVATE_OVERLAY,private_changed)):
        if changed:
            fresh=access.assess_access(**ctx,capability=required)
            if not fresh.allowed:raise SharedTagError(fresh.code)
            decision=fresh
    if shared_changed:
        if SharedEditorialTag.objects.filter(pk__in=shared_ids,sharing_domain_id=ctx['sharing_domain_id']).count()!=len(shared_ids):raise SharedTagError('TAG_SCOPE_DENIED')
        _,_,link,field=CASES[ctx['entity_type']]
        link.objects.filter(**{field:entity.pk}).exclude(tag_id__in=shared_ids).delete()
        for tag_id in shared_ids:link.objects.get_or_create(**{field:entity.pk,'tag_id':tag_id})
    if private_changed:
        tags=[InternalTag.objects.get_or_create(tenant_id=ctx['tenant_id'],name=name)[0] for name in internal_names]
        through=entity.internal_tags.through;field=ctx['entity_type']+'_id'
        through.objects.filter(**{field:entity.pk,'internaltag__tenant_id':ctx['tenant_id']}).exclude(internaltag_id__in=[tag.pk for tag in tags]).delete()
        for tag in tags:through.objects.get_or_create(**{field:entity.pk,'internaltag_id':tag.pk})
    after=_hash(snapshot(entity,ctx))
    action=('set_published_profile_tags' if (published_before or getattr(entity,'is_published',False)) else 'set_profile_tags') if shared_changed else 'set_internal_tags'
    audit_id=reserve_audit_id();state=snapshot(entity,ctx);state['audit_revision']=audit_id;after=_hash(state)
    audit(ctx,decision,action,ctx['entity_type'],entity.pk,before,after,audit_id,operation_id)
    return after


def read_profile_write(*, before_revision, operation_id, **ctx):
    """Fresh authorization plus actor-scoped durable proof, never value matching."""
    import re
    operation_id=operation_uuid(operation_id)
    if not isinstance(before_revision,str) or not re.fullmatch('[0-9a-f]{64}',before_revision):raise SharedTagError('INVALID_REVISION')
    with boundary():
        entity,_=lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        check_legacy_baseline(entity,ctx)
        current=_hash(snapshot(entity,ctx))
        receipt=EditorialTagAudit.objects.filter(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=ctx['assignment_id'],            entity_type=ctx['entity_type'],entity_id=entity.pk,before_token=before_revision).order_by('-id').first()
        return {'committed':receipt is not None,'current':receipt is not None and receipt.after_token==current,'revision':current}
