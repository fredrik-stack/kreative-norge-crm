import uuid,threading
from datetime import timedelta
from unittest.mock import patch
from django.test import TransactionTestCase,override_settings
from django.contrib.auth import get_user_model
from django.db import transaction,connection,DatabaseError,InterfaceError,close_old_connections
from django.utils import timezone
from rest_framework.test import APIClient
from crm.models import Tenant,SharingDomain,TenantMembership,SharingAgreement,SharingAgreementAcceptance,Place,PlaceChange,PlaceSourceIdentity,GlobalPlaceGrant,GlobalPlaceGrantRevocation
from crm.test_phase6a1_foundation import fixture_bound
from crm.services import places,place_sources as sources

FLAGS=dict(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,PLACE_READ_ENABLED=True,PLACE_WRITE_ENABLED=True,SECURE_SSL_REDIRECT=False)

@override_settings(**FLAGS)
class PlaceTests(TransactionTestCase):
    def setUp(self):
        self.domain=SharingDomain.objects.create(name='Synthetic domain',slug='place-synthetic')
        self.tenant=fixture_bound(Tenant,name='Synthetic',slug='place-synthetic',sharing_domain=self.domain)
        self.user=get_user_model().objects.create_user(username='place-synthetic',is_superuser=True,is_staff=True)
        self.membership=TenantMembership.objects.create(user=self.user,tenant=self.tenant,role='redigerer')
        self.agreement=SharingAgreement.objects.create(sharing_domain=self.domain,version=1,text='SYNTHETIC',effective_at=timezone.now()-timedelta(days=1),created_by=self.user)
        SharingAgreementAcceptance.objects.create(user=self.user,tenant=self.tenant,agreement=self.agreement)
        self.ctx=dict(user_id=self.user.pk,tenant_id=self.tenant.pk,sharing_domain_id=self.domain.pk)
    def manual(self,name='Synthetic locality',**kw):
        return dict(name=name,country_code='NO',kind='LOCALITY',region='Nordland',municipality='Bodø',locality='',confirmed=True)|kw
    def create(self,**kw):return places.create(operation_id=str(uuid.uuid4()),manual=self.manual(),**(self.ctx|kw))
    def source(self,code='0301'):
        return next(r for r in sources.catalog()['records'] if r['namespace']=='SSB_KLASS_131' and r['external_id']==code and sources.current(r))

    def test_create_reuse_readback_and_no_superadmin_requirement(self):
        result=self.create();again=self.create()
        self.assertTrue(result['created']);self.assertFalse(again['created']);self.assertEqual(result['place']['id'],again['place']['id'])
        self.assertEqual(Place.objects.count(),1);self.assertEqual(PlaceChange.objects.count(),2)
        self.assertEqual(result['place']['verification'],'USER');self.assertEqual(result['place']['administrative_codes'],[])
        receipt=places.read_back(operation_id=result['operation_id'],**self.ctx);self.assertTrue(receipt['committed'] and receipt['current'])
        with self.assertRaisesMessage(places.PlaceError,'OPERATION_ALREADY_COMMITTED'):places.create(operation_id=result['operation_id'],manual=self.manual(),**self.ctx)

    def test_source_codes_namespaces_and_no_provider_or_coordinates(self):
        with patch('crm.services.place_sources.build_opener',side_effect=AssertionError('No network')):
            result=places.create(operation_id=str(uuid.uuid4()),source_key=sources.record_key(self.source()),**self.ctx)
        place=Place.objects.get(pk=result['place']['id']);self.assertEqual(place.verification,'SOURCE')
        self.assertEqual(place.sources.get().external_id,'0301');self.assertEqual(place.administrative_codes[0]['namespace'],'SSB_KLASS_131')
        self.assertNotIn('latitude',{f.name for f in Place._meta.fields})
        historical=next(r for r in sources.catalog()['records'] if r['namespace']=='SSB_KLASS_131' and not sources.current(r))
        with self.assertRaisesMessage(places.PlaceError,'HISTORICAL_SOURCE_REQUIRES_REVIEW'):places.create(operation_id=str(uuid.uuid4()),source_key=sources.record_key(historical),**self.ctx)

    def test_manual_duplicates_similarity_and_geographic_context(self):
        one=self.create()['place']['id']
        with self.assertRaisesMessage(places.PlaceError,'SIMILAR_PLACES_REQUIRE_SELECTION'):
            places.create(operation_id=str(uuid.uuid4()),manual=self.manual('Synthetic localit'),**self.ctx)
        other=places.create(operation_id=str(uuid.uuid4()),manual=self.manual(region='Trøndelag'),**self.ctx)
        foreign=places.create(operation_id=str(uuid.uuid4()),manual=self.manual(country_code='GB',region='England'),**self.ctx)
        self.assertNotEqual(one,other['place']['id']);self.assertNotEqual(one,foreign['place']['id'])
        with self.assertRaisesMessage(places.PlaceError,'MANUAL_CONTEXT_REQUIRED'):places.create(operation_id=str(uuid.uuid4()),manual=self.manual(region='',municipality=''),**self.ctx)

    def test_django_superuser_tenant_superadmin_and_wrong_domain_never_bypass(self):
        p=self.create()['place'];self.membership.role='superadmin';self.membership.save()
        with self.assertRaisesMessage(places.PlaceError,'GLOBAL_PLACE_CAPABILITY_REQUIRED'):
            places.govern(place_id=p['id'],expected_revision=p['revision_token'],operation_id=str(uuid.uuid4()),action='DEACTIVATE',confirmed_global=True,**self.ctx)
        self.membership.is_active=False;self.membership.save()
        with self.assertRaises(Exception):self.create()
        self.assertEqual(Place.objects.count(),1)
        with override_settings(PLACE_READ_ENABLED=False):
            with self.assertRaisesMessage(places.PlaceError,'PLACES_DISABLED'):places.search(**self.ctx)

    def test_global_grant_stale_correction_redirect_deactivation_and_history(self):
        p=self.create()['place'];proposal=places.propose_correction(place_id=p['id'],expected_revision=p['revision_token'],operation_id=str(uuid.uuid4()),name='Suggested name',**self.ctx)
        self.assertEqual(Place.objects.get(pk=p['id']).name,'Synthetic locality')
        grant=GlobalPlaceGrant.objects.create(user=self.user,granted_by=self.user,approval_reference='SYNTHETIC ONLY')
        result=places.govern(place_id=p['id'],expected_revision=p['revision_token'],operation_id=str(uuid.uuid4()),action='RENAME',confirmed_global=True,name='Verified locality',**self.ctx)
        with self.assertRaisesMessage(places.PlaceError,'STALE_REVISION'):places.govern(place_id=p['id'],expected_revision=p['revision_token'],operation_id=str(uuid.uuid4()),action='DEACTIVATE',confirmed_global=True,**self.ctx)
        self.assertFalse(places.read_back(operation_id=proposal['operation_id'],**self.ctx)['current'])
        other=places.create(operation_id=str(uuid.uuid4()),manual=self.manual('Distinct locality',region='Trøndelag'),**self.ctx)['place']
        moved=places.govern(place_id=p['id'],expected_revision=result['place']['revision_token'],operation_id=str(uuid.uuid4()),action='REDIRECT',confirmed_global=True,target_id=other['id'],target_revision=other['revision_token'],**self.ctx)
        self.assertEqual(places.resolve(Place.objects.get(pk=p['id'])).pk,other['id'])
        GlobalPlaceGrantRevocation.objects.create(grant=grant,actor=self.user,reason='Synthetic revocation')
        with self.assertRaisesMessage(places.PlaceError,'GLOBAL_PLACE_CAPABILITY_REQUIRED'):places.govern(place_id=other['id'],expected_revision=other['revision_token'],operation_id=str(uuid.uuid4()),action='DEACTIVATE',confirmed_global=True,**self.ctx)
        self.assertEqual(PlaceChange.objects.filter(action='REDIRECT').count(),1)

    def test_sql_bypass_and_forged_administrative_truth_fail_atomically(self):
        with self.assertRaises(DatabaseError),transaction.atomic():
            Place.objects.create(name='Bypass',normalized_name='bypass',country_code='NO',kind='LOCALITY',region='Nordland',identity_key='a'*64,verification='USER',administrative_codes=[{'code':'18'}])
        p=self.create()['place']
        with self.assertRaises(DatabaseError),transaction.atomic():Place.objects.filter(pk=p['id']).update(name='Bypass')
        with self.assertRaises(DatabaseError),transaction.atomic():
            with connection.cursor() as c:c.execute('DELETE FROM crm_placechange WHERE place_id=%s',[p['id']])
        self.assertEqual(Place.objects.get(pk=p['id']).name,'Synthetic locality')

    def test_api_default_off_scope_and_provider_pii_denial(self):
        client=APIClient();client.force_authenticate(self.user)
        url=f'/api/tenants/{self.tenant.pk}/places/'
        self.assertEqual(client.get(url).status_code,200)
        self.assertIn('no-store',client.get(url)['Cache-Control'])
        response=client.post(url,{'operation_id':str(uuid.uuid4()),'manual':self.manual()},format='json');self.assertEqual(response.status_code,201,response.content)
        lookup=f'/api/tenants/{self.tenant.pk}/places/source-lookup/'
        response=client.post(lookup,{'query':'Bodø','person_name':'Do not send'},format='json');self.assertEqual(response.status_code,400)
        with override_settings(PLACE_READ_ENABLED=False):self.assertEqual(client.get(url).status_code,404)
        self.membership.is_active=False;self.membership.save();self.assertEqual(client.get(url).status_code,403)

    def test_read_gate_does_not_enable_write_and_no_network_during_reuse(self):
        with override_settings(CANONICAL_WRITER_ENABLED=False,PLACE_WRITE_ENABLED=False):
            self.assertEqual(places.search(**self.ctx)['places'],[])
            with self.assertRaisesMessage(places.PlaceError,'PLACES_DISABLED'):self.create()

    def test_concurrent_manual_create_reuses_single_global_identity(self):
        barrier=threading.Barrier(2);out=[]
        def worker():
            close_old_connections()
            try:barrier.wait(timeout=5);out.append(self.create()['place']['id'])
            except Exception as e:out.append(str(e))
            finally:close_old_connections()
        workers=[threading.Thread(target=worker) for _ in range(2)]
        for w in workers:w.start()
        for w in workers:w.join(timeout=10)
        self.assertEqual(len(out),2);self.assertTrue(all(type(v)is int for v in out),out);self.assertEqual(len(set(out)),1)
        self.assertEqual(Place.objects.count(),1)

    def test_failure_rolls_back_and_lost_commit_is_read_back_without_replay(self):
        with patch('crm.services.places._receipt',side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):self.create()
        self.assertEqual(Place.objects.count(),0)
        op=str(uuid.uuid4());original=connection.commit
        def committed_then_lost():
            original();raise InterfaceError('synthetic dropped acknowledgement')
        with patch.object(connection,'commit',side_effect=committed_then_lost):
            with self.assertRaisesMessage(Exception,'WRITE_OUTCOME_REQUIRES_READBACK'):places.create(operation_id=op,manual=self.manual(),**self.ctx)
        receipt=places.read_back(operation_id=op,**self.ctx)
        self.assertTrue(receipt['committed'] and receipt['current']);self.assertEqual(Place.objects.count(),1)
        self.assertEqual(PlaceChange.objects.count(),1)

    def test_source_refresh_is_global_capability_and_preserves_internal_identity(self):
        r=self.source();p=places.create(operation_id=str(uuid.uuid4()),source_key=sources.record_key(r),**self.ctx)['place']
        GlobalPlaceGrant.objects.create(user=self.user,granted_by=self.user,approval_reference='SYNTHETIC ONLY')
        result=places.govern(place_id=p['id'],expected_revision=p['revision_token'],operation_id=str(uuid.uuid4()),action='SOURCE_REFRESH',source_key=sources.record_key(r),confirmed_global=True,**self.ctx)
        self.assertEqual(result['place']['id'],p['id']);self.assertEqual(PlaceSourceIdentity.objects.count(),1)
        self.assertEqual(result['place']['revision'],2)

    def test_ssr_whitelist_signed_confirmation_and_provider_gate(self):
        import io,json
        class Reply(io.BytesIO):
            def geturl(self):return 'https://ws.geonorge.no/stedsnavn/v1/sted'
        body={'navn':[{'stedsnummer':586988,'stedstatus':'aktiv','navneobjekttype':'Øygruppe i sjø','stedsnavn':[{'skrivemåte':'Svalbard','skrivemåtestatus':'internasjonal og prioritert'}],'kommuner':[{'kommunenummer':'2100','kommunenavn':'Svalbard'}],'fylker':[{'fylkesnummer':'21','fylkesnavn':'Svalbard'}],'representasjonspunkt':{'nord':123,'ost':456},'person_name':'forbidden'}]}
        with override_settings(PLACE_PROVIDER_LOOKUP_ENABLED=True),patch('crm.services.place_sources.build_opener') as opener:
            opener.return_value.open.return_value=Reply(json.dumps(body).encode())
            result=sources.lookup_ssr('Svalbard')[0]
            self.assertNotIn('representasjonspunkt',result);self.assertNotIn('person_name',result)
            self.assertEqual(sources.administrative_codes(result),[{'namespace':'KARTVERKET_SSR_TERRITORY','code':'2100','version':result['version']}])
            created=places.create(operation_id=str(uuid.uuid4()),confirmation_token=result['confirmation_token'],**self.ctx)
            self.assertEqual(created['place']['kind'],'TERRITORY')
            with self.assertRaisesMessage(places.PlaceError,'STALE_SOURCE_CONFIRMATION'):places.create(operation_id=str(uuid.uuid4()),confirmation_token=result['confirmation_token']+'tampered',**self.ctx)
        with self.assertRaisesMessage(sources.SourceError,'PROVIDER_LOOKUP_DISABLED'):sources.lookup_ssr('Svalbard')

    def test_reverse_guard_is_explicit_after_semantic_writes(self):
        import importlib
        from django.db import connection
        from types import SimpleNamespace
        migration=importlib.import_module('crm.migrations.0052_place_core')
        self.create()
        with transaction.atomic(),self.assertRaisesMessage(RuntimeError,'code-only rollback'):migration.require_unused(None,SimpleNamespace(connection=connection))

    def test_global_similarity_mutex_covers_different_domains_and_users(self):
        second_domain=SharingDomain.objects.create(name='Other',slug='other-place-domain')
        tenant=fixture_bound(Tenant,name='Other',slug='other-place-tenant',sharing_domain=second_domain)
        user=get_user_model().objects.create_user(username='other-place-user')
        TenantMembership.objects.create(user=user,tenant=tenant,role='redigerer')
        agreement=SharingAgreement.objects.create(sharing_domain=second_domain,version=1,text='SYNTHETIC',effective_at=timezone.now()-timedelta(days=1),created_by=user)
        SharingAgreementAcceptance.objects.create(user=user,tenant=tenant,agreement=agreement)
        contexts=[self.ctx,dict(user_id=user.pk,tenant_id=tenant.pk,sharing_domain_id=second_domain.pk)]
        barrier=threading.Barrier(2);results=[]
        def worker(i):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                value=places.create(operation_id=str(uuid.uuid4()),manual=self.manual(['Synthetic locality','Synthetic localit'][i]),**contexts[i])
                results.append(value['place']['id'])
            except Exception as e:results.append(str(e))
            finally:close_old_connections()
        threads=[threading.Thread(target=worker,args=(i,))for i in (0,1)]
        for t in threads:t.start()
        for t in threads:t.join(timeout=10)
        self.assertEqual(len(results),2);self.assertEqual(sum(type(x)is int for x in results),1,results)
        self.assertIn('SIMILAR_PLACES_REQUIRE_SELECTION',results);self.assertEqual(Place.objects.count(),1)

    def test_reverse_refuses_repeatable_read_even_before_any_semantic_rows(self):
        import importlib
        from types import SimpleNamespace
        migration=importlib.import_module('crm.migrations.0052_place_core')
        with transaction.atomic():
            with connection.cursor()as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            with self.assertRaisesMessage(RuntimeError,'READ COMMITTED'):migration.require_unused(None,SimpleNamespace(connection=connection))

    def test_historical_planned_or_missing_ssr_status_is_not_confirmable(self):
        import io,json
        class Reply(io.BytesIO):
            def geturl(self):return 'https://ws.geonorge.no/stedsnavn/v1/sted'
        for status in ('relikt','planlagt',None):
            row={'stedsnummer':586988,'stedstatus':status,'stedsnavn':[{'skrivemåte':'Svalbard','skrivemåtestatus':'godkjent og prioritert'}],'kommuner':[{'kommunenummer':'2100','kommunenavn':'Svalbard'}]}
            with override_settings(PLACE_PROVIDER_LOOKUP_ENABLED=True),patch('crm.services.place_sources.build_opener')as opener:
                opener.return_value.open.return_value=Reply(json.dumps({'navn':[row]}).encode())
                self.assertEqual(sources.lookup_ssr('Svalbard'),[])

    def test_deactivated_history_cannot_be_recreated_by_a_similar_spelling(self):
        p=self.create()['place']
        GlobalPlaceGrant.objects.create(user=self.user,granted_by=self.user,approval_reference='SYNTHETIC')
        places.govern(place_id=p['id'],expected_revision=p['revision_token'],operation_id=str(uuid.uuid4()),action='DEACTIVATE',confirmed_global=True,**self.ctx)
        with self.assertRaisesMessage(places.PlaceError,'PLACE_HISTORY_CONFLICT'):
            places.create(operation_id=str(uuid.uuid4()),manual=self.manual('Synthetic localit'),**self.ctx)
        result=places.search(query='Synthetic',**self.ctx)
        self.assertEqual(result['places'],[]);self.assertEqual(result['history'][0]['id'],p['id'])

    def test_domain_acceptance_matches_existing_6a_contract_with_exact_membership(self):
        # Approved ADR-011 §8 and test_sharing_access.test_cross_tenant_domain_and_assignment_denials.
        other=fixture_bound(Tenant,name='Other member tenant',slug='other-member-tenant',sharing_domain=self.domain)
        ctx=self.ctx|{'tenant_id':other.pk}
        with self.assertRaises(Exception):places.create(operation_id=str(uuid.uuid4()),manual=self.manual(),**ctx)
        TenantMembership.objects.create(user=self.user,tenant=other,role='redigerer')
        result=places.create(operation_id=str(uuid.uuid4()),manual=self.manual(),**ctx)
        self.assertTrue(result['created']);self.assertEqual(PlaceChange.objects.get().tenant_id,other.pk)
        self.assertEqual(SharingAgreementAcceptance.objects.count(),1)
        foreign=SharingDomain.objects.create(name='Foreign',slug='foreign-agreement-domain')
        with self.assertRaises(Exception):places.create(operation_id=str(uuid.uuid4()),manual=self.manual(),**(ctx|{'sharing_domain_id':foreign.pk}))
