"""Shared staging limit with isolated PostgreSQL and fake transports only."""
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from django.db import IntegrityError, close_old_connections, transaction
from django.test import TransactionTestCase, override_settings

from crm import test_import_site_search as fixtures, test_import_v2_start
from crm.models import BraveTrialReservation as Debit, ImportSiteSearch
from crm.services import brave_budget
from crm.services.images import brave
from crm.services.import_v2 import analysis, review, site_search


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, IMPORT_V2_SITE_SEARCH_ENABLED=True,
    PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", BRAVE_IMAGE_SEARCH_API_KEY="test-token",
    IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False, BRAVE_SHARED_BUDGET_ENABLED=True,
)
class BraveTrialTests(TransactionTestCase):
    create = fixtures.SiteSearchTests.create
    ready = fixtures.SiteSearchTests.ready
    setUp = fixtures.SiteSearchTests.setUp
    allowed = fixtures.SiteSearchTests.allowed

    def web(self, purpose, transport, scope=None):
        return site_search.search(**(scope or self.scope), expected_revision=0, public_name=self.name, purpose=purpose,
                                  transport=transport)

    def image(self, transport):
        return brave.search_brave_images("Synthetic scene", actor=self.user, transport=transport)

    def test_targeted_social_request_cannot_bypass_known_website(self):
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        from crm.models import Organization, OrganizationTenantAssignment
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.tenant.sharing_domain,
                              name="Known venue", is_published=True, website_url="https://venue.example.org/")
        fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        _, known = self.ready({"AKTØRER": [dict(actor_source_id="a", name=actor.name, website=actor.website_url)]})
        transport = Mock()
        with self.allowed():
            self.assertIn("SOCIAL", review.detail(**self.scope)["site_search"]["purposes"])
            self.assertIsNone(review.detail(**known).get("site_search"))
            with self.assertRaises(review.ReviewError):
                site_search.search(**known, expected_revision=0, public_name=actor.name, purpose="SOCIAL",
                                   transport=transport)
        transport.assert_not_called()
        self.assertFalse(Debit.objects.exists())

    def test_three_server_built_queries_no_paths_or_hits_persisted(self):
        sent = []

        def send(path, headers, timeout):
            self.assertIn("BRAVE", analysis._reserved_providers(analysis.clock()))
            self.assertFalse(transaction.get_connection().in_atomic_block)
            sent.append(parse_qs(urlsplit(path).query)["q"][0])
            data = {"web": {"results": [
                {"url": "https://www.venue.example.org/news", "title": self.name},
                {"url": "https://www.instagram.com/synthetic?source=redacted#hash", "title": self.name},
                {"url": "https://www.instagram.com/reel/1", "title": self.name},
                {"url": "https://www.instagram.com/../hidden", "title": self.name},
                {"url": "https://user:password@facebook.com/private", "title": self.name},
            ]}}
            return 200, "application/json", json.dumps(data).encode()

        with self.allowed():
            option = review.detail(**self.scope)["site_search"]
            self.assertEqual(option["remaining"], 5000)
            self.assertEqual(option["purposes"], {"SOCIAL": "AVAILABLE", "REFINED": "AVAILABLE"})
            for purpose in brave_budget.PURPOSES:
                result = self.web(purpose, send)
                self.assertEqual(result["status"], "FOUND")
                expected = ({"domain": "instagram.com", "url": "https://instagram.com/synthetic"}
                            if purpose == "SOCIAL" else {"domain": "venue.example.org"})
                self.assertEqual(result["domains"], [dict(expected, name_in_title=True)])
                self.assertEqual(self.web(purpose, send)["status"], "USED")
            self.assertEqual(len(set(sent)), 3)
            self.assertEqual(brave_budget.remaining(), 4997)
            self.assertEqual(Debit.objects.filter(outcome="FOUND", offered=1, elapsed_ms__isnull=False).count(), 3)
            for raw in (self.name, "synthetic", "venue.example.org", "instagram", "test-token"):
                self.assertNotIn(raw, str(list(Debit.objects.values())))
            self.assertFalse(ImportSiteSearch.objects.exists())
            self.assertNotIn("BRAVE", analysis._reserved_providers(analysis.clock()))

    def test_rollback_of_editor_does_not_refund_timeout_or_success(self):
        response = Mock(side_effect=[TimeoutError(), (200, "application/json", b'{"results":[]}')])
        with self.allowed(), patch.object(brave_budget, "LIMIT", 2):
            with transaction.atomic():
                with self.assertRaises(brave.BraveImageSearchError):
                    self.image(response)
                self.assertEqual(self.image(response), ())
                transaction.set_rollback(True)
            self.assertEqual(self.web("OFFICIAL", response)["status"], "EXHAUSTED")
            with self.assertRaises(brave.BraveImageSearchError):
                self.image(response)
            self.assertEqual(brave_budget.remaining(), 0)
            self.assertEqual(response.call_count, 2)
            self.assertEqual(list(Debit.objects.order_by("id").values_list("outcome", flat=True)), ["FAILED", "EMPTY"])
            self.assertFalse(Debit.objects.exclude(candidate=None, query_key=None, name_key=None, number_key=None).exists())
            with self.settings(BRAVE_SHARED_BUDGET_ENABLED=False):
                with self.assertRaises(brave.BraveImageSearchError):
                    self.image(response)
                with self.assertRaises(review.ReviewError):
                    self.web("OFFICIAL", response)
            self.assertEqual(response.call_count, 2)

    def test_web_and_image_compete_for_last_debit(self):
        start = Barrier(2)
        send = Mock(return_value=(200, "application/json", b'{"results":[],"web":{"results":[]}}'))

        def attempt(image):
            try:
                start.wait(5)
                if image:
                    try:
                        self.image(send)
                    except brave.BraveImageSearchError as error:
                        self.assertEqual(error.code, "provider_rate_limited")
                else:
                    self.assertIn(self.web("OFFICIAL", send)["status"], ("BUSY", "EMPTY", "EXHAUSTED"))
            finally:
                close_old_connections()

        with self.allowed(), patch.object(brave_budget, "LIMIT", 1), ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(attempt, (False, True)))
        self.assertEqual(send.call_count, 1)
        self.assertEqual(Debit.objects.count(), 1)
        with self.assertRaises(IntegrityError):
            Debit.objects.create(id=5001, purpose="IMAGE", lease_until=analysis.clock())

    def test_old_trial_history_and_lost_outcome_do_not_allow_replays(self):
        failed = Mock(side_effect=TimeoutError())
        with self.allowed():
            with self.settings(BRAVE_SHARED_BUDGET_ENABLED=False):
                self.assertEqual(self.web("OFFICIAL", failed)["status"], "FAILED")
                with self.assertRaises(review.ReviewError):
                    self.web("REFINED", failed)
            old = list(ImportSiteSearch.objects.values())
            self.assertEqual(self.web("OFFICIAL", failed)["status"], "USED")
            with patch.object(brave_budget, "finish_web"):
                self.assertEqual(self.web("SOCIAL", failed)["status"], "FAILED")
            self.assertEqual(self.web("SOCIAL", failed)["status"], "USED")
            self.assertEqual(self.web("REFINED", failed)["status"], "BUSY")
            Debit.objects.update(lease_until=analysis.clock())
            self.assertEqual(self.web("SOCIAL", failed)["status"], "USED")
            self.assertEqual(self.web("REFINED", failed)["status"], "FAILED")
            self.assertEqual(failed.call_count, 3)
            self.assertEqual(list(ImportSiteSearch.objects.values()), old)
            self.assertEqual(brave_budget.remaining(), 4998)

    def test_no_owner_invalid_target_and_private_overlap_cannot_debit_or_dispatch(self):
        blocked = Mock()
        with self.allowed():
            for purpose in ("IMAGE", "PRIVATE TEXT", [], None):
                with self.assertRaises(review.ReviewError):
                    self.web(purpose, blocked)
            with self.settings(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk+5):
                with self.assertRaises(brave.BraveImageSearchError):
                    self.image(blocked)
            with self.settings(PUBLIC_SITE_ORIGIN="https://example.org"):
                with self.assertRaises(brave.BraveImageSearchError):
                    self.image(blocked)
            with self.assertRaises(brave.BraveImageSearchError):
                brave.search_brave_images("", actor=self.user, transport=blocked)
            _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": self.name}],
                                   "PERSONER": [{"person_source_id": "p", "full_name": self.name}]})
            for purpose in brave_budget.PURPOSES:
                with self.assertRaises(review.ReviewError):
                    self.web(purpose, blocked, scope=scope)
            self.assertFalse(Debit.objects.exists())
            blocked.assert_not_called()
