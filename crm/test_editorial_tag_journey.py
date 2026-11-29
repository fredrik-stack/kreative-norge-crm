"""Synthetic end-to-end authorization and managed/legacy boundary tests."""
import uuid
from unittest.mock import patch
from datetime import timedelta
from django.test import TransactionTestCase,override_settings
from django.db import connection,transaction,DatabaseError,InterfaceError
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APIClient
from crm import test_shared_editorial_tags as fixtures
from crm.test_phase6a1_foundation import fixture_assignment,fixture_bound
from crm.models import (SharingDomainAuthority,SharedEditorialTag,EditorialTagAudit,InternalTag,Tag,
 Person,Organization,OrganizationTenantAssignment,TenantMembership,SharingAgreementAcceptance,SharingAgreementRevocation,SharingAgreement,Tenant,SharingDomain)
from crm.services import shared_editorial_tags as service

@override_settings(SECURE_SSL_REDIRECT=False,CACHES={'default':{'BACKEND':'django.core.cache.backends.locmem.LocMemCache','LOCATION':'editorial-tag-journey'}})
class EditorialTagJourneyTests(TransactionTestCase):
    plan=fixtures.EditorialTagTests.plan
    apply=fixtures.EditorialTagTests.apply
    auth=fixtures.EditorialTagTests.auth
    def setUp(self):
        fixtures.EditorialTagTests.setUp(self)
        self.apply();self.auth()
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        self.other_assignment=fixture_assignment(OrganizationTenantAssignment,tenant=self.tenants[0],organization=self.orgs[1])
        self.foreign_private=InternalTag.objects.create(tenant=self.tenants[1],name='PRIVATE FOREIGN')
        self.orgs[1].internal_tags.add(self.foreign_private)
        self.client=APIClient();self.client.force_authenticate(self.user)
        self.path=f'/api/tenants/{self.tenants[0].pk}/editorial-tags/organization/{self.org.pk}/'
        self.catalog=f'/api/tenants/{self.tenants[0].pk}/editorial-tags/'
    def activate(self):
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        with transaction.atomic():
            with connection.cursor() as c:c.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
            return SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC VERIFIED CUTOVER',code_baseline='a'*40)
    def payload(self,ids=None,names=None):
        r=self.client.get(self.path);self.assertEqual(r.status_code,200,r.data)
        return {'operation_id':str(uuid.uuid4()),'revision':r.data['revision'],'shared_ids':ids if ids is not None else [x['id'] for x in r.data['shared']], 'internal_names':names if names is not None else [x['name'] for x in r.data['internal']]}
    def test_empty_registry_preserves_legacy_and_gates_do_not_activate(self):
        self.assertEqual(self.client.get(self.catalog).data,{'mode':'legacy','enabled':False})
        with override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True):
            self.assertEqual(self.client.get(self.catalog).data,{'mode':'legacy','enabled':False})
            self.assertEqual(self.client.get(self.path).status_code,404)
        old=self.client.patch(f'/api/tenants/{self.tenants[0].pk}/organizations/{self.org.pk}/',{'description':'SYNTHETIC LEGACY EDIT'},format='json')
        self.assertEqual(old.status_code,200);self.org.refresh_from_db();self.assertEqual(self.org.description,'SYNTHETIC LEGACY EDIT')
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_typed_create_select_save_reopen_and_atomic_audit(self):
        self.activate();r=self.client.get(self.path);self.assertEqual(r.status_code,200)
        self.assertEqual(r.data['shared'][0]['name'],r.data['internal'][0]['name'])
        self.assertNotEqual(r.data['shared'][0]['kind'],r.data['internal'][0]['kind'])
        created=self.client.post(self.catalog,{'kind':'shared_editorial','name':'Synthetic new shared'},format='json');self.assertEqual(created.status_code,201,created.data)
        payload=self.payload([created.data['id']],['PRIVATE OWN'])
        saved=self.client.put(self.path,payload,format='json');self.assertEqual(saved.status_code,200,saved.data)
        reopened=self.client.get(self.path);self.assertEqual(reopened.data['revision'],saved.data['revision'])
        self.assertEqual([t['name'] for t in reopened.data['shared']],['Synthetic new shared'])
        self.assertEqual([t['name'] for t in reopened.data['internal']],['PRIVATE OWN'])
        self.assertEqual(self.org.tags.count(),1)
        event=EditorialTagAudit.objects.get(entity_type='organization',entity_id=self.org.pk)
        self.assertGreater(event.transaction_id,0);self.assertEqual(event.before_token,payload['revision']);self.assertEqual(event.after_token,saved.data['revision'])
        self.assertNotIn('PRIVATE OWN',str(list(EditorialTagAudit.objects.values())))
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_cross_assignment_private_scope_and_cross_domain_denial(self):
        self.activate();path=f'/api/tenants/{self.tenants[0].pk}/editorial-tags/organization/{self.orgs[1].pk}/'
        response=self.client.get(path);self.assertEqual(response.status_code,200,response.data);self.assertNotIn('PRIVATE FOREIGN',str(response.data))
        self.assertEqual(response.data['internal'],[])
        payload={'operation_id':str(uuid.uuid4()),'revision':response.data['revision'],'shared_ids':[x['id'] for x in response.data['shared']],'internal_names':['PRIVATE own across assignment']}
        result=self.client.put(path,payload,format='json');self.assertEqual(result.status_code,200,result.data)
        self.assertTrue(self.orgs[1].internal_tags.filter(pk=self.foreign_private.pk).exists())
        self.assertTrue(self.orgs[1].internal_tags.filter(tenant=self.tenants[0],name='PRIVATE own across assignment').exists())
        other=SharingDomain.objects.create(name='Other domain',slug='other-domain')
        out=SharedEditorialTag.objects.create(sharing_domain=other,name='Other',slug='other')
        payload=self.payload([out.pk]);self.assertEqual(self.client.put(self.path,payload,format='json').status_code,403)
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_missing_role_acceptance_inactive_and_groups_never_grant(self):
        self.activate();self.user.groups.add(Group.objects.create(name='redigerer'))
        self.member.role='leser';self.member.save()
        self.assertEqual(self.client.get(self.path).status_code,200)
        self.assertEqual(self.client.post(self.catalog,{'kind':'shared_editorial','name':'Denied'},format='json').status_code,403)
        p=self.payload(names=['Not granted']);self.assertEqual(self.client.put(self.path,p,format='json').status_code,403)
        self.member.is_active=False;self.member.save();self.assertEqual(self.client.get(self.path).status_code,403)
        self.member.is_active=True;self.member.role='redigerer';self.member.save();self.user.is_active=False;self.user.save()
        self.assertEqual(self.client.get(self.path).status_code,403)
        self.user.is_active=True;self.user.save();SharingAgreementRevocation.objects.create(acceptance=self.acceptance,actor=self.user)
        self.assertEqual(self.client.get(self.path).status_code,403)
        self.assertFalse(InternalTag.objects.filter(name='Not granted').exists())
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_new_effective_agreement_has_no_grace(self):
        self.activate();SharingAgreement.objects.create(sharing_domain=self.domain,version=2,text='SYNTHETIC NEW',effective_at=timezone.now()-timedelta(seconds=1),created_by=self.user)
        self.assertEqual(self.client.get(self.path).status_code,403)
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_stale_aba_and_audit_failure_have_no_partial_save(self):
        self.activate();original=self.payload();other=SharedEditorialTag.objects.exclude(pk__in=original['shared_ids']).first()
        first=self.client.put(self.path,original|{'shared_ids':[other.pk]},format='json');self.assertEqual(first.status_code,200,first.data)
        back=self.payload(original['shared_ids'],original['internal_names']);self.assertEqual(self.client.put(self.path,back,format='json').status_code,200)
        self.assertEqual(self.client.put(self.path,original|{'internal_names':['stale']},format='json').status_code,409)
        current=self.payload(names=['must roll back'])
        with patch.object(service,'audit',side_effect=DatabaseError('synthetic')):
            self.assertEqual(self.client.put(self.path,current,format='json').status_code,503)
        self.assertFalse(InternalTag.objects.filter(name='must roll back').exists())
        self.assertEqual(self.payload()['revision'],current['revision'])
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_lost_response_has_actor_scoped_durable_read_back(self):
        self.activate();p=self.payload(names=['CONFIRMED PRIVATE']);commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost acknowledgement')
        with patch.object(connection,'_commit',side_effect=lost):
            reply=self.client.put(self.path,p,format='json');self.assertEqual(reply.status_code,503,reply.data)
        connection.close()
        read=self.client.post(self.path+'read-back/',{'before_revision':p['revision'],'operation_id':p['operation_id']},format='json')
        self.assertEqual(read.status_code,200,read.data);self.assertTrue(read.data['committed'] and read.data['current'])
        self.assertEqual(self.client.put(self.path,p,format='json').status_code,409)
    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_legacy_http_orm_sql_and_permissive_rollback_are_closed(self):
        self.activate()
        self.assertEqual(self.client.get(f'/api/tenants/{self.tenants[0].pk}/organizations/').status_code,403)
        with self.assertRaises(DatabaseError),transaction.atomic():Organization.objects.filter(pk=self.org.pk).update(description='unauthorized')
        with self.assertRaises(DatabaseError),transaction.atomic():
            with connection.cursor() as c:c.execute('DELETE FROM crm_organization_tags WHERE organization_id=%s',[self.org.pk])
        with self.assertRaises(DatabaseError),transaction.atomic():
            InternalTag.objects.create(tenant=self.tenants[0],name='NO AUDIT')
        self.assertFalse(InternalTag.objects.filter(name='NO AUDIT').exists())
        with override_settings(SHARING_ACCESS_ENABLED=False,SHARED_EDITORIAL_TAGS_ENABLED=False,STRICT_TENANT_ACCESS_ENABLED=False):
            self.assertEqual(self.client.get(self.catalog).data,{'mode':'unavailable','enabled':False})
            self.assertEqual(self.client.get(f'/api/tenants/{self.tenants[0].pk}/organizations/').status_code,403)
            self.assertEqual(self.client.get('/admin/crm/organization/').status_code,403)
            self.assertEqual(self.client.get('/api/public/actors/').status_code,503)
    def test_authority_never_comes_from_platform_status_without_acceptance(self):
        SharingAgreementRevocation.objects.create(acceptance=self.acceptance,actor=self.user)
        with self.assertRaises(DatabaseError):self.activate()
        self.assertEqual(SharingDomainAuthority.objects.count(),0)

    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_other_tenant_private_write_does_not_change_my_revision(self):
        user=get_user_model().objects.create_user(username='synthetic-other-editor')
        TenantMembership.objects.create(user=user,tenant=self.tenants[1],role='redigerer')
        SharingAgreementAcceptance.objects.create(user=user,tenant=self.tenants[1],agreement=self.agreement)
        fixture_assignment(OrganizationTenantAssignment,tenant=self.tenants[1],organization=self.org)
        self.activate();mine=self.payload()['revision']
        client=APIClient();client.force_authenticate(user)
        path=f'/api/tenants/{self.tenants[1].pk}/editorial-tags/organization/{self.org.pk}/'
        data=client.get(path).data
        result=client.put(path,{'operation_id':str(uuid.uuid4()),'revision':data['revision'],'shared_ids':[t['id'] for t in data['shared']],'internal_names':['PRIVATE OTHER TENANT']},format='json')
        self.assertEqual(result.status_code,200,result.data)
        self.assertEqual(self.payload()['revision'],mine)
        self.assertNotIn('PRIVATE OTHER TENANT',str(self.client.get(self.path).data))

    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_wrong_tenant_private_link_cannot_borrow_my_audit(self):
        self.activate()
        with self.assertRaises(DatabaseError),transaction.atomic():
            self.org.internal_tags.add(self.foreign_private)
            EditorialTagAudit.objects.create(operation_id=uuid.uuid4(),actor_id=self.user.pk,sharing_domain_id=self.domain.pk,tenant_id=self.tenants[0].pk,assignment_id=self.assignment.pk,agreement_id=self.agreement.pk,entity_type='organization',entity_id=self.org.pk,action='set_internal_tags',before_token='1'*64,after_token='2'*64,occurred_at=timezone.now())
        self.assertFalse(self.org.internal_tags.filter(pk=self.foreign_private.pk).exists())
        self.assertEqual(EditorialTagAudit.objects.count(),0)

    def test_old_repeatable_read_snapshot_cannot_cross_authority_transition(self):
        import threading
        from crm import test_phase6a2_backfill as thread_helpers
        prepared=threading.Event();proceed=threading.Event()
        def stale():
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
                    cursor.execute('SELECT name FROM crm_sharingdomain WHERE id=%s',[self.domain.pk]);cursor.fetchone()
                prepared.set();self.assertTrue(proceed.wait(5))
                Organization.objects.filter(pk=self.org.pk).update(description='STALE RAW WRITE')
        thread,errors=thread_helpers.LegacyBackfillTests.thread(self,stale)
        self.assertTrue(prepared.wait(5));self.activate();proceed.set();thread.join(10)
        self.assertFalse(thread.is_alive());self.assertEqual(len(errors),1)
        self.assertIsInstance(errors[0],DatabaseError)
        self.org.refresh_from_db();self.assertNotEqual(self.org.description,'STALE RAW WRITE')

    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_scheduled_agreement_crossing_after_audit_rolls_back_at_commit(self):
        import time
        self.activate()
        SharingAgreement.objects.create(sharing_domain=self.domain,version=2,text='SYNTHETIC SCHEDULED',effective_at=timezone.now()+timedelta(seconds=1),created_by=self.user)
        p=self.payload(names=['MUST NOT COMMIT']);original=service.audit
        def delayed(*args,**kwargs):original(*args,**kwargs);time.sleep(1.1)
        with patch.object(service,'audit',side_effect=delayed):
            result=self.client.put(self.path,p,format='json')
        self.assertEqual(result.status_code,503,result.data)
        self.assertFalse(InternalTag.objects.filter(name='MUST NOT COMMIT').exists())
        self.assertEqual(EditorialTagAudit.objects.count(),0)

    def test_mapped_legacy_source_delete_is_controlled_without_losing_links(self):
        source=self.org.tags.first()
        response=self.client.delete(f'/api/tenants/{self.tenants[0].pk}/tags/{source.pk}/')
        self.assertEqual(response.status_code,409,response.data)
        self.assertTrue(Tag.objects.filter(pk=source.pk).exists())
        self.assertTrue(self.org.tags.filter(pk=source.pk).exists())

    def test_reverse_port_only_allows_unused_authority_registry(self):
        from importlib import import_module
        from types import SimpleNamespace
        guard=import_module('crm.migrations.0043_sharing_domain_authority').require_unused
        with transaction.atomic():guard(None,SimpleNamespace(connection=connection))
        self.activate()
        with self.assertRaises(RuntimeError),transaction.atomic():
            guard(None,SimpleNamespace(connection=connection))
        self.assertEqual(SharingDomainAuthority.objects.count(),1)


    def test_managed_private_tag_cannot_escape_via_unmanaged_profile_in_either_m2m(self):
        domain=SharingDomain.objects.create(name='Unmanaged other',slug='unmanaged-other')
        tenant=fixture_bound(Tenant,name='Other tenant',slug='unmanaged-tenant',sharing_domain=domain)
        org=fixture_bound(Organization,tenant=tenant,sharing_domain=domain,name='Unmanaged organization')
        person=fixture_bound(Person,tenant=tenant,sharing_domain=domain,full_name='Unmanaged person')
        private=InternalTag.objects.create(tenant=self.tenants[0],name='MANAGED PRIVATE')
        self.activate()
        for table,field,obj in (('crm_organization_internal_tags','organization_id',org),('crm_person_internal_tags','person_id',person)):
            with self.subTest(table=table),self.assertRaises(DatabaseError),transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(f'INSERT INTO {table} ({field},internaltag_id) VALUES (%s,%s)',[obj.pk,private.pk])
            self.assertFalse(obj.internal_tags.filter(pk=private.pk).exists())


    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_read_back_never_confirms_another_tab_operation_from_same_baseline(self):
        self.activate();a=self.payload(names=['TAB A']);b=a|{'operation_id':str(uuid.uuid4()),'internal_names':['TAB B']}
        self.assertEqual(self.client.put(self.path,a,format='json').status_code,200)
        for payload,committed in ((a,True),(b,False)):
            read=self.client.post(self.path+'read-back/',{'before_revision':payload['revision'],'operation_id':payload['operation_id']},format='json')
            self.assertEqual(read.status_code,200,read.data);self.assertEqual(read.data['committed'],committed)
            self.assertEqual(read.data['current'],committed)
        self.assertEqual(self.client.put(self.path,b,format='json').status_code,409)
        self.assertFalse(InternalTag.objects.filter(name='TAB B').exists())

    @override_settings(SHARING_ACCESS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True)
    def test_non_object_json_and_invalid_operation_id_are_controlled(self):
        self.activate()
        for method,path in ((self.client.post,self.catalog),(self.client.put,self.path),(self.client.post,self.path+'read-back/')):
            self.assertEqual(method(path,[{}],format='json').status_code,400)
        payload=self.payload(names=['SHOULD NOT EXIST'])|{'operation_id':'invalid'}
        self.assertEqual(self.client.put(self.path,payload,format='json').status_code,400)
        self.assertEqual(EditorialTagAudit.objects.count(),0)
        self.assertFalse(InternalTag.objects.filter(name='SHOULD NOT EXIST').exists())
