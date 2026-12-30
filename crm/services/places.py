"""ADR-012 controlled global reference service; never a shared-data authorization bypass."""
from difflib import SequenceMatcher
from contextlib import contextmanager
from uuid import UUID
from django.conf import settings
from django.db import connection,transaction,DatabaseError,InterfaceError
from django.db.models import Q
from django.utils import timezone
from crm.models import Place,PlaceSourceIdentity,PlaceChange,GlobalPlaceGrant
from crm.services import sharing_access as access,shared_editorial_tags as locks,canonical_writer as core
from crm.services.domain_backfill import _hash
from . import place_sources as sources

class PlaceError(Exception):pass
FIELDS=('id','name','normalized_name','country_code','kind','region','municipality','locality','identity_key','verification','status','redirect_to_id','aliases','administrative_codes','revision')

def enabled(write=False):
    names=['PLACE_READ_ENABLED','STRICT_TENANT_ACCESS_ENABLED','SHARING_ACCESS_ENABLED']
    if write:names+=['PLACE_WRITE_ENABLED','CANONICAL_WRITER_ENABLED']
    if not all(getattr(settings,n) is True for n in names):raise PlaceError('PLACES_DISABLED')

@contextmanager
def boundary(write=False):
    enabled(write)
    if write:
        with core._boundary():yield
        return
    if connection.vendor!='postgresql' or connection.in_atomic_block or not connection.get_autocommit():raise PlaceError('OUTER_TRANSACTION_UNSUPPORTED')
    try:
        with transaction.atomic(durable=True):
            with connection.cursor() as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
                c.execute("SET LOCAL lock_timeout='2s'");c.execute("SET LOCAL statement_timeout='30s'")
            yield
    except (DatabaseError,InterfaceError):raise PlaceError('PLACE_READ_FAILED') from None


def authorize(ctx,capability):
    _,decision=locks.lock_context(ctx,capability,object_required=False)
    return decision

def snapshot(place):return {k:getattr(place,k) for k in FIELDS}

def revision(place):
    return _hash({'place':snapshot(place),'sources':list(place.sources.order_by('id').values('namespace','external_id','version','record_digest'))})

def serialize(place):
    return {**snapshot(place),'revision_token':revision(place),'sources':list(place.sources.order_by('id').values('namespace','external_id','version','valid_from','valid_to','attribution','source_url'))}

def resolve(place,*,lock=False):
    seen=set()
    while place.status==Place.Status.REDIRECTED:
        if place.pk in seen or len(seen)>20:raise PlaceError('PLACE_REDIRECT_CONFLICT')
        seen.add(place.pk);query=Place.objects.select_for_update() if lock else Place.objects
        place=query.get(pk=place.redirect_to_id)
    return place

def search(query='',country_code=None,kind=None,**ctx):
    enabled()
    with boundary():
        authorize(ctx,access.Capability.READ_PLACES)
        if country_code is not None and country_code not in sources.countries():raise PlaceError('INVALID_COUNTRY')
        if kind is not None and kind not in Place.Kind.values:raise PlaceError('INVALID_KIND')
        q=sources.normalize(query)
        if len(q)>100:raise PlaceError('INVALID_QUERY')
        rows=Place.objects.filter(status=Place.Status.ACTIVE).order_by('name','id')
        if country_code:rows=rows.filter(country_code=country_code)
        if kind:rows=rows.filter(kind=kind)
        if q:rows=rows.filter(Q(normalized_name__contains=q)|Q(aliases__icontains=q))
        history=Place.objects.exclude(status='ACTIVE').filter(Q(normalized_name__contains=q)|Q(aliases__icontains=q)).order_by('pk')[:20] if len(q)>=2 else []
        return {'places':[serialize(p) for p in rows[:40]],'history':[serialize(p) for p in history],'sources':sources.search_sources(query,country_code=country_code,kind=kind) if len(q)>=2 else [],'countries':sources.countries(),'attributions':sources.SOURCE_ATTRIBUTIONS}

def operation(value):
    try:v=UUID(str(value))
    except (ValueError,TypeError,AttributeError):raise PlaceError('INVALID_OPERATION_ID') from None
    if v.version!=4:raise PlaceError('INVALID_OPERATION_ID')
    return v

def _receipt(ctx,decision,place,op,action,before,*,before_token='',grant=None,extra=None):
    after=snapshot(place);token=revision(place)
    receipt=PlaceChange.objects.create(operation_id=op,transaction_id=_txid(),place=place,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],agreement_id=decision.agreement_id,grant=grant,action=action,before_token=before_token,after_token=token,payload={'before':before,'after':after,'source_ids':list(place.sources.values_list('pk',flat=True)),**(extra or {})},occurred_at=timezone.now())
    return {'place':serialize(place),'operation_id':str(op),'created':action=='CREATE','committed':True,'revision':token}

def _registry_lock():
    # Rare reference-register mutations serialize globally across domains.
    # Exact-key locks alone cannot protect fuzzy/similarity predicates.
    with connection.cursor() as c:c.execute('SELECT pg_advisory_xact_lock(73621,1)')


def _txid():
    with connection.cursor() as c:c.execute('SELECT txid_current()');return c.fetchone()[0]

def _identity(values):
    return _hash({k:sources.normalize(values.get(k,'')) for k in ('name','country_code','kind','region','municipality','locality')})

def _validated_manual(payload):
    required={'name','country_code','kind','region','municipality','locality','confirmed'}
    if not isinstance(payload,dict) or set(payload)!=required or payload['confirmed'] is not True:raise PlaceError('EXPLICIT_MANUAL_CONFIRMATION_REQUIRED')
    data={k:payload[k] for k in required-{'confirmed'}}
    if any(not isinstance(v,str) or len(v)>255 for v in data.values()):raise PlaceError('INVALID_PLACE')
    data={k:' '.join(v.split()) for k,v in data.items()}
    if not data['name'] or data['country_code'] not in sources.countries() or data['kind'] not in Place.Kind.values:raise PlaceError('INVALID_PLACE')
    if data['kind'] not in ('COUNTRY','REGION','TERRITORY') and not (data['region'] or data['municipality']):raise PlaceError('MANUAL_CONTEXT_REQUIRED')
    return data

def _authorize_import(review_scope, ctx):
    """Import cannot create a shared place from a trial, even after its offers expire."""
    from .import_v2 import completion_plan, jobs, review
    if (not isinstance(review_scope, dict) or set(review_scope) != {'job_id', 'revision'}
            or any(type(n) is not int or not 0 < n < 2**63 for n in review_scope.values())):
        raise PlaceError('INVALID_IMPORT_REVIEW')
    try:
        review.enabled()
        state, _ = review._scope(user_id=ctx['user_id'], tenant_id=ctx['tenant_id'], **review_scope)
    except jobs.DraftError:
        raise PlaceError('ACCESS_DENIED') from None
    if state.sharing_domain_id != ctx['sharing_domain_id'] or completion_plan.model_trial(state.job_id):
        raise PlaceError('ACCESS_DENIED')


def create(*,operation_id,manual=None,source_key=None,confirmation_token=None,import_review=None,**ctx):
    enabled(True);op=operation(operation_id)
    if manual is not None:
        if source_key is not None or confirmation_token is not None:raise PlaceError('EXPLICIT_PLACE_BASIS_REQUIRED')
        values=_validated_manual(manual);source=None
    else:
        try:source=sources.confirmed_source(source_key=source_key,confirmation_token=confirmation_token)
        except sources.SourceError as e:raise PlaceError(str(e)) from None
        values={k:source.get(k,'') for k in ('name','country_code','kind','region','municipality','locality')}
    key=_identity(values) if source is None else _hash({k:source[k] for k in ('namespace','external_id','version')})
    with boundary(True):
        if import_review is not None:
            _authorize_import(import_review, ctx)
        decision=authorize(ctx,access.Capability.CREATE_PLACE)
        _registry_lock()
        if PlaceChange.objects.filter(operation_id=op).exists():raise PlaceError('OPERATION_ALREADY_COMMITTED')
        # Global identity lock serializes reuse across domains; it conveys no CRM access.
        with connection.cursor() as c:c.execute('SELECT pg_advisory_xact_lock(%s)',[int(key[:15],16)])
        place=None
        if source:
            reference=PlaceSourceIdentity.objects.select_related('place').filter(namespace=source['namespace'],external_id=source['external_id'],version=source['version']).first()
            if reference:place=resolve(reference.place)
        if place is None:place=Place.objects.select_for_update().filter(identity_key=key).first()
        if place:
            place=resolve(place,lock=True)
            if place.status!='ACTIVE':raise PlaceError('PLACE_INACTIVE')
            return _receipt(ctx,decision,place,op,'REUSE',snapshot(place),before_token=revision(place))
        candidates=Place.objects.filter(country_code=values['country_code'],kind=values['kind']).order_by('pk')
        similar=[p.pk for p in candidates if (sources.normalize(p.region)==sources.normalize(values['region']) and sources.normalize(p.municipality)==sources.normalize(values['municipality']) or source and set((c['namespace'],c['code']) for c in p.administrative_codes)&set((c['namespace'],c['code']) for c in sources.administrative_codes(source))) and max(SequenceMatcher(None,sources.normalize(values['name']),sources.normalize(n)).ratio() for n in [p.name,*p.aliases])>=.88]
        if similar:
            if Place.objects.filter(pk__in=similar,status='INACTIVE').exists():raise PlaceError('PLACE_HISTORY_CONFLICT')
            raise PlaceError('SIMILAR_PLACES_REQUIRE_SELECTION')
        place=Place.objects.create(**values,normalized_name=sources.normalize(values['name']),identity_key=key,verification='SOURCE' if source else 'USER',aliases=source['aliases'] if source else [values['name']],administrative_codes=sources.administrative_codes(source) if source else [])
        if source:
            PlaceSourceIdentity.objects.create(place=place,namespace=source['namespace'],external_id=source['external_id'],version=source['version'],valid_from=source['valid_from'],valid_to=source.get('valid_to'),source_url=source['source_url'],attribution=source['attribution'],checked_at=timezone.now(),record_digest=sources.record_digest(source))
        return _receipt(ctx,decision,place,op,'CREATE',None)


def read_back(*,operation_id,**ctx):
    enabled();op=operation(operation_id)
    with boundary():
        authorize(ctx,access.Capability.READ_PLACES)
        receipt=PlaceChange.objects.filter(operation_id=op,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id']).select_related('place').first()
        if not receipt:return {'committed':False,'current':False}
        return {'committed':True,'current':revision(receipt.place)==receipt.after_token,'place':serialize(receipt.place)}


def propose_correction(*,place_id,expected_revision,operation_id,name,**ctx):
    enabled(True);op=operation(operation_id)
    if not isinstance(name,str) or not name.strip() or len(name)>255:raise PlaceError('INVALID_NAME')
    with boundary(True):
        decision=authorize(ctx,access.Capability.PROPOSE_PLACE_CORRECTION)
        place=Place.objects.select_for_update().get(pk=place_id)
        before=revision(place)
        if before!=expected_revision:raise PlaceError('STALE_REVISION')
        if PlaceChange.objects.filter(operation_id=op).exists():raise PlaceError('OPERATION_ALREADY_COMMITTED')
        return _receipt(ctx,decision,place,op,'PROPOSE_CORRECTION',snapshot(place),before_token=before,extra={'proposed_name':name.strip()})


def govern(*,place_id,expected_revision,operation_id,action,confirmed_global=False,name=None,target_id=None,target_revision=None,source_key=None,confirmation_token=None,**ctx):
    enabled(True);op=operation(operation_id)
    if type(place_id)is not int or place_id<=0 or (target_id is not None and (type(target_id)is not int or target_id<=0)):raise PlaceError('INVALID_PLACE_ID')
    if not isinstance(expected_revision,str) or not isinstance(action,str):raise PlaceError('INVALID_GOVERNANCE')
    source=None
    if action=='SOURCE_REFRESH':
        try:source=sources.confirmed_source(source_key=source_key,confirmation_token=confirmation_token)
        except sources.SourceError as e:raise PlaceError(str(e)) from None
    if action not in ('RENAME','DEACTIVATE','REACTIVATE','REDIRECT','SOURCE_REFRESH') or confirmed_global is not True:raise PlaceError('GLOBAL_CONFIRMATION_REQUIRED')
    with boundary(True):
        decision=authorize(ctx,access.Capability.MANAGE_GLOBAL_PLACE)
        _registry_lock()
        grant=GlobalPlaceGrant.objects.select_for_update(of=('self',)).filter(user_id=ctx['user_id'],revocation__isnull=True).filter(Q(expires_at__isnull=True)|Q(expires_at__gt=timezone.now())).order_by('pk').first()
        if not grant:raise PlaceError('GLOBAL_PLACE_CAPABILITY_REQUIRED')
        ids=sorted({place_id,*([target_id] if target_id is not None else [])});locked={p.pk:p for p in Place.objects.select_for_update().filter(pk__in=ids).order_by('pk')}
        if place_id not in locked:raise PlaceError('PLACE_NOT_FOUND')
        place=locked[place_id];before=snapshot(place);token=revision(place)
        if token!=expected_revision:raise PlaceError('STALE_REVISION')
        if PlaceChange.objects.filter(operation_id=op).exists():raise PlaceError('OPERATION_ALREADY_COMMITTED')
        if place.status=='REDIRECTED':raise PlaceError('PLACE_REDIRECT_CONFLICT')
        if action=='RENAME':
            if not isinstance(name,str) or not name.strip() or len(name)>255:raise PlaceError('INVALID_NAME')
            place.aliases=list(dict.fromkeys([*place.aliases,place.name,name.strip()]));place.name=name.strip();place.normalized_name=sources.normalize(place.name)
            place.identity_key=_identity(snapshot(place))
        elif action=='SOURCE_REFRESH':
            reference=PlaceSourceIdentity.objects.filter(namespace=source['namespace'],external_id=source['external_id'],version=source['version']).first()
            if reference and reference.place_id!=place.pk:raise PlaceError('PLACE_SOURCE_CONFLICT')
            if not reference:
                PlaceSourceIdentity.objects.create(place=place,namespace=source['namespace'],external_id=source['external_id'],version=source['version'],valid_from=source['valid_from'],valid_to=source.get('valid_to'),source_url=source['source_url'],attribution=source['attribution'],checked_at=timezone.now(),record_digest=sources.record_digest(source))
            for k in ('name','country_code','kind','region','municipality'):setattr(place,k,source.get(k,''))
            place.normalized_name=sources.normalize(place.name);place.aliases=list(dict.fromkeys([*place.aliases,*source['aliases']]))
            place.administrative_codes=sources.administrative_codes(source);place.verification='SOURCE'
        elif action=='DEACTIVATE':place.status='INACTIVE'
        elif action=='REACTIVATE':place.status='ACTIVE'
        else:
            target=locked.get(target_id)
            if not target or target.pk==place.pk or target.status!='ACTIVE' or revision(target)!=target_revision:raise PlaceError('PLACE_REDIRECT_CONFLICT')
            place.status='REDIRECTED';place.redirect_to=target
        place.revision+=1;place.save()
        return _receipt(ctx,decision,place,op,action,before,before_token=token,grant=grant)
