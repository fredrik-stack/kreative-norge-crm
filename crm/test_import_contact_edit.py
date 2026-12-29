"""Isolated phone and email edits in Import. Only synthetic profiles."""
from copy import deepcopy
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_completion, test_import_v2_start
from crm.models import Person, PersonContact, OrganizationPerson, OrganizationPersonContactPublication
from crm.services.import_v2 import completion, jobs, review, review_choices


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True, IMPORT_V2_IMAGE_NETWORK_ENABLED=False,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class ContactEditTests(TransactionTestCase):
    create = test_import_completion.CompletionTests.create
    ready = test_import_completion.CompletionTests.ready
    setUp = test_import_completion.CompletionTests.setUp

    def group(self):
        _, scope = self.ready({
            "AKTØRER": [dict(actor_source_id="a", name="Prøvescene Sør")],
            "PERSONER": [dict(person_source_id="p", full_name="Eksempel Sør",
                              contact_source_id="e", contact_type="EMAIL", contact_value="test@example.org")],
            "KOBLINGER": [dict(link_source_id="l", actor_source_id="a", person_source_id="p", title="Vert")],
        })
        scope.pop("ordinal")
        return scope

    def phone(self, **attrs):
        return dict(type="CONTACT", mode="USE", source_id=None, contact_id=None, value="41234567",
                    draft_key="new:" + uuid4().hex, kind="PHONE", country="NO", primary=False) | attrs

    def test_repeat_change_after_lost_response_then_single_group_approval(self):
        scope = self.group()
        phone = self.phone()
        write = dict(scope, ordinal=1, expected_revision=0, command=phone, operation_id=uuid4())
        first = review.save(**write)
        read_back = review.read_back(**scope, ordinal=1, operation_id=write["operation_id"])
        self.assertTrue(read_back["committed"])
        self.assertEqual(read_back["review"], review.save(**write)["review"])
        self.assertEqual(first["committed_revision"], 1)
        old_card = review.detail(**scope, ordinal=0, card=True)["card"]
        second = review.save(**scope, ordinal=1, expected_revision=1, operation_id=uuid4(),
                             command=phone | dict(value="+12025550107", country=""))
        self.assertEqual(list(second["review"]["decisions"]["contacts"]), [phone["draft_key"]])
        self.assertFalse(Person.objects.filter(full_name="Eksempel Sør").exists())
        approve = dict(type="CARD", action="APPROVE", stamp=old_card["stamp"], image_revision=old_card["image_revision"])
        with self.assertRaisesMessage(jobs.DraftError, "STALE_REVISION"):
            review.save(**scope, ordinal=0, expected_revision=0, operation_id=uuid4(), command=approve)
        card = review.detail(**scope, ordinal=0, card=True)["card"]
        channels = card["contacts"][0]["link"]["link_preview"]["channels"]
        self.assertCountEqual([row["value"] for row in channels], ["test@example.org", "+12025550107"])
        approved = dict(scope, ordinal=0, expected_revision=0, operation_id=uuid4(),
                        command=approve | dict(stamp=card["stamp"]))
        self.assertEqual(review.save(**approved)["committed_revision"], review.save(**approved)["committed_revision"])
        self.assertFalse(Person.objects.filter(full_name="Eksempel Sør").exists())
        plan = completion.plan(**scope)
        self.assertEqual(plan["public_changes"], [])
        completion.finish(**scope, version=plan["version"], operation_id=uuid4(), public_confirmation=None)
        person = Person.objects.get(full_name="Eksempel Sør")
        self.assertCountEqual(PersonContact.objects.filter(person=person).values_list("value", flat=True),
                              ["test@example.org", "+12025550107"])
        edge = OrganizationPerson.objects.get(person=person)
        self.assertFalse(OrganizationPersonContactPublication.objects.filter(organization_person=edge).exists())

    def test_invalid_edit_and_foreign_keys_cannot_replace_contacts(self):
        scope = self.group()
        for changes in (dict(draft_key="source:e"), dict(draft_key="existing:1"), dict(draft_key="new:"+"0"*64),
                        dict(country=""), dict(country="ZZ"), dict(value="wrong"), dict(kind="EMAIL"),
                        dict(primary="true"), dict(confirmed=False)):
            with self.subTest(changes=changes), self.assertRaises(jobs.DraftError):
                review.save(**scope, ordinal=1, command=self.phone(**changes), expected_revision=0, operation_id=uuid4())
        self.assertEqual(review.detail(**scope, ordinal=1)["review"]["revision"], 0)

    def test_original_saved_key_and_source_corrections_are_preserved(self):
        scope = self.group()
        legacy = self.phone(confirmed=True)
        legacy.pop("draft_key")
        first = review.save(**scope, ordinal=1, command=legacy, expected_revision=0, operation_id=uuid4())
        key, = first["review"]["decisions"]["contacts"]
        updated = self.phone(draft_key=key, value="41234568")
        saved = review.save(**scope, ordinal=1, command=updated, expected_revision=1, operation_id=uuid4())
        self.assertEqual(list(saved["review"]["decisions"]["contacts"]), [key])
        source = dict(type="CONTACT", mode="OMIT", source_id="e", contact_id=None, value="", kind="EMAIL",
                      country="", primary=False, confirmed=True)
        saved = review.save(**scope, ordinal=1, command=source, expected_revision=2, operation_id=uuid4())
        candidate = saved["candidate"]
        original = deepcopy(candidate)
        fresh = review_choices.match_candidate(candidate, saved["review"]["decisions"])
        self.assertEqual(candidate, original)
        self.assertEqual([row["contact_value"] for row in fresh["contacts"]], ["41234568"])

    def test_remove_requires_current_contact_explicit_choice_and_no_public_use(self):
        _, scope = self.ready({"PERSONER": [dict(person_source_id="p", full_name=self.person.full_name)]})
        target = next(row for row in review.detail(**scope)["matches"] if row["id"] == self.person.pk)
        selected = review.save(**scope, expected_revision=0, operation_id=uuid4(),
                               command=dict(type="IDENTITY", mode="EXISTING", target_id=target["id"],
                                            target_stamp=target["stamp"]))
        contact = selected["existing_contacts"][0]
        removal = dict(type="CONTACT", mode="REMOVE", source_id=None, contact_id=contact["id"], kind="EMAIL",
                       expected_stamp=contact["stamp"], value="", country="", primary=False)
        for changes, code in (({}, "INVALID_REVIEW_COMMAND"), (dict(remove_confirmed=False), "INVALID_REVIEW_COMMAND"),
                              (dict(remove_confirmed=True, expected_stamp="stale"), "STALE_REVISION"),
                              (dict(remove_confirmed=True, contact_id=0), "STALE_REVISION"),
                              (dict(remove_confirmed=True), "CONTACT_IN_USE")):
            with self.subTest(code=code), self.assertRaises(jobs.DraftError) as denied:
                review.save(**scope, expected_revision=1, operation_id=uuid4(), command=removal | changes)
            self.assertEqual(str(denied.exception), code)
        self.assertEqual(review.detail(**scope)["review"]["revision"], 1)
        self.assertTrue(OrganizationPersonContactPublication.objects.filter(contact_id=contact["id"]).exists())
