"""Synthetic CRM matching through review and completion. No provider calls."""
from unittest.mock import patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_completion, test_import_v2_matching, test_import_v2_start
from crm.models import (ImportAnalysisResult, Organization, OrganizationTenantAssignment, Person,
                        PersonTenantAssignment, Tenant)
from crm.services import canonical_assignments, place_relations, places
from crm.services.import_v2 import completion, image_preparation, jobs, live_matches, matching, review
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound


@override_settings(**test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True)
class NameVariantTests(TransactionTestCase):
    setUp = test_import_v2_start.ImportStartTests.setUp
    actor = test_import_v2_matching.ImportMatchingTests.actor
    person = test_import_v2_matching.ImportMatchingTests.person

    def evaluate(self, rows):
        basis = [dict(type=kind, key=f"{kind}:{i}", fields={"name" if kind == "actor" else "full_name": name, **extra},
                      contacts=[], problems=[]) for i, (kind, name, extra) in enumerate(rows)]
        return matching.evaluate(basis, tenant_id=self.tenant.pk, domain_id=self.domain.pk)

    def test_legal_suffix_spacing_transliterations_and_middle_name_are_hints_only(self):
        registered = self.actor("Syntetisk Fjord-scene")
        person = self.person("Tiril Prøven")
        actor, human = self.evaluate([("actor", "Syntetisk Fjordscene AS", {}),
                                      ("person", "Tiril Siri Proeven", {})])
        for record, owner in ((actor, registered), (human, person)):
            self.assertEqual(record["outcome"], "PROBABLE")
            hit, = record["data"]["targets"]
            self.assertEqual((hit["id"], hit["signals"]), (owner.pk, ["NAME_VARIANT"]))
        registered.refresh_from_db()
        self.assertEqual(registered.name, "Syntetisk Fjord-scene")

    def test_ambiguous_variants_do_not_mask_registration_conflict(self):
        self.actor("Syntetisk prøvescene AS", org_number="123456785")
        actor, = self.evaluate([("actor", "Syntetisk prøvescene", {"org_number":"987654325"})])
        self.assertEqual(actor["outcome"], "CONFLICT")
        self.assertEqual(actor["data"]["targets"][0]["conflicts"], ["ORGANIZATION_NUMBER_MISMATCH"])

    def test_same_first_name_or_last_name_alone_is_not_a_match(self):
        self.person("Liv Testen")
        self.person("Tiril Annen")
        result, = self.evaluate([("person", "Tiril Testen", {})])
        self.assertEqual(result["outcome"], "NO_MATCH")

    @override_settings(PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, CANONICAL_WRITER_ENABLED=True)
    def test_two_similar_names_in_two_municipalities_use_place_as_ranking_only(self):
        ctx = self.ctx | {"sharing_domain_id": self.domain.pk}
        ids = []
        for municipality in ("Vestvik", "Austvik"):
            actor = self.actor("Test-scenen AS")
            ids.append(actor.pk)
            assignment = fixture_assignment(OrganizationTenantAssignment, tenant=self.tenant, organization=actor)
            place = places.create(operation_id=str(uuid4()), manual={
                "name": municipality, "kind": "MUNICIPALITY", "country_code": "NO", "region": "Nordland",
                "municipality": municipality, "locality": "", "confirmed": True,
            }, **ctx)["place"]["id"]
            actor_ctx = dict(ctx, entity_type="organization", entity_id=actor.pk, assignment_id=assignment.pk)
            place_relations.write(revision=place_relations.read(**actor_ctx)["revision"], operation_id=str(uuid4()),
                                  rows=[dict(key=str(uuid4()), id=None, place_id=place, role="BASE", is_primary=True,
                                             is_public=False, active=True, raw_text=municipality, action="SET")],
                                  confirmed_public=False, **actor_ctx)
        result, _ = self.evaluate([
            ("actor", "Testscenen", {}),
            ("place", "", dict(entity_type="actor", entity_source_id="0", country_code="NO",
                               region="Nordland", original_place_value="Austvik")),
        ])
        hits = result["data"]["targets"]
        self.assertEqual([hit["id"] for hit in hits], ids[::-1])
        self.assertEqual(hits[0]["signals"], ["NAME_VARIANT", "PLACE_CONTEXT"])
        self.assertEqual(hits[1]["signals"], ["NAME_VARIANT"])


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
)
class LiveMatchesTests(TransactionTestCase):
    setUp = test_import_completion.CompletionTests.setUp
    ready = test_import_completion.CompletionTests.ready
    create = test_import_completion.CompletionTests.create

    def before_contact_mapping(self):
        other = fixture_bound(Tenant, name="Other", slug="other", sharing_domain=self.domain)
        self.foreign = fixture_bound(Person, tenant=other, sharing_domain=self.domain, full_name="Visitor Synthetic",
                                     note="Invisible note", email="other@example.invalid")
        fixture_assignment(PersonTenantAssignment, person=self.foreign, tenant=other)

    def save(self, scope, revision, **command):
        return review.save(**scope, operation_id=uuid4(), expected_revision=revision, command=command)

    def select(self, scope, revision, match):
        return self.save(scope, revision, type="IDENTITY", mode="EXISTING",
                         target_id=match["id"], target_stamp=match["stamp"])

    def finish(self, scope, pk):
        before = Organization.objects.count()
        job = {k: v for k, v in scope.items() if k != "ordinal"}
        plan = completion.plan(**job)
        self.assertTrue(plan["version"])
        self.assertEqual(plan["public_changes"], [])
        result = completion.finish(**job, version=plan["version"], operation_id=uuid4(), public_confirmation=None)
        saved, = result["profiles"]
        self.assertEqual((saved["id"], saved["created"]), (pk, False))
        self.assertEqual(Organization.objects.count(), before)

    def new_actor(self, name):
        return canonical_assignments.create_organization(
            values={"name": name}, tenant_ids=[self.tenant.pk], home_tenant_id=self.tenant.pk,
            sharing_domain_id=self.domain.pk, operation_id=str(uuid4()), **self.ctx)["entity_id"]

    def test_corrected_actor_name_rechecks_creation_and_final_plan(self):
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "Different venue"}]})
        self.save(scope, 0, type="APPROVE")
        updated = self.save(scope, 1, type="FIELD", field="name", mode="VALUE", value=self.actors[0].name)
        self.assertEqual(updated["match_status"], "STALE")
        self.assertEqual(updated["matches"][0]["id"], self.actors[0].pk)
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 2, type="APPROVE")
        self.save(scope, 2, type="IDENTITY", mode="CREATE", target_id=None, target_stamp=None)
        self.save(scope, 3, type="APPROVE")
        self.assertTrue(completion.plan(**{k:v for k,v in scope.items() if k != "ordinal"})["version"])

    def test_new_contact_suggests_authorized_person_and_never_auto_merges(self):
        _, scope = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": "Unrelated Test"}]})
        frozen = ImportAnalysisResult.objects.get(task__kind="MATCH")
        shown = self.save(scope, 0, type="CONTACT", kind="EMAIL", value=self.contacts[0].value,
                          mode="USE", primary=False, country="", confirmed=True, source_id=None, contact_id=None)
        self.assertEqual(shown["match_status"], "POSSIBLE")
        self.assertIn("EMAIL", shown["matches"][0]["signals"])
        self.assertIsNone(shown["proposed_identity"])
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 1, type="APPROVE")
        frozen.refresh_from_db()
        self.assertEqual(frozen.data["targets"], [])

    def test_search_outside_analysis_choice_reaches_image_context_and_completion(self):
        pk = self.new_actor("Previous name")
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "Changed name"}]})
        self.assertEqual(review.detail(**scope)["match_status"], "NONE")
        target, = live_matches.search(**scope, expected_revision=0, query="previous")["matches"]
        self.assertTrue(target["assigned"])
        self.assertEqual(target["id"], pk)
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            self.select(scope, 0, dict(target, id=self.actors[1].pk))
        chosen = self.select(scope, 0, target)
        self.assertEqual(chosen["match_status"], "CONFIRMED")
        self.assertEqual(chosen["matches"][0]["signals"], ["CRM_SEARCH"])
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            self.select(scope, 1, target)
        with override_settings(IMAGE_ASSET_FEATURE_ENABLED=True), jobs.boundary():
            image_preparation._scope(**scope, organization_id=pk)
        self.save(scope, 1, type="FIELD", field="name", mode="KEEP", index=None,
                  expected_stamp=chosen["crm_field_stamps"]["name"])
        self.save(scope, 2, type="APPROVE")
        self.finish(scope, pk)
        self.assertEqual(Organization.objects.get(pk=pk).name, "Previous name")

    def test_late_target_blocks_auto_create_and_survives_reopen_without_mutating_analysis(self):
        name = "New venue"
        _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": name}]})
        result = ImportAnalysisResult.objects.get(task__kind="MATCH")
        original = result.data
        self.assertEqual(original["targets"], [])
        pk = self.new_actor(name)
        shown = review.detail(**scope)
        self.assertEqual((shown["match_status"], shown["proposed_identity"]), ("POSSIBLE", None))
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 0, type="APPROVE")
        self.select(scope, 0, shown["matches"][0])
        self.assertEqual(review.detail(**scope)["match_status"], "CONFIRMED")
        self.save(scope, 1, type="APPROVE")
        result.refresh_from_db()
        self.assertEqual(result.data, original)
        self.finish(scope, pk)

    def test_view_legacy_analysis_with_new_matching_and_explicit_different_company(self):
        with patch.object(matching, "name_variants", return_value=set()):
            _, scope = self.ready({"AKTØRER": [{"actor_source_id": "a", "name": "Actor 0 AS"}]})
            self.save(scope, 0, type="APPROVE")
        shown = review.detail(**scope)
        self.assertEqual(shown["match_status"], "STALE")
        self.assertEqual(shown["matches"][0]["signals"], ["NAME_VARIANT"])
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 1, type="APPROVE")
        self.save(scope, 1, type="IDENTITY", mode="CREATE", target_id=None, target_stamp=None)
        self.save(scope, 2, type="APPROVE")
        job = {k: v for k, v in scope.items() if k != "ordinal"}
        plan = completion.plan(**job)
        self.assertTrue(plan["version"])
        self.new_actor("Actor-0 AS")
        with self.assertRaisesMessage(jobs.DraftError, "STALE_MATCH_CONTEXT"):
            completion.finish(**job, version=plan["version"], operation_id=uuid4(), public_confirmation=None)
        self.assertFalse(Organization.objects.filter(name="Actor 0 AS").exists())

    def test_manual_person_search_exposes_no_foreign_private_fields_and_rejects_reuse(self):
        _, scope = self.ready({"PERSONER": [{"person_source_id": k, "full_name": "Unrelated " + k} for k in "ab"]})
        hit, = live_matches.search(**scope, expected_revision=0, query="Visito")["matches"]
        self.assertFalse(hit["assigned"])
        with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
            self.select(dict(scope, ordinal=1), 0, hit)
        chosen = self.select(scope, 0, hit)
        self.assertEqual(chosen["matches"][0]["id"], self.foreign.pk)
        self.assertIsNone(chosen["matches"][0]["profile"])
        for value in ("Invisible note", "other@example.invalid"):
            self.assertNotIn(value, str([hit, chosen]))

    def test_explicit_actor_refreshes_person_relation_support_without_automatic_merging(self):
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": self.actors[0].name}],
            "PERSONER": [{"person_source_id": "p", "full_name": "Synthetic Example person"}],
            "KOBLINGER": [{"actor_source_id": "a", "person_source_id": "p", "link_source_id": "l"}],
        })
        person = dict(scope, ordinal=1)
        self.assertEqual(review.detail(**person)["matches"][0]["signals"], ["NAME_VARIANT"])
        self.select(scope, 0, review.detail(**scope)["matches"][0])
        shown = review.detail(**person)
        self.assertEqual(shown["matches"][0]["signals"], ["ACTOR_RELATION", "NAME_VARIANT"])
        self.assertEqual(shown["match_status"], "POSSIBLE")
        self.save(scope, 1, type="IDENTITY", mode="CREATE", target_id=None, target_stamp=None)
        self.assertEqual(review.detail(**person)["matches"][0]["signals"], ["NAME_VARIANT"])
