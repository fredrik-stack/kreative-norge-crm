"""Synthetic owner trial, no paid workers, network or real CRM rows."""
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from crm import test_import_cards as cards, test_import_model_trial as trial, test_import_v2_start as fixture
from crm.models import ImportModelOffer, ImportReviewRevision, Organization, Tenant
from crm.services.import_v2 import (analysis, completion, jobs, model_provider, model_trial, research_package,
                                    review, review_queue, rules, search_selection, transient_image)


def proposed(value, provider="MODEL", urls=None):
    return dict(value=value, provider=provider, urls=urls or [trial.URL])


@override_settings(
    **fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True, BRAVE_SHARED_BUDGET_ENABLED=False,
    PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", IMPORT_WORKER_ENVIRONMENT="staging",
    IMPORT_MODEL_SCOPE="", DEBUG=False,
)
class ResearchCardTests(TransactionTestCase):
    create = fixture.ImportStartTests.create
    start = trial.ModelTrialTests.start

    def setUp(self):
        fixture.ImportStartTests.setUp(self)
        self.enterContext(patch.object(transient_image, "root", return_value=Path(self.tmp.name)))
        self.enterContext(patch.object(model_provider, "send", side_effect=AssertionError("unapproved traffic")))
        self.choices["enrichment"] = "EXTENDED"
        state = self.create({
            "AKTØRER": [dict(actor_source_id="a", name=trial.NAME, internal_tags="Privatnotat")],
            "PERSONER": [dict(person_source_id="p", full_name="Test Deltaker",
                               contact_type="EMAIL", contact_value="test@example.org")],
            "KOBLINGER": [dict(link_source_id="l", actor_source_id="a", person_source_id="p", title="Produsent")],
        })
        self.scope = dict(self.ctx, job_id=state["id"])
        self.args = dict(self.scope, revision=state["revision"], expected_revision=0, ordinal=0)
        self.card_scope = dict(self.scope, revision=state["revision"], ordinal=0, card=True)
        self.file = Path(self.tmp.name) / "proposals.json"
        now = timezone.now()
        Tenant.objects.filter(pk=self.tenant.pk).update(slug="musikkontoretnord")
        self.enterContext(patch.object(research_package, "FIRST_NEW_JOB", 1))
        self.enterContext(override_settings(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk))
        self.fields = dict(website=proposed(trial.URL),
                           description=proposed(trial.TEXT, urls=[trial.URL, "https://scene.example.org/"]),
                           facebook_url=proposed("https://www.facebook.com/scene"),
                           email=proposed("post@scene.example.org", "OFFICIAL"),
                           phone=proposed("+4722000000", "OFFICIAL"),
                           category=proposed("musikk"), subcategory=proposed("Konsertarrangører"))
        self.actor = dict(ordinal=0, name=trial.NAME, url=trial.URL, require_website=False, fields=self.fields,
                          abstentions={"org_number": "AMBIGUOUS"})
        self.manifest = dict(self.scope, revision=state["revision"], basis=jobs.digest(rules.effective(state["payload"])),
                             issued_at=now.isoformat(), expires_at=(now + timedelta(hours=2)).isoformat(),
                             actors=[self.actor], model_id="gpt-6.2-sol")
        self.configure()

    def configure(self, **changes):
        self.file.write_bytes(json.dumps(self.manifest | changes).encode())
        self.file.chmod(0o400)
        self.enterContext(patch.dict(os.environ, IMPORT_RESEARCH_MANIFEST=str(self.file),
                                     IMPORT_RESEARCH_STAGING_JOB_ID=str(self.scope["job_id"]),
                                     IMPORT_RESEARCH_SHA256=hashlib.sha256(self.file.read_bytes()).hexdigest()))

    def command(self, fields=None):
        card = review.detail(**self.card_scope)["card"]
        return dict(type="CARD", action="APPROVE", stamp=card["stamp"], image_revision=card["image_revision"],
                    research=dict(stamp=card["research"]["stamp"],
                                  fields=list(card["research"]["fields"]) if fields is None else fields))

    def test_one_click_preserves_selected_sources_after_expiry_without_reopening_paid_search(self):
        overview = search_selection.preview(**self.scope)
        self.assertEqual(overview["model"]["tasks"], ["RESEARCH"])
        self.assertNotIn(trial.URL, str(overview))
        self.start()
        self.assertFalse(model_trial.run_one())
        with self.assertRaises(review.ReviewError):
            search_selection.dispatch(**self.args, purpose="MODEL")
        card = review.detail(**self.card_scope)["card"]
        self.assertEqual(card["research"]["abstentions"], {"org_number": "Flere mulige virksomheter."})
        self.assertEqual(set(card["research"]["fields"]), set(self.fields))
        chosen = list(self.fields.keys() - {"facebook_url"})
        request = dict(self.args, card=True, operation_id=uuid4(), command=self.command(chosen))
        saved = review.save(**request)
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertEqual(saved["card"]["contacts"][0]["person"]["review"]["status"], "APPROVED")
        self.assertEqual(saved["card"]["contacts"][0]["link"]["review"]["status"], "APPROVED")
        self.assertNotIn("research", saved["card"])
        self.assertFalse(Organization.objects.filter(name=trial.NAME).exists())
        self.file.unlink()
        with patch.object(analysis, "clock", return_value=timezone.now()+timedelta(hours=3)):
            model_trial.sweep()
        self.assertEqual(ImportModelOffer.objects.get().status, "CLOSED")
        with patch.dict(os.environ, IMPORT_RESEARCH_STAGING_JOB_ID="", IMPORT_RESEARCH_SHA256=""):
            self.assertEqual(review.save(**request)["committed_revision"], 1)
            row = review.detail(**self.card_scope)
            saved_fields = row["review"]["decisions"]["fields"]
            self.assertEqual(set(saved_fields), set(chosen))
            for field in chosen:
                self.assertEqual(saved_fields[field]["value"], self.fields[field]["value"])
                self.assertEqual(saved_fields[field]["model_urls"], self.fields[field]["urls"])
                self.assertEqual(saved_fields[field]["model_source"], self.fields[field]["provider"])
            plan = completion.plan(**self.scope, revision=self.args["revision"])
            self.assertTrue(plan["model_trial"])
            self.assertIsNone(plan["version"])
            self.assertEqual(plan["counts"]["approved"], 3)

    def test_deselected_proposals_do_not_reappear_when_approved_card_is_edited(self):
        self.start()
        review.save(**self.args, operation_id=uuid4(), command=self.command(["website"]))
        review.save(**dict(self.args, expected_revision=1), operation_id=uuid4(),
                    command=dict(type="FIELD", field="description", mode="VALUE", value="Ny tekst"))
        card = review.detail(**self.card_scope)
        self.assertNotIn("research", card["card"])
        self.assertEqual(set(card["review"]["decisions"]["fields"]), {"website", "description"})

    def test_declined_selection_survives_removal(self):
        self.start(selected=False)
        self.assertNotIn("research", review.detail(**self.card_scope)["card"])
        self.assertEqual(ImportModelOffer.objects.get().status, "CLOSED")

    def test_no_injected_fields_or_silent_change_of_pinned_material(self):
        self.start()
        command = self.command()
        for invalid in [dict(fields=["name"]), dict(fields=["phone", "phone"]), dict(stamp="old"),
                        dict(fields=["org_number"]), dict(fields=["email"], value="spoof")]:
            with self.assertRaises(review.ReviewError):
                review.save(**self.args, operation_id=uuid4(),
                            command=dict(command, research=command["research"] | invalid))
        self.file.unlink()
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(**self.args, operation_id=uuid4(), command=command)
        self.assertFalse(ImportReviewRevision.objects.exists())

    def test_previously_edited_fields_are_preserved(self):
        self.start()
        review.save(**self.args, operation_id=uuid4(), command=dict(type="FIELD", field="description",
                                                                  mode="VALUE", value="Redigert"))
        request = self.command()
        self.assertNotIn("description", request["research"]["fields"])
        saved = review.save(**dict(self.args, expected_revision=1), command=request, operation_id=uuid4())
        self.assertEqual(saved["review"]["decisions"]["fields"]["description"], {"mode":"VALUE", "value":"Redigert"})

    def test_bad_source_or_context_is_not_selectable(self):
        for invalid in [dict(user_id=self.user.pk+1), dict(revision=3), dict(basis="stale"),
                        dict(expires_at=(timezone.now() + timedelta(days=2)).isoformat()),
                        dict(model_id="unexpected"), dict(actors=[dict(self.actor, name="Test Deltaker")]),
                        *[dict(actors=[dict(self.actor, fields=fields)]) for fields in (
                            dict(email=proposed("post@scene.example.org")),
                            dict(email=proposed("person@scene.example.org", "OFFICIAL")),
                            dict(phone=proposed("+4722000000", "BRAVE")),
                            dict(website=proposed("https://elsewhere.no/")),
                            dict(description=proposed("Privatnotat")),
                            dict(description=proposed(trial.TEXT, urls=["https://search.brave.com/"])),
                            dict(editorial_tags=proposed(["Ukjent"])),
                            dict(linkedin_url=proposed("https://www.linkedin.com/in/example")),
                            dict(category=proposed("film"), subcategory=proposed("Konsertarrangører")),
                            dict(is_published=proposed(True)),
                        )]]:
            self.file.unlink()
            self.configure(**invalid)
            self.assertFalse(search_selection.preview(**self.scope)["available"], invalid)

    def test_defer_then_reopen_and_correct_a_subcategory(self):
        self.start()
        review.save(**self.args, operation_id=uuid4(), command=dict(type="UNRESOLVED"))
        self.assertIn("research", review.detail(**self.card_scope)["card"])
        review.save(**dict(self.args, expected_revision=1), operation_id=uuid4(),
                    command=dict(type="FIELD", field="subcategory", mode="VALUE", value="Musikkbransjen"))
        command = self.command()
        self.assertNotIn("subcategory", command["research"]["fields"])
        self.assertIn("category", command["research"]["fields"])
        saved = review.save(**dict(self.args, expected_revision=2), operation_id=uuid4(), command=command)
        self.assertEqual(saved["review"]["decisions"]["fields"]["subcategory"]["value"], "Musikkbransjen")

    def test_changed_grant_time_or_office_cannot_be_accepted(self):
        self.start()
        command = self.command()
        for changes in (dict(DEBUG=True), dict(IMPORT_WORKER_ENVIRONMENT="production"),
                        dict(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk + 1)):
            with self.settings(**changes), self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
                review.save(**self.args, command=command, operation_id=uuid4())
        with patch.object(timezone, "now", return_value=timezone.now()+timedelta(hours=3)):
            with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
                review.save(**self.args, command=command, operation_id=uuid4())
        Tenant.objects.filter(pk=self.tenant.pk).update(slug="other")
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(**self.args, command=command, operation_id=uuid4())
        self.assertFalse(ImportReviewRevision.objects.exists())

    def test_failure_in_link_rolls_back_entire_proposal_selection(self):
        self.start()
        command = self.command()
        original = review._write

        def save_until_link(state, run, ordinal, *rest, **kwargs):
            if ordinal == 2:
                raise review.ReviewError("STALE_REVISION")
            return original(state, run, ordinal, *rest, **kwargs)

        with patch.object(review, "_write", side_effect=save_until_link), self.assertRaises(review.ReviewError):
            review.save(**self.args, operation_id=uuid4(), command=command)
        self.assertFalse(ImportReviewRevision.objects.exists())
        self.assertEqual(self.command(), command)


@override_settings(
    **fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
    CONTACT_WRITER_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, STRUCTURED_PLACE_PUBLIC_ENABLED=True,
    IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class CardCountTests(TransactionTestCase):
    create = cards.CardTests.create
    ready = cards.CardTests.ready
    setUp = cards.CardTests.setUp
    prepare = cards.CardTests.prepare

    def test_single_place_and_inline_contact_do_not_raise_a_phantom_choice(self):
        scope = self.prepare(3)
        individual = review_queue.page(**scope)
        self.assertGreater(sum(r["problem_count"] for r in individual["rows"]), 0)
        self.assertEqual([r["problem_count"] for r in review_queue.page(**scope, cards=True)["rows"]], [0, 0, 0])
        with patch("crm.services.import_v2.profile_places.permitted", return_value=False):
            self.assertEqual([r["problem_count"] for r in review_queue.page(**scope, cards=True)["rows"]], [1, 0, 0])
        self.assertEqual(review_queue.page(**scope), individual)
