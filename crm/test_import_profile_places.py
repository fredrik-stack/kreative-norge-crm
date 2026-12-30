"""Synthetic, isolated transitions from a source profile through a typed place link."""
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_completion, test_import_v2_start
from crm.models import GlobalPlaceGrant, ImportReviewRevision, OrganizationPlace, PersonPlace
from crm.services import places, place_relations
from crm.services.import_v2 import analysis, completion, jobs, review, review_queue


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, STRUCTURED_PLACE_PUBLIC_ENABLED=True,
)
class ProfilePlaceTests(TransactionTestCase):
    create = test_import_completion.CompletionTests.create
    ready = test_import_completion.CompletionTests.ready
    setUp = test_import_completion.CompletionTests.setUp

    def place(self, name="Alta", region="Finnmark", kind="MUNICIPALITY"):
        return places.create(operation_id=str(uuid4()), sharing_domain_id=self.domain.pk, manual={
            "country_code": "NO", "name": name, "kind": kind, "municipality": name,
            "region": region, "locality": "", "confirmed": True,
        }, **self.ctx)["place"]

    def actor(self, name="Syntetisk scene"):
        return self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": name}],
            "STEDER": [{"place_assignment_source_id": "s", "entity_type": "actor", "entity_source_id": "a",
                        "original_place_value": "Alta", "country_code": "NO", "region": "Finnmark",
                        "is_public": "true", "is_primary": "true"}],
        })[1]

    def choice(self, place, ordinal=None, version=None):
        return {"type": "PROFILE_PLACE", "place_ordinal": ordinal, "expected_place_revision": version,
                "mode": "SELECT" if place else "OMIT", "place_id": place["id"] if place else None,
                "place_revision": place["revision"] if place else None}

    def save(self, scope, version, command, op=None):
        return review.save(**scope, expected_revision=version, operation_id=op or uuid4(), command=command)

    def finish(self, scope, places_count=1):
        ctx = {k: v for k, v in scope.items() if k != "ordinal"}
        plan = completion.plan(**ctx)
        self.assertEqual(plan["counts"]["unresolved"], 0)
        self.assertEqual(plan["counts"]["approved_places"], places_count)
        self.assertEqual(plan["public_changes"], [])
        args = dict(**ctx, operation_id=uuid4(), version=plan["version"], public_confirmation=None)
        return completion.finish(**args)

    def test_profile_confirms_its_source_row_once_without_approving_or_publishing_profile(self):
        place = self.place()
        scope = self.actor()
        row, = review.detail(**scope)["related_places"]
        self.assertEqual([p["id"] for p in row["options"]], [place["id"]])
        op = uuid4()
        command = self.choice(place, row["ordinal"], row["revision"])
        result = self.save(scope, 0, command, op)
        self.assertEqual(result["review"]["status"], "OPEN")
        self.assertEqual(result["related_places"][0]["status"], "APPROVED")
        self.assertEqual(self.save(scope, 0, command, op)["committed_revision"], 1)
        self.assertEqual(ImportReviewRevision.objects.count(), 2)
        self.assertFalse(OrganizationPlace.objects.exists())
        self.save(scope, 1, {"type": "APPROVE"})
        self.finish(scope)
        link = OrganizationPlace.objects.get()
        self.assertEqual(link.organization.name, "Syntetisk scene")
        self.assertEqual((link.is_public, link.is_primary, link.raw_text), (False, False, "Alta"))

    def test_trial_no_register_match_can_omit_and_continue_without_creating_a_place(self):
        from django.utils import timezone
        from rest_framework.test import APIClient
        from crm.models import ImportModelOffer, Place, PlaceChange
        scope = self.actor()
        detail = review.detail(**scope, card=True)
        self.assertEqual(detail["job_id"], scope["job_id"])
        self.assertFalse(detail["model_trial"])
        ImportModelOffer.objects.create(run_id=detail["analysis_id"], ordinal=0, grant="z"*64,
                                        expires_at=timezone.now(), status="EXPIRED")
        self.assertTrue(review.detail(**scope, card=True)["model_trial"])
        self.assertTrue(review.detail(**(scope | {"ordinal": 1}))["model_trial"])
        row, = detail["related_places"]
        self.assertIsNone(row["offer"])
        self.assertEqual(row["options"], [])
        api = APIClient()
        api.force_authenticate(self.user)
        endpoint = f"/api/tenants/{self.tenant.pk}/places/"
        create = dict(operation_id=str(uuid4()),
                      manual=dict(name="Syntetisk by", country_code="NO", region="Finnmark", kind="CITY",
                                  locality="", municipality="", confirmed=True),
                      import_review=dict(job_id=scope["job_id"], revision=scope["revision"]))
        self.assertEqual(api.post(endpoint, create, format="json").status_code, 403)
        self.assertFalse(Place.objects.exists())
        self.assertFalse(PlaceChange.objects.exists())
        self.save(scope, 0, self.choice(None, row["ordinal"], row["revision"]))
        updated = review.detail(**scope, card=True)
        self.assertEqual(updated["related_places"][0]["status"], "SKIPPED")
        card = updated["card"]
        review.save(**scope, card=True, expected_revision=1, operation_id=uuid4(),
                    command=dict(type="CARD", action="APPROVE", stamp=card["stamp"], image_revision=0))
        self.assertEqual(review.detail(**scope, card=True)["review"]["status"], "APPROVED")
        self.assertFalse(Place.objects.exists())

    def test_manual_place_creation_from_import_requires_current_review(self):
        from rest_framework.test import APIClient
        from crm.models import Place
        api = APIClient()
        api.force_authenticate(self.user)
        scope = self.actor()
        endpoint = f"/api/tenants/{self.tenant.pk}/places/"
        payload = dict(operation_id=str(uuid4()),
                       manual=dict(name="Syntetisk by", country_code="NO", region="Finnmark", kind="CITY",
                                   locality="", municipality="", confirmed=True))
        current = dict(job_id=scope["job_id"], revision=scope["revision"])
        for invalid in (None, {}, current | {"revision": 1000}, current | {"job_id": True}):
            response = api.post(endpoint, payload | {"import_review": invalid}, format="json")
            self.assertIn(response.status_code, [400, 403])
        self.assertFalse(Place.objects.exists())
        self.assertEqual(api.post(endpoint, payload | {"import_review": current}, format="json").status_code, 201)
        self.assertEqual(Place.objects.count(), 1)
        self.assertFalse(OrganizationPlace.objects.exists())

    def test_no_place_guess_from_profile_name_or_from_mismatched_type_in_queue_or_card(self):
        self.place(kind="MUNICIPALITY")
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": "Alta uten sted"},
                        {"actor_source_id": "b", "name": "Syntetisk scene"}],
            "STEDER": [{"place_assignment_source_id": "s", "entity_type": "actor", "entity_source_id": "b",
                        "original_place_value": "Alta", "country_code": "NO", "kind": "LOCALITY"}],
        })
        first = review.detail(**scope, card=True)
        self.assertFalse(first["related_places"])
        self.assertIsNone(first["additional_place"])
        second = review.detail(**(scope | {"ordinal": 1}), card=True)
        row, = second["related_places"]
        self.assertIsNone(row["offer"])
        self.assertEqual(row["options"], [])
        queue = review_queue.page(cards=True, **{k:v for k,v in scope.items() if k != "ordinal"})
        self.assertGreater(queue["rows"][1]["problem_count"], 0)

    def test_person_without_source_row_can_add_edit_and_remove(self):
        first = self.place()
        second = self.place("Tromsø", "Troms")
        _, scope = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": "Syntetisk person"}]})
        self.save(scope, 0, self.choice(first))
        self.save(scope, 1, self.choice(second))
        self.save(scope, 2, self.choice(None))
        self.save(scope, 3, self.choice(second))
        self.save(scope, 4, {"type": "APPROVE"})
        self.finish(scope)
        row = PersonPlace.objects.get()
        self.assertEqual((row.place_id, row.is_public, row.is_primary), (second["id"], False, False))

    def test_one_click_never_claims_an_unrelated_ordinal_or_stale_revision(self):
        local = self.place(kind="LOCALITY")
        municipal = self.place()
        _, scope = self.ready({
            "PERSONER": [{"person_source_id": key, "full_name": "Testperson " + key} for key in ("a", "b")],
            "STEDER": [{"place_assignment_source_id": "s", "entity_type": "person", "entity_source_id": "a",
                        "original_place_value": "Alta", "country_code": "NO"}],
        })
        row, = review.detail(**scope)["related_places"]
        self.assertCountEqual([p["kind"] for p in row["options"]], ["LOCALITY", "MUNICIPALITY"])
        choose = self.choice(local, row["ordinal"], 0)
        for owner, command in (
                (1, choose), (0, choose | {"is_public": True}), (0, self.choice(local)),
                (0, choose | {"place_revision": 1000}), (0, choose | {"expected_place_revision": 2})):
            with self.assertRaises(jobs.DraftError):
                self.save(scope | {"ordinal": owner}, 0, command)
        self.assertFalse(ImportReviewRevision.objects.exists())
        self.save(scope, 0, choose)
        for stale, command in ((0, self.choice(municipal, 2, 1)), (1, choose)):
            with self.assertRaisesRegex(jobs.DraftError, "STALE_REVISION"):
                self.save(scope, stale, command)
        self.assertEqual(ImportReviewRevision.objects.count(), 2)
        self.save(scope, 1, self.choice(municipal, 2, 1))
        self.save(scope, 2, {"type": "APPROVE"})
        self.save(scope | {"ordinal": 1}, 0, {"type": "APPROVE"})
        queue = review_queue.page(anchor=1, **{k: v for k, v in scope.items() if k != "ordinal"})
        self.assertIsNone(queue["next"])
        self.assertEqual(queue["approved"], 3)
        self.finish(scope)
        self.assertEqual(PersonPlace.objects.get().place_id, municipal["id"])

    def test_duplicate_source_choices_blocked_but_explicit_omission_finishes(self):
        place = self.place()
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": "Testscene"}],
            "STEDER": [{"place_assignment_source_id": key, "entity_type": "actor", "entity_source_id": "a",
                        "original_place_value": name, "country_code": "NO"}
                       for key, name in (("a", "Alta"), ("b", "Alternativt stedsnavn"))],
        })
        self.save(scope, 0, self.choice(place, 1, 0))
        with self.assertRaises(review.ReviewBlocked) as caught:
            self.save(scope, 1, self.choice(place, 2, 0))
        self.assertEqual(caught.exception.problems[0]["code"], "PLACE_DUPLICATE")
        self.save(scope, 1, self.choice(None, 2, 0))
        self.save(scope, 2, {"type": "APPROVE"})
        self.finish(scope)
        self.assertEqual(OrganizationPlace.objects.get().place_id, place["id"])

    def test_owner_change_invalidates_confirmed_place_until_explicit_new_selection(self):
        place = self.place()
        scope = self.actor(self.actors[0].name)
        match = review.detail(**scope)["matches"][0]
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 0, self.choice(place, 1, 0))
        self.save(scope, 0, {"type": "IDENTITY", "mode": "EXISTING",
                             "target_id": match["id"], "target_stamp": match["stamp"]})
        self.save(scope, 1, self.choice(place, 1, 0))
        result = self.save(scope, 2, {"type": "IDENTITY", "mode": "CREATE", "target_id": None, "target_stamp": None})
        self.assertEqual(result["related_places"][0]["problem"], "PLACE_IDENTITY_CHANGED")
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 3, {"type": "APPROVE"})
        self.save(scope, 3, self.choice(place, 1, 1))
        self.save(scope, 4, {"type": "APPROVE"})
        self.finish(scope)
        self.assertNotEqual(OrganizationPlace.objects.get().organization_id, match["id"])

    def test_public_choice_must_be_separate_and_bound_to_confirmed_place(self):
        place, other = self.place(), self.place("Bodø", "Nordland")
        scope = self.actor()
        with self.assertRaises(jobs.DraftError):
            self.save(scope, 0, self.choice(place, 1, 0) | {"is_public": True})
        self.save(scope, 0, self.choice(place, 1, 0))
        with self.assertRaises(jobs.DraftError):
            self.save(scope, 1, self.choice(other, 1, 1) | {"is_public": True})
        changed = self.save(scope, 1, self.choice(place, 1, 1) | {"is_public": True})
        self.assertTrue(changed["related_places"][0]["is_public"])
        self.save(scope, 2, self.choice(other, 1, 2))
        self.save(scope, 3, {"type": "APPROVE"})
        self.finish(scope)
        self.assertFalse(OrganizationPlace.objects.get().is_public)

    def bulk(self, rows, place):
        state = self.create(rows)
        scope = dict(self.ctx, job_id=state["id"])
        chosen = jobs.update(**scope, expected_revision=state["revision"], operation_id=uuid4(), action={
            "kind": "RULE", "field": "missing_place", "mode": "REPLACE",
            "value": {"place_id": place["id"], "place_revision": place["revision"]},
        })
        self.assertEqual(state["payload"]["candidates"], chosen["payload"]["candidates"])
        analysis.start(**scope, expected_revision=chosen["revision"], operation_id=uuid4())
        while analysis.run_one():
            pass
        return chosen, dict(scope, revision=chosen["revision"], ordinal=0)

    def test_bulk_proposal_only_for_missing_places_and_each_owner_can_opt_out(self):
        tromso, alta = self.place("Tromsø", "Troms"), self.place()
        chosen, scope = self.bulk({
            "PERSONER": [{"person_source_id": str(i), "full_name": f"Syntetisk deltaker {i}"} for i in range(11)],
            "STEDER": [{"place_assignment_source_id": "a", "entity_type": "person", "entity_source_id": "0",
                        "original_place_value": "Alta", "country_code": "NO"}],
        }, tromso)
        self.assertEqual(chosen["summary"]["missing_place_scope"],
                         dict(total=11, sourced=1, excluded=0, already_set=0, missing=10))
        self.assertEqual(len(chosen["payload"]["candidates"]), 12)
        self.assertIsNone(review.detail(**scope)["additional_place"])
        self.save(scope, 0, self.choice(alta, 11, 0))
        self.save(scope, 1, {"type": "APPROVE"})
        for i in range(1, 11):
            owner = scope | {"ordinal": i}
            self.assertEqual(review.detail(**owner)["additional_place"]["origin"], "RULE")
            if i == 1:
                self.save(owner, 0, self.choice(None))
            self.save(owner, int(i == 1), {"type": "APPROVE"})
        self.finish(scope, 10)
        self.assertEqual(PersonPlace.objects.filter(place_id=tromso["id"], is_public=False, is_primary=False).count(), 9)
        self.assertEqual(PersonPlace.objects.get(place_id=alta["id"]).person.full_name, "Syntetisk deltaker 0")

    def test_bulk_does_not_assign_a_place_to_an_existing_profile(self):
        actor = self.actors[0]
        _, scope = self.bulk({"AKTØRER": [{"actor_source_id": "a", "name": actor.name}]}, self.place())
        detail = review.detail(**scope)
        self.assertIsNone(detail["additional_place"])
        match, = detail["matches"]
        selected = self.save(scope, 0, {"type": "IDENTITY", "mode": "EXISTING",
                                       "target_id": match["id"], "target_stamp": match["stamp"]})
        self.assertIsNone(selected["additional_place"])
        self.save(scope, 1, {"type": "APPROVE"})
        self.finish(scope, 0)
        self.assertFalse(OrganizationPlace.objects.exists())

    def test_changed_register_stops_approved_parent_and_child_until_reconfirmed(self):
        place = self.place()
        scope = self.actor()
        job = {k: v for k, v in scope.items() if k != "ordinal"}
        self.save(scope, 0, self.choice(place, 1, 0))
        self.save(scope, 1, {"type": "APPROVE"})
        plan = completion.plan(**job)
        self.assertIsNotNone(plan["version"])
        GlobalPlaceGrant.objects.create(user=self.user, granted_by=self.user, approval_reference="SYNTHETIC ONLY")
        updated = places.govern(**self.ctx, sharing_domain_id=self.domain.pk, place_id=place["id"],
                               expected_revision=place["revision_token"], operation_id=str(uuid4()), action="RENAME",
                               confirmed_global=True, name="Oppdatert sted")["place"]
        self.assertEqual([row["status"] for row in review_queue.page(**job)["rows"]], ["STALE", "STALE"])
        self.assertEqual(review.detail(**scope)["related_places"][0]["problem"], "PLACE_CHANGED")
        with self.assertRaisesRegex(jobs.DraftError, "STALE_REVISION"):
            completion.finish(**job, operation_id=uuid4(), version=plan["version"], public_confirmation=None)
        self.assertFalse(OrganizationPlace.objects.exists())
        self.save(scope, 2, self.choice(updated, 1, 1))
        self.save(scope, 3, {"type": "APPROVE"})
        self.finish(scope)
        self.assertEqual(OrganizationPlace.objects.get().place.name, "Oppdatert sted")

    def test_skipping_profile_does_not_leave_a_stuck_or_orphaned_place(self):
        place = self.place()
        scope = self.actor()
        self.save(scope, 0, self.choice(place, 1, 0))
        self.save(scope, 1, {"type": "SKIP", "reason": "Syntetisk eksempel"})
        receipt = self.finish(scope, 0)
        self.assertEqual(receipt["counts"]["skipped"], 2)
        self.assertFalse(OrganizationPlace.objects.exists())

    def test_register_choice_never_replaces_matching_existing_primary_or_rewrites_legacy_value(self):
        place = self.place()
        ctx = dict(self.ctx, sharing_domain_id=self.domain.pk, entity_type="person", entity_id=self.person.pk,
                   assignment_id=self.assignment.pk)
        row = dict(key=str(uuid4()), id=None, place_id=place["id"], role="BASE", is_primary=True, is_public=False,
                   active=True, raw_text="Eksisterende råtekst", action="SET")
        place_relations.write(**ctx, revision=place_relations.read(**ctx)["revision"], operation_id=str(uuid4()),
                              rows=[row], confirmed_public=False)
        before = PersonPlace.objects.values().get()
        _, scope = self.ready({"PERSONER": [{"person_source_id": "p", "full_name": self.person.full_name}]})
        match, = review.detail(**scope)["matches"]
        self.save(scope, 0, {"type":"IDENTITY", "mode":"EXISTING", "target_id":match["id"], "target_stamp":match["stamp"]})
        result = self.save(scope, 1, self.choice(place))
        self.assertTrue(result["additional_place"]["existing"])
        self.save(scope, 2, {"type":"APPROVE"})
        self.finish(scope)
        self.assertEqual(PersonPlace.objects.values().get(), before)

    def test_standalone_row_select_resets_source_flags_and_blocks_two_explicit_primaries(self):
        first, second = self.place(), self.place("Bodø", "Nordland")
        _, scope = self.ready({
            "AKTØRER": [{"actor_source_id": "a", "name": "Testscene"}],
            "STEDER": [{"place_assignment_source_id": str(i), "entity_type": "actor", "entity_source_id": "a",
                        "original_place_value": place["name"], "country_code": "NO", "is_primary":"true", "is_public":"true"}
                       for i, place in enumerate((first, second))],
        })
        self.save(scope, 0, {"type":"IDENTITY", "mode":"CREATE", "target_id":None, "target_stamp":None})
        for i, place in enumerate((first, second), 1):
            child = scope | {"ordinal": i}
            result = self.save(child, 0, {"type":"PLACE", "mode":"SELECT", "place_id":place["id"],
                                          "place_revision":place["revision"]})
            self.assertEqual(result["review"]["decisions"]["fields"], {k: {"mode":"KEEP"} for k in ("is_public", "is_primary")})
            self.save(child, 1, {"type":"FIELD", "field":"is_primary", "mode":"VALUE", "value":True})
        with self.assertRaises(review.ReviewBlocked) as caught:
            self.save(scope, 1, {"type": "APPROVE"})
        self.assertIn("PLACE_PRIMARY_CONFLICT", {p["code"] for p in caught.exception.problems})
        self.save(scope, 1, self.choice(second, 2, 2))
        self.save(scope | {"ordinal": 1}, 2, {"type": "APPROVE"})
        self.save(scope, 2, {"type": "APPROVE"})
        self.finish(scope, 2)
        self.assertEqual(OrganizationPlace.objects.get(is_primary=True).place_id, first["id"])
        self.assertFalse(OrganizationPlace.objects.filter(is_public=True).exists())
