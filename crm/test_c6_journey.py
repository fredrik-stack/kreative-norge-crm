"""Synthetic workbook, delayed card response, actual review API and browser."""
import os
from pathlib import Path
import subprocess
from uuid import uuid4

from django.test import LiveServerTestCase, override_settings
from crm import test_c4_journey as journey
from crm.services.import_v2 import review


@override_settings(**journey.FieldJourney._overridden_settings)
class LateJourney(LiveServerTestCase):
    host = "127.0.0.1"
    start = journey.FieldJourney.start
    setUp = journey.FieldJourney.setUp
    configure = journey.FieldJourney.configure

    def create(self, rows):
        return journey.card.ResearchCardTests.create(self, {"AKTØRER": [
            dict(actor_source_id="a", name=journey.NAME),
            dict(actor_source_id="b", name="Vestscenen"),
        ]})

    def test_return(self):
        self.run_browser("return")

    def test_numeric_directory_profile(self):
        self.file.unlink()
        fields = self.actor["fields"]
        fields["facebook_url"] = dict(fields.pop("instagram_url"),
                                      value="https://www.facebook.com/profile.php?id=123456789")
        journey.card.ResearchCardTests.configure(self)
        self.run_browser("numeric")

    def test_fill(self):
        self.run_browser("fill")

    def test_race(self):
        self.run_browser("race")

    def test_later(self):
        self.run_browser("later")

    def test_defer_before_reply(self):
        self.run_browser("defer")

    def test_defer_ready(self):
        self.run_browser("ready")

    def test_preview(self):
        self.file.unlink()
        self.actor = journey.collect("Fjordgløtt arrangerer konserter jevnlig.", "Vi arrangerer månedlige konserter.")
        self.manifest["actors"] = [self.actor]
        journey.card.ResearchCardTests.configure(self)
        self.run_browser("preview")

    def test_guard(self):
        self.run_browser("guard")

    def test_expiry(self):
        self.run_browser("expiry")

    def run_browser(self, mode):
        if mode=="guard":
            card=journey.card
            profile=card.fixture_bound(card.Organization, tenant=self.tenant, sharing_domain=self.domain,
                name=journey.NAME, is_published=True, website_url=journey.ROOT)
            card.fixture_assignment(card.OrganizationTenantAssignment, tenant=self.tenant, organization=profile)
        self.start()
        if mode=="guard":
            hit, = review.detail(**self.card_scope)["matches"]
            review.save(**self.args, operation_id=uuid4(), command=dict(type="IDENTITY",mode="EXISTING",
                        target_id=hit["id"],target_stamp=hit["stamp"]))
        fields = review.detail(**self.card_scope)["card"]["research"]["fields"]
        expected = {"phone", "category", "facebook_url", "description", "website"}
        expected.discard({"preview":"description", "guard":"website", "numeric":"facebook_url"}.get(mode))
        self.assertEqual({key for key, item in fields.items() if not item.get("confirm")}, expected)
        if os.environ.get("C6_BROWSER") != "synthetic":
            return
        self.user.set_password("synthetic-import-only")
        self.user.save()
        script = Path(__file__).resolve().parents[1]/"frontend/tests/e2e/c6-journey.mjs"
        subprocess.run(["node", str(script), self.live_server_url, str(self.scope["job_id"]), mode],
                       timeout=75, check=True)

        result = review.detail(**self.card_scope)["review"]
        saved = result["decisions"].get("fields", {})
        if mode=="numeric":
            self.assertEqual(result["status"], "APPROVED")
            self.assertEqual(saved["facebook_url"]["value"], fields["facebook_url"]["value"])
            self.assertEqual(saved["facebook_url"]["model_source"], "DIRECTORY")
            self.assertEqual(saved["facebook_url"]["model_urls"], [journey.LIST])
        if mode in ("fill","return","race"):
            self.assertEqual(result["status"], "APPROVED")
            self.assertEqual({k for k,v in saved.items() if v["mode"]=="VALUE"},
                             set() if mode=="race" else {"website","category","description","phone"} |
                             ({"facebook_url"} if mode=="return" else set()))
        if mode=="fill":
            self.assertEqual(saved["facebook_url"]["mode"], "KEEP")
        if mode in ("guard","expiry","preview"):
            self.assertEqual(result["revision"], int(mode=="guard"))
        if mode in ("later","defer","ready"):
            self.assertGreater(result["revision"], 0)
            self.assertFalse(saved)
