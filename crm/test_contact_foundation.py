from django.core.exceptions import ValidationError
from django.db import IntegrityError, DatabaseError, transaction
from django.test import TestCase, TransactionTestCase
from crm.models import (Tenant, Person, PersonContact, Organization, OrganizationPerson,
                        SharingDomain, OrganizationPersonContactPublication as Publication)
from crm.services.contact_identity import contact_identity
from crm.services.contact_inventory import inventory


class ContactFoundationTests(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name='Synthetic', slug='synthetic')
        self.person = Person.objects.create(tenant=self.tenant, full_name='Synthetic')
        self.actor = Organization.objects.create(tenant=self.tenant, name='Synthetic')
        self.edge = OrganizationPerson.objects.create(tenant=self.tenant, person=self.person, organization=self.actor)

    def channel(self, value='one@example.invalid', **kw):
        return PersonContact.objects.create(tenant=self.tenant, person=self.person, type='EMAIL', value=value, **kw)

    def test_multiple_channels_private_defaults_and_one_primary_per_type(self):
        first = self.channel(is_primary=True)
        second = self.channel('two@example.invalid')
        self.assertFalse(first.is_public or second.is_public)
        self.assertIsNone(first.comparison_key)
        self.assertEqual(self.edge.contact_publications.count(), 0)
        self.assertIsNone(self.edge.title)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.channel('three@example.invalid', is_primary=True)
        PersonContact.objects.create(tenant=self.tenant, person=self.person, type='PHONE', value='+4790012345', is_primary=True)

    def test_normalized_duplicates_are_scoped_to_person_and_type(self):
        identity = contact_identity('EMAIL', ' One@Example.invalid ')
        self.channel(**{k: v for k, v in identity.items() if k != 'value'}, value=identity['value'])
        same = contact_identity('EMAIL', 'one@example.invalid')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.channel(**same)
        self.assertEqual(contact_identity('PHONE', '900 12 345', region='NO')['comparison_key'], '+4790012345')
        self.assertEqual(contact_identity('PHONE', '0047 90012345', region='NO')['comparison_key'], '+4790012345')
        with self.assertRaises(ValidationError):
            contact_identity('EMAIL', 'invalid')

    def test_same_person_two_actor_titles_and_explicit_channel_choices(self):
        first = self.channel(); second = self.channel('two@example.invalid')
        self.edge.title = 'Director'; self.edge.role = 'Booking'; self.edge.save()
        other = Organization.objects.create(tenant=self.tenant, name='Other')
        edge = OrganizationPerson.objects.create(tenant=self.tenant, person=self.person, organization=other, title='Adviser', role='Member')
        Publication.objects.create(organization_person=self.edge, contact=first)
        Publication.objects.create(organization_person=edge, contact=second)
        self.assertEqual(list(self.edge.contact_publications.values_list('contact_id', flat=True)), [first.pk])
        self.person.refresh_from_db(); self.assertIsNone(self.person.title)
        self.assertFalse(first.is_public or second.is_public)

    def test_raw_orm_cannot_publish_foreign_person_or_move_selected_channel(self):
        contact = self.channel()
        Publication.objects.create(organization_person=self.edge, contact=contact)
        other = Person.objects.create(tenant=self.tenant, full_name='Other')
        foreign = PersonContact.objects.create(tenant=self.tenant, person=other, type='EMAIL', value='foreign@example.invalid')
        with self.assertRaises(DatabaseError), transaction.atomic():
            Publication.objects.create(organization_person=self.edge, contact=foreign)
        with self.assertRaises(DatabaseError), transaction.atomic():
            PersonContact.objects.filter(pk=contact.pk).update(person=other)
        with self.assertRaises(DatabaseError), transaction.atomic():
            OrganizationPerson.objects.filter(pk=self.edge.pk).update(person=other)

    def test_canonical_edge_rejects_unbound_endpoints_before_any_publication(self):
        domain = SharingDomain.objects.create(name='Other domain', slug='other-domain')
        with self.assertRaises(DatabaseError), transaction.atomic():
            OrganizationPerson.objects.filter(pk=self.edge.pk).update(sharing_domain=domain)
        self.edge.refresh_from_db()
        self.assertIsNone(self.edge.sharing_domain_id)


class ContactInventoryTests(TransactionTestCase):
    def test_read_only_inventory_preserves_rows_and_leaves_decisions_unset(self):
        tenant = Tenant.objects.create(name='Synthetic', slug='synthetic')
        person = Person.objects.create(tenant=tenant, full_name='Synthetic', title='Global legacy', email='private@example.invalid')
        actor = Organization.objects.create(tenant=tenant, name='Synthetic', is_published=True)
        OrganizationPerson.objects.create(tenant=tenant, person=person, organization=actor, publish_person=True)
        PersonContact.objects.create(tenant=tenant, person=person, type='EMAIL', value='public@example.invalid', is_public=True)
        before = list(Person.objects.values())
        plan = inventory()
        self.assertEqual(plan['summary']['writes'], 0)
        self.assertEqual(plan['summary']['direct_fields']['email']['exact_contact_missing'], 1)
        self.assertEqual(plan['summary']['legacy_public_channel_occurrences'], 1)
        self.assertFalse(plan['decisions'][0]['approved'])
        self.assertIsNone(plan['decisions'][0]['title'])
        self.assertEqual(before, list(Person.objects.values()))
