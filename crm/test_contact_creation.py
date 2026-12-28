import uuid
from unittest.mock import patch
from django.test import TransactionTestCase,override_settings
from django.db import transaction,DatabaseError,connection,InterfaceError
from crm import test_contact_writes as fixtures
from crm.models import Person,PersonContact,PersonTenantAssignment,OrganizationPerson,ContactWriteCommit
from crm.services import contact_writes as writer

@override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True,CONTACT_WRITER_ENABLED=True,SHARED_EDITORIAL_TAGS_ENABLED=True,TENANT_NOTE_OVERLAYS_ENABLED=True,SECURE_SSL_REDIRECT=False)
class ContactCreationTests(TransactionTestCase):
    setUp=fixtures.ContactWriteTests.setUp
    def create(self,op=None,**patches):
        ctx={k:self.ctx[k] for k in ('user_id','tenant_id','sharing_domain_id')}
        payload=dict(organization_id=self.actors[0].pk,operation_id=op or str(uuid.uuid4()),full_name='New synthetic person',contact_patch={'action':'EDIT','rows':[dict(key='email',id=None,type='EMAIL',value='new@example.invalid',region=None,is_primary=True,action='SET')]},relation_patch=[dict(action='SET',organization_id=self.actors[0].pk,role='Booking',title='Coordinator',status='ACTIVE',publish_person=False,public_contact_keys=[])],confirmed_public=True)
        return writer.create_contact_person(**(payload|patches),**ctx)
    @override_settings(CONTACT_PUBLIC_PROJECTION_ENABLED=True)
    def test_editor_preview_selects_only_channels_for_this_actor(self):
        from crm.services.managed_cards import actor_preview
        for i, actor in enumerate(self.actors):
            people = actor_preview(self.ctx, actor)["people"]
            self.assertEqual(len(people), 1)
            self.assertEqual(people[0]["person_id"], self.person.pk)
            self.assertEqual(people[0]["title"], "Title "+str(i))
            self.assertEqual([c["value"] for c in people[0]["public_contacts"]], [self.contacts[i].value])
        actor.is_published = False
        self.assertEqual(actor_preview(self.ctx, actor)["people"], [])

    def test_editor_create_without_actor(self):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(user=self.user)
        payload = dict(operation_id=str(uuid.uuid4()), full_name="New independent person",
                       contact_patch={"action":"EDIT","rows":[dict(key="email", id=None, type="EMAIL",
                           value="standalone@example.invalid", region=None, is_primary=True, action="SET")]},
                       relation_patch=[], confirmed_public=False)
        url = f"/api/tenants/{self.tenant.pk}/contact-persons/new/"
        response = client.post(url, payload, format="json")
        self.assertEqual(response.status_code, 201, response.content[:200])
        pk = response.json()["person_id"]
        self.assertEqual(PersonTenantAssignment.objects.filter(person_id=pk,tenant=self.tenant).count(), 1)
        self.assertFalse(OrganizationPerson.objects.filter(person_id=pk).exists())
        self.assertEqual(PersonContact.objects.get(person_id=pk).value, "standalone@example.invalid")
        self.assertEqual(client.post(url, payload, format="json").status_code, 409)
        self.assertEqual(Person.objects.filter(full_name=payload["full_name"]).count(), 1)

    def test_creation_is_atomic_private_with_explicit_single_assignment(self):
        result=self.create();person=Person.objects.get(pk=result['person_id'])
        self.assertIsNone(person.email);self.assertIsNone(person.phone);self.assertIsNone(person.title)
        contact=PersonContact.objects.get(person=person);self.assertTrue(contact.is_primary);self.assertFalse(contact.is_public)
        self.assertEqual(PersonTenantAssignment.objects.filter(person=person).count(),1)
        edge=OrganizationPerson.objects.get(person=person);self.assertEqual(edge.title,'Coordinator');self.assertFalse(edge.publish_person)
        self.assertEqual(edge.contact_publications.count(),0)
        self.assertTrue(ContactWriteCommit.objects.get(person_id=person.pk).created_person)
    def test_failed_receipt_leaves_no_person_assignment_contact_or_edge(self):
        before=(Person.objects.count(),PersonTenantAssignment.objects.count(),PersonContact.objects.count(),OrganizationPerson.objects.count())
        from crm.services.canonical_writer import CanonicalWriteError
        with patch.object(ContactWriteCommit.objects,'create',side_effect=DatabaseError('synthetic')):
            with self.assertRaises(CanonicalWriteError):self.create()
        self.assertEqual(before,(Person.objects.count(),PersonTenantAssignment.objects.count(),PersonContact.objects.count(),OrganizationPerson.objects.count()))
    def test_unknown_creation_commit_is_read_back_without_duplicate_person(self):
        from crm.services.canonical_writer import CanonicalWriteError
        op=str(uuid.uuid4());commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost ack')
        with patch.object(connection,'_commit',side_effect=lost):
            with self.assertRaises(CanonicalWriteError):self.create(op=op)
        ctx={k:self.ctx[k] for k in ('user_id','tenant_id','sharing_domain_id')}
        receipt=writer.read_created_person(operation_id=op,**ctx)
        self.assertTrue(receipt['committed'] and receipt['current'])
        with self.assertRaisesMessage(writer.ContactWriteError,'OPERATION_ALREADY_COMMITTED'):self.create(op=op)
        self.assertEqual(Person.objects.filter(full_name='New synthetic person').count(),1)
    def test_raw_canonical_person_creation_without_receipt_is_rejected(self):
        from django.db import models
        with self.assertRaises(DatabaseError),transaction.atomic():
            models.QuerySet(model=Person).bulk_create([Person(tenant=self.tenant,sharing_domain=self.domain,full_name='Bypass')])

    def test_legitimate_existing_person_update_cannot_claim_creation(self):
        from crm.services import canonical_writer as core
        from django.utils import timezone
        with self.assertRaises(core.CanonicalWriteError),writer.boundary(self.domain.pk):
            person,decision=writer._person_context(self.ctx,writer.access.Capability.EDIT_SHARED_CORE)
            expected=core._revision('person',person.pk,self.domain.pk,{'canonical_write_stamp':person.canonical_write_stamp})
            core._patch_locked(model=Person,fields=frozenset({'full_name'}),entity={'canonical_write_stamp':person.canonical_write_stamp},decision=decision,capability=writer.access.Capability.EDIT_SHARED_CORE,expected_revision=expected,values={'full_name':'Existing updated'},context=self.ctx)
            ContactWriteCommit.objects.create(operation_id=uuid.uuid4(),actor_id=self.user.pk,tenant_id=self.tenant.pk,sharing_domain_id=self.domain.pk,assignment_id=self.assignment.pk,person_id=person.pk,agreement_id=self.agreement.pk,before_token='c'*64,after_token='d'*64,organization_ids=[a.pk for a in self.actors],created_person=True,publication_confirmed=True,occurred_at=timezone.now())
            with connection.cursor() as cursor:cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
        self.assertFalse(ContactWriteCommit.objects.exists())
        self.person.refresh_from_db();self.assertEqual(self.person.full_name,'Synthetic person')
