from contextlib import closing
from datetime import timedelta
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from django.conf import settings
from django.db import connection
from django.test import TransactionTestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixtures
from crm.models import (
    ImageAsset, ImportAnalysisResult, ImportImagePreparation, ImportImageRenewal, ImportPreparedImageApproval, Organization,
    OrganizationImageRelease, OrganizationImageSelection, OrganizationTenantAssignment, Tenant, TenantMembership,
)
from crm.services import image_home
from crm.services.images import brave, safety_guards
from crm.services.images.fetch import SecureFetchResult, SecureImageFetchError
from crm.services.import_v2 import analysis, image_discovery, image_preparation as images, image_renewal, jobs, transient_image
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound


@override_settings(**fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
                   IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMAGE_ASSET_FEATURE_ENABLED=True)
class PrivateImagePreparationTests(TransactionTestCase):
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        fixtures.ImportStartTests.setUp(self)
        storage = settings.STORAGES.copy()
        for alias in ('image_originals_private', 'image_renditions_public', 'public_image_delivery'):
            storage[alias] = {'BACKEND': 'django.core.files.storage.FileSystemStorage',
                              'OPTIONS': {'location': str(Path(self.tmp.name) / alias)}}
        configured = override_settings(STORAGES=storage)
        configured.enable()
        self.addCleanup(configured.disable)
        guard = patch.object(safety_guards, 'require_source_checksum_allowed', return_value=1)
        self.deny = guard.start()
        self.addCleanup(guard.stop)
        self.options = dict(image_kind='photo', focus_x=0.5, focus_y=0.5, zoom=1.0)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_image_plan_does_not_send_test_labels_contacts_or_private_job_name(self, access):
        names = ["KN eierprøve", "KN eierprøve kontroll", "Synthetic import",
                 "synthetic@example.invalid", "Prøve 22 22 22 22", "Fiktiv Kontakt", "Trygg scene"]
        rows = {"AKTØRER":[dict(actor_source_id=str(i),name=n) for i,n in enumerate(names)],
                "PERSONER":[dict(person_source_id="p",full_name="Fiktiv Kontakt")]}
        with patch.object(image_discovery, "brave_image_lookup", return_value=[]) as network:
            with patch.object(transient_image,"root",return_value=Path(self.tmp.name)):
                self.start(rows)
            network.assert_called_once_with("Trygg scene", self.user.pk)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_untyped_person_list_cannot_dispatch_even_a_preexisting_plan(self, access):
        from contextlib import nullcontext
        from .services.import_v2 import site_search
        for paused in (False, True):
            state = self.create(content=b"Navn;Email\nEksempel Deltaker;x@example.org\n", format="CSV", branch="CUSTOM")
            state = self.command(state, {"kind":"MAPPING", "mapping":{"CSV":{
                "entities":{"AKTØRER":{"name":"Navn","email":"Email"}}}}})
            old = patch.object(image_discovery, "plan", return_value=(
                "PLANNED", {"brave_available": True, "brave_name_checked": True}
            )) if paused else nullcontext()
            with old, patch.object(transient_image, "root", return_value=Path(self.tmp.name)), \
                    patch.object(image_discovery, "brave_image_lookup", return_value=[]) as network:
                analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
                while analysis.run_one():
                    pass
                network.assert_not_called()
                scope = self.ctx | dict(job_id=state["id"], revision=state["revision"], ordinal=0, organization_id=None)
                flags = images.current(**scope)["suggestions"]
                self.assertFalse(any(flags[k] for k in ("can_search","can_renew","can_fallback")))
                from crm.models import ImportAnalysisRun
                run = ImportAnalysisRun.objects.get(draft__job_id=state["id"])
                with patch.object(image_renewal, "latest") as previous_hits:
                    self.assertEqual(images._discovery_cache(run, 0, reviewer_id=self.user.pk, scope_digest="synthetic"),
                                     (None, None))
                    previous_hits.assert_not_called()
            draft = state["payload"]
            item = draft["candidates"][0]
            self.assertFalse(site_search.actor_search_basis(draft, item))
            draft["mapping"]["CSV"]["profile_type"] = "actor"
            self.assertFalse(site_search.actor_search_basis(draft, item))
            item["refs"][0]["mapping"]["name"] = "Aktørnavn"
            draft["mapping"]["CSV"]["entities"]["AKTØRER"]["name"] = "Aktørnavn"
            self.assertTrue(site_search.actor_search_basis(draft, item))

    def test_private_terms_cover_original_fields_rules_and_disputed_contacts(self):
        from crm.services.import_v2.site_search import _private_overlap
        draft = {"settings":{"name":"Privat liste"}, "rules":[{"field":"internal_tags","value":["Skjult område"]}],
                 "candidates":[{"fields":{"internal_tags":"Opprinnelig"},
                                "contacts":[{"conflicts":{"contact_value":["Kontakt A","Kontakt B"]}}]}]}
        for value in ["Privat liste","Skjult område","Opprinnelig","Kontakt A","Kontakt B"]:
            self.assertTrue(_private_overlap(draft,value+" logo"))
        self.assertFalse(_private_overlap(draft,"Eget konserthus logo"))

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_existing_plan_from_before_name_check_never_dispatches(self, access):
        with patch.object(image_discovery,"plan",return_value=("PLANNED",{"brave_available":True})), \
             patch.object(transient_image,"root",return_value=Path(self.tmp.name)), \
             patch.object(image_discovery,"brave_image_lookup",return_value=[]) as network:
            self.start()
            network.assert_not_called()

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_repeated_actor_in_one_file_has_one_automatic_image_budget(self, access):
        rows = {"AKTØRER":[dict(actor_source_id=str(i),name=name,org_number="123456785")
                           for i,name in enumerate(["Scene", "Scene", "Scene AS"])]}
        with patch.object(image_discovery,"brave_image_lookup",return_value=[]) as network, \
             patch.object(transient_image,"root",return_value=Path(self.tmp.name)):
            self.start(rows)
            network.assert_called_once_with("Scene", self.user.pk)

    def start(self, rows=None):
        state = self.create(rows)
        status = analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)
        self.assertEqual(status['analysis_version'], 4)
        while analysis.run_one():
            pass
        self.scope = self.ctx | dict(job_id=state['id'], revision=state['revision'], ordinal=0, organization_id=None)
        return state

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True)
    def test_register_corroborated_name_and_number_feed_same_analysis_image_plan(self):
        self.choices["enrichment"] = "TARGETED"
        state = self.create({"AKTØRER":[{"actor_source_id":"a","name":"Test Scene","org_number":"123456785"}]})
        analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
        url = "https://scene.example.org/"
        images_seen = []
        def runner(provider, *, slot, argument):
            if provider == "BRREG":
                return "FOUND", {"values":{"organization_number":"123456785","official_name":"TEST SCENE",
                                            "official_website":url}}
            if slot == 8:
                images_seen.append(argument)
                return "NO_RESULT", []
            return "NO_RESULT", {}
        with patch.object(transient_image, "root", return_value=Path(self.tmp.name)):
            while analysis.run_one(provider_runner=runner):
                pass
        self.assertEqual(images_seen, [{"name":"Test Scene", "website":url}])
        self.assertFalse(Organization.objects.filter(name="Test Scene").exists())

    def encoded_image(self, color='#154DA6'):
        out = BytesIO()
        Image.new('RGB', (720, 540), color).save(out, 'JPEG')
        return out.getvalue()

    def test_private_upload_preview_approval_readback_and_transient_loss(self):
        state = self.start()
        op = uuid4()
        upload = self.encoded_image()
        prepared = images.prepare(operation_id=op, kind='UPLOAD', options=self.options, upload=upload, **self.scope)
        self.assertEqual(prepared['status'], 'PREPARED')
        with patch.object(images.processing, 'process_uploaded_image', side_effect=AssertionError('Already processed')):
            self.assertEqual(images.prepare(operation_id=op, kind='UPLOAD', options=self.options, upload=upload, **self.scope), prepared)
        client = APIClient()
        client.force_authenticate(self.user)
        route = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{state["id"]}/analysis/images/0/'
        preview = client.get(route + f'preview/{prepared["id"]}/square/?revision={state["revision"]}')
        self.assertEqual(preview.status_code, 200)
        self.assertIn('no-store', preview['Cache-Control'])
        self.assertGreater(len(b''.join(preview.streaming_content)), 100)
        receipt = dict(preparation_id=prepared['id'], expected_revision=0, rights=True, alt_text='', credit='', operation_id=uuid4())
        with self.assertRaisesMessage(jobs.DraftError, 'IMAGE_RIGHTS_REQUIRED'):
            images.approve(**(receipt | {'rights': False}), **self.scope)
        result = images.approve(**receipt, **self.scope)
        self.assertEqual(result, images.approve(**receipt, **self.scope))
        self.assertEqual(result['status'], 'APPROVED')
        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True), patch.object(transient_image, 'list_candidates', return_value=[]):
            self.assertEqual(images.current(**self.scope)['image'], result)
        self.assertEqual(ImageAsset.objects.count(), 1)
        self.assertEqual(Organization.objects.count(), 0)
        self.assertEqual(OrganizationImageSelection.objects.count(), 0)
        self.assertEqual(OrganizationImageRelease.objects.count(), 0)
        self.assertTrue(self.deny.called)
        self.deny.side_effect = safety_guards.ImageSourceChecksumDenied('fixture deny')
        state = images.current(**self.scope)
        self.assertIsNone(state['image'])
        self.assertIsNone(state['prepared'])
        self.assertEqual((state['image_error'], state['revision']), ('IMAGE_SOURCE_DENIED', result['revision']))
        with self.assertRaisesMessage(jobs.DraftError, 'IMAGE_SOURCE_DENIED'):
            images.approve(**receipt, **self.scope)
        with self.assertRaisesMessage(jobs.DraftError, 'IMAGE_SOURCE_DENIED'):
            images.prepare(operation_id=op, kind='UPLOAD', options=self.options, upload=upload, **self.scope)
        with self.assertRaisesMessage(jobs.DraftError, 'IMAGE_SOURCE_DENIED'):
            images.preview(preparation_id=prepared['id'], variant='square', **self.scope)
        fallback = images.prepare(operation_id=uuid4(), kind='FALLBACK', **self.scope)
        replacement = images.approve(preparation_id=fallback['id'], expected_revision=result['revision'],
                                     rights=False, alt_text='', credit='', operation_id=uuid4(), **self.scope)
        self.assertEqual(images.current(**self.scope)['image'], replacement)

    def test_new_image_home_wrong_target_reviewer_and_stale_approval(self):
        state = self.start()
        with self.assertRaisesMessage(jobs.DraftError, 'ACCESS_DENIED'):
            images.prepare(operation_id=uuid4(), kind='FALLBACK', **(self.scope | {'organization_id': 999}))
        made = images.prepare(operation_id=uuid4(), kind='FALLBACK', **self.scope)
        with self.assertRaisesMessage(jobs.DraftError, 'STALE_REVISION'):
            images.approve(preparation_id=made['id'], operation_id=uuid4(), expected_revision=1,
                           rights=False, alt_text='', credit='', **self.scope)
        self.command(state, {'kind': 'SETTINGS', 'settings': self.choices | {'name': 'Changed'}})
        with self.assertRaisesMessage(jobs.DraftError, 'STALE_REVISION'):
            images.approve(preparation_id=made['id'], operation_id=uuid4(), expected_revision=0,
                           rights=False, alt_text='', credit='', **self.scope)
        self.assertEqual(ImportPreparedImageApproval.objects.count(), 0)
        TenantMembership.objects.filter(user=self.user).update(is_active=False)
        with self.assertRaisesMessage(jobs.DraftError, 'ACCESS_DENIED'):
            images.current(**self.scope)

    def test_independent_discovery_without_profile_enrichment_and_absolutely_expiring_refs(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name='Synthetic',
                              website_url='https://official.example.org/')
        state = self.create({'AKTØRER': [dict(actor_source_id='a', name='Synthetic', website='https://official.example.org/')]})
        calls = []

        def fixture_transport(provider, **kwargs):
            calls.append((provider, kwargs['slot']))
            return 'FOUND', [dict(url='https://official.example.org/image.webp', provider='OFFICIAL', source_type='open_graph')]

        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True), patch.object(transient_image, 'root', return_value=Path(self.tmp.name)):
            analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)
            # Fake payload and path are test fixtures. The actual tmpfs type check is exercised separately on Linux.
            while analysis.run_one(provider_runner=fixture_transport):
                pass
            self.assertEqual(calls, [('OFFICIAL', 8)])
            scope = self.ctx | dict(job_id=state['id'], revision=state['revision'], ordinal=0, organization_id=None)
            available = images.current(**scope)['candidates']
            self.assertEqual(len(available), 1)
            self.assertNotIn('image.webp', str(list(ImportAnalysisResult.objects.values_list('data', flat=True))))
            url = 'https://official.example.org/image.webp'
            client = APIClient()
            client.force_login(self.user)
            path = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{state["id"]}/analysis/images/0/candidate-preview/{available[0]["ref"]}/?revision={state["revision"]}'
            with patch.object(images.fetch, 'fetch_external_resource', return_value=SecureFetchResult(
                url, url, 'image/jpeg', self.encoded_image(), 0,
            )) as transport:
                preview = client.get(path)
                self.assertEqual(preview.status_code, 200, preview.content)
                self.assertEqual(preview['Content-Type'], 'image/webp')
                self.assertIn('no-store', preview['Cache-Control'])
                transport.assert_called_once_with(url, expected='image', max_redirects=0)
                self.assertFalse(ImportImagePreparation.objects.exists())
                self.assertFalse(ImageAsset.objects.exists())
            with patch.object(transient_image.time, 'time', return_value=transient_image.time.time() + 1801):
                self.assertEqual(images.current(**scope)['candidates'], [])
                result = analysis.result_page(job_id=state['id'], revision=state['revision'], **self.ctx)['results'][0]
                self.assertEqual(result['image']['outcome'], 'CANDIDATES_EXPIRED')
                with patch.object(images.fetch, 'fetch_external_resource') as transport:
                    denied = client.get(path)
                    self.assertEqual(denied.json()['code'], 'IMAGE_CANDIDATE_UNAVAILABLE')
                    transport.assert_not_called()
                with patch.object(image_discovery, "official_image_lookup", return_value=[
                    dict(url=url, provider="OFFICIAL", source_type="open_graph"),
                ]) as network:
                    renewed = image_renewal.renew(operation_id=uuid4(), **scope)
                    self.assertEqual(renewed["suggestions"]["provider"], "OFFICIAL")
                    self.assertEqual(len(renewed["candidates"]), 1)
                    self.assertNotEqual(renewed["candidates"][0]["ref"], available[0]["ref"])
                    self.assertEqual(client.get(path).json()["code"], "IMAGE_CANDIDATE_UNAVAILABLE")
                    row = analysis.result_page(job_id=state["id"], revision=state["revision"], **self.ctx)["results"][0]
                    self.assertEqual((row["image"]["outcome"], row["image"]["count"]), ("FOUND", 1))
                    network.assert_called_once()
            actor.website_url='https://changed.example.org/'
            actor.save(update_fields=['website_url'])
            self.assertEqual(images.current(**scope)['candidates'], [])

    def _official_job(self, runner=None):
        fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Synthetic",
                      website_url="https://official.example.org/")
        state = self.create({"AKTØRER": [dict(actor_source_id="a", name="Synthetic", website="https://official.example.org/")]})

        def official(provider, *, slot, argument):
            self.assertEqual((provider, slot), ("OFFICIAL", 8))
            return "FOUND", [dict(url=f"https://official.example.org/{n}.png", source_type="website_image",
                                  provider="OFFICIAL") for n in (1, 2)]

        mount = patch.object(transient_image, "root", return_value=Path(self.tmp.name))
        mount.start()
        self.addCleanup(mount.stop)
        analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
        with patch.object(analysis, "RETRY_DELAY", timedelta(0)):
            while analysis.run_one(provider_runner=runner or official):
                pass
        self.scope = self.ctx | dict(job_id=state["id"], revision=state["revision"], ordinal=0, organization_id=None)
        self.route = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{state['id']}/analysis/images/0/"
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        return images.current(**self.scope)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_unchecked_official_plan_cannot_trigger_browser_fallback(self, access):
        current_plan = image_discovery.plan
        def old_plan(*args, **kwargs):
            status, data = current_plan(*args, **kwargs)
            data.pop("brave_name_checked", None)
            return status, data
        with patch.object(image_discovery, "plan", side_effect=old_plan):
            state = self._official_job()
        self.assertFalse(state["suggestions"]["can_fallback"])
        self.assertTrue(state["suggestions"]["can_search"])
        refs = [row["ref"] for row in state["candidates"]]
        with patch.object(image_discovery, "brave_image_lookup") as network:
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            network.assert_not_called()

    def _renew(self, **fields):
        body = dict(revision=self.scope["revision"], organization_id=None, operation_id=str(uuid4())) | fields
        return self.api.post(self.route + "renew/", body, format="json")

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_only_all_live_official_refs_fall_back_once_and_share_the_manual_budget(self, access):
        state = self._official_job()
        refs = [row["ref"] for row in state["candidates"]]
        self.assertEqual(len(refs), 2)
        self.assertTrue(state["suggestions"]["can_fallback"])
        self.assertTrue(state["suggestions"]["can_search"])
        self.assertFalse(state["suggestions"]["can_renew"])
        operation = str(uuid4())
        edited = "Synthetic edited private query"

        def transport(name, actor_id, actor_name=None):
            self.assertFalse(connection.in_atomic_block)
            self.assertEqual(actor_id, self.user.pk)
            self.assertIn("BRAVE", analysis._reserved_providers(analysis.clock()))
            if name == "Synthetic":
                # Another tab sees the lease, including when the initial response is lost.
                repeat = self._renew(operation_id=operation, failed_refs=refs)
                self.assertEqual(repeat.data["suggestions"]["status"], "PENDING")
                self.assertFalse(repeat.data["suggestions"]["can_fallback"])
                self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
                self.assertEqual(self._renew(query=edited).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            return [dict(url="https://other.example.org/new.png", provider="BRAVE", source_type="brave_image_search")]

        with patch.object(image_discovery, "brave_image_lookup", side_effect=transport) as network:
            for invalid in (None, {}, [], ["bad"], [refs[0], refs[0]], [None], refs * 4):
                self.assertEqual(self._renew(failed_refs=invalid).data["code"], "INVALID_DRAFT_COMMAND")
            self.assertEqual(self._renew(query=edited, failed_refs=refs).data["code"], "INVALID_DRAFT_COMMAND")
            for invalid in (None, "", "x" * 401, "word " * 51, "no\ncontrol"):
                self.assertEqual(self._renew(query=invalid).data["code"], "INVALID_IMAGE_QUERY")
            for incomplete in (refs[:1], [refs[0], uuid4().hex]):
                self.assertEqual(self._renew(failed_refs=incomplete).data["code"], "IMAGE_CANDIDATE_UNAVAILABLE")
            with patch.object(analysis, "_provider_seat", return_value=False):
                self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_PROVIDER_BUSY")
            access.return_value = False
            self.assertFalse(images.current(**self.scope)["suggestions"]["can_search"])
            self.assertEqual(self._renew(query=edited).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            access.return_value = True
            reread = images.current(**self.scope)
            self.assertTrue(0 < reread["expires_in_ms"] <= state["expires_in_ms"] <= 1_800_000)
            self.assertEqual(reread, state | {"expires_in_ms": reread["expires_in_ms"]})
            network.assert_not_called()
            self.assertFalse(ImportImageRenewal.objects.exists())

            first = self._renew(operation_id=operation, failed_refs=refs[::-1])
            self.assertEqual(first.status_code, 200, first.data)
            self.assertEqual(first.data["candidates"][0]["provider"], "BRAVE")
            self.assertFalse(first.data["suggestions"]["can_fallback"])
            self.assertTrue(first.data["suggestions"]["can_search"])
            self.assertEqual(first.data["suggestions"]["remaining"], 1)
            replay = self._renew(operation_id=operation, failed_refs=refs).data
            self.assertTrue(0 < replay["expires_in_ms"] <= first.data["expires_in_ms"] <= 1_800_000)
            self.assertEqual(replay, first.data | {"expires_in_ms": replay["expires_in_ms"]})
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            network.assert_called_once_with("Synthetic", self.user.pk)
            second = self._renew(query=edited)
            self.assertEqual(second.status_code, 200, second.data)
            network.assert_called_with(edited, self.user.pk, "Synthetic")
            self.assertEqual(network.call_count, 2)
            self.assertTrue(second.data["suggestions"]["exhausted"])
            self.assertFalse(second.data["suggestions"]["can_search"])
            self.assertEqual(self._renew(query=edited).data["code"], "IMAGE_BUDGET_EXHAUSTED")
            self.assertEqual(ImportImageRenewal.objects.count(), 2)
            self.assertNotIn(edited, str(list(ImportImageRenewal.objects.values())))
            self.assertNotIn(edited, str(list(ImportAnalysisResult.objects.values())))
            self.assertNotIn(edited, str(second.data))
            self.assertEqual(network.call_count, 2)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_no_automatic_replacement_after_expiry_or_approval_and_no_query_reuse(self, _access):
        state = self._official_job()
        refs = [row["ref"] for row in state["candidates"]]
        with patch.object(image_discovery, "brave_image_lookup", return_value=[]) as transport:
            with patch.object(transient_image.time, "time", return_value=transient_image.time.time() + 1801):
                expired = images.current(**self.scope)["suggestions"]
                self.assertFalse(expired["can_fallback"])
                self.assertTrue(expired["can_renew"])
                self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_CANDIDATE_UNAVAILABLE")
            prepared = images.prepare(operation_id=uuid4(), kind="UPLOAD", upload=self.encoded_image(),
                                      options=self.options, **self.scope)
            approval = images.approve(operation_id=uuid4(), preparation_id=prepared["id"], expected_revision=0,
                                      rights=True, alt_text="Keep", credit="", **self.scope)
            self.assertFalse(images.current(**self.scope)["suggestions"]["can_fallback"])
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            transport.assert_not_called()
            command = dict(query="Synthetic edited", operation_id=str(uuid4()))
            result = self._renew(**command)
            self.assertEqual(result.data["image"], approval)
            self.assertEqual(self._renew(**command).data, result.data)
            transport.assert_called_once_with("Synthetic edited", self.user.pk, "Synthetic")
            self.assertEqual(self._renew().data["image"], approval)
            transport.assert_called_with("Synthetic", self.user.pk)
            self.assertEqual(transport.call_count, 2)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_failed_fallback_never_restarts_automatically(self, _access):
        state = self._official_job()
        refs = [row["ref"] for row in state["candidates"]]
        command = dict(failed_refs=refs, operation_id=str(uuid4()))
        with patch.object(image_discovery, "brave_image_lookup", side_effect=OSError) as transport:
            failed = self._renew(**command)
            self.assertEqual(failed.data["suggestions"]["status"], "PROVIDER_ERROR")
            self.assertFalse(failed.data["suggestions"]["can_fallback"])
            self.assertTrue(failed.data["suggestions"]["can_search"])
            self.assertEqual(images.current(**self.scope), failed.data)
            self.assertEqual(self._renew(**command).data, failed.data)
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            transport.assert_called_once()

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_revoked_brave_access_cannot_commit_and_the_reservation_stays_spent(self, permission):
        state = self._official_job()
        refs = [row["ref"] for row in state["candidates"]]

        def transport(*_args):
            permission.return_value = False
            return [dict(url="https://other.example.org/new.png", provider="BRAVE", source_type="brave_image_search")]

        with patch.object(image_discovery, "brave_image_lookup", side_effect=transport) as network:
            self.assertEqual(self._renew(revision=self.scope["revision"] + 1, failed_refs=refs).data["code"], "STALE_REVISION")
            network.assert_not_called()
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "ACCESS_DENIED")
            self.assertEqual(ImportImageRenewal.objects.get().cache_id, "")
            permission.return_value = True
            ImportImageRenewal.objects.update(lease_until=analysis.clock() - analysis.LEASE)
            current = images.current(**self.scope)
            self.assertFalse(current["candidates"])
            self.assertFalse(current["suggestions"]["can_fallback"])
            self.assertEqual(current["suggestions"]["remaining"], 1)
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            network.assert_called_once()

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_changed_official_site_blocks_old_refs_and_edited_search(self, _access):
        state = self._official_job()
        refs = [row["ref"] for row in state["candidates"]]
        actor = Organization.objects.get(name="Synthetic")
        actor.website_url = "https://new.example.org/"
        actor.save(update_fields=["website_url"])
        with patch.object(image_discovery, "brave_image_lookup") as network:
            self.assertFalse(images.current(**self.scope)["suggestions"]["can_fallback"])
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "STALE_REVISION")
            self.assertEqual(self._renew(query="Synthetic logo").data["code"], "STALE_REVISION")
            self.assertFalse(ImportImageRenewal.objects.exists())
            network.assert_not_called()

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=False)
    def test_granting_brave_later_cannot_extend_a_job_without_original_permission(self, permission):
        state = self._official_job()
        permission.return_value = True
        refs = [row["ref"] for row in state["candidates"]]
        with patch.object(image_discovery, "brave_image_lookup") as network:
            self.assertFalse(images.current(**self.scope)["suggestions"]["can_search"])
            self.assertEqual(self._renew(query="Synthetic").data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            self.assertEqual(self._renew(failed_refs=refs).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            network.assert_not_called()

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_svg_only_never_retries_a_dispatched_brave_request_automatically(self, _access):
        url = "https://official.example.org/"
        page = SecureFetchResult(url, url, "text/html", b'<header><img src="/logo.svg"></header>', 0)
        retry = brave.BraveImageSearchError("provider_timeout", "fixture")
        with patch.object(images.fetch, "fetch_external_resource", return_value=page) as fetch, patch.object(
            image_discovery, "brave_image_lookup", side_effect=[retry, [], []],
        ) as transport:
            state = self._official_job(image_discovery.invoke)
            self.assertTrue(state["suggestions"]["svg_only"])
            self.assertFalse(state["suggestions"]["can_fallback"])
            self.assertTrue(state["suggestions"]["can_search"])
            self.assertEqual(state["suggestions"]["remaining"], 2)
            self.assertEqual(state["suggestions"]["provider"], "BRAVE")
            self.assertEqual(state["suggestions"]["status"], "PROVIDER_ERROR")
            self.assertEqual(transport.call_count, 1)
            self.assertEqual(self._renew(failed_refs=[uuid4().hex]).data["code"], "IMAGE_RENEWAL_NOT_AVAILABLE")
            self.assertFalse(self._renew(query="Synthetic Jazz").data["suggestions"]["exhausted"])
            self.assertTrue(self._renew(query="Synthetic Jazz 2").data["suggestions"]["exhausted"])
            self.assertEqual(transport.call_count, 3)
            fetch.assert_called_once()

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True)
    def test_rejected_formats_are_distinguished_from_inaccessible_or_corrupt_sources(self):
        self._official_job()
        for raw, code in [(b"<svg/>", "INVALID_IMAGE_FORMAT"), (b"\xff\xd8\xff", "INVALID_IMAGE_SOURCE")]:
            with self.assertRaisesMessage(jobs.DraftError, code):
                images.prepare(operation_id=uuid4(), kind="UPLOAD", upload=raw, options=self.options, **self.scope)
        for reason, code in [("content_type", "INVALID_IMAGE_FORMAT"), ("http_error", "IMAGE_SOURCE_UNAVAILABLE")]:
            with patch.object(images.fetch, "fetch_external_resource", side_effect=SecureImageFetchError(reason, "fixture")):
                with self.assertRaisesMessage(jobs.DraftError, code):
                    images.prepare(operation_id=uuid4(), kind="DIRECT_URL", url="https://example.org/a.svg",
                                   options=self.options, **self.scope)
        self.assertFalse(ImportImagePreparation.objects.exists())

    def test_official_image_discovery_uses_confirmed_canonical_site_without_a_submitted_url(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name='Known actor',
                              org_number='123456785', website_url='https://official.example.org/contact')
        fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        other = fixture_bound(Tenant, sharing_domain=self.domain, slug='other-synthetic', name='Other synthetic')
        private_actor = fixture_bound(Organization, tenant=other, sharing_domain=self.domain, name='Other actor',
                                      org_number='987654325', website_url='https://private.example.org/contact')
        fixture_assignment(OrganizationTenantAssignment, organization=private_actor, tenant=other)
        state = self.create({'AKTØRER': [
            dict(actor_source_id='a', name='Known actor', org_number='123456785'),
            dict(actor_source_id='b', name='Other actor', org_number='987654325'),
            dict(actor_source_id='c', name='Unverified other', website='https://unverified.example.org/'),
        ]})
        calls = []

        def fixture_transport(provider, *, slot, argument):
            calls.append((provider, slot, argument["website"]))
            return 'NO_RESULT', []

        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True), patch.object(transient_image, 'root', return_value=Path(self.tmp.name)):
            analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)
            while analysis.run_one(provider_runner=fixture_transport):
                pass
        self.assertEqual(calls, [('OFFICIAL', 8, 'https://official.example.org/')])

    def test_unpublished_canonical_site_cannot_commit_new_image_candidates(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name='Public actor',
                              is_published=True, org_number='123456785', website_url='https://official.example.org/')
        state = self.create({'AKTØRER': [dict(actor_source_id='a', name='Public actor', org_number='123456785')]})

        def fixture_transport(*_args, **_kwargs):
            Organization.objects.filter(pk=actor.pk).update(is_published=False)
            return 'FOUND', [dict(url='https://official.example.org/image.webp', provider='OFFICIAL', source_type='open_graph')]

        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True), patch.object(transient_image, 'root', return_value=Path(self.tmp.name)):
            analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)
            while analysis.run_one(provider_runner=fixture_transport):
                pass
        result = ImportAnalysisResult.objects.get(task__operation=8)
        self.assertEqual(result.outcome, 'CONFLICT')
        self.assertNotIn('cache_id', result.data)

    @override_settings(CANONICAL_WRITER_ENABLED=True)
    def test_existing_actor_only_in_exact_active_image_home(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name='Synthetic', org_number='123456785')
        assignment = fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        actor.refresh_from_db()
        self.user.is_superuser = self.user.is_staff = True
        self.user.save()
        image_home.establish_legacy_home(expected_stamp=str(actor.canonical_write_stamp), operation_id=str(uuid4()),
                                         approval_reference='Synthetic only', code_baseline='a' * 40,
                                         sharing_domain_id=self.domain.pk, entity_type='organization', entity_id=actor.pk,
                                         assignment_id=assignment.pk, **self.ctx)
        self.user.is_superuser = self.user.is_staff = False
        self.user.save()
        self.start({'AKTØRER': [dict(actor_source_id='a', name='Synthetic', org_number='123456785')]})
        scope = self.scope | {'organization_id': actor.pk}
        prepared = images.prepare(operation_id=uuid4(), kind='FALLBACK', **scope)
        self.assertEqual(ImportImagePreparation.objects.get(pk=prepared['id']).home_id, self.tenant.pk)
        with self.assertRaisesMessage(jobs.DraftError, 'IMAGE_KEEP_UNAVAILABLE'):
            images.prepare(operation_id=uuid4(), kind='KEEP', **scope)

    @override_settings(CANONICAL_WRITER_ENABLED=True, PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED=False)
    def test_locked_approved_image_is_kept_even_with_enrichment_none(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name='Locked example',
                              org_number='123456785', website_url='https://official.example.org/')
        assignment = fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        actor.refresh_from_db()
        self.user.is_superuser = self.user.is_staff = True
        self.user.save()
        image_home.establish_legacy_home(expected_stamp=str(actor.canonical_write_stamp), operation_id=str(uuid4()),
                                         approval_reference='Synthetic only', code_baseline='a' * 40,
                                         sharing_domain_id=self.domain.pk, entity_type='organization', entity_id=actor.pk,
                                         assignment_id=assignment.pk, **self.ctx)
        self.user.is_superuser = self.user.is_staff = False
        self.user.save()
        source = {'AKTØRER': [dict(actor_source_id='a', name='Locked example', org_number='123456785')]}
        client = APIClient()
        client.force_login(self.user)
        route = f"/api/tenants/{self.tenant.pk}/organizations/{actor.pk}/images/"
        seeded = client.post(route+'upload-process/', {'image_kind':'photo', 'file':SimpleUploadedFile(
            'synthetic.jpg', self.encoded_image(), content_type='image/jpeg')}, format='multipart')
        self.assertEqual(seeded.status_code, 200, seeded.data)
        locked = client.post(route+'approve/', {'approval_ref':seeded.data['approval_ref'], 'rights_confirmed':True,
                                                  'expected_revision':0, 'alt_text':''}, format='json')
        self.assertEqual(locked.status_code, 200, locked.data)
        next_state = self.start(source)
        result = analysis.result_page(job_id=next_state['id'], revision=next_state['revision'], **self.ctx)['results'][0]
        self.assertEqual(result['image']['outcome'], 'KEEP_CHECK_REQUIRED')
        scope = self.scope|{'organization_id':actor.pk}
        self.assertEqual(images.current(**scope)['keep_status'], 'KEEP_AVAILABLE')
        self.assertIsNone(images.current(**scope)["keep_preview_url"])  # Waiting for delivery.
        self.deny.side_effect = safety_guards.ImageSourceChecksumDenied('synthetic deny')
        self.assertEqual(images.current(**scope)['keep_status'], 'IMAGE_SOURCE_DENIED')
        self.assertIsNone(images.current(**scope)["keep_preview_url"])
        self.deny.side_effect = None
        with patch.object(images.processing, 'process_uploaded_image', side_effect=AssertionError('KEEP renders nothing')):
            prepared = images.prepare(operation_id=uuid4(), kind='KEEP', **(self.scope|{'organization_id':actor.pk}))
        self.assertEqual(prepared['rendition_set_id'], seeded.data['rendition_set_id'])
        self.assertEqual(OrganizationImageSelection.objects.count(), 1)
        self.assertEqual(OrganizationImageRelease.objects.count(), 0)

        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True), patch.object(
            transient_image, 'root', return_value=Path(self.tmp.name),
        ):
            transports = []
            def replacement_source(provider, *, slot, argument):
                transports.append((provider, slot, argument["website"]))
                return 'FOUND', [dict(url='https://official.example.org/replacement.webp',
                                      provider='OFFICIAL', source_type='open_graph')]

            for deny in (False, True):
                self.deny.side_effect = safety_guards.ImageSourceChecksumDenied('synthetic deny') if deny else None
                state = self.create(source)
                analysis.start(job_id=state['id'], expected_revision=state['revision'], operation_id=uuid4(), **self.ctx)
                while analysis.run_one(provider_runner=replacement_source):
                    pass
                result = analysis.result_page(job_id=state['id'], revision=state['revision'], **self.ctx)['results'][0]
                self.assertEqual(result['image']['outcome'], 'FOUND' if deny else 'KEEP_CHECK_REQUIRED')
                self.assertEqual(result['image']['organization_id'], actor.pk)
                self.assertEqual(len(transports), int(deny))

        self.assertEqual(transports, [('OFFICIAL', 8, 'https://official.example.org/')])
        self.assertEqual(OrganizationImageSelection.objects.count(), 1)
        self.assertEqual(OrganizationImageRelease.objects.count(), 0)

    def test_official_candidate_changed_during_fetch_cannot_create_a_preparation(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain,
                              name='Current site', website_url='https://official.example.org/')
        source={'AKTØRER':[dict(actor_source_id='a',name='Current site',website='https://official.example.org/')]}
        image_url='https://official.example.org/synthetic.jpeg'
        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True), patch.object(transient_image,'root',return_value=Path(self.tmp.name)):
            state=self.create(source)
            analysis.start(job_id=state['id'],expected_revision=state['revision'],operation_id=uuid4(),**self.ctx)
            def discover(*_args, **_kwargs):
                return 'FOUND', [dict(url=image_url,provider='OFFICIAL',source_type='open_graph')]
            while analysis.run_one(provider_runner=discover):
                pass
            scope = self.ctx | dict(job_id=state['id'],revision=state['revision'],ordinal=0,organization_id=None)
            ref=images.current(**scope)['candidates'][0]['ref']
            def change_source(*_args, **_kwargs):
                actor.website_url='https://changed.example.org/'
                actor.save(update_fields=['website_url'])
                return SecureFetchResult(image_url,image_url,'image/jpeg',self.encoded_image(),0)
            with patch.object(images.fetch,'fetch_external_resource',side_effect=change_source):
                with self.assertRaisesMessage(jobs.DraftError,'STALE_REVISION'):
                    images.prepare(operation_id=uuid4(),kind='DISCOVERED',options=self.options,candidate_ref=ref,**scope)
            self.assertFalse(ImportImagePreparation.objects.exists())
            self.assertFalse(ImageAsset.objects.exists())

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_confirmed_crop_survives_competing_tab_and_physical_suggestion_cleanup(self, _access):
        url = "https://synthetic.example.org/poster.jpeg"
        root = Path(self.tmp.name)
        with override_settings(IMPORT_IMAGE_TRANSIENT_ROOT=str(root)), patch.object(transient_image, "root", return_value=root):
            state = self.create()
            analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)

            def discover(provider, **kwargs):
                self.assertEqual(provider, "BRAVE")
                return "FOUND", [dict(url=url, provider="BRAVE", source_type="brave_image_search")]

            while analysis.run_one(provider_runner=discover):
                pass
            scope = self.ctx | dict(job_id=state["id"], revision=state["revision"], ordinal=0, organization_id=None)
            ref = images.current(**scope)["candidates"][0]["ref"]
            response = SecureFetchResult(url, url, "image/jpeg", self.encoded_image(), 0)
            options = self.options | dict(focus_x=0.25, focus_y=0.75, zoom=1.50)
            with patch.object(images.fetch, "fetch_external_resource", return_value=response):
                prepared = images.prepare(operation_id=uuid4(), kind="DISCOVERED", options=options, candidate_ref=ref, **scope)
            other = images.prepare(operation_id=uuid4(), kind="FALLBACK", **scope)
            approval = images.approve(operation_id=uuid4(), preparation_id=prepared["id"], expected_revision=0,
                                      rights=True, alt_text="", credit="", **scope)
            with self.assertRaisesMessage(jobs.DraftError, "STALE_REVISION"):
                images.approve(operation_id=uuid4(), preparation_id=other["id"], expected_revision=0,
                               rights=False, alt_text="", credit="", **scope)
            crop = ImportImagePreparation.objects.get(pk=prepared["id"]).rendition_set
            self.assertEqual((crop.focus_x, crop.focus_y, crop.zoom), (0.25, 0.75, 1.5))
            square = crop.renditions.get(variant="square")
            temporary, = [path for path in root.iterdir() if transient_image.FILE_FORMAT.fullmatch(path.name)]
            for minutes in (5, 35, 90, 1440):
                with self.subTest(minutes=minutes), patch.object(transient_image.time, "time",
                                                               return_value=transient_image.time.time()+minutes*60):
                    transient_image.sweep()
                    self.assertEqual(temporary.exists(), minutes < 30)
                    current = images.current(**scope)
                    self.assertEqual(bool(current["candidates"]), minutes < 30)
                    self.assertEqual(current["image"], approval)
                    with closing(images.preview(preparation_id=prepared["id"], variant="square", **scope)) as preview:
                        self.assertEqual(sha256(b"".join(preview.streaming_content)).hexdigest(), square.checksum_sha256)
            self.assertFalse(ImportImageRenewal.objects.exists())
            self.assertFalse(OrganizationImageRelease.objects.exists())

    def test_unselected_brave_results_expire_without_losing_the_approved_image(self):
        image_url='https://synthetic.example.org/photo.jpeg'
        with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY='fixture-only'),                 patch.object(transient_image,'root',return_value=Path(self.tmp.name)),                 patch.object(brave,'brave_user_allowed',return_value=True):
            state=self.create()
            analysis.start(job_id=state['id'],expected_revision=state['revision'],operation_id=uuid4(),**self.ctx)
            requests=[]
            def discover(provider, **kwargs):
                requests.append((provider,kwargs['slot']))
                return 'FOUND', [dict(url=image_url,provider='BRAVE',source_type='brave_image_search')]
            while analysis.run_one(provider_runner=discover):
                pass
            self.assertEqual(requests,[('BRAVE',9)])
            scope=self.ctx|dict(job_id=state['id'],revision=state['revision'],ordinal=0,organization_id=None)
            ref=images.current(**scope)['candidates'][0]['ref']
            response=SecureFetchResult(image_url,image_url,'image/jpeg',self.encoded_image(),0)
            with patch.object(images.fetch,'fetch_external_resource',return_value=response):
                prepared=images.prepare(operation_id=uuid4(),kind='DISCOVERED',options=self.options,candidate_ref=ref,**scope)
            approval=images.approve(operation_id=uuid4(),preparation_id=prepared['id'],expected_revision=0,
                rights=True,alt_text='',credit='',**scope)
            with patch.object(brave, 'brave_user_allowed', return_value=False):
                state = images.current(**scope)
                self.assertEqual(state['image'], approval)
                self.assertEqual(state['candidates'], [])
            with patch.object(transient_image.time,'time',return_value=transient_image.time.time()+86400):
                status = images.current(**scope)
                self.assertEqual(status["image"],approval)
                self.assertIsNone(status["expires_in_ms"])
                self.assertEqual(status["candidates"],[])
                self.assertEqual(status["suggestions"]["remaining"],2)
                self.assertEqual(status["suggestions"]["status"],"EXPIRED")
                self.assertFalse(ImportImageRenewal.objects.exists())
            with patch.object(transient_image.time,'time',return_value=transient_image.time.time()+1860):
                state=images.current(**scope)
                self.assertEqual(state['image'],approval)
                self.assertEqual(state['candidates'],[])
                self.assertEqual(state["suggestions"]["status"], "EXPIRED")
                self.assertTrue(state["suggestions"]["can_renew"])
                def transport(name, actor_id, actor_name=None):
                    self.assertFalse(connection.in_atomic_block)
                    self.assertEqual(actor_id, self.ctx["user_id"])
                    self.assertTrue(name)
                    self.assertIn("BRAVE", analysis._reserved_providers(analysis.clock()))
                    return [dict(url=image_url, provider="BRAVE", source_type="brave_image_search")]

                with patch.object(image_discovery, "brave_image_lookup", side_effect=transport) as network:
                    with patch.object(brave, "brave_user_allowed", return_value=False):
                        with self.assertRaisesMessage(images.ImagePreparationError,"IMAGE_RENEWAL_NOT_AVAILABLE"):
                            image_renewal.renew(operation_id=uuid4(), **scope)
                    self.assertEqual(images.current(**scope)["candidates"], [])
                    network.assert_not_called()
                    first = uuid4()
                    result = image_renewal.renew(operation_id=first, **scope)
                    self.assertEqual(result["image"], approval)
                    self.assertEqual(result["suggestions"]["remaining"], 1)
                    self.assertFalse(result["suggestions"]["can_renew"])
                    self.assertNotEqual(result["candidates"][0]["ref"], ref)
                    self.assertEqual(image_renewal.renew(operation_id=first, **scope), result)
                    with self.assertRaisesMessage(images.ImagePreparationError, "IMAGE_RENEWAL_NOT_AVAILABLE"):
                        image_renewal.renew(operation_id=uuid4(), **scope)
                    self.assertEqual(network.call_count, 1)
                    with patch.object(transient_image.time, "time", return_value=transient_image.time.time()+1801):
                        self.assertTrue(images.current(**scope)["suggestions"]["can_renew"])
                        api = APIClient()
                        api.force_authenticate(self.user)
                        response = api.post(f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{scope['job_id']}/analysis/images/0/renew/",
                            dict(revision=scope["revision"], organization_id=None, operation_id=str(uuid4())), format="json")
                        self.assertEqual(response.status_code, 200, response.content)
                        self.assertEqual(response.data["suggestions"]["remaining"], 0)
                        with patch.object(transient_image.time, "time", return_value=transient_image.time.time()+1801):
                            self.assertTrue(images.current(**scope)["suggestions"]["exhausted"])
                            with self.assertRaisesMessage(images.ImagePreparationError, "IMAGE_BUDGET_EXHAUSTED"):
                                image_renewal.renew(operation_id=uuid4(), **scope)
                    self.assertEqual(network.call_count, 2)
                    self.assertEqual(ImportImageRenewal.objects.count(), 2)
                    self.assertNotIn(image_url, str(list(ImportImageRenewal.objects.values())))
                    # Simulate a crash between reserving and recording the reply.
                    ImportImageRenewal.objects.filter(number=2).update(
                        outcome="LEASED", cache_id="", lease_until=analysis.clock()-analysis.LEASE,
                    )
                    self.assertEqual(images.current(**scope)["suggestions"]["status"], "PROVIDER_ERROR")
                    observed = analysis.result_page(job_id=scope["job_id"], revision=scope["revision"], **self.ctx)
                    self.assertEqual(observed["results"][0]["image"]["outcome"], "PROVIDER_ERROR")
                    self.assertEqual(requests, [("BRAVE", 9)])
            self.assertNotIn(image_url,str(ImportImagePreparation.objects.get().provenance))
            self.assertEqual(OrganizationImageRelease.objects.count(),0)

    @override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only")
    @patch.object(brave, "brave_user_allowed", return_value=True)
    @override_settings(IMPORT_V2_DASHBOARD_ENABLED=True)
    def test_worker_disappears_after_dispatch_never_resends_image_query(self, _access):
        state = self.create()
        with patch.object(transient_image, "root", return_value=Path(self.tmp.name)):
            analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
            def lost_response(provider, **_kwargs):
                self.assertEqual(provider, "BRAVE")
                raise InterruptedError()
            with self.assertRaises(InterruptedError):
                while analysis.run_one(provider_runner=lost_response):
                    pass
            task = analysis.Task.objects.get(operation=9)
            self.assertTrue(task.attempts.get().transport_started_at)
            self.assertEqual(task.run.analysis_version, 5)
            past = analysis.clock() - analysis.LEASE
            analysis.Task.objects.filter(pk=task.pk).update(due_at=past)
            task.attempts.update(lease_until=past)
            with patch.object(image_discovery, "invoke") as retry:
                analysis.run_one(provider_runner=retry)
                analysis.run_one(provider_runner=retry)
                retry.assert_not_called()
            task.refresh_from_db()
            self.assertEqual(task.status, "SUCCEEDED")
            self.assertEqual(task.attempts.get().outcome, "EXPIRED")
            review = ImportAnalysisResult.objects.get(task__kind="REVIEW_PREP", ordinal=0)
            self.assertNotEqual(review.outcome, "BLOCKED")
            scope = self.ctx | dict(job_id=state["id"], revision=state["revision"], ordinal=0, organization_id=None)
            info = images.current(**scope)["suggestions"]
            self.assertEqual(info["status"], "PROVIDER_ERROR")
            self.assertEqual(info["remaining"], 2)
            self.assertTrue(info["can_search"])

    @patch.object(brave, "brave_user_allowed", return_value=True)
    def test_manual_terms_are_not_identity_evidence(self, _permission):
        other = brave.BraveImageResult("https://bank.example/logo.png", None, None, "bank.example",
                                        "Fjordvik Sparebank logo", None, 300, 300, 0)
        with patch.object(brave, "search_brave_images", return_value=[other]) as search:
            self.assertEqual(image_discovery.brave_image_lookup("Fjordvik", self.user.pk, "Fjordvik Jazzklubb"), [])
            search.assert_called_once_with("Fjordvik", actor=self.user)
