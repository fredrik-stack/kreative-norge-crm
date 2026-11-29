import uuid
from django.test import TransactionTestCase,override_settings
from rest_framework.test import APIClient
from crm import test_contact_writes as fixtures
from crm.models import PlaceDomainAuthority,OrganizationTenantAssignment,Organization,Person,OrganizationPlace,PersonPlace
from crm.services import places,place_relations,place_public,contact_writes

FLAGS=dict(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,CONTACT_WRITER_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SECURE_SSL_REDIRECT=False,CANONICAL_PUBLIC_PROJECTION_ENABLED=True,CONTACT_PUBLIC_PROJECTION_ENABLED=True,PLACE_READ_ENABLED=True,PLACE_WRITE_ENABLED=True,STRUCTURED_PLACE_PUBLIC_ENABLED=True)

@override_settings(**FLAGS)
class PlacePublicTests(TransactionTestCase):
    def before_contact_mapping(self):
        Organization.objects.filter(pk__in=[a.pk for a in self.actors]).update(municipalities='Legacy visible actor place')
        Person.objects.filter(pk=self.person.pk).update(municipality='Legacy visible person place')
    def setUp(self):
        fixtures.ContactWriteTests.setUp(self)
        self.base={k:self.ctx[k]for k in ('user_id','tenant_id','sharing_domain_id')}
        self.locations=[]
        for name in ('Private synthetic location','Public synthetic location','Person public synthetic location'):
            self.locations.append(places.create(operation_id=str(uuid.uuid4()),manual={'name':name,'country_code':'GB','kind':'CITY','region':'England','municipality':'','locality':'','confirmed':True},**self.base)['place']['id'])
        for i,actor in enumerate(self.actors):
            assignment=OrganizationTenantAssignment.objects.get(organization=actor,tenant=self.tenant)
            ctx=self.base|dict(entity_type='organization',entity_id=actor.pk,assignment_id=assignment.pk)
            self.link(ctx,self.locations[i],i==1)
        self.link(self.ctx,self.locations[2],True)
        self.client=APIClient()
    def link(self,ctx,place_id,public):
        state=place_relations.read(**ctx)
        place_relations.write(revision=state['revision'],operation_id=str(uuid.uuid4()),rows=[dict(key='new',id=None,place_id=place_id,role='BASE',is_primary=True,is_public=public,active=True,raw_text='Private provenance is never PUBLIC',action='SET')],confirmed_public=public,**ctx)
    def api(self,i=0):return self.client.get(f'/api/public/actors/id/{self.actors[i].pk}/')
    def cutover(self):PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,approval_reference='SYNTHETIC MAPPING ONLY',actor_id=self.user.pk)
    def test_additive_target_preserves_real_legacy_until_mapping(self):
        response=self.api();self.assertEqual(response.status_code,200,response.content);payload=response.json()
        self.assertEqual(payload['municipalities'],'Legacy visible actor place');self.assertEqual(payload['structured_places'],[])
        self.assertEqual(payload['people'][0]['municipality'],'Legacy visible person place');self.assertEqual(payload['people'][0]['structured_places'][0]['name'],'Person public synthetic location')
        self.assertNotIn('Private synthetic location',response.content.decode());self.assertNotIn('Private provenance',response.content.decode())
    def test_api_html_and_list_only_explicit_public_links_after_cutover(self):
        self.cutover()
        for i in (0,1):
            payload=self.api(i).json();self.assertEqual(len(payload['structured_places']),i)
            text='Public synthetic location, England, GB'if i else''
            self.assertEqual(payload['municipalities'],text)
            self.assertEqual(payload['people'][0]['municipality'],'Person public synthetic location, England, GB')
            html=self.client.get(f'/public/actors/id/{self.actors[i].pk}/')
            if html.status_code==404:
                from django.urls import reverse
                html=self.client.get(reverse('public-actor-detail',kwargs={'actor_id':self.actors[i].pk}))
            self.assertEqual(html.status_code,200,html.content)
            self.assertNotIn('Private synthetic location',html.content.decode());self.assertNotIn('Legacy visible',html.content.decode())
            if i:self.assertIn('Public synthetic location',html.content.decode())
        listing=self.client.get('/api/public/actors/');self.assertEqual(listing.status_code,200);self.assertNotIn('Private synthetic location',listing.content.decode())
    def test_private_and_legacy_location_cannot_drive_target_search_after_cutover(self):
        self.cutover()
        for query in ('Private synthetic location','Legacy visible actor place'):
            response=self.client.get('/api/public/actors/',{'q':query});self.assertEqual(response.status_code,200,response.content);self.assertEqual(response.json(),[])
        response=self.client.get('/api/public/actors/',{'q':'Public synthetic location'})
        self.assertEqual([r['canonical_id']for r in response.json()],[self.actors[1].pk])
    def test_person_place_follows_each_person_publication_edge(self):
        self.cutover()
        state=contact_writes.read_contact_profile(**self.ctx)
        relation=fixtures.ContactWriteTests.relation(self,0,publish_person=False)
        contact_writes.write_contact_profile(expected_revision=state['revision'],operation_id=str(uuid.uuid4()),full_name=state['full_name'],contact_patch={'action':'KEEP'},relation_patch=[relation],confirmed_public=True,**self.ctx)
        self.assertEqual(self.api(0).json()['people'],[])
        self.assertEqual(len(self.api(1).json()['people'][0]['structured_places']),1)
    def test_gate_rollback_after_marker_fails_closed_and_no_map_route(self):
        self.cutover()
        with override_settings(STRUCTURED_PLACE_PUBLIC_ENABLED=False):
            response=self.api();self.assertEqual(response.status_code,503);self.assertIn('no-store',response['Cache-Control'])
        self.assertEqual(self.client.get(f'/api/public/people/{self.person.pk}/map/').status_code,404)
        data=self.api(1).json()['structured_places'][0]
        self.assertFalse({'raw_text','provenance','latitude','longitude','tenant_id','person_id'}&set(data))
    def test_additive_private_profile_read_is_scoped_and_write_gate_reflected(self):
        from crm.services import managed_profiles
        state=managed_profiles.read_profile(**self.ctx)
        self.assertEqual(state['structured_places']['rows'][0]['place_id'],self.locations[2])
        with override_settings(PLACE_WRITE_ENABLED=False):self.assertFalse(place_relations.read(**self.ctx)['can_write'])
        with override_settings(PLACE_READ_ENABLED=False):self.assertNotIn('structured_places',managed_profiles.read_profile(**self.ctx))
