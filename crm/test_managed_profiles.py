import uuid
from unittest.mock import patch
from django.db import transaction, DatabaseError
from django.test import TransactionTestCase, override_settings
from crm import test_shared_editorial_tags as fixtures
from crm import test_canonical_public_projection as canonical_fixtures
from crm.models import Organization, OrganizationNoteOverlay, PrivateNoteAudit, ManagedProfileCommit, CanonicalWriteAudit
from crm.services import managed_profiles as profiles, shared_editorial_tags as tags, canonical_writer as core

@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True)
class ManagedProfileTests(TransactionTestCase):
    plan=fixtures.EditorialTagTests.plan
    apply=fixtures.EditorialTagTests.apply
    auth=fixtures.EditorialTagTests.auth
    mark=canonical_fixtures.CanonicalPublicProjectionTests.mark
    def setUp(self):
        fixtures.EditorialTagTests.setUp(self)
        if self._testMethodName.startswith("test_editor_"):
            from crm.models import Category, Subcategory
            self.category = Category.objects.create(name="Testscene")
            self.sub = Subcategory.objects.create(name="Visning", category=self.category)
        with override_settings(STRICT_TENANT_ACCESS_ENABLED=False):self.apply()
        self.auth();self.ctx=self.context
        if self._testMethodName=='test_absent_null_empty_whitespace_text_delete_and_no_legacy_resurrection':
            Organization.objects.filter(pk=self.org.pk).update(note=None)
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        # Prepare synthetic assignments before authority; later raw inserts are
        # correctly forbidden by the D2 atomic assignment decision boundary.
        if self._testMethodName=='test_list_and_search_never_use_foreign_notes_or_legacy_private_data':
            from crm.models import OrganizationTenantAssignment
            from crm.test_phase6a1_foundation import fixture_assignment
            fixture_assignment(OrganizationTenantAssignment,organization=self.org,tenant=self.tenants[1])
        if self._testMethodName not in ("test_stale_repeatable_read_guards_close_global_taxonomy_and_audit","test_taxonomy_boundary_fences_new_domains_until_commit"):self.mark()
    def read(self,**changes):return profiles.read_profile(**(self.ctx|changes))
    def save(self,*,values=None,note=None,tags_patch=None,revision=None,op=None,confirmed=False,**changes):
        return profiles.write_profile(expected_revision=revision or self.read()['revision'],operation_id=op or str(uuid.uuid4()),values=values or {},note_patch=note,tag_patch=tags_patch,confirmed_public=confirmed,**(self.ctx|changes))
    def test_editor_classification_phone_and_links_are_revision_bound(self):
        before = self.read()
        values = dict(phone="90000001", phone_normalization_region="NO", publish_phone=True,
                      category_ids=[self.category.pk], subcategory_ids=[self.sub.pk],
                      **{key+"_url": "https://example.invalid/"+key for key in
                         ("facebook", "instagram", "tiktok", "youtube", "linkedin")})
        self.save(values=values)
        after = self.read()
        self.assertEqual(after["core"], {**before["core"], **values})
        self.org.refresh_from_db()
        self.assertEqual(self.org.phone_normalized, "+4790000001")
        self.save(values={"description": "Only this"})
        self.assertEqual(self.read()["core"], {**after["core"], "description":"Only this"})
        with self.assertRaisesMessage(profiles.ManagedProfileError, "INVALID_CLASSIFICATION"):
            self.save(values={"category_ids":[]})
        with self.assertRaises(DatabaseError),transaction.atomic():
            self.org.categories.clear()
        token = self.read()["revision"]
        self.save(values={"category_ids":[], "subcategory_ids":[]})
        with self.assertRaisesMessage(profiles.ManagedProfileError, "STALE_REVISION"):
            self.save(revision=token,values={"description":"Stale"})
        self.save(values={"is_published":True},confirmed=True)
        with self.assertRaisesMessage(core.CanonicalWriteError,"GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED"):
            self.save(values={"category_ids":[self.category.pk]})
        self.save(values={"category_ids":[self.category.pk]},confirmed=True)
        self.assertEqual(self.read()["core"]["category_ids"],[self.category.pk])
        with self.assertRaisesMessage(profiles.ManagedProfileError,"INVALID_PHONE"):
            self.save(values={"phone":"garbage"},confirmed=True)
        with self.assertRaises(profiles.ManagedProfileError):
            self.save(values={"phone_normalized":"+4790000002"},confirmed=True)

    def test_core_note_and_tags_one_atomic_save_and_exact_readback(self):
        before=self.read();op=str(uuid.uuid4());legacy=self.org.note
        result=self.save(values={'name':'Exact canonical name '},note={'action':'set','value':' \nPrivate exact\r\n '},tags_patch={'shared_ids':[],'internal_names':['Own internal']},revision=before['revision'],op=op)
        after=self.read();self.assertEqual(after['core']['name'],'Exact canonical name ')
        self.assertEqual(after['note'],{'state':'text','value':' \nPrivate exact\r\n ','revision':1})
        self.assertEqual(after['shared'],[]);self.assertEqual(after['internal'][0]['name'],'Own internal');self.assertEqual(result['revision'],after['revision'])
        self.assertTrue(profiles.read_back(operation_id=op,before_revision=before['revision'],**self.ctx)['current'])
        self.assertFalse(profiles.read_back(operation_id=str(uuid.uuid4()),before_revision=before['revision'],**self.ctx)['committed'])
        self.assertFalse(profiles.read_back(operation_id=op,before_revision='0'*64,**self.ctx)['committed'])
        self.assertEqual(ManagedProfileCommit.objects.count(),1);self.org.refresh_from_db();self.assertEqual(self.org.note,legacy)
        for model in (PrivateNoteAudit,ManagedProfileCommit):self.assertNotIn('Private exact',str(list(model.objects.values())))
        with self.assertRaisesMessage(profiles.ManagedProfileError,'OPERATION_ALREADY_COMMITTED'):self.save(op=op,note={'action':'set','value':'Other'})
    def test_absent_null_empty_whitespace_text_delete_and_no_legacy_resurrection(self):
        self.assertEqual(self.read()['note']['state'],'absent')
        for value,state in ((None,'null'),('','text'),(' \t\r\n','text'),('Ordinary text','text')):
            self.save(note={'action':'set','value':value});self.assertEqual((self.read()['note']['value'],self.read()['note']['state']),(value,state))
        self.save(note={'action':'delete'});self.assertEqual(self.read()['note'],{'state':'deleted','value':None,'revision':5})
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationNoteOverlay.objects.all().delete()
        with override_settings(TENANT_NOTE_OVERLAYS_ENABLED=False):
            with self.assertRaisesMessage(profiles.ManagedProfileError,'MANAGED_PROFILE_DISABLED'):self.read()
        with self.assertRaises(DatabaseError),transaction.atomic():Organization.objects.filter(pk=self.org.pk).update(note='Resurrected')
        self.assertEqual(self.read()['note']['state'],'deleted')
    def test_publication_explicit_global_confirmation_and_separate_capability(self):
        with self.assertRaisesMessage(core.CanonicalWriteError,'GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED'):self.save(values={'is_published':True})
        self.save(values={'is_published':True},confirmed=True);self.assertEqual(CanonicalWriteAudit.objects.get().action,'publish')
        with self.assertRaisesMessage(core.CanonicalWriteError,'GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED'):self.save(values={'email':'official@example.invalid'})
        self.save(values={'email':'official@example.invalid'},confirmed=True);self.assertEqual(CanonicalWriteAudit.objects.latest('id').action,'edit_published_core')
        from crm.services import sharing_access as access
        with patch.object(access,'CAPABILITY_ROLES',access.CAPABILITY_ROLES|{access.Capability.PUBLISH:frozenset()}):
            with self.assertRaisesMessage(core.CanonicalWriteError,'CAPABILITY_DENIED'):self.save(values={'is_published':False},confirmed=True)
        self.assertTrue(self.read()['core']['is_published'])
    def test_stale_audit_failure_and_unauthorized_orm_are_atomic(self):
        before=self.read();self.save(note={'action':'set','value':''})
        with self.assertRaisesMessage(profiles.ManagedProfileError,'STALE_REVISION'):self.save(values={'name':'Stale'},revision=before['revision'])
        with patch.object(PrivateNoteAudit.objects,'create',side_effect=DatabaseError('synthetic')):
            with self.assertRaisesMessage(tags.SharedTagError,'WRITE_OUTCOME_REQUIRES_READBACK'):self.save(values={'name':'Must rollback'},note={'action':'set','value':'New'})
        self.org.refresh_from_db();self.assertNotEqual(self.org.name,'Must rollback');self.assertEqual(self.read()['note']['value'],'')
        with self.assertRaises(DatabaseError),transaction.atomic():Organization.objects.filter(pk=self.org.pk).update(name='Bypass')
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationNoteOverlay.objects.all().update(note='Bypass')
        self.assertEqual(ManagedProfileCommit.objects.count(),1)

    def test_list_and_search_never_use_foreign_notes_or_legacy_private_data(self):
        self.save(note={'action':'set','value':'OWN SEARCH MARKER'})
        domain_ctx={k:self.ctx[k] for k in ('user_id','tenant_id','sharing_domain_id')}
        rows=profiles.list_profiles(entity_type='organization',**domain_ctx)
        self.assertEqual(next(r for r in rows if r['id']==self.org.pk)['note'],'OWN SEARCH MARKER')
        self.assertEqual(len(profiles.list_profiles(entity_type='organization',query='OWN SEARCH MARKER',**domain_ctx)),1)
        self.assertTrue(all(r['note']=='PRIVATE NOTE' for r in profiles.list_profiles(entity_type='organization',query='PRIVATE NOTE',**domain_ctx)))
        from crm.test_phase6a1_foundation import fixture_assignment
        from crm.models import OrganizationTenantAssignment, TenantMembership
        other=OrganizationTenantAssignment.objects.get(organization=self.org,tenant=self.tenants[1])
        TenantMembership.objects.create(user=self.user,tenant=self.tenants[1],role='redigerer')
        other_ctx=self.ctx|{'tenant_id':self.tenants[1].pk,'assignment_id':other.pk}
        profiles.write_profile(expected_revision=profiles.read_profile(**other_ctx)['revision'],operation_id=str(uuid.uuid4()),values={},note_patch={'action':'set','value':'FOREIGN SECRET ONLY'},**other_ctx)
        self.assertEqual(profiles.list_profiles(entity_type='organization',query='FOREIGN SECRET ONLY',**domain_ctx),[])
        self.assertEqual(self.read()['note']['value'],'OWN SEARCH MARKER')

    def test_role_group_superuser_cross_scope_and_revocation_cannot_grant_access(self):
        from crm.models import SharingAgreementRevocation, TenantMembership
        for key in ('tenant_id','assignment_id','entity_id','user_id','sharing_domain_id'):
            with self.assertRaises((profiles.ManagedProfileError,tags.SharedTagError)):self.read(**{key:999999})
        self.member.is_active=False;self.member.save()
        self.assertTrue(self.user.is_superuser)
        with self.assertRaisesMessage(tags.SharedTagError,'INVALID_MEMBERSHIP'):self.read()
        self.member.is_active=True;self.member.role='leser';self.member.save()
        self.assertFalse(self.read()['can_write_private'])
        with self.assertRaisesMessage(profiles.ManagedProfileError,'CAPABILITY_DENIED'):self.save(note={'action':'set','value':'Denied'})
        self.member.role='redigerer';self.member.save()
        SharingAgreementRevocation.objects.create(acceptance=self.acceptance,actor=self.user)
        with self.assertRaisesMessage(tags.SharedTagError,'AGREEMENT_REQUIRED'):self.read()

    def test_lost_commit_reply_is_proven_on_fresh_connection_without_retry(self):
        from django.db import InterfaceError, connection
        before=self.read();op=str(uuid.uuid4());real_exit=transaction.Atomic.__exit__
        def lost_reply(atomic,*args):
            result=real_exit(atomic,*args)
            if atomic.durable:raise InterfaceError('synthetic lost COMMIT response')
            return result
        with patch.object(transaction.Atomic,'__exit__',lost_reply):
            with self.assertRaisesMessage(tags.SharedTagError,'WRITE_OUTCOME_REQUIRES_READBACK'):self.save(note={'action':'set','value':'Committed once'},revision=before['revision'],op=op)
        connection.close()
        self.assertTrue(profiles.read_back(operation_id=op,before_revision=before['revision'],**self.ctx)['current'])
        self.assertEqual(ManagedProfileCommit.objects.count(),1);self.assertEqual(PrivateNoteAudit.objects.count(),1)

    def test_http_uses_exact_authenticated_assignment_and_no_legacy_routes(self):
        from rest_framework.test import APIClient
        client=APIClient();client.force_authenticate(self.user)
        prefix=f'/api/tenants/{self.tenants[0].pk}/'
        context=client.get(prefix+'editorial-tags/',secure=True)
        self.assertTrue(context.data['profile_journey'])
        url=prefix+f'managed-profiles/organization/{self.org.pk}/'
        response=client.get(url,secure=True);self.assertEqual(response.status_code,200)
        self.assertEqual(client.put(prefix+'managed-profiles/organization/',{},format='json',secure=True).status_code,405)
        self.assertEqual(client.post('/api/categories/',{'name':'Blocked','slug':'blocked'},format='json',secure=True).status_code,403)
        self.assertEqual(client.post('/api/subcategories/',{'name':'Blocked','slug':'blocked'},format='json',secure=True).status_code,403)
        body={'revision':response.data['revision'],'operation_id':str(uuid.uuid4()),'values':{},'note_patch':{'action':'set','value':''},'tag_patch':None,'confirmed_public':False}
        self.assertEqual(client.put(url,body,format='json',secure=True).status_code,200)
        self.assertEqual(client.get(prefix+'organizations/',secure=True).status_code,403)
        self.assertEqual(client.put(prefix+f'editorial-tags/organization/{self.org.pk}/',{},format='json',secure=True).status_code,404)
        with override_settings(CANONICAL_WRITER_ENABLED=False):self.assertEqual(client.get(url,secure=True).status_code,404)

    def test_two_concurrent_writes_share_one_revision_winner(self):
        import threading
        from crm.test_phase6a2_backfill import LegacyBackfillTests
        from django.db import connections
        before=self.read()['revision'];barrier=threading.Barrier(2);results=[];errors=[]
        def run(value):
            try:
                barrier.wait(timeout=5)
                result=profiles.write_profile(expected_revision=before,operation_id=str(uuid.uuid4()),values={},note_patch={'action':'set','value':value},**self.ctx);results.append(result)
            except Exception as error:errors.append(error)
            finally:connections.close_all()
        workers=[threading.Thread(target=run,args=(v,)) for v in ('First','Second')]
        for worker in workers:worker.start()
        for worker in workers:worker.join(7);self.assertFalse(worker.is_alive())
        self.assertEqual(len(results),1);self.assertEqual(len(errors),1);self.assertIn('STALE_REVISION',str(errors[0]));self.assertEqual(ManagedProfileCommit.objects.count(),1)

    def test_managed_provider_matching_import_guards_survive_flag_rollback(self):
        import importlib
        from django.core.exceptions import PermissionDenied
        from crm.tenant_access import require_tenant_operation
        ai=importlib.import_module('crm.services.import.ai_suggestions');matching=importlib.import_module('crm.services.import.matchers')
        with override_settings(STRICT_TENANT_ACCESS_ENABLED=False,SHARING_ACCESS_ENABLED=False):
            for fn in (lambda:require_tenant_operation(self.tenants[0].pk,{'redigerer'},actor=self.user),lambda:ai.generate_ai_suggestions(self.tenants[0],{},{}),lambda:ai._build_openai_input(self.tenants[0],{},{}),lambda:matching.match_row_entities(self.tenants[0],{})):
                with self.assertRaises(PermissionDenied):fn()

    def test_unbound_legacy_scope_is_closed(self):
        from crm.models import Person,Tenant
        unmanaged=Tenant.objects.create(name='Unmanaged synthetic',slug='unmanaged-synthetic')
        for model,values in ((Organization,{'name':'Synthetic unbound'}),(Person,{'full_name':'Synthetic unbound'})):
            with self.assertRaises(DatabaseError),transaction.atomic():model.objects.create(tenant=self.tenants[0],**values)
        with self.assertRaises(DatabaseError),transaction.atomic():Organization.objects.filter(pk=self.org.pk).update(tenant_id=unmanaged.pk,note='Escape')
        self.org.refresh_from_db();self.assertEqual(self.org.tenant_id,self.tenants[0].pk)

    def test_related_guard_checks_both_cross_domain_endpoints(self):
        from crm.models import SharingDomain,Tenant,OrganizationPerson,PersonContact
        from crm.test_phase6a1_foundation import fixture_bound
        domain=SharingDomain.objects.create(name='Other synthetic',slug='other-synthetic')
        tenant=fixture_bound(Tenant,name='Other',slug='other',sharing_domain=domain)
        org=fixture_bound(Organization,name='Other',tenant=tenant,sharing_domain=domain)
        with self.assertRaises(DatabaseError),transaction.atomic():OrganizationPerson.objects.create(tenant=tenant,organization=org,person=self.people[0])
        with self.assertRaises(DatabaseError),transaction.atomic():PersonContact.objects.create(tenant=tenant,person=self.people[0],type='EMAIL',value='private@example.invalid')

    def test_managed_person_uses_own_assignment_and_same_atomic_writer(self):
        from crm.models import PersonTenantAssignment, PersonNoteOverlay
        from crm.test_phase6a1_foundation import fixture_assignment
        person=self.people[0];assignment=PersonTenantAssignment.objects.get(person=person,tenant=self.tenants[0])
        ctx=self.ctx|{'entity_type':'person','entity_id':person.pk,'assignment_id':assignment.pk}
        before=profiles.read_profile(**ctx)
        profiles.write_profile(expected_revision=before['revision'],operation_id=str(uuid.uuid4()),values={'full_name':'Canonical person exact '},note_patch={'action':'set','value':''},**ctx)
        self.assertEqual(profiles.read_profile(**ctx)['core'],before['core']|{'full_name':'Canonical person exact '})
        self.assertEqual(PersonNoteOverlay.objects.get(assignment=assignment).note,'')
        self.assertEqual(CanonicalWriteAudit.objects.get().entity_type,'person')

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True,PUBLIC_IMAGE_API_SCHEMA_ENABLED=False)
    def test_managed_publish_and_private_note_have_one_safe_public_target(self):
        from rest_framework.test import APIClient
        self.save(values={'is_published':True,'email':'public@example.invalid'},note={'action':'set','value':'PRIVATE OVERLAY TOKEN'},confirmed=True)
        response=APIClient().get(f'/api/public/actors/id/{self.org.pk}/',secure=True)
        self.assertEqual(response.status_code,200);self.assertEqual(response.data['canonical_id'],self.org.pk)
        self.assertEqual(response.data['email'],'public@example.invalid')
        self.assertNotIn('PRIVATE OVERLAY TOKEN',str(response.data))
        self.assertNotIn('note',response.data);self.assertNotIn('internal_tags',response.data)
        self.assertEqual(APIClient().get('/api/public/actors/',{'q':'PRIVATE OVERLAY TOKEN'},secure=True).data,[])

    def test_unpublish_with_shared_tags_still_requires_published_edit_capability(self):
        from crm.services import sharing_access as access
        self.save(values={'is_published':True},confirmed=True)
        before=self.read();count=ManagedProfileCommit.objects.count()
        with patch.object(access,'CAPABILITY_ROLES',access.CAPABILITY_ROLES|{access.Capability.EDIT_PUBLISHED_CORE:frozenset()}):
            with self.assertRaisesMessage(tags.SharedTagError,'CAPABILITY_DENIED'):
                self.save(values={'is_published':False},tags_patch={'shared_ids':[],'internal_names':[]},confirmed=True)
        self.assertEqual(self.read(),before);self.assertEqual(ManagedProfileCommit.objects.count(),count)

    def test_stale_repeatable_read_guards_close_global_taxonomy_and_audit(self):
        import threading
        from django.db import connection,connections
        from crm.models import Category,Subcategory,SharingDomainAuthority
        category=Category.objects.create(name='Before authority',slug='before-authority')
        subcategory=Subcategory.objects.create(category=category,name='Before authority',slug='before-authority')
        ready=threading.Barrier(4);go=threading.Event();errors=[]
        def action(index):
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
                    self.assertEqual(SharingDomainAuthority.objects.count(),0);ready.wait(5);self.assertTrue(go.wait(5))
                    if index==0:Category.objects.filter(pk=category.pk).update(name='Stale')
                    elif index==1:Subcategory.objects.filter(pk=subcategory.pk).update(name='Stale')
                    else:CanonicalWriteAudit.objects.create(actor_id=self.user.pk,tenant_id=self.tenants[0].pk,assignment_id=self.assignment.pk,sharing_domain_id=self.domain.pk,agreement_id=self.agreement.pk,entity_type='organization',entity_id=self.org.pk,action='edit_shared_core',previous_revision=0,revision=1,write_stamp=uuid.uuid4(),changed_fields=['name'],occurred_at=__import__('django.utils.timezone',fromlist=['now']).now())
            except Exception as error:errors.append(error)
            finally:connections.close_all()
        workers=[threading.Thread(target=action,args=(i,)) for i in range(3)]
        for worker in workers:worker.start()
        ready.wait(5);self.mark();go.set()
        for worker in workers:worker.join(7);self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors),3);self.assertTrue(all(isinstance(e,DatabaseError) for e in errors),str(errors))
        category.refresh_from_db();subcategory.refresh_from_db();self.assertEqual(category.name,'Before authority');self.assertEqual(subcategory.name,'Before authority');self.assertEqual(CanonicalWriteAudit.objects.count(),0)

    def test_taxonomy_boundary_fences_new_domains_until_commit(self):
        import threading
        from django.db import connection,connections
        from crm.models import Category,SharingDomain
        category=Category.objects.create(name='Before domain',slug='before-domain');errors=[]
        def create_domain():
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:cursor.execute("SET LOCAL lock_timeout='300ms'")
                    SharingDomain.objects.create(name='Concurrent new domain',slug='concurrent-new-domain')
            except Exception as error:errors.append(error)
            finally:connections.close_all()
        with transaction.atomic():
            Category.objects.filter(pk=category.pk).update(name='Serialized first')
            worker=threading.Thread(target=create_domain);worker.start();worker.join(3);self.assertFalse(worker.is_alive())
            self.assertEqual(len(errors),1);self.assertIsInstance(errors[0],DatabaseError)
        self.assertFalse(SharingDomain.objects.filter(slug='concurrent-new-domain').exists())
