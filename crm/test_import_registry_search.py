"""Only local, synthetic registry and search responses."""
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_review as fixtures, test_import_retention as cleanup
from crm.models import ImportRegistrySearch, ImportSiteSearch, ImportReviewRevision, Organization
from crm.services import editor_brreg
from crm.services.images.fetch import SecureFetchResult, SecureImageFetchError
from crm.services.import_v2 import analysis, enrichment, jobs, registry_search, retention, review, site_search

UNIT = {
    "organisasjonsnummer": "123456785", "navn": "Syntetisk arrangør AS", "organisasjonsform":{"kode":"AS"},
    "hjemmeside": "www.example.org/festival?ref=ignore",
    "forretningsadresse": {"kommune": "ALTA", "adresse": ["Privat gate"]},
    "epostadresse": "ignore@example.org",
}


def answer(url, value):
    return SecureFetchResult(url, url, "application/json", json.dumps(value).encode(), 0)


@override_settings(
    **fixtures.fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
    IMPORT_V2_SITE_SEARCH_ENABLED=True, PUBLIC_SITE_ORIGIN="https://staging.northernsound.no",
    BRAVE_IMAGE_SEARCH_API_KEY="fixture-only", IMPORT_V2_IMAGE_NETWORK_ENABLED=False,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class RegistrySearchTests(TransactionTestCase):
    create = fixtures.ImportReviewTests.create
    ready = fixtures.ImportReviewTests.ready
    command = fixtures.ImportReviewTests.command

    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        fixtures.ImportReviewTests.setUp(self)
        self.choices["enrichment"] = "TARGETED"
        self.name = "Synthetic actor"
        self.scope = self.ready()[1]
        fetch = patch.object(editor_brreg, "fetch_external_resource")
        self.fetch = fetch.start()
        self.addCleanup(fetch.stop)
        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def allowed(self):
        return self.settings(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True, BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk)

    def search(self, scope=None, *, revision=0, name=None):
        return registry_search.search(**(scope or self.scope), expected_revision=revision,
                                      public_name=self.name if name is None else name)

    def test_two_lookups_no_network_lock_and_no_storage_or_implicit_identity(self):
        def transport(url, **kwargs):
            self.assertFalse(connection.in_atomic_block)
            self.assertEqual(parse_qs(urlsplit(url).query), {"navn": [self.name], "size": ["5"]})
            self.assertEqual(kwargs, {"expected":"brreg_json", "max_bytes":262144, "max_redirects":0})
            self.assertIn("BRREG", analysis._reserved_providers(analysis.clock()))
            if "/underenheter?" in url:
                return answer(url, {"_embedded":{"underenheter":[dict(UNIT, organisasjonsnummer="974760673",
                              organisasjonsform={"kode":"BEDR"}, beliggenhetsadresse={"kommune":"TROMSØ"}), dict(UNIT, nedleggelsesdato="2012-01-01")]}})
            return answer(url, {"_embedded":{"enheter":[UNIT]}})

        self.fetch.side_effect = transport
        route = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{self.scope['job_id']}/review/0/registry-search/"
        body = dict(public_name=self.name, revision=self.scope["revision"], expected_revision=0)
        with self.allowed():
            option = review.detail(**self.scope)["brreg_search"]
            self.assertEqual(option, {"status":"AVAILABLE", "name":self.name, "confirmed":False})
            self.assertEqual(self.api.post(route, body | {"website":"ignore"}, format="json").status_code, 400)
            self.assertEqual(self.api.post(route, body | {"public_name":"Other"}, format="json").status_code, 403)
            self.fetch.assert_not_called()
            response = self.api.post(route, body, format="json")
            self.assertEqual(response.status_code, 200, response.data)
            self.assertIn("no-store", response["Cache-Control"])
            first, second = response.data["hits"]
            self.assertEqual(first, dict(name=UNIT["navn"], org_number=UNIT["organisasjonsnummer"],
                                         unit_type="enhet", municipalities="ALTA", website_url="https://www.example.org/festival"))
            self.assertEqual((second["unit_type"], second["legal_form"]), ("underenhet", "BEDR"))
            self.assertNotIn("municipalities", second)
            self.assertNotIn("website_url", second)
            self.assertEqual(self.search(), {"status":"USED","hits":[]})
            self.assertEqual(self.fetch.call_count, 2)
            detail = review.detail(**self.scope)
            self.assertTrue(detail["site_search"]["confirmed"])
            self.assertEqual(detail["brreg_search"]["status"], "USED")
            self.assertEqual(detail["sources"], [])
            self.assertFalse(ImportReviewRevision.objects.exists())
            self.assertFalse(Organization.objects.exists())
            self.assertFalse(ImportSiteSearch.objects.exists())
            for text in (self.name, first["name"], first["org_number"], "example.org"):
                self.assertNotIn(text, str(ImportRegistrySearch.objects.values().get()))
            detail = review.save(**self.scope, command=dict(type="FIELD", field="org_number", mode="VALUE",
                                 value=first["org_number"]), expected_revision=0, operation_id=uuid4())
            self.assertEqual(detail["candidate"]["fields"]["name"], self.name)
            self.assertNotIn("identity", detail["review"]["decisions"])
            self.assertIsNone(detail["brreg_search"])
            self.assertNotEqual(detail["review"]["status"], "APPROVED")

    def test_gates_private_names_supplied_number_and_no_owner(self):
        self.choices["enrichment"] = "NONE"
        none = self.ready()[1]
        self.choices["enrichment"] = "EXTENDED"
        person = self.ready({"PERSONER":[dict(person_source_id="a", full_name=self.name)]})[1]
        invalid = self.ready({"AKTØRER":[dict(actor_source_id="a", name=self.name, org_number="000")]})[1]
        number = self.ready({"AKTØRER":[dict(actor_source_id="a", name=self.name, org_number="123456785")]})[1]
        private = self.ready({"AKTØRER":[dict(actor_source_id="a", name=self.name)],
                              "PERSONER":[dict(person_source_id="p", full_name=self.name)]})[1]
        with self.allowed():
            for scope in (none, person, invalid, number, private):
                self.assertIsNone(review.detail(**scope)["brreg_search"])
                with self.assertRaises(review.ReviewError):
                    self.search(scope)
            for options in ({"PUBLIC_SITE_ORIGIN":"https://example.org"}, {"BRAVE_IMAGE_SEARCH_USER_ID":self.user.pk+1},
                            {"IMPORT_V2_SITE_SEARCH_ENABLED":False}, {"IMPORT_V2_ENRICHMENT_FETCH_ENABLED":False}):
                with self.settings(**options), self.assertRaises(review.ReviewError):
                    self.search()
            with patch.object(site_search, "frozen_actor_basis", return_value=False):
                for service in (registry_search, site_search):
                    with self.assertRaises(review.ReviewError):
                        service.search(**self.scope, expected_revision=0, public_name=self.name)
            with patch.object(analysis, "_provider_seat", return_value=False):
                self.assertEqual(self.search()["status"], "BUSY")
        self.fetch.assert_not_called()
        self.assertFalse(ImportRegistrySearch.objects.exists())

    def test_inflight_change_stops_second_lookup(self):
        def write(url, **kwargs):
            review.save(**self.scope, expected_revision=0, operation_id=uuid4(),
                        command=dict(type="FIELD",field="name",mode="VALUE",value="Nytt navn"))
            return answer(url, {"page":{"totalElements":0}})
        self.fetch.side_effect = write
        with self.allowed(), self.assertRaises(review.ReviewError):
            self.search()
        self.assertEqual(self.fetch.call_count, 1)
        self.assertEqual(ImportRegistrySearch.objects.get().outcome, "FAILED")

    def test_custom_actor_name_column_must_be_unambiguous_for_both_lookups(self):
        for column, allowed in (("Navn", False), ("Aktørnavn", True)):
            with self.subTest(column=column):
                state = self.create(format="CSV", branch="CUSTOM",
                                    content=f"{column};Notat\n{self.name};ignored".encode())
                mapping = {"CSV": {"profile_type": "actor", "entities": {"AKTØRER": {"name": column}},
                                   "ignored": ["Notat"]}}
                state = self.command(state, {"kind": "MAPPING", "mapping": mapping})
                scope = dict(job_id=state["id"], **self.ctx)
                analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4())
                while analysis.run_one():
                    pass
                scope.update(revision=state["revision"], ordinal=0)
                with self.allowed():
                    detail = review.detail(**scope)
                    self.assertEqual(bool(detail["brreg_search"]), allowed)
                    self.assertEqual(bool(detail["site_search"]), allowed)
                    if not allowed:
                        with self.assertRaises(review.ReviewError):
                            self.search(scope)
                        with self.assertRaises(review.ReviewError):
                            site_search.search(**scope, public_name=self.name, expected_revision=0,
                                               transport=lambda *_: self.fail("Unexpected web search"))
        self.fetch.assert_not_called()

    def test_recheck_after_last_lookup_denies_revoked_user(self):
        def revoke(url, **kwargs):
            if "/underenheter?" in url:
                self.user.is_active = False
                self.user.save(update_fields=["is_active"])
            return answer(url, {"page":{"totalElements":0}})
        self.fetch.side_effect = revoke
        with self.allowed(), self.assertRaises(jobs.DraftError):
            self.search()
        self.assertEqual(self.fetch.call_count, 2)

    def test_timeout_concurrent_tabs_and_retention(self):
        started, done = Event(), Event()
        def transport(*args, **kwargs):
            started.set()
            done.wait(6)
            raise TimeoutError()
        self.fetch.side_effect = transport
        def first():
            try:
                return self.search()
            finally:
                close_old_connections()
        with self.allowed(), ThreadPoolExecutor(max_workers=1) as pool:
            running = pool.submit(first)
            self.assertTrue(started.wait(4))
            try:
                self.assertEqual(self.search()["status"], "USED")
            finally:
                done.set()
            self.assertEqual(running.result(), {"status":"FAILED","hits":[]})
            self.assertEqual(self.search()["status"], "USED")
            self.fetch.assert_called_once()
        cleanup.history(self)
        job = self.scope["job_id"]
        cleanup.old_cancel(job)
        ImportRegistrySearch.objects.update(outcome="LEASED")
        with self.assertRaisesMessage(retention.RetentionError,"ACTIVE_LEASE"):
            retention.erase(job, self.ledger)
        ImportRegistrySearch.objects.update(outcome="FAILED")
        retention.erase(job, self.ledger)
        self.assertFalse(ImportRegistrySearch.objects.exists())

    def test_empty_rate_limit_and_separate_confirmed_website(self):
        alternate = self.ready()[1]
        with self.allowed():
            site_search.search(**self.scope, public_name=self.name, expected_revision=0,
                               transport=lambda *_:(200,"application/json",b"{}"))
            self.assertTrue(review.detail(**self.scope)["brreg_search"]["confirmed"])
            self.assertFalse(review.detail(**alternate)["brreg_search"]["confirmed"])
            self.fetch.return_value = answer("https://example.org/", {"page":{"totalElements":0}})
            self.assertEqual(self.search(), {"status":"EMPTY", "hits":[]})
            self.fetch.side_effect = SecureImageFetchError("limited","limited",http_status=429)
            self.assertEqual(self.search(alternate), {"status":"RATE_LIMITED", "hits":[]})
        self.assertEqual(self.fetch.call_count, 3)

    def test_number_offer_keeps_path_separate_from_crawl_root_and_deleted_entries(self):
        def number_job(item):
            state = self.create({"AKTØRER":[dict(actor_source_id="a", name=self.name, org_number="123456785")]})
            scope = dict(job_id=state["id"], revision=state["revision"], ordinal=0, **self.ctx)
            analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
            def provider(provider, slot, argument):
                if provider == "BRREG":
                    return enrichment.brreg_lookup(argument, slot, fetch=lambda url, **kw:answer(url,item))
                self.assertEqual(argument,"https://www.example.org/")
                return "NOT_FOUND", {}
            while analysis.run_one(provider_runner=provider):
                pass
            return scope, review.detail(**scope)["sources"][0]
        scope, offer = number_job(UNIT)
        self.assertEqual(offer["municipality"], "ALTA")
        self.assertEqual(offer["unit_type"], "enhet")
        self.assertEqual(offer["fields"]["website"], "https://www.example.org/festival")
        self.assertNotIn("Privat gate", str(offer))
        detail = review.save(**scope, expected_revision=0, operation_id=uuid4(),
                             command=dict(type="SOURCE", source_id=offer["id"], field="website"))
        self.assertEqual(detail["review"]["decisions"]["fields"]["website"]["value"], offer["fields"]["website"])
        _, deleted = number_job(UNIT|{"nedleggelsesdato":"2000-01-01"})
        self.assertEqual((deleted["outcome"],deleted["fields"]), ("DELETED",{}))
