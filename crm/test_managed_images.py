"""Synthetic current-home -> existing upload/approval/ledger/projection contract."""
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from PIL import Image
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction,connection,DatabaseError
from django.test import TransactionTestCase,override_settings
from rest_framework.test import APIClient
from crm import test_image_release_workflow as workflow
from crm import test_image_home as home_fixtures
from crm.models import Organization,TenantMembership,ManagedImageWriteAudit,OrganizationImageSelection,OrganizationImageRelease,ImageRenditionSet
from crm.services import image_home
from image_safety.anchor import anchor_current_head
from image_safety.bridge import SafetyBridgeOperations
from image_safety.ledger import PublicImageSafetyLedger

@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,CANONICAL_PUBLIC_PROJECTION_ENABLED=True,SECURE_SSL_REDIRECT=False,PUBLIC_IMAGE_SERVING_ENABLED=True,PUBLIC_IMAGE_PROJECTION_ENABLED=True,PUBLIC_IMAGE_API_SCHEMA_ENABLED=True,PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED=True,PUBLIC_IMAGE_TAKEDOWN_ENABLED=True,PUBLIC_SITE_ORIGIN='https://public.example.no',PUBLIC_MEDIA_ORIGIN='https://media.example.no')
class ManagedImageTests(TransactionTestCase):
    mark=home_fixtures.ImageHomeTests.mark
    create=home_fixtures.ImageHomeTests.create
    def setUp(self):
        workflow.OrganizationImageReleaseWorkflowTests.setUp(self)
        stores=settings.STORAGES|{'image_originals_private':{'BACKEND':'django.core.files.storage.FileSystemStorage','OPTIONS':{'location':Path(self.temporary.name)/'private','base_url':None}}}
        storage=override_settings(STORAGES=stores);storage.enable();self.addCleanup(storage.disable)
        ledger=PublicImageSafetyLedger(Path(self.temporary.name)/'safety'/'ledger.sqlite3');ledger.initialize();ledger.upgrade_schema_v2()
        anchor=workflow.InProcessAnchor();anchor_current_head(ledger,anchor,expected_repository_id=workflow.IN_PROCESS_REPOSITORY_ID)
        self.bridge=workflow.InProcessSafetyBridgeClient(SafetyBridgeOperations(ledger=ledger,anchor_backend=anchor,expected_repository_id=workflow.IN_PROCESS_REPOSITORY_ID))
        for module in ('releases','projection','serving','safety_guards','publication','takedown'):
            p=patch(f'crm.services.images.{module}.ImageSafetyBridgeClient',return_value=self.bridge);p.start();self.addCleanup(p.stop)
        home_fixtures.ImageHomeTests.setUp(self)
        if self._testMethodName in ('test_legacy_public_image_survives_transfer_then_new_home_replaces_without_reassociation','test_formal_safety_authority_stays_with_historical_tenant_after_transfer','test_archived_office_keeps_only_its_historical_formal_safety_authority'):
            from crm.test_phase6a1_foundation import fixture_bound,fixture_assignment
            from crm.models import OrganizationTenantAssignment
            self.org=fixture_bound(Organization,tenant=self.tenants[0],sharing_domain=self.domain,name='Synthetic legacy actor',note=None,is_published=True,thumbnail_image_url='https://official.example.no/legacy.jpg')
            self.org.refresh_from_db()
            own=fixture_assignment(OrganizationTenantAssignment,organization=self.org,tenant=self.tenants[0]);self.assignment_id=own.pk
            self.other_assignment=fixture_assignment(OrganizationTenantAssignment,organization=self.org,tenant=self.tenants[1])
        else:
            self.mark();result=self.create();self.org=Organization.objects.get(pk=result['entity_id']);self.assignment_id=result['assignment_id']
        self.scoped=self.ctx|{'entity_type':'organization','entity_id':self.org.pk,'assignment_id':self.assignment_id}
        self.client=APIClient();self.client.force_authenticate(self.user)
        self.root=f'/api/tenants/{self.tenants[0].pk}/managed-images/{self.org.pk}/'
    def upload(self,color='red'):
        body=BytesIO();Image.new('RGB',(200,140),color).save(body,format='PNG')
        result=self.client.post(self.root+'upload-process/',{'file':SimpleUploadedFile('synthetic.png',body.getvalue(),content_type='image/png'),'image_kind':'photo','zoom':'0.8'},format='multipart')
        self.assertEqual(result.status_code,200,result.content);return result.json()['approval_ref']
    def approve(self,ref,revision=0):
        result=self.client.post(self.root+'approve/',{'approval_ref':ref,'expected_revision':revision,'rights_confirmed':True,'alt_text':'Synthetic image','public_credit':'Synthetic credit'},format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4()))
        self.assertEqual(result.status_code,200,result.content);return result.json()
    def complete(self,revision):
        result=self.client.post(self.root+'complete/',{'expected_revision':revision,'confirmed':True},format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4()))
        self.assertEqual(result.status_code,200,result.content);return result.json()
    def test_draft_without_confirmed_identity_does_not_read_a_website(self):
        url = f"/api/tenants/{self.tenants[0].pk}/managed-image-drafts/discover/"
        draft = dict(draft_id=str(uuid4()), name="Synthetic actor", website_url="https://example.org/")
        with patch("crm.services.images.candidates.fetch_external_resource") as network:
            response = self.client.post(url, draft, format="json")
        network.assert_not_called()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "research_unavailable")

    def test_draft_checks_revocation_before_returning_local_result(self):
        url = f"/api/tenants/{self.tenants[0].pk}/managed-image-drafts/state/"

        def revoke(**kwargs):
            self.assertFalse(connection.in_atomic_block)
            self.member.role = "leser"
            self.member.save()
            return {"draft": "private-result"}

        with patch("crm.services.images.actor_drafts.command", side_effect=revoke) as local:
            response = self.client.post(url, {"draft_id": str(uuid4())}, format="json")
        local.assert_called_once()
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("private-result", str(response.content))

    def test_private_actor_draft_needs_creation_permission_and_fresh_image_home(self):
        import tempfile
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.draft_root = Path(temporary.name)
        root = patch("crm.services.import_v2.transient_image.root", return_value=self.draft_root)
        root.start()
        self.addCleanup(root.stop)
        from crm.services.images import actor_drafts
        from crm.services import canonical_writer as core
        from crm.models import ActorImageDraftReceipt
        url = f"/api/tenants/{self.tenants[0].pk}/managed-image-drafts/"
        draft = dict(draft_id=str(uuid4()), name="Synthetic actor")
        body = BytesIO()
        Image.new("RGB", (200, 140), "red").save(body, format="PNG")
        result = self.client.post(url+"upload-process/", {
            **draft, "image_kind": "logo", "file": SimpleUploadedFile("synthetic.png", body.getvalue(), "image/png")
        }, format="multipart")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertIn("no-store", result["Cache-Control"])
        self.assertFalse(OrganizationImageSelection.objects.filter(organization=self.org).exists())
        choice = dict(draft_id=draft["draft_id"], approval_ref=result.json()["approval_ref"],
                      rights_confirmed=True, alt_text="", public_credit="Source")
        self.member.role = "leser"
        self.member.save()
        self.assertEqual(self.client.post(url+"state/", draft, format="json").status_code, 403)
        from crm.services.shared_editorial_tags import SharedTagError
        with self.assertRaises(SharedTagError), core._boundary():
            actor_drafts.bind_managed(actor=self.user, ctx=self.scoped, data=choice)
        self.assertFalse(ActorImageDraftReceipt.objects.exists())
        self.member.role = "redigerer"
        self.member.save()
        with core._boundary():
            actor_drafts.bind_managed(actor=self.user, ctx=self.scoped, data=choice)
        selected = OrganizationImageSelection.objects.get(organization_id=self.org.pk)
        self.assertEqual(selected.public_credit, "Source")
        self.assertEqual(list(self.draft_root.iterdir()), [])
        self.assertEqual(ManagedImageWriteAudit.objects.get().selection_id, selected.pk)
        self.assertFalse(OrganizationImageRelease.objects.filter(organization=self.org).exists())
        self.assertEqual(self.client.get(self.root+"state/").json()["image_use"]["pending"], True)
        self.complete(selected.revision)

    def test_existing_upload_approval_and_completion_with_nested_transactions(self):
        ref=self.upload();r=self.approve(ref);done=self.complete(r['revision'])
        self.assertEqual(ManagedImageWriteAudit.objects.count(),2)
        self.assertEqual(OrganizationImageRelease.objects.filter(organization=self.org).count(),1)
        selection=OrganizationImageSelection.objects.get(pk=r['selection_id']);self.assertEqual(str(selection.creation_operation_id),r['operation_id'])
        prepared=ImageRenditionSet.objects.get(pk=selection.rendition_set_id);self.assertIsNotNone(prepared.creation_operation_id)
        state=self.client.get(self.root+'state/');self.assertEqual(state.status_code,200,state.content)
        self.assertTrue(state.json()['image_use']['ready']);self.assertEqual(state.json()['public_image']['kind'],'system_fallback')
        self.assertIn('managed-images',state.json()['editor_preview_image_url'])
    def test_direct_legacy_routes_and_actorless_image_services_stay_closed(self):
        from crm.services.images.candidates import get_organization_image_state
        from crm.services.images.candidates import ImageCandidatePermissionDenied
        old=self.root.replace('managed-images/','organizations/').rstrip('/')+'/images/state/'
        self.assertEqual(self.client.get(old).status_code,403)
        with self.assertRaises(ImageCandidatePermissionDenied):get_organization_image_state(actor=self.user,tenant_id=self.tenants[0].pk,organization_id=self.org.pk)
        with override_settings(STRICT_TENANT_ACCESS_ENABLED=False):
            with self.assertRaises(ImageCandidatePermissionDenied):get_organization_image_state(actor=self.user,tenant_id=self.tenants[0].pk,organization_id=self.org.pk)
        self.assertEqual(ManagedImageWriteAudit.objects.count(),0)

    def test_reader_preview_is_scoped_and_cannot_write_or_self_elevate(self):
        self.complete(self.approve(self.upload())['revision'])
        self.member.role='leser';self.member.save()
        state=self.client.get(self.root+'state/');self.assertEqual(state.status_code,200,state.content)
        preview=state.json()['editor_preview_image_url'];self.assertTrue(preview)
        self.assertEqual(self.client.get(preview).status_code,200)
        denied=self.client.post(self.root+'fallback/',{'expected_revision':1,'confirmed':True},format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4()))
        self.assertEqual(denied.status_code,403,denied.content)
        foreign=self.root.replace(f'/tenants/{self.tenants[0].pk}/',f'/tenants/{self.tenants[1].pk}/')
        self.assertEqual(self.client.get(foreign+'state/').status_code,403)
        self.assertEqual(ManagedImageWriteAudit.objects.count(),2)

    def test_audit_failure_rolls_back_selection_review_and_direct_mutations_are_denied(self):
        from crm.models import ImageReviewEvent,ImageAsset
        ref=self.upload()
        with patch.object(ManagedImageWriteAudit.objects,'create',side_effect=DatabaseError('synthetic')):
            result=self.client.post(self.root+'approve/',{'approval_ref':ref,'expected_revision':0,'rights_confirmed':True,'alt_text':'Synthetic','public_credit':'Synthetic'},format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4()))
        self.assertEqual(result.status_code,503,result.content)
        self.assertFalse(OrganizationImageSelection.objects.filter(organization=self.org).exists());self.assertFalse(ImageReviewEvent.objects.filter(organization=self.org).exists())
        self.assertFalse(ManagedImageWriteAudit.objects.exists())
        self.approve(ref)
        for sql in ("UPDATE crm_imageasset SET width=width+1", "UPDATE crm_organizationimageselection SET alt_text='bypass'", "DELETE FROM crm_imagereviewevent", "DELETE FROM crm_managedimagewriteaudit"):
            with self.assertRaises(DatabaseError),transaction.atomic():
                with connection.cursor() as cursor:cursor.execute(sql)
        self.assertTrue(ImageAsset.objects.exists());self.assertEqual(ManagedImageWriteAudit.objects.count(),1)

    def test_old_processing_uuid_cannot_append_to_incomplete_rendition_set(self):
        from crm.models import ImageRendition
        from crm.services.images import home_access
        selected=self.approve(self.upload());source=OrganizationImageSelection.objects.get(pk=selected['selection_id']).rendition_set
        original=ImageRendition.objects.filter(rendition_set=source).first()
        with home_access.boundary(action='upload-process',actor=self.user,tenant_id=self.tenants[0].pk,organization_id=self.org.pk):
            prepared=ImageRenditionSet.objects.create(tenant_id=source.tenant_id,asset_id=source.asset_id,fit_mode='cover',processing_version='synthetic',render_config_hash_sha256='c'*64)
        prepared.refresh_from_db();self.assertIsNotNone(prepared.creation_transaction_id)
        self.assertEqual(ImageRendition.objects.filter(rendition_set=prepared).count(),0)
        with self.assertRaisesMessage(DatabaseError,'Managed image metadata is immutable'),transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('crm.image_operation_id',%s,true)",[str(prepared.creation_operation_id)])
                cursor.execute("INSERT INTO crm_imagerendition (tenant_id,rendition_set_id,variant,output_format,width,height,file_size_bytes,artifact_storage_key,checksum_sha256,created_at) SELECT tenant_id,%s,variant,output_format,width,height,file_size_bytes,artifact_storage_key,checksum_sha256,created_at FROM crm_imagerendition WHERE id=%s",[prepared.pk,original.pk])
        self.assertEqual(ImageRendition.objects.filter(rendition_set=prepared).count(),0)

    def test_release_mapping_cannot_escape_managed_history_to_unmanaged_release(self):
        from crm.models import OrganizationImageReleaseRendition
        with override_settings(STRICT_TENANT_ACCESS_ENABLED=False):
            other=workflow.OrganizationImageReleaseWorkflowTests.run_workflow(self).release
        done=self.complete(self.approve(self.upload())['revision'])
        owned=OrganizationImageReleaseRendition.objects.filter(release__release_id=done['release_id']).first()
        snapshot=list(OrganizationImageReleaseRendition.objects.order_by('pk').values())
        with self.assertRaisesMessage(DatabaseError,'Managed release mappings are immutable'),transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('DELETE FROM crm_organizationimagereleaserendition WHERE release_id=%s AND variant=%s',[other.pk,owned.variant])
                cursor.execute('UPDATE crm_organizationimagereleaserendition SET release_id=%s WHERE id=%s',[other.pk,owned.pk])
        self.assertEqual(list(OrganizationImageReleaseRendition.objects.order_by('pk').values()),snapshot)

    def test_lost_commit_reply_uses_exact_receipt_and_replay_is_rejected(self):
        from django.db import InterfaceError
        ref=self.upload();op=str(uuid4());payload={'approval_ref':ref,'expected_revision':0,'rights_confirmed':True,'alt_text':'Synthetic','public_credit':'Synthetic'}
        commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost response')
        with patch.object(connection,'_commit',side_effect=lost):
            response=self.client.post(self.root+'approve/',payload,format='json',HTTP_X_IMAGE_OPERATION_ID=op)
        self.assertEqual(response.status_code,503,response.content);connection.close()
        receipt=self.client.post(self.root+'read-back/',{'operation_id':op},format='json')
        self.assertEqual(receipt.status_code,200,receipt.content);self.assertTrue(receipt.json()['committed']);self.assertTrue(receipt.json()['current']);self.assertEqual(receipt.json()['result']['revision'],1)
        self.assertEqual(self.client.post(self.root+'approve/',payload,format='json',HTTP_X_IMAGE_OPERATION_ID=op).status_code,409)
        self.assertEqual(ManagedImageWriteAudit.objects.count(),1)

    def test_default_gate_unsupported_actions_stale_and_lock_timeout(self):
        from crm import test_phase6a2_backfill as thread_helpers
        ref=self.upload()
        for action in ('publish','restore'):
            self.assertEqual(self.client.post(self.root+action+'/',{},format='json').status_code,404)
        with override_settings(CANONICAL_WRITER_ENABLED=False):self.assertEqual(self.client.get(self.root+'state/').status_code,404)
        payload={'approval_ref':ref,'expected_revision':99,'rights_confirmed':True,'alt_text':'Synthetic','public_credit':'Synthetic'}
        self.assertEqual(self.client.post(self.root+'approve/',payload,format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4())).status_code,409)
        from crm.services.images import home_access
        with transaction.atomic():
            from crm.models import SharingDomain
            SharingDomain.objects.select_for_update().get(pk=self.domain.pk)
            def wait():
                with home_access.boundary(action='approve',actor=self.user,tenant_id=self.tenants[0].pk,organization_id=self.org.pk):pass
            worker,errors=thread_helpers.LegacyBackfillTests.thread(self,wait);worker.join(5);self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors),1);self.assertIn('WRITE_OUTCOME_REQUIRES_READBACK',str(errors[0]));self.assertFalse(ManagedImageWriteAudit.objects.exists())

    def test_queued_image_request_reauthorizes_after_revocation(self):
        from crm import test_phase6a2_backfill as thread_helpers
        from crm.models import SharingDomain,SharingAgreementRevocation
        from crm.services.images import home_access
        with transaction.atomic():
            SharingDomain.objects.select_for_update().get(pk=self.domain.pk)
            def wait():
                with home_access.boundary(action='state',actor=self.user,tenant_id=self.tenants[0].pk,organization_id=self.org.pk):pass
            worker,errors=thread_helpers.LegacyBackfillTests.thread(self,wait)
            SharingAgreementRevocation.objects.create(acceptance=self.accepted,actor=self.user)
        worker.join(5);self.assertFalse(worker.is_alive());self.assertEqual(len(errors),1)
        self.assertFalse(ManagedImageWriteAudit.objects.exists())

    def test_formal_safety_authority_stays_with_historical_tenant_after_transfer(self):
        self.historical_authority(archived=False)

    def test_archived_office_keeps_only_its_historical_formal_safety_authority(self):
        self.historical_authority(archived=True)

    def historical_authority(self, *, archived):
        from django.contrib.auth import get_user_model
        from crm.models import SharingAgreementAcceptance,OrganizationImageHome
        from urllib.parse import urlsplit
        managed=self.root;self.root=f'/api/tenants/{self.tenants[0].pk}/organizations/{self.org.pk}/images/'
        approved=self.approve(self.upload());self.complete(approved['revision'])
        with override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=False):public=self.client.get(f'/api/public/actors/id/{self.org.pk}/').json()
        url=urlsplit(public['image']['square']['url']).path
        initial=image_home.establish_legacy_home(expected_stamp=str(self.org.canonical_write_stamp),operation_id=str(uuid4()),approval_reference='SYNTHETIC ONLY',code_baseline='b'*40,**self.scoped)
        self.mark();image_home.transfer_home(expected_revision=initial,target_assignment_id=self.other_assignment.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped)
        target=get_user_model().objects.create_user(username='synthetic-home-admin')
        TenantMembership.objects.create(user=target,tenant=self.tenants[1],role='gruppeadmin');SharingAgreementAcceptance.objects.create(user=target,tenant=self.tenants[1],agreement=self.agreement)
        payload={'expected_revision':approved['revision'],'confirmed':True,'reason_code':'rights_request'}
        if archived:
            from crm.test_archive_actions import command
            from crm.services import sharing_access
            archive=f'/api/tenants/{self.tenants[0].pk}/actor-archive/{self.org.pk}/'
            impact=self.client.get(archive).json()
            self.assertEqual(self.client.post(archive, command(impact,'archive'), format='json').status_code,200)
            self.assertEqual(self.client.get(managed+'state/').status_code,403)
            for capability in (sharing_access.Capability.READ_PRIVATE_OVERLAY, sharing_access.Capability.EDIT_PUBLISHED_CORE):
                self.assertFalse(sharing_access.assess_access(capability=capability, **self.scoped).allowed)
            b_scope=dict(self.scoped,tenant_id=self.tenants[1].pk,assignment_id=self.other_assignment.pk,user_id=target.pk)
            context=image_home.home_context(**b_scope)
            self.assertEqual([t['assignment_id'] for t in context['targets']],[self.other_assignment.pk])
            with self.assertRaisesMessage(image_home.ImageHomeError,'INVALID_ASSIGNMENT'):
                image_home.transfer_home(**b_scope,expected_revision=context['revision'],target_assignment_id=self.assignment_id,
                                         confirmed=True,operation_id=str(uuid4()))
        self.client.force_authenticate(target)
        foreign=f'/api/tenants/{self.tenants[1].pk}/managed-images/{self.org.pk}/takedown/'
        self.assertEqual(self.client.post(foreign,payload,format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4())).status_code,403)
        self.assertEqual(APIClient().get(url).status_code,200)
        self.client.force_authenticate(self.user);self.root=managed
        self.assertEqual(self.client.post(managed+'takedown/',payload,format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4())).status_code,403)
        self.member.role='gruppeadmin';self.member.save()
        response=self.client.post(managed+'takedown/',payload,format='json',HTTP_X_IMAGE_OPERATION_ID=str(uuid4()))
        self.assertEqual(response.status_code,200,response.content);self.assertEqual(APIClient().get(url).status_code,404)
        self.assertEqual(OrganizationImageHome.objects.get().assignment_id,self.other_assignment.pk)
        audit=ManagedImageWriteAudit.objects.get();self.assertEqual(audit.tenant_id,self.tenants[0].pk);self.assertEqual(audit.target_tenant_id,self.tenants[0].pk)

    def test_legacy_public_image_survives_transfer_then_new_home_replaces_without_reassociation(self):
        import hashlib
        from django.contrib.auth import get_user_model
        from urllib.parse import urlsplit
        from crm.models import ImageAsset,ImageRendition,ImageReviewEvent,OrganizationImageReleaseRendition,SharingAgreementAcceptance
        managed=self.root;self.root=f'/api/tenants/{self.tenants[0].pk}/organizations/{self.org.pk}/images/'
        approved=self.approve(self.upload());self.complete(approved['revision'])
        self.assertEqual(ManagedImageWriteAudit.objects.count(),0)
        old_release=OrganizationImageRelease.objects.get(organization=self.org)
        with override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=False):before=self.client.get(f'/api/public/actors/id/{self.org.pk}/').json()
        self.assertEqual(before['image']['kind'],'asset');old_url=urlsplit(before['image']['square']['url']).path
        home=image_home.establish_legacy_home(expected_stamp=str(self.org.canonical_write_stamp),operation_id=str(uuid4()),approval_reference='SYNTHETIC ONLY',code_baseline='b'*40,**self.scoped)
        self.mark();self.root=managed
        models=(ImageAsset,ImageRenditionSet,ImageRendition,OrganizationImageSelection,ImageReviewEvent,OrganizationImageRelease,OrganizationImageReleaseRendition)
        snapshot={m.__name__:list(m.objects.order_by('pk').values()) for m in models}
        ledger_path=Path(self.temporary.name)/'safety'/'ledger.sqlite3';ledger_before=hashlib.sha256(ledger_path.read_bytes()).hexdigest()
        self.user.is_staff=False;self.user.is_superuser=False;self.user.save()
        image_home.transfer_home(expected_revision=home,target_assignment_id=self.other_assignment.pk,operation_id=str(uuid4()),confirmed=True,**self.scoped)
        self.assertEqual({m.__name__:list(m.objects.order_by('pk').values()) for m in models},snapshot)
        self.assertEqual(hashlib.sha256(ledger_path.read_bytes()).hexdigest(),ledger_before)
        self.assertEqual(self.client.get(f'/api/public/actors/id/{self.org.pk}/').json(),before)
        self.assertEqual(APIClient().get(old_url).status_code,200)
        self.assertEqual(self.client.get(managed+'state/').status_code,403)
        other=get_user_model().objects.create_user(username='synthetic-new-home')
        TenantMembership.objects.create(user=other,tenant=self.tenants[1],role='redigerer')
        SharingAgreementAcceptance.objects.create(user=other,tenant=self.tenants[1],agreement=self.agreement)
        self.client.force_authenticate(other);self.root=f'/api/tenants/{self.tenants[1].pk}/managed-images/{self.org.pk}/'
        state=self.client.get(self.root+'state/');self.assertEqual(state.status_code,200,state.content)
        self.assertIsNone(state.json()['active_selection']);self.assertEqual(state.json()['expected_revision'],approved['revision'])
        self.assertEqual(state.json()['public_image']['image'],before['image'])
        self.assertEqual(self.client.get(self.root+'legacy-candidates/').json(),{'candidates':[]})
        ref=self.upload('blue');second=self.approve(ref,approved['revision']);done=self.complete(second['revision'])
        self.assertNotEqual(done['release_id'],str(old_release.release_id));old_release.refresh_from_db();self.assertEqual(old_release.tenant_id,self.tenants[0].pk)
        newest=OrganizationImageRelease.objects.get(release_id=done['release_id']);self.assertEqual(newest.tenant_id,self.tenants[1].pk)
        self.assertEqual(Organization.objects.get(pk=self.org.pk).tenant_id,self.tenants[0].pk)
        current=self.client.get(f'/api/public/actors/id/{self.org.pk}/').json();self.assertEqual(current['canonical_id'],self.org.pk);self.assertEqual(current['image']['kind'],'asset')
        self.assertEqual(APIClient().get(urlsplit(current['image']['square']['url']).path).status_code,200)
        self.assertEqual(APIClient().get(old_url).status_code,404)
