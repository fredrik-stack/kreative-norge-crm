"""Tag rules must survive the entire pipeline without erasing other CRM choices."""
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_completion, test_import_v2_start
from crm.models import Person, PersonTenantAssignment, Tag, Tenant, TenantMembership
from crm.services import shared_editorial_tags as tags
from crm.services.import_v2 import analysis, completion, jobs, review, review_queue
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
)
class TagPreservationTests(TransactionTestCase):
    create = test_import_completion.CompletionTests.create
    setUp = test_import_completion.CompletionTests.setUp
    fields = ("editorial_tags", "internal_tags")

    def before_contact_mapping(self):
        if self._testMethodName == "test_attach_existing_from_other_office_keeps_shared_and_private_tags":
            self.other = fixture_bound(Tenant, name="Andre", slug="andre", sharing_domain=self.domain)
            TenantMembership.objects.create(user=self.user, tenant=self.other, role="redigerer", is_active=True)
            self.person = fixture_bound(Person, tenant=self.other, sharing_domain=self.domain, full_name="Annen person")
            self.assignment = fixture_assignment(PersonTenantAssignment, person=self.person, tenant=self.other)
        if self._testMethodName == "test_add_does_not_restore_a_deleted_migrated_tag":
            from crm.services import editorial_tag_mapping
            from crm.services.domain_backfill import database_identity
            source = Tag.objects.create(tenant=self.tenant, name="Historisk", slug="historisk")
            self.person.tags.add(source)
            approval = dict(approval_reference="SYNTHETIC",
                            domain=dict(id=self.domain.pk, slug=self.domain.slug, name=self.domain.name),
                            tenants=[dict(id=self.tenant.pk, slug=self.tenant.slug, name=self.tenant.name)],
                            sources=[dict(id=source.pk, tenant_id=self.tenant.pk, name=source.name, slug=source.slug,
                                          target="historical")])
            ctx = dict(environment="synthetic", expected_database=database_identity(),
                       operator_id=self.user.pk, code_baseline="b"*40)
            # This fixture starts before the simulated transition to shared tags.
            with override_settings(STRICT_TENANT_ACCESS_ENABLED=False):
                report = editorial_tag_mapping.dry_run(approval, **ctx)
                editorial_tag_mapping.apply_mapping(approval=approval, expected_digest=report["plan"]["digest"],
                                                    batch_id="synthetic", **ctx)

    def seed(self, names, actor=False):
        base = dict(self.ctx, sharing_domain_id=self.domain.pk,
                    tenant_id=self.tenant.pk if actor else self.person.tenant_id)
        self.tag_ids = {name: tags.create_shared_tag(**base, name=name) for name in (*names, "Ny")}
        self.where = dict(**base, entity_type="organization" if actor else "person",
                          entity_id=self.actors[0].pk if actor else self.person.pk,
                          assignment_id=self.actors[0].tenant_assignments.get().pk if actor else self.assignment.pk)
        self.write(names)
        return self.read()

    def write(self, names):
        tags.write_profile_tags(**self.where, expected_revision=tags.read_profile_tags(**self.where)["revision"],
                                operation_id=str(uuid4()), shared_ids=[self.tag_ids[name] for name in names],
                                internal_names=list(names))

    def read(self):
        result = tags.read_profile_tags(**self.where)
        return {k: {r["name"]: r["id"] for r in result[k]} for k in ("shared", "internal")}

    def start(self, mode, values, source=None, next_rule=None):
        if self.where["entity_type"] == "person":
            rows = {"PERSONER": [dict(person_source_id="p", full_name=self.person.full_name, **(source or {}))]}
        else:
            rows = {"AKTØRER": [dict(actor_source_id="a", name=self.actors[0].name, **(source or {}))]}
        state = self.create(rows)
        self.scope = dict(self.ctx, job_id=state["id"])
        for index, (mode, values) in enumerate([(mode, values), *([next_rule] if next_rule else [])]):
            if not mode:
                continue
            if index:
                state = jobs.update(**self.scope, expected_revision=state["revision"], operation_id=uuid4(),
                                    action=dict(kind="SELECT", selection=dict(scope="TYPE", type="person")))
            for field in self.fields:
                state = jobs.update(**self.scope, expected_revision=state["revision"], operation_id=uuid4(),
                                    action=dict(kind="RULE", field=field, mode=mode, value=values))
        analysis.start(**self.scope, expected_revision=state["revision"], operation_id=uuid4())
        while analysis.run_one():
            pass
        self.scope["revision"] = state["revision"]
        self.detail = review.detail(**self.scope, ordinal=0)
        match, = self.detail["matches"]
        self.save(type="IDENTITY", mode="EXISTING", target_id=match["id"], target_stamp=match["stamp"])

    def save(self, **command):
        self.detail = review.save(**self.scope, ordinal=0, operation_id=uuid4(), command=command,
                                  expected_revision=self.detail["review"]["revision"])

    def field(self, name, mode="IMPORT", **params):
        if mode != "VALUE":
            params["index"] = None
        self.save(type="FIELD", field=name, mode=mode, expected_stamp=self.detail["crm_field_stamps"].get(name), **params)

    def finish(self):
        self.save(type="APPROVE")
        plan = completion.plan(**self.scope)
        self.assertIsNotNone(plan["version"])
        self.assertNotIn("internal_tags", str(plan["public_changes"]))
        confirmation = plan["version"] if plan["public_changes"] else None
        completion.finish(**self.scope, version=plan["version"], public_confirmation=confirmation, operation_id=uuid4())
        return plan

    def test_remove_absent_name_cannot_delete_untouched_tags(self):
        before = self.seed(["Behold, hele navnet"])
        self.start("REMOVE", ["Annet"])
        self.finish()
        self.assertEqual(self.read(), before)

    def test_remove_only_requested_name_and_keep_existing_ids(self):
        before = self.seed(["Behold, hele navnet", "Fjern"])
        self.start("REMOVE", ["Fjern"])
        for name in self.fields:
            self.assertEqual(self.detail["candidate"]["fields"][name], ["Behold, hele navnet"])
            self.field(name)
        self.finish()
        self.assertEqual(self.read(), {k: {"Behold, hele navnet": v["Behold, hele navnet"]} for k, v in before.items()})

    def test_add_combines_existing_tags_and_explicit_new_name(self):
        before = self.seed(["Behold, hele navnet"])
        self.start("ADD", ["Ny"])
        for name in self.fields:
            self.assertCountEqual(self.detail["candidate"]["fields"][name], ["Behold, hele navnet", "Ny"])
            self.field(name)
        self.finish()
        for kind, saved in self.read().items():
            self.assertEqual(set(saved), {"Behold, hele navnet", "Ny"})
            self.assertEqual(saved["Behold, hele navnet"], before[kind]["Behold, hele navnet"])

    def test_removing_last_tags_needs_explicit_confirmation_for_each_type(self):
        self.seed(["Siste"])
        self.start("REMOVE", ["Siste"])
        self.assertEqual({p["field"] for p in self.detail["review"]["problems"]
                          if p["code"] == "TAG_CLEAR_REQUIRES_CONFIRMATION"}, set(self.fields))
        with self.assertRaises(review.ReviewBlocked):
            self.save(type="APPROVE")
        self.assertEqual(review_queue.page(**self.scope)["rows"][0]["group"], "NEEDS_CHOICE")
        for name in self.fields:
            self.field(name, "VALUE", value=[], confirm_clear=True)
        self.finish()
        self.assertEqual(self.read(), {"shared": {}, "internal": {}})

    def test_manual_empty_draft_cannot_implicitly_clear_and_keep_is_reversible(self):
        before = self.seed(["Siste"])
        self.start(None, None)
        for name in self.fields:
            self.field(name, "VALUE", value=[])
        with self.assertRaises(review.ReviewBlocked):
            self.save(type="APPROVE")
        for name in self.fields:
            self.field(name, "KEEP")
        self.finish()
        self.assertEqual(self.read(), before)

    def test_actor_keeps_unselected_ids_in_public_preview_and_save(self):
        before = self.seed(["Behold", "Fjern"], actor=True)
        self.start("REMOVE", ["Fjern"])
        for name in self.fields:
            self.field(name)
        plan = self.finish()
        self.assertEqual(plan["public_changes"][0]["after"]["editorial_tags"], ["Behold"])
        self.assertEqual(self.read(), {k: {"Behold": v["Behold"]} for k, v in before.items()})

    def test_old_confirmation_does_not_apply_to_subsequent_crm_tags(self):
        self.seed(["Siste"])
        self.start("REMOVE", ["Siste"])
        self.field("internal_tags", "VALUE", value=[], confirm_clear=True)
        self.write(["Siste", "Ny"])
        with self.assertRaisesRegex(jobs.DraftError, "STALE_REVISION"):
            self.field("editorial_tags", "VALUE", value=[], confirm_clear=True)
        with self.assertRaises(review.ReviewBlocked) as caught:
            self.save(type="APPROVE")
        self.assertIn("CRM_FIELD_CONTEXT_CHANGED", {p["code"] for p in caught.exception.problems})
        self.assertEqual(set(self.read()["internal"]), {"Ny", "Siste"})

    def test_ordered_rules_keep_source_list_syntax_and_replacement_discards_old_base(self):
        self.seed(["Tidligere"])
        self.start("REPLACE", ["Ny", "Tidligere"], source={k: "Kilde;Etikett" for k in self.fields},
                   next_rule=("REMOVE", ["Tidligere"]))
        for name in self.fields:
            self.assertEqual(self.detail["candidate"]["fields"][name], ["Ny"])
            self.field(name)
        self.finish()
        for saved in self.read().values():
            self.assertEqual(set(saved), {"Ny"})

    def test_add_does_not_restore_a_deleted_migrated_tag(self):
        self.seed(["Behold"])
        self.assertTrue(self.person.tags.filter(name="Historisk").exists())
        self.start("ADD", ["Ny"])
        for name in self.fields:
            self.assertCountEqual(self.detail["candidate"]["fields"][name], ["Behold", "Ny"])
            self.field(name)
        self.finish()
        self.assertEqual(set(self.read()["shared"]), {"Behold", "Ny"})
        self.assertTrue(self.person.tags.filter(name="Historisk").exists())

    def test_attach_existing_from_other_office_keeps_shared_and_private_tags(self):
        before = self.seed(["Behold"])
        self.start("ADD", ["Ny"])
        self.assertIsNone(self.detail["matches"][0]["profile"])
        self.assertNotIn("Behold", str(self.detail["candidate"]["fields"]))
        self.field("editorial_tags")
        with self.assertRaises(review.ReviewBlocked):
            self.save(type="APPROVE")
        self.field("editorial_tags", "KEEP")
        self.finish()
        self.assertEqual(self.read(), before)
