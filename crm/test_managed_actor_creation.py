from io import BytesIO
from pathlib import Path
import tempfile
from unittest.mock import patch
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import TransactionTestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from crm import test_image_home, test_places
from crm.models import Organization, OrganizationImageSelection, OrganizationImageHome, OrganizationPlace
from crm.services import places


@override_settings(**test_places.FLAGS, TENANT_NOTE_OVERLAYS_ENABLED=True, SHARED_EDITORIAL_TAGS_ENABLED=True,
                   IMAGE_ASSET_FEATURE_ENABLED=True, PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED=False)
class ManagedActorCreationTests(TransactionTestCase):
    def setUp(self):
        test_image_home.ImageHomeTests.setUp(self)
        test_image_home.ImageHomeTests.mark(self)
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        self.base = f"/api/tenants/{self.tenants[0].pk}/"
        self.root = self.base+"managed-profiles/organization/"
        self.command = dict(operation_id=str(uuid4()), note="Only for this office",
                            values=dict(name="New actor", org_number="974760673", email="test@example.org",
                                        website_url="https://example.org/", description="Stage"),
                            tags=dict(shared_ids=[], internal_names=["Local"]), place=None, image_draft=None)

    def submit(self, payload=None):
        return self.api.post(self.root+"new/", payload or self.command, format="json")

    def test_profile_fields_overlay_tags_place_and_receipt(self):
        place = places.create(operation_id=str(uuid4()), manual=test_places.PlaceTests.manual(self), **self.ctx)["place"]
        self.command["place"] = dict(id=place["id"], revision_token=place["revision_token"])
        result = self.submit()
        self.assertEqual(result.status_code, 201, result.content)
        actor = Organization.objects.get(pk=result.data["entity_id"])
        self.assertIsNone(actor.note)
        self.assertFalse(actor.is_published)
        self.assertEqual(actor.municipalities, "")
        self.assertFalse(OrganizationPlace.objects.get(organization=actor).is_public)
        self.assertEqual(OrganizationImageHome.objects.get(organization=actor).assignment.tenant_id, self.tenants[0].pk)
        url = self.root + f"{actor.pk}/"
        profile = self.api.get(url).json()
        self.assertEqual(profile["note"]["value"], self.command["note"])
        self.assertEqual(profile["internal"][0]["name"], "Local")
        self.assertEqual(profile["core"]["org_number"], self.command["values"]["org_number"])
        self.assertEqual(profile["core"]["website_url"], "https://example.org/")
        self.assertEqual(self.submit().status_code, 409)
        checked = self.api.post(self.base+"canonical-assignment-read-back/",
                                {"operation_id":self.command["operation_id"]}, format="json")
        self.assertEqual(checked.json()["entity_id"], actor.pk)
        self.assertEqual(self.submit(dict(self.command, operation_id=str(uuid4()))).status_code, 400)
        self.assertEqual(Organization.objects.count(), 1)
        changed = self.api.put(url, dict(values={"website_url":"https://other.example.org/"},
            operation_id=str(uuid4()),revision=profile["revision"],confirmed_public=False,
            note_patch=None, tag_patch=None),format="json")
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(self.api.get(url).json()["core"]["website_url"], "https://other.example.org/")

    def test_same_name_only_when_distinct_number_after_archive(self):
        from crm.test_archive_actions import command
        actor = self.submit().json()["entity_id"]
        url = self.base + f"actor-archive/{actor}/"
        archived = self.api.post(url, command(self.api.get(url).json(), "archive"), format="json")
        self.assertEqual(archived.status_code, 200, archived.content)
        for number in ("974760673", None):
            result = self.submit(dict(self.command, operation_id=str(uuid4()), values=self.command["values"]|{"org_number":number}))
            self.assertEqual(result.json()["code"], "ARCHIVED_MATCH")
        created = self.submit(dict(self.command, operation_id=str(uuid4()), values=self.command["values"]|{"org_number":"923609016"}))
        self.assertEqual(created.status_code, 201, created.content)

    def test_invalid_image_and_unauthorized_fields_roll_back_all_changes(self):
        result = self.submit(dict(self.command, image_draft={"bad": True}))
        self.assertEqual(result.status_code, 400, result.content)
        self.assertEqual(self.submit(dict(self.command, values=self.command["values"]|{"is_published":True})).status_code,400)
        for value in ["000000000", "abc", "974760672"]:
            invalid = self.submit(dict(self.command, values=self.command["values"]|{"org_number":value}))
            self.assertEqual(invalid.status_code, 400)
            self.assertEqual(invalid.data["code"], "INVALID_ORGANIZATION_NUMBER")
        self.member.role = "leser"
        self.member.save()
        self.assertEqual(self.submit().status_code, 403)
        self.assertFalse(Organization.objects.exists())
        self.assertFalse(OrganizationImageHome.objects.exists())

    def test_brreg_checks_active_access_on_both_sides_of_transport(self):
        def lookup(query):
            self.assertFalse(connection.in_atomic_block)
            self.assertEqual(query, {"name":"New actor"})
            self.member.role = "leser"
            self.member.save()
            return [{"name":"Private result"}]

        with patch("crm.services.editor_brreg.lookup",side_effect=lookup) as transport:
            for _ in range(2):
                data = dict(organization_id=None, query={"name":"New actor"})
                response = self.api.post(self.root+"brreg/", data, format="json")
                self.assertEqual(response.status_code,403)
                self.assertNotIn("Private result",str(response.content))
            transport.assert_called_once()

    def test_draft_approval_and_creation_commit_together(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stores = {key:{"BACKEND":"django.core.files.storage.FileSystemStorage","OPTIONS":{"location":str(root/key)}}
                      for key in ("image_originals_private","image_renditions_public")}
            data = BytesIO()
            Image.new("RGB",(128,128),"blue").save(data,format="PNG")
            key = str(uuid4())
            with override_settings(STORAGES=stores), patch("crm.services.import_v2.transient_image.root", return_value=root):
                result = self.api.post(self.base+"managed-image-drafts/upload-process/", dict(
                    draft_id=key,name="New actor",file=SimpleUploadedFile("b.png",data.getvalue(),"image/png"),
                    image_kind="logo"),format="multipart")
                self.assertEqual(result.status_code,200,result.content)
                choice = dict(draft_id=key, approval_ref=result.data["approval_ref"], rights_confirmed=True,
                              public_credit="Synthetic", alt_text="")
                # Refusing rights must neither save the actor nor consume the draft.
                refused = self.submit(dict(self.command, image_draft=dict(choice, rights_confirmed=False)))
                self.assertEqual(refused.status_code, 400, refused.content)
                self.assertEqual(refused.data["code"], "INVALID_IMAGE_DRAFT")
                self.assertFalse(Organization.objects.exists())
                self.assertFalse(OrganizationImageSelection.objects.exists())
                result = self.submit(dict(self.command,image_draft=choice))
                self.assertEqual(result.status_code,201,result.content)
                selected = OrganizationImageSelection.objects.get(organization_id=result.data["entity_id"])
                self.assertEqual(selected.public_credit, "Synthetic")
                self.assertFalse(selected.public_releases.exists())
