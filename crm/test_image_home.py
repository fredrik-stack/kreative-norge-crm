from datetime import timedelta
from uuid import uuid4
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import transaction,connection,DatabaseError
from django.test import TransactionTestCase,override_settings
from django.utils import timezone
from crm.models import (SharingDomain,Tenant,TenantMembership,SharingAgreement,SharingAgreementAcceptance,SharingAgreementRevocation,SharingDomainAuthority,Organization,OrganizationTenantAssignment,OrganizationImageHome,ImageHomeAudit,CanonicalAssignmentAudit)
from crm.test_phase6a1_foundation import fixture_bound,fixture_assignment
from crm.services import image_home as home,canonical_assignments as assignments,sharing_access as access,canonical_writer as core,shared_editorial_tags as locks

@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True)
class ImageHomeTests(TransactionTestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_superuser(username='synthetic-home')
        self.domain=SharingDomain.objects.create(name='Synthetic',slug='synthetic')
        self.tenants=[fixture_bound(Tenant,name=n,slug=n,sharing_domain=self.domain) for n in ('first','second')]
        self.member=TenantMembership.objects.create(user=self.user,tenant=self.tenants[0],role='redigerer')
        self.agreement=SharingAgreement.objects.create(sharing_domain=self.domain,version=1,text='Synthetic only',effective_at=timezone.now()-timedelta(days=1),created_by=self.user)
        self.accepted=SharingAgreementAcceptance.objects.create(user=self.user,tenant=self.tenants[0],agreement=self.agreement)
        self.ctx={'user_id':self.user.pk,'tenant_id':self.tenants[0].pk,'sharing_domain_id':self.domain.pk}
    def mark(self):
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        with transaction.atomic():
            with connection.cursor() as c:c.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
            SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC ONLY',code_baseline='a'*40)
    def legacy(self):
        self.org=fixture_bound(Organization,tenant=self.tenants[0],sharing_domain=self.domain,name='Synthetic',note=None)
        self.own=fixture_assignment(OrganizationTenantAssignment,organization=self.org,tenant=self.tenants[0]);self.other=fixture_assignment(OrganizationTenantAssignment,organization=self.org,tenant=self.tenants[1])
        self.org.refresh_from_db()
        self.scoped=self.ctx|{'entity_type':'organization','entity_id':self.org.pk,'assignment_id':self.own.pk}
        op=str(uuid4());result=home.establish_legacy_home(expected_stamp=str(self.org.canonical_write_stamp),operation_id=op,approval_reference='SYNTHETIC ONLY',code_baseline='b'*40,**self.scoped)
        return result,op
    def create(self,**kwargs):
        args={'values':{'name':'Created synthetic','email':'official@example.invalid'},'tenant_ids':[self.tenants[0].pk],'home_tenant_id':None,'operation_id':str(uuid4())};args.update(kwargs)
        return assignments.create_organization(**args,**self.ctx)
    def test_single_creation_and_receipt_no_legacy_private_side_effect(self):
        self.mark();op=str(uuid4());r=self.create(operation_id=op);org=Organization.objects.get(pk=r['entity_id'])
        self.assertFalse(org.is_published);self.assertIsNone(org.note);self.assertEqual(org.image_home.assignment_id,r['assignment_id'])
        self.assertEqual(org.image_home.revision,1);self.assertEqual(ImageHomeAudit.objects.get().action,'create');self.assertEqual(CanonicalAssignmentAudit.objects.get().tenant_ids,[self.tenants[0].pk])
        self.assertTrue(assignments.read_operation(operation_id=op,**self.ctx)['committed'])
        with self.assertRaisesMessage(assignments.AssignmentError,'OPERATION_ALREADY_COMMITTED'):self.create(operation_id=op)
    def test_multi_requires_explicit_home_operator_and_all_memberships(self):
        self.mark();ids=[t.pk for t in self.tenants]
        with self.assertRaisesMessage(assignments.AssignmentError,'EXPLICIT_IMAGE_HOME_REQUIRED'):self.create(tenant_ids=ids)
        with self.assertRaises(locks.SharedTagError):self.create(tenant_ids=ids,home_tenant_id=ids[1])
        TenantMembership.objects.create(user=self.user,tenant=self.tenants[1],role='redigerer')
        self.user.is_superuser=False;self.user.save()
        with self.assertRaisesMessage(assignments.AssignmentError,'MULTI_ASSIGNMENT_OPERATOR_REQUIRED'):self.create(tenant_ids=ids,home_tenant_id=ids[1])
        self.user.is_superuser=True;self.user.save();r=self.create(tenant_ids=ids,home_tenant_id=ids[1])
        self.assertEqual(OrganizationImageHome.objects.get().assignment.tenant_id,ids[1]);self.assertEqual(OrganizationTenantAssignment.objects.count(),2)
    def test_legacy_home_and_any_editor_transfer_preserve_profile_and_history(self):
        r,op=self.legacy();self.assertTrue(home.read_home_operation(operation_id=op,**self.scoped)['current'])
        self.mark();before=Organization.objects.values().get(pk=self.org.pk);self.user.is_superuser=False;self.user.is_staff=False;self.user.save()
        result=home.transfer_home(expected_revision=r,target_assignment_id=self.other.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped)
        self.assertEqual(result['tenant_id'],self.tenants[1].pk);self.assertEqual(result['revision'],2);self.assertEqual(Organization.objects.values().get(pk=self.org.pk),before)
        self.assertFalse(access.assess_access(**self.scoped,capability=access.Capability.WRITE_IMAGE_HOME).allowed)
        self.assertTrue(access.assess_access(**self.scoped,capability=access.Capability.TRANSFER_IMAGE_HOME).allowed)
        self.assertFalse(home.read_home_operation(operation_id=op,**self.scoped)['current'])
        with self.assertRaisesMessage(home.ImageHomeError,'STALE_REVISION'):home.transfer_home(expected_revision=r,target_assignment_id=self.own.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped)
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationImageHome.objects.all().delete()
    def test_transfer_confirmation_revocation_wrong_scope_and_audit_failure(self):
        r,_=self.legacy();self.mark()
        args={'expected_revision':r,'target_assignment_id':self.other.pk,'operation_id':str(uuid4()),'confirmed':True}
        with self.assertRaisesMessage(home.ImageHomeError,'TRANSFER_CONFIRMATION_REQUIRED'):home.transfer_home(**(args|{'confirmed':False}),**self.scoped)
        with patch.object(ImageHomeAudit.objects,'create',side_effect=DatabaseError('synthetic')):
            with self.assertRaisesMessage(core.CanonicalWriteError,'WRITE_OUTCOME_REQUIRES_READBACK'):home.transfer_home(**args,**self.scoped)
        self.assertEqual(OrganizationImageHome.objects.get().revision,1)
        with self.assertRaises(locks.SharedTagError):home.transfer_home(**args,**(self.scoped|{'tenant_id':self.tenants[1].pk}))
        SharingAgreementRevocation.objects.create(acceptance=self.accepted,actor=self.user)
        with self.assertRaises(locks.SharedTagError):home.transfer_home(**args,**self.scoped)
        self.assertEqual(ImageHomeAudit.objects.count(),1)
    def test_add_own_assignment_matching_privacy_and_home_preservation(self):
        self.mark();r=self.create();org=Organization.objects.get(pk=r['entity_id']);before=OrganizationImageHome.objects.values().get()
        other=self.ctx|{'tenant_id':self.tenants[1].pk};TenantMembership.objects.create(user=self.user,tenant=self.tenants[1],role='redigerer')
        matches=assignments.match_existing(query='Created',**other);self.assertEqual(set(matches[0]),{'id','name','org_number','write_stamp'})
        args={'entity_type':'organization','entity_id':org.pk,'expected_stamp':str(org.canonical_write_stamp),'operation_id':str(uuid4())}
        added=assignments.add_to_own_tenant(**args,**other);self.assertEqual(OrganizationImageHome.objects.values().get(),before)
        self.assertEqual(OrganizationTenantAssignment.objects.get(pk=added['assignment_id']).tenant_id,self.tenants[1].pk)
        with self.assertRaisesMessage(assignments.AssignmentError,'STALE_REVISION'):assignments.add_to_own_tenant(**(args|{'expected_stamp':str(uuid4())}),**other)
        with self.assertRaises(DatabaseError),transaction.atomic():
            fixture_assignment(OrganizationTenantAssignment,organization=org,tenant=self.tenants[0])
    def test_direct_database_bypasses_no_authorized_audit_rollback(self):
        r,_=self.legacy();self.mark()
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationImageHome.objects.all().update(assignment=self.other,revision=2)
        with self.assertRaises(DatabaseError),transaction.atomic():
            from django.db import models
            models.QuerySet(model=Organization).bulk_create([Organization(tenant=self.tenants[0],sharing_domain=self.domain,name='Bypass')])
        with self.assertRaises(DatabaseError),transaction.atomic():
            with connection.cursor() as c:c.execute('UPDATE crm_imagehomeaudit SET confirmed=TRUE')
        self.assertEqual(OrganizationImageHome.objects.get().revision,1);self.assertEqual(Organization.objects.count(),1)
    def test_gates_superuser_without_membership_and_empty_initial_home(self):
        self.mark()
        with override_settings(CANONICAL_WRITER_ENABLED=False):
            with self.assertRaisesMessage(core.CanonicalWriteError,'WRITER_DISABLED'):self.create()
        self.member.delete()
        with self.assertRaises(locks.SharedTagError):self.create()
        self.assertEqual(OrganizationImageHome.objects.count(),0)

    def test_concurrent_transfer_one_winner_and_lost_commit_readback(self):
        import threading
        from django.db import close_old_connections,InterfaceError
        r,_=self.legacy();self.mark();barrier=threading.Barrier(2);results=[]
        def run():
            close_old_connections()
            try:
                barrier.wait(5)
                home.transfer_home(expected_revision=r,target_assignment_id=self.other.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped);results.append('ok')
            except Exception as error:results.append(str(error))
            finally:close_old_connections()
        workers=[threading.Thread(target=run) for _ in range(2)]
        for w in workers:w.start()
        for w in workers:w.join(7);self.assertFalse(w.is_alive())
        self.assertCountEqual(results,['ok','STALE_REVISION'])
        self.assertEqual(ImageHomeAudit.objects.count(),2)
        now=home.home_context(**self.scoped)['revision'];op=str(uuid4());commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost response')
        with patch.object(connection,'_commit',side_effect=lost):
            with self.assertRaisesMessage(core.CanonicalWriteError,'WRITE_OUTCOME_REQUIRES_READBACK'):
                home.transfer_home(expected_revision=now,target_assignment_id=self.own.pk,operation_id=op,confirmed=True,**self.scoped)
        connection.close();self.assertTrue(home.read_home_operation(operation_id=op,**self.scoped)['current'])
        self.assertEqual(OrganizationImageHome.objects.get().revision,3)
    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_api_is_closed_by_default_and_binds_authenticated_actor(self):
        from rest_framework.test import APIClient
        client=APIClient();client.force_authenticate(self.user);self.mark()
        path=f'/api/tenants/{self.tenants[0].pk}/canonical-create/'
        payload={'values':{'name':'API synthetic'},'tenant_ids':[self.tenants[0].pk],'home_tenant_id':None,'operation_id':str(uuid4())}
        self.assertEqual(client.post(path,payload,format='json').status_code,404)
        with override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True):
            response=client.post(path,payload,format='json');self.assertEqual(response.status_code,201,response.content)
            data=response.json();home_path=f'/api/tenants/{self.tenants[0].pk}/image-home/{data["entity_id"]}/'
            got=client.get(home_path);self.assertEqual(got.status_code,200,got.content);self.assertIn('no-store',got['Cache-Control'])
            self.assertEqual(client.put(home_path,{'actor_id':self.user.pk},format='json').status_code,400)
            foreign=f'/api/tenants/{self.tenants[1].pk}/image-home/{data["entity_id"]}/'
            self.assertEqual(client.get(foreign).status_code,403)
        self.assertEqual(ImageHomeAudit.objects.count(),1)

    def test_lock_timeout_stops_without_partial_home_change(self):
        from crm import test_phase6a2_backfill as thread_helpers
        r,_=self.legacy();self.mark()
        with transaction.atomic():
            SharingDomain.objects.select_for_update().get(pk=self.domain.pk)
            worker,errors=thread_helpers.LegacyBackfillTests.thread(self,lambda:home.transfer_home(expected_revision=r,target_assignment_id=self.other.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped))
            worker.join(5);self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors),1);self.assertIn('WRITE_OUTCOME_REQUIRES_READBACK',str(errors[0]));self.assertEqual(OrganizationImageHome.objects.get().revision,1)
    def test_transfer_preserves_existing_image_aggregate_rows(self):
        from crm.models import ImageAsset,ImageRenditionSet,OrganizationImageSelection,ImageRendition,ImageReviewEvent,OrganizationImageRelease,OrganizationImageReleaseRendition
        r,_=self.legacy()
        asset=ImageAsset.objects.create(tenant=self.tenants[0],private_storage_key='synthetic/private.jpg',checksum_sha256='a'*64,original_format='jpeg',mime_type='image/jpeg',width=400,height=300,file_size_bytes=100,validation_version='synthetic')
        rendition=ImageRenditionSet.objects.create(tenant=self.tenants[0],asset=asset,fit_mode='cover',processing_version='synthetic',render_config_hash_sha256='b'*64)
        OrganizationImageSelection.objects.create(tenant=self.tenants[0],organization=self.org,selection_kind='asset',rendition_set=rendition,alt_text='',public_credit='',revision=1,status='active',locked_by=self.user,locked_at=timezone.now())
        image_models=(ImageAsset,ImageRenditionSet,ImageRendition,OrganizationImageSelection,ImageReviewEvent,OrganizationImageRelease,OrganizationImageReleaseRendition)
        before={m.__name__:list(m.objects.order_by('pk').values()) for m in image_models};self.mark()
        home.transfer_home(expected_revision=r,target_assignment_id=self.other.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped)
        self.assertEqual({m.__name__:list(m.objects.order_by('pk').values()) for m in image_models},before)

    def test_reverse_requires_empty_home_and_history_state(self):
        from django.db.migrations.executor import MigrationExecutor
        r,_=self.legacy()
        try:
            with self.assertRaisesMessage(RuntimeError,'Cannot reverse image-home'):
                MigrationExecutor(connection).migrate([('crm','0045_managed_profile_writes')])
        finally:
            executor=MigrationExecutor(connection);executor.migrate(executor.loader.graph.leaf_nodes())
        self.assertEqual(OrganizationImageHome.objects.get().revision,1)
    def test_matching_does_not_fetch_private_columns_and_wrong_domain_target_is_denied(self):
        from django.test.utils import CaptureQueriesContext
        r,_=self.legacy();self.mark()
        with CaptureQueriesContext(connection) as queries:rows=assignments.match_existing(query='Synthetic',**self.ctx)
        self.assertEqual(rows[0]['id'],self.org.pk)
        entity_queries=[q['sql'] for q in queries if 'SELECT' in q['sql'] and 'FROM "crm_organization"' in q['sql']]
        self.assertTrue(entity_queries);self.assertTrue(all('"note"' not in sql and '"email"' not in sql and '"phone"' not in sql for sql in entity_queries))
        foreign_domain=SharingDomain.objects.create(name='Foreign',slug='foreign')
        foreign_tenant=fixture_bound(Tenant,name='Foreign',slug='foreign',sharing_domain=foreign_domain)
        foreign_org=fixture_bound(Organization,tenant=foreign_tenant,sharing_domain=foreign_domain,name='Foreign')
        foreign=fixture_assignment(OrganizationTenantAssignment,organization=foreign_org,tenant=foreign_tenant)
        with self.assertRaisesMessage(home.ImageHomeError,'INVALID_ASSIGNMENT'):
            home.transfer_home(expected_revision=r,target_assignment_id=foreign.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped)
        self.assertEqual(OrganizationImageHome.objects.get().revision,1)
