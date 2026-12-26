"""Private READ ONLY before/target diff. A difference never authorizes mapping."""
from django.db import connection,transaction
from django.core.management.base import CommandError
from collections import Counter
from crm.models import Organization,OrganizationPerson,PersonContact
from crm.services.contact_public import target_people


def shadow():
    if connection.vendor!='postgresql' or connection.in_atomic_block or not connection.get_autocommit():
        raise CommandError('Standalone PostgreSQL READ ONLY snapshot required.')
    with transaction.atomic(durable=True):
        with connection.cursor() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL lock_timeout='2s'")
            c.execute("SET LOCAL statement_timeout='30s'")
        actors=list(Organization.objects.filter(is_published=True).order_by('pk')[:10001])
        if len(actors)>10000:raise CommandError('Shadow bound exceeded.')
        rows=[];summary=dict(published_actors=len(actors),changed_actors=0,legacy_people=0,target_people=0,legacy_channels=0,target_channels=0,legacy_titles=0,target_titles=0,added_channel_occurrences=0,removed_channel_occurrences=0,writes=0)
        for actor in actors:
            before=[]
            for edge in OrganizationPerson.objects.filter(organization=actor,status='ACTIVE',publish_person=True).select_related('person').order_by('person__full_name','person_id'):
                person=edge.person
                row={'full_name':person.full_name,'municipality':person.municipality,'public_contacts':list(PersonContact.objects.filter(person=person,is_public=True).order_by('type','value').values('type','value'))}
                if edge.legacy_display_title:row['title']=edge.legacy_display_title
                if edge.role:row['role']=edge.role
                before.append(row)
            after=target_people(actor)
            after=[{**p,'public_contacts':[{k:c[k] for k in ('type','value')} for c in p['public_contacts']]} for p in after]
            rows.append({'actor_id':actor.pk,'before':before,'target':after})
            summary['changed_actors']+=before!=after
            for name,people in [('legacy',before),('target',after)]:
                summary[name+'_people']+=len(people)
                summary[name+'_channels']+=sum(len(p['public_contacts']) for p in people)
                summary[name+'_titles']+=sum(bool(p.get('title')) for p in people)
            old=Counter((p['full_name'],c['type'],c['value']) for p in before for c in p['public_contacts'])
            new=Counter((p['full_name'],c['type'],c['value']) for p in after for c in p['public_contacts'])
            summary['added_channel_occurrences']+=(new-old).total();summary['removed_channel_occurrences']+=(old-new).total()
        return {'state':'SHADOW_MATCH' if not summary['changed_actors'] else 'SHADOW_DIFFERENT_MAPPING_REQUIRED','not_mapping_approval':True,'summary':summary,'private_comparison':rows}
