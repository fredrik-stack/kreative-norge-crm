from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event
from urllib.parse import parse_qs, urlsplit
from unittest.mock import Mock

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
            result = site_search.search(**self.scope, public_name=self.name, transport=transport)
            self.assertEqual(result, {"status": "FOUND", "domains": [{"domain": "example.org", "name_in_title": True}]})
            self.assertEqual(review.detail(**self.scope)["site_search"]["status"], "USED")
            self.assertEqual(site_search.search(**self.scope, public_name=self.name, transport=None)["status"], "USED")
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
                        site_search.search(**self.scope, public_name=self.name, transport=transport)
            for scope, name in ((self.scope, "Private job"), (person, self.name), (none, self.name)):
                with self.assertRaises(review.ReviewError):
                    site_search.search(**scope, public_name=name, transport=transport)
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
                return site_search.search(**self.scope, public_name=self.name, transport=wait)
            finally:
                close_old_connections()

        with self.allowed(), ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(first)
            self.assertTrue(start.wait(4))
            try:
                self.assertEqual(site_search.search(**self.scope, public_name=self.name)["status"], "USED")
            finally:
                finish.set()
            self.assertEqual(pending.result()["status"], "FAILED")
            self.assertEqual(site_search.search(**self.scope, public_name=self.name)["status"], "USED")
            self.assertEqual(ImportSiteSearch.objects.count(), 1)
            for i in range(2, 21):
                ImportSiteSearch.objects.create(id=i, candidate=str(i), name_key=str(i), lease_until=analysis.clock())
            _, scope = self.ready()
            self.assertEqual(site_search.search(**scope, public_name=self.name)["status"], "EXHAUSTED")
