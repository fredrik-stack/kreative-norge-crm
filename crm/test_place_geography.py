import uuid,threading
from unittest.mock import patch
from django.test import TransactionTestCase,SimpleTestCase,override_settings
from django.db import transaction,connection,DatabaseError,InterfaceError,close_old_connections
from rest_framework.test import APIClient
from crm import test_places as fixtures
from crm.models import Tenant,GeographicTenantRuleSet,GeographicTenantRule,GeographicRuleChange,OrganizationTenantAssignment,PersonTenantAssignment
from crm.test_phase6a1_foundation import fixture_bound
from crm.services import geography as service,places,place_sources as sources,place_parser

@override_settings(**fixtures.FLAGS,GEOGRAPHIC_SUGGESTIONS_ENABLED=True)
class GeographicTests(TransactionTestCase):
    def setUp(self):
        fixtures.PlaceTests.setUp(self)
        self.membership.role='gruppeadmin';self.membership.save()
        for slug in sorted({r[2]for r in service.DEFAULT_RULES}):fixture_bound(Tenant,name=slug,slug=slug,sharing_domain=self.domain)
    def install(self,**kw):return service.install(**(dict(operation_id=str(uuid.uuid4()),expected_revision=service.read_rules(**self.ctx)['revision'],use_default=True)|kw),**self.ctx)
    def source_place(self,namespace,code):
        r=service.code_record(namespace,code)
        return places.create(operation_id=str(uuid.uuid4()),source_key=sources.record_key(r),**self.ctx)['place']['id']
    def test_all_sixteen_regions_territory_and_foreign_unresolved(self):
        installed=self.install();self.assertEqual(len(installed['rules']),16)
        for ns,code,slug in service.DEFAULT_RULES:
            id=self.source_place(ns,code);result=service.suggest(place_ids=[id],**self.ctx)
            self.assertEqual(len(result['suggestions']),1,(ns,code,result));self.assertEqual(Tenant.objects.get(pk=result['suggestions'][0]['tenant_id']).slug,slug)
            self.assertTrue(result['suggestions'][0]['reasons'][0]['geographic'])
        foreign=places.create(operation_id=str(uuid.uuid4()),manual=fixtures.PlaceTests.manual(self,'Foreign',country_code='GB',region='England'),**self.ctx)['place']['id']
        manual=places.create(operation_id=str(uuid.uuid4()),manual=fixtures.PlaceTests.manual(self),**self.ctx)['place']['id']
        result=service.suggest(place_ids=[foreign,manual],chosen_tenant_id=self.tenant.pk,**self.ctx)
        self.assertEqual([r['reason']for r in result['fallbacks']],['FOREIGN','UNRESOLVED']);self.assertFalse(result['override']['applied_to_assignment'])
        self.assertEqual(OrganizationTenantAssignment.objects.count()+PersonTenantAssignment.objects.count(),0)
    def test_overlap_multiple_places_and_version_history(self):
        first=self.install();rules=service.default_rules(self.domain.pk)
        rules.append(rules[0]|{'tenant_id':self.tenant.pk})
        second=self.install(use_default=False,rules=rules)
        self.assertEqual(second['ruleset']['version'],2);self.assertEqual(GeographicTenantRuleSet.objects.get(pk=first['ruleset']['id']).status,'RETIRED')
        a=self.source_place('SSB_KLASS_104','18');b=self.source_place('SSB_KLASS_104','50')
        self.assertEqual(len(service.suggest(place_ids=[a,b],**self.ctx)['suggestions']),3)
        self.assertFalse(service.read_back(operation_id=first['operation_id'],**self.ctx)['current'])
    def test_no_superuser_fallback_and_wrong_domain_or_code(self):
        self.membership.role='redigerer';self.membership.save()
        with self.assertRaises(Exception):self.install()
        self.assertEqual(GeographicRuleChange.objects.count(),0)
        self.membership.role='gruppeadmin';self.membership.save()
        bad=service.default_rules(self.domain.pk);bad[0]['source_version']='historical-or-forged'
        with self.assertRaisesMessage(service.GeographicError,'SYSTEM_VALIDATED_CURRENT_CODE_REQUIRED'):self.install(use_default=False,rules=bad)
        with self.assertRaises(Exception):service.read_rules(**(self.ctx|{'sharing_domain_id':self.domain.pk+999}))
        with override_settings(GEOGRAPHIC_SUGGESTIONS_ENABLED=False):
            with self.assertRaisesMessage(service.GeographicError,'GEOGRAPHY_DISABLED'):service.read_rules(**self.ctx)
    def test_atomic_rollback_sql_guards_and_idempotent_receipt(self):
        with patch.object(GeographicRuleChange.objects,'create',side_effect=RuntimeError('synthetic failure')):
            with self.assertRaises(RuntimeError):self.install()
        self.assertEqual(GeographicTenantRuleSet.objects.count(),0)
        result=self.install()
        with self.assertRaisesMessage(service.GeographicError,'OPERATION_ALREADY_COMMITTED'):self.install(operation_id=result['operation_id'])
        self.assertTrue(service.read_back(operation_id=result['operation_id'],**self.ctx)['current'])
        with self.assertRaises(DatabaseError),transaction.atomic():connection.cursor().execute("UPDATE crm_geographictenantrule SET code='999' WHERE ruleset_id=%s",[result['ruleset']['id']])
        with self.assertRaises(DatabaseError),transaction.atomic():GeographicTenantRuleSet.objects.filter(pk=result['ruleset']['id']).update(name='Bypass')
        with self.assertRaises(DatabaseError),transaction.atomic():GeographicTenantRuleSet.objects.create(sharing_domain=self.domain,version=9,name='Bypass',status='RETIRED',valid_from=service.timezone.now())
    def test_stale_concurrency_and_lost_commit_readback(self):
        before=service.read_rules(**self.ctx)['revision'];barrier=threading.Barrier(2);out=[]
        def worker():
            close_old_connections()
            try:barrier.wait(timeout=5);self.install(expected_revision=before);out.append('committed')
            except Exception as e:out.append(str(e))
            finally:close_old_connections()
        threads=[threading.Thread(target=worker)for _ in range(2)]
        for t in threads:t.start()
        for t in threads:t.join(timeout=10)
        self.assertCountEqual(out,['committed','STALE_REVISION'])
        op=str(uuid.uuid4());before=service.read_rules(**self.ctx)['revision'];commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost ack')
        with patch.object(connection,'_commit',side_effect=lost):
            with self.assertRaisesMessage(Exception,'WRITE_OUTCOME_REQUIRES_READBACK'):service.install(operation_id=op,expected_revision=before,use_default=True,**self.ctx)
        self.assertTrue(service.read_back(operation_id=op,**self.ctx)['current'])
    def test_api_pii_rejected_and_flags_fail_closed(self):
        client=APIClient();client.force_authenticate(self.user);url=f'/api/tenants/{self.tenant.pk}/places/geography/suggestions/'
        self.assertEqual(client.post(url,{'place_ids':[],'person_name':'Never provider input'},format='json').status_code,400)
        response=client.post(url,{'place_ids':[]},format='json');self.assertEqual(response.status_code,200);self.assertIn('no-store',response['Cache-Control'])
        with override_settings(GEOGRAPHIC_SUGGESTIONS_ENABLED=False):self.assertEqual(client.post(url,{'place_ids':[]},format='json').status_code,404)

class LegacyParserTests(SimpleTestCase):
    def test_equal_names_need_context_and_multi_values(self):
        result=place_parser.parse_legacy('Nes');self.assertEqual(result['parts'][0]['status'],'AMBIGUOUS')
        result=place_parser.parse_legacy('Nes, Akershus');self.assertEqual(len(result['parts'][0]['candidates']),1);self.assertEqual(result['parts'][0]['candidates'][0]['external_id'],'3228')
        result=place_parser.parse_legacy('Bodø; Trondheim / Oslo');self.assertEqual(len(result['parts']),3);self.assertEqual(result['writes'],0);self.assertFalse(result['mapping_approved'])
    def test_history_foreign_and_unknown_are_never_automatic_truth(self):
        self.assertEqual(place_parser.parse_legacy('Viken')['status'],'REVIEW_REQUIRED')
        self.assertEqual(place_parser.parse_legacy('Paris, France')['parts'][0]['status'],'FOREIGN_REVIEW')
        self.assertEqual(place_parser.parse_legacy('Unknown synthetic place')['parts'][0]['status'],'UNRESOLVED')
        self.assertEqual(place_parser.parse_legacy('')['status'],'EMPTY')
        r=next(r for r in sources.catalog()['records']if r['namespace']=='SSB_KLASS_131'and r['external_id']=='1902'and not sources.current(r))
        successors=place_parser.current_successors(r);self.assertEqual([r['external_id']for r in successors],['5501'])

    def test_minimized_shadow_contains_no_profile_identity_and_requires_gate(self):
        from crm.services import place_shadow
        result=place_shadow.analyze_grouped({'actor_values':[{'text':'Nes','count':2}],'person_values':[{'text':'Paris, France','count':1}]})
        self.assertEqual(result['profile_identifiers_exported'],0)
        self.assertFalse(result['mapping_approved']);self.assertEqual(result['writes'],0)
        self.assertEqual(result['summary']['actor_values']['profiles'],{'REVIEW_REQUIRED':2})
        with override_settings(PLACE_SHADOW_ENABLED=False):
            with self.assertRaisesMessage(ValueError,'PLACE_SHADOW_DISABLED'):place_shadow.shadow()

    def test_current_name_does_not_hide_historical_split(self):
        for text in ('Haram','Ålesund'):
            result=place_parser.parse_legacy(text)
            self.assertEqual(result['status'],'REVIEW_REQUIRED')
            self.assertTrue(result['parts'][0]['unresolved_history'])
            self.assertNotEqual(result['parts'][0]['status'],'CURRENT_CANDIDATE')

    def test_comma_separated_places_are_not_lost_as_impossible_county_context(self):
        result=place_parser.parse_legacy('Bergen, Oslo')
        self.assertEqual([p['raw_text']for p in result['parts']],['Bergen','Oslo'])
        self.assertTrue(all(p['candidates']for p in result['parts']))
