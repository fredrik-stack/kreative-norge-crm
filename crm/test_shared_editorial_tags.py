import threading
from datetime import timedelta
from unittest.mock import patch
from django.test import TransactionTestCase,override_settings
from django.db import connection,transaction,IntegrityError,DatabaseError,InterfaceError
from django.core.management.base import CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient
from crm.models import (Tag,InternalTag,Organization,Person,Tenant,SharingDomain,TenantMembership,
    OrganizationTenantAssignment,PersonTenantAssignment,SharingAgreement,SharingAgreementAcceptance,SharingAgreementRevocation,
    SharedEditorialTag,SharedOrganizationTag,SharedPersonTag,LegacyEditorialTagMapping,EditorialTagMappingBatch,EditorialTagAudit)
from crm.services import editorial_tag_mapping as mapping,shared_editorial_tags as writer
from crm.services.sharing_access import Capability
from crm.test_phase6a1_foundation import fixture_bound,fixture_assignment
from crm import test_phase6a2_backfill as backfill_tests
from crm.services.domain_backfill import database_identity

@override_settings(SECURE_SSL_REDIRECT=False,CACHES={'default':{'BACKEND':'django.core.cache.backends.locmem.LocMemCache','LOCATION':'shared-tag-tests'}})
class EditorialTagTests(TransactionTestCase):
    thread=backfill_tests.LegacyBackfillTests.thread
    _wait_for_lock_waiter=backfill_tests.LegacyBackfillTests._wait_for_lock_waiter
    def setUp(self):
        self.user=get_user_model().objects.create_user(username='synthetic-tag-editor',is_staff=True,is_superuser=True)
        self.domain=SharingDomain.objects.create(name='Synthetic domain',slug='synthetic')
        self.tenants=[fixture_bound(Tenant,name='Synthetic '+str(i),slug='synthetic-'+str(i),sharing_domain=self.domain) for i in range(2)]
        self.sources=[];self.orgs=[];self.people=[]
        for i in range(62):
            tenant=self.tenants[i%2];term=i//2 if i<8 else i
            tag=Tag.objects.create(tenant=tenant,name='Term '+str(term),slug='term-'+str(term));self.sources.append(tag)
            org=fixture_bound(Organization,tenant=tenant,sharing_domain=self.domain,name='Synthetic actor',note='PRIVATE NOTE',is_published=False)
            org.tags.add(tag);self.orgs.append(org)
            if i<15:
                extra=fixture_bound(Organization,tenant=tenant,sharing_domain=self.domain,name='Extra synthetic actor');extra.tags.add(tag)
            if i<26:
                person=fixture_bound(Person,tenant=tenant,sharing_domain=self.domain,full_name='Synthetic person',note='PRIVATE');person.tags.add(tag);self.people.append(person)
        self.private=InternalTag.objects.create(tenant=self.tenants[0],name=self.sources[0].name,slug=self.sources[0].slug)
        self.orgs[0].internal_tags.add(self.private)
        self.approval={'approval_reference':'SYNTHETIC OWNER DECISION','domain':{'id':self.domain.pk,'slug':self.domain.slug,'name':self.domain.name},
            'tenants':[{'id':t.pk,'slug':t.slug,'name':t.name} for t in self.tenants],
            'sources':[{'id':t.pk,'tenant_id':t.tenant_id,'name':t.name,'slug':t.slug,'target':'g'+str(i//2 if i<8 else i)} for i,t in enumerate(self.sources)]}
        self.ctx={'environment':'synthetic','expected_database':database_identity(),
            'operator_id':self.user.pk,'code_baseline':'b'*40}
    def plan(self):return mapping.dry_run(self.approval,**self.ctx)
    def apply(self,report=None,**kw):return mapping.apply_mapping(approval=self.approval,expected_digest=(report or self.plan())['plan']['digest'],batch_id='synthetic-copy',**self.ctx,**kw)
    def read(self):return mapping.read_batch(environment=self.ctx['environment'],expected_database=self.ctx['expected_database'],operator_id=self.user.pk,batch_id='synthetic-copy')
    def legacy(self):
        return {'org':list(Organization.objects.order_by('pk').values()),'person':list(Person.objects.order_by('pk').values()),
            'tag':list(Tag.objects.order_by('pk').values()),'org_tags':list(Organization.tags.through.objects.order_by('pk').values()),
            'person_tags':list(Person.tags.through.objects.order_by('pk').values()),'private':mapping.private_fingerprint()}
    def test_62_to_58_exact_lossless_copy_and_replay(self):
        before=self.legacy();p=self.plan();self.assertEqual(p['state'],'READY');self.assertEqual(p['writes'],0)
        self.assertEqual(p['plan']['summary'],dict(approved_sources=62,target_concepts=58,actor_links=77,person_links=26,excluded_new_sources=0,changed_or_missing_sources=0))
        result=self.apply(p);self.assertTrue(result['source_matches'] and result['targets_match'])
        self.assertEqual((SharedEditorialTag.objects.count(),LegacyEditorialTagMapping.objects.count(),SharedOrganizationTag.objects.count(),SharedPersonTag.objects.count()),(58,62,77,26))
        self.assertEqual(self.legacy(),before)
        self.assertEqual(self.apply(p)['state'],'COMMITTED_VERIFIED');self.assertEqual(EditorialTagMappingBatch.objects.count(),1)
        self.assertEqual(SharedOrganizationTag.objects.count(),77)
    def test_changes_missing_new_scope_conflicts_and_stale_plan(self):
        p=self.plan();Tag.objects.create(tenant=self.tenants[0],name='New unapproved',slug='new')
        self.assertEqual(self.plan()['plan']['summary']['excluded_new_sources'],1)
        with self.assertRaisesMessage(CommandError,'STALE_PLAN'):self.apply(p)
        self.sources[0].name='Changed meaning';self.sources[0].save()
        self.assertEqual(self.plan()['state'],'BLOCKED');self.assertEqual(SharedEditorialTag.objects.count(),0)
    def test_cross_scope_link_and_target_slug_conflict_block(self):
        self.orgs[0].tags.add(self.sources[1]);self.assertEqual(self.plan()['state'],'BLOCKED')
        self.orgs[0].tags.remove(self.sources[1])
        SharedEditorialTag.objects.create(sharing_domain=self.domain,name='Different',slug=self.sources[0].slug)
        self.assertEqual(self.plan()['state'],'BLOCKED')
    def test_atomic_rollback_and_audit_commit_failure(self):
        with patch.object(SharedOrganizationTag.objects,'get_or_create',side_effect=DatabaseError('synthetic')):
            with self.assertRaisesMessage(CommandError,'READ_BACK'):self.apply()
        self.assertEqual(SharedEditorialTag.objects.count()+LegacyEditorialTagMapping.objects.count()+EditorialTagMappingBatch.objects.count(),0)
    def test_lost_commit_response_read_back_and_replay(self):
        p=self.plan();commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost acknowledgement')
        with patch.object(connection,'_commit',side_effect=lost):
            with self.assertRaisesMessage(CommandError,'READ_BACK'):self.apply(p)
        self.assertEqual(EditorialTagMappingBatch.objects.count(),1)
        self.assertTrue(self.read()['targets_match']);self.assertTrue(self.apply(p)['source_matches'])
    def test_later_legacy_edit_detected_without_reinserting_deleted_source_links(self):
        p=self.plan();self.apply(p);self.orgs[0].tags.clear()
        self.assertFalse(self.apply(p)['source_matches']);self.assertEqual(self.orgs[0].tags.count(),0)
        self.assertEqual(SharedOrganizationTag.objects.count(),77)
        self.assertEqual(EditorialTagMappingBatch.objects.count(),1)
    def test_concurrent_legacy_edit_wait_replan_and_lock_timeout(self):
        p=self.plan()
        with transaction.atomic():
            self.sources[0].name='Changed';self.sources[0].save()
            t,errors=self.thread(lambda:self.apply(p));self._wait_for_lock_waiter()
        t.join(10);self.assertFalse(t.is_alive());self.assertEqual(len(errors),1);self.assertIn('STALE_PLAN',str(errors[0]))
        with transaction.atomic():
            Tag.objects.filter(pk=self.sources[1].pk).update(name='Locked')
            t,errors=self.thread(lambda:self.apply(p));self._wait_for_lock_waiter();t.join(7)
            self.assertFalse(t.is_alive());self.assertEqual(len(errors),1);self.assertIn('READ_BACK',str(errors[0]))
        self.assertEqual(EditorialTagMappingBatch.objects.count(),0)
    def test_pre_schema_read_only_plan_and_partial_schema_stop(self):
        with patch.object(mapping,'schema_present',return_value=False):
            r=self.plan();self.assertEqual(r['state'],'READY_PENDING_SCHEMA');self.assertEqual(r['writes'],0)
        with patch.object(mapping,'schema_present',side_effect=CommandError('TAG_MAPPING_PARTIAL_SCHEMA')):
            with self.assertRaisesMessage(CommandError,'PARTIAL_SCHEMA'):self.plan()
    def test_database_domain_and_history_guards(self):
        self.apply();tag=SharedEditorialTag.objects.first()
        other=SharingDomain.objects.create(name='Other',slug='other')
        other_tag=SharedEditorialTag.objects.create(sharing_domain=other,name='Other',slug='other')
        with self.assertRaises(DatabaseError),transaction.atomic():SharedOrganizationTag.objects.create(organization=self.orgs[0],tag=other_tag)
        for table in ('crm_sharededitorialtag','crm_editorialtagmappingbatch','crm_legacyeditorialtagmapping'):
            with self.assertRaises(DatabaseError),transaction.atomic():
                with connection.cursor() as c:c.execute('DELETE FROM '+table)
    def auth(self,published=False):
        self.org=self.orgs[0]
        if published:Organization.objects.filter(pk=self.org.pk).update(is_published=True);self.org.refresh_from_db()
        self.member=TenantMembership.objects.create(tenant=self.tenants[0],user=self.user,role='redigerer')
        self.agreement=SharingAgreement.objects.create(sharing_domain=self.domain,version=1,text='SYNTHETIC',effective_at=timezone.now()-timedelta(days=1),created_by=self.user)
        self.acceptance=SharingAgreementAcceptance.objects.create(agreement=self.agreement,tenant=self.tenants[0],user=self.user)
        self.assignment=fixture_assignment(OrganizationTenantAssignment,tenant=self.tenants[0],organization=self.org)
        self.context={'user_id':self.user.pk,'tenant_id':self.tenants[0].pk,'sharing_domain_id':self.domain.pk,'entity_type':'organization','entity_id':self.org.pk,'assignment_id':self.assignment.pk}
        self.cap=Capability.EDIT_PUBLISHED_CORE if published else Capability.EDIT_SHARED_CORE
        self.domain_ctx={k:self.context[k] for k in ('user_id','tenant_id','sharing_domain_id')}
    def token(self,cap=None):return writer.get_revision(capability=cap or self.cap,**self.context)
    def replace(self,token,tag_ids):return writer.replace_tags(expected_revision=token,tag_ids=tag_ids,capability=self.cap,**self.context)
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_authorized_shared_and_private_writes_distinct_identity_audit(self):
        self.apply();self.auth()
        tag=writer.create_shared_tag(name=self.private.name,**self.domain_ctx)
        self.assertNotEqual(SharedEditorialTag.objects.get(pk=tag)._meta.label,self.private._meta.label)
        token=self.token();newtag=writer.create_shared_tag(name='New shared',**self.domain_ctx)
        changed=self.replace(token,[newtag]);self.assertNotEqual(token,changed)
        self.assertEqual(writer.read_catalog(**self.domain_ctx)[-1].keys(),{'id','name','slug','kind'})
        before=self.token(Capability.WRITE_PRIVATE_OVERLAY)
        writer.replace_tags(expected_revision=before,internal_names=['PRIVATE own'],capability=Capability.WRITE_PRIVATE_OVERLAY,**self.context)
        self.assertEqual(list(self.org.internal_tags.values_list('name',flat=True)),['PRIVATE own'])
        self.assertNotIn('PRIVATE own',str(list(EditorialTagAudit.objects.values())))
        self.assertEqual(self.org.tags.count(),1)
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_reader_inactive_domain_assignment_acceptance_and_no_fallback(self):
        self.apply();self.auth()
        for key in ('tenant_id','sharing_domain_id','assignment_id','entity_id'):
            with self.assertRaises(writer.SharedTagError):writer.get_revision(capability=self.cap,**(self.context|{key:999999}))
        self.member.role='leser';self.member.save();self.user.groups.add(Group.objects.create(name='redigerer'))
        selected=writer.read_profile_tags(**self.context)
        self.assertEqual(selected['shared'][0]['kind'],'shared_editorial')
        self.assertEqual(selected['internal'][0]['kind'],'internal')
        with self.assertRaisesMessage(writer.SharedTagError,'CAPABILITY_DENIED'):self.token()
        with self.assertRaisesMessage(writer.SharedTagError,'CAPABILITY_DENIED'):writer.create_shared_tag(name='No escalation',**self.domain_ctx)
        self.assertTrue(writer.read_catalog(**self.domain_ctx))
        self.member.role='redigerer';self.member.is_active=False;self.member.save()
        with self.assertRaises(writer.SharedTagError):self.token()
        self.member.is_active=True;self.member.save();self.user.is_active=False;self.user.save()
        with self.assertRaises(writer.SharedTagError):self.token()
        self.user.is_active=True;self.user.save()
        SharingAgreementRevocation.objects.create(acceptance=self.acceptance,actor=self.user)
        with self.assertRaisesMessage(writer.SharedTagError,'AGREEMENT_REQUIRED'):self.token()
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_published_capability_stale_revision_effective_version_and_audit_failure(self):
        self.apply();self.auth(True)
        with self.assertRaisesMessage(writer.SharedTagError,'PUBLISHED_CAPABILITY_REQUIRED'):self.token(Capability.EDIT_SHARED_CORE)
        token=self.token();tag=writer.create_shared_tag(name='Another',**self.domain_ctx)
        self.replace(token,[tag])
        with self.assertRaisesMessage(writer.SharedTagError,'STALE_REVISION'):self.replace(token,[])
        before=self.token()
        with patch.object(writer,'audit',side_effect=DatabaseError('synthetic')):
            with self.assertRaisesMessage(writer.SharedTagError,'READBACK'):self.replace(before,[])
        self.assertEqual(before,self.token())
        SharingAgreement.objects.create(sharing_domain=self.domain,version=2,text='NEW',effective_at=timezone.now()-timedelta(seconds=1),created_by=self.user)
        with self.assertRaisesMessage(writer.SharedTagError,'AGREEMENT_REQUIRED'):self.token()
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_concurrent_writes_and_revocation_serialized(self):
        self.apply();self.auth();token=self.token();tag=writer.create_shared_tag(name='Concurrent',**self.domain_ctx)
        barrier=threading.Barrier(3)
        def run():barrier.wait();self.replace(token,[tag])
        a,ea=self.thread(run);b,eb=self.thread(run);barrier.wait();a.join(10);b.join(10)
        self.assertFalse(a.is_alive() or b.is_alive());self.assertEqual(len(ea)+len(eb),1);self.assertIn('STALE_REVISION',str((ea+eb)[0]))
        original=writer.audit;pending=[]
        def during(*args,**kw):
            t,e=self.thread(lambda:SharingAgreementRevocation.objects.create(acceptance=self.acceptance,actor=self.user));pending.append((t,e));self._wait_for_lock_waiter();return original(*args,**kw)
        with patch.object(writer,'audit',side_effect=during):self.replace(self.token(),[])
        for t,e in pending:t.join(10);self.assertFalse(t.is_alive());self.assertFalse(e)
        with self.assertRaisesMessage(writer.SharedTagError,'AGREEMENT_REQUIRED'):self.token()
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_legacy_m2m_drift_is_not_a_false_shared_revision(self):
        self.apply();self.auth();token=self.token();self.org.tags.clear()
        with self.assertRaisesMessage(writer.SharedTagError,'CUTOVER'):self.token()
        with self.assertRaisesMessage(writer.SharedTagError,'CUTOVER'):self.replace(token,[])
        self.assertEqual(self.org.tags.count(),0)
    def test_off_mode_legacy_editor_public_and_private_models_unchanged(self):
        self.apply();self.auth(True)
        with self.assertRaisesMessage(writer.SharedTagError,'TAGS_DISABLED'):self.token()
        self.assertEqual(writer.public_shared_tags(self.org),[])
        client=APIClient();client.force_authenticate(self.user)
        detail=client.get(f'/api/tenants/{self.tenants[0].pk}/organizations/{self.org.pk}/')
        self.assertEqual(detail.status_code,200);self.assertEqual(detail.data['tags'][0]['id'],self.sources[0].pk)
        result=client.patch(f'/api/tenants/{self.tenants[0].pk}/organizations/{self.org.pk}/',{'tag_ids':[]},format='json')
        self.assertEqual(result.status_code,200);self.assertEqual(self.org.tags.count(),0)
        self.assertEqual(SharedOrganizationTag.objects.filter(organization=self.org).count(),1)
        public=client.get(f'/api/public/actors/id/{self.org.pk}/')
        self.assertEqual(public.status_code,200);self.assertEqual(public.data['tags'],[]);self.assertNotIn('internal_tags',public.data)
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_person_private_scope_typed_catalog_and_shared_domain_denial(self):
        self.apply();self.auth();person=self.people[0]
        assigned=fixture_assignment(PersonTenantAssignment,tenant=self.tenants[0],person=person)
        ctx=self.context|{'entity_type':'person','entity_id':person.pk,'assignment_id':assigned.pk}
        cap=Capability.EDIT_SHARED_CORE;token=writer.get_revision(capability=cap,**ctx)
        tag=writer.create_shared_tag(name='Person skill',**self.domain_ctx)
        writer.replace_tags(expected_revision=token,tag_ids=[tag],capability=cap,**ctx)
        private=writer.get_revision(capability=Capability.WRITE_PRIVATE_OVERLAY,**ctx)
        writer.replace_tags(expected_revision=private,internal_names=['PRIVATE person'],capability=Capability.WRITE_PRIVATE_OVERLAY,**ctx)
        catalog=writer.read_internal_catalog(**ctx);self.assertTrue(all(r['kind']=='internal' for r in catalog))
        foreign=InternalTag.objects.create(tenant=self.tenants[1],name='PRIVATE FOREIGN')
        self.assertNotIn(foreign.pk,[r['id'] for r in writer.read_internal_catalog(**ctx)])
        other=SharingDomain.objects.create(name='Other vocabulary',slug='other-vocabulary')
        out=SharedEditorialTag.objects.create(sharing_domain=other,name='Other',slug='other')
        with self.assertRaisesMessage(writer.SharedTagError,'TAG_SCOPE_DENIED'):
            writer.replace_tags(expected_revision=writer.get_revision(capability=cap,**ctx),tag_ids=[out.pk],capability=cap,**ctx)
    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True,SHARING_ACCESS_ENABLED=True)
    def test_future_projection_approved_only_unpublished_and_stale_instance(self):
        self.apply();self.auth(True)
        self.assertEqual(len(writer.public_shared_tags(self.org)),1)
        self.assertEqual(set(writer.public_shared_tags(self.org)[0]),{'id','name','slug'})
        Organization.objects.filter(pk=self.org.pk).update(is_published=False)
        self.assertEqual(writer.public_shared_tags(self.org),[])
        Organization.objects.filter(pk=self.org.pk).update(is_published=True)
        self.org.tags.clear();self.assertEqual(writer.public_shared_tags(self.org),[])
