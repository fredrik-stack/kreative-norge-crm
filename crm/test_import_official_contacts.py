"""Isolated pages and an isolated import draft. No provider network or real profiles."""
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_v2_start as fixture
from crm.models import ImportOfficialLookup
from crm.services.images.fetch import SecureFetchResult, SecureImageFetchError
from crm.services.import_v2 import analysis, official_site, review

ROOT = "https://arena.example.org/"
SETTINGS = dict(**fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
                IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
                IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
                IMPORT_V2_REVIEW_ENABLED=True, IMPORT_V2_SITE_SEARCH_ENABLED=True,
                PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", IMPORT_WORKER_ENVIRONMENT="staging",
                IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True, DEBUG=False)


def page(text, url=ROOT, final=None):
    return SecureFetchResult(url, final or url, "text/html", text.encode(), int(bool(final)))


@override_settings(**SETTINGS)
class OfficialContactTests(TransactionTestCase):
    create = fixture.ImportStartTests.create

    def setUp(self):
        # Exercise downstream synthetic transports under an isolated authorization.
        self.enterContext(patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        fixture.ImportStartTests.setUp(self)
        self.choices["enrichment"] = "EXTENDED"
        self.enterContext(override_settings(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk))
        self.fetch = self.enterContext(patch.object(official_site, "_fetch_page",
                                                   side_effect=AssertionError("unexpected transport")))

    def start(self, website=ROOT, **fields):
        state = self.create({"AKTØRER": [dict(actor_source_id="a", name="Prøvescene", website=website, **fields)]})
        scope = self.ctx | {"job_id": state["id"]}
        analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4())
        while analysis.run_one(provider_runner=Mock(return_value=("NO_RESULT", []))):
            pass
        self.scope = dict(scope, revision=state["revision"], ordinal=0)
        self.command = self.scope | dict(expected_revision=0, website=website, confirmed=True)
        self.assertNotIn("contact_status", review.detail(**self.scope)["official_site"])

    def read(self, *pages):
        self.fetch.reset_mock()
        self.fetch.side_effect = list(pages)
        result = official_site.lookup(**self.command)
        self.assertEqual(official_site.lookup(**self.command), result)
        self.assertEqual(review.detail(**self.scope)["official_site"], result)
        self.assertEqual(len(pages), self.fetch.call_count)
        return result

    def test_one_fetch_per_existing_page_and_independent_official_choices(self):
        self.start()
        result = self.read(
            page('<main><a href="/kontakt">Kontakt</a><p>post@arena.example.org</p></main>'),
            page('<p>Sentralbord: <a href="tel:+4722222222">22 22 22 22</a></p>', ROOT+"kontakt"),
        )
        self.assertEqual(result["contact_status"], "FOUND")
        self.assertEqual(result["remaining"], 2)
        self.assertEqual([call.args[0] for call in self.fetch.call_args_list], [ROOT, ROOT+"kontakt"])
        self.assertEqual(ImportOfficialLookup.objects.count(), 2)
        self.assertEqual(review.detail(**self.scope)["review"]["revision"], 0)
        for revision, (source, field, value) in enumerate(zip(result["sources"], ("email", "phone"),
                                                            ("post@arena.example.org", "+4722222222"), strict=True)):
            self.assertEqual(source["fields"], {field: value})
            self.assertEqual(source["url"], [ROOT, ROOT+"kontakt"][revision])
            saved = review.save(**self.scope, operation_id=uuid4(), expected_revision=revision,
                                command={"type": "OFFICIAL_SOURCE", "source_id": source["id"], "field": field})
            self.assertEqual(saved["review"]["decisions"]["fields"][field]["official_id"], source["id"])
        self.assertEqual(set(review.detail(**self.scope)["review"]["decisions"]["fields"]), {"email","phone"})

    def test_hidden_sponsor_personal_external_mobile_and_unmarked_numbers_are_not_contacts(self):
        self.start()
        result = self.read(page("""
            <main>
              <p hidden>post@arena.example.org</p>
              <p>ansatt: info@arena.example.org</p>
              <p>Sentralbord 91234567</p>
              <p>Sentralbord <a href="tel:+4722222223">22222222</a></p>
              <p>Telefon 22222222</p>
              <p>fornavn@arena.example.org</p>
              <p>post@other.example.org</p>
              <section class="sponsor"><p>kontakt@arena.example.org</p></section>
              <a href="https://external.example/kontakt">Kontakt</a>
            </main>
        """))
        self.assertEqual((result["status"], result["contact_status"], result["sources"]), ("NO_RESULT", "EMPTY", []))
        self.assertEqual(ImportOfficialLookup.objects.get().proposal, {"contact_status": "EMPTY"})
        ImportOfficialLookup.objects.update(proposal={})
        self.assertNotIn("contact_status", review.detail(**self.scope)["official_site"])

    def test_distinct_role_mailboxes_are_not_resolved_by_page_order(self):
        self.start()
        result = self.read(
            page('<p>post@arena.example.org</p><a href="/kontakt">Kontakt</a>'),
            page("<p>info@arena.example.org</p><p>Sentralbord 22222222</p>", ROOT+"kontakt"),
        )
        self.assertEqual([source["fields"] for source in result["sources"]], [{"phone":"+4722222222"}])
        self.assertNotIn("@", str(list(ImportOfficialLookup.objects.values_list("proposal", flat=True))))

    def test_unreadable_contact_page_is_not_a_negative_result_even_with_other_fields(self):
        self.start()
        result = self.read(
            page('<meta name="description" content="Prøvescene med arrangementer."><a href="/kontakt">Kontakt</a>'),
            TimeoutError(),
        )
        self.assertEqual((result["status"], result["contact_status"]), ("FOUND", "FAILED"))
        self.assertEqual([source["fields"] for source in result["sources"]],
                         [{"description": "Prøvescene med arrangementer."}])

    def test_shared_parent_or_disabled_contact_reader_is_not_a_negative_check(self):
        html = '<p>info@arena.example.org</p>'
        self.start(ROOT+"no")
        self.assertNotIn("contact_status", self.read(page(html)))
        self.assertEqual(self.fetch.call_args.args[0], ROOT)
        self.start()
        with override_settings(IMPORT_WORKER_ENVIRONMENT="other"):
            self.assertNotIn("contact_status", self.read(page(html)))
        self.assertNotIn("@", str(list(ImportOfficialLookup.objects.values_list("proposal", flat=True))))

    def test_rejected_redirect_to_language_path_different_site_byte_limit_and_outage(self):
        for outcome in [page("<p>post@arena.example.org</p>", final=ROOT+"no/"),
                        page("<p>post@other.example.org</p>", final="https://other.example.org/"),
                        SecureImageFetchError("response_too_large", "size"),
                        SecureImageFetchError("bad_status", "blocked", http_status=404), TimeoutError()]:
            with self.subTest(kind=type(outcome).__name__):
                self.start()
                result = self.read(outcome)
                self.assertEqual(result["contact_status"], "FAILED")
                self.assertEqual(result["sources"], [])
                self.assertEqual(self.fetch.call_args.kwargs,
                                 dict(expected="html", max_bytes=1_000_000, max_redirects=1, canonical_site_only=True))

    def test_approved_canonical_redirect_private_overlap_and_no_lookups_until_confirmed(self):
        self.start(email="post@arena.example.org")
        with self.assertRaises(review.ReviewError):
            official_site.lookup(**(self.command | {"confirmed":False}))
        self.fetch.assert_not_called()
        result = self.read(page("<p>post@arena.example.org</p><p>Sentralbord 22222222</p>",
                                final="https://www.arena.example.org/"))
        self.assertEqual(result["contact_status"], "FOUND")
        self.assertEqual([source["fields"] for source in result["sources"]], [{"phone":"+4722222222"}])
        self.assertNotIn("@", str(list(ImportOfficialLookup.objects.values_list("proposal", flat=True))))
