"""Versioned, domain-bound advice. Never creates assignments or changes access."""
from django.conf import settings
from django.db import connection
from django.db.models import Max
from django.utils import timezone
from crm.models import Tenant,Place,GeographicTenantRuleSet,GeographicTenantRule,GeographicRuleChange
from crm.services import places,place_sources as sources,sharing_access as access
from crm.services.domain_backfill import _hash

class GeographicError(Exception):pass

# Exact ADR-012 §14: 15 counties and a separate SSR Svalbard territory.
DEFAULT_RULES=[('SSB_KLASS_104','18','musikkontoretnord'),('SSB_KLASS_104','55','musikkontoretnord'),('SSB_KLASS_104','56','musikkontoretnord'),('KARTVERKET_SSR_TERRITORY','2100','musikkontoretnord'),('SSB_KLASS_104','50','musikkontorettempo'),('SSB_KLASS_104','15','musikkontorettempo'),('SSB_KLASS_104','46','musikkontoretbrak'),('SSB_KLASS_104','11','musikkontoretstar'),('SSB_KLASS_104','42','musikkontoretsorf'),('SSB_KLASS_104','40','musikkontoretoks'),('SSB_KLASS_104','33','musikkontoretoks'),('SSB_KLASS_104','39','musikkontoretoks'),('SSB_KLASS_104','03','musikkontoretmxst'),('SSB_KLASS_104','32','musikkontoretmxst'),('SSB_KLASS_104','34','musikkontoretmxst'),('SSB_KLASS_104','31','musikkontoretmxst')]

def code_record(namespace,code):
    if namespace in ('SSB_KLASS_104','SSB_KLASS_131'):
        return next((r for r in sources.catalog()['records']if r['namespace']==namespace and r['external_id']==code and sources.current(r)),None)
    if namespace=='KARTVERKET_SSR_TERRITORY'and code=='2100':return next((r for r in sources.catalog()['records']if r['namespace']=='KARTVERKET_SSR_STED'and r['external_id']=='586988'and sources.current(r)),None)
    return None


def _state(rule_set):
    if rule_set is None:return {'ruleset':None,'rules':[]}
    fields=('id','sharing_domain_id','version','name','status','valid_from','valid_to')
    return {'ruleset':{k:str(getattr(rule_set,k))if k in('valid_from','valid_to')and getattr(rule_set,k)is not None else getattr(rule_set,k)for k in fields},'rules':list(rule_set.rules.order_by('namespace','code','tenant_id').values('id','ruleset_id','namespace','code','source_version','label','tenant_id'))}


def _enabled():
    if settings.GEOGRAPHIC_SUGGESTIONS_ENABLED is not True:raise GeographicError('GEOGRAPHY_DISABLED')


def default_rules(domain):
    tenants={t.slug:t.pk for t in Tenant.objects.filter(sharing_domain_id=domain)};result=[]
    for namespace,code,slug in DEFAULT_RULES:
        record=code_record(namespace,code)
        if record is None or slug not in tenants:raise GeographicError('DEFAULT_RULE_CONTEXT_REQUIRED')
        result.append({'namespace':namespace,'code':code,'source_version':record['version'],'tenant_id':tenants[slug]})
    return result


def read_rules(**ctx):
    _enabled()
    with places.boundary():
        places.authorize(ctx,access.Capability.READ_PLACES)
        rule_set=GeographicTenantRuleSet.objects.filter(sharing_domain_id=ctx['sharing_domain_id'],status='ACTIVE').first()
        state=_state(rule_set)
        return {**state,'revision':_hash(state),'can_manage':settings.PLACE_WRITE_ENABLED is True and settings.CANONICAL_WRITER_ENABLED is True and access.assess_access(**ctx,capability=access.Capability.MANAGE_GEOGRAPHIC_RULES).allowed}


def install(*,operation_id,expected_revision,rules=None,use_default=False,**ctx):
    _enabled();places.enabled(True);op=places.operation(operation_id)
    if not isinstance(expected_revision,str)or type(use_default)is not bool or(use_default and rules is not None):raise GeographicError('INVALID_RULESET')
    with places.boundary(True):
        decision=places.authorize(ctx,access.Capability.MANAGE_GEOGRAPHIC_RULES)
        if GeographicRuleChange.objects.filter(operation_id=op).exists():raise GeographicError('OPERATION_ALREADY_COMMITTED')
        previous=GeographicTenantRuleSet.objects.select_for_update().filter(sharing_domain_id=ctx['sharing_domain_id'],status='ACTIVE').first()
        before=_state(previous)
        if _hash(before)!=expected_revision:raise GeographicError('STALE_REVISION')
        if use_default:rules=default_rules(ctx['sharing_domain_id'])
        if not isinstance(rules,list)or not 1<=len(rules)<=200:raise GeographicError('INVALID_RULES')
        seen=set();parsed=[]
        for row in rules:
            if not isinstance(row,dict)or set(row)!={'namespace','code','source_version','tenant_id'}or any(not isinstance(row[k],str)for k in('namespace','code','source_version'))or type(row['tenant_id'])is not int:raise GeographicError('INVALID_RULE')
            key=(row['namespace'],row['code'],row['tenant_id'])
            if key in seen:raise GeographicError('DUPLICATE_RULE')
            seen.add(key);source=code_record(row['namespace'],row['code'])
            if source is None or source['version']!=row['source_version']:raise GeographicError('SYSTEM_VALIDATED_CURRENT_CODE_REQUIRED')
            if not Tenant.objects.filter(pk=row['tenant_id'],sharing_domain_id=ctx['sharing_domain_id']).exists():raise GeographicError('INVALID_RULE_TENANT')
            parsed.append(row|{'label':source['name']})
        now=timezone.now()
        if previous:GeographicTenantRuleSet.objects.filter(pk=previous.pk).update(status='RETIRED',valid_to=now);previous.refresh_from_db()
        version=(GeographicTenantRuleSet.objects.filter(sharing_domain_id=ctx['sharing_domain_id']).aggregate(n=Max('version'))['n'] or 0)+1
        rule_set=GeographicTenantRuleSet.objects.create(sharing_domain_id=ctx['sharing_domain_id'],version=version,name='Musikkontoret geografiske forslag',status='ACTIVE',valid_from=now)
        GeographicTenantRule.objects.bulk_create([GeographicTenantRule(ruleset=rule_set,**row)for row in parsed])
        state=_state(rule_set)
        with connection.cursor()as c:c.execute('SELECT txid_current()');txid=c.fetchone()[0]
        GeographicRuleChange.objects.create(operation_id=op,transaction_id=txid,ruleset=rule_set,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],agreement_id=decision.agreement_id,before_token=expected_revision,after_token=_hash(state),payload={**state,'retired':_state(previous)['ruleset']},occurred_at=now)
        return {**state,'revision':_hash(state),'committed':True,'operation_id':str(op)}


def read_back(*,operation_id,**ctx):
    _enabled();op=places.operation(operation_id)
    with places.boundary():
        places.authorize(ctx,access.Capability.READ_PLACES)
        receipt=GeographicRuleChange.objects.filter(operation_id=op,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id']).select_related('ruleset').first()
        return {'committed':receipt is not None,'current':receipt is not None and _hash(_state(receipt.ruleset))==receipt.after_token}


def suggest(*,place_ids,chosen_tenant_id=None,**ctx):
    _enabled()
    if not isinstance(place_ids,list)or len(place_ids)>100 or any(type(p)is not int or p<=0 for p in place_ids)or(chosen_tenant_id is not None and chosen_tenant_id!=ctx['tenant_id']):raise GeographicError('INVALID_SUGGESTION_CONTEXT')
    with places.boundary():
        places.authorize(ctx,access.Capability.READ_PLACES)
        return _advice(place_ids, ctx, chosen_tenant_id)


def review_advice(*, revisions, agreement_id, **ctx):
    """Called inside the authenticated job transaction. Never refresh a stale choice."""
    _enabled()
    places.enabled()
    if not connection.in_atomic_block:
        raise GeographicError("REVIEW_TRANSACTION_REQUIRED")
    decision = places.authorize(ctx, access.Capability.READ_PLACES)
    if decision.agreement_id != agreement_id:
        raise GeographicError("ACCESS_DENIED")
    return _advice(list(revisions), ctx, revisions=revisions)


def _advice(place_ids, ctx, chosen_tenant_id=None, revisions=None):
    originals = Place.objects.in_bulk(place_ids)
    validated = {}
    rule_set=GeographicTenantRuleSet.objects.filter(sharing_domain_id=ctx['sharing_domain_id'],status='ACTIVE',valid_from__lte=timezone.now()).first()
    matches={};fallbacks=[]
    rules=list(rule_set.rules.select_related('tenant'))if rule_set else []
    for id in dict.fromkeys(place_ids):
        original = originals.get(id)
        if revisions is not None and (not original or original.revision != revisions[id] or original.status != "ACTIVE"):
            original = None
        place = places.resolve(original) if original else None
        matched=False
        if place and place.status=='ACTIVE'and place.verification=='SOURCE':
            for code in place.administrative_codes:
                key = code.get("namespace"), code.get("code")
                if key not in validated:
                    validated[key] = code_record(*key)
                record = validated[key]
                if record is None:continue
                # Klass versions must be current. SSR territorial observation is revalidated against its separate controlled namespace.
                if code['namespace'].startswith('SSB_')and code.get('version')!=record['version']:continue
                for rule in rules:
                    if (rule.namespace,rule.code,rule.source_version)!=(code['namespace'],code['code'],record['version']):continue
                    matched=True
                    value=matches.setdefault(rule.tenant_id,{'tenant_id':rule.tenant_id,'name':rule.tenant.name,'reasons':[]})
                    reason={'place_id':id,'namespace':rule.namespace,'code':rule.code,'source_version':rule.source_version,'label':rule.label,'ruleset_version':rule_set.version,'geographic':True}
                    if reason not in value['reasons']:value['reasons'].append(reason)
        if not matched:
            reason='NO_ACTIVE_RULESET'if rule_set is None else'FOREIGN'if place and place.country_code not in('NO',)else'UNRESOLVED'
            fallbacks.append({'place_id':id,'tenant_id':ctx['tenant_id'],'reason':reason,'geographic':False})
    return {'ruleset_version':rule_set.version if rule_set else None,'suggestions':[matches[k]for k in sorted(matches)],'fallbacks':fallbacks,'override':{'chosen_tenant_id':chosen_tenant_id,'applied_to_assignment':False},'writes':0,'advisory_only':True}
