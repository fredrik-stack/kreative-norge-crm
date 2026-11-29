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
