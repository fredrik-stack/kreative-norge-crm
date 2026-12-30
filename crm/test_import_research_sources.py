"""Only synthetic pages, responses and trial operators. No live traffic."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import SimpleTestCase, TransactionTestCase, override_settings

from crm.models import BraveTrialReservation as Debit
from crm.services import brave_budget
from crm.services.images import brave
from crm.services.images.fetch import SecureImageFetchError
from crm.services.import_v2 import analysis, official_site, research_brave, research_sources

FLAGS = dict(DEBUG=False, PUBLIC_SITE_ORIGIN=brave_budget.ORIGIN, IMPORT_WORKER_ENVIRONMENT="staging",
             IMPORT_V2_SITE_SEARCH_ENABLED=True, IMPORT_V2_ENRICHMENT_ENABLED=True,
             IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True)
ROOT = "https://festival.example/"


def page(url, html):
    return SimpleNamespace(final_url=url, body=html.encode())


@override_settings(**FLAGS)
class OfficialSourceTests(SimpleTestCase):
    def setUp(self):
        transport = patch.object(official_site, "_fetch_page")
        self.get = transport.start()
        self.addCleanup(transport.stop)

    def test_shared_branch_keeps_path_scopes_contacts_and_discards_unrelated_profiles(self):
        site = ROOT + "nord/"
        self.get.side_effect = [
            page(site, """
                <nav><a href="/kontakt">Shared</a><a href="/nord/kontakt">Kontakt</a>
                <a href="/nord/om-oss">Om</a><a href="/nord/music?q=x">Music</a>
                <a href="https://instagram.com/header">Header</a></nav>
                <main><p hidden>info@festival.example</p><p class="sponsor">post@festival.example</p>
                <a href="https://linkedin.com/in/private">Person</a>
                <a href="https://instagram.com/nord?utm=gone">Official</a>
                <a href="https://facebook.com/sharer.php">Share</a>
                <h2>Partnere</h2><a href="https://instagram.com/sponsor">Partner</a></main>
                <footer><a href="mailto:post@festival.example">Post</a></footer>"""),
            page(site + "kontakt", """
                <main><a href="mailto:hei@festival.example">Ta kontakt</a>
                <p>Sentralbord: <a href="tel:+4722222222">22 22 22 22</a></p>
                <p>Person: anne.post@festival.example</p><p>post@another.example</p></main>"""),
            page(site + "om-oss", """
                <h2>Festivalen</h2><main><p>Festivalen er en årlig musikkfestival som arrangeres ved fjorden.</p></main>
                <a href="/nord/prosjekter">Do not recurse</a>"""),
        ]
        data = research_sources.official(site, authorize=lambda: True)
        self.assertEqual(data["pages"], 3)
        self.assertEqual(data["status"], "FOUND")
        self.assertEqual([call.args[0] for call in self.get.call_args_list], [site, site+"kontakt", site+"om-oss"])
        self.assertEqual(data["profiles"], {"instagram_url": ["https://instagram.com/nord"]})
        self.assertEqual(data["fields"]["website"]["value"], site)
        self.assertEqual(data["fields"]["email"], dict(value="hei@festival.example", url=site+"kontakt", role="MAILBOX"))
        self.assertEqual(data["fields"]["phone"], dict(value="+4722222222", url=site+"kontakt", role="SWITCHBOARD"))
        self.assertEqual(data["fields"]["phone_country"]["value"], "NO")
        self.assertEqual(data["fields"]["description"]["url"], site+"om-oss")
        self.assertEqual(data["conflicts"], [])

    def test_no_private_mobile_names_or_ambiguous_values(self):
        self.get.return_value = page(ROOT, """
            <p>Privat post@festival.example</p>
            <p>Sentralbord 91234567</p><p>Sentralbord +46 81234567</p>
            <div>Direkte: 22222222</div><p>Sentralbord <a href="tel:22222223">22222222</a></p>
            <p>post@festival.example</p><p>kontakt@festival.example</p>
            <p style="display: none">Sentralbord 22222222</p>
            <a href="https://facebook.com/one">1</a><a href="https://facebook.com/two">2</a>""")
        result = research_sources.official(ROOT, authorize=lambda: True)
        self.assertEqual(set(result["fields"]), {"website"})
        self.assertEqual(result["conflicts"], ["email", "facebook_url"])
        self.assertNotIn("22222222", str(result))

    def test_language_path_redirect_and_unavailable_are_not_missing_profiles(self):
        for destination in (ROOT+"no", "https://sponsor.example/"):
            self.get.return_value = page(destination, "<p>Festival</p>")
            self.assertEqual(research_sources.official(ROOT, authorize=lambda: True)["status"], "CONFLICT")
        self.get.return_value = page(ROOT+"no/", "<p>Festival</p>")
        self.assertEqual(research_sources.official(ROOT+"no", authorize=lambda: True)["status"], "FOUND")
        self.get.side_effect = TimeoutError()
        self.assertEqual(research_sources.official(ROOT, authorize=lambda: True)["status"], "FAILED")

    def test_revoke_no_access_and_fetch_limits(self):
        for url in ("http://festival.example/", ROOT+"?tracking=1", ROOT+"%2e%2e/private",
                    "https://facebook.com/name", "https://secret@example.org/"):
            self.assertEqual(research_sources.official(url, authorize=lambda: True)["status"], "NO_BASIS")
        self.assertEqual(research_sources.official(ROOT, authorize=lambda: False)["status"], "DISABLED")
        with self.settings(IMPORT_WORKER_ENVIRONMENT="production"):
            self.assertEqual(research_sources.official(ROOT, authorize=lambda: True)["status"], "DISABLED")
        self.get.assert_not_called()
        self.get.return_value = page(ROOT, "<p>post@festival.example</p>")
        result = research_sources.official(ROOT, authorize=Mock(side_effect=[True, True, False]))
        self.assertEqual(result["status"], "REVOKED")
        self.assertEqual(result["fields"], {})
        self.get.assert_called_once_with(ROOT, expected="html", max_bytes=1_000_000, max_redirects=1, canonical_site_only=True)
        self.get.side_effect = SecureImageFetchError("response_too_large", "internal only")
        self.assertEqual(research_sources.official(ROOT, authorize=lambda: True)["status"], "TOO_LARGE")


@override_settings(**FLAGS, BRAVE_IMAGE_SEARCH_API_KEY="synthetic", BRAVE_SHARED_BUDGET_ENABLED=True,
                   IMPORT_V2_IMAGE_NETWORK_ENABLED=True)
class BraveOperatorTests(TransactionTestCase):
    def setUp(self):
        self.operator = get_user_model().objects.create_user(username="trial")
        settings = override_settings(BRAVE_IMAGE_SEARCH_USER_ID=self.operator.pk)
        settings.enable()
        self.addCleanup(settings.disable)
        provider = patch.object(brave, "_default_transport", side_effect=self.transport)
        self.provider = provider.start()
        self.addCleanup(provider.stop)
        self.web = []
        self.image = []
        self.sent = []

    def transport(self, path, headers, timeout):
        self.assertFalse(connection.in_atomic_block)
        self.assertIn("BRAVE", analysis._reserved_providers(analysis.clock()))
        params = parse_qs(urlsplit(path).query)
        self.sent.append(params["q"][0])
        self.assertEqual(params["safesearch"], ["strict"])
        self.assertEqual(params["spellcheck"], ["false"])
        content = {"results": self.image} if "/images/" in path else {"web": {"results": self.web}}
        return 200, "application/json", json.dumps(content).encode()

    def trial(self, **overrides):
        return research_brave.trial(**dict(dict(user_id=self.operator.pk, name="Fjordfestivalen", index=1,
                                                place="Nord", authorize=lambda: True), **overrides))

    def test_five_platforms_two_images_full_debits_and_no_replay(self):
        result = self.trial(alternate="Fjordfestival")
        self.assertEqual(result["status"], "DONE")
        self.assertEqual(result["remaining"], 49_990)
        self.assertFalse(result["warning"])
        self.assertEqual(len(result["calls"]), 10)
        self.assertEqual(len(set(self.sent)), 10)
        for host in ("instagram", "facebook", "tiktok", "youtube", "linkedin"):
            self.assertIn(f"Fjordfestivalen Nord site:{host}.com", self.sent)
        self.assertEqual(Debit.objects.filter(purpose="IMAGE", outcome="EMPTY").count(), 2)
        self.assertEqual(self.trial(index=2)["status"], "USED")
        self.assertEqual(self.trial(name="Annen scene")["status"], "USED")
        self.assertEqual(len(self.sent), 10)
        self.assertNotIn("Fjordfestivalen", str(result) + str(list(Debit.objects.values())))

    def test_adaptive_skips_only_covered_channels_and_confines_display(self):
        self.web = [{"title": "Fjordfestivalen", "url": url} for url in (
            ROOT+"nord?utm=gone", "https://ticket.example", "https://instagram.com/fjord", "https://linkedin.com/in/a",
            "https://youtube.com/watch?v=3")]
        self.image = [{"url": ROOT, "title": "Fjordfestivalen " + hint,
                       "properties": {"url": ROOT + hint + ".jpg", "width": 800, "height": 800}}
                      for hint in ("logo", "photo", "poster")]
        display = Mock()
        result = self.trial(known=("facebook_url",), display=display)
        self.assertEqual(result["status"], "DONE")
        self.assertEqual(len(self.sent), 5)
        self.assertEqual(self.sent[-1], "Fjordfestivalen Nord logo")
        self.assertEqual(display.call_count, 2)
        self.assertEqual(result["calls"][0]["eligible"], 2)
        self.assertEqual(result["calls"][-1]["eligible"], 2)
        self.assertIn(ROOT+"nord", str(display.call_args_list))
        for forbidden in (ROOT, "poster", "instagram.com", "ticket.example"):
            self.assertNotIn(forbidden, str(result) + str(list(Debit.objects.values())) + str(self.sent[:1]))

    def test_unknown_cost_stops_the_next_business_without_a_replay(self):
        self.provider.side_effect = TimeoutError("not retained")
        self.assertEqual(self.trial()["status"], "FAILED")
        self.assertEqual(self.trial(index=2, name="Kulturhus")["status"], "DISABLED")
        self.assertEqual(self.provider.call_count, 1)

    def test_revoke_and_warning(self):
        with patch.object(brave_budget, "LIMIT", 4):
            self.provider.side_effect = lambda *args: (429, "application/json", b"{}")
            self.assertEqual(self.trial()["status"], "RATE_LIMITED")
            self.provider.side_effect = self.transport
            source = Mock(side_effect=[True, True, True, False])
            self.assertEqual(self.trial(index=2, name="Kulturhus", authorize=source)["status"], "REVOKED")
            self.provider.side_effect = lambda *args: (429, "application/json", b"{}")
            self.assertTrue(self.trial(index=3, name="Tredje scene")["warning"])
            self.provider.side_effect = self.transport
            self.assertEqual(self.trial(index=4, name="Scene fire")["status"], "EXHAUSTED")
            self.assertEqual(self.provider.call_count, 4)
            self.assertEqual(Debit.objects.count(), 4)

    def test_private_and_unauthorized_no_call(self):
        for args in (dict(index=0), dict(index=46), dict(place="e@private.example"), dict(authorize=lambda: False),
                     dict(name="Eksempel Navnesen"), dict(name="Privat 22222222"), dict(user_id=self.operator.pk+1),
                     dict(alternate="Kari Testsen"), dict(known=("post@private.example",))):
            self.assertIn(self.trial(**args)["status"], ("NO_BASIS", "DISABLED"))
        with self.settings(DEBUG=True):
            self.assertEqual(self.trial()["status"], "DISABLED")
        self.provider.assert_not_called()
        self.assertFalse(Debit.objects.exists())
