from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from crm.models import Organization, OrganizationArchiveEvent, Tenant


class OrganizationArchiveSchemaTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Test", slug="test")
        self.other = Tenant.objects.create(name="Other", slug="other")
        self.actor = Organization.objects.create(tenant=self.tenant, name="Verksted")
        self.user = get_user_model().objects.create_user(username="archive")

    def write(self, tenant, *, archived=True, unpublished=False):
        return OrganizationArchiveEvent.objects.create(
            actor=self.user, tenant=tenant, organization=self.actor, operation_id=uuid4(),
            archived=archived, unpublished=unpublished, basis="1" * 64,
        )

    def test_office_scope_and_publication_constraints(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.write(self.other)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.write(self.tenant, archived=False, unpublished=True)

    def test_history_survives_restore_and_prevents_physical_removal(self):
        self.write(self.tenant, unpublished=True)
        self.write(self.tenant, archived=False)
        with self.assertRaises(ProtectedError):
            self.actor.delete()
        for statement in ("DELETE FROM crm_organizationarchiveevent",
                          "UPDATE crm_organizationarchiveevent SET archived=FALSE"):
            with self.assertRaises(IntegrityError), transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(statement)
        self.assertEqual(self.actor.archive_events.count(), 2)
