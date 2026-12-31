from collections import Counter
from uuid import uuid4
from pathlib import Path
from unittest.mock import patch

from django.db import connection
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixtures
from crm.models import ImportDraftState, Organization, OrganizationImageRelease, Person
from crm.services.import_v2 import analysis, jobs, storage, transient_image
from crm.test_phase6a1_foundation import fixture_bound


@override_settings(**fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
                   IMPORT_V2_DASHBOARD_ENABLED=True)
class IntegratedDashboardTests(TransactionTestCase):
    setUp = fixtures.ImportStartTests.setUp
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def start(self, state):
        return analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)

    def status(self, state):
        return analysis.status(job_id=state['id'], **self.ctx)['analysis']

    def test_immutable_source_counts_reference_blocks_deduplicated_groups_and_filtered_pagination(self):
        for _ in range(2):
            fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name='Shared name')
        state = self.create({'AKTØRER': [
            dict(actor_source_id='a', name='Good synthetic'),
            dict(actor_source_id='a', name='Good synthetic'),
            dict(actor_source_id='b', name='Shared name'),
            dict(actor_source_id='excluded', name='Excluded synthetic'),
        ], 'PERSONER': [dict(person_source_id='p', full_name='Synthetic person', contact_type='PHONE', contact_value='41234567')],
            'KOBLINGER': [dict(link_source_id='l', actor_source_id='excluded', person_source_id='p')],
            'STEDER': [dict(place_assignment_source_id='s', entity_type='actor', entity_source_id='a', original_place_value='Vikersund', country_code='NO')],
        })
        state = self.command(state, {'kind':'SET_EXCLUSIONS','keys':['actor:excluded']})
        first = self.start(state)
        self.assertEqual(first['status'], 'WAITING')
        self.assertEqual((first['source_rows'], first['candidates']), (7, 6))
        self.assertEqual(sum(first['candidate_groups'].values()), 0)
        self.assertEqual(jobs.list_jobs(**self.ctx)[0]['status'], 'ANALYSIS_RECORDED')
        for _ in range(10):
            if not analysis.run_one():
                break
        status = self.status(state)
        self.assertEqual(status['status'], 'COMPLETED')
        self.assertEqual(sum(status['candidate_groups'].values()), 6)
        self.assertEqual(status['candidate_groups']['SKIPPED'], 1)
        self.assertEqual(status['candidate_groups']['BLOCKED'], 1)
        self.assertEqual(status['stages']['REVIEW_PREP'], {'SUCCEEDED': 1})
        self.assertEqual(jobs.list_jobs(**self.ctx)[0]['status'], 'ANALYSIS_RECORDED')
        client = APIClient()
        client.force_authenticate(self.user)
        link = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{state["id"]}/analysis/results/?revision={state["revision"]}'
        rows = client.get(link).json()['results']
        self.assertEqual(Counter(row['review']['group'] for row in rows), Counter({key:val for key,val in status['candidate_groups'].items() if val}))
        self.assertEqual(client.get(link+'&group=SKIPPED').json()['results'][0]['outcome'], 'SOURCE_EXCLUDED')
        self.assertEqual(client.get(link+'&group=BLOCKED').json()['results'][0]['review']['problems'], ['DEPENDENCY_EXCLUDED'])
        self.assertIn('PHONE_COUNTRY_REQUIRED', next(r for r in rows if r['candidate_kind']=='person')['review']['problems'])
        self.assertEqual(len(next(r for r in rows if r['outcome']=='AMBIGUOUS')['data']['targets']), 2)
        self.assertEqual((Organization.objects.count(),Person.objects.count(),OrganizationImageRelease.objects.count()), (2,0,0))

    def test_unambiguous_synthetic_runs_have_constant_status_read_size_queries_and_server_pages(self):
        queries = []
        for count in (1,50,100,500):
            state = self.create({'AKTØRER': [dict(actor_source_id=str(i), name=f'Synthetic candidate {i}') for i in range(count)]})
            self.start(state)
            while analysis.run_one():
                pass
            with CaptureQueriesContext(connection) as observed:
                response = self.status(state)
            queries.append(len(observed))
            self.assertEqual(response['candidate_groups'], {'READY':count,'NEEDS_CHOICE':0,'BLOCKED':0,'SKIPPED':0})
            self.assertEqual(response['source_rows'], count)
            rows = analysis.result_page(job_id=state['id'],revision=state['revision'],group='READY',**self.ctx)
            self.assertEqual(len(rows['results']), min(count,50))
            self.assertEqual(rows['next_offset'], 50 if count>50 else None)
        self.assertEqual(len(set(queries)), 1)

    def test_frozen_o24_and_mixed_enrichment_levels_in_one_package(self):
        state = self.create({'AKTØRER': [dict(actor_source_id='a', name='Without enrichment'),
                                       dict(actor_source_id='b', name='Targeted', org_number='123456785'),
                                       dict(actor_source_id='c', name='Extended', org_number='987654325')],
                             'PERSONER': [dict(person_source_id='p', full_name='Synthetic person', contact_source_id='c',
                                               contact_type='PHONE', contact_value='41234567')],
                             'KOBLINGER': [dict(link_source_id='l', actor_source_id='b', person_source_id='p', contact_source_id='c')],
                             'STEDER': [dict(place_assignment_source_id='s', entity_type='person', entity_source_id='p',
                                            original_place_value='Stockholm', country_code='SE')]})
        for kind, key, value in (('enrichment','actor:b','TARGETED'),('enrichment','actor:c','EXTENDED'),('phone_country','person:p','NO')):
            state=self.command(state, {'kind':'SELECT','selection':{'scope':'MANUAL','keys':[key]}})
            state=self.command(state, {'kind':'RULE','field':kind,'mode':'REPLACE','value':value})
        self.start(state)
        calls = []

        def fixture(provider, *, slot, argument):
            calls.append((provider,slot,argument))
            return 'NOT_FOUND', {}

        for _ in range(16):
            if not analysis.run_one(provider_runner=fixture):
                break
        self.assertEqual(self.status(state)['status'],'COMPLETED')
        response=analysis.result_page(job_id=state['id'],revision=state['revision'],**self.ctx)['results']
        self.assertEqual([row['enrichment']['level'] for row in response[:3]],['NONE','TARGETED','EXTENDED'])
        self.assertEqual(Counter(arg for _,_,arg in calls),{'123456785':2,'987654325':2})
        self.assertNotIn('PHONE_COUNTRY_REQUIRED',response[3]['review']['problems'])
        self.assertEqual(response[5]['review']['place_outcome'],'FOREIGN_REVIEW')

    def test_near_limit_csv_keeps_physical_and_logical_counts_distinct(self):
        value='x'*7980
        csv=('name,c1,c2,c3,c4,c5\n'+'\n'.join(f'Synthetic {i},'+','.join([value]*5) for i in range(500))).encode()
        self.assertGreater(len(csv),18*1024*1024)
        state=self.create(content=csv,format='CSV',branch='CUSTOM')
        mapping={'CSV':{'entities':{'AKTØRER':{'name':'name'}},'ignored':['c1','c2','c3','c4','c5'],'deferred':[]}}
        state=self.command(state,{'kind':'MAPPING','mapping':mapping})
        self.start(state)
        while analysis.run_one():
            pass
        status=self.status(state)
        self.assertEqual((status['source_rows'],status['candidates'],status['candidate_groups']['READY']),(500,500,500))

    def test_stale_ready_evidence_moves_to_needs_choice_in_summary_and_filters(self):
        actor=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.domain,name='Original name',org_number='123456785')
        state=self.create({'AKTØRER':[dict(actor_source_id='a',name='Original name',org_number='123456785')]})
        self.start(state)
        while analysis.run_one():
            pass
        self.assertEqual(self.status(state)['candidate_groups']['READY'],1)
        actor.name='Updated name'
        actor.save(update_fields=['name'])
        groups=self.status(state)['candidate_groups']
        self.assertEqual((groups['READY'],groups['NEEDS_CHOICE']),(0,1))
        args=self.ctx|dict(job_id=state['id'],revision=state['revision'])
        self.assertEqual(analysis.result_page(**args,group='READY')['results'],[])
        moved=analysis.result_page(**args,group='NEEDS_CHOICE')['results'][0]
        self.assertEqual(moved['review']['group'],'NEEDS_CHOICE')
        self.assertIn('STALE_MATCH_CONTEXT',moved['review']['problems'])

    def test_completed_dashboard_and_replay_hide_results_when_source_or_revision_is_invalid(self):
        state, operation = self.create(), uuid4()
        args = self.ctx | {"job_id": state["id"]}
        start = args | {"expected_revision": state["revision"], "operation_id": operation}
        analysis.start(**start)
        while analysis.run_one():
            pass
        self.assertEqual(self.status(state)["candidate_groups"]["READY"], 1)
        source = ImportDraftState.objects.select_related("source").get(job_id=state["id"]).source
        path = storage.file_path(source.storage_key)
        original = path.read_bytes()
        path.write_bytes(b"synthetic corruption")
        self.assertEqual(jobs.list_jobs(**self.ctx)[0]["status"], "ANALYSIS_RECORDED")
        for value in (self.status(state), analysis.start(**start), analysis.status(**args, operation_id=operation)["analysis"]):
            self.assertEqual((value["status"], value["total"]), ("SOURCE_UNAVAILABLE", 0))
            self.assertNotIn("candidate_groups", value)
            self.assertNotIn("enrichment_outcomes", value)
        path.write_bytes(original)
        self.command(state, {"kind": "SETTINGS", "settings": self.choices | {"name": "New draft revision"}})
        receipt = analysis.status(**args, operation_id=operation)
        self.assertTrue(receipt["committed"])
        for value in (receipt["analysis"], self.status(state), analysis.start(**start)):
            self.assertEqual((value["status"], value["total"]), ("STALE", 0))
            self.assertNotIn("candidate_groups", value)
            self.assertNotIn("source_rows", value)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True)
    def test_image_source_conflict_is_consistent_before_and_after_review_preparation(self):
        # Exercise downstream synthetic transports under an isolated authorization.
        self.enterContext(patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Published actor",
                              org_number="123456785", is_published=True, website_url="https://official.example.org/")
        source = {"AKTØRER": [dict(actor_source_id="a", name="Published actor", org_number="123456785")]}
        with patch.object(transient_image, "root", return_value=Path(self.tmp.name)):
            for when, code in (("during_lookup", "SOURCE_CONFLICT"), ("after_completion", "STALE_SOURCE_CONTEXT")):
                with self.subTest(when=when):
                    Organization.objects.filter(pk=actor.pk).update(is_published=True)
                    state = self.create(source)
                    self.start(state)

                    def fixture_transport(provider, *, slot, argument):
                        self.assertEqual((provider, slot, argument["website"]), ("OFFICIAL", 8, "https://official.example.org/"))
                        if when == "during_lookup":
                            Organization.objects.filter(pk=actor.pk).update(is_published=False)
                        return "FOUND", [{"url": "https://official.example.org/image.webp",
                                          "provider": "OFFICIAL", "source_type": "open_graph"}]

                    while analysis.run_one(provider_runner=fixture_transport):
                        pass
                    if when == "after_completion":
                        self.assertEqual(self.status(state)["candidate_groups"]["READY"], 1)
                        Organization.objects.filter(pk=actor.pk).update(is_published=False)
                    self.assertEqual(self.status(state)["candidate_groups"],
                                     {"READY": 0, "NEEDS_CHOICE": 1, "BLOCKED": 0, "SKIPPED": 0})
                    args = self.ctx | {"job_id": state["id"], "revision": state["revision"]}
                    self.assertEqual(analysis.result_page(**args, group="READY")["results"], [])
                    row = analysis.result_page(**args, group="NEEDS_CHOICE")["results"][0]
                    self.assertEqual(row["review"]["group"], "NEEDS_CHOICE")
                    self.assertEqual(row["image"]["outcome"], "CONFLICT")
                    self.assertIn(code, row["review"]["problems"])
