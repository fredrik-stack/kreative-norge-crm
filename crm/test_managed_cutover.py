"""Initial authority must not strand private data or lose its legacy owner."""
from uuid import uuid4
from django.db import connection,transaction,DatabaseError
from django.test import TransactionTestCase,override_settings
from crm import test_image_home as home_fixtures,test_phase6a2_backfill as threads
from crm.models import (Organization,Person,SharingDomainAuthority,OrganizationNoteOverlay,OrganizationTenantAssignment,TenantNoteCopyBatch,OrganizationImageHome)
from crm.test_phase6a1_foundation import fixture_bound,fixture_assignment
from crm.test_cutover_helpers import prepare_synthetic_cutover
from crm.services import managed_profiles as profiles

@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True)
class ManagedCutoverTests(TransactionTestCase):
    def setUp(self):
        home_fixtures.ImageHomeTests.setUp(self)
        self.orgs=[fixture_bound(Organization,tenant=self.tenants[0],sharing_domain=self.domain,name='Synthetic source',note=value) for value in (None,'',' \t\r\n','Synthetic private text')]
        self.person=fixture_bound(Person,tenant=self.tenants[1],sharing_domain=self.domain,full_name='Synthetic person',note=None)
        prepare_synthetic_cutover(self.domain)
    def ready(self):
        with connection.cursor() as cursor:cursor.execute('SELECT crm_profile_cutover_ready(%s)',[self.domain.pk]);return cursor.fetchone()[0]
    def mark(self):
        with transaction.atomic():
            with connection.cursor() as cursor:cursor.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
            SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC ONLY',code_baseline='d'*40)
    def blocked(self):
        self.assertFalse(self.ready())
        with self.assertRaisesMessage(DatabaseError,'Fresh verified profile cutover required'):self.mark()
        self.assertFalse(SharingDomainAuthority.objects.exists())
    def test_exact_copy_and_initial_homes_are_read_only_cutover_evidence(self):
        self.assertTrue(self.ready());self.assertEqual(TenantNoteCopyBatch.objects.get().state,'COMMITTED_VERIFIED')
        self.assertEqual(OrganizationImageHome.objects.count(),4)
        for org in self.orgs:
            overlay=OrganizationNoteOverlay.objects.filter(assignment__organization=org).first()
            if org.note is None:self.assertIsNone(overlay)
            else:self.assertEqual((overlay.note,overlay.revision,overlay.is_deleted),(org.note,0,False))
        with transaction.atomic():
            with connection.cursor() as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            self.assertTrue(self.ready())
        self.mark();self.assertEqual(SharingDomainAuthority.objects.count(),1)
    def test_source_change_null_empty_and_whitespace_are_not_normalized(self):
        Organization.objects.filter(pk=self.orgs[1].pk).update(note=' ')
        self.blocked()
        Organization.objects.filter(pk=self.orgs[1].pk).update(note='')
        self.assertTrue(self.ready())
        Organization.objects.filter(pk=self.orgs[2].pk).update(note=None)
        self.blocked()
    def test_null_source_must_not_have_an_overlay(self):
        assignment=OrganizationTenantAssignment.objects.get(organization=self.orgs[0],tenant=self.tenants[0])
        OrganizationNoteOverlay.objects.create(assignment=assignment,note=None)
        self.blocked()
    def test_foreign_overlay_and_missing_initial_home_block_without_repair(self):
        other=fixture_assignment(OrganizationTenantAssignment,organization=self.orgs[3],tenant=self.tenants[1])
        OrganizationNoteOverlay.objects.create(assignment=other,note='Foreign synthetic')
        self.blocked()
        self.assertEqual(OrganizationNoteOverlay.objects.get(assignment=other).note,'Foreign synthetic')
    def test_missing_own_assignment_blocks(self):
        fixture_bound(Person,tenant=self.tenants[0],sharing_domain=self.domain,full_name='Unassigned synthetic',note=None)
        self.blocked()
    def test_missing_initial_home_blocks_even_with_valid_assignment(self):
        org=fixture_bound(Organization,tenant=self.tenants[0],sharing_domain=self.domain,name='No initial home',note=None)
        fixture_assignment(OrganizationTenantAssignment,organization=org,tenant=self.tenants[0])
        self.blocked()
    def test_unbound_legacy_profile_blocks(self):
        Organization.objects.create(tenant=self.tenants[0],name='Unbound synthetic',note=None)
        self.blocked()
    def test_exact_values_without_committed_copy_provenance_are_insufficient(self):
        batch=TenantNoteCopyBatch.objects.get();receipt=dict(batch.receipt);receipt['changes']=[]
        TenantNoteCopyBatch.objects.filter(pk=batch.pk).update(receipt=receipt)
        self.blocked();self.assertEqual(OrganizationNoteOverlay.objects.count(),3)
    def test_cross_tenant_internal_tag_link_blocks_initial_cutover(self):
        from crm.models import InternalTag
        foreign=InternalTag.objects.create(tenant=self.tenants[1],name='Synthetic private foreign')
        self.orgs[0].internal_tags.add(foreign)
        self.blocked()
        self.assertTrue(self.orgs[0].internal_tags.filter(pk=foreign.pk).exists())

    def test_copy_batch_must_be_committed_verified(self):
        TenantNoteCopyBatch.objects.all().update(state='FAILED')
        self.blocked()
    def test_queued_authority_rechecks_note_after_legacy_commit(self):
        with transaction.atomic():
            Organization.objects.filter(pk=self.orgs[1].pk).update(note='New synthetic editorial value')
            thread,errors=threads.LegacyBackfillTests.thread(self,self.mark)
            threads.LegacyBackfillTests._wait_for_lock_waiter(self)
        thread.join(8);self.assertFalse(thread.is_alive());self.assertEqual(len(errors),1);self.assertIsInstance(errors[0],DatabaseError)
        self.assertFalse(SharingDomainAuthority.objects.exists())
    def test_later_delete_and_flag_rollback_never_resurrect_legacy_note(self):
        self.mark();org=self.orgs[3];assignment=OrganizationTenantAssignment.objects.get(organization=org,tenant=self.tenants[0])
        ctx=self.ctx|{'entity_type':'organization','entity_id':org.pk,'assignment_id':assignment.pk}
        before=profiles.read_profile(**ctx)
        profiles.write_profile(expected_revision=before['revision'],operation_id=str(uuid4()),values={},note_patch={'action':'delete'},**ctx)
        self.assertEqual(profiles.read_profile(**ctx)['note']['state'],'deleted')
        org.refresh_from_db();self.assertEqual(org.note,'Synthetic private text')
        with override_settings(TENANT_NOTE_OVERLAYS_ENABLED=False,STRICT_TENANT_ACCESS_ENABLED=False):
            with self.assertRaises(profiles.ManagedProfileError):profiles.read_profile(**ctx)
            with self.assertRaises(DatabaseError),transaction.atomic():Organization.objects.filter(pk=org.pk).update(note='Resurrect')
        self.assertEqual(profiles.read_profile(**ctx)['note']['state'],'deleted')

    def test_reverse_guard_rejects_old_repeatable_read_snapshot(self):
        from importlib import import_module
        from types import SimpleNamespace
        guard=import_module('crm.migrations.0048_managed_cutover_readiness').reverse_empty
        with transaction.atomic():
            with connection.cursor() as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            self.assertEqual(SharingDomainAuthority.objects.count(),0)
            worker,errors=threads.LegacyBackfillTests.thread(self,self.mark);worker.join(5)
            self.assertFalse(worker.is_alive());self.assertEqual(errors,[])
            self.assertEqual(SharingDomainAuthority.objects.count(),0)
            with self.assertRaisesMessage(RuntimeError,'requires READ COMMITTED'):guard(None,SimpleNamespace(connection=connection))
        self.assertEqual(SharingDomainAuthority.objects.count(),1)

    def test_reverse_guard_waits_and_sees_concurrent_authority_commit(self):
        from importlib import import_module
        from types import SimpleNamespace
        guard=import_module('crm.migrations.0048_managed_cutover_readiness').reverse_empty
        def reverse_check():
            with transaction.atomic():
                with connection.cursor() as c:c.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
                guard(None,SimpleNamespace(connection=connection))
        with transaction.atomic():
            SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC ONLY',code_baseline='e'*40)
            worker,errors=threads.LegacyBackfillTests.thread(self,reverse_check)
            threads.LegacyBackfillTests._wait_for_lock_waiter(self)
        worker.join(5);self.assertFalse(worker.is_alive());self.assertEqual(len(errors),1)
        self.assertIsInstance(errors[0],RuntimeError);self.assertIn('after authority transition',str(errors[0]))
        self.assertEqual(SharingDomainAuthority.objects.count(),1)
