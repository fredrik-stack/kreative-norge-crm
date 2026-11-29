"""Minimized READ ONLY inventory: grouped geography only; no profile identity export."""
from collections import Counter
from django.conf import settings
from django.db import connection,transaction
from django.db.models import Count
from crm.models import Organization,Person,OrganizationPlace,PersonPlace,PlaceDomainAuthority
from crm.services import place_parser
from crm.services.domain_backfill import _hash


def analyze_grouped(source):
    detail={};summary={}
    for kind in ('actor_values','person_values'):
        rows=source[kind]
        if not isinstance(rows,list)or len(rows)>10000:raise ValueError('Bounded grouped geography required')
        parsed=[];values=Counter();profiles=Counter()
        for row in rows:
            if set(row)!={'text','count'}or type(row['count'])is not int or row['count']<0:raise ValueError('Grouped geography only')
            result=place_parser.parse_legacy(row['text']);parsed.append({'count':row['count'],'result':result})
            values[result['status']]+=1;profiles[result['status']]+=row['count']
        detail[kind]=parsed;summary[kind]={'values':dict(sorted(values.items())),'profiles':dict(sorted(profiles.items()))}
    return {'source_digest':_hash(source),'mapping_approved':False,'writes':0,'profile_identifiers_exported':0,'summary':summary,'private_candidates':detail}


def shadow():
    if settings.PLACE_SHADOW_ENABLED is not True:raise ValueError('PLACE_SHADOW_DISABLED')
    if connection.vendor!='postgresql'or connection.in_atomic_block or not connection.get_autocommit():raise ValueError('OUTER_TRANSACTION_UNSUPPORTED')
    with transaction.atomic(durable=True):
        with connection.cursor()as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL lock_timeout='2s'");c.execute("SET LOCAL statement_timeout='30s'")
        if Organization.objects.count()>10000 or Person.objects.count()>10000:raise ValueError('Inventory bound exceeded')
        source={}
        for key,model,field in [('actor_values',Organization,'municipalities'),('person_values',Person,'municipality')]:
            source[key]=[{'text':r[field],'count':r['count']}for r in model.objects.values(field).annotate(count=Count('pk')).order_by(field)]
        result=analyze_grouped(source)
        result['summary']['structured']={'actor_links':OrganizationPlace.objects.count(),'person_links':PersonPlace.objects.count(),'cutover_domains':PlaceDomainAuthority.objects.count()}
        result['state']='READ_ONLY_UNAPPROVED_CANDIDATES'
        return result
