"""Only generated profiles and local sources. No external services."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.utils import timezone

from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_completion, test_import_v2_start
from crm.models import (Organization, OrganizationPerson, OrganizationPlace, Person, PersonContact,
                        PersonPlace, ImportReviewRevision, ImportCompletion, ImportFileSnapshot)
from crm.services import places
from crm.services.import_v2 import completion, completion_contacts, jobs, review, review_queue, storage


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
    CONTACT_WRITER_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, STRUCTURED_PLACE_PUBLIC_ENABLED=True,
    IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class CardTests(TransactionTestCase):
    create = test_import_completion.CompletionTests.create
    ready = test_import_completion.CompletionTests.ready
    setUp = test_import_completion.CompletionTests.setUp

    def prepare(self, count=1):
        actors = [dict(actor_source_id=f"a{i}", name=f"Prøvescene {i}") for i in range(count)]
        people = [dict(person_source_id=f"p{i}", full_name=f"Prøve Eksempel {i}", contact_type="EMAIL",
                       contact_value=f"scene{i}@example.org") for i in range(count)]
        edges = [dict(link_source_id=f"l{i}", person_source_id=f"p{i}", actor_source_id=f"a{i}",
                      title="Produsent") for i in range(count)]
        sites = [dict(place_assignment_source_id="s0", entity_type="actor", entity_source_id="a0",
                      original_place_value="Alta", kind="MUNICIPALITY", region="Finnmark", country_code="NO")]
        places.create(**self.ctx, sharing_domain_id=self.domain.pk, operation_id=str(uuid4()),
                      manual=dict(name="Alta", country_code="NO", municipality="Alta", locality="",
                                  region="Finnmark", kind="MUNICIPALITY", confirmed=True))
        state, scope = self.ready({"AKTØRER":actors, "PERSONER":people, "KOBLINGER":edges, "STEDER":sites})
        scope.pop("ordinal")
        return scope

    def args(self, scope, i=0, action="APPROVE"):
        row = review.detail(**scope, ordinal=i, card=True)
        card = row["card"]
        return dict(scope, ordinal=i, expected_revision=row["review"]["revision"], card=True,
                    operation_id=uuid4(), command=dict(type="CARD", action=action, stamp=card["stamp"],
                    image_revision=card["image_revision"], **({"reason":"Prøve"} if action=="SKIP" else {})))

    def test_one_click_receipt_and_reopen(self):
        scope = self.prepare()
        args = self.args(scope)
        saved = review.save(**args)
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertEqual(review.save(**args)["committed_revision"], saved["committed_revision"])
        self.assertTrue(review.read_back(**scope, ordinal=0, operation_id=args["operation_id"], card=True)["committed"])
        self.assertEqual(review_queue.page(**scope, cards=True)["reviewed"], 1)
        self.assertFalse(Organization.objects.filter(name="Prøvescene 0").exists())
        plan = completion.plan(**scope)
        self.assertEqual(plan["counts"]["unresolved"], 0)
        self.assertEqual(plan["public_changes"], [])
        done = dict(scope, operation_id=uuid4(), version=plan["version"], public_confirmation=None)
        self.assertEqual(completion.finish(**done), completion.finish(**done))
        actor = Organization.objects.get(name="Prøvescene 0")
        self.assertEqual(OrganizationPlace.objects.get(organization=actor).place.name, "Alta")
        self.assertEqual(OrganizationPerson.objects.get(organization=actor).title, "Produsent")

    def test_no_partial_group_and_changed_member(self):
        scope = self.prepare()
        args = self.args(scope)
        original = review._write
        def fail(state, run, ordinal, *rest, **kwargs):
            if ordinal == 1:
                raise review.ReviewError("STALE_REVISION")
            return original(state, run, ordinal, *rest, **kwargs)
        with patch.object(review, "_write", side_effect=fail), self.assertRaises(review.ReviewError):
            review.save(**args)
        self.assertFalse(ImportReviewRevision.objects.filter(job_id=scope["job_id"]).exists())
        review.save(**scope, ordinal=1, operation_id=uuid4(), expected_revision=0, command=dict(type="UNRESOLVED"))
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(**args)

    def test_omit_public_email_and_keep_private_phone(self):
        from crm.models import OrganizationPersonContactPublication

        person = dict(person_source_id="p", full_name="Demo Eksempel")
        _, scope = self.ready({
            "AKTØRER": [dict(actor_source_id="a", name="Prøvescenen")],
            "PERSONER": [
                dict(person, contact_source_id="C723", contact_type="EMAIL", contact_value="demo@example.org"),
                dict(person, contact_source_id="C724", contact_type="PHONE", contact_value="+12025550101"),
            ],
            "KOBLINGER": [dict(link_source_id="l", actor_source_id="a", person_source_id="p",
                               contact_source_id="C723", publish_contact="true")],
        })
        scope.pop("ordinal")
        omit = dict(type="CONTACT", source_id="C723", contact_id=None, mode="OMIT", kind="EMAIL",
                    value="", country="", primary=False, confirmed=True)
        review.save(**scope, ordinal=1, operation_id=uuid4(), expected_revision=0, command=omit)
        preview = review.detail(**scope, ordinal=0, card=True)["card"]["contacts"][0]["link"]["link_preview"]
        self.assertEqual(preview["problem"], "CONTACT_CHANNEL_UNAVAILABLE")
        request, = preview["omitted_publications"]
        self.assertEqual(request["value"], "demo@example.org")
        self.assertNotEqual(request["key"], "C723")
        link = dict(scope, ordinal=2, expected_revision=0)
        with self.assertRaisesMessage(jobs.DraftError, "CONTACT_CHANNEL_CHANGED"):
            review.save(**link, operation_id=uuid4(), command=dict(type="LINK_DISMISS", key="C723"))
        dismiss = dict(type="LINK_DISMISS", key=request["key"])
        review.save(**scope, ordinal=1, operation_id=uuid4(), expected_revision=1,
                    command=dict(type="CONTACT_CLEAR", key="source:C723"))
        with self.assertRaisesMessage(jobs.DraftError, "CONTACT_CHANNEL_CHANGED"):
            review.save(**link, operation_id=uuid4(), command=dismiss)
        review.save(**scope, ordinal=1, operation_id=uuid4(), expected_revision=2, command=omit)
        result = review.save(**link, operation_id=uuid4(), command=dismiss)
        self.assertIsNone(result["link_preview"]["problem"])
        self.assertEqual(result["link_preview"]["omitted_publications"], [])
        review.save(**self.args(scope))
        plan = completion.plan(**scope)
        self.assertEqual(plan["public_changes"], [])
        completion.finish(**scope, operation_id=uuid4(), version=plan["version"], public_confirmation=None)
        edge = OrganizationPerson.objects.get(organization__name="Prøvescenen")
        self.assertEqual(PersonContact.objects.get(person_id=edge.person_id).type, "PHONE")
        self.assertFalse(OrganizationPersonContactPublication.objects.filter(organization_person=edge).exists())

    def test_group_before_filter_and_page(self):
        scope = self.prepare(26)
        self.assertEqual(review_queue.page(**scope, cards=True)["total"], 26)
        for member in (51, 77):
            page = review_queue.page(**scope, cards=True, locate=member)
            self.assertEqual(page["focus"], 25)
            self.assertIn(25, [row["ordinal"] for row in page["rows"]])
        self.assertEqual(review_queue.page(**scope, cards=True, locate=78)["focus"], 0)
        rows = review_queue.page(**scope, cards=True, query="Eksempel 25")
        self.assertEqual([r["ordinal"] for r in rows["rows"]], [25])
        review.save(**self.args(scope, 25, "SKIP"))
        self.assertEqual(review_queue.page(**scope, cards=True, filter_name="NOT_REVIEWED")["total"], 25)
