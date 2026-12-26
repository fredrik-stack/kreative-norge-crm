"""Manual, read-only registry lookup in the tenant's Editor."""
import json
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from crm.models import Organization, Tenant, TenantMembership
from crm.services.images.fetch import SecureImageFetchError


def response(payload):
    return SimpleNamespace(body=json.dumps(payload).encode())


ACTIVE = {
    "organisasjonsnummer": "974760673", "navn": "Eksempel",
    "hjemmeside": "www.example.org", "aktivitet": ["Beskrivelse må ikke kopieres"],
    "epostadresse": "ignored@example.org", "telefon": "Ikke brukt",
    "beliggenhetsadresse": {"kommune": "SØRØYA", "adresse": ["Privat gate"]},
}


@override_settings(SECURE_SSL_REDIRECT=False)
class EditorRegistryTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Tester", slug="brreg")
        self.other = Tenant.objects.create(name="Andre", slug="other-brreg")
        self.user = get_user_model().objects.create_user(username="editor-test")
        self.membership = TenantMembership.objects.create(user=self.user, tenant=self.tenant, role="redigerer")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.url = f"/api/tenants/{self.tenant.pk}/organizations/brreg/"
        fetch = patch("crm.services.editor_brreg.fetch_external_resource")
        self.fetch = fetch.start()
        self.addCleanup(fetch.stop)

    def lookup(self, data):
        return self.client.post(self.url, data, format="json")

    def test_nine_digits_mod11_and_exactly_one_allowed_input(self):
        for data in ({}, {"name": "  "}, {"name": 34}, {"org_number": "123456789"},
                     {"org_number": "000000000"}, {"org_number": "974760673", "note": "private"},
                     {"name": "Actor", "org_number": "974760673"}, {"internal_tags": ["x"]}):
            self.assertEqual(self.lookup(data).status_code, 400)
        self.fetch.assert_not_called()

    def test_denied_before_lookup(self):
        data = {"name": "Example"}
        self.assertEqual(self.client.post(f"/api/tenants/{self.other.pk}/organizations/brreg/", data, format="json").status_code, 403)
        self.membership.role = "leser"
        self.membership.save()
        self.assertEqual(self.lookup(data).status_code, 403)
        self.membership.role = "redigerer"
        self.membership.is_active = False
        self.membership.save()
        self.assertEqual(self.lookup(data).status_code, 403)
        self.client.force_authenticate(None)
        self.assertIn(self.lookup(data).status_code, (401, 403))
        self.fetch.assert_not_called()

    def test_number_lookup_underenhet_and_projection(self):
        self.fetch.side_effect = [SecureImageFetchError("http_error", "404", http_status=404), response(ACTIVE)]
        result = self.lookup({"org_number": "974 760 673"})
        self.assertEqual(result.status_code, 200)
        self.assertIn("no-store", result["Cache-Control"])
        self.assertEqual(result.data["candidates"], [{
            "name": "Eksempel", "org_number": "974760673", "unit_type": "underenhet",
            "website_url": "https://www.example.org/", "municipalities": "SØRØYA",
        }])
        for call, collection in zip(self.fetch.call_args_list, ("enheter", "underenheter")):
            self.assertEqual(call.args[0], f"https://data.brreg.no/enhetsregisteret/api/{collection}/974760673")
            self.assertEqual(call.kwargs["max_redirects"], 0)
            self.assertEqual(call.kwargs["expected"], "brreg_json")
        self.assertFalse(Organization.objects.exists())

    def test_name_lookup_checks_both_collections_without_writing_or_following_pagination(self):
        self.fetch.side_effect = [
            response({"_embedded": {"enheter": [ACTIVE, {**ACTIVE, "slettedato": "2026-03-01"}]}}),
            response({"page": {"totalElements": 0}}),
        ]
        result = self.lookup({"name": "Sør & Nord/AS"})
        self.assertEqual(result.status_code, 200)
        self.assertEqual([c["unit_type"] for c in result.data["candidates"]], ["enhet"])
        self.assertEqual(self.fetch.call_count, 2)
        for call in self.fetch.call_args_list:
            self.assertEqual(parse_qs(urlsplit(call.args[0]).query), {"navn": ["Sør & Nord/AS"], "size": ["5"]})
        self.assertFalse(Organization.objects.exists())

    def test_deleted_missing_conflict_and_transport_are_distinct(self):
        data = {"org_number": "974760673"}
        self.fetch.return_value = response({**ACTIVE, "slettedato": "2026-01-01"})
        self.assertEqual(self.lookup(data).data["code"], "deleted")
        self.fetch.return_value = response({**ACTIVE, "organisasjonsnummer": "999999999"})
        self.assertEqual(self.lookup(data).status_code, 502)
        self.fetch.side_effect = SecureImageFetchError("http_error", "404", http_status=404)
        self.assertEqual(self.lookup(data).data["candidates"], [])
        self.fetch.side_effect = SecureImageFetchError("timeout", "secret")
        result = self.lookup(data)
        self.assertEqual(result.status_code, 502)
        self.assertNotIn("secret", result.content.decode())
