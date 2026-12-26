import json
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixture
from crm.models import ImportFileSnapshot, ImportJob, TenantMembership
from crm.services.import_v2 import jobs, schema, sheets, sources, storage

CLIENT = "1234-synthetic.apps.googleusercontent.com"


def copy(*tabs):
    return json.dumps({"version": 1, "sheets": [{"title": name, "values": rows} for name, rows in tabs]},
                      ensure_ascii=False).encode()


@override_settings(**fixture.FLAGS, IMPORT_GOOGLE_CLIENT_ID=CLIENT)
class SheetsTests(TransactionTestCase):
    setUp = fixture.ImportStartTests.setUp
    create = fixture.ImportStartTests.create
    command = fixture.ImportStartTests.command

    def test_web_upload_then_reopen_and_map_without_oauth(self):
        api = APIClient()
        api.force_authenticate(self.user)
        base = f"/api/tenants/{self.tenant.pk}/import-v2/"
        self.assertEqual(api.get(base + "context/").data["google_client_id"], CLIENT)
        op = str(uuid4())
        content = copy(("Øst '26", [["Navn", "Kode"], [], ["Duo", "0007"]]))
        response = api.post(base + "jobs/", {
            "operation_id": op, "format": "GOOGLE_SHEET", "branch": "CUSTOM",
            "target_tenant_id": str(self.tenant.pk), "settings": json.dumps(self.choices),
            "file": SimpleUploadedFile("copy.json", content, content_type="application/json"),
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        state = response.data
        self.assertEqual(state["source_format"], "GOOGLE_SHEET")
        job = ImportJob.objects.get(pk=state["id"])
        self.assertEqual(job.source_type, ImportJob.SourceType.GOOGLE_SHEET)
        source = ImportFileSnapshot.objects.get(job=job)
        self.assertEqual(storage.read(source), content)
        self.assertEqual(source.source["origin"], "GOOGLE_SHEET")
        with override_settings(IMPORT_GOOGLE_CLIENT_ID=""):
            replay = self.create(operation_id=op, content=content, format="GOOGLE_SHEET", branch="CUSTOM")
            self.assertEqual(replay["id"], job.pk)
            details = api.get(base + f'jobs/{job.pk}/source/').data
            self.assertEqual(details["sheets"]["Øst '26"]["rows_count"], 1)
            mapped = self.command(state, {"kind": "MAPPING", "mapping": {
                "Øst '26": {"entities": {"AKTØRER": {"name": "Navn", "actor_source_id": "Kode"}},
                            "ignored": [], "deferred": []}}})
            item = mapped["payload"]["candidates"][0]
            self.assertEqual((item["source_id"], item["refs"][0]["row"]), ("0007", 3))
            with self.assertRaisesMessage(jobs.DraftError, "GOOGLE_SHEETS_UNAVAILABLE"):
                self.create(content=content, format="GOOGLE_SHEET", branch="CUSTOM")
        TenantMembership.objects.filter(user=self.user).update(is_active=False)
        self.assertEqual(api.get(base + f'jobs/{job.pk}/source/').status_code, 403)

    def test_recognize_only_exact_package_and_no_implicit_refresh(self):
        rows = [(name, [fields]) for name, fields in schema.SHEETS.items()]
        rows[0][1].append(["a", "Stage"])
        content = copy(*rows)
        op = uuid4()
        opts = dict(format="GOOGLE_SHEET", operation_id=op)
        with self.assertRaisesMessage(jobs.DraftError, "SHEETS_BRANCH_CHANGED"):
            self.create(**opts, content=content, branch="CUSTOM")
        state = self.create(**opts, content=content)
        self.assertTrue(state["payload"]["mapping_complete"])
        self.assertEqual(self.create(**opts, content=content)["id"], state["id"])
        rows[0][1][1][1] = "Changed"
        with self.assertRaisesMessage(jobs.DraftError, "OPERATION_CONTENT_CONFLICT"):
            self.create(**opts, content=copy(*rows))
        self.assertEqual(ImportFileSnapshot.objects.count(), 1)
        self.assertEqual(jobs.read(job_id=state["id"], **self.ctx)["payload"]["candidates"][0]["fields"]["name"], "Stage")

    def test_invalid_or_secret_shaped_configuration_and_unknown_copy_metadata(self):
        with override_settings(IMPORT_GOOGLE_CLIENT_ID="not-a-client-id"):
            self.assertEqual(sheets.client_id(), "")
        tab = ("A", [["Header"], ["value"]])
        for invalid in (copy(tab, tab), copy(("A", [["Header"], [True]])), copy(("A", [["a", "a"]])),
                        copy(("A", [["a"]])), copy(("A", [["a"], ["x" * 8001]])),
                        b'{"sheets":[],"sheets":[],"version":1}', b'{"version":1,"sheets":[],"token":"no"}'):
            with self.assertRaises(sources.SourceError):
                sheets.inspect_copy(invalid)
        self.assertFalse(ImportJob.objects.exists())
