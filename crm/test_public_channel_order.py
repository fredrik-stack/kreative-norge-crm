"""The HTML contact list and public API have different legacy presentation orders."""
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from crm import test_contact_writes as fixtures
from crm.models import OrganizationPersonContactPublication, PersonContact
from crm.services import contact_writes
from crm.services.contact_identity import contact_identity


@override_settings(
    STRICT_TENANT_ACCESS_ENABLED=True, SHARING_ACCESS_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
    CONTACT_WRITER_ENABLED=True, SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    SECURE_SSL_REDIRECT=False, CANONICAL_PUBLIC_PROJECTION_ENABLED=True, CONTACT_PUBLIC_PROJECTION_ENABLED=True,
)
class PublicChannelOrderTests(TransactionTestCase):
    setUp = fixtures.ContactWriteTests.setUp

    def before_contact_mapping(self):
        for value in ("Zulu@example.invalid", "aardvark@example.invalid"):
            contact = PersonContact.objects.create(
                tenant=self.tenant, person=self.person, type="EMAIL", **contact_identity("EMAIL", value)
            )
            OrganizationPersonContactPublication.objects.create(organization_person=self.edges[0], contact=contact)

    def test_api_and_draft_use_database_order_while_site_shows_primary_first(self):
        actor = self.actors[0]
        client = APIClient()
        visible = PersonContact.objects.filter(person=self.person).exclude(pk=self.contacts[1].pk)
        expected = list(visible.order_by("type", "value").values_list("value", flat=True))
        response = client.get(reverse("public-actors-canonical-detail", kwargs={"canonical_id": actor.pk}))
        self.assertEqual(response.status_code, 200)
        contacts = response.json()["people"][0]["public_contacts"]
        self.assertEqual([item["value"] for item in contacts], expected)
        state = contact_writes.read_contact_profile(**self.ctx)
        edge = next(r for r in state["relations"] if r["organization_id"] == actor.pk)
        relation = {k: edge[k] for k in ("organization_id", "title", "role", "status", "publish_person")}
        relation["public_contact_keys"] = [str(pk) for pk in reversed(edge["public_contact_ids"])]
        preview = contact_writes.preview_contact(
            full_name=state["full_name"], contact_patch={"action": "KEEP"}, relation=relation, **self.ctx
        )
        self.assertEqual([item["value"] for item in preview["people"][0]["public_contacts"]], expected)
        html = client.get(reverse("public-actor-detail", kwargs={"actor_id": actor.pk})).content.decode()
        positions = [html.index("mailto:" + c.value) for c in visible.order_by("-is_primary", "pk")]
        self.assertEqual(len(positions), 3)
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn(self.contacts[1].value, html)
