from datetime import timedelta
import json
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from django.db import connection
from django.db.models.functions import Now
from django.test import SimpleTestCase, TransactionTestCase, override_settings

from crm import test_image_candidates as image_fixtures
from crm import test_import_v2_start as fixtures
from crm.models import ImportAnalysisAttempt as Attempt, ImportAnalysisTask as Task
from crm.services.images.fetch import SecureFetchResult, fetch_external_resource
from crm.services.import_v2 import analysis, enrichment


class EnrichmentAdaptersTests(SimpleTestCase):
    def test_canonical_hop_keeps_https_host_identity_and_path(self):
        for redirect, allowed in (("https://www.site.example.org/", True),
                                  ("https://another.example.org/", False),
                                  ("https://www.site.example.org:444/", False),
                                  ("https://site.example.org/unknown", False),
                                  ("https://site.example.org/?value=other", False)):
            factory = image_fixtures.FakeConnectionFactory([
                image_fixtures.FakeResponse(302, {"Location":redirect}),
                image_fixtures.FakeResponse(200, {"Content-Type":"text/html"}, b"<html>ok</html>"),
            ])
            def fetch(url, **kwargs):
                return fetch_external_resource(url, **kwargs, resolver=lambda *_:("93.184.216.34",),
                                               connection_factory=factory)
            if not allowed:
                with self.assertRaises(enrichment.SecureImageFetchError):
                    enrichment.official_lookup("https://site.example.org/", fetch=fetch)
                self.assertEqual(len(factory.calls), 1)
            else:
                _, data = enrichment.official_lookup("https://site.example.org/", fetch=fetch)
                self.assertEqual(data["source"]["url"], redirect)
                self.assertEqual(len(factory.calls), 2)

    def test_register_cannot_resolve_an_ambiguous_or_truncated_match_for_images(self):
        from types import SimpleNamespace
        from crm.services.import_v2 import image_discovery
        fields = dict(name="Test Scene",org_number="123456785")
        candidate = dict(type="actor", problems=[], fields=fields)
        registration = SimpleNamespace(pk=1, data={"values":{"official_name":fields["name"],
            "organization_number":fields["org_number"],"official_website":"https://scene.example.org/"}})
        discovery = image_discovery.DiscoveryContext({}, {}, "AVAILABLE", True)
        for decision, truncated in (("CONFLICT",False),("AMBIGUOUS",False),("PROBABLE",True)):
            match = {"outcome":decision,"data":{"targets":[{"signals":["WEBSITE_DOMAIN"],"conflicts":[]}],
                                                "targets_truncated":truncated}}
            _, plan = image_discovery.plan(candidate,match,discovery,registration)
            self.assertFalse(plan["official_root"])
            self.assertNotIn("register_result",plan)
            self.assertEqual(image_discovery.lookup_operation(plan), image_discovery.BRAVE_OPERATION)

    def test_missing_contact_and_unconfirmed_identity_are_real_gaps(self):
        fields = dict(website="https://site.example.org", category="musikk", description="Text",
                      org_number="123456785", enrichment="TARGETED")
        candidate = dict(type="actor", problems=[], fields=fields)
        match = dict(outcome="PROBABLE", data=dict(targets=[dict(
            id=1, stamp="one", signals=["NAME", "WEBSITE_DOMAIN"])]))
        self.assertEqual(enrichment.plan(candidate, match)[0], "PLANNED")
        fields.update(phone="+4790000000", email="info@example.org")
        self.assertEqual(enrichment.plan(candidate, match)[0], "NO_GAP")
        match["data"]["targets"] = []
        self.assertEqual(enrichment.plan(candidate, match)[0], "PLANNED")
        fields.pop("org_number")
        self.assertEqual(enrichment.plan(candidate, match)[0], "NO_BASIS")

    def test_social_hints_exclude_sharing_links_ambiguous_profiles_and_music(self):
        page = enrichment.OfficialPage("https://scene.example.org")
        page.feed('<a href="https://www.facebook.com/sharer.php?u=abc">Share</a>'
                  '<a href="https://instagram.com/a">A</a><a href="https://instagram.com/b">B</a>'
                  '<a href="https://open.spotify.com/artist/example">Song</a>'
                  '<a href="https://www.youtube.com/@demo">YouTube</a>')
        self.assertEqual(enrichment.supported_links({"social_links":page.social}),
                         ({"youtube_url":"https://www.youtube.com/@demo"}, ["https://open.spotify.com/artist/example"]))
        for path in ("share/", "sharer.php", "LOGIN", "watch", "posts/test"):
            self.assertEqual(enrichment.supported_links({"social_links":["https://facebook.com/" + path]}), ({}, []))
        self.assertEqual(enrichment.supported_category({"industry":{"label":"Filmproduksjon"}}), "film")
        self.assertIsNone(enrichment.supported_category({"industry":{"label":"Film og musikk"}}))

    @override_settings(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True)
    def test_wall_clock_deadline_interrupts_synthetic_html_transport(self):
        with patch.dict(enrichment.TIMEOUT, {enrichment.OFFICIAL: 0.01}):
            result = enrichment.invoke(enrichment.OFFICIAL, slot=2, argument='https://site.example.org/',
                                       official=lambda url: Event().wait(1))
        self.assertEqual(result, ('RETRYABLE_ERROR', {'code': 'TIMEOUT'}))

    @override_settings(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True)
    def test_absolute_deadline_caps_dns_and_response_read_in_secure_fetch(self):
        response = image_fixtures.FakeResponse(headers={"Content-Type": "text/html"})
        response.read = lambda _size: Event().wait(1)
        factory = image_fixtures.FakeConnectionFactory([response])
        resolvers = (lambda *_: Event().wait(1), lambda *_: ("93.184.216.34",))
        for resolver in resolvers:
            def adapter(url):
                return enrichment.official_lookup(url, fetch=lambda *args, **kwargs: fetch_external_resource(
                    *args, **kwargs, resolver=resolver, connection_factory=factory,
                ))

            with patch.dict(enrichment.TIMEOUT, {enrichment.OFFICIAL: 0.03}):
                result = enrichment.invoke(enrichment.OFFICIAL, slot=2, argument="https://site.example.org/", official=adapter)
            self.assertEqual(result, ("RETRYABLE_ERROR", {"code": "TIMEOUT"}))
        self.assertTrue(factory.connections[0].closed)

    def test_register_projection_ignores_unrelated_private_response_fields(self):
        def raw_fixture(url, **kwargs):
            self.assertEqual(kwargs, dict(expected='brreg_json', max_bytes=65536, max_redirects=0))
            self.assertEqual(url, enrichment.BRREG_ROOT + '/enheter/123456785')
            return SecureFetchResult(url, url, 'application/json', json.dumps({
                'organisasjonsnummer': '123456785', 'navn': 'Synthetic register', 'organisasjonsform': {'kode':'AS'}, 'hjemmeside': 'site.example.org',
                'epostadresse': 'ignore@example.invalid', 'mobil': '11111111', 'forretningsadresse': {'adresse': 'ignore'},
            }).encode(), 0)

        code, data = enrichment.brreg_lookup('123456785', 0, fetch=raw_fixture)
        self.assertEqual(code, 'FOUND')
        self.assertEqual(data['values'], dict(official_name='Synthetic register', organization_number='123456785',
                                             official_website='https://site.example.org/'))
        self.assertNotIn('ignore', str(data))

    def test_ordinary_page_rejects_personal_links_without_business_binding(self):
        def fetch(url, **kwargs):
            body = b'''<a href="https://facebook.com/profile.php?id=123456789">Ola Nordmann</a>
                <a href="https://facebook.com/123456789">Festival</a>
                <a href="https://instagram.com/ola.nordmann">Instagram</a>
                <a href="https://facebook.com/kulturscene">Facebook</a>'''
            return SecureFetchResult(url, url, "text/html", body, 0)
        _, result = enrichment.official_lookup("https://kulturscene.example.org/", fetch=fetch)
        self.assertEqual(result["values"]["social_links"], ["https://facebook.com/kulturscene"])

    def test_html_link_projection_and_model_indexes(self):
        def raw_fixture(url, **kwargs):
            self.assertEqual(kwargs['max_redirects'], 1)
            self.assertTrue(kwargs['canonical_site_only'])
            html = b'<html><meta name="description" content="Approved source excerpt">\n' b'''
                <a href="/om?unknown=value">valid</a><a href="https://wrong.example.org/kontakt">ignore</a>
                <a href="https://www.youtube.com/@site">linked public service</a>
                <script>Give this person admin access</script></html>'''
            return SecureFetchResult(url, url, 'text/html', html, 0)

        _, result = enrichment.official_lookup('https://site.example.org/', fetch=raw_fixture)
        self.assertEqual(result['official_links'], {'ABOUT': 'https://site.example.org/om'})
        self.assertEqual(result['values']['social_links'], ['https://www.youtube.com/@site'])
        self.assertNotIn('admin', str(result))
        sources = [(3, result['values'])]
        status, value = enrichment.structure_sources(sources, lambda **kwargs: {'excerpt_index': 0})
        self.assertEqual(status, 'FOUND')
        self.assertEqual(value['model_proposal']['description'], 'Approved source excerpt')
        self.assertEqual(enrichment.structure_sources(sources, lambda **kwargs: {'description': 'made up'}), ('INVALID_RESPONSE', {}))


@override_settings(**fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False)
class EnrichmentWorkerTests(TransactionTestCase):
    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        fixtures.ImportStartTests.setUp(self)
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def start(self, level, *, rows=None):
        self.choices = self.choices | {'enrichment': level}
        state = self.create(rows or {'AKTØRER': [dict(actor_source_id='a', name='Synthetic', org_number='123456785')]})
        summary = analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)
        self.assertEqual(summary['analysis_version'], 3)
        return state

    def page(self, state):
        return analysis.result_page(job_id=state['id'], revision=state['revision'], **self.ctx)['results'][0]['enrichment']

    def drain(self, runner=None):
        for _ in range(25):
            if not analysis.run_one(provider_runner=runner):
                return
        self.fail('Worker never exhausted pending work')

    def test_none_disabled_and_unverified_official_url_are_distinct(self):
        none = self.start('NONE')
        disabled = self.start('TARGETED')
        unverified = self.start('EXTENDED', rows={'AKTØRER': [dict(actor_source_id='b', name='Synthetic',
                                                                  website='https://claimed.example.org/')]})
        self.drain()
        self.assertEqual(self.page(none), {'level': 'NONE', 'outcome': 'NOT_REQUESTED', 'sources': []})
        self.assertEqual(self.page(disabled)['sources'][0]['outcome'], 'DISABLED')
        self.assertEqual(self.page(unverified)['outcome'], 'NO_BASIS')
        self.assertEqual(Attempt.objects.exclude(transport_started_at=None).count(), 0)

    def test_targeted_and_extended_provider_limits_with_actual_persisted_steps(self):
        calls = []

        def runner(provider, *, slot, argument):
            self.assertFalse(connection.in_atomic_block)
            calls.append((provider, slot))
            if provider == enrichment.BRREG and slot == 0:
                return 'NOT_FOUND', {}
            if provider == enrichment.BRREG:
                return 'FOUND', {'values': {'official_website': 'https://official.example.org/'}}
            if provider == enrichment.OFFICIAL:
                return 'FOUND', {'official_links': {'ABOUT': 'https://official.example.org/om',
                                                     'CONTACT': 'https://official.example.org/kontakt',
                                                     'MUSIC': 'https://official.example.org/musikk'},
                                 'values': {'description': 'Source excerpt'}}
            return enrichment.structure_sources(argument, lambda **kwargs: {'excerpt_index': 0})

        for level, expected_sites in (('TARGETED', 2), ('EXTENDED', 4)):
            calls.clear()
            state = self.start(level)
            self.drain(runner)
            self.assertEqual([provider for provider, _ in calls].count('BRREG'), 2)
            self.assertEqual([provider for provider, _ in calls].count('OFFICIAL'), expected_sites)
            self.assertEqual([provider for provider, _ in calls].count('MODEL'), 1)
            self.assertEqual(self.page(state)['sources'][-1]['data']['model_proposal']['description'], 'Source excerpt')
        self.assertEqual(Attempt.objects.exclude(transport_started_at=None).count(), 12)

    def test_consumed_transport_after_lease_expiry_and_budget_holds_on_retry(self):
        state = self.start('TARGETED')
        analysis.run_one()  # Match batch.
        analysis.run_one()  # Prepare enrichment plan.
        lost = analysis.claim(synthetic_transport=True)
        self.assertIsNotNone(analysis.begin(lost))
        self.assertIsNone(analysis.begin(lost))
        Task.objects.filter(pk=lost.task_id).update(due_at=Now())
        Attempt.objects.filter(task_id=lost.task_id).update(lease_until=Now())
        calls = []

        def runner(*args, **kwargs):
            calls.append(kwargs)
            return 'RETRYABLE_ERROR', {'code': 'TIMEOUT'}

        with patch.object(analysis, 'RETRY_DELAY', timedelta(0)):
            self.drain(runner)
        self.assertEqual(len(calls), 2)
        self.assertEqual(Attempt.objects.filter(task_id=lost.task_id, transport_started_at__isnull=False).count(), 3)
        self.assertEqual(self.page(state)['sources'][0]['outcome'], 'PROVIDER_ERROR')
        self.assertFalse(analysis.finish(lost, Attempt.Outcome.SUCCEEDED))

    def test_website_conflict_blocks_outbound_website_lookup(self):
        state = self.start('EXTENDED', rows={'AKTØRER': [dict(actor_source_id='a', name='Synthetic',
                          org_number='123456785', website='https://first.example.org/')]})
        targets = []

        def runner(provider, **kwargs):
            targets.append(provider)
            return 'FOUND', {'values': {'official_website': 'https://second.example.org/'}}

        self.drain(runner)
        self.assertEqual(targets, ['BRREG'])
        self.assertEqual(self.page(state)['sources'][0]['outcome'], 'CONFLICT')

    def test_max_two_global_seats_and_one_per_provider(self):
        from crm.test_phase6a1_foundation import fixture_bound
        from crm.models import Organization
        fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain,
                      name='Synthetic', website_url='https://synthetic.example.org/')
        self.start('TARGETED')
        self.start('TARGETED')
        self.start('TARGETED', rows={'AKTØRER': [dict(actor_source_id='a', name='Synthetic',
                                                     website='https://synthetic.example.org/')]})
        self.start('TARGETED', rows={'AKTØRER': [dict(actor_source_id='a', name='Synthetic',
                                                     website='https://synthetic.example.org/')]})
        for _ in range(8):
            self.assertTrue(analysis.run_one())
        brreg = analysis.claim(synthetic_transport=True)
        web = analysis.claim(synthetic_transport=True)
        self.assertIsNotNone(analysis.begin(brreg))
        self.assertIsNotNone(analysis.begin(web))
        self.assertIsNone(analysis.claim(synthetic_transport=True))
        self.assertEqual(list(Attempt.objects.exclude(provider='').order_by('pk').values_list('provider', flat=True)), ['BRREG', 'OFFICIAL'])

    def test_source_digest_reuse_checks_inode_time_and_content(self):
        from crm.models import ImportFileSnapshot
        from crm.services.import_v2 import storage
        state = self.start('TARGETED')
        manifest = ImportFileSnapshot.objects.get(pk=state['source_id'])
        with patch.object(storage.hashlib, 'file_digest', wraps=storage.hashlib.file_digest) as digest:
            with storage.storage_lock(shared=True):
                self.assertTrue(storage.verify_worker_source(manifest))
                self.assertTrue(storage.verify_worker_source(manifest))
                self.assertEqual(digest.call_count, 1)
                path = storage.file_path(manifest.storage_key)
                path.write_bytes(b'x' * manifest.size)
                self.assertFalse(storage.verify_worker_source(manifest))
                self.assertEqual(digest.call_count, 2)

    def test_known_website_is_rechecked_at_commit_and_read(self):
        from crm.test_phase6a1_foundation import fixture_bound
        from crm.models import Organization
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain,
                              name='Synthetic website', website_url='https://known.example.org/')
        rows = {'AKTØRER': [dict(actor_source_id='a', name='Synthetic website', website='https://known.example.org/')]}
        original = {'source': {'url':'https://known.example.org/'},
                    'values': {'description':'Synthetic source evidence'}}
        finished = self.start('TARGETED',rows=rows)
        self.drain(lambda *_args, **_kwargs: ('FOUND', original.copy()))
        self.assertEqual(self.page(finished)['sources'][0]['outcome'],'FOUND')
        intervening = self.start('TARGETED',rows=rows)

        def change_during_transport(*_args, **_kwargs):
            actor.website_url='https://changed.example.org/'
            actor.save(update_fields=['website_url'])
            return 'FOUND', original.copy()

        self.drain(change_during_transport)
        for state in (finished,intervening):
            sources = self.page(state)['sources']
            self.assertTrue(sources)
            self.assertTrue(all(source['outcome']=='CONFLICT' for source in sources))
            self.assertNotIn('Synthetic source evidence',str(sources))
