"""Synthetic owner trial, no paid workers, network or real CRM rows."""
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.db import connection
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from crm import test_import_cards as cards, test_import_model_trial as trial, test_import_v2_start as fixture
from crm.models import Category, ImportModelOffer, ImportReviewRevision, Organization, OrganizationTenantAssignment, Tenant
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound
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
                           description=proposed(trial.TEXT, urls=[trial.URL, trial.URL + "/program"]),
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

    def test_omitted_text_can_be_explicitly_reselected_with_current_independent_channel(self):
        self.fields["instagram_url"] = proposed("https://instagram.com/scene")
        self.file.unlink()
        self.configure()
        self.start()
        before = self.command(["facebook_url", "instagram_url"])
        review.save(**self.args, operation_id=uuid4(),
                    command=dict(type="FIELD", field="facebook_url", mode="KEEP", index=None))
        after = review.detail(**self.card_scope)
        self.assertEqual(after["review"]["decisions"]["fields"]["facebook_url"]["mode"], "KEEP")
        for key in ("instagram_url", "facebook_url"):
            self.assertIn(key, after["card"]["research"]["fields"])
        args = dict(self.args, expected_revision=1)
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(**args, operation_id=uuid4(), command=before)
        saved = review.save(**args, operation_id=uuid4(), command=self.command(["facebook_url", "instagram_url"]))
        for key in ("instagram_url", "facebook_url"):
            field = saved["review"]["decisions"]["fields"][key]
            self.assertEqual(field["value"], self.fields[key]["value"])
            self.assertEqual(field["model_urls"], [trial.URL])

    def test_keep_after_autosave_does_not_erase_other_channel_or_reinstate_email(self):
        self.start()
        for rev, command in enumerate([dict(mode="VALUE", value="test@example.org"), dict(mode="KEEP", index=None)]):
            review.save(**dict(self.args, expected_revision=rev), operation_id=uuid4(),
                        command=dict(type="FIELD", field="email", **command))
        saved = review.save(**dict(self.args, expected_revision=2), operation_id=uuid4(),
                            command=self.command(["facebook_url"]))
        self.assertEqual(saved["review"]["decisions"]["fields"]["email"], {"mode":"KEEP"})
        self.assertEqual(saved["review"]["decisions"]["fields"]["facebook_url"]["model_source"], "MODEL")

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

    def existing(self, website):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name=trial.NAME,
                              is_published=True, website_url=website)
        fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        category, _ = Category.objects.get_or_create(slug="musikk", defaults={"name": "Musikk"})
        actor.categories.add(category)
        self.start()
        hit, = review.detail(**self.card_scope)["matches"]
        review.save(**self.args, operation_id=uuid4(), command=dict(type="IDENTITY", mode="EXISTING",
                    target_id=hit["id"], target_stamp=hit["stamp"]))
        return actor

    def test_published_profile_parent_allows_supported_child_and_keeps_category(self):
        actor = self.existing(trial.URL + "/")
        card = review.detail(**self.card_scope)
        fields = card["card"]["research"]["fields"]
        self.assertNotIn("category", fields)
        self.assertIn("subcategory", fields)
        saved = review.save(**dict(self.args, expected_revision=1), operation_id=uuid4(),
                            command=self.command(["subcategory"]))
        selected = saved["review"]["decisions"]["fields"]
        self.assertNotIn("category", selected)
        self.assertEqual(selected["subcategory"]["value"], "Konsertarrangører")
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertEqual(list(actor.categories.values_list("slug", flat=True)), ["musikk"])
        self.assertFalse(actor.subcategories.exists())

    def test_same_host_different_profile_branch_blocks_proposal(self):
        self.existing(trial.URL + "-annen")
        self.assertNotIn("research", review.detail(**self.card_scope)["card"])

    def test_required_website_cannot_be_confirmed_with_a_sibling_url(self):
        self.file.unlink()
        self.configure(actors=[dict(self.actor, require_website=True)])
        self.start()
        self.assertNotIn("research", review.detail(**self.card_scope)["card"])
        for rev, url in enumerate([trial.URL + "-annen", trial.URL]):
            review.save(**dict(self.args, expected_revision=rev), operation_id=uuid4(),
                        command=dict(type="FIELD", field="website", mode="VALUE", value=url))
            self.assertEqual("research" in review.detail(**self.card_scope)["card"], url == trial.URL)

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
                            dict(description=proposed(trial.TEXT, urls=[trial.URL + "-annen"])),
                            dict(description=proposed(trial.TEXT, urls=[trial.URL + "/../annen"])),
                            dict(description=proposed(trial.TEXT, urls=["https://scene.example.org/"])),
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
        needs = review_queue.page(**scope, cards=True, filter_name="NEEDS_CHOICE")
        self.assertEqual(needs["total"], 0)
        self.assertEqual(needs["candidate_groups"], {"READY":3, "NEEDS_CHOICE":0, "BLOCKED":0, "SKIPPED":0})
        with patch("crm.services.import_v2.profile_places.permitted", return_value=False):
            needs = review_queue.page(**scope, cards=True, filter_name="NEEDS_CHOICE")
            self.assertEqual(needs["total"], 1)
            self.assertEqual(needs["candidate_groups"]["NEEDS_CHOICE"], 1)
            self.assertEqual(needs["rows"][0]["group"], "NEEDS_CHOICE")
            self.assertEqual([r["problem_count"] for r in review_queue.page(**scope, cards=True)["rows"]], [1, 0, 0])
        self.assertEqual(review_queue.page(**scope), individual)

    def test_omitted_public_channel_moves_card_to_needs_choice(self):
        _, scope = self.ready({
            "AKTØRER": [dict(actor_source_id="a", name="Testscene")],
            "PERSONER": [dict(person_source_id="p", full_name="Test Eksempel", contact_source_id="c",
                               contact_type="EMAIL", contact_value="test@example.org")],
            "KOBLINGER": [dict(link_source_id="l", person_source_id="p", actor_source_id="a",
                               contact_source_id="c", publish_contact="true")],
        })
        scope.pop("ordinal")
        before = review_queue.page(**scope, cards=True, filter_name="NEEDS_CHOICE")
        self.assertEqual(before["total"], 0)
        omit = dict(type="CONTACT", source_id="c", contact_id=None, mode="OMIT", kind="EMAIL",
                    value="", country="", primary=False, confirmed=True)
        review.save(**scope, ordinal=1, operation_id=uuid4(), expected_revision=0, command=omit)
        detail = review.detail(**scope, ordinal=0, card=True)
        link = detail["card"]["contacts"][0]["link"]
        self.assertEqual(link["link_preview"]["problem"], "CONTACT_CHANNEL_UNAVAILABLE")
        page = review_queue.page(**scope, cards=True, filter_name="NEEDS_CHOICE")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["candidate_groups"]["NEEDS_CHOICE"], 1)
        self.assertEqual(page["rows"][0]["problem_count"],
                         sum(p["severity"] != "ADVISORY" for p in link["review"]["problems"]))

    def test_filter_precedes_paging_with_constant_queries_for_distinct_places_and_links(self):
        counts = []
        for size in (2, 52):
            _, scope = self.ready({
                "AKTØRER": [dict(actor_source_id=f"a{i}", name=f"Scene {i}") for i in range(size)],
                "PERSONER": [dict(person_source_id=f"p{i}", full_name=f"Person {i}") for i in range(size)],
                "KOBLINGER": [dict(link_source_id=f"l{i}", person_source_id=f"p{i}", actor_source_id=f"a{i}")
                               for i in range(size)],
                "STEDER": [dict(place_assignment_source_id=f"s{i}", entity_type="actor", entity_source_id=f"a{i}",
                                original_place_value=f"Ukjent {i}", country_code="NO") for i in range(1, size)],
            })
            scope.pop("ordinal")
            with CaptureQueriesContext(connection) as queries:
                page = review_queue.page(**scope, cards=True, filter_name="NEEDS_CHOICE")
            counts.append(len(queries))
            self.assertEqual(page["total"], size - 1)
            self.assertEqual(page["candidate_groups"]["READY"], 1)
            self.assertEqual(page["candidate_groups"]["NEEDS_CHOICE"], size - 1)
            self.assertEqual(page["rows"][0]["ordinal"], 1)
            if size > 50:
                self.assertEqual(page["next_offset"], 50)
                last = review_queue.page(**scope, cards=True, filter_name="NEEDS_CHOICE", offset=50)
                self.assertEqual([row["ordinal"] for row in last["rows"]], [51])
        self.assertEqual(counts[0], counts[1])
