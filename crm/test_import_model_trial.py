"""Closed synthetic contracts. No external service, customer material or credentials."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import hashlib
import json
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock, patch
from uuid import uuid4

from django.db import IntegrityError, close_old_connections
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixture
from crm.services.import_v2 import analysis, jobs, model_rates, review, rules, search_selection, transient_image

MINI = "gpt-5.4-mini-2026-03-17"
NAME = "Prøvescenen"
TEXT = "Prøvescenen arrangerer konserter og driver en lokal musikkscene."
URL = "https://scene.example.org/om-oss"


def actor(**kwargs):
    return dict(ordinal=0, name=NAME, url=URL, provenance="INDEPENDENT_PUBLIC_BUSINESS",
                require_website=False, excerpts=[TEXT]) | kwargs


def completed(index="E1", reason="SUPPORTED", **extra):
    return dict(status="completed", model=MINI, service_tier="default",
                output=[dict(type="message", role="assistant", status="completed",
                             content=[dict(type="output_text", text=json.dumps(
                                 dict(excerpt_id=index, reason=reason) | extra))])],
                usage=dict(input_tokens=300, output_tokens=50))


@override_settings(
    **fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True, BRAVE_SHARED_BUDGET_ENABLED=False,
    PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", IMPORT_WORKER_ENVIRONMENT="staging",
    IMPORT_MODEL_SCOPE="STAGING_JOB", IMPORT_MODEL_TASKS="EXCERPT,IDENTITY",
    IMPORT_MODEL_ID=MINI, IMPORT_MODEL_TARIFF=model_rates.tariff(MINI),
    DEBUG=False,
)
class ModelTrialTests(TransactionTestCase):
    # Owner job IDs 69 and 73 are unconditionally out of scope.
    reset_sequences = True
    create = fixture.ImportStartTests.create

    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance.legacy_allowed", return_value=True))
        fixture.ImportStartTests.setUp(self)
        self.enterContext(patch.object(transient_image, "root", return_value=Path(self.tmp.name)))
        self.choices["enrichment"] = "EXTENDED"
        state = self.create({"AKTØRER": [dict(actor_source_id="a", name=NAME, internal_tags="Privatnotat"),
                                         dict(actor_source_id="b", name="Test Deltaker")],
                             "PERSONER": [dict(person_source_id="p", full_name="Test Deltaker")]})
        self.scope = dict(self.ctx, job_id=state["id"])
        self.args = dict(self.scope, revision=state["revision"], expected_revision=0, ordinal=0)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{state['id']}/"
        self.file = Path(self.tmp.name) / "sources.json"
        now = timezone.now()
        fixture.Tenant.objects.filter(pk=self.tenant.pk).update(slug="musikkontoretnord")
        self.enterContext(override_settings(IMPORT_MODEL_STAGING_JOB_ID=str(self.scope["job_id"])))
        self.identity = dict(fields=dict(website="https://scene.example.org/"), evidence=TEXT)
        self.manifest = dict(self.scope, revision=state["revision"], basis=jobs.digest(rules.effective(state["payload"])),
                             issued_at=now.isoformat(), expires_at=(now + timedelta(hours=2)).isoformat(),
                             actors=[actor(identity=[self.identity])], tasks=["EXCERPT", "IDENTITY"])
        self.configure()

    def configure(self, **changes):
        self.file.write_bytes(json.dumps(self.manifest | changes).encode())
        self.file.chmod(0o600)
        self.enterContext(override_settings(IMPORT_MODEL_MANIFEST=str(self.file),
                                            IMPORT_MODEL_SHA256=hashlib.sha256(self.file.read_bytes()).hexdigest()))

    def start(self, selected=True, *, ordinals=None):
        overview = search_selection.preview(**self.scope)
        grant = None
        if selected:
            grant = dict(basis=overview["basis"], ordinals=[],
                         model=dict(basis=overview["model"]["basis"], ordinals=[0] if ordinals is None else ordinals))
            if overview["model"].get("verified_context"):
                grant["model"]["verified_context"] = True
        analysis.start(**self.scope, expected_revision=self.args["revision"], operation_id=uuid4(), selection=grant)
        while analysis.run_one(provider_runner=Mock(side_effect=AssertionError("unapproved analysis traffic"))):
            pass

    def queue(self):
        return search_selection.dispatch(**self.args, purpose="MODEL")

    def poll(self):
        response = self.client.get(self.base + "review/0/model/", {key: self.args[key] for key in ("revision", "expected_revision")})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def save(self, command):
        saved = review.save(**self.args, operation_id=uuid4(), command=command)
        self.args["expected_revision"] += 1
        return saved["review"]

    def test_manifest_is_scoped_and_separate_from_brave(self):
        preview = search_selection.preview(**self.scope)
        self.assertFalse(preview["brave_available"])
        self.assertEqual(preview["model"]["ordinals"], [0])
        self.assertEqual(preview["model"]["model_id"], MINI)
        self.assertNotIn(TEXT, str(preview))
        for changes in (dict(user_id=self.user.pk+1), dict(tenant_id=self.tenant.pk+1), dict(revision=99),
                        dict(job_id=69), dict(basis="stale"), dict(tasks=["IMAGE"]),
                        dict(expires_at=(timezone.now()+timedelta(days=2)).isoformat())):
            self.configure(**changes)
            self.assertFalse(search_selection.preview(**self.scope)["available"], changes)
        for invalid in (dict(ordinal=1, name="Test Deltaker"), dict(ordinal=2, name="Test Deltaker"),
                        dict(name="Annen virksomhet"), dict(provenance="BRAVE"), dict(brave_id=1),
                        dict(url="https://search.brave.com/"), dict(excerpts=["Prøvescenen eies av Ola Nordmann."]),
                        dict(excerpts=["Kontakt post@example.org"]), dict(excerpts=["Ring 123 45 678"]),
                        dict(excerpts=["Test Deltaker driver scenen."]), dict(excerpts=["Privatnotat"]),
                        dict(excerpts=["Kjøp billett til kveldens konsert."]), dict(excerpts=["x"*401])):
            self.configure(actors=[actor(identity=[self.identity], **invalid)])
            self.assertFalse(search_selection.preview(**self.scope)["available"], invalid)

    def test_no_silent_approval_or_client_expansion(self):
        preview = search_selection.preview(**self.scope)
        for ordinals in [[0, 1], [False], [0, 0]]:
            with self.assertRaises(jobs.DraftError):
                analysis.start(**self.scope, expected_revision=self.args["revision"], operation_id=uuid4(),
                               selection=dict(basis=preview["basis"], ordinals=[],
                                              model=dict(basis=preview["model"]["basis"], ordinals=ordinals)))
        self.start(selected=False)
        self.assertEqual(search_selection.Selection.objects.get().ordinals, [])
        with self.assertRaises(review.ReviewError):
            self.queue()

    def test_ordinary_worker_with_mocked_socket_and_no_secret_file(self):
        from django.core.management import call_command
        from crm.management.commands import run_import_analysis_worker as worker
        from crm.services.import_v2 import model_provider
        self.start()
        self.queue()
        pin = "postgresql:42:synthetic"
        with (self.settings(IMPORT_WORKER_DATABASE_IDENTITY=pin),
              patch.object(worker, "database_identity", return_value=pin),
              patch.object(worker.transient_image, "sweep"),
              patch.object(model_provider, "credential", return_value="synthetic"),
              patch.object(model_provider.http.client, "HTTPSConnection") as connect):
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(completed(identity_id="I1", identity_reason="SUPPORTED")).encode()
            call_command("run_import_analysis_worker", "--staging", "--database-identity", pin, "--once")
            connect.return_value.request.assert_called_once()
        self.assertEqual(self.poll()["status"], "FOUND")

    def test_no_charge_without_secret_or_without_shared_seat(self):
        from crm.models import ImportModelBudget
        from crm.services.import_v2 import model_provider, model_trial
        self.start()
        self.queue()
        with patch.object(analysis, "_provider_seat", return_value=False):
            self.worker(completed()).assert_not_called()
        self.assertEqual(self.poll()["status"], "PENDING")
        with (patch.object(model_provider, "credential", return_value=None),
              patch.object(model_provider, "send") as send):
            model_trial.run_one()
            send.assert_not_called()
        self.assertEqual(self.poll()["status"], "UNAVAILABLE")
        self.assertFalse(ImportModelBudget.objects.exists())

    def worker(self, response=None, *, effect=None):
        from crm.services.import_v2 import model_provider, model_trial
        with (patch.object(model_provider, "credential", return_value="synthetic"),
              patch.object(model_provider, "send", return_value=response, side_effect=effect) as send):
            model_trial.run_one()
        return send

    def test_reopen_keeps_one_server_selected_proposal_and_does_not_change_analysis(self):
        from crm.models import ImportModelBudget
        self.start()
        frozen = list(analysis.Result.objects.order_by("pk").values())
        self.assertEqual(self.poll()["status"], "NO_BASIS")
        self.assertEqual(self.queue()["status"], "PENDING")
        self.assertEqual(self.queue()["status"], "PENDING")
        self.assertFalse(ImportModelBudget.objects.exists())
        send = self.worker(completed(identity_id=None, identity_reason="AMBIGUOUS"))
        send.assert_called_once()
        body = json.loads(send.call_args.args[0])
        self.assertIn(TEXT, body["input"])
        self.assertNotIn("Privatnotat", body["input"])
        self.assertNotIn("Test Deltaker", body["input"])
        self.assertNotIn("tenant", body["input"])
        self.assertEqual(body["tools"], [])
        self.assertFalse(body["store"])
        self.assertEqual(body["max_output_tokens"], 4096)
        self.assertTrue(body["text"]["format"]["strict"])
        poll = self.poll()
        self.assertEqual(poll["status"], "FOUND")
        self.assertEqual(self.queue(), poll)
        source, = poll["sources"]
        self.assertEqual(source["fields"], {"description": TEXT})
        self.assertEqual(source["url"], URL)
        cmd = dict(type="MODEL_SOURCE", field="description", source_id=source["id"])
        for changes in (dict(source_id=123456), dict(field="email"), dict(value="fritt"), dict(expected_stamp="endret")):
            with self.assertRaises(jobs.DraftError):
                self.save(cmd | changes)
        self.assertEqual(self.save(cmd)["decisions"]["fields"]["description"]["value"], TEXT)
        self.assertEqual(self.queue(), poll)
        self.worker().assert_not_called()
        self.assertEqual(list(analysis.Result.objects.order_by("pk").values()), frozen)
        budget = ImportModelBudget.objects.get()
        self.assertEqual((budget.calls, budget.reserved, budget.confirmed, budget.accounted), (1, 22932, 1, 450))

    def test_late_confirmed_site_unlocks_once_and_changing_it_invalidates_choice(self):
        self.configure(actors=[actor(require_website=True, identity=[self.identity])])
        self.start()
        self.assertEqual(self.queue()["status"], "NO_BASIS")
        self.worker().assert_not_called()
        website = dict(type="FIELD", field="website", mode="VALUE", value="https://scene.example.org/")
        self.save(website)
        self.assertEqual(self.queue()["status"], "PENDING")
        self.worker(completed(identity_id=None, identity_reason="AMBIGUOUS")).assert_called_once()
        source, = self.poll()["sources"]
        self.save(dict(type="MODEL_SOURCE", field="description", source_id=source["id"]))
        updated = self.save(website | dict(value="https://different.example.org/"))
        self.assertIn("REVIEW_SOURCE_STALE", [p["code"] for p in updated["problems"]])
        self.assertEqual(self.queue()["status"], "STALE")
        self.worker().assert_not_called()

    def test_only_selected_field_keeps_its_trusted_source_after_cleanup(self):
        from crm.models import ImportModelOffer
        from crm.services.import_v2 import model_trial
        self.start()
        self.queue()
        self.worker(completed(identity_id="I1", identity_reason="SUPPORTED"))
        description, website = self.poll()["sources"]
        command = dict(type="MODEL_SOURCE", field="description", source_id=description["id"])
        with self.assertRaises(jobs.DraftError):
            self.save(command | {"model_url": "https://changed.example.org/"})
        self.save(command)
        ImportModelOffer.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        model_trial.sweep()
        with self.settings(IMPORT_MODEL_SCOPE="", IMPORT_MODEL_MANIFEST=""):
            detail = review.detail(**self.scope, revision=self.args["revision"], ordinal=0)
        fields = detail["review"]["decisions"]["fields"]
        self.assertEqual(set(fields), {"description"})
        self.assertEqual(fields["description"]["model_url"], URL)
        self.assertEqual(set(fields["description"]), {"mode", "value", "model_id", "model_url", "model_context"})
        with self.assertRaises(jobs.DraftError):
            self.save(dict(type="MODEL_SOURCE", field="website", source_id=website["id"]))

    def test_discard_inflight_review_change(self):
        self.start()
        self.queue()

        def edit(*_args):
            self.save(dict(type="UNRESOLVED"))
            return completed()

        self.worker(effect=edit).assert_called_once()
        self.assertEqual(self.poll()["status"], "STALE")
        self.worker().assert_not_called()

    def test_discard_inflight_manifest_swap(self):
        self.start()
        self.queue()

        def swap(*_args):
            self.configure(actors=[actor(excerpts=["Annen tekst."], identity=[self.identity])])
            return completed()

        self.worker(effect=swap).assert_called_once()
        self.assertEqual(self.poll()["status"], "STALE")
        self.assertFalse(self.poll()["sources"])

    def test_unknown_response_consumes_one_full_reservation_without_retry(self):
        from crm.models import ImportModelBudget
        self.start()
        self.queue()
        self.worker(None).assert_called_once()
        self.assertEqual(self.queue()["status"], "UNAVAILABLE")
        self.worker(completed()).assert_not_called()
        budget = ImportModelBudget.objects.get()
        self.assertEqual((budget.calls, budget.accounted, budget.confirmed), (1, 22932, 0))

    def test_all_approved_tasks_share_one_call_and_only_valid_catalogue_pairs(self):
        from crm.models import ImportModelBudget
        tasks = ["EXCERPT", "IDENTITY", "CATEGORY"]
        self.enterContext(override_settings(IMPORT_MODEL_TASKS=",".join(tasks)))
        identity = dict(fields=dict(website="https://scene.example.org/", instagram_url="https://www.instagram.com/scene/",
                                    org_number="974760673"), evidence="Prøvescenen driver konsertscenen.")
        category = dict(category="musikk", subcategory="Konsertarrangører")
        entry = actor(identity=[identity], categories=[category])
        for bad in (dict(categories=[category | dict(category="film")]),
                    dict(identity=[identity | dict(fields=dict(instagram_url="https://www.instagram.com/reel/film"))]),
                    dict(identity=[identity | dict(fields=dict(website="https://ukjent.example.org/"))]),
                    dict(identity=[identity | dict(fields=dict(internal_tags=["test"]))])):
            self.configure(tasks=tasks, actors=[entry | bad])
            self.assertFalse(search_selection.preview(**self.scope)["available"])
        self.configure(tasks=tasks, actors=[entry])
        self.start()
        self.queue()
        sent = self.worker(completed(identity_id="I1", identity_reason="SUPPORTED",
                                    category_id="C1", category_reason="SUPPORTED"))
        sent.assert_called_once()
        result = self.poll()
        self.assertEqual(result["tasks"], dict.fromkeys(tasks, "FOUND"))
        self.assertEqual([o["fields"] for o in result["sources"]], [{"description": TEXT}, identity["fields"], category])
        for source in result["sources"]:
            for field in source["fields"]:
                self.save(dict(type="MODEL_SOURCE", field=field, source_id=source["id"]))
        self.assertEqual(self.queue()["status"], "FOUND")
        self.assertEqual(ImportModelBudget.objects.get().reserved, 22182)
        self.worker().assert_not_called()

    def test_inflight_revocation_blocks_readback(self):
        from crm.models import ImportModelOffer, TenantMembership
        self.start()
        self.queue()

        def revoke(*_args):
            TenantMembership.objects.filter(user=self.user).update(is_active=False)
            return completed()

        self.worker(effect=revoke).assert_called_once()
        self.assertFalse(ImportModelOffer.objects.get().choices)
        with self.assertRaises(jobs.DraftError):
            self.queue()

    def test_restart_never_replays_a_lost_response_or_releases_the_debit(self):
        from crm.models import ImportModelOffer, ImportModelBudget
        from crm.services.import_v2 import model_trial
        self.start()
        self.queue()
        with self.assertRaises(InterruptedError):
            self.worker(effect=InterruptedError())
        ImportModelOffer.objects.update(started_at=timezone.now()-timedelta(seconds=45))
        model_trial.sweep()
        self.assertEqual(self.poll()["status"], "PENDING")
        self.assertIn("MODEL", analysis._reserved_providers(timezone.now()))
        self.worker().assert_not_called()
        ImportModelOffer.objects.update(started_at=timezone.now()-timedelta(minutes=2))
        model_trial.sweep()
        self.assertEqual(self.poll()["status"], "UNAVAILABLE")
        self.worker().assert_not_called()
        self.assertEqual(ImportModelBudget.objects.get().accounted, 22932)

    def test_disable_wrong_tariff_and_expired_evidence(self):
        from crm.models import ImportModelOffer, ImportModelBudget
        from crm.services.import_v2 import model_trial
        self.start()
        self.queue()
        for override in (dict(IMPORT_MODEL_SCOPE=""), dict(IMPORT_MODEL_TARIFF="unknown"),
                         dict(IMPORT_MODEL_ID=""), dict(IMPORT_MODEL_ID="gpt-6.2-sol"),
                         dict(IMPORT_MODEL_ID="unknown", IMPORT_MODEL_TARIFF=""),
                         dict(IMPORT_WORKER_ENVIRONMENT="production"), dict(DEBUG=True)):
            with self.settings(**override):
                self.worker().assert_not_called()
                self.assertEqual(self.queue()["status"], "UNAVAILABLE")
        self.assertFalse(ImportModelBudget.objects.exists())
        self.worker(completed()).assert_called_once()
        ImportModelOffer.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.poll()["status"], "EXPIRED")
        model_trial.sweep()
        marker = ImportModelOffer.objects.get()
        self.assertEqual((marker.status, marker.ordinal, marker.grant, marker.context_key, marker.choices),
                         ("CLOSED", 20000, "", "", {}))
        self.assertEqual(ImportModelBudget.objects.get().calls, 1)

    def test_usage_outside_verified_ceiling_stops_all_tiers(self):
        from crm.services.import_v2 import model_provider
        self.start()
        self.queue()
        self.worker(completed() | dict(usage=dict(input_tokens=6001, output_tokens=1)))
        self.assertEqual(self.poll()["status"], "UNAVAILABLE")
        self.assertFalse(model_provider.reserve("IDENTITY"))
        self.assertEqual(model_provider.budget("CATEGORY")["remaining"], 0)

    def test_model_change_needs_fresh_consent_and_preserves_the_old_debit(self):
        from crm.models import ImportModelBudget
        from crm.services.import_v2 import model_provider
        model = "gpt-6.2-sol"
        self.start()
        self.queue()
        with self.settings(IMPORT_MODEL_ID=model, IMPORT_MODEL_TARIFF=model_rates.tariff(model)):
            self.assertEqual(self.poll()["status"], "STALE")
            self.worker().assert_not_called()
        self.assertFalse(ImportModelBudget.objects.exists())
        self.assertTrue(model_provider.reserve("IDENTITY"))
        with self.settings(IMPORT_MODEL_ID=model, IMPORT_MODEL_TARIFF=model_rates.tariff(model)):
            self.assertEqual(model_provider.budget("IDENTITY")["remaining"], 0)
            self.assertFalse(model_provider.reserve("IDENTITY"))
        self.assertEqual(ImportModelBudget.objects.get().reserved, 22932)

    def test_sol_one_combined_request_with_cached_read(self):
        from crm.models import ImportModelBudget
        model = "gpt-6.2-sol"
        with self.settings(IMPORT_MODEL_ID=model, IMPORT_MODEL_TARIFF=model_rates.tariff(model)):
            self.start()
            self.queue()
            response = completed(identity_id="I1", identity_reason="SUPPORTED") | dict(model=model)
            response["usage"]["input_tokens_details"] = {"cached_tokens": 100, "cache_write_tokens": 0}
            self.worker(response).assert_called_once()
            self.assertEqual(self.poll()["model_id"], model)
            self.assertEqual(self.poll()["status"], "FOUND")
            self.worker().assert_not_called()
            row = ImportModelBudget.objects.get()
            self.assertEqual((row.reserved, row.accounted, row.calls, row.confirmed), (52960, 910, 1, 1))

    def test_unexpected_paid_cache_write_stops_campaign_without_releasing_reservation(self):
        from crm.models import ImportModelBudget
        from crm.services.import_v2 import model_provider
        model = "gpt-6.3-astra"
        with self.settings(IMPORT_MODEL_ID=model, IMPORT_MODEL_TARIFF=model_rates.tariff(model)):
            self.start()
            self.queue()
            response = completed(identity_id="I1", identity_reason="SUPPORTED") | dict(model=model)
            response["usage"]["input_tokens_details"] = {"cache_write_tokens": 10}
            self.worker(response).assert_called_once()
            self.assertEqual(self.poll()["status"], "UNAVAILABLE")
            row = ImportModelBudget.objects.get()
            self.assertEqual((row.halted, row.accounted, row.confirmed), (True, 211840, 0))
            self.assertFalse(model_provider.reserve("CATEGORY"))

    def test_staging_supplement_is_bound_to_a_single_job_and_five_calls_per_tier(self):
        from crm.services.import_v2 import model_provider
        from crm.models import ImportModelBudget
        with self.settings(IMPORT_MODEL_TASKS="EXCERPT"):
            self.assertFalse(search_selection.preview(**self.scope)["available"])
        self.assertEqual(search_selection.preview(**self.scope)["model"]["remaining"], 5)
        fixture.Tenant.objects.filter(pk=self.tenant.pk).update(slug="vest")
        self.assertFalse(search_selection.preview(**self.scope)["available"])
        fixture.Tenant.objects.filter(pk=self.tenant.pk).update(slug="musikkontoretnord")
        for changes in (dict(IMPORT_MODEL_SCOPE="ISOLATED"), dict(IMPORT_MODEL_STAGING_JOB_ID=""),
                        dict(IMPORT_MODEL_STAGING_JOB_ID="999")):
            with self.settings(**changes):
                self.assertFalse(search_selection.preview(**self.scope)["available"])
        for tier, amount in (("IDENTITY", 114660), ("CATEGORY", 110910)):
            for i in range(5):
                self.assertTrue(model_provider.reserve(tier))
            self.assertFalse(model_provider.reserve(tier))
            self.assertEqual(ImportModelBudget.objects.get(tier=tier).reserved, amount)
        self.assertEqual(model_provider.budget("EXCERPT")["remaining"], 0)
        self.assertFalse(model_provider.reserve("EXCERPT"))

    def test_trial_job_never_gets_a_completion_version_even_after_expiry_and_disable(self):
        from crm.models import ImportModelOffer
        from crm.services.import_v2 import completion, model_trial
        self.start()
        scope = dict(self.scope, revision=self.args["revision"])
        self.assertTrue(completion.plan(**scope)["model_trial"])
        ImportModelOffer.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        model_trial.sweep()
        self.assert_trial_locked_after_disable_and_new_revision()

    def assert_trial_locked_after_disable_and_new_revision(self):
        from crm.services.import_v2 import completion
        scope = dict(self.scope, revision=self.args["revision"])
        with self.settings(IMPORT_MODEL_SCOPE="", IMPORT_MODEL_STAGING_JOB_ID=""):
            plan = completion.plan(**scope)
            self.assertTrue(plan["model_trial"])
            self.assertIsNone(plan["version"])
            self.assertEqual(plan["public_changes"], [])
            updated = jobs.update(**self.scope, expected_revision=scope["revision"], operation_id=uuid4(),
                                  action=dict(kind="SETTINGS", settings=self.choices | {"name": "Endret prøve"},
                                              new_analysis=True))
            self.args["revision"] = scope["revision"] = updated["revision"]
            self.start(selected=False)
            self.assertTrue(completion.plan(**scope)["model_trial"])
            with self.assertRaisesMessage(completion.CompletionError, "MODEL_TRIAL_ONLY"):
                completion.finish(**scope, operation_id=uuid4(), version="a"*64, public_confirmation=None)

    def test_trial_without_consent_is_not_a_live_import(self):
        from crm.models import ImportModelBudget, ImportModelOffer
        self.start(selected=False)
        self.assertEqual(ImportModelOffer.objects.get().status, "CLOSED")
        hidden = self.client.get(self.base + "review/20000/model/", {"revision": self.args["revision"], "expected_revision": 0})
        self.assertEqual(hidden.status_code, 403)
        with self.assertRaises(review.ReviewError):
            self.queue()
        self.worker().assert_not_called()
        self.assertFalse(ImportModelBudget.objects.exists())
        self.assert_trial_locked_after_disable_and_new_revision()

    def test_trial_empty_selection_is_not_a_live_import(self):
        self.start(ordinals=[])
        self.worker().assert_not_called()
        self.assert_trial_locked_after_disable_and_new_revision()

    def test_trial_lock_survives_a_missing_package_at_analysis_start(self):
        with self.settings(IMPORT_MODEL_MANIFEST=""):
            self.start(selected=False)
        self.assert_trial_locked_after_disable_and_new_revision()

    def test_staggered_cleanup_keeps_one_marker_until_job_erasure(self):
        from crm import test_import_retention as cleanup
        from crm.models import ImportModelOffer
        from crm.services.import_v2 import model_trial, retention
        self.start()
        offer = ImportModelOffer.objects.get()
        later = ImportModelOffer.objects.create(run_id=offer.run_id, ordinal=1, grant=offer.grant,
                                                expires_at=offer.expires_at)
        for row in (offer, later):
            ImportModelOffer.objects.filter(pk=row.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
            model_trial.sweep()
            self.assertEqual(ImportModelOffer.objects.filter(status="CLOSED").count(), 1)
        model_trial.sweep()
        self.assertEqual(ImportModelOffer.objects.get().ordinal, 20000)
        cleanup.history(self)
        cleanup.old_cancel(self.scope["job_id"])
        retention.erase(self.scope["job_id"], self.ledger)
        self.assertFalse(ImportModelOffer.objects.exists())

    def test_two_tabs_do_not_create_two_requests(self):
        from crm.models import ImportModelOffer
        self.start()
        gate = Barrier(2)

        def request(_):
            close_old_connections()
            try:
                gate.wait(timeout=10)
                return self.queue()["status"]
            finally:
                close_old_connections()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(request, range(2))), ["PENDING", "PENDING"])
        self.assertEqual(ImportModelOffer.objects.count(), 1)
        self.worker(completed(None, "UNSUITABLE", identity_id=None, identity_reason="INSUFFICIENT")).assert_called_once()
        self.assertEqual(self.poll()["status"], "ABSTAINED")
        self.worker().assert_not_called()

    def test_legacy_isolated_worker_disabled_and_old_budget_cannot_be_reused(self):
        from crm.models import ImportModelBudget
        from crm.services.import_v2 import model_provider
        ImportModelBudget.objects.create(tier="EXCERPT", calls=100, reserved=445500, accounted=445500)
        self.assertFalse(model_provider.reserve("EXCERPT"))
        with self.settings(IMPORT_MODEL_SCOPE="ISOLATED", IMPORT_MODEL_TASKS="EXCERPT"):
            self.configure(actors=[actor()], tasks=["EXCERPT"])
            self.assertFalse(search_selection.preview(**self.scope)["available"])
            self.worker().assert_not_called()
        row = ImportModelBudget.objects.get()
        self.assertEqual((row.calls, row.accounted), (100, 445500))
        with self.assertRaises(IntegrityError):
            ImportModelBudget.objects.create(tier="IDENTITY", calls=5, reserved=2_000_001)

    def test_concurrent_last_slot_and_aggregate_cap(self):
        from crm.models import ImportModelBudget, ImportModelOffer
        from crm.services.import_v2 import model_provider
        ImportModelBudget.objects.create(tier="IDENTITY", calls=4, reserved=4*22932, accounted=4*22932)
        self.assertTrue(model_provider.budget("IDENTITY")["warning"])
        gate = Barrier(2)

        def consume(_):
            close_old_connections()
            try:
                gate.wait(timeout=10)
                return model_provider.reserve("IDENTITY")
            finally:
                close_old_connections()

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(consume, range(2))), [False, True])
        self.assertEqual(ImportModelBudget.objects.get().reserved, 114660)
        self.start()
        self.assertEqual(self.queue()["status"], "EXHAUSTED")
        self.assertEqual(self.poll()["status"], "EXHAUSTED")
        self.assertEqual(ImportModelOffer.objects.get().status, "EXHAUSTED")
        self.worker().assert_not_called()


@override_settings(IMPORT_MODEL_ID=MINI, IMPORT_MODEL_TARIFF=model_rates.tariff(MINI))
class ResponseTests(SimpleTestCase):
    def test_explicit_model_contract_is_the_same_for_all_five(self):
        from crm.services.import_v2 import model_provider
        evidence = {"EXCERPT": {"E1": TEXT}}
        expected = None
        for model in (MINI, "gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.3-astra"):
            obj = json.loads(model_provider.request(NAME, "EXCERPT", evidence, model=model))
            self.assertEqual(obj.pop("model"), model)
            if model != MINI:
                self.assertEqual(obj.pop("prompt_cache_options"), {"mode": "explicit"})
            self.assertNotIn("prompt_cache_options", obj)
            self.assertEqual(obj["service_tier"], "default")
            self.assertEqual(obj["reasoning"], {"effort": "medium"})
            self.assertEqual(obj["max_output_tokens"], 4096)
            self.assertFalse(obj["store"])
            self.assertEqual(obj["tools"], [])
            if expected is None:
                expected = obj
            self.assertEqual(obj, expected)
            response = completed() | dict(model=model)
            self.assertTrue(model_provider.validate(response, evidence, model=model))
            self.assertEqual(model_provider.usage_cost("EXCERPT", response, model=model), model_rates.cost(model, 300, 50))
        self.assertIsNone(model_provider.request(NAME, "EXCERPT", evidence, model="other"))

    def test_malformed_or_unpriced_usage_never_releases_a_debit(self):
        from crm.services.import_v2 import model_provider
        for value in (dict(service_tier="priority"), dict(model="gpt-6-luna"), dict(usage={}),
                      dict(usage=dict(input_tokens=15, output_tokens=4097)),
                      dict(usage=dict(input_tokens=15, output_tokens=0, input_tokens_details={"cached_tokens": 16})),
                      dict(usage=dict(input_tokens=15, output_tokens=0, input_tokens_details={"cached_tokens": True}))):
            with self.assertRaises(ValueError):
                model_provider.usage_cost("EXCERPT", completed() | value)

    def test_approved_business_names_and_unresolved_person_names(self):
        from crm.services.import_v2 import model_package
        for name in ("Musikkontoret Prøveland", "Syntetisk Festival", "Prøvescenen"):
            value = model_package._actor(actor(name=name), {0: name}, set(), ["EXCERPT"])
            self.assertEqual(value["name"], name)
        with self.assertRaises(ValueError):
            model_package._actor(actor(name="Test Eksempel"), {0: "Test Eksempel"}, set(), ["EXCERPT"])

    def test_response_is_closed_and_cannot_add_content(self):
        from crm.services.import_v2 import model_provider
        evidence = {"EXCERPT": {"E1": TEXT}}
        for invalid in (completed("E2"), completed(True), completed(None), completed(reason="AMBIGUOUS"),
                        completed(explanation="fri tekst"), completed() | dict(status="incomplete"),
                        completed() | dict(model="other"), completed() | dict(output=[]), None, {}):
            self.assertIsNone(model_provider.validate(invalid, evidence))
        self.assertEqual(model_provider.validate(completed(None, "UNSUITABLE"), evidence),
                         {"EXCERPT": {"key": None, "reason": "UNSUITABLE"}})

    def test_no_redirect_no_retry_only_global_standard_endpoint(self):
        from crm.services.import_v2 import model_provider
        with patch.object(model_provider.http.client, "HTTPSConnection") as connect:
            connection = connect.return_value
            connection.getresponse.return_value.status = 307
            status = {}
            self.assertIsNone(model_provider.send(b"{}", "fixture", status=status))
            self.assertEqual(status, {"http": 307})
            connect.assert_called_once_with("api.openai.com", timeout=60)
            connection.request.assert_called_once()
            self.assertEqual(connection.request.call_args.args, ("POST", "/v1/responses"))
            connection.request.side_effect = TimeoutError()
            status = {}
            self.assertIsNone(model_provider.send(b"{}", "fixture", timeout=120, status=status))
            self.assertEqual(status, {"timeout": True})
            connect.assert_called_with("api.openai.com", timeout=120)
            self.assertEqual(connection.request.call_count, 2)
