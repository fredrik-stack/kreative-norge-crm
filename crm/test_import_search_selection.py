"""Synthetic sources only. No real provider transport or profile writes."""
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_field_mapping as mapping, test_import_sheets as sheets, test_import_v2_start as fixture
from crm.models import ImportImageRenewal, ImportRegistrySearch, ImportSiteSearch
from crm.services import editor_brreg
from crm.services.import_v2 import (
    analysis, image_discovery, image_preparation, image_renewal,
    registry_search, review, schema, site_search, transient_image,
)


@override_settings(
    **fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True, IMPORT_GOOGLE_CLIENT_ID=sheets.CLIENT,
    IMPORT_V2_SITE_SEARCH_ENABLED=True, PUBLIC_SITE_ORIGIN="https://staging.northernsound.no",
    BRAVE_IMAGE_SEARCH_API_KEY="fixture-only", IMPORT_V2_IMAGE_NETWORK_ENABLED=True,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True,
)
@override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
class SearchSelectionTests(TransactionTestCase):
    create = fixture.ImportStartTests.create

    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        from crm.services.import_v2 import search_selection
        self.selection = search_selection
        fixture.ImportStartTests.setUp(self)
        self.enterContext(override_settings(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk))
        self.enterContext(patch.object(transient_image, "root", return_value=Path(self.tmp.name)))
        self.choices["enrichment"] = "EXTENDED"
        self.state = self.create({"AKTØRER": [
            {"actor_source_id": "a", "name": "Prøvescenen"},
            {"actor_source_id": "b", "name": "Prøveklubben"},
            {"actor_source_id": "c", "name": "Test Deltaker"},
        ], "PERSONER":[dict(person_source_id="p", full_name="Test Deltaker")]})
        self.scope = dict(self.ctx, job_id=self.state["id"])
        self.offer = search_selection.preview(**self.scope)

    def grant(self, ordinals):
        args = dict(self.scope, expected_revision=self.state["revision"], operation_id=uuid4(),
                    selection=dict(basis=self.offer["basis"], ordinals=ordinals))
        analysis.start(**args)
        with patch.object(image_discovery, "invoke", side_effect=AssertionError("unexpected provider")):
            while analysis.run_one(provider_runner=Mock(side_effect=AssertionError("unexpected provider"))):
                pass
        return dict(self.scope, revision=self.state["revision"], expected_revision=0, ordinal=0)

    def test_queue_offers_only_remaining_approved_work(self):
        from crm.models import ImportAnalysisRun, ImportSearchAttempt
        self.grant([0])
        run = ImportAnalysisRun.objects.get(draft__job_id=self.scope["job_id"])
        rows = [dict(ordinal=i, status="OPEN", match_status="NONE") for i in (0, 1)]
        self.selection.annotate(run, self.user.pk, rows)
        plan = rows[0]["search_pending"]
        self.assertIn("SOCIAL", plan)
        self.assertNotIn("PAGE", plan)
        self.assertNotIn("search_pending", rows[1])
        for purpose in plan:
            ImportSearchAttempt.objects.create(run=run, ordinal=0, purpose=purpose)
        self.selection.annotate(run, self.user.pk, rows)
        self.assertEqual(rows[0]["search_pending"], [])

    def test_manual_search_consumes_only_that_purpose_in_the_prefetch_plan(self):
        from django.db import transaction
        from crm.models import ImportAnalysisRun
        from crm.services import brave_budget
        from crm.services.import_v2 import rules
        self.grant([0, 1])
        run = ImportAnalysisRun.objects.get(draft__job_id=self.scope["job_id"])
        candidate = rules.effective(run.draft.payload)[1]
        name = candidate["fields"]["name"]
        with transaction.atomic():
            status, _ = brave_budget.reserve_web(site_search._keys(run, 1, name, candidate), "SOCIAL",
                                                site_search._query(name, "SOCIAL"), analysis.clock()+analysis.LEASE)
            self.assertEqual(status, "AVAILABLE")
        rows = [dict(ordinal=i, status="OPEN", match_status="NONE") for i in (0, 1)]
        self.selection.annotate(run, self.user.pk, rows)
        self.assertIn("SOCIAL", rows[0]["search_pending"])
        self.assertNotIn("SOCIAL", rows[1]["search_pending"])
        self.assertIn("OFFICIAL", rows[1]["search_pending"])

    def test_group_does_not_dispatch_before_approval_or_for_people(self):
        self.assertEqual([r["ordinal"] for r in self.offer["rows"]], [0, 1])
        for bad in ([2], [3], [0, 0], [False]):
            with self.assertRaises(analysis.AnalysisError):
                self.grant(bad)
        args = self.grant([0])
        for i in [1, 2, 3]:
            with self.assertRaises(review.ReviewError):
                self.selection.dispatch(**(args | {"ordinal": i}), purpose="REGISTRY")
        self.assertFalse(ImportImageRenewal.objects.exists())
        self.assertFalse(ImportRegistrySearch.objects.exists())
        with patch.object(editor_brreg, "lookup", return_value=[]) as registry:
            self.assertEqual(self.selection.dispatch(**args, purpose="REGISTRY")["status"], "EMPTY")
            self.selection.dispatch(**args, purpose="REGISTRY")
            registry.assert_called_once()
        with patch.object(image_renewal, "_transport", return_value=("NO_RESULT", "")) as images:
            self.selection.dispatch(**args, purpose="IMAGE")
            self.selection.dispatch(**args, purpose="IMAGE")
            images.assert_called_once()
            self.assertEqual(ImportImageRenewal.objects.get().number, 0)

    def test_stale_or_changed_scope_never_charges(self):
        args = self.grant([0])
        with self.settings(BRAVE_SHARED_BUDGET_ENABLED=False), self.assertRaises(review.ReviewError):
            self.selection.dispatch(**args, purpose="OFFICIAL")
        review.save(**args, command=dict(type="UNRESOLVED"), operation_id=uuid4())
        with self.assertRaises(review.ReviewError):
            self.selection.dispatch(**args, purpose="OFFICIAL")
        self.assertFalse(self.selection.Attempt.objects.exists())

    def test_creator_cannot_delegate_automatic_searches_to_the_owners_account(self):
        from django.contrib.auth import get_user_model
        starter = get_user_model().objects.create_user(username="separate-starter")
        fixture.TenantMembership.objects.create(user=starter, tenant=self.tenant, role="redigerer")
        fixture.SharingAgreementAcceptance.objects.create(user=starter, tenant=self.tenant, agreement=self.agreement)
        self.ctx["user_id"] = starter.pk
        state = self.create()
        analysis.start(**self.ctx, job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4())
        self.assertEqual(self.selection.Selection.objects.get().ordinals, [])
        runner = Mock(return_value=("NO_RESULT", []))
        with patch.object(image_discovery, "invoke") as images:
            while analysis.run_one(provider_runner=runner):
                pass
            images.assert_not_called()
        runner.assert_not_called()

    def test_worker_does_not_fetch_unpublished_matching_file_site(self):
        from crm.models import Organization, OrganizationTenantAssignment
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        website = "https://private.example.org/"
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.tenant.sharing_domain,
                              name="Testgalleriet", website_url=website, is_published=False)
        fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        self.state = self.create({"AKTØRER":[dict(actor_source_id="a", name=actor.name, website=website)]})
        self.scope = dict(self.ctx, job_id=self.state["id"])
        self.offer = self.selection.preview(**self.scope)
        self.grant([0])
        runner = Mock()
        with patch.object(image_discovery, "invoke", runner):
            while analysis.run_one(provider_runner=runner):
                pass
        runner.assert_not_called()

    def test_group_never_schedules_an_external_replacement_during_keep_check(self):
        original = image_discovery.plan
        def with_original(*a, **kw):
            outcome, data = original(*a, **kw)
            return "CHECK_KEEP", dict(data, organization_id=1, selection_id=1, selection_revision=1)
        with patch.object(image_discovery, "plan", side_effect=with_original), patch.object(
                image_discovery, "verify_keep", side_effect=["NO_BASIS", "IMAGE_DENIED"]) as keep:
            self.grant([0, 1])
        self.assertEqual(keep.call_count, 2)
        plans = analysis.Result.objects.filter(task__kind="IMAGE_PLAN", ordinal__in=[0, 1])
        self.assertEqual(plans.filter(data__deferred=True, data__brave_available=True).count(), 2)
        self.assertFalse(analysis.Task.objects.filter(kind="PROVIDER", operation__gte=8).exists())

    def test_approved_image_skips_only_its_own_lookup(self):
        args = self.grant([0])
        with patch.object(image_renewal, "_protected", return_value=True), patch.object(image_renewal, "_transport") as fetch:
            self.assertEqual(self.selection.dispatch(**args, purpose="IMAGE")["status"], "NOT_PLANNED")
            fetch.assert_not_called()
        with patch.object(editor_brreg, "lookup", return_value=[]):
            self.assertEqual(self.selection.dispatch(**args, purpose="REGISTRY")["status"], "EMPTY")
