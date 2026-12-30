"""Only synthetic contacts. Check the exact selected value through review and completion."""
from itertools import product
from uuid import uuid4

from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from crm import test_import_completion, test_import_v2_start
from crm.models import ImportModelOffer, Organization, OrganizationPerson, Person, TenantMembership
from crm.services import contact_public, contact_writes
from crm.services.import_v2 import completion, jobs, review


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
)
class LinkReviewTests(TransactionTestCase):
    create = test_import_completion.CompletionTests.create
    setUp = test_import_completion.CompletionTests.setUp
    ready = test_import_completion.CompletionTests.ready

    def start(self, *, existing=False, published=True, status=None, title="Manager", role=None):
        actor = {"actor_source_id": "a", "name": self.actors[0].name if existing else "Synthetic club"}
        if not existing:
            actor["is_published"] = str(published).lower()
        name = self.person.full_name if existing else "Demo Person"
        _, self.scope = self.ready({
            "AKTØRER": [actor],
            "PERSONER": [dict(person_source_id="p", full_name=name, contact_source_id=key,
                              contact_type=kind, contact_value=value) for key, kind, value in [
                                  ("mail-a", "EMAIL", "alpha@example.invalid"), ("mail-b", "EMAIL", "beta@example.invalid"),
                                  ("tel", "PHONE", "+12025550106")]],
            "KOBLINGER": [dict(link_source_id="l", actor_source_id="a", person_source_id="p",
                               contact_source_id=key, title=title or "", role=role or "", status=status or "")
                          for key in ["mail-a", "tel"]],
        })
        self.scope.pop("ordinal")
        self.revisions = [0, 0, 0]

    def detail(self, i=2):
        return review.detail(**self.scope, ordinal=i)

    def save(self, i, **command):
        row = review.save(**self.scope, ordinal=i, command=command, expected_revision=self.revisions[i],
                          operation_id=uuid4())
        self.revisions[i] = row["committed_revision"]
        return row

    def select(self, i, target):
        match = next(item for item in self.detail(i)["matches"] if item["id"] == target.pk)
        return self.save(i, type="IDENTITY", mode="EXISTING", target_id=target.pk, target_stamp=match["stamp"])

    def card_preview(self, ordinal=0):
        return review.detail(**self.scope, ordinal=ordinal, card=True)["card"]["contacts"][0]["link"]["link_preview"]

    def test_trial_card_reprojects_every_channel_combination_after_actor_receipt(self):
        self.start(published=False)
        ImportModelOffer.objects.create(run_id=self.detail()["analysis_id"], ordinal=0,
                                        grant="z"*64, expires_at=timezone.now(), status="EXPIRED")
        before = [contact_public.target_people(actor) for actor in self.actors]
        email, phone = "alpha@example.invalid", "+12025550106"
        keys = {c["value"]: c["key"] for c in self.card_preview()["channels"]}
        for mail, tel in product((False, True), repeat=2):
            self.save(2, type="LINK_CHANNEL", key=keys[email], public=mail)
            self.save(2, type="LINK_CHANNEL", key=keys[phone], public=tel)
            selected = [v for v, show in [(email, mail), (phone, tel)] if show]
            for active, person in product((False, True), repeat=2):
                self.save(2, type="FIELD", field="status", mode="VALUE", value="ACTIVE" if active else "INACTIVE")
                self.save(2, type="FIELD", field="publish_person", mode="VALUE", value=person)
                for published in (False, True):
                    with self.subTest(published=published, active=active, person=person, mail=mail, tel=tel):
                        receipt = review.save(**self.scope, ordinal=0, card=True, operation_id=uuid4(),
                                              expected_revision=self.revisions[0],
                                              command=dict(type="FIELD", field="is_published", mode="VALUE", value=published))
                        self.revisions[0] = receipt["committed_revision"]
                        self.assertTrue(receipt["model_trial"])
                        preview = receipt["card"]["contacts"][0]["link"]["link_preview"]
                        self.assertIsNone(preview["problem"])
                        self.assertEqual(preview["actor_published"], published)
                        self.assertEqual(preview["publish_person"], person)
                        self.assertEqual(preview["status"] == "ACTIVE", active)
                        self.assertCountEqual([v["value"] for v in preview["channels"] if v["selected"]], selected)
                        visible = published and active and person
                        self.assertEqual(preview["visible"], visible)
                        self.assertEqual([v["value"] for v in preview["public_contacts"]], selected if visible else [])
                        self.assertEqual(self.card_preview(), preview)
        card = review.detail(**self.scope, ordinal=0, card=True)["card"]
        saved = self.save(0, type="CARD", action="APPROVE", stamp=card["stamp"], image_revision=card["image_revision"])
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertEqual(self.card_preview(), preview)
        plan = completion.plan(**self.scope)
        self.assertTrue(plan["model_trial"])
        self.assertIsNone(plan["version"])
        self.assertEqual(plan["public_changes"], [])
        with self.assertRaisesMessage(completion.CompletionError, "MODEL_TRIAL_ONLY"):
            completion.finish(**self.scope, operation_id=uuid4(), version="a"*64, public_confirmation=None)
        self.assertFalse(Person.objects.filter(full_name="Demo Person").exists())
        self.assertFalse(Organization.objects.filter(name="Synthetic club").exists())
        self.assertEqual([contact_public.target_people(actor) for actor in self.actors], before)

    def test_shared_person_keeps_independent_preferred_emails_titles_and_public_choices(self):
        _, self.scope = self.ready({
            "AKTØRER": [dict(actor_source_id=key, name=name) for key, name in [("a", "First"), ("b", "Second")]],
            "PERSONER": [dict(person_source_id="p", full_name="Shared Example", contact_type="EMAIL",
                              contact_source_id=key, contact_value=key+"@example.org", contact_primary=primary)
                         for key, primary in [("primary", "true"), ("other", "false")]],
            "KOBLINGER": [dict(link_source_id=key, actor_source_id=key, person_source_id="p", title=title)
                          for key, title in [("a", "Manager"), ("b", "Director")]],
        })
        self.scope.pop("ordinal")
        self.revisions = [0]*5
        first, second = self.card_preview(0), self.card_preview(1)
        for index, preview in enumerate([first, second]):
            self.assertEqual(preview["preferred_keys"], [])
            self.assertEqual([row["value"] for row in preview["channels"] if row["primary"]], ["primary@example.org"])
            self.assertFalse(any(row["selected"] for row in preview["channels"]))
            tokens = {row["value"]: row["key"] for row in preview["channels"]}
            self.save(3+index, type="LINK_EMAIL", keys=[tokens[("primary", "other")[index]+"@example.org"]],
                      expected_stamp=preview["email_stamp"])
        updated = self.card_preview(1)
        self.assertEqual([row["value"] for row in updated["channels"] if row["preferred"]], ["other@example.org"])
        self.assertEqual(updated["title"], "Director")
        for keys in ([c["key"] for c in first["channels"]], []):
            self.save(3, type="LINK_EMAIL", keys=keys, expected_stamp=first["email_stamp"])
            self.assertEqual(self.card_preview(0)["preferred_keys"], keys)
            self.assertEqual(self.card_preview(1), updated)
        self.assertEqual(self.card_preview(0), first)

    def test_hidden_actor_allows_removing_a_public_channel_but_revoked_reviewer_cannot_save(self):
        self.start(existing=True, title=None)
        self.select(0, self.actors[0])
        self.select(1, self.person)
        before = contact_public.target_people(self.actors[0])
        self.save(0, type="FIELD", field="is_published", mode="VALUE", value=False,
                  expected_stamp=self.detail(0)["crm_field_stamps"]["is_published"])
        preview = self.card_preview()
        self.assertFalse(preview["visible"])
        key, = [c["key"] for c in preview["channels"] if c["selected"]]
        self.save(2, type="LINK_CHANNEL", key=key, public=False)
        self.assertFalse(any(c["selected"] for c in self.card_preview()["channels"]))
        TenantMembership.objects.filter(user=self.user, tenant=self.tenant).update(is_active=False)
        with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
            self.save(2, type="LINK_CHANNEL", key=key, public=True)
        self.assertEqual(contact_public.target_people(self.actors[0]), before)

    def finish(self):
        for i in range(len(self.revisions)):
            try:
                self.save(i, type="APPROVE")
            except review.ReviewBlocked as exc:
                self.fail((i, exc.problems))
        plan = completion.plan(**self.scope)
        self.assertIsNotNone(plan["version"])
        result = completion.finish(**self.scope, operation_id=uuid4(), version=plan["version"],
                                   public_confirmation=plan["version"] if plan["public_changes"] else None)
        self.assertEqual(completion.result(**{k: v for k, v in self.scope.items() if k != "revision"}), result)
        return plan, result

    def test_resolve_named_channels_even_when_not_referenced_in_link(self):
        self.start(role="Unused source label")
        preview = self.detail()["link_preview"]
        self.assertEqual((preview["person_name"], preview["actor_name"]), ("Demo Person", "Synthetic club"))
        self.assertFalse(preview["visible"])
        self.assertEqual(preview["status"], "ACTIVE")
        self.assertFalse(any(channel["selected"] for channel in preview["channels"]))
        self.assertEqual(len(preview["channels"]), 3)
        self.save(2, type="FIELD", field="publish_person", mode="VALUE", value=True)
        channel = next(row for row in preview["channels"] if row["value"] == "beta@example.invalid")
        picked = self.save(2, type="LINK_CHANNEL", key=channel["key"], public=True)["link_preview"]
        self.assertEqual([v["value"] for v in picked["public_contacts"]], ["beta@example.invalid"])
        self.assertEqual(picked, self.detail()["link_preview"])
        self.assertFalse(Person.objects.filter(full_name="Demo Person").exists())
        plan, result = self.finish()
        public = next(row for row in plan["public_changes"] if row["kind"] == "person")
        self.assertEqual(public["after"]["public_contacts"], picked["public_contacts"])
        self.assertEqual(result["public_changes"], plan["public_changes"])
        self.assertNotIn("alpha@example.invalid", str(result["public_changes"]))
        actor = Organization.objects.get(name="Synthetic club")
        edge = OrganizationPerson.objects.get(organization=actor)
        self.assertEqual((edge.title, edge.role, edge.status), ("Manager", None, "ACTIVE"))
        for html in (True, False):
            self.assertEqual(contact_public.target_people(actor, html=html)[0]["public_contacts"], picked["public_contacts"])

    def test_existing_inactive_link_and_role_survive_conflicting_source_values(self):
        from crm import test_contact_writes

        ctx = dict(self.ctx, entity_type="person", entity_id=self.person.pk,
                   assignment_id=self.assignment.pk, sharing_domain_id=self.domain.pk)
        actor = self.actors[0]
        contact_writes.write_contact_profile(
            expected_revision=contact_writes.read_contact_profile(**ctx)["revision"],
            operation_id=uuid4(), full_name=self.person.full_name, contact_patch={"action": "KEEP"},
            relation_patch=[test_contact_writes.ContactWriteTests.relation(self, 0, status="INACTIVE")],
            confirmed_public=True, **ctx)
        self.start(existing=True, title=None, role="Different historical label", status="ACTIVE")
        self.select(0, actor)
        self.select(1, self.person)
        self.save(0, type="UNRESOLVED")
        self.assertEqual(self.detail(0)["review"]["status"], "UNRESOLVED")
        preview = self.detail()["link_preview"]
        self.assertTrue(preview["existing"])
        self.assertFalse(preview["visible"])
        self.assertEqual(preview["title"], self.edges[0].title)
        self.assertEqual(preview["status"], "INACTIVE")
        self.assertEqual([r["value"] for r in preview["channels"] if r["selected"]], [self.contacts[0].value])
        plan, result = self.finish()
        self.assertEqual(plan["public_changes"], [])
        self.assertEqual(plan["contact_settings"][0]["status"], "INACTIVE")
        self.assertEqual(result["contact_settings"], plan["contact_settings"])
        self.assertFalse(contact_public.target_people(actor))
        previous = self.edges[0]
        saved = OrganizationPerson.objects.get(pk=previous.pk)
        self.assertEqual((saved.title, saved.role, saved.status), (previous.title, previous.role, "INACTIVE"))

    def test_office_email_is_distinct_from_primary_public_and_other_actor(self):
        self.start(existing=True, title=None)
        self.select(0, self.actors[0])
        self.select(1, self.person)
        current = self.detail()["link_preview"]
        public_before = [contact_public.target_people(actor) for actor in self.actors]
        preferred = next(c for c in current["channels"] if c["value"] == "alpha@example.invalid")
        phone = next(c for c in current["channels"] if c["type"] == "PHONE")
        for key in ("missing", phone["key"]):
            with self.assertRaisesMessage(jobs.DraftError, "CONTACT_CHANNEL_CHANGED"):
                self.save(2, type="LINK_EMAIL", keys=[key], expected_stamp=current["email_stamp"])
        updated = self.save(2, type="LINK_EMAIL", keys=[preferred["key"]], expected_stamp=current["email_stamp"])
        self.assertEqual(updated["link_preview"]["preferred_keys"], [preferred["key"]])
        self.assertFalse(contact_writes.office_emails(dict(self.ctx, sharing_domain_id=self.domain.pk), [self.person.pk]))
        plan, _ = self.finish()
        self.assertEqual(plan["public_changes"], [])
        self.assertEqual([contact_public.target_people(actor) for actor in self.actors], public_before)
        ctx = dict(self.ctx, entity_type="person", entity_id=self.person.pk,
                   assignment_id=self.assignment.pk, sharing_domain_id=self.domain.pk)
        state = contact_writes.read_contact_profile(**ctx)
        self.assertEqual([r["id"] for r in state["contacts"] if r["is_primary"]], [self.contacts[0].pk])
        mail = next(row["id"] for row in state["contacts"] if row["value"] == "alpha@example.invalid")
        self.assertEqual([r["preferred_email_ids"] for r in state["relations"]], [[mail], []])
        self.assertEqual(contact_writes.office_emails(dict(ctx, tenant_id=self.tenant.pk+1), [self.person.pk]), {})

    def test_new_preferred_contact_and_social_links_survive_reopening_without_publication(self):
        self.start(published=False)
        for value in ("javascript:bad", "https://user@example.org/", "bad.website"):
            with self.assertRaisesMessage(jobs.DraftError, "INVALID_REVIEW_COMMAND"):
                self.save(1, type="FIELD", field="website", mode="VALUE", value=value)
        for field, value in (("website", "https://demo.example.org/"), ("instagram_url", "https://www.instagram.com/demo/")):
            self.save(1, type="FIELD", field=field, mode="VALUE", value=value)
        self.save(0, type="FIELD", field="website", mode="VALUE", value="https://club.example.org/")
        self.save(2, type="FIELD", field="publish_person", mode="VALUE", value=True)
        current = self.detail()["link_preview"]
        token = next(c["key"] for c in current["channels"] if c["value"] == "beta@example.invalid")
        self.save(2, type="LINK_EMAIL", keys=[token], expected_stamp=current["email_stamp"])
        picked = self.save(2, type="LINK_CHANNEL", key=token, public=True)["link_preview"]
        self.assertEqual(picked["public_contacts"], [])
        plan, _ = self.finish()
        self.assertEqual(plan["public_changes"], [])
        self.assertEqual(plan["contact_settings"][0]["selected_contacts"],
                         [{"type": "EMAIL", "value": "beta@example.invalid"}])
        actor = Organization.objects.get(name="Synthetic club")
        person = Person.objects.get(full_name="Demo Person")
        self.assertEqual((actor.website_url, actor.instagram_url), ("https://club.example.org/", None))
        self.assertEqual((person.website_url, person.instagram_url),
                         ("https://demo.example.org/", "https://www.instagram.com/demo/"))
        self.assertEqual(contact_public.target_people(actor), [])
        relation = OrganizationPerson.objects.get(person=person, organization=actor)
        preferences = contact_writes.office_emails(dict(self.ctx, sharing_domain_id=self.domain.pk), [person.pk])
        self.assertEqual(preferences[relation.pk], [person.contacts.get(value="beta@example.invalid").pk])

    def test_new_value_invalidates_only_old_choice_and_cannot_silently_become_public(self):
        self.start()
        self.save(2, type="FIELD", field="publish_person", mode="VALUE", value=True)
        before = self.detail()["link_preview"]
        selected = [row for row in before["channels"] if row["type"] == "EMAIL"]
        for row in selected:
            self.save(2, type="LINK_CHANNEL", key=row["key"], public=True)
        self.save(1, type="CONTACT", source_id="mail-a", contact_id=None, mode="USE", kind="EMAIL",
                  value="changed@example.invalid", primary=False, country="", confirmed=True)
        self.assertEqual(self.detail()["link_preview"]["problem"], "CONTACT_CHANNEL_CHANGED")
        with self.assertRaisesMessage(jobs.DraftError, "CONTACT_CHANNEL_CHANGED"):
            self.save(2, type="LINK_CHANNEL", key=selected[0]["key"], public=True)
        fixed = self.save(2, type="LINK_RESET")["link_preview"]
        self.assertIsNone(fixed["problem"])
        self.assertEqual([v["value"] for v in fixed["public_contacts"]], ["beta@example.invalid"])
        plan, result = self.finish()
        self.assertNotIn("changed@example.invalid", str(plan["public_changes"]))
        self.assertNotIn("alpha@example.invalid", str(result["public_changes"]))
