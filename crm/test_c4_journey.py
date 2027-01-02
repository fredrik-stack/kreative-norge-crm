"""Ordinary synthetic workbook -> checked sources -> scoped manifest -> real API -> optional Chromium.

Run with C4_BROWSER=synthetic after building frontend. The browser uses local assets and
a Django live test database. No external calls, real identities or operator inputs.
"""
from datetime import timedelta
import os
from pathlib import Path
import subprocess
from unittest.mock import patch
from uuid import uuid4

from django.utils import timezone
from django.test import LiveServerTestCase, override_settings
from crm import test_import_research_card as card
from crm.test_import_c2_discovery import lead, results
from crm.test_import_research_sources import page
from crm.services import editor_brreg
from crm.services.import_v2 import analysis, model_trial, official_site, research_build, research_discovery, review

NAME = "Fjordgløtt"
ROOT = "https://fjordglott.example/"
LIST = "https://katalog.example/klubber"
FB = "https://facebook.com/fjordglott"
IG = "https://instagram.com/fjordglott"
TEXT = "Fjordgløtt arrangerer konserter hele året."


def collect(text=TEXT, activity="Vi arrangerer konserter året rundt.", *, secondary=False):
    pages = {
        ROOT: f"""<title>{NAME}</title><main><p>{activity}</p><p>Vi driver et plateselskap.</p>
            <section><h2>Kontakt {NAME}</h2><p>post@fjordglott.example</p>
            <p>Telefon 22 00 00 00</p><p>info@fjordglott.example</p></section>
            <a href="{FB}">Facebook</a></main>""",
        LIST: f'<article><h2>{NAME}</h2><a href="{IG}">Instagram</a></article>',
    }
    leads = dict(website=lead(ROOT, ROOT), instagram_url=lead(IG, LIST), description=lead(text, ROOT))
    if secondary:
        contact, about = ROOT+"nb/kontakt-oss", ROOT+"nb/om-oss"
        pages[ROOT] = (f'<title>{NAME}</title><a href="{contact}">Kontakt oss</a>'
                       f'<a href="{about}">Om oss</a><a href="{FB}">Facebook</a>')
        pages[contact] = (f'<title>Kontakt – {NAME}</title><section><h2>Kontakt {NAME}</h2>'
                          '<p>post@fjordglott.example</p><p>Telefon 22 00 00 00</p>'
                          '<p>info@fjordglott.example</p></section>')
        pages[about] = f'<title>Om oss | {NAME}</title><p>{activity}</p><p>Vi driver et plateselskap.</p>'
        leads["description"] = lead(text, about)
    case = dict(ordinal=0, name=NAME, discover=True, site="", registry="", place="", directories=[])
    with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"), \
            patch.object(editor_brreg, "_read", side_effect=[results(), results(units=True)]), \
            patch.object(official_site, "_fetch_page", side_effect=lambda url, **kw:page(url, pages[url])):
        research, site, listings, registry = research_discovery.discover(case, ("LEADS", leads), lambda: True, set())
        return research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
            research=research, official=site, registry=registry, directories=listings, private=set(), tags=[])


@override_settings(**card.ResearchCardTests._overridden_settings, IMPORT_V2_SITE_SEARCH_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True, SESSION_COOKIE_SECURE=False,
                   CSRF_COOKIE_SECURE=False, ALLOWED_HOSTS=["localhost", "127.0.0.1","testserver"])
class FieldJourney(LiveServerTestCase):
    host = "127.0.0.1"
    start = card.ResearchCardTests.start
    setUp = card.ResearchCardTests.setUp

    def create(self, rows):
        return card.ResearchCardTests.create(self, {"AKTØRER":[dict(actor_source_id="a", name=NAME)]})

    def configure(self):
        self.actor = collect()
        self.manifest.update(actors=[self.actor])
        card.ResearchCardTests.configure(self)

    def test_default(self):
        self.journey(False)

    def test_scoped_navigation_receipt(self):
        self.file.unlink()
        self.actor = collect(secondary=True)
        self.assertEqual(self.actor["fields"]["phone"]["urls"], [ROOT+"nb/kontakt-oss"])
        self.assertEqual(self.actor["fields"]["description"]["urls"], [ROOT+"nb/om-oss"])
        self.manifest["actors"] = [self.actor]
        card.ResearchCardTests.configure(self)
        self.journey(False)

    def test_opt_in(self):
        self.journey(True)

    def test_correct_suggested_email(self):
        if os.environ.get("C4_BROWSER") != "synthetic":
            self.skipTest("requires synthetic browser")
        self.journey(True, edit_email=True)

    def test_review_can_be_skipped(self):
        self.journey(False, "review")

    def test_rejected_claim_stays_empty(self):
        self.journey(False, "reject")

    def journey(self, opt_in, mode=None, *, edit_email=False):
        if mode:
            self.file.unlink()
            self.actor = collect("Fjordgløtt arrangerer konserter jevnlig." if mode=="review" else TEXT,
                                 "Vi arrangerer månedlige konserter.")
            self.manifest["actors"] = [self.actor]
            card.ResearchCardTests.configure(self)

        self.start()
        data = review.detail(**self.card_scope)["card"]
        offer = data["research"]
        fields = offer["fields"]
        direct = sorted(k for k,v in fields.items() if not v.get("confirm"))
        extra = sorted(k for k,v in fields.items() if v.get("confirm"))
        self.assertEqual(direct, ["category"] + ([] if mode else ["description"]) + ["facebook_url","phone","website"])
        self.assertEqual(extra, (["description"] if mode=="review" else []) + ["email","instagram_url","subcategory"])
        self.assertEqual(fields["instagram_url"]["urls"],[LIST])
        if not mode:
            self.assertEqual(fields["description"]["value"],TEXT)
        self.assertEqual(len(fields["email"]["options"]),2)
        self.assertEqual(len(fields["subcategory"]["options"]),2)
        if os.environ.get("C4_BROWSER") == "synthetic":
            self.user.set_password("synthetic-import-only")
            self.user.save()
            script = Path(__file__).resolve().parents[1]/"frontend/tests/e2e/c4-journey.mjs"
            with subprocess.Popen(["node", str(script), self.live_server_url, str(self.scope["job_id"]),
                                   "correct" if edit_email else mode or ("choose" if opt_in else "default")], text=True,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE) as browser:
                try:
                    for line in browser.stdout:
                        print(line.strip())
                        if line.strip() == "EXPIRE":
                            self.file.unlink()
                            with patch.object(analysis, "clock", return_value=timezone.now()+timedelta(hours=3)):
                                model_trial.sweep()
                            self.assertEqual(card.ImportModelOffer.objects.get().status, "CLOSED")
                            print("CLOSED", file=browser.stdin, flush=True)
                    self.assertEqual(browser.wait(timeout=55), 0)
                finally:
                    if browser.poll() is None:
                        browser.kill()
        else:
            selection = dict(stamp=offer["stamp"], fields=direct)
            if opt_in:
                selection.update(fields=direct+extra, confirmed=extra, picks={"email":1,"subcategory":0})
            review.save(**self.args,operation_id=uuid4(),command=dict(type="CARD", action="APPROVE",
                stamp=data["stamp"], image_revision=data["image_revision"], research=selection))
            self.file.unlink()
        receipt = review.detail(**self.card_scope)["review"]
        self.assertEqual(receipt["status"],"APPROVED")
        saved = receipt["decisions"]["fields"]
        self.assertEqual(saved["phone"]["value"], "+4722000000")
        if opt_in:
            if edit_email:
                self.assertEqual(saved["email"]["value"], "kontakt@fjordglott.example")
                self.assertTrue(saved["email"]["model_edited"])
            else:
                self.assertEqual(saved["email"]["value"],fields["email"]["options"][1]["value"])
            self.assertEqual(saved["instagram_url"]["value"],IG)
            self.assertEqual(saved["subcategory"]["value"],fields["subcategory"]["options"][0]["value"])
            if os.environ.get("C4_BROWSER") == "synthetic":
                self.assertTrue(saved["description"]["model_edited"])
                self.assertEqual(saved["description"]["value"], "Fjordgløtt arrangerer konserter.")
                self.assertFalse(saved.get("facebook_url",{}).get("value"))
        else:
            self.assertFalse(set(extra).intersection(saved))
            if mode:
                self.assertNotIn("description",saved)
            else:
                self.assertEqual(saved["description"]["value"], TEXT)
