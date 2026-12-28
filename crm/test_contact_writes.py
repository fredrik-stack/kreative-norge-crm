import uuid
import threading
from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import connection, transaction, DatabaseError, InterfaceError, close_old_connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from crm.models import (Tenant, SharingDomain, Person, Organization, OrganizationPerson,
    PersonContact, OrganizationPersonContactPublication as Publication,
    PersonTenantAssignment, OrganizationTenantAssignment, TenantMembership,
    SharingAgreement, SharingAgreementAcceptance, SharingDomainAuthority,
    ContactDomainAuthority, ContactWriteCommit)
from crm.services import contact_writes as writer, sharing_access as access
from crm.services.contact_identity import contact_identity
from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
from crm.test_cutover_helpers import prepare_synthetic_cutover


@override_settings(STRICT_TENANT_ACCESS_ENABLED=True, SHARING_ACCESS_ENABLED=True,
    CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True, SHARED_EDITORIAL_TAGS_ENABLED=True,
    TENANT_NOTE_OVERLAYS_ENABLED=True, SECURE_SSL_REDIRECT=False)
class ContactWriteTests(TransactionTestCase):
    def setUp(self):
        self.domain=SharingDomain.objects.create(name='Synthetic',slug='synthetic')
        self.tenant=fixture_bound(Tenant,name='Synthetic',slug='synthetic',sharing_domain=self.domain)
        self.user=get_user_model().objects.create_user(username='synthetic',is_staff=True,is_superuser=True)
        TenantMembership.objects.create(user=self.user,tenant=self.tenant,role='redigerer',is_active=True)
        self.agreement=SharingAgreement.objects.create(sharing_domain=self.domain,version=1,text='SYNTHETIC',effective_at=timezone.now()-timedelta(days=1),created_by=self.user)
        SharingAgreementAcceptance.objects.create(user=self.user,tenant=self.tenant,agreement=self.agreement)
        self.person=fixture_bound(Person,tenant=self.tenant,sharing_domain=self.domain,full_name='Synthetic person',title='LEGACY TITLE',email='legacy@example.invalid')
        self.assignment=fixture_assignment(PersonTenantAssignment,person=self.person,tenant=self.tenant)
        if self._testMethodName == "test_person_social_fields_and_classification_are_revision_bound":
            from crm.models import Category, Subcategory
            self.category=Category.objects.create(name="Film")
            self.subcategory=Subcategory.objects.create(name="Filmlyd",category=self.category)
        self.actors=[];self.edges=[];self.contacts=[]
        for i in range(2):
            actor=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.domain,name='Actor '+str(i),is_published=True)
            fixture_assignment(OrganizationTenantAssignment,organization=actor,tenant=self.tenant)
            self.actors.append(actor)
            self.edges.append(OrganizationPerson.objects.create(tenant=self.tenant,sharing_domain=self.domain,organization=actor,person=self.person,title='Title '+str(i),role='Role '+str(i),publish_person=True))
            self.contacts.append(PersonContact.objects.create(tenant=self.tenant,person=self.person,type='EMAIL',is_primary=i==0,is_public=i==0,**contact_identity('EMAIL','channel'+str(i)+'@example.invalid')))
            Publication.objects.create(organization_person=self.edges[i],contact=self.contacts[i])
        if self._testMethodName == "test_preview_omits_other_office_and_still_identifies_own_contact":
            foreign = fixture_bound(Tenant,name="Foreign",slug="foreign",sharing_domain=self.domain)
            external = fixture_bound(Person,tenant=foreign,sharing_domain=self.domain,full_name="Foreign contact")
            fixture_assignment(PersonTenantAssignment,person=external,tenant=foreign)
            fixture_assignment(OrganizationTenantAssignment,organization=self.actors[0],tenant=foreign)
            OrganizationPerson.objects.create(tenant=foreign,sharing_domain=self.domain,
                organization=self.actors[0],person=external,publish_person=True)
        if self._testMethodName == "test_private_choice_does_not_appear_in_another_assigned_office":
            self.other=fixture_bound(Tenant,name="Other",slug="other",sharing_domain=self.domain)
            TenantMembership.objects.create(user=self.user,tenant=self.other,role="redigerer",is_active=True)
            self.other_assignment=fixture_assignment(PersonTenantAssignment,person=self.person,tenant=self.other)
            for actor in self.actors:
                fixture_assignment(OrganizationTenantAssignment,organization=actor,tenant=self.other)
        if hasattr(self,'before_contact_mapping'):self.before_contact_mapping()
        prepare_synthetic_cutover(self.domain)
        SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC',code_baseline='a'*40)
        ContactDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=self.user.pk,approval_reference='SYNTHETIC ONLY',source_digest='b'*64)
        self.ctx=dict(user_id=self.user.pk,tenant_id=self.tenant.pk,sharing_domain_id=self.domain.pk,entity_type='person',entity_id=self.person.pk,assignment_id=self.assignment.pk)

    def test_combined_editor_writes_and_stale_profile_rollback(self):
        from crm.services import managed_profiles as profiles
        original = self.read()
        fields = dict(revision=profiles.read_profile(**self.ctx)["revision"], values={"website_url":"https://scene.example"},
                      note_patch={"action":"set","value":"Privat"}, tag_patch=None)
        edges = [dict(action="PERSON", organization_id=self.actors[0].id, title="Daglig leder",
                      preferred_email_keys=[str(self.contacts[1].pk)])]
        expected = [{"id":actor.id,"name":actor.name} for actor in self.actors if actor.is_published]
        with self.assertRaisesMessage(writer.ContactWriteError,"STALE_REVISION"):
            self.save(profile_patch=fields, name="Changed", relations=edges,expected_public=[{"id":-1}])
        with self.assertRaisesMessage(profiles.ManagedProfileError,"STALE_REVISION"):
            self.save(profile_patch=fields | {"revision":"stale"}, name="Changed",relations=edges,expected_public=expected)
        for missing in ({}, {"expected_public":None}, {"expected_public":[]},
                        {"expected_public":[dict(item,name="Endret") for item in expected]}):
            with self.assertRaisesMessage(writer.ContactWriteError,"STALE_REVISION"):
                self.save(profile_patch=fields, name="Changed", relations=edges, **missing)
        self.assertEqual(original,self.read())
        op=str(uuid.uuid4())
        self.save(profile_patch=fields, name="Changed", relations=edges,expected_public=expected,op=op)
        self.assertTrue(writer.read_back(operation_id=op,before_revision=original["revision"],**self.ctx)["current"])
        self.assertTrue(profiles.read_back(operation_id=op,before_revision=fields["revision"],**self.ctx)["current"])
        profile = profiles.read_profile(**self.ctx)
        self.assertEqual(profile["core"]["website_url"],"https://scene.example")
        self.assertEqual(profile["note"]["value"],"Privat")
        self.assertEqual(self.read()["relations"][0]["title"],"Daglig leder")
        self.assertEqual(self.read()["relations"][1],original["relations"][1])

    @override_settings(PLACE_WRITE_ENABLED=True, PLACE_READ_ENABLED=True)
    def test_person_with_fields_no_actor_and_no_partial_create(self):
        from crm.services import managed_profiles as profiles
        api = APIClient()
        api.force_authenticate(self.user)
        url=f"/api/tenants/{self.tenant.pk}/contact-persons/new/"
        operation=str(uuid.uuid4())
        patch={"revision":None,"values":{"instagram_url":"javascript:bad"},"note_patch":None,"tag_patch":None}
        request=dict(operation_id=operation, full_name="Ny person",contact_patch={"action":"EDIT","rows":[]},
                     confirmed_public=False,relation_patch=[],profile_patch=patch,expected_public=[])
        self.assertEqual(api.post(url, request, format="json").status_code,400)
        self.assertFalse(Person.objects.filter(full_name="Ny person").exists())
        patch["values"]={"full_name":"Forged"}
        self.assertEqual(api.post(url, request, format="json").status_code,400)
        patch["values"]={"instagram_url":"https://example.com/new"}
        patch["tag_patch"]={"shared_ids":[],"internal_names":["test"]}
        from crm.services import places
        from crm.models import PersonPlace
        place = places.create(operation_id=str(uuid.uuid4()), sharing_domain_id=self.domain.pk,
                              user_id=self.user.pk, tenant_id=self.tenant.pk, manual={
            "name": "Scene", "country_code": "NO", "kind": "LOCALITY", "region": "Nordland",
            "municipality": "Bodø", "locality": "", "confirmed": True,
        })["place"]
        request["place"]={"id":place["id"],"revision_token":"stale"}
        self.assertEqual(api.post(url, request, format="json").status_code,400)
        self.assertFalse(Person.objects.filter(full_name="Ny person").exists())
        request["place"]["revision_token"]=place["revision_token"]
        response=api.post(url,request,format="json")
        self.assertEqual(response.status_code,201,response.data)
        pk=response.data["person_id"]
        self.assertFalse(PersonPlace.objects.get(person_id=pk).is_public)
        ctx={**self.ctx,"entity_id":pk,"assignment_id":PersonTenantAssignment.objects.get(person_id=pk).pk}
        self.assertEqual(profiles.read_profile(**ctx)["core"]["instagram_url"],"https://example.com/new")
        self.assertEqual(self.read(**ctx)["relations"],[])
        self.assertEqual(api.post(url,request,format="json").status_code,409)
        self.assertEqual(Person.objects.filter(full_name="Ny person").count(),1)

    def test_valid_empty_fields_do_not_block_contact_delta(self):
        from crm.services import managed_profiles as profiles
        fields = dict(revision=None, values={"website_url":"https://scene.example"},
                      note_patch=None, tag_patch={"shared_ids":[],"internal_names":[]})
        result = writer.create_contact_person(organization_id=None,operation_id=str(uuid.uuid4()),
            full_name="Person", contact_patch={"action":"EDIT","rows":[dict(key="a",id=None,type="EMAIL",
                region=None,is_primary=False,action="SET",value="a@scene.example")]},
            relation_patch=[],confirmed_public=False,profile_patch=fields,
            **{key:self.ctx[key] for key in ("user_id","tenant_id","sharing_domain_id")})
        pk = result["person_id"]
        ctx = {**self.ctx,"entity_id":pk,"assignment_id":PersonTenantAssignment.objects.get(person_id=pk).pk}
        fields["revision"] = profiles.read_profile(**ctx)["revision"]
        with self.assertRaisesMessage(writer.ContactWriteError,"NO_CHANGES"):
            self.save(**ctx,name="Person",profile_patch=fields,revision=self.read(**ctx)["revision"])
        self.save(**ctx,name="Person",profile_patch=fields,revision=self.read(**ctx)["revision"],
                  contacts={"action":"CLEAR"})
        self.assertEqual(self.read(**ctx)["contacts"],[])
        self.assertEqual(profiles.read_profile(**ctx)["core"]["website_url"],"https://scene.example")

    @override_settings(CONTACT_PUBLIC_PROJECTION_ENABLED=True, CANONICAL_PUBLIC_PROJECTION_ENABLED=True,
                       STRUCTURED_PLACE_PUBLIC_ENABLED=True, PLACE_READ_ENABLED=True)
    def test_actor_publication_binds_unchanged_visible_contacts(self):
        from crm.models import PlaceDomainAuthority
        PlaceDomainAuthority.objects.create(sharing_domain=self.domain,source_digest='a'*64,
                                            approval_reference='SYNTHETIC',actor_id=self.user.pk)
        api = APIClient()
        api.force_authenticate(self.user)
        actor = self.actors[0]
        url = f"/api/tenants/{self.tenant.id}/managed-profiles/organization/{actor.id}/"
        old = api.get(url).data
        self.assertEqual(len(old["publication"]["people"]),1)
        self.assertEqual(old["publication"]["people"][0]["structured_places"],[])
        with override_settings(STRUCTURED_PLACE_PUBLIC_ENABLED=False):
            self.assertIsNone(api.get(url).data["publication"])
        body = dict(revision=old["revision"],operation_id=str(uuid.uuid4()),confirmed_public=True,
                    values={"is_published":False},note_patch=None,tag_patch=None)
        self.assertEqual(api.put(url,body,format="json").status_code,409)
        body["publication_revision"] = old["publication"]["revision"]
        self.save(relations=[self.relation(0,title="Ny tittel")])
        self.assertEqual(api.put(url,body,format="json").status_code,409)
        actor.refresh_from_db()
        self.assertTrue(actor.is_published)
        body["publication_revision"] = api.get(url).data["publication"]["revision"]
        self.assertEqual(api.put(url,body,format="json").status_code,200)
        hidden = api.get(url).data
        self.assertEqual(hidden["preview"]["people"],[])
        self.assertEqual(hidden["publication"]["people"][0]["title"],"Ny tittel")

    @override_settings(CONTACT_PUBLIC_PROJECTION_ENABLED=True, CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_preview_omits_other_office_and_still_identifies_own_contact(self):
        api = APIClient()
        api.force_authenticate(self.user)
        url = f"/api/tenants/{self.tenant.id}/managed-profiles/organization/{self.actors[0].pk}/"
        data = api.get(url).data
        self.assertIsNone(data["publication"])
        self.assertEqual(data["shared_names"], [])
        self.assertEqual([p["person_id"] for p in data["preview"]["people"]], [self.person.pk])
        self.assertNotIn("Foreign contact", str(data))

    def test_actor_form_rejects_foreign_edge_and_rolls_back_all_deltas(self):
        from crm.services import managed_profiles as profiles
        actor = self.actors[0]
        ctx = dict(self.ctx,entity_id=actor.id,entity_type="organization",
                   assignment_id=OrganizationTenantAssignment.objects.get(organization=actor,tenant=self.tenant).id)
        api = APIClient()
        api.force_authenticate(self.user)
        url = f"/api/tenants/{self.tenant.id}/managed-profiles/organization/{actor.id}/"
        before = self.read()
        revision = profiles.read_profile(**ctx)["revision"]
        op = str(uuid.uuid4())
        item = {"person_id":self.person.id,"revision":before["revision"],"relation":self.relation(1)}
        body = dict(revision=revision,operation_id=op,confirmed_public=True,actor_contacts=[item],
                    values={"name":"Scene"},note_patch=None,tag_patch=None)
        def send():
            return api.put(url,body,format="json")
        self.assertEqual(send().status_code,400)
        item["relation"] = self.relation(0,status="INACTIVE",publish_person=False)
        body["confirmed_public"] = False
        self.assertEqual(send().status_code,400)
        body["confirmed_public"] = True
        body["actor_contacts"].append(dict(item, person_id=999999))
        self.assertEqual(send().status_code,400)
        self.assertEqual(self.read(),before)
        body["actor_contacts"].pop()
        body["values"] = {"name":" "}
        self.assertEqual(send().status_code,400)
        self.assertEqual(self.read(),before)
        body["values"] = {"name":"Scene"}
        item["revision"] = "stale"
        self.assertEqual(send().status_code,409)
        self.assertEqual(profiles.read_profile(**ctx)["revision"],revision)
        item["revision"] = before["revision"]
        response = send()
        self.assertEqual(response.status_code,200,response.data)
        self.assertTrue(writer.read_back(operation_id=op,before_revision=before["revision"],**self.ctx)["current"])
        self.assertTrue(profiles.read_back(operation_id=op,before_revision=revision,**ctx)["current"])
        self.assertEqual(self.read()["relations"][1],before["relations"][1])
        self.assertEqual(self.read()["contacts"],before["contacts"])
        self.assertEqual(self.read()["relations"][0]["status"],"INACTIVE")
        self.assertEqual(profiles.read_profile(**ctx)["core"]["name"],"Scene")
        body.update(revision=profiles.read_profile(**ctx)["revision"],operation_id=str(uuid.uuid4()),values={"name":"Scene"})
        item.update(revision=self.read()["revision"],relation={"action":"DELETE","organization_id":actor.id})
        self.assertEqual(send().status_code,200)
        self.assertEqual(self.read()["relations"],[before["relations"][1]])
        self.assertEqual(self.read()["contacts"],before["contacts"])

    def read(self,**kw):return writer.read_contact_profile(**(self.ctx|kw))
    def rows(self):
        return [dict(key=str(c['id']),id=c['id'],type=c['type'],value=c['value'],region=c['normalization_region'],is_primary=c['is_primary'],action='SET') for c in self.read()['contacts']]
    def save(self,*,contacts=None,relations=None,name=None,revision=None,op=None,confirmed=True,**kw):
        return writer.write_contact_profile(expected_revision=revision or self.read()['revision'],operation_id=op or str(uuid.uuid4()),full_name=name or self.read()['full_name'],contact_patch=contacts or {'action':'KEEP'},relation_patch=relations or [],confirmed_public=confirmed,**(self.ctx|kw))
    def relation(self,i,**kw):
        edge=self.edges[i]
        return dict(action='SET',organization_id=edge.organization_id,role=edge.role,title=edge.title,status=edge.status,publish_person=edge.publish_person,public_contact_keys=[str(self.contacts[i].pk)])|kw

    def test_office_specific_emails_and_titles_never_rewrite_public_selections(self):
        before = list(Publication.objects.order_by("id").values())
        def preference(i, title, choices):
            return dict(action="PERSON",organization_id=self.actors[i].pk,title=title,
                        preferred_email_keys=[str(self.contacts[k].pk) for k in choices])
        self.assertEqual([r["preferred_email_ids"] for r in self.read()["relations"]], [[], []])
        self.save(relations=[preference(0,"Daglig leder",[0]),preference(1,"Bookingansvarlig",[1])])
        snap = self.read()
        self.save(relations=[preference(0,"Daglig leder",[1,0])], confirmed=False)
        after = self.read()
        self.assertEqual(after["contacts"],snap["contacts"])
        self.assertEqual(after["relations"][1],snap["relations"][1])
        self.assertEqual(after["relations"][0]["preferred_email_ids"], [self.contacts[1].pk,self.contacts[0].pk])
        self.assertEqual(after["relations"][0]["role"],"Role 0")
        self.assertTrue(after["contacts"][0]["is_primary"])
        with self.assertRaisesMessage(writer.ContactWriteError,"STALE_REVISION"):
            self.save(revision=snap["revision"],relations=[preference(1,"Utdatert",[0])])
        with self.assertRaisesMessage(writer.ContactWriteError,"GLOBAL_PUBLIC_EFFECT"):
            self.save(relations=[preference(1,"Ny tittel",[0])], confirmed=False)
        self.save(relations=[preference(1,"Ny tittel",[1])])
        self.assertEqual(self.read()["relations"][0],after["relations"][0])
        self.assertEqual(list(Publication.objects.order_by("id").values()),before)
        self.assertEqual(writer.office_emails({**self.ctx,"tenant_id":self.tenant.id+1},[self.person.pk]),{})
        self.assertNotIn("@example", str(list(ContactWriteCommit.objects.values())))
        self.save(relations=[preference(0,"Daglig leder",[])], confirmed=False)
        self.assertEqual(self.read()["relations"][0]["preferred_email_ids"],[])

    def test_office_email_must_belong_to_person_and_be_an_email(self):
        base = dict(action="PERSON", organization_id=self.actors[0].pk, title="Title 0")
        rows = self.rows()+[dict(key="ny",id=None,type="PHONE",value="+4790010901",region=None,is_primary=False,action="SET")]
        for keys in (["ny"], ["111111111"], [str(self.contacts[0].pk)]*2):
            with self.assertRaisesMessage(writer.ContactWriteError,"INVALID_OFFICE_EMAIL"):
                self.save(contacts={"action":"EDIT","rows":rows}, relations=[dict(base, preferred_email_keys=keys)])
        self.assertFalse(PersonContact.objects.filter(type="PHONE").exists())
        self.assertFalse(ContactWriteCommit.objects.exists())

    def test_person_social_fields_and_classification_are_revision_bound(self):
        from crm.services import managed_profiles
        current = managed_profiles.read_profile(**self.ctx)
        names = ("website_url","instagram_url","tiktok_url","linkedin_url","facebook_url","youtube_url")
        links={name:"https://example.org/"+name for name in names}
        result=managed_profiles.write_profile(**self.ctx,expected_revision=current["revision"],
            values=links,operation_id=str(uuid.uuid4()))
        after=managed_profiles.read_profile(**self.ctx)
        self.assertEqual(after["revision"],result["revision"])
        self.assertEqual({name:after["core"][name] for name in names},links)
        for invalid in ("javascript:alert(1)", "https://private@example.org/"):
            with self.assertRaisesMessage(managed_profiles.ManagedProfileError,"INVALID_WEBSITE_URL"):
                managed_profiles.write_profile(**self.ctx,expected_revision=after["revision"],
                    values={"website_url":invalid},operation_id=str(uuid.uuid4()))
        with self.assertRaises(DatabaseError), transaction.atomic():
            Person.objects.filter(pk=self.person.pk).update(website_url="https://wrong.example.org/")
        with self.assertRaisesMessage(managed_profiles.ManagedProfileError,"STALE_REVISION"):
            managed_profiles.write_profile(**self.ctx,expected_revision=current["revision"],
                values={"facebook_url":None},operation_id=str(uuid.uuid4()))
        self.person.refresh_from_db()
        self.assertEqual(self.person.full_name,"Synthetic person")
        self.assertFalse(ContactWriteCommit.objects.exists())
        self.assertEqual(self.person.title,"LEGACY TITLE")
        self.assertEqual(self.person.email,"legacy@example.invalid")
        managed_profiles.write_profile(**self.ctx,expected_revision=after["revision"],
             values={"category_ids":[self.category.pk],"subcategory_ids":[self.subcategory.pk]},
             operation_id=str(uuid.uuid4()))
        reread=managed_profiles.read_profile(**self.ctx)["core"]
        self.assertEqual(reread["category_ids"],[self.category.pk])
        self.assertEqual(reread["subcategory_ids"],[self.subcategory.pk])
        self.assertEqual({name:reread[name] for name in names},links)
        with self.assertRaises(DatabaseError), transaction.atomic():
            self.person.categories.clear()

    def test_private_choice_does_not_appear_in_another_assigned_office(self):
        api=APIClient()
        api.force_authenticate(self.user)
        url="/api/tenants/{}/managed-profiles/person/"
        prior=api.get(url.format(self.other.pk)).json()
        foreign=dict(tenant_id=self.other.pk,assignment_id=self.other_assignment.pk)
        prior_state=self.read(**foreign)
        self.save(confirmed=False, relations=[dict(action="PERSON", organization_id=self.actors[0].pk,
                  title="Title 0", preferred_email_keys=[str(self.contacts[1].pk)])])
        own=api.get(url.format(self.tenant.pk)).json()
        self.assertEqual(own[0]["relations"][0]["preferred_email_ids"], [self.contacts[1].pk])
        self.assertEqual(api.get(url.format(self.other.pk)).json(), prior)
        other=self.read(tenant_id=self.other.pk,assignment_id=self.other_assignment.pk)
        self.assertEqual(other, prior_state)
        self.assertEqual(other["relations"][0]["preferred_email_ids"], [])
        self.assertEqual(self.read()["contacts"],other["contacts"])
        op = uuid.uuid4()
        saved = self.save(revision=prior_state["revision"],op=op,confirmed=False,**foreign,relations=[dict(
            action="PERSON", organization_id=self.actors[1].pk, title="Title 1", preferred_email_keys=[str(self.contacts[0].pk)])])
        prior_state=self.read(**foreign)
        self.save(confirmed=False,relations=[dict(action="PERSON",organization_id=self.actors[0].pk,
                  title="Title 0",preferred_email_keys=[])])
        receipt=writer.read_back(operation_id=op,before_revision=other["revision"],**(self.ctx|foreign))
        self.assertTrue(receipt["committed"] and receipt["current"])
        self.assertEqual(receipt["revision"],saved["revision"])
        for title in ("Daglig leder", "Title 0"):
            self.save(relations=[dict(action="PERSON",organization_id=self.actors[0].pk,
                      title=title, preferred_email_keys=[str(self.contacts[0].pk)])])
        self.assertNotEqual(self.read(**foreign)["revision"], prior_state["revision"])
        self.assertEqual(self.read(**foreign)["relations"],prior_state["relations"])

    def test_assignment_scoped_card_contacts_and_archived_actor_filter(self):
        from crm.test_archive_actions import command
        api=APIClient(); api.force_authenticate(self.user)
        root=f"/api/tenants/{self.tenant.pk}/"
        url=root+"managed-profiles/person/"
        self.save(contacts={"action":"EDIT","rows":[*self.rows(),dict(key="phone",id=None,type="PHONE",
            value="900 12 345",region="NO",is_primary=True,action="SET")]})
        result=api.get(url)
        self.assertEqual(result.status_code,200,result.content)
        row=result.json()[0]
        self.assertEqual([r["title"] for r in row["relations"]],["Title 0","Title 1"])
        self.assertEqual([r["public_contact_ids"] for r in row["relations"]],[[item.pk] for item in self.contacts])
        self.assertEqual([c["type"] for c in row["contacts"]],["EMAIL","EMAIL","PHONE"])
        self.assertEqual(row["contacts"][-1]["phone_dial_uri"],"tel:+4790012345")
        for private in ("LEGACY TITLE","legacy@example.invalid","comparison_key","is_public"):
            self.assertNotIn(private,str(row))
        self.assertEqual(api.get(url,{"q":"Title 0"}).json(),[row])
        with override_settings(CONTACT_WRITER_ENABLED=False):
            self.assertNotIn("contacts",api.get(url).json()[0])
            self.assertEqual(api.get(url,{"q":"Title 0"}).json(),[])
        archive=root+f"actor-archive/{self.actors[0].pk}/"
        saved=api.post(archive,command(api.get(archive).json(),"archive"),format="json")
        self.assertEqual(saved.status_code,200,saved.content)
        self.assertEqual(api.get(url,{"q":"Title 0"}).json(),[])
        after=api.get(url).json()[0]
        self.assertEqual(after["relations"],row["relations"][1:])
        self.assertEqual(after["contacts"],row["contacts"])
        TenantMembership.objects.filter(user=self.user).update(is_active=False)
        self.assertEqual(api.get(url).status_code,403)

    def test_atomic_multi_channel_primary_relation_title_and_legacy_preservation(self):
        before=self.read();rows=self.rows();rows[0]['is_primary']=False;rows[1]['is_primary']=True
        rows.append(dict(key='new-phone',id=None,type='PHONE',value='900 12 345',region='NO',is_primary=True,action='SET'))
        rows.append(dict(key='other-phone',id=None,type='PHONE',value='+4791234567',region=None,is_primary=False,action='SET'))
        result=self.save(contacts={'action':'EDIT','rows':rows},relations=[self.relation(0,title='Director',public_contact_keys=['new-phone']),self.relation(1,title='Adviser')],name='New name')
        after=self.read();self.assertNotEqual(before['revision'],after['revision']);self.assertEqual(result['revision'],after['revision'])
        self.assertEqual([r['title'] for r in after['relations']],['Director','Adviser'])
        self.assertEqual(sum(r['is_primary'] for r in after['contacts']),2)
        self.person.refresh_from_db();self.assertEqual(self.person.title,'LEGACY TITLE');self.assertEqual(self.person.email,'legacy@example.invalid')
        self.assertEqual(PersonContact.objects.filter(type='PHONE').count(),2)
        phone=PersonContact.objects.get(type='PHONE',is_primary=True);self.assertFalse(phone.is_public);self.assertEqual(phone.normalized_value,'+4790012345')
        self.assertEqual(Publication.objects.get(organization_person=self.edges[0]).contact_id,phone.pk)
        self.assertNotIn('@example',str(list(ContactWriteCommit.objects.values())))

    def test_duplicate_email_phone_and_two_primaries_are_rejected_atomically(self):
        before=self.read();rows=self.rows();rows[1]['value']=rows[0]['value'].upper()
        with self.assertRaisesMessage(writer.ContactWriteError,'DUPLICATE_CONTACT'):self.save(contacts={'action':'EDIT','rows':rows})
        rows=self.rows();rows[1]['is_primary']=True
        with self.assertRaisesMessage(writer.ContactWriteError,'MULTIPLE_PRIMARY'):self.save(contacts={'action':'EDIT','rows':rows})
        self.assertEqual(self.read()['revision'],before['revision']);self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_delete_requires_explicit_release_and_clear_never_promotes_or_publishes(self):
        before=self.read()
        with self.assertRaisesMessage(writer.ContactWriteError,'CONTACT_IN_USE'):self.save(contacts={'action':'CLEAR'})
        self.assertEqual(before['revision'],self.read()['revision'])
        self.save(contacts={'action':'CLEAR'},relations=[self.relation(0,public_contact_keys=[]),self.relation(1,public_contact_keys=[])])
        self.assertEqual(PersonContact.objects.count(),0);self.assertEqual(Publication.objects.count(),0)
        self.person.refresh_from_db();self.assertEqual(self.person.email,'legacy@example.invalid')

    def test_keep_omission_stale_and_operation_uuid_are_explicit(self):
        before=self.read();op=str(uuid.uuid4())
        self.save(name='Changed',op=op)
        with self.assertRaisesMessage(writer.ContactWriteError,'STALE_REVISION'):self.save(name='Stale',revision=before['revision'])
        with self.assertRaisesMessage(writer.ContactWriteError,'OPERATION_ALREADY_COMMITTED'):self.save(name='Retry',op=op)
        with self.assertRaisesMessage(writer.ContactWriteError,'EXPLICIT_CONTACT_DELETE_REQUIRED'):self.save(contacts={'action':'EDIT','rows':self.rows()[:1]})
        self.assertEqual(PersonContact.objects.count(),2)

    def test_private_public_effect_confirmation_and_capabilities(self):
        with self.assertRaisesMessage(writer.ContactWriteError,'GLOBAL_PUBLIC_EFFECT'):self.save(name='Public effect',confirmed=False)
        with patch.object(access,'CAPABILITY_ROLES',access.CAPABILITY_ROLES|{access.Capability.PUBLISH:frozenset()}):
            with self.assertRaisesMessage(writer.ContactWriteError,'CAPABILITY_DENIED'):self.save(relations=[self.relation(0,publish_person=False)])
            with self.assertRaisesMessage(writer.ContactWriteError,'CAPABILITY_DENIED'):
                self.save(relations=[self.relation(0,status="INACTIVE")])
        self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_membership_agreement_domain_assignment_and_gate_fail_closed(self):
        with override_settings(CONTACT_WRITER_ENABLED=False):
            with self.assertRaisesMessage(writer.ContactWriteError,'DISABLED'):self.read()
        with self.assertRaises(Exception):self.read(assignment_id=self.assignment.pk+1000)
        with self.assertRaises(Exception):self.read(sharing_domain_id=self.domain.pk+1000)
        TenantMembership.objects.filter(user=self.user).update(is_active=False)
        with self.assertRaises(Exception):self.read()
        self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_failed_audit_rolls_back_every_contact_and_relation(self):
        before=self.read();rows=self.rows();rows[0]['value']='changed@example.invalid'
        with patch.object(ContactWriteCommit.objects,'create',side_effect=DatabaseError('SYNTHETIC PRIVATE ERROR')):
            with self.assertRaisesMessage(core_error(),'WRITE_OUTCOME_REQUIRES_READBACK'):
                self.save(contacts={'action':'EDIT','rows':rows},relations=[self.relation(0,title='Rollback')])
        self.assertEqual(before,self.read())

    def test_unknown_commit_reads_exact_scoped_receipt_and_rejects_replay(self):
        before=self.read();op=str(uuid.uuid4());commit=connection._commit
        def lost():commit();raise InterfaceError('synthetic lost ack')
        with patch.object(connection,'_commit',side_effect=lost):
            with self.assertRaisesMessage(core_error(),'WRITE_OUTCOME_REQUIRES_READBACK'):self.save(name='Committed',op=op,revision=before['revision'])
        self.assertTrue(writer.read_back(operation_id=op,before_revision=before['revision'],**self.ctx)['current'])
        self.assertFalse(writer.read_back(operation_id=op,before_revision='0'*64,**self.ctx)['committed'])
        with self.assertRaisesMessage(writer.ContactWriteError,'OPERATION_ALREADY_COMMITTED'):self.save(op=op,name='No replay')

    def test_legacy_raw_contact_edge_and_selection_writers_are_fenced(self):
        actions=[lambda:PersonContact.objects.filter(pk=self.contacts[0].pk).update(value='bypass@example.invalid'),lambda:OrganizationPerson.objects.filter(pk=self.edges[0].pk).update(title='Bypass'),lambda:Publication.objects.all().delete()]
        for action in actions:
            with self.assertRaises(DatabaseError),transaction.atomic():action()
        self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_unselected_channel_and_edge_cannot_escape_to_unbound_scope(self):
        other_tenant=Tenant.objects.create(name='Unbound',slug='unbound')
        other=Person.objects.create(tenant=other_tenant,full_name='Unbound')
        # Selected-row guards are insufficient: even unselected canonical rows
        # must retain their domain, person and historical provenance.
        self.save(relations=[self.relation(0,public_contact_keys=[]),self.relation(1,public_contact_keys=[])])
        for action in [lambda:PersonContact.objects.filter(pk=self.contacts[0].pk).update(person=other,tenant=other_tenant),lambda:OrganizationPerson.objects.filter(pk=self.edges[0].pk).update(person=other,tenant=other_tenant,sharing_domain=None),lambda:OrganizationPerson.objects.create(tenant=other_tenant,organization=self.actors[0],person=other)]:
            with self.assertRaises(DatabaseError),transaction.atomic():action()

    def test_raw_receipt_cannot_omit_public_actor_effect(self):
        with self.assertRaises(DatabaseError),transaction.atomic():
            PersonContact.objects.filter(pk=self.contacts[0].pk).update(value='bypass@example.invalid')
            ContactWriteCommit.objects.create(operation_id=uuid.uuid4(),actor_id=self.user.pk,tenant_id=self.tenant.pk,sharing_domain_id=self.domain.pk,assignment_id=self.assignment.pk,person_id=self.person.pk,agreement_id=self.agreement.pk,before_token='c'*64,after_token='d'*64,organization_ids=[],publication_confirmed=False,occurred_at=timezone.now())

    def test_http_contract_binds_scope_and_malformed_region_is_controlled(self):
        client=APIClient();client.force_login(self.user)
        url=f'/api/tenants/{self.tenant.pk}/contact-profiles/{self.person.pk}/'
        response=client.get(url);self.assertEqual(response.status_code,200)
        self.assertIn('no-store',response['Cache-Control'])
        for region in ([],{},42):
            rows=self.rows()+[dict(key='new-phone',id=None,type='PHONE',value='90012345',region=region,is_primary=True,action='SET')]
            payload=dict(revision=self.read()['revision'],operation_id=str(uuid.uuid4()),full_name='Synthetic person',contact_patch={'action':'EDIT','rows':rows},relation_patch=[],confirmed_public=True)
            result=client.put(url,payload,format='json')
            self.assertEqual(result.status_code,400,result.content)
            self.assertEqual(result.json()['code'],'INVALID_CONTACT_REGION')
        with override_settings(CONTACT_WRITER_ENABLED=False):self.assertEqual(client.get(url).status_code,404)
        self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_two_connections_save_same_revision_once_and_reject_stale_waiter(self):
        revision=self.read()['revision'];barrier=threading.Barrier(3);results=[];errors=[]
        def worker(name):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                results.append(self.save(name=name,revision=revision))
            except Exception as error:errors.append(error)
            finally:close_old_connections()
        with transaction.atomic():
            SharingDomain.objects.select_for_update().get(pk=self.domain.pk)
            threads=[threading.Thread(target=worker,args=('Concurrent '+str(i),)) for i in range(2)]
            for thread in threads:thread.start()
            barrier.wait(timeout=5)
        for thread in threads:thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(len(results),1);self.assertEqual(len(errors),1)
        self.assertIsInstance(errors[0],writer.ContactWriteError);self.assertEqual(str(errors[0]),'STALE_REVISION')
        self.assertEqual(ContactWriteCommit.objects.count(),1)

    def test_old_managed_profile_name_writer_requires_contact_receipt(self):
        from crm.services import managed_profiles as profiles, shared_editorial_tags as tags
        before=self.read();state=profiles.read_profile(**self.ctx)
        with self.assertRaises((core_error(),tags.SharedTagError)):
            profiles.write_profile(expected_revision=state['revision'],operation_id=str(uuid.uuid4()),values={'full_name':'Parallel old writer'},**self.ctx)
        self.assertEqual(self.read(),before);self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_reader_and_legacy_http_routes_cannot_bypass_contact_writer(self):
        client=APIClient();client.force_login(self.user)
        for url,method,payload in [(f'/api/tenants/{self.tenant.pk}/persons/{self.person.pk}/','patch',{'email':'bypass@example.invalid'}),(f'/api/tenants/{self.tenant.pk}/person-contacts/','post',{'person':self.person.pk,'type':'EMAIL','value':'bypass@example.invalid'}),(f'/api/tenants/{self.tenant.pk}/import-jobs/','post',{}),(f'/admin/crm/person/{self.person.pk}/change/','get',None)]:
            response=client.get(url) if method=='get' else getattr(client,method)(url,payload,format='json')
            self.assertEqual(response.status_code,403,response.content)
        TenantMembership.objects.filter(user=self.user).update(role='leser')
        self.assertFalse(self.read()['can_write'])
        from crm.services.shared_editorial_tags import SharedTagError
        with self.assertRaisesMessage(SharedTagError,'CAPABILITY_DENIED'):self.save(name='Reader bypass')
        self.assertEqual(ContactWriteCommit.objects.count(),0)

    def test_phone_format_variants_are_controlled_duplicates(self):
        rows=self.rows()+[dict(key='phone-a',id=None,type='PHONE',value='+4790012345',region=None,is_primary=False,action='SET'),dict(key='phone-b',id=None,type='PHONE',value='900 12 345',region='NO',is_primary=False,action='SET')]
        with self.assertRaisesMessage(writer.ContactWriteError,'DUPLICATE_CONTACT'):self.save(contacts={'action':'EDIT','rows':rows})
        self.assertEqual(ContactWriteCommit.objects.count(),0)


def core_error():
    from crm.services.canonical_writer import CanonicalWriteError
    return CanonicalWriteError
