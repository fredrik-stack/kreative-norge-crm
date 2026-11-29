from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm.models import ImportAnalysisAttempt as Attempt, ImportAnalysisRun as Run, ImportAnalysisTask as Task
from crm.models import ImportFileSnapshot, Organization, Person, TenantMembership
from crm.services.import_v2 import analysis, jobs, rules, storage
from crm import test_import_v2_start as fixtures


@override_settings(**fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True)
class ImportAnalysisTests(TransactionTestCase):
    setUp = fixtures.ImportStartTests.setUp
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def start(self, state=None, operation=None):
        state = state or self.create()
        return analysis.start(
            job_id=state["id"], expected_revision=state["revision"], operation_id=operation or uuid4(), **self.ctx,
        )

    def race(self, action):
        barrier = Barrier(2)

        def execute():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return action()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as thread_pool:
            futures = [thread_pool.submit(execute) for _ in range(2)]
            return [future.result(timeout=20) for future in futures]

    def test_atomic_concurrent_start_and_claim(self):
        state, operation = self.create(), uuid4()
        first, second = self.race(lambda: self.start(state, operation))
        self.assertEqual(first, second)
        self.assertEqual(Run.objects.count(), 1)
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(sum(value is not None for value in self.race(analysis.claim)), 1)
        self.assertEqual(Attempt.objects.count(), 1)

    def test_read_back_conflict_after_edit_and_no_automatic_restart(self):
        state, operation = self.create(), uuid4()
        result = self.start(state, operation)
        self.assertEqual(analysis.status(job_id=state["id"], operation_id=operation, **self.ctx)["analysis"], result)
        with self.assertRaisesMessage(analysis.AnalysisError, "ANALYSIS_ALREADY_STARTED"):
            self.start(state)
        newer = self.command(state, {"kind": "SETTINGS", "settings": self.choices | {"name": "New name"}})
        with self.assertRaisesMessage(analysis.AnalysisError, "OPERATION_CONTENT_CONFLICT"):
            self.start(newer, operation)
        self.assertEqual(self.start(state, operation)["status"], "STALE")
        self.assertIsNone(analysis.claim())
        self.assertEqual(Run.objects.count(), 1)
        self.assertEqual(Task.objects.get().status, "STOPPED")

    def test_expired_lease_and_foreign_database_cannot_finish(self):
        self.start()
        old = analysis.claim()
        with patch.object(analysis, "database_identity", return_value="postgresql:restored:quarantine"):
            self.assertIsNone(analysis.begin(old))
            self.assertFalse(analysis.finish(old, Attempt.Outcome.SUCCEEDED))
        # Preserve a normal old lease above, then use PostgreSQL's real clock for reclaim.
        from django.db.models.functions import Now
        Task.objects.filter(pk=old.task_id).update(due_at=Now())
        Attempt.objects.filter(token=old.token).update(lease_until=Now())
        self.assertFalse(analysis.finish(old, Attempt.Outcome.SUCCEEDED))
        new = analysis.claim()
        self.assertNotEqual(old.token, new.token)
        self.assertFalse(analysis.finish(old, Attempt.Outcome.SUCCEEDED))
        self.assertTrue(analysis.finish(new, Attempt.Outcome.SUCCEEDED))
        self.assertEqual(list(Attempt.objects.order_by("number").values_list("outcome", flat=True)), ["EXPIRED", "SUCCEEDED"])

    def test_retry_budget_survives_reclaim_and_permanent_failure_stops(self):
        self.start()
        with patch.object(analysis, "RETRY_DELAY", timedelta(0)):
            for _ in range(3):
                self.assertTrue(analysis.finish(analysis.claim(), Attempt.Outcome.RETRY))
            self.assertIsNone(analysis.claim())
        self.assertEqual(Task.objects.get().attempt_count, 3)
        self.assertEqual(Task.objects.get().status, "FAILED")

        self.start()
        self.assertTrue(analysis.finish(analysis.claim(), Attempt.Outcome.PERMANENT_FAILURE))
        self.assertIsNone(analysis.claim())
        self.assertEqual(Attempt.objects.filter(outcome="PERMANENT_FAILURE").count(), 1)

    def test_rule_revision_and_access_are_checked_at_result_commit(self):
        state = self.create()
        self.start(state)
        reserved = analysis.claim()
        self.assertIsNotNone(analysis.begin(reserved))
        self.assertFalse(connection.in_atomic_block)
        self.command(state, {"kind": "RULE", "field": "enrichment", "mode": "REPLACE", "value": "TARGETED"})
        self.assertFalse(analysis.finish(reserved, Attempt.Outcome.SUCCEEDED))
        self.assertEqual(Run.objects.get().stop_code, "STALE")

        self.start()
        reserved = analysis.claim()
        self.assertIsNotNone(analysis.begin(reserved))
        TenantMembership.objects.filter(user=self.user, tenant=self.tenant).update(is_active=False)
        self.assertFalse(analysis.finish(reserved, Attempt.Outcome.SUCCEEDED))
        self.assertTrue(Run.objects.filter(stop_code="ACCESS_REVOKED").exists())
        with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
            analysis.status(job_id=state["id"], **self.ctx)

    def test_source_corruption_denies_start_and_missing_stops_reserved_work(self):
        state = self.create()
        source = ImportFileSnapshot.objects.get(pk=state["source_id"])
        path = storage.file_path(source.storage_key)
        original = path.read_bytes()
        path.write_bytes(b"wrong")
        with self.assertRaisesMessage(analysis.AnalysisError, "IMPORT_FILE_UNAVAILABLE"):
            self.start(state)
        path.write_bytes(original)
        self.start(state)
        reservation = analysis.claim()
        path.unlink()
        self.assertIsNone(analysis.begin(reservation))
        self.assertEqual(Run.objects.get().stop_code, "SOURCE_UNAVAILABLE")

    def test_api_fail_closed_and_read_back_after_response_is_discarded(self):
        state, operation = self.create(), str(uuid4())
        client = APIClient()
        client.force_authenticate(self.user)
        root = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{state['id']}/analysis/"
        with override_settings(IMPORT_V2_ANALYSIS_ENABLED=False):
            self.assertEqual(client.get(root).status_code, 404)
        body = {"operation_id": operation, "expected_revision": state["revision"]}
        first = client.post(root, body, format="json")
        self.assertEqual(first.status_code, 202, first.data)
        self.assertIn("no-store", first["Cache-Control"])
        replay = client.post(root + "read-back/", {"operation_id": operation}, format="json")
        self.assertTrue(replay.json()["committed"])
        self.assertEqual(replay.json()["analysis"], first.json())
        self.assertIn(client.get(root.replace(f"/{self.tenant.pk}/", "/999999/", 1)).status_code, (403, 404))

    def test_effective_basis_and_actual_progress(self):
        for count in (1, 50, 100, 500):
            with self.subTest(count=count):
                state = self.create({"AKTØRER": [
                    {"actor_source_id": str(i), "name": "Synthetic"} for i in range(count)
                ]})
                state = self.command(state, {"kind": "SELECT", "selection": {"scope": "MANUAL", "keys": [state["payload"]["candidates"][0]["key"]]}})
                state = self.command(state, {"kind": "RULE", "field": "category", "mode": "REPLACE", "value": "musikk"})
                self.assertEqual(self.start(state)["waiting"], count)
                run = Run.objects.get(draft__job_id=state["id"])
                self.assertEqual(run.basis_digest, jobs.digest(rules.effective(state["payload"])))
                for _ in range(count):
                    self.assertTrue(analysis.run_one())
                observed = analysis.status(job_id=state["id"], **self.ctx)["analysis"]
                self.assertEqual((observed["completed"], observed["total"], observed["status"]), (count, count, "COMPLETED"))
        self.assertEqual((Organization.objects.count(), Person.objects.count()), (0, 0))

    def test_worker_process_crash_before_and_after_result_commit(self):
        import json
        import os
        import selectors
        import subprocess
        import sys

        state = self.create()
        self.start(state)
        from django.conf import settings
        from django.db.models.functions import Now
        from crm.services.domain_backfill import database_identity

        env = dict(os.environ)
        for name in ("NAME", "USER", "PASSWORD", "HOST", "PORT"):
            env["DB_" + name] = str(connection.settings_dict[name])
        env.update(
            DJANGO_SETTINGS_MODULE="config.settings",
            IMPORT_PRIVATE_ROOT=str(settings.IMPORT_PRIVATE_ROOT),
            IMPORT_V2_ENABLED="true", IMPORT_V2_ANALYSIS_ENABLED="true",
            STRICT_TENANT_ACCESS_ENABLED="true", SHARING_ACCESS_ENABLED="true",
            PYTHONUNBUFFERED="1",
        )
        self.assertTrue(env["DB_NAME"].startswith("test_"))
        child = """
import django, json, signal, sys
django.setup()
from crm.models import ImportAnalysisAttempt as Attempt
from crm.services.import_v2 import analysis
lease = analysis.claim()
assert lease and analysis.begin(lease)
if sys.argv[1] == 'commit':
    assert analysis.finish(lease, Attempt.Outcome.SUCCEEDED)
print(json.dumps({'token':str(lease.token), 'task_id':lease.task_id}), flush=True)
signal.pause()
"""
        def crash(phase):
            process = subprocess.Popen(
                [sys.executable, "-c", child, phase], env=env, stdout=subprocess.PIPE,
            )
            try:
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    self.assertTrue(selector.select(timeout=15), "Worker did not reach the crash boundary")
                return json.loads(process.stdout.readline())
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=10)
                process.stdout.close()

        original = crash("reserve")
        self.assertEqual(Task.objects.get(pk=original["task_id"]).status, "LEASED")
        self.assertEqual(Attempt.objects.get(token=original["token"]).outcome, "LEASED")
        Task.objects.filter(pk=original["task_id"]).update(due_at=Now())
        Attempt.objects.filter(token=original["token"]).update(lease_until=Now())
        completed = crash("commit")
        self.assertNotEqual(original["token"], completed["token"])
        restarted = subprocess.run(
            [sys.executable, "manage.py", "run_import_analysis_worker", "--synthetic",
             "--database-identity", database_identity(), "--once"],
            env=env, capture_output=True, timeout=20,
        )
        self.assertEqual(restarted.returncode, 0, restarted.stderr.decode())
        self.assertEqual(analysis.status(job_id=state["id"], **self.ctx)["analysis"]["completed"], 1)
        self.assertEqual(
            list(Attempt.objects.order_by("number").values_list("outcome", flat=True)),
            ["EXPIRED", "SUCCEEDED"],
        )

    def test_reviewer_reassignment_and_agreement_revocation(self):
        from django.contrib.auth import get_user_model
        from crm.models import SharingAgreementAcceptance, SharingAgreementRevocation

        other = get_user_model().objects.create_user(username="synthetic-analysis-reviewer")
        TenantMembership.objects.create(user=other, tenant=self.tenant, role="redigerer")
        acceptance = SharingAgreementAcceptance.objects.create(
            user=other, agreement=self.agreement, tenant=self.tenant,
        )
        state = self.create()
        self.start(state)
        lease = analysis.claim()
        self.command(state, {"kind": "SETTINGS", "settings": self.choices | {"reviewer_id": other.pk}})
        self.assertFalse(analysis.finish(lease, Attempt.Outcome.SUCCEEDED))

        state = self.create(settings_value=self.choices | {"reviewer_id": other.pk})
        self.start(state)
        fresh_lease = analysis.claim()
        SharingAgreementRevocation.objects.create(acceptance=acceptance, actor=other)
        self.assertIsNone(analysis.begin(fresh_lease))
        self.assertTrue(Run.objects.filter(stop_code="ACCESS_REVOKED").exists())

    def test_tombstoned_source_and_superuser_without_membership(self):
        from django.contrib.auth import get_user_model

        state = self.create()
        self.start(state)
        lease = analysis.claim()
        storage.delete_snapshot(
            snapshot_id=state["source_id"], policy_reference="synthetic-policy",
            approval_reference="synthetic-approval", backup_reference="synthetic-backup",
        )
        self.assertIsNone(analysis.begin(lease))
        self.assertEqual(Run.objects.get().stop_code, "SOURCE_UNAVAILABLE")
        outsider = get_user_model().objects.create_user(username="synthetic-admin", is_superuser=True)
        with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
            analysis.status(job_id=state["id"], user_id=outsider.pk, tenant_id=self.tenant.pk)

    def test_reviewer_identity_and_membership_locked_through_start_and_finish(self):
        from django.contrib.auth import get_user_model
        from django.db import OperationalError, transaction
        from crm.models import SharingAgreementAcceptance

        reviewer = get_user_model().objects.create_user(username="concurrent-analysis-reviewer")
        membership = TenantMembership.objects.create(user=reviewer, tenant=self.tenant, role="redigerer")
        SharingAgreementAcceptance.objects.create(user=reviewer, tenant=self.tenant, agreement=self.agreement)
        state = self.create(settings_value=self.choices | {"reviewer_id": reviewer.pk})
        original = analysis._reviewer_allowed
        checked = []

        def competing_write(model, pk):
            close_old_connections()
            try:
                with transaction.atomic():
                    model.objects.select_for_update(nowait=True).get(pk=pk)
            except OperationalError as exc:
                return exc.__cause__.sqlstate
            finally:
                close_old_connections()
            return None

        def observe(*args):
            original(*args)
            with ThreadPoolExecutor(max_workers=1) as pool:
                for model, pk in ((get_user_model(), reviewer.pk), (TenantMembership, membership.pk)):
                    future = pool.submit(competing_write, model, pk)
                    self.assertEqual(future.result(timeout=5), "55P03")
            checked.append(True)

        with patch.object(analysis, "_reviewer_allowed", side_effect=observe):
            self.start(state)
            lease = analysis.claim()
            self.assertIsNotNone(analysis.begin(lease))
            self.assertTrue(analysis.finish(lease, Attempt.Outcome.SUCCEEDED))
        self.assertEqual(len(checked), 4)
