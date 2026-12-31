"""Synthetic C3 checks. External services are always replaced at the boundary."""
from importlib import import_module
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from crm.models import Organization, Tenant, TenantMembership
from crm.services import editor_brreg, open_graph
from crm.services.images import candidates

legacy = import_module("crm.services.import.ai_suggestions")


@override_settings(IMAGE_ASSET_FEATURE_ENABLED=True, SECURE_SSL_REDIRECT=False,
                   BRAVE_IMAGE_SEARCH_API_KEY="fake", OPENAI_IMPORT_ENABLED=True, OPENAI_API_KEY="fake")
class EditorC3Tests(TestCase):
    def setUp(self):
        self.office = Tenant.objects.create(slug="c3", name="Test")
        self.actor = get_user_model().objects.create_user(username="synthetic")
        TenantMembership.objects.create(user=self.actor, tenant=self.office, role="redigerer")
        self.enterContext(self.settings(BRAVE_IMAGE_SEARCH_USER_ID=self.actor.pk))
        self.client = APIClient()
        self.client.force_authenticate(self.actor)
        self.org = Organization.objects.create(tenant=self.office, name="Prøveforetak",
            org_number="974760673", website_url="https://sample.example.org/")
        self.api = f"/api/tenants/{self.office.pk}/organizations/"
        self.path = self.api + f"{self.org.pk}/images/"
        self.brave = self.enterContext(patch.object(candidates, "search_brave_images", return_value=()))
        self.fetch = self.enterContext(patch.object(candidates, "fetch_external_resource",
                                                    side_effect=AssertionError("network")))

    def test_unknown_actor_and_arbitrary_draft_cannot_trigger_images(self):
        for path, data in [(self.path, {}), (self.api+"image-drafts/",
                dict(draft_id=str(uuid4()), name=self.org.name, website_url=self.org.website_url))]:
            for method in ("brave-search", "discover"):
                with self.subTest(path=path, method=method):
                    result = self.client.post(path + method + "/", dict(data, query=self.org.name,
                        query_edited=True), format="json")
                    self.assertIn(result.status_code, (400, 403))
        self.fetch.assert_not_called()
        self.brave.assert_not_called()

    def test_editor_registry_never_returns_sole_trader_contacts(self):
        for kind, form in (("enheter", "ENK"), ("enheter", ""), ("underenheter", "BEDR")):
            row = dict(navn="Prøveforetak", organisasjonsnummer="974760673",
                organisasjonsform={"kode":form}, beliggenhetsadresse={"kommune":"Test"},
                forretningsadresse={"kommune":"Test"}, hjemmeside="example.org",
                epostadresse="secret@example.org", telefon="12345678")
            for request in ({"org_number": "974760673"}, {"name":"Prøveforetak ENK"}):
                def fetch(url, *, exact):
                    if "/"+kind in url:
                        return row if exact else {"_embedded": {kind:[row]}}
                    return None if exact else {"page":{"totalElements":0}}
                with self.subTest(kind=kind, form=form, request=request), patch.object(editor_brreg, "_read", fetch):
                    unit, = editor_brreg.lookup(request, preserve_path=True)
                    self.assertEqual(unit["org_number"], "974760673")
                    self.assertFalse(set(unit)-{"name","org_number","unit_type","legal_form","status"})
                    if form:
                        self.assertEqual(unit["legal_form"],form)

    def test_legacy_provider_and_website_path_are_closed_even_if_configured(self):
        with patch.object(legacy, "_build_openai_input") as provider, patch.object(open_graph, "_fetch_url") as fetch:
            legacy.generate_ai_suggestions(self.office,
                {"organization":{"name":"Prøveforetak","website_url":self.org.website_url},
                 "person":{"full_name":"Prøve Person"}}, {"organization":{},"person":{}})
            provider.assert_not_called()
            fetch.assert_not_called()
        with patch.object(open_graph, "fetch_open_graph") as read:
            response = self.client.post(self.api + f"{self.org.pk}/refresh-preview/", {}, format="json")
            self.assertEqual(response.status_code, 403)
            read.assert_not_called()

    def test_positive_clearance_rechecked_before_images_and_on_signed_refs(self):
        from datetime import timedelta
        from django.utils import timezone
        approved = approved_fixture(self, self.org)
        search = self.path + "brave-search/"
        def issue(name):
            return self.client.post(search, dict(query=name, query_edited=True), format="json")
        self.assertEqual(issue(self.org.name).status_code, 200)
        self.brave.assert_called_once()
        self.brave.reset_mock()
        for query in ("Something else", "Owner ENK", self.org.name+" Guest"):
            self.assertEqual(issue(query).status_code, 400)
        pasted = self.client.post(self.path + "url-candidate/",
            {"image_url":"https://sample.example.org/file.png"}, format="json")
        token = pasted.data["candidate"]["candidate_ref"]
        with grant_env(approved | {"form":"BEDR","parent":{"form":"AS","number":"919322837"}}):
            self.assertEqual(issue(self.org.name).status_code,200)
            self.brave.assert_called_once()
            self.brave.reset_mock()
            # Old approval and new approval are both individually valid. No replay.
            result = self.client.post(self.path + "candidate-preview/", {"candidate_ref":token}, format="json")
            self.assertEqual(result.status_code,400)
            self.assertEqual(result.data["code"], "expired_ref")
        for changes in ({"form":"ENK"}, {"form":"BEDR","parent":{"form":"ENK","number":"919322837"}},
                        {"form":"BEDR"}, {"form":"UNKNOWN"}, {"form":{}},
                        {"expires":(timezone.now()+timedelta(hours=25)).isoformat()},
                        {"actor":self.org.pk+1}, {"tenant":self.office.pk+1},
                        {"number":"919322837"}, {"name":"Different"}, {"website":"https://unrelated.example/"},
                        {"expires":(timezone.now()-timedelta(seconds=1)).isoformat()}):
            with self.subTest(changes=changes), grant_env(approved | changes):
                self.assertEqual(issue(self.org.name).status_code,400)
                result = self.client.post(self.path + "candidate-preview/", {"candidate_ref":token}, format="json")
                self.assertEqual(result.status_code,400)
        self.fetch.assert_not_called()
        self.brave.assert_not_called()

    def test_contact_details_and_ambiguous_person_name_not_sent_to_registry(self):
        with patch.object(editor_brreg, "_read") as read:
            for name in ("Prøve Person", "Maria da Silva", "Lise Sa Vest", "Kunst AS 12 34 56 78", "post@example.org", "Ola AS\nB"):
                with self.assertRaises(editor_brreg.RegistryError):
                    editor_brreg.lookup({"name":name})
        read.assert_not_called()


def grant_env(grant):
    import json
    return override_settings(EDITOR_IMAGE_CLEARANCES=json.dumps([grant]))


def approved_fixture(test, org):
    from datetime import timedelta
    from django.utils import timezone
    org.org_number = "974760673"
    org.save(update_fields=["org_number"])
    now = timezone.now()
    grant = dict(actor=org.pk, tenant=org.tenant_id, name=org.name, number=org.org_number,
                 website=org.website_url or "", place=org.municipalities or "", form="AS", parent=None,
                 issued=now.isoformat(), expires=(now+timedelta(minutes=5)).isoformat())
    test.enterContext(grant_env(grant))
    return grant
