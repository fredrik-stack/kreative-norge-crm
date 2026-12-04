from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from unittest.mock import patch

from django.db import DatabaseError, connection, close_old_connections
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixtures
from crm.models import (
    ImportAnalysisAttempt as Attempt, ImportAnalysisResult as Result, ImportAnalysisTask as Task,
    Organization, OrganizationPerson, OrganizationTenantAssignment,
    Person, PersonContact, PersonTenantAssignment, SharingDomain, Tenant,
)
from crm.services import place_relations, places, sharing_access
from crm.services.import_v2 import analysis, jobs, matching
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound


@override_settings(**fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True)
class ImportMatchingTests(TransactionTestCase):
    setUp = fixtures.ImportStartTests.setUp
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def actor(self, name, *, tenant=None, domain=None, **values):
        return fixture_bound(Organization, tenant=tenant or self.tenant, sharing_domain=domain or self.domain,
                             name=name, **values)

    def person(self, name, *, tenant=None, **values):
        tenant = tenant or self.tenant
        person = fixture_bound(Person, tenant=tenant, sharing_domain=tenant.sharing_domain, full_name=name, **values)
        fixture_assignment(PersonTenantAssignment, tenant=tenant, person=person)
        return person

    def start(self, state, operation=None):
        return analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=operation or uuid4(), **self.ctx)

    def page(self, state, **kwargs):
        return analysis.result_page(job_id=state['id'], revision=state['revision'], **(self.ctx | kwargs))

    def test_actor_number_domain_place_and_job_id_references(self):
        sibling = fixture_bound(Tenant, name='Sibling', slug='sibling', sharing_domain=self.domain)
        other = SharingDomain.objects.create(name='Separate', slug='separate')
        foreign = fixture_bound(Tenant, name='Foreign', slug='foreign', sharing_domain=other)
        actor = self.actor('Canonical actor', tenant=sibling, org_number='123456785', website_url='https://actor.example.org', is_published=True)
        self.actor('Canonical actor', tenant=foreign, domain=other, org_number='123456785', website_url='https://actor.example.org')
        assignment = fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        ctx = self.ctx | {'sharing_domain_id': self.domain.pk}
        with override_settings(PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, CANONICAL_WRITER_ENABLED=True):
            place = places.create(operation_id=str(uuid4()), manual={
                'name': 'Bodø', 'kind': 'MUNICIPALITY', 'country_code': 'NO', 'region': 'Nordland',
                'municipality': 'Bodø', 'locality': '', 'confirmed': True,
            }, **ctx)['place']['id']
            actor_ctx = ctx | {'entity_type': 'organization', 'entity_id': actor.pk, 'assignment_id': assignment.pk}
            place_relations.write(revision=place_relations.read(**actor_ctx)['revision'], operation_id=str(uuid4()),
                                  rows=[dict(key=str(uuid4()), id=None, place_id=place, role='BASE', is_primary=True,
                                             is_public=True, active=True, raw_text='Bodø', action='SET')],
                                  confirmed_public=True, **actor_ctx)
        state = self.create({
            'AKTØRER': [{'actor_source_id': 'a', 'org_number': '123 456 785', 'name': 'Canonical actor'},
                       {'actor_source_id': 'a', 'name': 'Canonical actor', 'website': 'https://www.actor.example.org'},
                       {'actor_source_id': 'b', 'name': 'Canonical actor'},
                       {'actor_source_id': 'c', 'org_number': '123456789', 'name': 'Different actor'}],
            'PERSONER': [{'person_source_id': 'p', 'full_name': 'Synthetic person', 'contact_source_id': 'c1',
                          'contact_type': 'EMAIL', 'contact_value': 'private@example.invalid'}],
            'KOBLINGER': [{'link_source_id': 'l', 'actor_source_id': 'a', 'person_source_id': 'p', 'contact_source_id': 'c1'}],
            'STEDER': [{'place_assignment_source_id': 's', 'entity_type': 'actor', 'entity_source_id': 'a',
                        'country_code': 'NO', 'region': 'Nordland', 'municipality': 'Bodø'}],
        })
        op = uuid4()
        self.assertEqual(self.start(state, op), self.start(state, op))
        with patch('urllib.request.urlopen', side_effect=AssertionError('External call forbidden')):
            self.assertTrue(analysis.run_one())
        self.assertFalse(analysis.run_one())
        report = self.page(state)
        first, second, third, person, link, location = report['results']
        self.assertEqual(first['outcome'], 'IDENTITY_CONTEXT')
        actor.refresh_from_db(fields=['canonical_write_stamp'])
        self.assertEqual(first['data']['targets'], [{'id': actor.pk, 'stamp': str(actor.canonical_write_stamp),
                            'signals': ['NAME', 'ORGANIZATION_NUMBER', 'PLACE_CONTEXT', 'WEBSITE_DOMAIN']}])
        self.assertEqual(first['data']['source_duplicates'], [{'ordinal': 1, 'signals': ['NAME']}])
        self.assertEqual(second['outcome'], 'PROBABLE')
        self.assertEqual(third['data']['problems'], ['INVALID_ORGANIZATION_NUMBER'])
        self.assertEqual([r['outcome'] for r in (person, link, location)], ['NO_MATCH', 'REFERENCE_ONLY', 'REFERENCE_ONLY'])
        self.assertNotIn('private@example.invalid', str(report))
        self.assertEqual(OrganizationTenantAssignment.objects.count(), 1)
        self.assertEqual(len(state['payload']['candidates'][0]['refs']), 2)
        actor.name = 'Updated synthetic profile'
        actor.save(update_fields=['name'])
        self.assertEqual(self.page(state)['results'][0]['outcome'], 'STALE_CONTEXT')
        self.assertEqual(self.page(state)['results'][0]['data']['targets'], [])

    def test_person_scope_contacts_country_ambiguity_and_conflicting_signals(self):
        sibling = fixture_bound(Tenant, name='Sibling', slug='sibling', sharing_domain=self.domain)
        first = self.person('Tove Test')
        second = self.person('Tove Test')
        hidden = self.person('Different private', tenant=sibling, note='Never disclose')
        unassigned = fixture_bound(Person, tenant=self.tenant, sharing_domain=self.domain, full_name='Unassigned')
        for person, tenant, kind, raw, key in (
            (first, self.tenant, 'EMAIL', 'SAMPLE@example.invalid', 'sample@example.invalid'),
            (second, self.tenant, 'EMAIL', 'shared@example.invalid', 'shared@example.invalid'),
            (first, self.tenant, 'EMAIL', 'shared@example.invalid', 'shared@example.invalid'),
            (second, self.tenant, 'PHONE', '41234567', '+4741234567'),
            (hidden, sibling, 'EMAIL', 'hidden@example.invalid', 'hidden@example.invalid'),
            (unassigned, self.tenant, 'EMAIL', 'unassigned@example.invalid', 'unassigned@example.invalid'),
            (first, self.tenant, 'EMAIL', 'legacy@example.invalid', None),
        ):
            PersonContact.objects.create(tenant=tenant, person=person, type=kind, value=raw, comparison_key=key,
                                         normalized_value=key if kind == 'PHONE' else None)
        rows = []
        for source, kind, value, country, name in (
            ('a', 'EMAIL', 'SAMPLE@EXAMPLE.INVALID', '', ' TOVE  Test '),
            ('b', 'EMAIL', 'shared@example.invalid', '', 'Tove Test'),
            ('c', 'PHONE', '41234567', '', 'No Known Name'),
            ('d', 'PHONE', '41234567', 'NO', 'No Known Name'),
            ('e', 'EMAIL', 'sample@example.invalid', '', 'Tove Test'),
            ('e', 'PHONE', '+4741234567', '', 'Tove Test'),
            ('f', 'EMAIL', 'hidden@example.invalid', '', 'No Known Name'),
            ('g', 'EMAIL', 'unassigned@example.invalid', '', 'No Known Name'),
            ('h', 'EMAIL', 'legacy@example.invalid', '', 'No Known Name'),
        ):
            rows.append(dict(person_source_id=source, full_name=name, contact_source_id=str(len(rows)),
                             contact_type=kind, contact_value=value, contact_country=country))
        state = self.create({'PERSONER': rows})
        self.start(state)
        self.assertTrue(analysis.run_one())
        report = self.page(state)
        self.assertEqual([row['outcome'] for row in report['results']],
                         ['PROBABLE', 'AMBIGUOUS', 'NO_MATCH', 'PROBABLE', 'CONFLICT', 'NO_MATCH', 'NO_MATCH', 'NO_MATCH'])
        self.assertNotIn('example.invalid', str(report))
        self.assertNotIn('Never disclose', str(report))
        self.assertNotIn('4741234567', str(report))

    def test_atomic_result_rollback_stale_source_and_capability_withdrawal(self):
        state = self.create()
        self.start(state)
        reservation = analysis.claim()
        work = analysis.begin(reservation)
        self.assertIsNotNone(work)
        self.assertFalse(connection.in_atomic_block)
        records = list(matching.evaluate(state['payload']['candidates'], tenant_id=self.tenant.pk, domain_id=self.domain.pk))
        with patch.object(Attempt, 'save', side_effect=DatabaseError('synthetic failure')):
            with self.assertRaisesMessage(jobs.DraftError, 'WRITE_OUTCOME_REQUIRES_READBACK'):
                analysis.finish(reservation, Attempt.Outcome.SUCCEEDED, records=records)
        self.assertEqual(Result.objects.count(), 0)
        self.assertEqual(Task.objects.get().status, 'LEASED')
        self.assertTrue(analysis.finish(reservation, Attempt.Outcome.SUCCEEDED, records=records))
        self.assertFalse(analysis.finish(reservation, Attempt.Outcome.SUCCEEDED, records=records))
        self.assertEqual(Result.objects.count(), 1)
        with patch.dict(sharing_access.CAPABILITY_ROLES, {sharing_access.Capability.SHARED_MATCH: frozenset()}):
            with self.assertRaisesMessage(jobs.DraftError, 'ACCESS_DENIED'):
                self.page(state)
        with patch.object(analysis, '_source_available', return_value=False):
            with self.assertRaisesMessage(jobs.DraftError, 'IMPORT_FILE_UNAVAILABLE'):
                self.page(state)
        self.command(state, {'kind': 'SETTINGS', 'settings': self.choices | {'name': 'Changed'}})
        with self.assertRaisesMessage(jobs.DraftError, 'STALE_REVISION'):
            self.page(state)

    def test_progress_and_start_replay_revalidate_current_access_and_completed_source(self):
        state, operation = self.create(), uuid4()
        initial = self.start(state, operation)
        args = self.ctx | {"job_id": state["id"]}
        with patch.object(analysis, "_source_available", side_effect=AssertionError("Active polling should not hash the file")):
            self.assertEqual(analysis.status(**args)["analysis"], initial)
        self.assertTrue(analysis.run_one())
        with patch.dict(sharing_access.CAPABILITY_ROLES, {sharing_access.Capability.SHARED_MATCH: frozenset()}):
            for read in (lambda: self.start(state, operation), lambda: analysis.status(**args),
                         lambda: analysis.status(**args, operation_id=operation)):
                with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
                    read()

        from crm.models import ImportDraftState
        from crm.services.import_v2 import storage
        source = ImportDraftState.objects.select_related("source").get(job_id=state["id"]).source
        source_path = storage.file_path(source.storage_key)
        original = source_path.read_bytes()
        source_path.write_bytes(b"synthetic corruption")
        for reply in (self.start(state, operation), analysis.status(**args)["analysis"]):
            self.assertEqual((reply["status"], reply["total"]), ("SOURCE_UNAVAILABLE", 0))
        source_path.write_bytes(original)
        self.command(state, {"kind": "SETTINGS", "settings": self.choices | {"name": "New revision"}})
        old = analysis.status(**args, operation_id=operation)
        self.assertTrue(old["committed"])
        self.assertEqual((old["analysis"]["status"], old["analysis"]["total"]), ("STALE", 0))

    def test_concurrent_start_replay_checks_current_source_marker(self):
        from crm.models import ImportFileSnapshot

        state, operation = self.create(), uuid4()
        scope = analysis._scope
        source_check = analysis._source_available
        parallel_started = marker_changed = False

        def start_parallel(source, **kwargs):
            nonlocal parallel_started, marker_changed
            if not parallel_started:
                parallel_started = True
                self.start(state, operation)
                marker_changed = True
            return source_check(source, **kwargs)

        def scope_with_marker(*args, **kwargs):
            current, draft, decision = scope(*args, **kwargs)
            if marker_changed and not kwargs.get("payload"):
                current.source.availability = ImportFileSnapshot.Availability.DELETED
            return current, draft, decision

        with patch.object(analysis, "_source_available", side_effect=start_parallel), patch.object(
            analysis, "_scope", side_effect=scope_with_marker,
        ):
            replay = self.start(state, operation)
        self.assertEqual((replay["status"], replay["total"]), ("SOURCE_UNAVAILABLE", 0))

    def test_batch_page_size_gate_and_no_per_candidate_queries(self):
        state = self.create({'AKTØRER': [dict(actor_source_id=str(i), name='Repeated') for i in range(100)]})
        self.start(state)
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            self.assertTrue(analysis.run_one())
        self.assertLess(len(queries), 85)
        self.assertEqual(Result.objects.count(), 100)
        client = APIClient()
        client.force_authenticate(self.user)
        route = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{state["id"]}/analysis/results/?revision={state["revision"]}'
        first = client.get(route)
        self.assertEqual(first.status_code, 200, first.data)
        self.assertIn('no-store', first['Cache-Control'])
        self.assertEqual(len(first.json()['results']), 50)
        second = client.get(route + '&offset=50').json()
        self.assertEqual(len(second['results']), 50)
        self.assertIsNone(second['next_offset'])
        with override_settings(IMPORT_V2_MATCHING_ENABLED=False):
            self.assertEqual(client.get(route).status_code, 404)

    def test_own_actor_relation_strengthens_person_but_phone_alone_never_does(self):
        actor = self.actor('Synthetic actor', org_number='123456785')
        fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        person = self.person('Synthetic Person')
        OrganizationPerson.objects.create(organization=actor, person=person, sharing_domain=self.domain, tenant=self.tenant)
        PersonContact.objects.create(person=person, tenant=self.tenant, type='EMAIL', value='case@example.invalid',
                                     comparison_key='case@example.invalid')
        state = self.create({'AKTØRER': [dict(actor_source_id='a', name='Synthetic actor', org_number='123456785')],
                             'PERSONER': [dict(person_source_id='p', full_name='Synthetic Person', contact_type='EMAIL',
                                               contact_value='CASE@example.invalid')],
                             'KOBLINGER': [dict(link_source_id='e', actor_source_id='a', person_source_id='p')]})
        self.start(state)
        analysis.run_one()
        matched = self.page(state)['results'][1]
        self.assertEqual(matched['outcome'], 'IDENTITY_CONTEXT')
        self.assertEqual(matched['data']['targets'][0]['signals'], ['ACTOR_RELATION', 'EMAIL', 'NAME'])
        PersonContact.objects.filter(person=person).delete()
        self.assertEqual(self.page(state)['results'][1]['outcome'], 'STALE_CONTEXT')

    def test_same_actor_name_does_not_mask_conflicting_confirmed_numbers(self):
        self.actor('Same actor name', org_number='123456785')
        different_number = '987654325'
        self.assertEqual(matching.organization_number(different_number), different_number)
        state = self.create({'AKTØRER': [dict(actor_source_id='a', name='Same actor name', org_number=different_number)]})
        self.start(state)
        analysis.run_one()
        result = self.page(state)['results'][0]
        self.assertEqual(result['outcome'], 'CONFLICT')
        self.assertEqual(result['data']['targets'][0]['conflicts'], ['ORGANIZATION_NUMBER_MISMATCH'])

    def test_contact_read_cannot_renew_an_older_name_signal(self):
        person = self.person('Synthetic Person')
        PersonContact.objects.create(person=person, tenant=self.tenant, type='EMAIL', value='person@example.invalid',
                                     comparison_key='person@example.invalid')
        state = self.create({'PERSONER': [dict(person_source_id='p', full_name='Synthetic Person',
                                               contact_type='EMAIL', contact_value='person@example.invalid')]})
        self.start(state)
        stored_contacts = matching._stored_contacts

        def edit_then_read(*args, **kwargs):
            def edit():
                close_old_connections()
                try:
                    person.full_name = 'Fresh canonical name'
                    person.save(update_fields=['full_name'])
                finally:
                    close_old_connections()

            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(edit).result(timeout=10)
            return stored_contacts(*args, **kwargs)

        with patch.object(matching, '_stored_contacts', side_effect=edit_then_read):
            analysis.run_one()
        self.assertEqual(Task.objects.get().status, 'WAITING')
        self.assertEqual(list(Result.objects.all()), [])

    def test_matching_context_is_independent_of_result_page(self):
        person = self.person('Synthetic Person')
        PersonContact.objects.create(person=person, tenant=self.tenant, type='EMAIL', value='page@example.invalid',
                                     comparison_key='page@example.invalid')
        rows = [dict(person_source_id=str(i), full_name='Synthetic Person') for i in range(50)]
        rows.append(dict(person_source_id='50', full_name='Synthetic Person', contact_type='EMAIL',
                         contact_value='page@example.invalid'))
        state = self.create({'PERSONER': rows})
        self.start(state)
        analysis.run_one()
        self.assertFalse(any(row['outcome'] == 'STALE_CONTEXT' for row in self.page(state)['results']))
        self.assertEqual(self.page(state, offset=50)['results'][0]['data']['targets'][0]['signals'], ['EMAIL', 'NAME'])
