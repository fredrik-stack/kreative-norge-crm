from uuid import uuid4
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient
from crm import test_shared_editorial_tags as tag_fixtures
from crm import test_canonical_public_projection as public
from crm.models import (Organization, OrganizationArchiveEvent, OrganizationPerson, OrganizationTenantAssignment,
                        Person, PersonContact, Tenant, TenantMembership, OrganizationImageHome)
from crm.services import organization_archive, managed_profiles
from crm.services.import_v2 import matching
from crm.test_phase6a1_foundation import fixture_assignment
from crm.tests import AuthenticatedAPITestCase, grant_membership


def command(impact, action):
    return dict(basis=impact["basis"], action=action, operation_id=str(uuid4()), confirmed=True)


class LegacyArchiveTests(AuthenticatedAPITestCase):
    def setUp(self):
        super().setUp()
        self.tenant = Tenant.objects.create(name="Test", slug="kontor")
        self.member = grant_membership(self.user, self.tenant, TenantMembership.Role.GRUPPEADMIN)
        self.org = Organization.objects.create(tenant=self.tenant, name="Testscene", is_published=True, org_number="123456785")
        self.person = Person.objects.create(tenant=self.tenant, full_name="Person")
        self.channel = PersonContact.objects.create(tenant=self.tenant, person=self.person, type="EMAIL", value="person@example.invalid")
        self.link = OrganizationPerson.objects.create(organization=self.org, person=self.person, tenant=self.tenant,
                                                        title="Booking", publish_person=True)
        self.root = f"/api/tenants/{self.tenant.pk}/"
        self.archive = self.root + "actor-archive/"
        self.item = self.archive + f"{self.org.pk}/"

    def test_last_actor_archived_restore_is_private_and_no_duplicate_can_be_created(self):
        impact = self.client.get(self.item).json()
        self.assertTrue(impact["published"] and impact["can_delete"])
        self.assertEqual(impact["contacts"], 1)
        data = command(impact, "archive")
        result = self.client.post(self.item, data, format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertTrue(result.json()["unpublished"])
        self.assertTrue(self.client.post(self.item, data, format="json").json()["replayed"])
        self.assertEqual(OrganizationArchiveEvent.objects.count(), 1)
        self.assertEqual(self.client.get(self.root + "organizations/").json(), [])
        self.assertEqual(self.client.get(self.root + "organization-people/").json(), [])
        self.assertEqual(self.client.get(self.root + f"organizations/{self.org.pk}/").status_code, 404)
        self.assertEqual(self.client.get("/api/public/actors/123456785/").status_code, 404)
        self.assertEqual(self.client.get(self.archive).json(), [{"id": self.org.pk, "name": self.org.name}])
        self.assertEqual(self.client.get(self.root + "persons/").json()[0]["id"], self.person.pk)
        self.assertTrue(PersonContact.objects.filter(pk=self.channel.pk).exists())
        self.assertTrue(OrganizationPerson.objects.filter(pk=self.link.pk, title="Booking").exists())
        self.assertEqual(self.client.post(self.root + "organizations/", {"name": " TESTSCENE "}, format="json").status_code, 400)
        impact = self.client.get(self.item).json()
        self.assertFalse(impact["can_delete"])
        result = self.client.post(self.item, command(impact, "restore"), format="json")
        self.assertEqual(result.status_code, 200)
        self.org.refresh_from_db()
        self.assertFalse(self.org.is_published)
        self.assertEqual(self.client.get(self.archive).json(), [])
        self.assertEqual(self.client.get(self.root + "organization-people/").json()[0]["id"], self.link.pk)

    def test_physical_removal_is_explicit_and_leaves_people_intact(self):
        data = command(self.client.get(self.item).json(), "delete")
        self.assertEqual(self.client.post(self.item, data, format="json").status_code, 200)
        self.assertFalse(Organization.objects.exists())
        self.assertFalse(OrganizationPerson.objects.exists())
        self.assertTrue(Person.objects.filter(pk=self.person.pk).exists())
        self.assertTrue(PersonContact.objects.filter(pk=self.channel.pk).exists())

    def test_wrong_office_reader_stale_and_unconfirmed(self):
        other = Tenant.objects.create(name="Other", slug="other")
        grant_membership(self.user, other)
        self.assertEqual(self.client.get(f"/api/tenants/{other.pk}/actor-archive/{self.org.pk}/").status_code, 404)
        data = command(self.client.get(self.item).json(), "archive")
        self.assertEqual(self.client.post(self.item, dict(data, confirmed=False), format="json").status_code, 400)
        self.link.delete()
        self.assertEqual(self.client.post(self.item, data, format="json").status_code, 409)
        self.member.role = TenantMembership.Role.LESER
        self.member.save()
        self.assertEqual(self.client.get(self.archive).status_code, 403)
        self.assertEqual(self.client.post(self.item, data, format="json").status_code, 403)
        self.assertFalse(OrganizationArchiveEvent.objects.exists())


@override_settings(STRICT_TENANT_ACCESS_ENABLED=True, SHARING_ACCESS_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
                   TENANT_NOTE_OVERLAYS_ENABLED=True, SHARED_EDITORIAL_TAGS_ENABLED=True, SECURE_SSL_REDIRECT=False)
class ManagedArchiveTests(TransactionTestCase):
    plan = tag_fixtures.EditorialTagTests.plan
    apply = tag_fixtures.EditorialTagTests.apply
    auth = tag_fixtures.EditorialTagTests.auth
    mark = public.CanonicalPublicProjectionTests.mark

    def setUp(self):
        tag_fixtures.EditorialTagTests.setUp(self)
        with override_settings(STRICT_TENANT_ACCESS_ENABLED=False):
            self.apply()
        self.auth(published=True)
        self.ctx = self.context
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        if self._testMethodName == "test_other_assignment_preserves_publication":
            fixture_assignment(OrganizationTenantAssignment, organization=self.org, tenant=self.tenants[1])
        self.mark()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.root = f"/api/tenants/{self.tenants[0].pk}/"
        self.item = self.root + f"actor-archive/{self.org.pk}/"

    def archive(self):
        before = self.client.get(self.item)
        self.assertEqual(before.status_code, 200, before.content)
        self.assertFalse(before.json()["can_delete"])
        before_home = list(OrganizationImageHome.objects.filter(organization=self.org).values())
        result = self.client.post(self.item, command(before.json(), "archive"), format="json")
        self.assertEqual(result.status_code, 200, result.content)
        self.org.refresh_from_db()
        self.assertEqual(list(OrganizationImageHome.objects.filter(organization=self.org).values()), before_home)
        self.assertTrue(OrganizationTenantAssignment.objects.filter(pk=self.assignment.pk).exists())
        self.assertNotIn(self.org.pk, [row["id"] for row in managed_profiles.list_profiles(entity_type="organization", **self.domain_ctx)])
        self.assertNotEqual(self.client.get(self.root + f"managed-profiles/organization/{self.org.pk}/").status_code, 200)
        self.assertTrue(organization_archive.archived_match(self.tenants[0].pk, self.org.name))
        _, matches = matching._crm_profiles(Organization, "name", self.domain.pk, {"NAME": {self.org.name.casefold()}},
                                            tenant_id=self.tenants[0].pk)
        self.assertNotIn(self.org.pk, matches)

    def test_last_office_unpublishes_and_requires_current_membership_to_restore(self):
        self.archive()
        self.assertFalse(self.org.is_published)
        payload = command(self.client.get(self.item).json(), "restore")
        self.member.is_active = False
        self.member.save()
        self.assertEqual(self.client.post(self.item, payload, format="json").status_code, 403)
        self.member.is_active = True
        self.member.save()
        self.assertEqual(self.client.post(self.item, payload, format="json").status_code, 200)
        self.org.refresh_from_db()
        self.assertFalse(self.org.is_published)
        self.assertEqual(self.client.get(self.root + f"managed-profiles/organization/{self.org.pk}/").status_code, 200)

    def test_other_assignment_preserves_publication(self):
        self.archive()
        self.assertTrue(self.org.is_published)
        self.assertFalse(organization_archive.unavailable_ids(self.tenants[1].pk).filter(organization_id=self.org.pk).exists())
