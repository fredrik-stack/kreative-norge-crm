from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, override_settings

from crm.management.commands import run_import_analysis_worker as worker

PIN = "postgresql:42:example"


@override_settings(
    DEBUG=False, PUBLIC_SITE_ORIGIN="https://staging.northernsound.no",
    IMPORT_WORKER_ENVIRONMENT="staging", IMPORT_WORKER_DATABASE_IDENTITY=PIN,
    IMPORT_V2_ENABLED=True, IMPORT_V2_ANALYSIS_ENABLED=True,
    STRICT_TENANT_ACCESS_ENABLED=True, SHARING_ACCESS_ENABLED=True,
)
class WorkerRuntimeTests(SimpleTestCase):
    def run_worker(self, *args):
        call_command("run_import_analysis_worker", *args, "--database-identity", PIN, "--once")

    def test_wrong_environment_or_database_never_claims(self):
        with patch.object(worker, "database_identity", return_value=PIN), patch.object(worker.analysis, "run_one") as claim:
            for changed in (
                {"IMPORT_WORKER_DATABASE_IDENTITY": "another"}, {"IMPORT_WORKER_ENVIRONMENT": "production"},
                {"PUBLIC_SITE_ORIGIN": "https://example.org"}, {"DEBUG": True}, {"IMPORT_V2_ENABLED": False},
            ):
                with self.subTest(changed=changed), self.settings(**changed), self.assertRaises(CommandError):
                    self.run_worker("--staging")
            with self.assertRaises(CommandError):
                self.run_worker("--synthetic")
            with patch.object(worker, "database_identity", return_value="restored"), self.assertRaises(CommandError):
                self.run_worker("--staging")
            claim.assert_not_called()

    def test_runtime_requires_private_mount_and_rechecks_database(self):
        with (patch.object(worker, "database_identity", return_value=PIN) as ident,
              patch.object(worker.analysis, "run_one") as claim,
              patch.object(worker.transient_image, "root") as root):
            root.side_effect = worker.transient_image.ImagePreparationError("unavailable")
            with self.assertRaises(CommandError):
                self.run_worker("--staging")
            root.side_effect = None
            ident.side_effect = [PIN, "restored"]
            with self.assertRaises(CommandError):
                self.run_worker("--staging")
            claim.assert_not_called()

    def test_heartbeat_only_after_successful_iteration(self):
        with (patch.object(worker, "database_identity", return_value=PIN),
              patch.object(worker.model_trial, "sweep"),
              patch.object(worker.analysis, "run_one") as claim,
              patch.object(worker.transient_image, "root") as root):
            claim.side_effect = worker.DatabaseError()
            with self.assertRaises(CommandError):
                self.run_worker("--staging")
            heartbeat = root.return_value.__truediv__.return_value
            heartbeat.unlink.assert_called_once_with(missing_ok=True)
            heartbeat.touch.assert_not_called()
            claim.side_effect = None
            self.run_worker("--staging")
            heartbeat.touch.assert_called_once_with(mode=0o600)
