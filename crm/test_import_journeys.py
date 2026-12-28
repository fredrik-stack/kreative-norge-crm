"""Only generated profiles and local sources. No external services."""
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.utils import timezone

from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_completion, test_import_v2_start
from crm.models import (Organization, OrganizationPerson, OrganizationPlace, Person, PersonContact,
                        PersonPlace, ImportReviewRevision, ImportCompletion, ImportFileSnapshot)
from crm.services import places
from crm.services.import_v2 import completion, completion_contacts, jobs, review, review_queue, storage


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
    CONTACT_WRITER_ENABLED=True, CANONICAL_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, STRUCTURED_PLACE_PUBLIC_ENABLED=True,
    IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class JourneyTests(TransactionTestCase):
    create = test_import_completion.CompletionTests.create
    ready = test_import_completion.CompletionTests.ready
    setUp = test_import_completion.CompletionTests.setUp

    def test_large_package_reopens_with_unique_private_contacts_places_and_edges(self):
        actors = [dict(actor_source_id=f"a{i}", name=f"Prøvescene {i}") for i in range(13)]
        people = [dict(person_source_id=f"p{i}", full_name=f"Deltaker Eksempel {i}",
                       contact_type="EMAIL", contact_value=f"kurs{i}@example.org") for i in range(14)]
        people += [dict(person_source_id=f"p{i}", contact_type="PHONE", contact_value=f"+1202555010{i}")
                   for i in range(2)]
        edges = [dict(link_source_id=f"l{i}", person_source_id=f"p{i}", actor_source_id=f"a{i%13}",
                      role="Kontaktperson", status="ACTIVE") for i in range(14)]
        sites = [dict(place_assignment_source_id=f"s{i}", entity_type="actor" if i<13 else "person",
                      entity_source_id=f"a{i}" if i<13 else f"p{i-13}", original_place_value="Alta",
                      region="Finnmark", country_code="NO") for i in range(16)]
        place = places.create(**self.ctx, sharing_domain_id=self.domain.pk, operation_id=str(uuid4()),
                              manual=dict(name="Alta", country_code="NO", municipality="Alta", locality="",
                                          region="Finnmark", kind="MUNICIPALITY", confirmed=True))["place"]
        state, scope = self.ready({"AKTØRER":actors, "PERSONER":people, "KOBLINGER":edges, "STEDER":sites})
        scope.pop("ordinal")
        self.assertEqual(state["summary"]["counts"], dict(actor=13, person=14, link=14, place=16))
        original = ImportFileSnapshot.objects.get(job_id=state["id"])
        rows = review_queue.page(**scope)
        self.assertEqual(rows["total"], 57)
        self.assertIsNone(completion.plan(**scope)["version"])
        for ordinal in range(41):
            row = review.detail(**scope, ordinal=ordinal)
            revision = 0
            if ordinal < 16:
                relation, = row["related_places"]
                self.assertEqual(relation["options"][0]["id"], place["id"])
                result = review.save(**scope, ordinal=ordinal, expected_revision=0, operation_id=uuid4(),
                    command=dict(type="PROFILE_PLACE", place_ordinal=relation["ordinal"],
                                 expected_place_revision=0, mode="SELECT", place_id=place["id"],
                                 place_revision=place["revision"]))
                self.assertEqual(result["review"]["status"], "OPEN")
                revision = 1
            review.save(**scope, ordinal=ordinal, expected_revision=revision,
                        operation_id=uuid4(), command={"type":"APPROVE"})
            if ordinal==0:
                reopened = review.detail(**scope, ordinal=ordinal)
                self.assertEqual(reopened["review"]["status"], "APPROVED")
                self.assertEqual(reopened["related_places"][0]["selected"]["id"], place["id"])
                self.assertEqual(jobs.read(job_id=state["id"], **self.ctx)["revision"], state["revision"])
        plan = completion.plan(**scope)
        self.assertEqual(plan["counts"]["approved_places"], 16)
        self.assertEqual(plan["counts"]["unresolved"], 0)
        self.assertEqual(plan["public_changes"], [])
        args = dict(scope, operation_id=uuid4(), version=plan["version"], public_confirmation=None)
        receipt = completion.finish(**args)
        self.assertEqual(completion.finish(**args), receipt)
        self.assertEqual(completion.result(**self.ctx, job_id=state["id"]), receipt)
        self.assertEqual(ImportCompletion.objects.filter(job_id=state["id"]).count(), 1)
        self.assertEqual(len(receipt["profiles"]), 27)
        new_actors = Organization.objects.filter(name__startswith="Prøvescene ")
        new_people = Person.objects.filter(full_name__startswith="Deltaker Eksempel ")
        self.assertEqual(new_actors.count(), 13)
        self.assertFalse(new_actors.filter(is_published=True).exists())
        self.assertEqual(new_people.count(), 14)
        self.assertEqual(PersonContact.objects.filter(person__in=new_people).count(), 16)
        self.assertEqual(OrganizationPlace.objects.filter(organization__in=new_actors, place_id=place["id"]).count(), 13)
        self.assertEqual(PersonPlace.objects.filter(person__in=new_people, place_id=place["id"]).count(), 3)
        self.assertEqual(OrganizationPerson.objects.filter(organization__in=new_actors, person__in=new_people,
                                                          publish_person=False).count(), 14)
        self.assertEqual(storage.verify(original), "READY")

    def test_invalid_url_lost_reply_second_tab_and_expired_session(self):
        state, scope = self.ready()
        path = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{state['id']}/review/0/"
        api = APIClient()
        api.force_authenticate(self.user)
        def edit(value):
            return dict(expected_revision=0, revision=state["revision"], operation_id=str(uuid4()),
                        command=dict(type="FIELD",field="website",mode="VALUE",value=value))
        bad = api.put(path, edit("scene.example.org"), format="json")
        self.assertEqual((bad.status_code, bad.data["code"]), (400, "INVALID_REVIEW_COMMAND"))
        self.assertEqual(review.detail(**scope)["review"]["revision"], 0)
        data = edit("https://scene.example.org/live")
        self.assertEqual(api.put(path,data,format="json").status_code, 200)
        self.assertTrue(review.read_back(**scope,operation_id=data["operation_id"])["committed"])
        self.assertEqual(api.put(path,data,format="json").data["committed_revision"], 1)
        other = api.put(path,edit("https://other.example.org"),format="json")
        self.assertEqual((other.status_code,other.data["code"]), (409,"STALE_REVISION"))
        self.assertEqual(ImportReviewRevision.objects.count(), 1)
        api.force_authenticate(None)
        expired = api.put(path, data, format="json")
        self.assertEqual((expired.status_code,expired.data["code"]), (403, "EDITOR_SESSION_REQUIRED"))

    def test_pause_session_expiry_and_login_preserve_one_committed_operation(self):
        state, scope = self.ready()
        path = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{state['id']}/review/0/"
        api = APIClient()
        api.force_login(self.user)
        session = api.session
        session.set_expiry(3600)
        session.save()
        data = dict(expected_revision=0, revision=state["revision"], operation_id=str(uuid4()),
                    command=dict(type="FIELD", field="website", mode="VALUE", value="https://scene.example.org/program"))
        self.assertEqual(api.put(path, data, format="json").status_code, 200)
        query = dict(revision=state["revision"])
        now = timezone.now()
        for seconds in [25, 130, 1900]:
            with patch("django.utils.timezone.now", return_value=now + timedelta(seconds=seconds)):
                opened = api.get(path, query)
                self.assertEqual(opened.status_code, 200)
                self.assertEqual(opened.data["review"]["decisions"]["fields"]["website"]["value"],
                                 data["command"]["value"])
        with patch("django.utils.timezone.now", return_value=now + timedelta(hours=2)):
            denied = api.put(path, data, format="json")
            self.assertEqual((denied.status_code, denied.data["code"]), (403, "EDITOR_SESSION_REQUIRED"))
        api.force_login(self.user)
        response = api.post(path+"read-back/", dict(query, operation_id=data["operation_id"]), format="json")
        self.assertTrue(response.data["committed"])
        self.assertEqual(ImportReviewRevision.objects.count(), 1)

    def test_source_preference_cannot_displace_existing_primary(self):
        previous = dict(id=77, type="EMAIL", value="first@example.org", comparison_key="first@example.org",
                        normalization_region=None, is_primary=True)
        candidate = dict(fields={}, contacts=[dict(contact_source_id="c1", contact_type="EMAIL",
                                                     contact_value="second@example.org", contact_primary=True)])
        patch_data, source, parsed = completion_contacts.channels(candidate, {}, {"contacts":[previous]})
        self.assertEqual(patch_data["rows"][0]["action"], "KEEP")
        self.assertTrue(parsed["77"]["is_primary"])
        self.assertFalse(parsed[source["c1"]]["is_primary"])

    def test_duplicate_source_channels_follow_the_final_value_and_only_their_own_person(self):
        previous = dict(id=77, type="EMAIL", value="first@example.org", comparison_key="first@example.org",
                        normalization_region=None, is_primary=True)
        candidate = dict(fields={}, contacts=[
            dict(contact_source_id="a", contact_type="EMAIL", contact_value="first@example.org"),
            dict(contact_source_id="b", contact_type="EMAIL", contact_value="FIRST@example.org"),
            dict(contact_source_id="c", contact_type="EMAIL", contact_value="second@example.org"),
            dict(contact_source_id="d", contact_type="PHONE", contact_value="+12025550103"),
            dict(contact_source_id="e", contact_type="PHONE", contact_value="+1 202 555 0103", contact_primary=True),
        ])
        edit = dict(source_id=None, contact_id=77, mode="USE", kind="EMAIL", raw="second@example.org", primary=True)
        _, source, parsed = completion_contacts.channels(candidate, {"contacts":{"existing:77":edit}},
                                                        {"contacts":[previous]})
        self.assertEqual(len(parsed), 3)
        self.assertEqual(source["a"], source["b"])
        self.assertEqual(parsed[source["a"]]["value"], "first@example.org")
        self.assertEqual(source["c"], "77")
        self.assertTrue(parsed["77"]["is_primary"])
        self.assertEqual(source["d"], source["e"])
        self.assertTrue(parsed[source["d"]]["is_primary"])
        _, other, new = completion_contacts.channels(candidate, {}, {"contacts":[]})
        self.assertNotIn("77", other.values())
        self.assertEqual(len(new), 3)

    def test_shared_single_channel_requires_both_identities_and_does_not_merge_people(self):
        for kind, value in [("EMAIL","team@example.org"), ("PHONE","+12025550188")]:
            _, scope = self.ready({"PERSONER": [
                dict(person_source_id=f"p{i}", full_name=f"{name} Eksempel {kind}",
                     contact_source_id=f"c{i}", contact_type=kind, contact_value=value)
                for i,name in enumerate(("Alma", "Ingrid"))]})
            scope.pop("ordinal")
            for ordinal in range(2):
                row = dict(scope, ordinal=ordinal)
                self.assertIn("SHARED_SOURCE_CHANNEL", [p["code"] for p in review.detail(**row)["review"]["problems"]])
                with self.assertRaises(review.ReviewBlocked):
                    review.save(expected_revision=0, operation_id=uuid4(), command={"type":"APPROVE"}, **row)
                review.save(expected_revision=0, operation_id=uuid4(), command={
                    "type":"IDENTITY","mode":"CREATE","target_id":None,"target_stamp":None}, **row)
                review.save(expected_revision=1, operation_id=uuid4(), command={"type":"APPROVE"}, **row)
            plan = completion.plan(**scope)
            receipt = completion.finish(**scope, version=plan["version"], public_confirmation=None, operation_id=uuid4())
            ids = {item["id"] for item in receipt["profiles"] if item["created"]}
            self.assertEqual(len(ids), 2)
            self.assertEqual(set(PersonContact.objects.filter(type=kind, value=value).values_list(
                "person_id", flat=True)), ids)

    def test_primary_conflict_is_on_person_contacts(self):
        _, scope = self.ready({"PERSONER": [
            dict(person_source_id="p", full_name="Alma Eksempel", contact_source_id=f"c{i}",
                 contact_type="EMAIL", contact_value=f"test{i}@example.org", contact_primary="true") for i in range(2)]})
        issue, = [p for p in review.detail(**scope)["review"]["problems"] if p["code"]=="CONTACT_PRIMARY_CONFLICT"]
        self.assertEqual(issue["section"], "contacts")
        self.assertEqual(issue["field"], "contact_primary")

    def test_missing_label_uses_physical_row(self):
        self.assertEqual(review_queue._label(dict(type="actor",fields={},refs=[{"row":7}],
                                                 source_id="Sheet1:7:actor"),{}), "Navn mangler · rad 7")
