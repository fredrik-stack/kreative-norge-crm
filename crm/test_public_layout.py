from types import SimpleNamespace

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from config.public_layout import read_public_contact_layout
from crm import test_contact_writes as fixtures
from crm.services.contact_public import target_people


class LayoutTests(SimpleTestCase):
    def test_short_private_order_only(self):
        self.assertEqual(read_public_contact_layout(""), {})
        self.assertEqual(read_public_contact_layout("[[2,8,[4,3]],[2,9,[]]]"), {(2, 8): (4, 3), (2, 9): ()})
        for value in ("not json", "{}", "[[1,1,[true]]]", "[[0,2,[]]]", "[[2,4,[-1]]]",
                      "[[2,4,[1,1]]]", "[[1,2,[]],[1,2,[]]]", "[[1,2,[1],3]]", " "*33000):
            with self.subTest(length=len(value)), self.assertRaises(ImproperlyConfigured):
                read_public_contact_layout(value)

    def test_order_does_not_add_or_remove_people_or_affect_api(self):
        actor = SimpleNamespace(is_published=True, sharing_domain_id=1)
        actor._contact_target_edges = [
            SimpleNamespace(pk=pk, person=SimpleNamespace(full_name=name, municipality=""),
                            _contact_target_publications=[], role="", title="", status="ACTIVE", publish_person=True)
            for pk, name in [(7, "A"), (4, "B"), (6, "C"), (9, "D")]
        ]
        def names(**options):
            return [person["full_name"] for person in target_people(actor, edge_order=(14, 6, 7), **options)]
        self.assertEqual(names(html=True), ["C", "A", "B", "D"])
        self.assertEqual(names(), ["A", "B", "C", "D"])
        actor.is_published = False
        self.assertEqual(names(html=True), [])


@override_settings(
    STRICT_TENANT_ACCESS_ENABLED=True, SHARING_ACCESS_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
    CONTACT_WRITER_ENABLED=True, SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    SECURE_SSL_REDIRECT=False, CANONICAL_PUBLIC_PROJECTION_ENABLED=True, CONTACT_PUBLIC_PROJECTION_ENABLED=True,
)
class PublicEmptyLayoutTests(TransactionTestCase):
    setUp = fixtures.ContactWriteTests.setUp

    def before_contact_mapping(self):
        self.edges[0].publish_person = False
        self.edges[0].save(update_fields=["publish_person"])

    def test_empty_message_is_display_only_and_scoped_to_this_actor_and_domain(self):
        client = APIClient()
        actor = self.actors[0]
        url = reverse("public-actor-detail", kwargs={"actor_id": actor.pk})
        message = "Ingen publiserte kontaktpersoner ennå."
        with override_settings(PUBLIC_CONTACT_LAYOUT={(self.domain.pk+1, actor.pk): ()}):
            self.assertContains(client.get(url), message)
        with override_settings(PUBLIC_CONTACT_LAYOUT={(self.domain.pk, actor.pk): ()}):
            response = client.get(url)
            self.assertNotContains(response, message)
            self.assertNotContains(response, self.person.full_name)
            self.assertNotContains(response, self.contacts[0].value)
