from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from config.public_layout import read_blank_contact_lists
from crm import test_contact_writes as fixtures
from crm.models import Person, OrganizationPerson, PersonTenantAssignment
from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
from crm.services.contact_public import target_edges


class LayoutTests(SimpleTestCase):
    def test_only_domain_and_actor_pairs(self):
        self.assertEqual(read_blank_contact_lists(""), frozenset())
        self.assertEqual(read_blank_contact_lists("[[2,8],[2,9]]"), {(2, 8), (2, 9)})
        for value in ("not json", "{}", "[[1,1,[true]]]", "[[0,2]]", "[[1,true]]", "[[2,4,[-1]]]",
                      "[[2,4,[1,1]]]", "[[1,2,[]],[1,2,[]]]", "[[1,2,[1],3]]", " "*33000):
            with self.subTest(length=len(value)), self.assertRaises(ImproperlyConfigured):
                read_blank_contact_lists(value)


@override_settings(
    STRICT_TENANT_ACCESS_ENABLED=True, SHARING_ACCESS_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
    CONTACT_WRITER_ENABLED=True, SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    SECURE_SSL_REDIRECT=False, CANONICAL_PUBLIC_PROJECTION_ENABLED=True, CONTACT_PUBLIC_PROJECTION_ENABLED=True,
)
class PublicLayoutTests(TransactionTestCase):
    setUp = fixtures.ContactWriteTests.setUp

    def before_contact_mapping(self):
        names = [
            "Åse Mo", "Zoë Mo", "Øyvind Mo", "Ægir Mo", "Áilu Mo", "Čiera Mo",
            "Émile Mo", "Máret Mo", "Šimun Mo", "Žana Mo", "Anne Ås", "Anne Li",
            "Máreš Mo", "Ailo Mo", "Bente Mo", "Anne Li",
        ]
        for name in names:
            person = fixture_bound(Person, tenant=self.tenant, sharing_domain=self.domain, full_name=name)
            fixture_assignment(PersonTenantAssignment, person=person, tenant=self.tenant)
            OrganizationPerson.objects.create(
                tenant=self.tenant, sharing_domain=self.domain, organization=self.actors[1],
                person=person, publish_person=True,
            )
        self.edges[0].publish_person = False
        self.edges[0].save(update_fields=["publish_person"])

    def test_empty_message_is_display_only_and_scoped_to_this_actor_and_domain(self):
        client = APIClient()
        actor = self.actors[0]
        url = reverse("public-actor-detail", kwargs={"actor_id": actor.pk})
        message = "Ingen publiserte kontaktpersoner ennå."
        with override_settings(PUBLIC_BLANK_CONTACT_LISTS={(self.domain.pk+1, actor.pk)}):
            self.assertContains(client.get(url), message)
        with override_settings(PUBLIC_BLANK_CONTACT_LISTS={(self.domain.pk, actor.pk)}):
            response = client.get(url)
            self.assertNotContains(response, message)
            self.assertNotContains(response, self.person.full_name)
            self.assertNotContains(response, self.contacts[0].value)

    def test_rendered_names_in_norwegian_order_on_site_and_api(self):
        actor = self.actors[1]
        expected = [
            "Ailo Mo", "Áilu Mo", "Anne Li", "Anne Li", "Anne Ås", "Bente Mo", "Čiera Mo",
            "Émile Mo", "Máreš Mo", "Máret Mo", "Šimun Mo", "Synthetic person", "Žana Mo",
            "Zoë Mo", "Ægir Mo", "Øyvind Mo", "Åse Mo",
        ]
        client = APIClient()
        url = reverse("public-actors-canonical-detail", kwargs={"canonical_id": actor.pk})
        self.assertEqual([r["full_name"] for r in client.get(url).json()["people"]], expected)
        page = client.get(reverse("public-actor-detail", kwargs={"actor_id": actor.pk}))
        self.assertEqual([r["full_name"] for r in page.context["contact_people"]], expected)
        html = page.content.decode()
        start = 0
        for name in expected:
            start = html.index(f'class="person-name">{name}</p>', start) + 1
        ties = list(target_edges().filter(organization=actor, person__full_name="Anne Li")
                    .values_list("person_id", flat=True))
        self.assertEqual(len(ties), 2)
        self.assertEqual(ties, sorted(ties))
