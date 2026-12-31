from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event
from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock
from uuid import uuid4

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, override_settings

from crm import test_import_review as fixtures
from crm.models import ImportSiteSearch
from crm.services.import_v2 import analysis, review, site_search


@override_settings(
    **fixtures.fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
    IMPORT_V2_SITE_SEARCH_ENABLED=True, PUBLIC_SITE_ORIGIN="https://staging.northernsound.no",
    BRAVE_IMAGE_SEARCH_API_KEY="test-token", IMPORT_V2_IMAGE_NETWORK_ENABLED=False,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class SiteSearchTests(TransactionTestCase):
    create = fixtures.ImportReviewTests.create
    ready = fixtures.ImportReviewTests.ready

    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        fixtures.ImportReviewTests.setUp(self)
        self.choices["enrichment"] = "TARGETED"
        self.name = "Synthetic actor"
        self.scope = self.ready()[1]

    def allowed(self):
        return self.settings(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True, BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk)

    def test_scoped_transient_result_and_no_replay(self):
        def transport(path, headers, timeout):
            self.assertFalse(connection.in_atomic_block)
            self.assertEqual(parse_qs(urlsplit(path).query)["q"], [self.name])
            self.assertNotIn("import", path.lower())
            self.assertEqual(timeout, 10)
            self.assertIn("BRAVE", analysis._reserved_providers(analysis.clock()))
            return 200, "application/json", json.dumps({"web": {"results": [
                {"url": "https://www.example.org/about?ref=ignore", "title": "Synthetic actor"},
                {"url": "https://example.org/path"},
                {"url": "https://instagram.com/example"},
                {"url": "https://127.0.0.1/"},
                {"url": "https://unsafe.example.org/?key=private"},
            ]}}).encode()

        with self.allowed():
            self.assertEqual(review.detail(**self.scope)["site_search"]["status"], "AVAILABLE")
            result = site_search.search(**self.scope, expected_revision=0, public_name=self.name, transport=transport)
            self.assertEqual(result, {"status": "FOUND", "domains": [{"domain": "example.org", "name_in_title": True}]})
            self.assertEqual(review.detail(**self.scope)["site_search"]["status"], "USED")
            self.assertEqual(site_search.search(**self.scope, expected_revision=0, public_name=self.name, transport=None)["status"], "USED")
            self.assertFalse(review.detail(**self.scope)["sources"])
        seat = str(ImportSiteSearch.objects.values().get())
        self.assertNotIn("example", seat)
        self.assertNotIn(self.name, seat)

    def test_permission_level_scope_and_explicit_name(self):
        self.choices["enrichment"] = "NONE"
        none = self.ready()[1]
        self.choices["enrichment"] = "EXTENDED"
        person = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": self.name}]})[1]
        transport = Mock()
        with self.allowed():
            for settings in (dict(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk+1), dict(PUBLIC_SITE_ORIGIN="https://example.org"),
                             dict(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False), dict(IMPORT_V2_SITE_SEARCH_ENABLED=False)):
                with self.settings(**settings):
                    with self.assertRaises(review.ReviewError):
                        site_search.search(**self.scope, expected_revision=0, public_name=self.name, transport=transport)
            for scope, name in ((self.scope, "Private job"), (person, self.name), (none, self.name)):
                with self.assertRaises(review.ReviewError):
                    site_search.search(**scope, expected_revision=0, public_name=name, transport=transport)
        self.assertFalse(ImportSiteSearch.objects.exists())
        transport.assert_not_called()

    def test_concurrent_tabs_lost_response_and_limit(self):
        start, finish = Event(), Event()

        def wait(*args):
            start.set()
            finish.wait(4)
            raise TimeoutError()

        def first():
            try:
                return site_search.search(**self.scope, expected_revision=0, public_name=self.name, transport=wait)
            finally:
                close_old_connections()

        with self.allowed(), ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(first)
            self.assertTrue(start.wait(4))
            try:
                self.assertEqual(site_search.search(**self.scope, expected_revision=0, public_name=self.name)["status"], "USED")
            finally:
                finish.set()
            self.assertEqual(pending.result()["status"], "FAILED")
            self.assertEqual(site_search.search(**self.scope, expected_revision=0, public_name=self.name)["status"], "USED")
            self.assertEqual(ImportSiteSearch.objects.count(), 1)
            for i in range(2, 21):
                ImportSiteSearch.objects.create(id=i, candidate=str(i), name_key=str(i), lease_until=analysis.clock())
            _, scope = self.ready()
            self.assertEqual(site_search.search(**scope, expected_revision=0, public_name=self.name)["status"], "EXHAUSTED")

    def test_changed_or_excluded_in_other_tab(self):
        with self.allowed():
            for command in ({"type":"FIELD", "field":"name", "mode":"VALUE", "value":"Rettet navn"},
                            {"type":"SKIP", "reason":"Utelatt"},
                            {"type":"FIELD", "field":"description", "mode":"VALUE", "value":"Endring"}):
                _, scope = self.ready()
                review.save(**scope, command=command, expected_revision=0, operation_id=uuid4())
                with self.assertRaises(review.ReviewError):
                    site_search.search(**scope, public_name=self.name, expected_revision=0)
                if command.get("field") != "description":
                    self.assertIsNone(review.detail(**scope)["site_search"])
        self.assertFalse(ImportSiteSearch.objects.exists())

    def test_private_source_values_and_formatted_numbers_do_not_leave(self):
        transport = Mock()
        with self.allowed():
            for name in ("Nordli Kultur", "Scenen 1234/5678", "Scenen (123) 45 678", "Scene – Synthetic import"):
                _, scope = self.ready({"AKTØRER":[{"actor_source_id":"a","name":name}],
                                       "PERSONER":[{"person_source_id":"p","full_name":"Nordli Kultur"}]})
                with self.assertRaises(review.ReviewError):
                    site_search.search(**scope, public_name=name, expected_revision=0, transport=transport)
        transport.assert_not_called()
        self.assertFalse(ImportSiteSearch.objects.exists())

    def test_existing_actor_requires_public_exact_name_and_no_known_site(self):
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        from crm.models import Organization, OrganizationTenantAssignment
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.tenant.sharing_domain,
                              name=self.name, is_published=True, org_number="123456785")
        fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        _, scope = self.ready({"AKTØRER":[{"actor_source_id":"a", "name":self.name},
            {"actor_source_id":"b", "name":"Another name", "org_number":"123456785"}]})
        transport = Mock(return_value=(200,"application/json",b'{"web":{"results":[]}}'))
        with self.allowed():
            for ordinal in (0,1):
                candidate = dict(scope,ordinal=ordinal)
                target = review.detail(**candidate)["matches"][0]
                review.save(**candidate, command={"type":"IDENTITY","mode":"EXISTING","target_id":target["id"],
                    "target_stamp":target["stamp"]}, expected_revision=0, operation_id=uuid4())
                if ordinal:
                    with self.assertRaises(review.ReviewError):
                        site_search.search(**candidate, public_name="Another name", expected_revision=1, transport=transport)
                else:
                    from unittest.mock import patch
                    with patch("crm.services.organization_archive.unavailable_ids") as archive:
                        archive.return_value.filter.return_value.exists.return_value = True
                        with self.assertRaises(review.ReviewError):
                            site_search.search(**candidate, public_name=self.name, expected_revision=1, transport=transport)
                    site_search.search(**candidate, public_name=self.name, expected_revision=1, transport=transport)
            transport.assert_called_once()
        known = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.tenant.sharing_domain,
                              name="Known site", is_published=True, website_url="https://known.example/")
        fixture_assignment(OrganizationTenantAssignment, organization=known, tenant=self.tenant)
        _, scope = self.ready({"AKTØRER":[{"actor_source_id":"c","name":"Known site"}]})
        with self.allowed():
            self.assertIsNone(review.detail(**scope)["site_search"])
