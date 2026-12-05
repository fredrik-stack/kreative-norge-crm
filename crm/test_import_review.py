from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from django.db import DatabaseError, close_old_connections, transaction
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixtures
from crm.models import ImportDraftState, ImportReviewRevision, Organization, Person, OrganizationPerson
from crm.services.import_v2 import analysis, jobs, review, storage
from crm.test_phase6a1_foundation import fixture_bound


@override_settings(
    **fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
)
class ImportReviewTests(TransactionTestCase):
    setUp = fixtures.ImportStartTests.setUp
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def ready(self, rows=None):
        state = self.create(rows)
        analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
        while analysis.run_one():
            pass
        return state, {"job_id": state["id"], "revision": state["revision"], "ordinal": 0, **self.ctx}

    def test_review_only_persists_and_replays_the_candidate_revision(self):
        state, scope = self.ready()
        operation = uuid4()
        saved = review.save(expected_revision=0, operation_id=operation, command={"type": "APPROVE"}, **scope)
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertEqual(saved["review"]["decisions"], {"identity": {"mode": "CREATE"}})
        self.assertEqual(review.save(expected_revision=0, operation_id=operation, command={"type": "APPROVE"}, **scope), saved)
        self.assertTrue(review.read_back(operation_id=operation, **scope)["committed"])
        self.assertFalse(review.read_back(operation_id=uuid4(), **scope)["committed"])
        self.assertEqual(ImportDraftState.objects.get(job_id=state["id"]).revision, state["revision"])
        self.assertEqual(ImportReviewRevision.objects.count(), 1)
        self.assertFalse(Organization.objects.exists() or Person.objects.exists() or OrganizationPerson.objects.exists())
        with self.assertRaisesMessage(review.ReviewError, "OPERATION_CONTENT_CONFLICT"):
            review.save(expected_revision=0, operation_id=operation, command={"type": "UNRESOLVED"}, **scope)
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "UNRESOLVED"}, **scope)
        with self.assertRaises(DatabaseError), transaction.atomic():
            ImportReviewRevision.objects.update(status=ImportReviewRevision.Status.SKIPPED)

    def test_conflicts_use_explicit_choice_blank_is_preserved_and_false_can_be_selected(self):
        _, scope = self.ready({"AKTØRER": [
            {"actor_source_id": "a", "name": "Synthetic actor", "website": "https://first.example.test"},
            {"actor_source_id": "a", "name": "Synthetic actor", "website": "https://second.example.test", "is_published": "false"},
        ]})
        before = review.detail(**scope)
        self.assertEqual(before["review"]["group"], "NEEDS_CHOICE")
        with self.assertRaises(review.ReviewBlocked) as denied:
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertEqual(denied.exception.problems[0]["section"], "sources")
        with self.assertRaises(review.ReviewError):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "FIELD", "field": "email", "mode": "IMPORT", "index": None}, **scope)
        saved = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "FIELD", "field": "website", "mode": "SOURCE_OPTION", "index": 1}, **scope)
        self.assertEqual((saved["review"]["status"], saved["review"]["group"]), ("OPEN", "READY"))
        self.assertIs(saved["candidate"]["fields"]["is_published"], False)
        edit = review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "field": "is_published", "mode": "IMPORT", "index": None}, **scope)
        self.assertEqual(edit["review"]["decisions"]["fields"], {"website": {"mode": "SOURCE_OPTION", "index": 1}, "is_published": {"mode": "IMPORT"}})
        self.assertEqual(ImportReviewRevision.objects.get(revision=1).decisions["fields"], {"website": {"mode": "SOURCE_OPTION", "index": 1}})

    def test_gate_api_no_store_and_source_corruption_fail_closed(self):
        _, scope = self.ready()
        client = APIClient()
        client.force_authenticate(self.user)
        endpoint = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{scope["job_id"]}/review/0/'
        with override_settings(IMPORT_V2_REVIEW_ENABLED=False):
            self.assertEqual(client.get(endpoint, {"revision": scope["revision"]}).status_code, 404)
        response = client.get(endpoint, {"revision": scope["revision"]})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("no-store", response["Cache-Control"])
        with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
            review.detail(**(scope | {"tenant_id": self.tenant.pk + 10_000}))
        source = ImportDraftState.objects.select_related("source").get(job_id=scope["job_id"]).source
        path = storage.file_path(source.storage_key)
        path.write_bytes(b"corrupt")
        with self.assertRaisesMessage(review.ReviewError, "IMPORT_FILE_UNAVAILABLE"):
            review.detail(**scope)

    def test_existing_identity_requires_a_fresh_confirmed_match(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Synthetic actor", org_number="123456785")
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": actor.name, "org_number": actor.org_number}]})
        target = review.detail(**scope)["matches"][0]
        action = {"type": "IDENTITY", "mode": "EXISTING", "target_id": target["id"], "target_stamp": target["stamp"]}
        review.save(expected_revision=0, operation_id=uuid4(), command=action, **scope)
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        actor.name = "Updated synthetic actor"
        actor.save(update_fields=["name"])
        reopened = review.detail(**scope)
        self.assertEqual((reopened["review"]["status"], reopened["review"]["group"]), ("STALE", "NEEDS_CHOICE"))
        self.assertEqual(reopened["matches"], [])

    def test_dependency_choice_resolves_without_writing_profile_or_relation(self):
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": "Synthetic actor"}],
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic person"}],
            "KOBLINGER": [{"link_source_id": "l", "actor_source_id": "a", "person_source_id": "p",
                          "role": "Artist", "status": "ACTIVE", "publish_person": "false"}],
            "STEDER": [{"place_assignment_source_id": "s", "entity_type": "actor", "entity_source_id": "a",
                        "original_place_value": "Vik", "country_code": "NO"}],
        })
        link = scope | {"ordinal": 2}
        dependency = review.detail(**link)["review"]["problems"][0]
        self.assertEqual(dependency["dependency"]["ordinal"], 0)
        self.assertEqual(dependency["section"], "relationships")
        with self.assertRaises(review.ReviewBlocked):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **link)
        for ordinal in (0, 1):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **(scope | {"ordinal": ordinal}))
        saved = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **link)
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertIs(saved["candidate"]["fields"]["publish_person"], False)
        self.assertFalse(Organization.objects.exists() or Person.objects.exists() or OrganizationPerson.objects.exists())
        self.assertIn("PLACE_REQUIRES_CHOICE", {
            item["code"] for item in review.detail(**(scope | {"ordinal": 3}))["review"]["problems"]
        })

    def test_concurrent_fanout_and_rollback_keep_a_single_receipt(self):
        _, scope = self.ready()
        with patch.object(ImportReviewRevision.objects, "create", side_effect=DatabaseError("synthetic rollback")):
            with self.assertRaisesMessage(jobs.DraftError, "WRITE_OUTCOME_REQUIRES_READBACK"):
                review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertFalse(ImportReviewRevision.objects.exists())

        def invoke(operation):
            try:
                return review.save(expected_revision=0, operation_id=operation, command={"type": "UNRESOLVED"}, **scope)["committed_revision"]
            except review.ReviewError as exc:
                return str(exc)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(invoke, (uuid4(), uuid4())))
        self.assertCountEqual(result, [1, "STALE_REVISION"])
        self.assertEqual(ImportReviewRevision.objects.count(), 1)
