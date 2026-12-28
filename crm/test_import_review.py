from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from django.db import DatabaseError, close_old_connections, transaction
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_v2_start as fixtures
from crm.models import (
    Category, ImportDraftState, ImportReviewRevision, InternalTag, Organization, OrganizationNoteOverlay,
    OrganizationPerson, OrganizationTenantAssignment, Person, PersonContact, PersonPlace, PersonTenantAssignment,
    SharedEditorialTag, SharedOrganizationTag, Subcategory, Tag, Tenant,
)
from crm.services.import_v2 import analysis, jobs, review, review_queue, storage
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound


@override_settings(
    **fixtures.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True,
)
class ImportReviewTests(TransactionTestCase):
    setUp = fixtures.ImportStartTests.setUp
    create = fixtures.ImportStartTests.create
    command = fixtures.ImportStartTests.command

    def ready(self, rows=None):
        state = self.create(rows)
        analysis.start(job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4(), **self.ctx)
        while analysis.run_one():
            pass
        return state, {"job_id": state["id"], "revision": state["revision"], "ordinal": 0, **self.ctx}

    @override_settings(CANONICAL_WRITER_ENABLED=True, PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True,
                       GEOGRAPHIC_SUGGESTIONS_ENABLED=True)
    def test_office_filters_never_assign_or_guess_a_place(self):
        from crm.services import geography, places, place_sources
        ctx = dict(self.ctx, sharing_domain_id=self.domain.pk)
        self.membership.role = "gruppeadmin"
        self.membership.save()
        for slug in sorted({row[2] for row in geography.DEFAULT_RULES}):
            fixture_bound(Tenant, name=slug, slug=slug, sharing_domain=self.domain)
        areas = [("Harstad", "55"), ("Bodø", "18"), ("Trondheim", "50"), ("Vik", None)]
        places_in_file = [{"entity_type": "actor", "entity_source_id": "a", "country_code": "NO",
                           "original_place_value": name, "place_assignment_source_id": str(i)}
                          for i, (name, _) in enumerate(areas)]
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "Festival"}],
                               "PERSONER": [{"person_source_id": "p", "full_name": "Eksempel"}],
                               "STEDER": places_in_file})
        scope.pop("ordinal")
        initial = review_queue.page(**scope)
        self.assertEqual(initial["office_advice"]["groups"][0]["reasons"], ["Mangler aktivt regelsett"])
        geography.install(**ctx, use_default=True, operation_id=str(uuid4()),
                          expected_revision=geography.read_rules(**ctx)["revision"])
        review.save(expected_revision=0, operation_id=uuid4(), ordinal=0, command={
            "type": "IDENTITY", "mode": "CREATE", "target_id": None, "target_stamp": None}, **scope)
        for name, code in areas[:3]:
            place = places.create(operation_id=str(uuid4()), source_key=place_sources.record_key(
                geography.code_record("SSB_KLASS_104", code)), **ctx)["place"]
            index = next(row["ordinal"] for row in initial["rows"] if row["label"] == name)
            review.save(expected_revision=0, operation_id=uuid4(), ordinal=index, command={
                "type": "PLACE", "mode": "SELECT", "place_id": place["id"], "place_revision": place["revision"]}, **scope)
        groups = {item["name"]: item for item in review_queue.page(**scope)["office_advice"]["groups"]}
        north = groups["musikkontoretnord"]
        self.assertEqual(north["count"], 1)
        self.assertEqual(len(north["reasons"]), 2)
        self.assertEqual(groups["Uavklart"]["count"], 2)
        for code in (north["filter"], "GEO_OTHER", "GEO_MULTIPLE"):
            page = review_queue.page(filter_name=code, **scope)
            self.assertEqual([row["label"] for row in page["rows"]], ["Festival"])
            self.assertEqual(page["approved"], 0)
        with override_settings(PLACE_READ_ENABLED=False):
            blocked = review_queue.page(**scope, filter_name=north["filter"])
            self.assertEqual(blocked["rows"], [])
            self.assertEqual(blocked["office_advice"], {"unavailable": True})
        self.assertEqual(ImportReviewRevision.objects.count(), 4)
        vik = next(row["ordinal"] for row in initial["rows"] if row["label"] == "Vik")
        for revision, command in enumerate([{"type":"PLACE","mode":"OMIT","place_id":None,"place_revision":None},
                                             {"type":"SKIP","reason":"Avklart"}]):
            review.save(expected_revision=revision, operation_id=uuid4(), ordinal=vik, command=command, **scope)
            self.assertEqual([row["label"] for row in review_queue.page(filter_name="GEO_UNKNOWN", **scope)["rows"]], ["Eksempel"])
        rules = geography.default_rules(self.domain.pk)
        for rule in rules:
            rule["tenant_id"] = self.tenant.pk
        geography.install(**ctx, rules=rules, operation_id=str(uuid4()),
                          expected_revision=geography.read_rules(**ctx)["revision"])
        self.assertEqual(review_queue.page(filter_name="GEO_OTHER", **scope)["total"], 0)
        self.assertEqual(review_queue.page(filter_name="GEO_MULTIPLE", **scope)["total"], 0)
        _, plain = self.ready()
        review.save(expected_revision=0, operation_id=uuid4(), command={"type":"APPROVE"}, **plain)
        plain.pop("ordinal")
        self.assertEqual(review_queue.page(filter_name="GEO_UNKNOWN", **plain)["total"], 1)
        self.assertEqual(review_queue.page(**plain)["approved"], 1)
        self.assertFalse(OrganizationTenantAssignment.objects.exists() or PersonTenantAssignment.objects.exists())

    def test_review_only_persists_and_replays_the_candidate_revision(self):
        state, scope = self.ready()
        operation = uuid4()
        saved = review.save(expected_revision=0, operation_id=operation, command={"type": "APPROVE"}, **scope)
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertEqual(saved["review"]["decisions"], {"identity": {"mode": "CREATE"}})
        self.assertEqual(review.save(expected_revision=0, operation_id=operation, command={"type": "APPROVE"}, **scope), saved)
        self.assertTrue(review.read_back(operation_id=operation, **scope)["committed"])
        self.assertFalse(review.read_back(operation_id=uuid4(), **scope)["committed"])
        self.assertEqual(ImportDraftState.objects.get(job_id=state["id"]).revision, state["revision"])
        self.assertEqual(ImportReviewRevision.objects.count(), 1)
        self.assertFalse(Organization.objects.exists() or Person.objects.exists() or OrganizationPerson.objects.exists())
        with self.assertRaisesMessage(review.ReviewError, "OPERATION_CONTENT_CONFLICT"):
            review.save(expected_revision=0, operation_id=operation, command={"type": "UNRESOLVED"}, **scope)
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "UNRESOLVED"}, **scope)
        with self.assertRaises(DatabaseError), transaction.atomic():
            ImportReviewRevision.objects.update(status=ImportReviewRevision.Status.SKIPPED)

    @override_settings(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False)
    def test_disabled_lookup_shows_no_fields_and_cannot_be_accepted(self):
        self.choices["enrichment"] = "TARGETED"
        _, scope = self.ready({"AKTØRER": [
            {"actor_source_id": "a", "name": "Synthetic actor", "org_number": "123456785"}
        ]})
        offer = review.detail(**scope)["sources"][0]
        self.assertEqual(offer, {"id": offer["id"], "provider": "BRREG", "outcome": "DISABLED", "url": "", "fields": {}})
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(expected_revision=0, operation_id=uuid4(), command={
                "type": "SOURCE", "source_id": offer["id"], "field": "name",
            }, **scope)

    def test_reviewed_draft_rejects_mapping_selection_rules_and_exclusions(self):
        state, scope = self.ready()
        review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        for action in (
            {"kind": "MAPPING", "mapping": {}},
            {"kind": "SELECT", "selection": {"scope": "ALL"}},
            {"kind": "RULE", "field": "enrichment", "mode": "REPLACE", "value": "TARGETED"},
            {"kind": "SET_EXCLUSIONS", "keys": []},
        ):
            with self.assertRaisesMessage(jobs.DraftError, "REVIEW_IN_PROGRESS"):
                self.command(state, action)
        self.assertEqual(review.detail(**scope)["review"]["status"], "APPROVED")

    def test_conflicts_use_explicit_choice_blank_is_preserved_and_false_can_be_selected(self):
        _, scope = self.ready({"AKTØRER": [
            {"actor_source_id": "a", "name": "Synthetic actor", "website": "https://first.example.test"},
            {"actor_source_id": "a", "name": "Synthetic actor", "website": "https://second.example.test", "is_published": "false"},
        ]})
        before = review.detail(**scope)
        self.assertEqual(before["review"]["group"], "NEEDS_CHOICE")
        with self.assertRaises(review.ReviewBlocked) as denied:
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertEqual(denied.exception.problems[0]["section"], "sources")
        with self.assertRaises(review.ReviewError):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "FIELD", "field": "email", "mode": "IMPORT", "index": None}, **scope)
        saved = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "FIELD", "field": "website", "mode": "SOURCE_OPTION", "index": 1}, **scope)
        self.assertEqual((saved["review"]["status"], saved["review"]["group"]), ("OPEN", "READY"))
        self.assertIs(saved["candidate"]["fields"]["is_published"], False)
        edit = review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "field": "is_published", "mode": "IMPORT", "index": None}, **scope)
        self.assertEqual(edit["review"]["decisions"]["fields"], {"website": {"mode": "SOURCE_OPTION", "index": 1}, "is_published": {"mode": "IMPORT"}})
        self.assertEqual(ImportReviewRevision.objects.get(revision=1).decisions["fields"], {"website": {"mode": "SOURCE_OPTION", "index": 1}})

    def test_gate_api_no_store_and_source_corruption_fail_closed(self):
        _, scope = self.ready()
        client = APIClient()
        client.force_authenticate(self.user)
        endpoint = f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{scope["job_id"]}/review/0/'
        with override_settings(IMPORT_V2_REVIEW_ENABLED=False):
            self.assertEqual(client.get(endpoint, {"revision": scope["revision"]}).status_code, 404)
        response = client.get(endpoint, {"revision": scope["revision"]})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("no-store", response["Cache-Control"])
        with self.assertRaisesMessage(jobs.DraftError, "ACCESS_DENIED"):
            review.detail(**(scope | {"tenant_id": self.tenant.pk + 10_000}))
        source = ImportDraftState.objects.select_related("source").get(job_id=scope["job_id"]).source
        path = storage.file_path(source.storage_key)
        path.write_bytes(b"corrupt")
        with self.assertRaisesMessage(review.ReviewError, "IMPORT_FILE_UNAVAILABLE"):
            review.detail(**scope)

    def test_existing_identity_requires_a_fresh_confirmed_match(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Synthetic actor", org_number="123456785")
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": actor.name, "org_number": actor.org_number}]})
        target = review.detail(**scope)["matches"][0]
        action = {"type": "IDENTITY", "mode": "EXISTING", "target_id": target["id"], "target_stamp": target["stamp"]}
        review.save(expected_revision=0, operation_id=uuid4(), command=action, **scope)
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        actor.name = "Updated synthetic actor"
        actor.save(update_fields=["name"])
        reopened = review.detail(**scope)
        self.assertEqual((reopened["review"]["status"], reopened["review"]["group"]), ("STALE", "NEEDS_CHOICE"))
        self.assertEqual(reopened["matches"], [])

    def test_dependency_choice_resolves_without_writing_profile_or_relation(self):
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": "Synthetic actor"}],
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic person"}],
            "KOBLINGER": [{"link_source_id": "l", "actor_source_id": "a", "person_source_id": "p",
                          "role": "Artist", "status": "ACTIVE", "publish_person": "false"}],
            "STEDER": [{"place_assignment_source_id": "s", "entity_type": "actor", "entity_source_id": "a",
                        "original_place_value": "Vik", "country_code": "NO"}],
        })
        link = scope | {"ordinal": 2}
        dependency = review.detail(**link)["review"]["problems"][0]
        self.assertEqual(dependency["dependency"]["ordinal"], 0)
        self.assertEqual(dependency["section"], "relationships")
        with self.assertRaises(review.ReviewBlocked):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **link)
        self.assertIn("PLACE_REQUIRES_CHOICE", {
            item["code"] for item in review.detail(**(scope | {"ordinal": 3}))["review"]["problems"]
        })
        review.save(expected_revision=0, operation_id=uuid4(), command={"type":"PLACE","mode":"OMIT","place_id":None,"place_revision":None},
                    **(scope | {"ordinal":3}))
        for ordinal in (0, 1):
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **(scope | {"ordinal": ordinal}))
        saved = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **link)
        self.assertEqual(saved["review"]["status"], "APPROVED")
        self.assertIs(saved["candidate"]["fields"]["publish_person"], False)
        self.assertFalse(Organization.objects.exists() or Person.objects.exists() or OrganizationPerson.objects.exists())
        self.assertEqual(review.detail(**(scope | {"ordinal":3}))["review"]["decisions"]["place"]["mode"], "OMIT")

    def test_concurrent_fanout_and_rollback_keep_a_single_receipt(self):
        _, scope = self.ready()
        with patch.object(ImportReviewRevision.objects, "create", side_effect=DatabaseError("synthetic rollback")):
            with self.assertRaisesMessage(jobs.DraftError, "WRITE_OUTCOME_REQUIRES_READBACK"):
                review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertFalse(ImportReviewRevision.objects.exists())

        def invoke(operation):
            try:
                return review.save(expected_revision=0, operation_id=operation, command={"type": "UNRESOLVED"}, **scope)["committed_revision"]
            except review.ReviewError as exc:
                return str(exc)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(invoke, (uuid4(), uuid4())))
        self.assertCountEqual(result, [1, "STALE_REVISION"])
        self.assertEqual(ImportReviewRevision.objects.count(), 1)

    def test_dependent_approval_uses_semantic_target_identity(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Synthetic actor")
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": actor.name, "description": "Source description"}],
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic person"}],
            "KOBLINGER": [{"link_source_id": "l", "actor_source_id": "a", "person_source_id": "p", "role": "Artist", "status": "ACTIVE"}],
            "STEDER": [{"place_assignment_source_id": "s", "entity_type": "actor", "entity_source_id": "a",
                        "original_place_value": "Bodø", "municipality": "Bodø", "country_code": "NO"}],
        })

        def save(ordinal, expected_revision, command):
            return review.save(expected_revision=expected_revision, operation_id=uuid4(), command=command,
                               **(scope | {"ordinal": ordinal}))

        match = review.detail(**scope)["matches"][0]
        save(0, 0, {"type": "IDENTITY", "mode": "CREATE", "target_id": None, "target_stamp": None})
        for ordinal in (1, 2):
            save(ordinal, 0, {"type": "APPROVE"})
        save(3, 0, {"type":"PLACE","mode":"OMIT","place_id":None,"place_revision":None})
        save(3, 1, {"type": "APPROVE"})
        save(0, 1, {"type": "FIELD", "field": "description", "mode": "IMPORT", "index": None})
        self.assertTrue(all(review.detail(**(scope | {"ordinal": i}))["review"]["status"] == "APPROVED" for i in (2, 3)))
        save(0, 2, {"type": "IDENTITY", "mode": "EXISTING", "target_id": match["id"], "target_stamp": match["stamp"]})
        for ordinal in (2, 3):
            result = review.detail(**(scope | {"ordinal": ordinal}))["review"]
            self.assertEqual(result["status"], "STALE")
            self.assertIn("DEPENDENCY_CHANGED", {problem["code"] for problem in result["problems"]})

    def test_organization_number_mismatch_requires_a_separate_field_decision(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Same actor name", org_number="123456785")
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": actor.name, "org_number": "987654325"}]})
        match = review.detail(**scope)["matches"][0]
        self.assertEqual(match["conflicts"], ["ORGANIZATION_NUMBER_MISMATCH"])
        action = {"type": "IDENTITY", "mode": "EXISTING", "target_id": match["id"], "target_stamp": match["stamp"]}
        review.save(expected_revision=0, operation_id=uuid4(), command=action, **scope)
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        mismatch = next(item for item in blocked.exception.problems if item["code"] == "ORGANIZATION_NUMBER_MISMATCH")
        self.assertEqual((mismatch["field"], mismatch["section"]), ("org_number", "identity"))
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "field": "org_number", "mode": "KEEP", "index": None}, **scope)
        saved = review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertEqual(saved["review"]["status"], "APPROVED")

    def test_problem_keeps_source_field_and_location(self):
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "Synthetic actor", "is_published": "maybe"}]})
        problem = next(x for x in review.detail(**scope)["review"]["problems"] if x["code"] == "INVALID_BOOLEAN")
        self.assertEqual((problem["field"], problem["section"]), ("is_published", "visibility"))
        self.assertEqual(problem["refs"][0], {"sheet": "AKTØRER", "row": 2, "column": "is_published"})

    def test_reverse_guard_rejects_an_old_transaction_snapshot(self):
        from importlib import import_module
        from django.db import connection

        migration = import_module("crm.migrations.0062_import_review_revisions")
        with self.assertRaisesMessage(DatabaseError, "requires READ COMMITTED"), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                cursor.execute(migration.REVERSE_REVIEW_GUARD)

    def test_review_queue_next_neighbour_across_pages_after_approval(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        query_counts = []
        for count in (100, 500):
            state, scope = self.ready({"AKTØRER": [
                {"actor_source_id": str(i), "name": f"Synthetic candidate {i:03d}"} for i in range(count)
            ]})
            scope.pop("ordinal")
            with CaptureQueriesContext(connection) as queries:
                first = review_queue.page(**scope, filter_name="NOT_REVIEWED", query="Synthetic", anchor=49)
            query_counts.append(len(queries))
            self.assertEqual((first["total"], len(first["rows"]), first["next"], first["next_offset"]), (count,50,50,50))
            review.save(expected_revision=0, operation_id=uuid4(), command={"type":"APPROVE"}, ordinal=49, **scope)
            remaining = review_queue.page(**scope, filter_name="NOT_REVIEWED", query="Synthetic", anchor=49, locate=50)
            self.assertFalse(remaining["anchor_in_filter"])
            self.assertEqual((remaining["previous"],remaining["next"],remaining["total"]), (48,50,count-1))
            self.assertEqual(remaining["rows"][-1]["ordinal"], 50)
            self.assertEqual(review_queue.page(**scope, query="missing")["rows"], [])
            dashboard = analysis.status(job_id=state["id"], **self.ctx)["analysis"]
            self.assertEqual((dashboard["approved"], dashboard["candidate_groups"]), (1, remaining["candidate_groups"]))
        self.assertEqual(query_counts[0], query_counts[1])

    def test_normalized_business_name_matches_editorial_spelling_without_renaming(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="dama Di AS")
        fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "DAMA DI AS"}]})
        detail = review.detail(**scope)
        self.assertEqual(detail["candidate"]["original_fields"]["name"], "DAMA DI AS")
        self.assertEqual(detail["candidate"]["fields"]["name"], "Dama DI AS")
        self.assertEqual([match["id"] for match in detail["matches"]], [actor.pk])
        actor.refresh_from_db()
        self.assertEqual(actor.name, "dama Di AS")

    def test_unaffected_source_choices_can_be_reused_on_new_analysis_without_approval(self):
        state, scope = self.ready({"AKTØRER": [{"actor_source_id":"a","name":"Synthetic actor","description":"Source description"}]})
        review.save(expected_revision=0, operation_id=uuid4(),
                    command={"type":"FIELD","field":"description","mode":"IMPORT","index":None}, **scope)
        review.save(expected_revision=1, operation_id=uuid4(), command={"type":"APPROVE"}, **scope)
        choices = state["payload"]["settings"] | {"name":"Renamed synthetic job"}
        # A second tab opened before review cannot silently invalidate approvals on blur.
        for extra in ({}, {"new_analysis": False}, {"new_analysis": 1}):
            with self.assertRaisesMessage(jobs.DraftError, "REVIEW_IN_PROGRESS"):
                self.command(state, {"kind": "SETTINGS", "settings": choices, **extra})
        self.assertEqual(review.detail(**scope)["review"]["status"], "APPROVED")
        revised = self.command(state, {"kind":"SETTINGS","settings":choices, "new_analysis":True})
        analysis.start(job_id=state["id"], expected_revision=revised["revision"], operation_id=uuid4(), **self.ctx)
        while analysis.run_one():
            pass
        live_scope = scope | {"revision":revised["revision"]}
        current = review.detail(**live_scope)
        self.assertEqual((current["review"]["revision"], current["review"]["status"], current["can_reuse_fields"]), (0,"OPEN",["description"]))
        recovered = review.save(expected_revision=0, operation_id=uuid4(), command={"type":"REUSE_FIELDS"}, **live_scope)
        self.assertEqual(recovered["review"]["status"], "OPEN")
        self.assertNotIn("identity",recovered["review"]["decisions"])
        self.assertEqual(recovered["review"]["decisions"]["fields"], {"description":{"mode":"IMPORT"}})
        self.assertEqual(ImportReviewRevision.objects.count(),3)

    def test_typed_phone_and_channel_choices_never_write_crm(self):
        _, scope = self.ready({
            "AKTØRER":[{"actor_source_id":"a","name":"Synthetic actor"}],
            "PERSONER":[{"person_source_id":"p","full_name":"Synthetic person","contact_source_id":"phone",
                        "contact_type":"PHONE","contact_value":"41234567"}],
            "KOBLINGER":[{"link_source_id":"l","actor_source_id":"a","person_source_id":"p","role":"Musiker",
                          "status":"ACTIVE","contact_source_id":"phone","publish_person":"false","publish_contact":"false"}],
        })
        person = scope | {"ordinal":1}
        self.assertIn("PHONE_COUNTRY_REQUIRED", {item["code"] for item in review.detail(**person)["review"]["problems"]})
        contact = {"type":"CONTACT","source_id":"phone","contact_id":None,"mode":"USE","kind":"PHONE",
                   "value":"41234567","country":"","primary":True,"confirmed":True}
        with self.assertRaisesMessage(jobs.DraftError,"INVALID_REVIEW_COMMAND"):
            review.save(expected_revision=0, operation_id=uuid4(), command=contact, **person)
        focused = review.save(expected_revision=0, operation_id=uuid4(), command=contact | {"country":"NO"}, **person)
        self.assertEqual(focused["review"]["group"], "READY")
        self.assertEqual(focused["review"]["decisions"]["contacts"]["source:phone"]["normalized"], "+4741234567")
        relation = review.save(expected_revision=0, operation_id=uuid4(), ordinal=2, command={
            "type":"CHANNEL","source_id":"phone","public":False,
        }, **{key:value for key,value in scope.items() if key!="ordinal"})
        self.assertIs(relation["review"]["decisions"]["channels"]["phone"],False)
        self.assertFalse(Organization.objects.exists() or Person.objects.exists() or OrganizationPerson.objects.exists())

    def test_import_choice_cannot_approve_invalid_contact_or_field_value(self):
        _, scope = self.ready({
            "AKTØRER": [
                {"actor_source_id": "a", "name": "Synthetic actor", "email": "wrong", "website": "wrong site"},
                {"actor_source_id": "a", "name": "Synthetic actor", "website": "https://example.test"},
            ],
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic person", "contact_source_id": "email",
                          "contact_type": "EMAIL", "contact_value": "invalid source email"}],
        })
        review.save(expected_revision=0, operation_id=uuid4(), command={"type": "FIELD", "field": "email",
                    "mode": "IMPORT", "index": None}, **scope)
        candidate = review.detail(**scope)["candidate"]
        bad_index = candidate["conflicts"]["website"].index("wrong site")
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "field": "website",
                    "mode": "SOURCE_OPTION", "index": bad_index}, **scope)
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertEqual({p["field"] for p in blocked.exception.problems if p["code"] == "INVALID_FIELD_VALUE"},
                         {"email", "website"})
        person = scope | {"ordinal": 1}
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"}, **person)
        self.assertIn("INVALID_CONTACT_VALUE", {p["code"] for p in blocked.exception.problems})
        review.save(expected_revision=0, operation_id=uuid4(), command={"type": "CONTACT", "source_id": "email",
                    "contact_id": None, "mode": "USE", "kind": "EMAIL", "value": "valid@example.test",
                    "country": "", "primary": False, "confirmed": True}, **person)
        self.assertEqual(review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"},
                                    **person)["review"]["status"], "APPROVED")

    def test_existing_contact_edit_makes_name_matched_removal_stale(self):
        person = fixture_bound(Person, tenant=self.tenant, sharing_domain=self.domain, full_name="Existing synthetic person")
        fixture_assignment(PersonTenantAssignment, person=person, tenant=self.tenant)
        contact = PersonContact.objects.create(person=person, tenant=self.tenant, type="EMAIL", value="old@example.test")
        _, scope = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": person.full_name}]})
        target = review.detail(**scope)["matches"][0]
        self.assertIn("NAME", target["signals"])
        selected = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "EXISTING",
                               "target_id": target["id"], "target_stamp": target["stamp"]}, **scope)
        removal = {"type": "CONTACT", "source_id": None, "contact_id": contact.pk, "mode": "REMOVE",
                   "kind": "EMAIL", "value": "", "country": "", "primary": False, "confirmed": True}
        stamp = selected["existing_contacts"][0]["stamp"]
        PersonContact.objects.filter(pk=contact.pk).update(value="concurrent@example.test")
        with self.assertRaisesMessage(jobs.DraftError, "STALE_REVISION"):
            review.save(expected_revision=1, operation_id=uuid4(), command=removal | {"expected_stamp": stamp}, **scope)
        stamp = review.detail(**scope)["existing_contacts"][0]["stamp"]
        review.save(expected_revision=1, operation_id=uuid4(), command=removal | {"expected_stamp": stamp}, **scope)
        PersonContact.objects.filter(pk=contact.pk).update(value="new@example.test")
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        problem = next(p for p in blocked.exception.problems if p["code"] == "CONTACT_CONTEXT_CHANGED")
        key = problem["contact_choice_key"]
        review.save(expected_revision=2, operation_id=uuid4(), command={"type": "CONTACT_CLEAR", "key": key}, **scope)
        self.assertEqual(review.save(expected_revision=3, operation_id=uuid4(), command={"type": "APPROVE"},
                                    **scope)["review"]["status"], "APPROVED")
        contact.refresh_from_db()
        self.assertEqual(contact.value, "new@example.test")

    def test_omitted_person_contact_invalidates_link_public_channel_in_queue_and_detail(self):
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": "Synthetic actor"}],
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic person", "contact_source_id": "email",
                          "contact_type": "EMAIL", "contact_value": "public@example.test"}],
            "KOBLINGER": [{"link_source_id": "l", "actor_source_id": "a", "person_source_id": "p",
                           "role": "Musiker", "status": "ACTIVE", "contact_source_id": "email", "publish_contact": "true"}],
        })
        for ordinal in (0, 1, 2):
            self.assertEqual(review.save(expected_revision=0, operation_id=uuid4(), command={"type": "APPROVE"},
                                        **(scope | {"ordinal": ordinal}))["review"]["status"], "APPROVED")
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "CONTACT", "source_id": "email",
                    "contact_id": None, "mode": "OMIT", "kind": "EMAIL", "value": "", "country": "",
                    "primary": False, "confirmed": True}, **(scope | {"ordinal": 1}))
        link = scope | {"ordinal": 2}
        self.assertEqual(review.detail(**link)["review"]["status"], "STALE")
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **link)
        self.assertIn("CONTACT_CHANNEL_UNAVAILABLE", {p["code"] for p in blocked.exception.problems})
        queue = review_queue.page(**{key: value for key, value in scope.items() if key != "ordinal"})
        self.assertEqual(queue["rows"][2]["status"], "STALE")

    @override_settings(CANONICAL_WRITER_ENABLED=True, PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True)
    def test_person_place_source_cannot_implicitly_approve_public_visibility(self):
        from crm.services import places
        place = places.create(operation_id=str(uuid4()), sharing_domain_id=self.domain.pk, manual={
            "name": "Synthetic locality", "country_code": "NO", "kind": "LOCALITY", "region": "Nordland",
            "municipality": "Bodø", "locality": "", "confirmed": True,
        }, **self.ctx)["place"]
        _, scope = self.ready({
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic person"}],
            "STEDER": [{"place_assignment_source_id": "x", "entity_type": "person", "entity_source_id": "p",
                        "original_place_value": "Synthetic locality", "country_code": "NO", "is_public": "true"}],
        })
        review.save(expected_revision=0, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "CREATE",
                    "target_id": None, "target_stamp": None}, **scope)
        candidate = scope | {"ordinal": 1}
        review.save(expected_revision=0, operation_id=uuid4(), command={"type": "PLACE", "mode": "SELECT",
                    "place_id": place["id"], "place_revision": place["revision"]}, **candidate)
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=1, operation_id=uuid4(), command={"type": "APPROVE"}, **candidate)
        self.assertIn("PERSON_PLACE_PUBLIC_REQUIRES_RELATION", {p["code"] for p in blocked.exception.problems})
        review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "field": "is_public",
                    "mode": "VALUE", "value": False}, **candidate)
        self.assertEqual(review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"},
                                    **candidate)["review"]["status"], "APPROVED")
        self.assertFalse(PersonPlace.objects.exists())

    @override_settings(SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True)
    def test_crm_classification_conflicts_and_private_projection_follow_exact_tenant(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Synthetic category match")
        other = fixture_bound(Tenant, name="Other synthetic", slug="other-synthetic", sharing_domain=self.domain)
        own = fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        foreign = fixture_assignment(OrganizationTenantAssignment, tenant=other, organization=actor)
        music, _ = Category.objects.get_or_create(slug="musikk", defaults={"name": "Musikk"})
        artist, _ = Subcategory.objects.get_or_create(category=music, slug="musikere", defaults={"name":"Musikere"})
        actor.categories.add(music)
        actor.subcategories.add(artist)
        actor.tags.add(Tag.objects.create(tenant=self.tenant, name="Own editorial"), Tag.objects.create(tenant=other, name="Other editorial"))
        actor.internal_tags.add(InternalTag.objects.create(tenant=self.tenant, name="Own private"),
                                InternalTag.objects.create(tenant=other, name="Other private"))
        OrganizationNoteOverlay.objects.create(assignment=own, note="Own note")
        OrganizationNoteOverlay.objects.create(assignment=foreign, note="Other note")
        shared = fixture_bound(SharedEditorialTag, sharing_domain=self.domain, name="Domain editorial", slug="domain-editorial")
        SharedOrganizationTag.objects.create(organization=actor, tag=shared)
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": actor.name, "category":"film",
                                          "editorial_tags":"Imported editorial", "internal_tags":"Imported private"}]})
        match = review.detail(**scope)["matches"][0]
        profile = match["profile"]
        self.assertEqual(profile["category"], ["musikk"])
        self.assertEqual(profile["subcategory"], ["Musikere"])
        self.assertEqual(profile["editorial_tags"], ["Domain editorial", "Own editorial"])
        self.assertEqual(profile["internal_tags"], ["Own private"])
        self.assertEqual(profile["tenant_note"], "Own note")
        result = review.save(expected_revision=0, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "EXISTING",
                             "target_id": match["id"], "target_stamp": match["stamp"]}, **scope)
        self.assertEqual({p["field"] for p in result["review"]["problems"] if p["code"] == "CRM_FIELD_CONFLICT"},
                         {"category", "editorial_tags", "internal_tags"})
        old_stamp = result["crm_field_stamps"]["tenant_note"]
        OrganizationNoteOverlay.objects.filter(assignment=own).update(note="New own note")
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            review.save(expected_revision=1, operation_id=uuid4(), command={"type": "FIELD", "mode": "VALUE",
                        "field": "tenant_note", "value": "Edited own note", "expected_stamp": old_stamp}, **scope)
        for revision, field in enumerate(("category", "editorial_tags", "internal_tags"), 1):
            review.save(expected_revision=revision, operation_id=uuid4(), command={"type": "FIELD", "mode": "KEEP",
                        "index": None, "field": field, "expected_stamp": result["crm_field_stamps"][field]}, **scope)
        self.assertEqual(review.save(expected_revision=4, operation_id=uuid4(), command={"type": "APPROVE"},
                                    **scope)["review"]["status"], "APPROVED")
        actor.categories.clear()
        self.assertEqual(review.detail(**scope)["review"]["status"], "STALE")

    @override_settings(TENANT_NOTE_OVERLAYS_ENABLED=True)
    def test_field_selected_before_existing_identity_requires_explicit_rebinding(self):
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Synthetic note match")
        assignment = fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        OrganizationNoteOverlay.objects.create(assignment=assignment, note="Old synthetic note")
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": actor.name}]})
        field = {"type": "FIELD", "mode": "VALUE", "field": "tenant_note", "value": "Reviewed note"}
        review.save(expected_revision=0, operation_id=uuid4(), command=field, **scope)
        match = review.detail(**scope)["matches"][0]
        selected = review.save(expected_revision=1, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "EXISTING",
                               "target_id": match["id"], "target_stamp": match["stamp"]}, **scope)
        self.assertEqual(selected["review"]["decisions"]["fields"]["tenant_note"]["value"], "Reviewed note")
        OrganizationNoteOverlay.objects.filter(assignment=assignment).update(note="New synthetic note")
        with self.assertRaises(review.ReviewBlocked) as blocked:
            review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **scope)
        self.assertIn("CRM_FIELD_CONTEXT_CHANGED", {p["code"] for p in blocked.exception.problems})
        current = review.detail(**scope)["crm_field_stamps"]["tenant_note"]
        review.save(expected_revision=2, operation_id=uuid4(), command=field | {"expected_stamp": current}, **scope)
        self.assertEqual(review.save(expected_revision=3, operation_id=uuid4(), command={"type": "APPROVE"},
                                    **scope)["review"]["status"], "APPROVED")

    def test_existing_link_conflicts_bind_to_the_authorized_canonical_edge(self):
        from crm.services.import_v2 import review_choices

        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Existing synthetic actor")
        person = fixture_bound(Person, tenant=self.tenant, sharing_domain=self.domain, full_name="Existing synthetic contact")
        fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
        fixture_assignment(PersonTenantAssignment, tenant=self.tenant, person=person)
        other = fixture_bound(Tenant, name="Synthetic sibling", slug="synthetic-sibling", sharing_domain=self.domain)
        fixture_assignment(OrganizationTenantAssignment, tenant=other, organization=actor)
        edge = OrganizationPerson.objects.create(tenant=self.tenant, sharing_domain=self.domain, organization=actor, person=person,
                                                role="Existing role", status="ACTIVE", publish_person=True)
        self.assertEqual(review_choices.current_links([(actor.pk, person.pk)], tenant_id=other.pk, domain_id=self.domain.pk), {})
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": actor.name}],
            "PERSONER": [{"person_source_id": "p", "full_name": person.full_name}],
            "KOBLINGER": [{"link_source_id": "l", "actor_source_id": "a", "person_source_id": "p",
                           "role": "Imported role", "publish_person": "false"}],
        })
        for ordinal in (0, 1):
            target_scope = scope | {"ordinal": ordinal}
            target = review.detail(**target_scope)["matches"][0]
            review.save(expected_revision=0, operation_id=uuid4(), command={"type": "IDENTITY", "mode": "EXISTING",
                        "target_id": target["id"], "target_stamp": target["stamp"]}, **target_scope)
        link = scope | {"ordinal": 2}
        shown = review.detail(**link)
        self.assertEqual(shown["crm_link"], {"role": "Existing role", "title": None, "status": "ACTIVE", "publish_person": True})
        self.assertEqual({p["field"] for p in shown["review"]["problems"] if p["code"] == "CRM_FIELD_CONFLICT"},
                         {"role", "publish_person"})
        for revision, field in enumerate(("role", "publish_person")):
            review.save(expected_revision=revision, operation_id=uuid4(), command={"type": "FIELD", "mode": "KEEP",
                        "index": None, "field": field, "expected_stamp": shown["crm_field_stamps"][field]}, **link)
        approved = review.save(expected_revision=2, operation_id=uuid4(), command={"type": "APPROVE"}, **link)
        self.assertEqual(approved["review"]["status"], "APPROVED")
        edge.refresh_from_db()
        self.assertEqual((edge.role, edge.status, edge.publish_person), ("Existing role", "ACTIVE", True))
        OrganizationPerson.objects.filter(pk=edge.pk).update(role="Changed CRM role")
        queue = review_queue.page(**{key: value for key, value in scope.items() if key != "ordinal"})
        self.assertEqual(queue["rows"][2]["status"], "STALE")

    @override_settings(CANONICAL_WRITER_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True)
    def test_private_image_approval_is_not_transferred_to_selected_existing_identity(self):
        from pathlib import Path
        from django.conf import settings
        from crm.models import ImportPreparedImageApproval, OrganizationImageRelease, OrganizationImageSelection, OrganizationTenantAssignment
        from crm.services import image_home
        from crm.services.import_v2 import image_preparation
        from crm.test_import_v2_image_preparation import PrivateImagePreparationTests
        from crm.test_phase6a1_foundation import fixture_assignment

        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.domain, name="Test image identity", org_number="123456785")
        assignment = fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        actor.refresh_from_db()
        self.user.is_superuser = self.user.is_staff = True
        self.user.save()
        image_home.establish_legacy_home(
            expected_stamp=str(actor.canonical_write_stamp), operation_id=str(uuid4()), approval_reference="Synthetic only",
            code_baseline="a"*40, sharing_domain_id=self.domain.pk, entity_type="organization", entity_id=actor.pk,
            assignment_id=assignment.pk, **self.ctx,
        )
        self.user.is_superuser = self.user.is_staff = False
        self.user.save()
        _, scope = self.ready({"AKTØRER":[{"actor_source_id":"a","name":actor.name,"org_number":actor.org_number}]})
        target = review.detail(**scope)["matches"][0]
        review.save(expected_revision=0, operation_id=uuid4(), command={"type":"IDENTITY","mode":"CREATE","target_id":None,"target_stamp":None}, **scope)
        media = settings.STORAGES.copy()
        for key in ("image_originals_private","image_renditions_public","public_image_delivery"):
            media[key]={"BACKEND":"django.core.files.storage.FileSystemStorage","OPTIONS":{"location":str(Path(self.tmp.name)/key)}}
        new_scope = scope | {"organization_id":None}
        with override_settings(STORAGES=media), patch.object(image_preparation.safety_guards,"require_source_checksum_allowed",return_value=1):
            draft = image_preparation.prepare(operation_id=uuid4(),kind="UPLOAD",
                upload=PrivateImagePreparationTests.encoded_image(self),
                options={"image_kind":"photo","focus_x":0.5,"focus_y":0.5,"zoom":1},**new_scope)
            chosen = image_preparation.approve(preparation_id=draft["id"],operation_id=uuid4(),expected_revision=0,
                                               rights=True,alt_text="",credit="",**new_scope)
            review.save(expected_revision=1,operation_id=uuid4(),command={
                "type":"IDENTITY","mode":"EXISTING","target_id":target["id"],"target_stamp":target["stamp"],
            },**scope)
            with self.assertRaisesMessage(jobs.DraftError,"STALE_REVISION"):
                image_preparation.current(**new_scope)
            self.assertIsNone(image_preparation.current(**(scope | {"organization_id":actor.pk}))["image"])
        self.assertIsNone(ImportPreparedImageApproval.objects.get(pk=chosen["id"]).preparation.organization_id)
        self.assertFalse(OrganizationImageSelection.objects.exists() or OrganizationImageRelease.objects.exists())
