from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, DatabaseError, InterfaceError, transaction
from django.test import TransactionTestCase

from crm.models import (EditorialTagMappingBatch, LegacyEditorialTagMapping, SharedEditorialTag,
                        SharedOrganizationTag, SharedPersonTag, Tag)
from crm.services import editorial_tag_mapping as mapping
from crm import test_shared_editorial_tags as fixtures


class EditorialTagExtensionTests(TransactionTestCase):
    legacy = fixtures.EditorialTagTests.legacy
    plan = fixtures.EditorialTagTests.plan

    def setUp(self):
        fixtures.EditorialTagTests.setUp(self)
        self.original = fixtures.EditorialTagTests.apply(self)["receipt"]
        self.approval = deepcopy(self.approval)
        self.approval["approval_reference"] = "SYNTHETIC EXPLICIT EXTENSION"
        self.options = dict(self.ctx, extend_batch="synthetic-copy")

    def additions(self):
        for index in range(14):
            tag = Tag.objects.create(tenant=self.tenants[index % 2], name=f"Extra {index}", slug=f"extra-{index}")
            self.approval["sources"].append(dict(id=tag.pk, tenant_id=tag.tenant_id, name=tag.name,
                                                  slug=tag.slug, target=f"extra-{index}"))
            self.orgs[index].tags.add(tag)
        # Also exercise new links to old concepts, across both model types.
        for index in range(24):
            self.orgs[index].tags.add(self.sources[32+index])
        for index in range(9):
            self.people[index].tags.add(self.sources[32+index])

    def preview(self):
        return mapping.dry_run(self.approval, **self.options)

    def extend(self, plan):
        return mapping.apply_mapping(approval=self.approval, expected_digest=plan["plan"]["digest"],
                                     batch_id="synthetic-extension", **self.options)

    def assert_blocked(self, code):
        report = self.preview()
        self.assertEqual(report["state"], "BLOCKED")
        self.assertIn(code, mapping.public_report(report)["blocker_codes"])
        with self.assertRaisesMessage(CommandError, "BLOCKED_PLAN"):
            self.extend(report)
        self.assertEqual(EditorialTagMappingBatch.objects.count(), 1)

    def test_approved_14_sources_and_47_links_only_preserving_previous_rows(self):
        self.additions()
        self.people[0].internal_tags.add(self.private)
        before = self.legacy()
        targets = (LegacyEditorialTagMapping, SharedEditorialTag, SharedOrganizationTag, SharedPersonTag)
        rows = [list(model.objects.order_by("pk").values()) for model in targets]
        self.assertEqual(self.plan()["state"], "BLOCKED")
        report = self.preview()
        self.assertEqual(report["state"], "READY", report["plan"]["blockers"])
        self.assertEqual(report["writes"], 0)
        summary = report["plan"]["summary"]
        self.assertEqual([summary[key] for key in ("new_sources","new_concepts","new_actor_links","new_person_links")],
                         [14, 14, 38, 9])
        self.assertEqual(self.legacy(), before)
        self.assertNotIn("SYNTHETIC", json.dumps(mapping.public_report(report)))
        result = self.extend(report)
        self.assertTrue(result["targets_match"] and result["source_matches"])
        self.assertEqual(self.extend(report), result)
        self.assertEqual(self.legacy(), before)
        self.assertEqual(EditorialTagMappingBatch.objects.count(), 2)
        self.assertEqual(EditorialTagMappingBatch.objects.get(batch_id="synthetic-copy").receipt, self.original)
        for model, old, count in zip(targets, rows, (76,72,115,35)):
            self.assertEqual(model.objects.count(), count)
            self.assertEqual(list(model.objects.order_by("pk").values()[:len(old)]), old)
        with connection.cursor() as cursor:
            cursor.execute("SELECT crm_tag_cutover_ready(%s)", [self.domain.pk])
            self.assertIs(cursor.fetchone()[0], True)
        with self.assertRaisesMessage(CommandError, "REQUEST_CONFLICT"):
            mapping.apply_mapping(approval=self.approval, expected_digest=report["plan"]["digest"],
                                  batch_id="synthetic-extension", **self.ctx)

    def test_explicit_approval_and_exact_previous_scope_required(self):
        self.assert_blocked("NO_ADDITIONS")
        self.additions()
        approved = deepcopy(self.approval)
        self.approval["approval_reference"] = self.original["plan"]["approval"]["approval_reference"]
        self.assert_blocked("NEW_APPROVAL_REQUIRED")
        self.approval = deepcopy(approved)
        self.approval["sources"].pop()
        self.assert_blocked("UNAPPROVED_DOMAIN_SOURCE")
        self.approval = deepcopy(approved)
        self.approval["sources"][12]["target"] = "unexpected"
        self.assert_blocked("PREVIOUS_APPROVAL_CHANGED")
        self.approval = deepcopy(approved)
        self.orgs[0].tags.remove(self.sources[0])
        self.assert_blocked("PREVIOUS_SOURCE_LINK_MISSING")
        self.orgs[0].tags.add(self.sources[0])
        self.orgs[0].tags.add(self.sources[1])
        self.assert_blocked("PROFILE_TAG_SCOPE")
        self.options["extend_batch"] = "absent"
        with self.assertRaisesMessage(CommandError, "BASE_UNKNOWN"):
            self.preview()

    def test_extra_and_missing_targets_are_not_repaired(self):
        self.additions()
        extra = SharedOrganizationTag.objects.create(
            organization=self.orgs[0],tag=LegacyEditorialTagMapping.objects.get(source=self.sources[16]).target)
        self.assert_blocked("EXTRA_TARGET_LINK")
        extra.delete()
        SharedOrganizationTag.objects.first().delete()
        self.assert_blocked("PREVIOUS_TARGETS_CHANGED")

    def test_links_only_and_lost_acknowledgement_readback(self):
        self.people[2].tags.add(self.sources[14])
        p = self.preview()
        self.assertEqual(p["plan"]["summary"]["new_sources"], 0)
        self.assertEqual(p["plan"]["summary"]["new_person_links"], 1)
        commit = connection._commit

        def lost():
            commit()
            raise InterfaceError("synthetic lost acknowledgement")

        with patch.object(connection, "_commit", side_effect=lost):
            with self.assertRaisesMessage(CommandError, "REQUIRES_READ_BACK"):
                self.extend(p)
        result = mapping.read_batch(environment=self.ctx["environment"], expected_database=self.ctx["expected_database"],
                                    operator_id=self.user.pk, batch_id="synthetic-extension")
        self.assertTrue(result["targets_match"] and result["source_matches"])
        self.assertEqual(self.extend(p), result)
        self.assertEqual(LegacyEditorialTagMapping.objects.count(), 62)
        self.assertEqual(SharedPersonTag.objects.count(), 27)

    def test_stale_and_injected_failures_preserve_baseline(self):
        self.additions()
        p = self.preview()
        self.people[3].tags.add(self.sources[17])
        with self.assertRaisesMessage(CommandError, "STALE_PLAN"):
            self.extend(p)
        fresh = self.preview()
        with patch.object(LegacyEditorialTagMapping.objects, "create", side_effect=DatabaseError("synthetic")):
            with self.assertRaisesMessage(CommandError, "READ_BACK"):
                self.extend(fresh)
        self.assertEqual(mapping.target_state(self.domain.pk), self.original["targets"])
        self.assertEqual(EditorialTagMappingBatch.objects.count(), 1)

    def test_wait_for_previous_writer_and_replan(self):
        self.additions()
        p = self.preview()
        with transaction.atomic():
            self.people[3].tags.add(self.sources[17])
            thread, errors = fixtures.EditorialTagTests.thread(self, lambda:self.extend(p))
            fixtures.EditorialTagTests._wait_for_lock_waiter(self)
        thread.join(10)
        self.assertFalse(thread.is_alive())
        self.assertEqual([str(e) for e in errors], ["TAG_MAPPING_STALE_PLAN"])
        self.assertEqual(mapping.target_state(self.domain.pk), self.original["targets"])

    def test_explicit_new_source_may_point_to_identical_approved_concept(self):
        tag = Tag.objects.create(tenant=self.tenants[1], name=self.sources[12].name, slug=self.sources[12].slug)
        self.approval["sources"].append(dict(id=tag.pk, tenant_id=tag.tenant_id, name=tag.name,
                                              slug=tag.slug, target=self.approval["sources"][12]["target"]))
        self.people[1].tags.add(tag)
        plan = self.preview()
        self.assertEqual(plan["plan"]["summary"]["new_concepts"], 0)
        self.assertTrue(self.extend(plan)["targets_match"])
        self.assertEqual(SharedEditorialTag.objects.count(), 58)
        self.assertEqual(LegacyEditorialTagMapping.objects.get(source=tag).target_id,
                         LegacyEditorialTagMapping.objects.get(source=self.sources[12]).target_id)

    def test_cli_explicit_extension_and_private_plan(self):
        self.additions()
        with tempfile.TemporaryDirectory() as tmp:
            approval, plan, receipt = [Path(tmp) / name for name in ("approval","plan","receipt")]
            approval.write_text(json.dumps(self.approval))
            options = dict(self.options, approval=str(approval))
            out = StringIO()
            call_command("map_legacy_editorial_tags", **options, plan_path=str(plan), stdout=out)
            public = json.loads(out.getvalue())
            self.assertEqual(public["state"], "READY")
            self.assertNotIn("sources", public)
            self.assertEqual(json.loads(plan.read_text())["plan"]["extension"]["batch_id"], "synthetic-copy")
            call_command("map_legacy_editorial_tags", **options, apply=True, expected_digest=public["plan_digest"],
                         batch_id="synthetic-extension", receipt_path=str(receipt), stdout=StringIO())
            self.assertTrue(json.loads(receipt.read_text())["targets_match"])
