import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.db import DatabaseError
from django.test import TransactionTestCase, override_settings

from crm import test_contact_writes, test_import_review, test_import_v2_start
from crm.models import ImportCompletion, Organization, Person, OrganizationPerson
from crm.services.import_v2 import completion, jobs, review


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
)
class CompletionTests(TransactionTestCase):
    create = test_import_v2_start.ImportStartTests.create
    ready = test_import_review.ImportReviewTests.ready

    def setUp(self):
        test_contact_writes.ContactWriteTests.setUp(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        opts = override_settings(IMPORT_PRIVATE_ROOT=str(Path(self.tmp.name).resolve()))
        opts.enable()
        self.addCleanup(opts.disable)
        self.ctx = {"user_id": self.user.pk, "tenant_id": self.tenant.pk}
        self.choices = {"name": "Synthetic", "reviewer_id": self.user.pk, "phone_country": "", "enrichment": "NONE"}

    def approved(self, rows):
        state, scope = self.ready(rows)
        scope.pop("ordinal")
        self.assertIsNone(completion.plan(**scope)["version"])
        for index, candidate in enumerate(state["payload"]["candidates"]):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, ordinal=index, **scope)
        plan = completion.plan(**scope)
        self.assertIsNotNone(plan["version"])
        return plan, dict(scope, operation_id=uuid4(), version=plan["version"],
                          public_confirmation=plan["version"] if plan["public_changes"] else None)

    @override_settings(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True)
    def test_explicit_social_suggestion_reaches_public_check_and_one_saved_profile(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        from crm.services.import_v2 import enrichment
        # The job's private title must not occur in the public name.
        self.choices.update(name="Internt utkast", enrichment="EXTENDED")
        url = "https://www.instagram.com/scenefixture/"
        def runner(provider, **kwargs):
            if provider == "BRREG":
                return "FOUND", {"values":{"official_website":"https://official.example.org/"}}
            return "FOUND", {"values":{"social_links":[url, "https://soundcloud.com/scenefixture"]},
                             "source":{"url":"https://official.example.org/"}}
        with patch.object(enrichment,"invoke",side_effect=runner):
            _, scope = self.ready({"AKTØRER":[{"actor_source_id":"a","name":"Synthetic stage",
                                               "org_number":"123456785","is_published":"true"}]})
        detail = review.detail(**scope)
        source = next(row for row in detail["sources"] if row["provider"] == "OFFICIAL")
        self.assertEqual(source["fields"], {"instagram_url":url})
        self.assertEqual(source["music"], ["https://soundcloud.com/scenefixture"])
        self.assertFalse(Organization.objects.filter(instagram_url=url).exists())
        for revision, command in enumerate((
            {"type":"SOURCE","source_id":source["id"],"field":"instagram_url"},
            {"type":"APPROVE"},
        )):
            review.save(**scope, command=command, expected_revision=revision, operation_id=uuid4())
        scope.pop("ordinal")
        plan = completion.plan(**scope)
        self.assertEqual(plan["public_changes"][0]["after"]["instagram_url"], url)
        completion.finish(**scope, operation_id=uuid4(), version=plan["version"], public_confirmation=plan["version"])
        self.assertEqual(Organization.objects.get(name="Synthetic stage").instagram_url, url)

    @override_settings(IMPORT_GOOGLE_CLIENT_ID="1234-synthetic.apps.googleusercontent.com")
    def test_private_actor_from_all_source_types_through_reopened_receipt(self):
        from crm import test_import_sheets
        from crm.services.import_v2 import analysis, schema
        headers = ["Aktør", "Beskrivelse"]
        with patch.object(schema, "VERSION", ""), patch.object(schema, "SHEETS", {"Utvalg": headers}):
            own = test_import_v2_start.package({"Utvalg":[{"Aktør":"Prøve Excel","Beskrivelse":"Excel"}]})
        sources = [
            ("Pakke", "PACKAGE", "XLSX", test_import_v2_start.package({
                "AKTØRER":[dict(actor_source_id="a", name="Prøve Pakke", description="Pakke")]}), None),
            ("Excel", "CUSTOM", "XLSX", own, "Utvalg"),
            ("CSV", "CUSTOM", "CSV", "Aktør;Beskrivelse\nPrøve CSV;CSV\n".encode(), "CSV"),
            ("Kopi", "CUSTOM", "GOOGLE_SHEET", test_import_sheets.copy(("Utvalg", [headers,["Prøve Kopi","Kopi"]])), "Utvalg"),
        ]
        initial = Organization.objects.count(), Person.objects.count(), OrganizationPerson.objects.count()
        for label, branch, kind, content, sheet in sources:
            with self.subTest(label):
                state = self.create(branch=branch, format=kind, content=content)
                scope = dict(self.ctx, job_id=state["id"])
                if sheet:
                    mapping = {sheet:{"entities":{"AKTØRER":{"name":"Aktør","description":"Beskrivelse"}},
                                      "ignored":[], "deferred":[]}}
                    state = jobs.update(**scope, expected_revision=state["revision"], operation_id=uuid4(),
                                        action={"kind":"MAPPING","mapping":mapping})
                self.assertTrue(state["payload"]["mapping_complete"])
                state = jobs.read(**scope)
                analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4())
                while analysis.run_one():
                    pass
                review_scope = dict(scope, revision=state["revision"])
                review.save(**review_scope, ordinal=0, expected_revision=0, operation_id=uuid4(), command={"type":"APPROVE"})
                plan = completion.plan(**review_scope)
                self.assertTrue(plan["version"])
                self.assertEqual(plan["public_changes"], [])
                result = completion.finish(**review_scope, version=plan["version"], operation_id=uuid4(),
                                           public_confirmation=None)
                self.assertEqual(completion.result(**scope),result)
                actor = Organization.objects.get(name="Prøve "+label)
                self.assertEqual(actor.description, label)
                self.assertFalse(actor.is_published)
        self.assertEqual((Organization.objects.count(), Person.objects.count(), OrganizationPerson.objects.count()),
                         (initial[0]+4, initial[1], initial[2]))

    def test_receipt_and_resumable_report(self):
        plan, command = self.approved({"AKTØRER": [{"actor_source_id": "a", "name": "New stage",
                                                   "website": "https://example.org", "description": "First"}]})
        self.assertEqual(plan["public_changes"], [])
        saved = completion.finish(**command)
        self.assertEqual(saved, completion.finish(**command))
        self.assertEqual(Organization.objects.get(name="New stage").website_url, "https://example.org")
        ctx = dict(self.ctx, job_id=command["job_id"])
        self.assertEqual(saved, completion.result(**ctx))
        with self.assertRaisesMessage(jobs.DraftError, "OPERATION_CONTENT_CONFLICT"):
            completion.finish(**dict(command, public_confirmation="different"))
        self.assertEqual(completion.deliver(ordinal=-1, **ctx)["pending"], [])
        self.assertEqual(completion.report(**ctx)["counts"]["approved"], 1)
        self.assertEqual(Organization.objects.filter(name="New stage").count(), 1)
        with self.assertRaisesMessage(jobs.DraftError, "JOB_CLOSED"):
            review.detail(**ctx, revision=1, ordinal=0)

    def test_commit_failure_rolls_back_profiles(self):
        _, command = self.approved({"AKTØRER": [{"actor_source_id": "a", "name": "Uncommitted"}]})
        with patch.object(ImportCompletion.objects, "create", side_effect=DatabaseError()), self.assertRaises(jobs.DraftError):
            completion.finish(**command)
        self.assertFalse(Organization.objects.filter(name="Uncommitted").exists())
        self.assertFalse(ImportCompletion.objects.exists())

    def test_three_actors_one_person_and_one_public_edge(self):
        plan, command = self.approved({
            "AKTØRER": [{"actor_source_id": str(i), "name": f"Synthetic venue {i}", "is_published": "true"} for i in range(3)],
            "PERSONER": [{"person_source_id": "p", "full_name": "Test Performer", "contact_source_id": "mail",
                          "contact_type": "EMAIL", "contact_value": "person@example.org"}],
            "KOBLINGER": [{"link_source_id": str(i), "person_source_id": "p", "actor_source_id": str(i),
                           "role": "Artist", "title": f"Title {i}", "status": "ACTIVE", "publish_person": str(i == 0).lower()}
                          for i in range(2)],
        })
        self.assertEqual(len(plan["public_changes"]), 4)
        self.assertNotIn("person@example.org", str(plan["public_changes"]))
        with self.assertRaisesMessage(jobs.DraftError, "PUBLIC_CONFIRMATION_REQUIRED"):
            completion.finish(**dict(command, public_confirmation=None))
        self.assertFalse(Organization.objects.filter(name__startswith="Synthetic venue").exists())
        completion.finish(**command)
        person = Person.objects.get(full_name="Test Performer")
        self.assertEqual(set(OrganizationPerson.objects.filter(person=person).values_list("title", flat=True)),
                         {"Title 0", "Title 1"})

    def test_same_name_only_requires_an_explicit_identity_on_each_row(self):
        state, scope = self.ready({
            "AKTØRER": [{"actor_source_id": key, "name": "Eksempelhus"} for key in ("a", "b")],
            "PERSONER": [{"person_source_id": key, "full_name": "Sara Eksempel"} for key in ("p", "q")],
            "KOBLINGER": [dict(link_source_id=actor, actor_source_id=actor, person_source_id=person,
                               role="Kontakt", status="ACTIVE", title=title)
                          for actor, person, title in [("a", "p", "Program"), ("b", "q", "Booking")]],
        })
        scope.pop("ordinal")
        for ordinal, candidate in enumerate(state["payload"]["candidates"]):
            row = dict(scope, ordinal=ordinal)
            revision = 0
            if candidate["type"] in ("person", "actor"):
                detail = review.detail(**row)
                self.assertFalse(detail["proposed_identity"])
                self.assertIn(("identity", "SAME_SOURCE_NAME"), [
                    (p["section"], p["code"]) for p in detail["review"]["problems"]])
                with self.assertRaises(review.ReviewBlocked):
                    review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **row)
                review.save(expected_revision=0, operation_id=uuid4(), command={
                    "type": "IDENTITY", "mode": "CREATE", "target_id": None, "target_stamp": None}, **row)
                revision = 1
            review.save(expected_revision=revision, operation_id=uuid4(), command={"type": "APPROVE"}, **row)
        plan = completion.plan(**scope)
        self.assertEqual(plan["public_changes"], [])
        completion.finish(**scope, operation_id=uuid4(), version=plan["version"], public_confirmation=None)
        links = OrganizationPerson.objects.filter(organization__name="Eksempelhus", person__full_name="Sara Eksempel")
        self.assertEqual(set(links.values_list("title", flat=True)), {"Program", "Booking"})
        for field in ("organization_id", "person_id"):
            self.assertEqual(links.values(field).distinct().count(), 2)

    def test_namesakes_cannot_share_one_existing_target_at_completion(self):
        actor = self.actors[0]
        before = list(Organization.objects.order_by("pk").values())
        _, scope = self.ready({"AKTØRER": [
            {"actor_source_id": key, "name": actor.name} for key in ("a", "b")]})
        scope.pop("ordinal")
        for ordinal in range(2):
            row = dict(scope, ordinal=ordinal)
            target = next(t for t in review.detail(**row)["matches"] if t["id"] == actor.pk)
            review.save(expected_revision=0, operation_id=uuid4(), command={
                "type": "IDENTITY", "mode": "EXISTING", "target_id": actor.pk, "target_stamp": target["stamp"]}, **row)
            review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **row)
        with self.assertRaisesMessage(jobs.DraftError, "DUPLICATE_PROFILE_TARGET"):
            completion.plan(**scope)
        with self.assertRaisesMessage(jobs.DraftError, "DUPLICATE_PROFILE_TARGET"):
            completion.finish(**scope, operation_id=uuid4(), version="a" * 64, public_confirmation=None)
        self.assertEqual(before, list(Organization.objects.order_by("pk").values()))
        self.assertFalse(ImportCompletion.objects.exists())

    def test_stronger_or_incomplete_source_matches_stay_blocked(self):
        from types import SimpleNamespace
        for signals, truncated in [(["NAME"], True), (["ORGANIZATION_NUMBER"], False),
                                   (["NAME", "WEBSITE_DOMAIN"], False), (["PHONE"], False)]:
            self.assertFalse(review._namesakes_only(SimpleNamespace(data={
                "source_duplicates": [{"signals": signals}], "source_duplicates_truncated": truncated,
            })))
        _, row = self.ready({"PERSONER": [
            dict(person_source_id=key, full_name="Sara Eksempel", contact_source_id=key + "mail",
                 contact_type="EMAIL", contact_value="sara@example.org") for key in ("p", "q")]})
        detail = review.save(expected_revision=0, operation_id=uuid4(), command={
            "type": "IDENTITY", "mode": "CREATE", "target_id": None, "target_stamp": None}, **row)
        self.assertIn("POSSIBLE_SOURCE_DUPLICATE", [p["code"] for p in detail["review"]["problems"]])
        with self.assertRaises(review.ReviewBlocked):
            review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **row)

    def test_private_person_without_any_actor(self):
        _, command = self.approved({"PERSONER": [{"person_source_id": "p", "full_name": "Private test"}]})
        completion.finish(**command)
        self.assertTrue(Person.objects.filter(full_name="Private test").exists())

    def before_contact_mapping(self):
        from crm.models import Category, Subcategory
        self.music, _ = Category.objects.get_or_create(slug="musikk", defaults={"name": "Musikk"})
        Subcategory.objects.get_or_create(category=self.music, name="Musikere")

    def test_only_planned_classification_changes_can_write_the_managed_joins(self):
        plan, command = self.approved({
            "AKTØRER": [{"actor_source_id": "a", "name": "New ensemble", "category": "Musikk",
                         "subcategory": "Musikere", "is_published": "true"}],
            "PERSONER": [{"person_source_id": "p", "full_name": "New person", "category": "musikk"}],
        })
        self.assertEqual(plan["public_changes"][0]["after"]["subcategory"], ["Musikere"])
        completion.finish(**command)
        entity = Organization.objects.get(name="New ensemble")
        self.assertEqual(entity.categories.get(), self.music)
        self.assertEqual(entity.subcategories.get().name, "Musikere")
        self.assertEqual(Person.objects.get(full_name="New person").categories.get(), self.music)
        with self.assertRaises(DatabaseError):
            entity.categories.clear()

    def test_duplicate_concurrent_attempts_read_the_same_commit(self):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import close_old_connections
        _, command = self.approved({"AKTØRER": [{"actor_source_id": "c", "name": "Concurrent pair"}]})

        def attempt(_):
            try:
                return completion.finish(**command)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = workers.map(attempt, range(2))
        self.assertEqual(first, second)
        self.assertEqual(Organization.objects.filter(name="Concurrent pair").count(), 1)

    def test_recheck_reviewer_and_existing_crm_before_saving(self):
        from crm.models import TenantMembership
        from crm.services import canonical_assignments
        _, command = self.approved({"AKTØRER": [{"actor_source_id": "a", "name": "Newly matched"}]})
        canonical_assignments.create_organization(
            values={"name": "Newly matched"}, tenant_ids=[self.tenant.pk], home_tenant_id=self.tenant.pk,
            sharing_domain_id=self.domain.pk, operation_id=str(uuid4()), **self.ctx)
        with self.assertRaisesMessage(jobs.DraftError, "STALE_MATCH_CONTEXT"):
            completion.finish(**command)
        TenantMembership.objects.filter(user=self.user).update(is_active=False)
        with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
            completion.finish(**command)
        self.assertFalse(ImportCompletion.objects.exists())

    def test_rename_person_lists_both_off_file_public_views(self):
        _, scope = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": self.person.full_name}]})
        match = review.detail(**scope)["matches"][0]
        detail = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "EXISTING",
                             "target_id": match["id"], "target_stamp": match["stamp"]}, **scope)
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "mode": "VALUE",
                    "field": "full_name", "value": "New full name", "expected_stamp": detail["crm_field_stamps"]["full_name"]}, **scope)
        review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        scope.pop("ordinal")
        plan = completion.plan(**scope)
        self.assertEqual([r["actor"] for r in plan["public_changes"]], ["Actor 0", "Actor 1"])
        self.assertEqual([r["after"]["title"] for r in plan["public_changes"]], ["Title 0", "Title 1"])
        completion.finish(**scope, version=plan["version"], operation_id=uuid4(), public_confirmation=plan["version"])
        self.person.refresh_from_db()
        self.assertEqual(self.person.full_name, "New full name")

    @override_settings(IMAGE_ASSET_FEATURE_ENABLED=True, PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED=True,
                       PUBLIC_IMAGE_SERVING_ENABLED=True, PUBLIC_IMAGE_PROJECTION_ENABLED=True, PUBLIC_IMAGE_API_SCHEMA_ENABLED=True,
                       PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED=True, PUBLIC_IMAGE_TAKEDOWN_ENABLED=True,
                       PUBLIC_SITE_ORIGIN="https://public.example.no", PUBLIC_MEDIA_ORIGIN="https://media.example.no")
    def test_prepared_private_image_resumes_without_reprocessing(self):
        from django.conf import settings
        from crm import test_managed_images as fixture, test_import_v2_image_preparation as image_fixture
        from crm.models import OrganizationImageRelease, OrganizationImageSelection
        from crm.services.import_v2 import image_preparation as images
        store = tempfile.TemporaryDirectory()
        self.addCleanup(store.cleanup)
        root = Path(store.name).resolve()
        storage = settings.STORAGES.copy()
        for alias in ("image_originals_private", "image_renditions_public", "public_image_delivery"):
            storage[alias] = {"BACKEND": "django.core.files.storage.FileSystemStorage",
                              "OPTIONS": {"location": root / alias, "base_url": None}}
        options = override_settings(STORAGES=storage, PUBLIC_IMAGE_DELIVERY_ROOT=root / "public_image_delivery")
        options.enable()
        self.addCleanup(options.disable)
        ledger = fixture.PublicImageSafetyLedger(root / "safety" / "ledger.sqlite3")
        ledger.initialize()
        ledger.upgrade_schema_v2()
        anchor = fixture.workflow.InProcessAnchor()
        identifier = fixture.workflow.IN_PROCESS_REPOSITORY_ID
        fixture.anchor_current_head(ledger, anchor, expected_repository_id=identifier)
        bridge = fixture.workflow.InProcessSafetyBridgeClient(fixture.SafetyBridgeOperations(
            ledger=ledger, anchor_backend=anchor, expected_repository_id=identifier))
        for module in ("releases", "projection", "serving", "safety_guards", "publication"):
            target = patch(f"crm.services.images.{module}.ImageSafetyBridgeClient", return_value=bridge)
            target.start()
            self.addCleanup(target.stop)
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "With photo"}]})
        image_scope = dict(scope, organization_id=None)
        prepared = images.prepare(operation_id=uuid4(), kind="UPLOAD",
                                  options=dict(image_kind="photo", focus_x=0.5, focus_y=0.5, zoom=1.0),
                                  upload=image_fixture.PrivateImagePreparationTests.encoded_image(self), **image_scope)
        images.approve(preparation_id=prepared["id"], expected_revision=0, rights=True, alt_text="",
                       credit="Test credit", operation_id=uuid4(), **image_scope)
        review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        scope.pop("ordinal")
        plan = completion.plan(**scope)
        from datetime import timedelta
        from django.utils import timezone
        old = timezone.now()-timedelta(days=31)
        with patch.object(images.processing, "process_uploaded_image", side_effect=AssertionError("No reprocessing")), patch("django.utils.timezone.now",return_value=old):
            result = completion.finish(**scope, version=plan["version"], public_confirmation=None, operation_id=uuid4())
        self.assertEqual(result["pending"], [-1, 0])
        self.assertEqual(OrganizationImageSelection.objects.get().public_credit, "Test credit")
        self.assertFalse(OrganizationImageRelease.objects.exists())
        scope.pop("revision")
        with patch.object(completion.publication, "complete_organization_image", side_effect=DatabaseError()):
            with self.assertRaises(jobs.DraftError):
                completion.deliver(ordinal=0, **scope)
        self.assertEqual(completion.result(**scope)["pending"], [-1, 0])
        self.assertEqual(completion.deliver(ordinal=0, **scope)["pending"], [-1])
        self.assertEqual(completion.deliver(ordinal=0, **scope)["pending"], [-1])
        self.assertEqual(OrganizationImageRelease.objects.count(), 1)

        from crm.services.import_v2 import retention
        from crm.models import ImageAsset, ImageRendition, ImportReviewRevision, ImportErasureReceipt
        selected=OrganizationImageSelection.objects.get().pk
        image_data=list(ImageAsset.objects.values()), list(ImageRendition.objects.values())
        with tempfile.TemporaryDirectory() as ledger:
            retention.erase(scope['job_id'],Path(ledger).resolve())
        self.assertFalse(ImportCompletion.objects.exists())
        self.assertFalse(ImportReviewRevision.objects.exists())
        self.assertEqual(ImportErasureReceipt.objects.get().status,'COMPLETED')
        self.assertEqual(OrganizationImageRelease.objects.count(), 1)
        self.assertEqual(OrganizationImageSelection.objects.get().pk,selected)
        self.assertEqual(image_data,(list(ImageAsset.objects.values()), list(ImageRendition.objects.values())))

        # The second job publishes without replacing the existing private image.
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "b", "name": "With photo", "is_published": "true"}]})
        match = review.detail(**scope)["matches"][0]
        result = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "EXISTING",
                             "target_id": match["id"], "target_stamp": match["stamp"]}, **scope)
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "mode": "IMPORT",
                    "field": "is_published", "index": None, "expected_stamp": result["crm_field_stamps"]["is_published"]}, **scope)
        review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        scope.pop("ordinal")
        plan = completion.plan(**scope)
        image = plan["public_changes"][0]["after"]["image"]
        self.assertEqual((image["kind"], image["credit"]), ("asset", "Test credit"))
        self.assertIn("/managed-images/", image["square"])
        self.assertFalse(Organization.objects.get(name="With photo").is_published)

    def test_http_provenance_is_admissible_and_has_no_query_or_fragment(self):
        from crm.services.import_v2 import image_preparation as images
        url = images._evidence_url("http://example.org/photo.jpg?v=2#filename")
        self.assertEqual(images.selection_evidence("DIRECT_URL", {"source_url": url}).source_url, "http://example.org/photo.jpg")
        with self.assertRaisesMessage(jobs.DraftError, "IMAGE_SOURCE_UNAVAILABLE"):
            images.selection_evidence("DIRECT_URL", {"source_url": ""})

    def test_explicit_primary_on_matching_existing_channel(self):
        from crm.services.import_v2 import completion_contacts
        from crm.services import contact_writes
        person_ctx = dict(self.ctx, assignment_id=self.assignment.pk, entity_id=self.person.pk, sharing_domain_id=self.domain.pk)
        current = contact_writes._snapshot(self.person, person_ctx)
        decision = {"mode": "USE", "source_id": "mail", "contact_id": None, "kind": "EMAIL",
                    "raw": self.contacts[1].value, "primary": True}
        change, _, rows = completion_contacts.channels(
            {"contacts": []}, {"contacts": {"source:mail": decision}}, current)
        self.assertEqual(change["action"], "EDIT")
        self.assertEqual([key for key, row in rows.items() if row["is_primary"]], [str(self.contacts[1].pk)])

    def test_primary_change_requires_confirmation_for_reordered_off_file_actor(self):
        from crm.services import contact_public, contact_writes

        # Only the first actor publishes both addresses. The second publishes
        # one address, so changing the primary cannot alter its presentation.
        ctx = dict(self.ctx, entity_type="person", entity_id=self.person.pk,
                   assignment_id=self.assignment.pk, sharing_domain_id=self.domain.pk)
        edge = test_contact_writes.ContactWriteTests.relation(
            self, 0, public_contact_keys=[str(contact.pk) for contact in self.contacts])
        contact_writes.write_contact_profile(
            expected_revision=contact_writes.read_contact_profile(**ctx)["revision"],
            operation_id=uuid4(), full_name=self.person.full_name, contact_patch={"action": "KEEP"},
            relation_patch=[edge], confirmed_public=True, **ctx)
        actor = self.actors[0]
        api_before = contact_public.target_people(actor)
        html_before = contact_public.target_people(actor, html=True)[0]["public_contacts"]
        _, scope = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": self.person.full_name}]})
        match = review.detail(**scope)["matches"][0]
        detail = review.save(expected_revision=0, operation_id=uuid4(), command={
            "type": "IDENTITY", "mode": "EXISTING", "target_id": match["id"], "target_stamp": match["stamp"],
        }, **scope)
        target = next(item for item in detail["existing_contacts"] if item["id"] == self.contacts[1].pk)
        review.save(expected_revision=1, operation_id=uuid4(), command={
            "type": "CONTACT", "contact_id": target["id"], "expected_stamp": target["stamp"], "source_id": None,
            "mode": "USE", "kind": "EMAIL", "value": self.contacts[1].value, "primary": True,
            "country": "", "confirmed": True,
        }, **scope)
        review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        scope.pop("ordinal")
        plan = completion.plan(**scope)
        self.assertEqual([change["actor"] for change in plan["public_changes"]], [actor.name])
        change = plan["public_changes"][0]
        self.assertEqual(change["before"]["public_contacts"], html_before)
        self.assertEqual(change["after"]["public_contacts"], html_before[::-1])
        self.assertEqual(set(html_before[0]), {"type", "value", "dial_uri"})
        command = dict(scope, version=plan["version"], operation_id=uuid4())
        with self.assertRaisesMessage(jobs.DraftError, "PUBLIC_CONFIRMATION_REQUIRED"):
            completion.finish(**command, public_confirmation=None)
        self.assertEqual(contact_public.target_people(actor, html=True)[0]["public_contacts"], html_before)
        receipt = completion.finish(**command, public_confirmation=plan["version"])
        self.assertEqual(receipt["public_changes"], [change])
        self.assertEqual(contact_public.target_people(actor, html=True)[0]["public_contacts"], html_before[::-1])
        self.assertEqual(contact_public.target_people(actor), api_before)

    def test_new_public_channels_match_write_order_including_two_digit_source_positions(self):
        from crm.services import contact_public

        addresses = [f"new{12-i:02}@example.invalid" for i in range(12)]
        plan, command = self.approved({
            "AKTØRER": [{"actor_source_id": "a", "name": "New contact stage", "is_published": "true"}],
            "PERSONER": [{"person_source_id": "p", "full_name": "New performer", "contact_source_id": f"c{i}",
                          "contact_type": "EMAIL", "contact_value": value, "contact_primary": str(i == 6).lower()}
                         for i, value in enumerate(addresses)],
            "KOBLINGER": [{"link_source_id": "l", "actor_source_id": "a", "person_source_id": "p",
                           "role": "Performer", "status": "ACTIVE", "publish_person": "true",
                           "contact_source_id": f"c{i}", "publish_contact": str(i != 5).lower()}
                          for i in range(len(addresses))],
        })
        shown = next(item for item in plan["public_changes"] if item["kind"] == "person")["after"]["public_contacts"]
        self.assertEqual([c["value"] for c in shown], [addresses[6], *addresses[:5], *addresses[7:]])
        self.assertNotIn(addresses[5], str(plan["public_changes"]))
        completion.finish(**command)
        actor = Organization.objects.get(name="New contact stage")
        self.assertEqual(contact_public.target_people(actor, html=True)[0]["public_contacts"], shown)

    def test_response_lost_after_commit_can_be_recovered_over_the_api(self):
        from django.db import InterfaceError, connections
        from rest_framework.test import APIClient
        _, command = self.approved({"AKTØRER": [{"actor_source_id": "n", "name": "Single receipt"}]})
        client = APIClient()
        client.force_authenticate(self.user)
        url = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{command["job_id"]}/'
        data = {key: str(value) if key == "operation_id" else value for key, value in command.items()
                if key in ("operation_id", "revision", "version", "public_confirmation")}
        self.assertEqual(client.get(url + "final/", {"revision": command["revision"]}).data["version"], data["version"])
        db = connections["default"]
        commit = db._commit

        def lost():
            commit()
            raise InterfaceError("lost response")

        with patch.object(db, "_commit", side_effect=lost):
            response = client.post(url + "final/", data, format="json")
        self.assertEqual(response.status_code, 503)
        receipt = client.get(url + "result/")
        self.assertEqual(receipt.status_code, 200)
        self.assertIn("no-store", receipt["Cache-Control"])
        self.assertEqual(receipt.data["profiles"][0]["label"], "Single receipt")
        self.assertEqual(client.post(url + "final/", data, format="json").data, receipt.data)
        self.assertEqual(Organization.objects.filter(name="Single receipt").count(), 1)
