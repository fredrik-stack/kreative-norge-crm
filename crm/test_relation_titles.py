"""Actor-specific titles before the managed 6B handover. Only fictional records."""
from django.urls import reverse

from crm.models import Organization, OrganizationPerson, Person, Tenant, TenantMembership
from crm.tests import AuthenticatedAPITestCase, grant_membership


class RelationTitleTests(AuthenticatedAPITestCase):
    def setUp(self):
        super().setUp()
        self.tenant = Tenant.objects.create(name="Kontor", slug="kontor")
        self.member = grant_membership(self.user, self.tenant)
        self.person = Person.objects.create(tenant=self.tenant, full_name="Ada Eksempel", title="Tidligere tittel")
        self.prefix = f"/api/tenants/{self.tenant.id}/"
        self.url = f"{self.prefix}persons/{self.person.id}/"
        self.edges = []
        for name, number in (("Scenen", "111111111"), ("Studio", "222222222")):
            actor = Organization.objects.create(
                tenant=self.tenant, name=name, org_number=number, is_published=True
            )
            self.edges.append(OrganizationPerson.objects.create(
                tenant=self.tenant, person=self.person, organization=actor, publish_person=True
            ))

    def change(self, index, **options):
        link = self.edges[index]
        return {
            "id": link.id, "organization": link.organization_id,
            "previous_title": link.title, "previous_role": link.role,
            "confirmed_public": True, "title": ["Daglig leder", "Bookingansvarlig"][index],
            **options,
        }

    def patch(self, *changes, **other):
        return self.client.patch(self.url, {"relation_changes": list(changes), **other}, format="json")

    def test_no_indirect_title_changes_after_archiving(self):
        from crm.test_archive_actions import command
        url = f"{self.prefix}actor-archive/{self.edges[0].organization_id}/"
        archived = self.client.post(url, command(self.client.get(url).json(), "archive"), format="json")
        self.assertEqual(archived.status_code, 200, archived.content)
        self.assertEqual(self.patch(self.change(0), self.change(1)).status_code, 400)
        self.assertFalse(OrganizationPerson.objects.exclude(title=None).exists())

    def test_two_distinct_titles_visible_on_the_correct_actor_only(self):
        response = self.patch(self.change(0, role="Ledelse"), self.change(1))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn("relation_changes", response.json())
        self.assertEqual(Person.objects.count(), 1)
        self.person.refresh_from_db()
        self.assertEqual(self.person.title, "Tidligere tittel")
        for index, link in enumerate(self.edges):
            actor = link.organization
            title = self.change(index)["title"]
            private = self.client.get(f"{self.prefix}organizations/{actor.pk}/").json()["active_people"][0]
            self.assertEqual(private["title"], title)
            self.assertEqual(private["person"]["title"], title)
            public = self.client.get(f"/api/public/actors/{actor.org_number}/").json()["people"][0]
            self.assertEqual(public["title"], title)
            self.assertEqual(public.get("role"), None if index else "Ledelse")
            page = self.client.get(reverse("public-actor-detail", kwargs={"actor_id": actor.pk}))
            self.assertContains(page, title)
            self.assertNotContains(page, self.change(1 - index)["title"])
            self.assertNotContains(page, self.person.title)

        self.edges[0].refresh_from_db()
        self.assertEqual(self.patch(self.change(0, title="")).status_code, 200)
        self.edges[0].refresh_from_db()
        self.edges[1].refresh_from_db()
        self.assertEqual(self.edges[0].legacy_display_title, "")
        self.assertEqual(self.edges[0].role, "Ledelse")
        self.assertEqual(self.edges[1].title, "Bookingansvarlig")
        self.assertTrue(self.edges[0].publish_person)

    def test_preserves_unmapped_legacy_rows_but_new_links_do_not_copy_global_title(self):
        self.assertEqual(self.edges[0].legacy_display_title, self.person.title)
        actor = Organization.objects.create(name="Galleri", tenant=self.tenant)
        response = self.client.post(f"{self.prefix}organization-people/", {
            "person": self.person.pk, "organization": actor.pk,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["title"], "")
        self.assertEqual(self.patch(title="Ny felles tittel").status_code, 400)
        self.assertEqual(self.client.patch(f"{self.prefix}organization-people/{self.edges[0].pk}/", {
            "title": "Omvei",
        }, format="json").status_code, 400)
        self.person.refresh_from_db()
        self.assertEqual(self.person.title, "Tidligere tittel")

    def test_required_confirmation_preconditions_and_duplicate_rows_roll_back_entire_profile(self):
        for second in [self.change(1, confirmed_public=False), self.change(1, previous_role="Feil"),
                       self.change(1, previous_title="Utdatert"), self.change(1, organization=999),
                       self.change(0), {"id": self.edges[1].id, "title": "Annen"}]:
            with self.subTest(second=second):
                result = self.patch(self.change(0), second, full_name="Endret")
                self.assertEqual(result.status_code, 400, result.content)
                self.assertFalse(OrganizationPerson.objects.exclude(title=None).exists())
                self.person.refresh_from_db()
                self.assertEqual(self.person.full_name, "Ada Eksempel")

    def test_other_person_office_and_read_only_are_denied(self):
        for office in [self.tenant, Tenant.objects.create(name="Andre", slug="andre")]:
            other = Person.objects.create(tenant=office, full_name="Per Eksempel")
            actor = Organization.objects.create(tenant=office, name="Annen")
            link = OrganizationPerson.objects.create(tenant=office, organization=actor, person=other)
            result = self.patch(self.change(0, id=link.pk, organization=actor.pk))
            self.assertEqual(result.status_code, 400)
            link.refresh_from_db()
            self.assertIsNone(link.title)
        self.member.role = TenantMembership.Role.LESER
        self.member.save()
        self.assertEqual(self.patch(self.change(0)).status_code, 403)

    def test_status_and_publication_are_independent(self):
        link = self.edges[1]
        link.publish_person = False
        link.save()
        self.assertEqual(self.patch(self.change(1, confirmed_public=False)).status_code, 200)
        result = self.client.patch(f"{self.prefix}organization-people/{link.pk}/", {
            "status": "INACTIVE", "publish_person": True,
        }, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual(result.json()["title"], "Bookingansvarlig")
        self.assertEqual(self.client.get(f"/api/public/actors/{link.organization.org_number}/").json()["people"], [])
