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
    @override_settings(STRUCTURED_PLACE_PUBLIC_ENABLED=True, CONTACT_PUBLIC_PROJECTION_ENABLED=True,
                       CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_editor_publication_uses_private_place_preview(self):
        self.cutover()
        self.client.force_authenticate(self.user)
        response = self.client.get(f"/api/tenants/{self.tenant.pk}/managed-profiles/organization/{self.actors[0].pk}/")
        self.assertEqual(response.status_code,200)
        projection=response.data["publication"]
        self.assertIn("Person public synthetic location",projection["people"][0]["municipality"])
        self.assertNotIn("Legacy visible person place",str(projection))
        self.assertNotIn("Private synthetic location",str(projection))
        url = f"/api/tenants/{self.tenant.pk}/contact-profiles/{self.person.pk}/"
        before = self.client.get(url).data
        self.assertEqual(before["public_places"], ["Person public synthetic location, England, GB"])
        state = place_relations.read(**self.ctx)
        row = PersonPlace.objects.get(person=self.person)
        place_relations.write(revision=state["revision"],operation_id=str(uuid.uuid4()),
            rows=[dict(key=str(row.pk),id=row.pk,place_id=row.place_id,role="BASE",is_primary=True,
                       is_public=False,active=True,raw_text="Private",action="SET")],
            confirmed_public=True,**self.ctx)
        after = self.client.get(url).data
        self.assertEqual(after["public_places"], [])
        self.assertNotEqual(before["revision"], after["revision"])

    def test_import_cannot_promise_to_publish_existing_private_link_or_two_primary_places(self):
        from types import SimpleNamespace
        from crm.models import Place
        from crm.services.import_v2.completion_plan import _places
        from crm.services.import_v2 import jobs
        actor = Organization.objects.get(pk=self.actors[0].pk)
        for index, code in enumerate(["PLACE_LINK_CONFLICT", "MULTIPLE_PRIMARY_PLACES"]):
            profile = SimpleNamespace(ctx={"entity_type": "organization"}, places=[
                (Place.objects.get(pk=self.locations[index]), {"is_public": True, "is_primary": True}, 0, ""),
            ])
            with self.assertRaisesMessage(jobs.DraftError, code):
                _places(actor, profile)

    def test_import_plan_keeps_legacy_text_and_projects_additional_places_like_public(self):
        from types import SimpleNamespace
        from crm.models import Place
        from crm.services.import_v2.completion_plan import _places
        person = Person.objects.get(pk=self.person.pk)
        profile = SimpleNamespace(ctx={"entity_type": "person"}, places=[
            (Place.objects.get(pk=self.locations[0]), {"is_public": False}, 0, "private"),
            (Place.objects.get(pk=self.locations[1]), {"is_public": True}, 1, "private"),
        ])
        for marker in (False, True):
            if marker:
                self.cutover()
            current = self.api().json()["people"][0]
            before, after = _places(person, profile)
            self.assertEqual(before, (current["municipality"], current["structured_places"]))
            self.assertEqual([p["place_id"] for p in after[1]], [self.locations[2], self.locations[1]])
            self.assertNotIn("private", str(after).lower())
            self.assertEqual(after[0], "; ".join(p["label"] for p in after[1]) if marker else person.municipality)
            actor = Organization.objects.get(pk=self.actors[1].pk)
            original = self.api(1).json()
            old, new = _places(actor, SimpleNamespace(ctx={"entity_type": "organization"}, places=[]))
            self.assertEqual(old, new)
            self.assertEqual(old, (original["municipalities"], original["structured_places"]))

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

    def test_contact_preview_matches_public_places_and_draft_publication_choice(self):
        self.cutover();state=contact_writes.read_contact_profile(**self.ctx)
        edge=state['relations'][0]
        relation={k:edge[k]for k in ('organization_id','role','title','status','publish_person')}
        relation['public_contact_keys']=[str(c)for c in edge['public_contact_ids']]
        preview=contact_writes.preview_contact(full_name=state['full_name'],contact_patch={'action':'KEEP'},relation=relation,**self.ctx)
        actual=self.api(0).json()['people'][0]
        self.assertEqual(preview['people'][0]['municipality'],actual['municipality'])
        self.assertEqual(preview['people'][0]['structured_places'],actual['structured_places'])
        self.assertNotIn('Legacy visible person place',str(preview))
        off=contact_writes.preview_contact(full_name=state['full_name'],contact_patch={'action':'KEEP'},relation=relation|{'publish_person':False},**self.ctx)
        self.assertEqual(off['people'],[])
        link=PersonPlace.objects.get(person=self.person);ctx=self.ctx
        rows=place_relations.read(**ctx)['rows'];draft=[]
        for r in rows:draft.append({k:r[k]for k in ('id','place_id','role','is_primary','active','raw_text')}|{'key':str(r['id']),'action':'SET','is_public':False})
        place_relations.write(revision=place_relations.read(**ctx)['revision'],operation_id=str(uuid.uuid4()),rows=draft,confirmed_public=True,**ctx)
        private=contact_writes.preview_contact(full_name=state['full_name'],contact_patch={'action':'KEEP'},relation=relation,**ctx)
        self.assertEqual(private['people'][0]['municipality'],'');self.assertEqual(private['people'][0]['structured_places'],[])

    def test_prefetched_place_and_contact_projection_has_constant_query_count(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from crm.services import canonical_public,contact_public
        mode=canonical_public._mode.set(True);place_mode=place_public._mode.set(True);cache=place_public._cache.set({'authority':{},'projections':{}})
        try:
            actors=list(place_public.prefetch_actors(contact_public.prefetch_people(Organization.objects.filter(is_published=True))))
            with CaptureQueriesContext(connection)as queries:
                for actor in actors:
                    place_public.actor_places(actor);place_public.actor_text(actor)
                    contact_public.target_people(actor);place_public.credits(actor,include_people=True)
            self.assertLessEqual(len(queries),1,[q['sql']for q in queries])
        finally:canonical_public._mode.reset(mode);place_public._mode.reset(place_mode);place_public._cache.reset(cache)

    def test_source_attribution_is_minimized_and_visible_in_public_html(self):
        from crm.services import place_sources as sources
        for ns,code,label in [('SSB_KLASS_104','18','SSB Klass'),('KARTVERKET_SSR_STED','586988','© Kartverket')]:
            source=next(r for r in sources.catalog()['records']if r['namespace']==ns and r['external_id']==code and sources.current(r))
            place=places.create(operation_id=str(uuid.uuid4()),source_key=sources.record_key(source),**self.base)['place']['id']
            actor=self.actors[1];assignment=OrganizationTenantAssignment.objects.get(organization=actor,tenant=self.tenant)
            ctx=self.base|dict(entity_type='organization',entity_id=actor.pk,assignment_id=assignment.pk);state=place_relations.read(**ctx)
            rows=[{k:r[k]for k in ('id','place_id','role','is_primary','is_public','active','raw_text')}|{'key':str(r['id']),'action':'KEEP'}for r in state['rows']]
            rows.append(dict(key='source',id=None,place_id=place,role='ACTIVITY_LOCATION',is_primary=False,is_public=True,active=True,raw_text='Not public',action='SET'))
            place_relations.write(revision=state['revision'],operation_id=str(uuid.uuid4()),rows=rows,confirmed_public=True,**ctx)
            payload=self.api(1).json();row=next(p for p in payload['structured_places']if p['place_id']==place)
            self.assertEqual(row['attributions'][0]['label'],label);self.assertEqual(row['attributions'][0]['license'],'CC BY 4.0')
            from django.urls import reverse
            html=self.client.get(reverse('public-actor-detail',kwargs={'actor_id':actor.pk}));self.assertEqual(html.status_code,200,html.content);self.assertIn(label,html.content.decode())


    def test_preview_gate_rollback_after_marker_never_returns_legacy(self):
        self.cutover();state=contact_writes.read_contact_profile(**self.ctx);edge=state['relations'][0]
        relation={k:edge[k]for k in ('organization_id','role','title','status','publish_person')}
        relation['public_contact_keys']=[str(c)for c in edge['public_contact_ids']]
        with override_settings(STRUCTURED_PLACE_PUBLIC_ENABLED=False):
            with self.assertRaisesMessage(contact_writes.ContactWriteError,'PLACE_PUBLIC_UNAVAILABLE'):
                contact_writes.preview_contact(full_name=state['full_name'],contact_patch={'action':'KEEP'},relation=relation,**self.ctx)
            self.client.force_authenticate(self.user)
            response=self.client.post(f'/api/tenants/{self.tenant.pk}/contact-profiles/{self.person.pk}/preview/',{'full_name':state['full_name'],'contact_patch':{'action':'KEEP'},'relation':relation},format='json')
            self.assertEqual(response.status_code,503,response.content)
            self.assertNotIn('Legacy visible person place',response.content.decode())
