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
