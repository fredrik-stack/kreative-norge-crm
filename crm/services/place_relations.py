"""One canonical typed geographic aggregate. Legacy fields are never written."""
from uuid import uuid4
from django.conf import settings
from django.db import connection
from django.utils import timezone
from crm.models import Organization,Person,OrganizationPlace,PersonPlace,Place,PlaceRelationCommit,OrganizationTenantAssignment,OrganizationPerson
from crm.services import places,sharing_access as access,shared_editorial_tags as locks
from crm.services.domain_backfill import _hash

class RelationError(Exception):pass
CASES={'organization':(Organization,OrganizationPlace,'organization_id','municipalities'),'person':(Person,PersonPlace,'person_id','municipality')}
ROW_FIELDS=('id','sharing_domain_id','place_id','role','is_primary','is_public','active','raw_text','provenance','revision')

def _row(row,field):return {k:getattr(row,k) for k in (*ROW_FIELDS,field)}

def _state(entity,ctx):
    _,links,field,legacy=CASES[ctx['entity_type']]
    rows=list(links.objects.filter(**{field:entity.pk}).order_by('pk'))
    reference={}
    for row in rows:
        p=row.place;visited=set()
        while p.pk not in visited:
            visited.add(p.pk);reference[str(p.pk)]=places.snapshot(p)
            if p.redirect_to_id is None:break
            p=Place.objects.get(pk=p.redirect_to_id)
    return {'entity_type':ctx['entity_type'],'entity_id':entity.pk,'sharing_domain_id':ctx['sharing_domain_id'],'legacy_text':getattr(entity,legacy),'stamp':str(entity.canonical_write_stamp),'scope':{'tenant_id':ctx['tenant_id'],'assignment_id':ctx['assignment_id']},'publication_links':list(OrganizationPerson.objects.filter(person_id=entity.pk).order_by('pk').values_list('organization_id','status','publish_person','organization__is_published','organization__sharing_domain_id'))if ctx['entity_type']=='person' else entity.is_published,'rows':[_row(r,field) for r in rows],'places':reference,'commit':PlaceRelationCommit.objects.filter(entity_type=ctx['entity_type'],entity_id=entity.pk).order_by('-pk').values_list('pk',flat=True).first() or 0}

def _visible(entity,ctx):
    state=_state(entity,ctx);values=[]
    _,links,field,_=CASES[ctx['entity_type']]
    for row in links.objects.filter(**{field:entity.pk}).select_related('place').order_by('pk'):
        values.append({**_row(row,field),'place':places.serialize(places.resolve(row.place))})
    cap=access.Capability.EDIT_PUBLISHED_CORE if isinstance(entity,Organization)and entity.is_published else access.Capability.EDIT_SHARED_CORE
    return {'entity_id':entity.pk,'entity_type':ctx['entity_type'],'name':getattr(entity,'name',getattr(entity,'full_name','')),'revision':_hash(state),'legacy_text':state['legacy_text'],'rows':values,'can_write':settings.PLACE_WRITE_ENABLED is True and settings.CANONICAL_WRITER_ENABLED is True and access.assess_access(**ctx,capability=cap).allowed}

def _lock_places(ids):
    closure=set(ids)
    for _ in range(21):
        targets=set(Place.objects.filter(pk__in=closure,redirect_to__isnull=False).values_list('redirect_to_id',flat=True))
        if targets<=closure:break
        closure|=targets
    else:raise RelationError('PLACE_REDIRECT_CONFLICT')
    locked={p.pk:p for p in Place.objects.select_for_update().filter(pk__in=closure).order_by('pk')}
    if any(p.redirect_to_id and p.redirect_to_id not in locked for p in locked.values()):raise RelationError('STALE_PLACE_REFERENCE')
    return locked


def read(**ctx):
    with places.boundary():
        entity,_=locks.lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        if ctx['entity_type']not in CASES:raise RelationError('INVALID_SCOPE')
        _,links,field,_=CASES[ctx['entity_type']]
        _lock_places(set(links.objects.filter(**{field:entity.pk}).values_list('place_id',flat=True)))
        return _visible(entity,ctx)

def _public_actor_ids(entity,ctx,has_public):
    if not has_public:return []
    if isinstance(entity,Organization):return [entity.pk]if entity.is_published else []
    return list(Organization.objects.filter(org_people__person_id=entity.pk,org_people__status='ACTIVE',org_people__publish_person=True,is_published=True,sharing_domain_id=ctx['sharing_domain_id']).order_by('pk').values_list('pk',flat=True).distinct())

def _publication_access(actor_ids,ctx):
    for actor_id in actor_ids:
        assignment=OrganizationTenantAssignment.objects.filter(organization_id=actor_id,tenant_id=ctx['tenant_id']).values_list('pk',flat=True).first()
        if assignment is None:raise RelationError('PUBLIC_ACTOR_ASSIGNMENT_REQUIRED')
        actorctx={**ctx,'entity_type':'organization','entity_id':actor_id,'assignment_id':assignment}
        locks.lock_context(actorctx,access.Capability.PUBLISH)


def write(*,revision,operation_id,rows,confirmed_public,**ctx):
    places.enabled(True);op=places.operation(operation_id)
    if not isinstance(revision,str)or not isinstance(rows,list)or len(rows)>100 or type(confirmed_public)is not bool:raise RelationError('INVALID_PLACE_AGGREGATE')
    with places.boundary(True):
        entity,_=locks.lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        cap=access.Capability.EDIT_PUBLISHED_CORE if isinstance(entity,Organization)and entity.is_published else access.Capability.EDIT_SHARED_CORE
        decision=access.assess_access(**ctx,capability=cap)
        if not decision.allowed:raise RelationError(decision.code)
        if PlaceRelationCommit.objects.filter(operation_id=op).exists():raise RelationError('OPERATION_ALREADY_COMMITTED')
        model,links,field,_=CASES[ctx['entity_type']]
        old=list(links.objects.select_for_update().filter(**{field:entity.pk}).order_by('pk'))
        # Freeze global reference revisions until the aggregate/receipt commits.
        ids={r.place_id for r in old}
        for item in rows:
            if not isinstance(item,dict):raise RelationError('INVALID_PLACE_ROW')
            if type(item.get('place_id'))is int:ids.add(item['place_id'])
        locked=_lock_places(ids)
        before=_state(entity,ctx);before_token=_hash(before)
        if revision!=before_token:raise RelationError('STALE_REVISION')
        by_id={r.pk:r for r in old};seen=set();keys=set();parsed=[]
        required={'key','id','place_id','role','is_primary','is_public','active','raw_text','action'}
        for item in rows:
            if set(item)!=required or not isinstance(item['key'],str)or not item['key']or item['key']in keys:raise RelationError('INVALID_PLACE_ROW')
            keys.add(item['key']);row_id=item['id'];previous=None
            if row_id is not None:
                if type(row_id)is not int or row_id not in by_id or row_id in seen:raise RelationError('INVALID_PLACE_LINK')
                seen.add(row_id);previous=by_id[row_id]
            if item['action']not in ('KEEP','SET','REMOVE')or(item['action']in ('KEEP','REMOVE')and previous is None):raise RelationError('INVALID_PLACE_ACTION')
            if item['action']=='KEEP':
                if any(item[k]!=getattr(previous,k)for k in ('place_id','role','is_primary','is_public','active','raw_text')):raise RelationError('KEEP_MUST_PRESERVE_PLACE')
                parsed.append(dict(item));continue
            if previous and item['place_id']!=previous.place_id:raise RelationError('PLACE_LINK_IDENTITY_IMMUTABLE')
            if type(item['place_id'])is not int or item['place_id']not in locked or item['role']not in ('BASE','ACTIVITY_LOCATION','OTHER')or any(type(item[k])is not bool for k in ('is_primary','is_public','active'))or not isinstance(item['raw_text'],str)or len(item['raw_text'])>1000:raise RelationError('INVALID_PLACE_ROW')
            item=dict(item)
            if item['action']=='REMOVE':item.update(active=False,is_primary=False,is_public=False)
            if not item['active']and(item['is_primary']or item['is_public']):raise RelationError('INACTIVE_PLACE_MUST_BE_PRIVATE')
            if item['active']:
                resolved=places.resolve(locked[item['place_id']])
                if resolved.status!='ACTIVE':raise RelationError('PLACE_INACTIVE')
            parsed.append(item)
        if seen!=set(by_id):raise RelationError('EXPLICIT_PLACE_REMOVAL_REQUIRED')
        active=[r for r in parsed if r['active']]
        if sum(r['is_primary']for r in active)>1:raise RelationError('MULTIPLE_PRIMARY_PLACES')
        if any(places.resolve(locked[r['place_id']]).status!='ACTIVE'for r in active):raise RelationError('PLACE_INACTIVE')
        pairs=[(places.resolve(locked[r['place_id']]).pk,r['role'])for r in active]
        if len(set(pairs))!=len(pairs):raise RelationError('DUPLICATE_PLACE_RELATION')
        has_public=any(r.is_public and r.active for r in old)or any(r['is_public']for r in active)
        actors=_public_actor_ids(entity,ctx,has_public);_publication_access(actors,ctx)
        if has_public and confirmed_public is not True:raise RelationError('PUBLICATION_CONFIRMATION_REQUIRED')
        changed=any(r['id']is None or any(r[k]!=getattr(by_id[r['id']],k)for k in ('role','is_primary','is_public','active','raw_text'))for r in parsed)
        if not changed:raise RelationError('NO_CHANGES')
        demote=[r['id']for r in parsed if r['id']is not None and by_id[r['id']].is_primary and not r['is_primary']]
        links.objects.filter(pk__in=demote).update(is_primary=False)
        release=[r['id']for r in parsed if r['id']is not None and by_id[r['id']].active and (r['role']!=by_id[r['id']].role or not r['active'])]
        links.objects.filter(pk__in=release).update(active=False,is_primary=False,is_public=False)
        for r in parsed:
            values={k:r[k]for k in ('role','is_primary','is_public','active','raw_text')}
            if r['id']is None:
                links.objects.create(**{field:entity.pk,'sharing_domain_id':ctx['sharing_domain_id'],'place_id':r['place_id'],**values},provenance={'source':'EDITOR','place_revision':locked[r['place_id']].revision})
            elif r['action']!='KEEP':
                previous=by_id[r['id']]
                if not any(r[k]!=getattr(previous,k)for k in ('role','is_primary','is_public','active','raw_text')):continue
                links.objects.filter(pk=previous.pk).update(**values,revision=previous.revision+1,updated_at=timezone.now())
        state=_state(entity,ctx)
        with connection.cursor()as c:c.execute('SELECT txid_current()');txid=c.fetchone()[0]
        with connection.cursor()as c:
            c.execute("SELECT nextval(pg_get_serial_sequence('crm_placerelationcommit','id'))");receipt_id=c.fetchone()[0]
        state['commit']=receipt_id;after=_hash(state)
        PlaceRelationCommit.objects.create(id=receipt_id,operation_id=op,transaction_id=txid,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],assignment_id=ctx['assignment_id'],agreement_id=decision.agreement_id,entity_type=ctx['entity_type'],entity_id=entity.pk,before_token=before_token,after_token=after,payload={'before_rows':before['rows'],'rows':state['rows']},organization_ids=actors,publication_confirmed=confirmed_public,occurred_at=timezone.now())
        return _visible(entity,ctx)|{'operation_id':str(op),'committed':True}


def read_back(*,operation_id,before_revision,**ctx):
    op=places.operation(operation_id)
    with places.boundary():
        entity,_=locks.lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        receipt=PlaceRelationCommit.objects.filter(operation_id=op,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],assignment_id=ctx['assignment_id'],entity_type=ctx['entity_type'],entity_id=ctx['entity_id'],before_token=before_revision).first()
        return {'committed':receipt is not None,'current':receipt is not None and _hash(_state(entity,ctx))==receipt.after_token}
