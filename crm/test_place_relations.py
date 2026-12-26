import uuid
from unittest.mock import patch
from django.test import TransactionTestCase,override_settings
from django.db import connection,transaction,DatabaseError,InterfaceError
from rest_framework.test import APIClient
from crm import test_places as place_fixtures
FLAGS=place_fixtures.FLAGS
from crm.test_phase6a1_foundation import fixture_bound,fixture_assignment
from crm.models import Organization,Person,OrganizationTenantAssignment,PersonTenantAssignment,OrganizationPerson,OrganizationPlace,PersonPlace,PlaceRelationCommit,PlaceDomainAuthority,Tenant
from crm.services import place_relations as service,places,sharing_access as access

@override_settings(**FLAGS)
class PlaceRelationTests(TransactionTestCase):
    def setUp(self):
        place_fixtures.PlaceTests.setUp(self)
        self.actor=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.domain,name='Synthetic actor',municipalities='Legacy actor place',is_published=True)
        self.person=fixture_bound(Person,tenant=self.tenant,sharing_domain=self.domain,full_name='Synthetic person',municipality='Legacy person place')
        self.actor_assignment=fixture_assignment(OrganizationTenantAssignment,tenant=self.tenant,organization=self.actor)
        self.person_assignment=fixture_assignment(PersonTenantAssignment,tenant=self.tenant,person=self.person)
        OrganizationPerson.objects.create(tenant=self.tenant,organization=self.actor,person=self.person,publish_person=True)
        self.place=places.create(operation_id=str(uuid.uuid4()),manual=place_fixtures.PlaceTests.manual(self),**self.ctx)['place']['id']
        self.other=places.create(operation_id=str(uuid.uuid4()),manual=place_fixtures.PlaceTests.manual(self,'Other location',region='Trøndelag'),**self.ctx)['place']['id']
        self.base=dict(self.ctx)
        self.ctx=self.base|dict(entity_type='organization',entity_id=self.actor.pk,assignment_id=self.actor_assignment.pk)
    def row(self,place_id=None,**kw):return dict(key=str(uuid.uuid4()),id=None,place_id=place_id or self.place,role='BASE',is_primary=False,is_public=False,active=True,raw_text='Synthetic raw location',action='SET')|kw
    def read(self,ctx=None):return service.read(**(ctx or self.ctx))
    def save(self,rows,ctx=None,**kw):
        ctx=ctx or self.ctx
        return service.write(**(dict(revision=self.read(ctx)['revision'],operation_id=str(uuid.uuid4()),rows=rows,confirmed_public=False)|kw),**ctx)
    def old_rows(self,ctx=None):
        return [dict(key=str(r['id']),**{k:r[k]for k in ('id','place_id','role','is_primary','is_public','active','raw_text')},action='KEEP')for r in self.read(ctx)['rows']]

    def test_editor_preserves_alias_when_public_flag_changes_and_disambiguates_names(self):
        from crm.services import managed_cards, place_sources
        source = place_fixtures.PlaceTests.source(self, "5503")
        selected = places.create(operation_id=str(uuid.uuid4()),
                                  source_key=place_sources.record_key(source), **self.base)["place"]
        Organization.objects.filter(pk=self.actor.pk).update(municipalities="HARSTAD")
        twin = places.create(operation_id=str(uuid.uuid4()), manual=place_fixtures.PlaceTests.manual(
            self, region="Trøndelag", municipality="Trondheim"), **self.base)["place"]
        def card():
            return managed_cards.details(self.base, "organization", [self.actor.pk])[self.actor.pk]
        self.save([self.row(selected["id"], is_primary=True, raw_text="HARSTAD"),
                   self.row(self.place), self.row(twin["id"])])
        self.assertEqual(card()["place_text"], "Harstad")
        self.assertIn("Hárstták", card()["place_search"])
        rows = self.old_rows()
        primary = next(r for r in rows if r["is_primary"])
        primary.update(action="SET", is_public=True)
        self.save(rows, confirmed_public=True)
        self.assertEqual(card()["place_text"], "Harstad")
        with override_settings(STRUCTURED_PLACE_PUBLIC_ENABLED=True), patch(
                "crm.services.place_public.authoritative", return_value=True):
            visible = managed_cards.actor_preview(self.base, self.actor)["places"]
            self.assertEqual(len(visible), 1)
            self.assertIn("Harstad", visible[0])
        self.assertEqual(len(set(card()["place_names"])), 3)
        self.assertTrue(any("Bodø" in s for s in card()["place_names"]))
        self.assertTrue(any("Trondheim" in s for s in card()["place_names"]))
        rows = self.old_rows()
        for row in rows:
            row.update(action="SET", is_primary=row["place_id"]==self.place)
        self.save(rows, confirmed_public=True)
        self.assertEqual(card()["place_text"], "Synthetic locality")
        self.assertIn("Harstad", card()["place_names"])

    def test_multiple_places_primary_swap_and_all_legacy_fields_preserved(self):
        self.save([self.row(is_primary=True),self.row(self.other,role='ACTIVITY_LOCATION')])
        rows=self.old_rows()
        for i,r in enumerate(rows):r.update(action='SET',is_primary=i==1)
        self.save(rows)
        self.assertEqual(OrganizationPlace.objects.filter(is_primary=True).get().place_id,self.other)
        self.actor.refresh_from_db();self.person.refresh_from_db()
        self.assertEqual(self.actor.municipalities,'Legacy actor place');self.assertEqual(self.person.municipality,'Legacy person place')
        self.assertEqual(OrganizationPlace.objects.filter(is_public=True).count(),0)

    def test_publication_explicit_confirmation_and_capability(self):
        with self.assertRaisesMessage(service.RelationError,'PUBLICATION_CONFIRMATION_REQUIRED'):self.save([self.row(is_public=True)])
        with patch.object(access,'CAPABILITY_ROLES',access.CAPABILITY_ROLES|{access.Capability.PUBLISH:frozenset()}):
            with self.assertRaises(Exception):self.save([self.row(is_public=True)],confirmed_public=True)
        self.assertEqual(OrganizationPlace.objects.count(),0)
        self.save([self.row(is_public=True)],confirmed_public=True)
        self.assertEqual(PlaceRelationCommit.objects.get().organization_ids,[self.actor.pk])

    def test_person_places_share_identity_without_person_coordinates_or_provider_calls(self):
        ctx=self.base|dict(entity_type='person',entity_id=self.person.pk,assignment_id=self.person_assignment.pk)
        with patch('crm.services.place_sources.build_opener',side_effect=AssertionError('No provider')):
            self.save([self.row(is_primary=True)],ctx)
        self.assertEqual(PersonPlace.objects.get().place_id,self.place)
        self.assertNotIn('latitude',{f.name for f in PersonPlace._meta.fields})
        rows=self.old_rows(ctx);rows[0].update(action='SET',is_public=True)
        self.save(rows,ctx,confirmed_public=True)
        self.assertEqual(PlaceRelationCommit.objects.order_by('-pk').first().organization_ids,[self.actor.pk])

    def test_duplicates_multiple_primary_and_scope_changes_fail_atomically(self):
        for rows in ([self.row(is_primary=True),self.row(self.other,is_primary=True)],[self.row(),self.row()]):
            with self.assertRaises(service.RelationError):self.save(rows)
        wrong=self.ctx|{'sharing_domain_id':self.domain.pk+999}
        with self.assertRaises(Exception):service.read(**wrong)
        self.assertEqual(OrganizationPlace.objects.count(),0)
        self.save([self.row()]);r=self.old_rows();r[0].update(action='SET',place_id=self.other)
        with self.assertRaisesMessage(service.RelationError,'PLACE_LINK_IDENTITY_IMMUTABLE'):self.save(r)

    def test_stale_unknown_commit_and_scoped_uuid_readback(self):
        before=self.read()['revision'];op=str(uuid.uuid4());commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost ack')
        with patch.object(connection,'_commit',side_effect=lost):
            with self.assertRaisesMessage(Exception,'WRITE_OUTCOME_REQUIRES_READBACK'):service.write(revision=before,operation_id=op,rows=[self.row()],confirmed_public=False,**self.ctx)
        self.assertEqual(OrganizationPlace.objects.count(),1)
        self.assertTrue(service.read_back(operation_id=op,before_revision=before,**self.ctx)['current'])
        self.assertFalse(service.read_back(operation_id=op,before_revision='0'*64,**self.ctx)['committed'])
        with self.assertRaisesMessage(service.RelationError,'STALE_REVISION'):service.write(revision=before,operation_id=str(uuid.uuid4()),rows=self.old_rows(),confirmed_public=False,**self.ctx)

    def test_remove_is_explicit_and_preserves_history(self):
        self.save([self.row()])
        with self.assertRaisesMessage(service.RelationError,'EXPLICIT_PLACE_REMOVAL_REQUIRED'):self.save([])
        rows=self.old_rows();rows[0]['action']='REMOVE';self.save(rows)
        link=OrganizationPlace.objects.get();self.assertFalse(link.active);self.assertEqual(link.raw_text,'Synthetic raw location')
        self.assertEqual(PlaceRelationCommit.objects.count(),2)
        with self.assertRaises(DatabaseError),transaction.atomic():
            with connection.cursor()as c:c.execute('DELETE FROM crm_organizationplace')

    def test_raw_link_scope_or_writer_without_receipt_is_rejected(self):
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationPlace.objects.create(organization=self.actor,sharing_domain=self.domain,place_id=self.place)
        with self.assertRaises(DatabaseError),transaction.atomic():PersonPlace.objects.create(person=self.person,sharing_domain=self.domain,place_id=self.place)
        self.save([self.row()]);link=OrganizationPlace.objects.get()
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationPlace.objects.filter(pk=link.pk).update(is_public=True)

    def test_api_assignment_scope_and_no_context_from_body(self):
        client=APIClient();client.force_authenticate(self.user)
        url=f'/api/tenants/{self.tenant.pk}/place-profiles/organization/{self.actor.pk}/'
        response=client.get(url);self.assertEqual(response.status_code,200,response.content);self.assertIn('no-store',response['Cache-Control'])
        payload={'revision':response.json()['revision'],'operation_id':str(uuid.uuid4()),'rows':[self.row()],'confirmed_public':False}
        response=client.put(url,payload,format='json');self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(client.get(f'/api/tenants/{self.tenant.pk+100}/place-profiles/organization/{self.actor.pk}/').status_code,404)

    def test_aggregate_references_are_canonical_not_per_tenant(self):
        from crm.models import TenantMembership,SharingAgreementAcceptance
        other=fixture_bound(Tenant,name='Other',slug='other-place-tenant',sharing_domain=self.domain)
        TenantMembership.objects.create(user=self.user,tenant=other,role='redigerer')
        assignment=fixture_assignment(OrganizationTenantAssignment,organization=self.actor,tenant=other)
        self.save([self.row()]);ctx=self.ctx|{'tenant_id':other.pk,'assignment_id':assignment.pk}
        self.assertEqual(self.read(ctx)['rows'][0]['id'],self.read()['rows'][0]['id'])
        self.assertNotEqual(self.read(ctx)['revision'],self.read()['revision'])
        self.assertEqual(OrganizationPlace.objects.count(),1)

    def test_person_publication_covers_every_published_actor_assignment(self):
        other=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.domain,name='Other public actor',is_published=True)
        OrganizationPerson.objects.create(tenant=self.tenant,organization=other,person=self.person,publish_person=True)
        ctx=self.base|dict(entity_type='person',entity_id=self.person.pk,assignment_id=self.person_assignment.pk)
        with self.assertRaisesMessage(service.RelationError,'PUBLIC_ACTOR_ASSIGNMENT_REQUIRED'):self.save([self.row(is_public=True)],ctx,confirmed_public=True)
        self.assertEqual(PersonPlace.objects.count(),0)
        fixture_assignment(OrganizationTenantAssignment,tenant=self.tenant,organization=other)
        self.save([self.row(is_public=True)],ctx,confirmed_public=True)
        self.assertEqual(PlaceRelationCommit.objects.get().organization_ids,[self.actor.pk,other.pk])

    def test_global_place_revision_and_publication_link_changes_make_draft_stale(self):
        from crm.models import GlobalPlaceGrant
        self.save([self.row()]);before=self.read()['revision'];current=places.serialize(places.Place.objects.get(pk=self.place))
        GlobalPlaceGrant.objects.create(user=self.user,granted_by=self.user,approval_reference='SYNTHETIC')
        places.govern(place_id=self.place,expected_revision=current['revision_token'],operation_id=str(uuid.uuid4()),action='RENAME',confirmed_global=True,name='Global corrected location',**self.base)
        with self.assertRaisesMessage(service.RelationError,'STALE_REVISION'):service.write(revision=before,operation_id=str(uuid.uuid4()),rows=self.old_rows(),confirmed_public=False,**self.ctx)
        ctx=self.base|dict(entity_type='person',entity_id=self.person.pk,assignment_id=self.person_assignment.pk)
        before=self.read(ctx)['revision']
        OrganizationPerson.objects.filter(person=self.person).update(publish_person=False)
        with self.assertRaisesMessage(service.RelationError,'STALE_REVISION'):service.write(revision=before,operation_id=str(uuid.uuid4()),rows=[self.row()],confirmed_public=False,**ctx)

    def test_unchanged_keep_does_not_rewrite_history(self):
        self.save([self.row(is_primary=True)]);link=OrganizationPlace.objects.get();stamp=link.updated_at
        with self.assertRaisesMessage(service.RelationError,'NO_CHANGES'):self.save(self.old_rows())
        link.refresh_from_db();self.assertEqual(link.updated_at,stamp);self.assertEqual(link.revision,1)

    def test_reverse_guard_rejects_semantic_history_and_repeatable_read(self):
        import importlib
        from types import SimpleNamespace
        guard=importlib.import_module('crm.migrations.0053_typed_place_relations').require_unused
        self.save([self.row()])
        with transaction.atomic(),self.assertRaisesMessage(RuntimeError,'code-only rollback'):guard(None,SimpleNamespace(connection=connection))
        with transaction.atomic():
            with connection.cursor()as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            with self.assertRaisesMessage(RuntimeError,'READ COMMITTED'):guard(None,SimpleNamespace(connection=connection))

    def test_same_revision_two_writers_produces_one_commit_and_one_stale(self):
        import threading
        from django.db import close_old_connections
        before=self.read()['revision'];barrier=threading.Barrier(2);result=[]
        def writer(place):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                service.write(revision=before,operation_id=str(uuid.uuid4()),rows=[self.row(place)],confirmed_public=False,**self.ctx)
                result.append('committed')
            except Exception as e:result.append(str(e))
            finally:close_old_connections()
        threads=[threading.Thread(target=writer,args=(p,))for p in (self.place,self.other)]
        for t in threads:t.start()
        for t in threads:t.join(timeout=10)
        self.assertCountEqual(result,['committed','STALE_REVISION']);self.assertEqual(PlaceRelationCommit.objects.count(),1)

    def test_fail_after_rows_before_receipt_rolls_back_without_partial_links(self):
        with patch('crm.services.place_relations.PlaceRelationCommit.objects.create',side_effect=RuntimeError('synthetic receipt failure')):
            with self.assertRaises(RuntimeError):self.save([self.row()])
        self.assertEqual(OrganizationPlace.objects.count(),0);self.assertEqual(PlaceRelationCommit.objects.count(),0)

    def test_place_cutover_requires_complete_approved_mapping_and_fences_legacy(self):
        from crm.models import SharingDomainAuthority
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        with self.assertRaises(DatabaseError),transaction.atomic():
            PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,approval_reference='SYNTHETIC',actor_id=self.user.pk)
        prepare_synthetic_cutover(self.domain)
        SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC',code_baseline='a'*40)
        with self.assertRaises(DatabaseError),transaction.atomic():
            PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,approval_reference='SYNTHETIC',actor_id=self.user.pk)
        self.save([self.row()])
        ctx=self.base|dict(entity_type='person',entity_id=self.person.pk,assignment_id=self.person_assignment.pk)
        self.save([self.row()],ctx)
        PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,approval_reference='SYNTHETIC',actor_id=self.user.pk)
        with self.assertRaises(DatabaseError),transaction.atomic():Organization.objects.filter(pk=self.actor.pk).update(municipalities='Bypass')
        with self.assertRaises(DatabaseError),transaction.atomic():Person.objects.filter(pk=self.person.pk).update(municipality='Bypass')
        self.actor.refresh_from_db();self.person.refresh_from_db()
        self.assertEqual(self.actor.municipalities,'Legacy actor place');self.assertEqual(self.person.municipality,'Legacy person place')

    def test_reader_and_wrong_assignment_do_not_inherit_legacy_superuser_writes(self):
        self.membership.role='leser';self.membership.save()
        self.assertFalse(self.read()['can_write'])
        with self.assertRaisesMessage(service.RelationError,'CAPABILITY_DENIED'):self.save([self.row()])
        self.assertEqual(OrganizationPlace.objects.count(),0)
        with self.assertRaises(Exception):service.read(**(self.ctx|{'assignment_id':self.actor_assignment.pk+500}))

    def test_role_and_primary_swap_releases_unique_slots_atomically(self):
        self.save([self.row(role='BASE',is_primary=True),self.row(role='OTHER')])
        before=self.old_rows();ids=[r['id']for r in before]
        before[0].update(action='SET',role='OTHER',is_primary=False)
        before[1].update(action='SET',role='BASE',is_primary=True)
        self.save(before)
        after=self.read()['rows']
        self.assertEqual([r['id']for r in after],ids)
        self.assertEqual([(r['role'],r['is_primary'],r['active'])for r in after],[('OTHER',False,True),('BASE',True,True)])
        self.assertEqual(PlaceRelationCommit.objects.count(),2)

    def test_cutover_marker_rejects_unknown_operator_and_old_snapshot(self):
        with self.assertRaisesMessage(DatabaseError,'operator'),transaction.atomic():
            PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,approval_reference='SYNTHETIC',actor_id=99999999)
        with transaction.atomic():
            with connection.cursor()as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            with self.assertRaisesMessage(DatabaseError,'READ COMMITTED'):
                with transaction.atomic():PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,approval_reference='SYNTHETIC',actor_id=self.user.pk)
