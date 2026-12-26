from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient
from crm import test_contact_writes as fixtures
from crm.models import Tenant, Person, PersonContact, ContactWriteCommit, OrganizationPerson, Organization
from crm.services import contact_public, contact_writes as writer


@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,CONTACT_WRITER_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SECURE_SSL_REDIRECT=False,CANONICAL_PUBLIC_PROJECTION_ENABLED=True,CONTACT_PUBLIC_PROJECTION_ENABLED=True)
class ContactPublicTests(TransactionTestCase):
    setUp=fixtures.ContactWriteTests.setUp
    read=fixtures.ContactWriteTests.read
    rows=fixtures.ContactWriteTests.rows
    save=fixtures.ContactWriteTests.save
    relation=fixtures.ContactWriteTests.relation

    def test_two_actors_api_html_and_preview_share_exact_explicit_channels_and_title(self):
        self.save(relations=[self.relation(0,title='Director A'),self.relation(1,title='Adviser B')])
        client=APIClient()
        for i,expected_title in enumerate(('Director A','Adviser B')):
            # Use the documented canonical route from reverse, independent of
            # the org-number compatibility route.
            from django.urls import reverse
            api=client.get(reverse('public-actors-canonical-detail',kwargs={'canonical_id':self.actors[i].pk}))
            self.assertEqual(api.status_code,200,api.content)
            person=api.json()['people'][0]
            self.assertEqual(person['title'],expected_title)
            self.assertEqual(person['public_contacts'],[{'type':'EMAIL','value':self.contacts[i].value}])
            self.assertNotIn(self.contacts[1-i].value,str(person));self.assertNotIn('LEGACY TITLE',str(person))
            html=client.get(reverse('public-actor-detail',kwargs={'actor_id':self.actors[i].pk}))
            self.assertEqual(html.status_code,200)
            self.assertIn(expected_title,html.content.decode());self.assertNotIn(self.contacts[1-i].value,html.content.decode())
            state=self.read();relation=next(r for r in state['relations'] if r['organization_id']==self.actors[i].pk)
            draft={k:relation[k] for k in ('organization_id','role','title','status','publish_person')}
            draft['public_contact_keys']=[str(c) for c in relation['public_contact_ids']]
            preview=writer.preview_contact(full_name=state['full_name'],contact_patch={'action':'KEEP'},relation=draft,**self.ctx)
            projected=dict(preview['people'][0]);projected['public_contacts']=[{k:c[k] for k in ('type','value')} for c in projected['public_contacts']]
            self.assertEqual(projected,person)

    def test_unassigned_roles_remain_absent_from_public_responses(self):
        from django.urls import reverse
        self.save(relations=[self.relation(0, role=None), self.relation(1, role='')])
        for actor in self.actors:
            url = reverse('public-actors-canonical-detail', kwargs={'canonical_id': actor.pk})
            response = APIClient().get(url)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('role', response.json()['people'][0])

    def test_marker_prevents_legacy_fallback_when_flag_is_off(self):
        client=APIClient()
        with override_settings(CONTACT_PUBLIC_PROJECTION_ENABLED=False):
            response=client.get('/api/public/actors/')
            self.assertEqual(response.status_code,503)
            self.assertIn('no-store',response['Cache-Control'])
            self.assertNotIn(self.contacts[0].value,response.content.decode())

    def test_unpublished_inactive_or_unselected_contacts_never_project(self):
        self.save(relations=[self.relation(0,publish_person=False),self.relation(1,status='INACTIVE')])
        for actor in self.actors:self.assertEqual(contact_public.target_people(actor),[])
        before=ContactWriteCommit.objects.count()
        relation=self.relation(0,title='Draft only',public_contact_keys=[])
        relation.pop('action')
        preview=writer.preview_contact(full_name='Draft name',contact_patch={'action':'KEEP'},relation=relation,**self.ctx)
        self.assertEqual(preview['people'][0]['public_contacts'],[])
        self.assertEqual(ContactWriteCommit.objects.count(),before)
        self.assertEqual(Person.objects.get(pk=self.person.pk).full_name,'Synthetic person')

    def test_public_search_does_not_match_private_channel_or_legacy_title(self):
        client=APIClient()
        for query in (self.contacts[0].value,'legacy@example.invalid','LEGACY TITLE'):
            result=client.get('/api/public/actors/',{'q':query})
            self.assertEqual(result.status_code,200,result.content)
            self.assertEqual(result.json(),[])

    def test_read_only_shadow_reports_only_aggregate_public_diff(self):
        from crm.services.contact_shadow import shadow
        before=ContactWriteCommit.objects.count();report=shadow()
        self.assertEqual(report['summary']['writes'],0)
        self.assertEqual(report['summary']['legacy_people'],2)
        self.assertEqual(report['summary']['target_people'],2)
        self.assertNotIn('@example.invalid',str(report['summary']))
        self.assertEqual(ContactWriteCommit.objects.count(),before)

    def test_prefetched_target_people_need_no_queries_per_actor(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        actors=list(contact_public.prefetch_people(Organization.objects.filter(is_published=True)))
        with CaptureQueriesContext(connection) as queries:
            payloads=[contact_public.target_people(actor) for actor in actors]
        self.assertEqual(len(queries),0)
        self.assertEqual(len(payloads),2)

@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,CONTACT_WRITER_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SECURE_SSL_REDIRECT=False)
class ContactShadowDuplicateTests(TransactionTestCase):
    setUp=fixtures.ContactWriteTests.setUp
    def before_contact_mapping(self):
        from crm.test_phase6a1_foundation import fixture_bound,fixture_assignment
        from crm.models import Person,PersonContact,PersonTenantAssignment,OrganizationPerson
        from crm.services.contact_identity import contact_identity
        duplicate=fixture_bound(Person,tenant=self.tenant,sharing_domain=self.domain,full_name=self.person.full_name)
        fixture_assignment(PersonTenantAssignment,tenant=self.tenant,person=duplicate)
        OrganizationPerson.objects.create(tenant=self.tenant,sharing_domain=self.domain,person=duplicate,organization=self.actors[0],publish_person=True)
        for person in (self.person,duplicate):
            PersonContact.objects.create(tenant=self.tenant,person=person,type='PHONE',is_public=True,**contact_identity('PHONE','+4790012345'))
    def test_shadow_counts_same_name_shared_phone_as_separate_occurrences(self):
        from crm.services.contact_shadow import shadow
        report=shadow()['summary']
        self.assertEqual(report['legacy_channels'],5)
        self.assertEqual(report['target_channels'],2)
        self.assertEqual(report['removed_channel_occurrences'],4)
        self.assertEqual(report['added_channel_occurrences'],1)


@override_settings(CONTACT_PUBLIC_PROJECTION_ENABLED=False,
    CANONICAL_PUBLIC_PROJECTION_ENABLED=False, SECURE_SSL_REDIRECT=False)
class LegacyContactPayloadTests(TestCase):
    def test_disabled_target_preserves_exact_legacy_people_for_list_and_detail(self):
        tenant=Tenant.objects.create(name='Synthetic legacy',slug='synthetic-legacy')
        actor=Organization.objects.create(tenant=tenant,name='Legacy actor',is_published=True)
        person=Person.objects.create(tenant=tenant,full_name='Legacy person',title='Legacy title',municipality='Oslo')
        OrganizationPerson.objects.create(tenant=tenant,organization=actor,person=person,publish_person=True)
        PersonContact.objects.create(tenant=tenant,person=person,type='EMAIL',value='public@example.invalid',is_public=True)
        PersonContact.objects.create(tenant=tenant,person=person,type='EMAIL',value='private@example.invalid')
        expected=[{'full_name':'Legacy person','title':'Legacy title','municipality':'Oslo',
            'public_contacts':[{'type':'EMAIL','value':'public@example.invalid'}]}]
        client=APIClient()
        detail=client.get(f'/api/public/actors/id/{actor.pk}/')
        self.assertEqual(detail.status_code,200)
        self.assertEqual(detail.json()['people'],expected)
        listing=client.get('/api/public/actors/')
        self.assertEqual(listing.status_code,200)
        self.assertEqual(listing.json()[0]['people'],expected)
