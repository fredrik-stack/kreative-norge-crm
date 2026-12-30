"""Synthetic catalog choices from the frozen four-sheet source through card review."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.db import close_old_connections
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from crm import test_import_profile_places as fixture, test_import_v2_start
from crm.models import ImportModelOffer, ImportReviewRevision, OrganizationPlace, PersonPlace, Place, PlaceChange
from crm.services import place_sources
from crm.services.import_v2 import completion, completion_plan, jobs, profile_places, review, review_queue


@override_settings(
    **test_import_v2_start.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
    PLACE_READ_ENABLED=True, PLACE_WRITE_ENABLED=True, STRUCTURED_PLACE_PUBLIC_ENABLED=True,
    IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
)
class CatalogPlaceTests(TransactionTestCase):
    setUp = fixture.ProfilePlaceTests.setUp
    create = fixture.ProfilePlaceTests.create
    ready = fixture.ProfilePlaceTests.ready
    place = fixture.ProfilePlaceTests.place
    save = fixture.ProfilePlaceTests.save

    def prepare(self, *fields, trial=True):
        rows = {"AKTØRER": [dict(actor_source_id="a", name="Syntetisk prøve")]}
        if fields:
            rows["STEDER"] = [dict(place_assignment_source_id=str(i), entity_type="actor",
                                    entity_source_id="a", **values) for i, values in enumerate(fields)]
        _, scope = self.ready(rows)
        if trial:
            detail = review.detail(**scope)
            ImportModelOffer.objects.create(run_id=detail["analysis_id"], ordinal=0, grant="z"*64,
                                            expires_at=timezone.now(), status="EXPIRED")
        self.job = {k:v for k,v in scope.items() if k != "ordinal"}
        return scope

    def command(self, option, row=1):
        return dict(type="PROFILE_PLACE", mode="CATALOG", place_ordinal=row,
                    expected_place_revision=0 if row else None, source_key=option["key"],
                    source_digest=option["source_digest"])

    def card(self, detail):
        return dict(type="CARD", action="APPROVE", stamp=detail["card"]["stamp"], image_revision=0)

    def test_typed_larvik_in_empty_register_one_click_replay_reopen_and_no_crm_plan(self):
        scope = self.prepare(dict(original_place_value="Larvik", kind="MUNICIPALITY", country_code="NO",
                                  region="Vestfold", is_primary="true", is_public="true"))
        self.assertFalse(Place.objects.exists())
        card = review.detail(**scope, card=True)
        option = card["related_places"][0]["catalog_offer"]
        self.assertEqual((option["key"], option["region"]), ("SSB_KLASS_131|3909|3262", "Vestfold"))
        self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["problem_count"], 0)
        op = uuid4()
        approved = self.save(scope, 0, self.card(card), op)
        self.assertEqual(approved["review"]["status"], "APPROVED")
        self.assertEqual(self.save(scope, 0, self.card(card), op)["committed_revision"], approved["committed_revision"])
        row, = review.detail(**scope, card=True)["related_places"]
        self.assertEqual((row["status"], row["catalog"]), ("APPROVED", option))
        self.assertNotIn("selected", row)
        self.assertIsNone(row["catalog_offer"])
        self.assertEqual(review_queue.page(cards=True, **self.job)["reviewed"], 1)
        child = ImportReviewRevision.objects.get(candidate__ordinal=1)
        self.assertEqual(child.decisions["fields"], {k: {"mode": "KEEP"} for k in ("is_primary", "is_public")})
        self.assertIsNone(completion.plan(**self.job)["version"])
        with patch.object(completion_plan, "model_trial", return_value=False):
            with self.assertRaisesRegex(jobs.DraftError, "PLACE_REQUIRES_CHOICE"):
                completion.plan(**self.job)
        for model in (Place, PlaceChange, OrganizationPlace, PersonPlace):
            self.assertFalse(model.objects.exists())

    def test_untyped_voss_requires_deliberate_choice_stale_tab_and_rights_loss(self):
        scope = self.prepare(dict(original_place_value="Voss", country_code="NO"))
        detail = review.detail(**scope, card=True)
        row, = detail["related_places"]
        option, = row["catalog_options"]
        self.assertEqual((option["kind"], option["region"]), ("MUNICIPALITY", "Vestland"))
        self.assertIsNone(row["catalog_offer"])
        self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["problem_count"], 1)
        with self.assertRaises(review.ReviewBlocked):
            self.save(scope, 0, self.card(detail))
        command = self.command(option)
        with self.assertRaisesRegex(jobs.DraftError, "PLACE_CHANGED"):
            self.save(scope, 0, command | {"source_digest": "stale"})
        with self.assertRaises(jobs.DraftError):
            self.save(scope, 0, command | {"is_public": True})
        with patch.object(profile_places, "permitted", return_value=False):
            with self.assertRaisesRegex(jobs.DraftError, "ACCESS_DENIED"):
                self.save(scope, 0, command)
        self.save(scope, 0, command)
        with self.assertRaisesRegex(jobs.DraftError, "STALE_REVISION"):
            self.save(scope, 0, command)
        with patch.object(profile_places, "permitted", return_value=False):
            with self.assertRaisesRegex(jobs.DraftError, "ACCESS_DENIED"):
                self.save(scope, 1, {"type": "APPROVE"})
        self.save(scope, 1, {"type": "APPROVE"})
        with patch.object(place_sources, "draft_source", return_value=None):
            stale = review.detail(**scope, card=True)
            self.assertEqual(stale["review"]["status"], "STALE")
            self.assertEqual(stale["related_places"][0]["problem"], "PLACE_CHANGED")
        self.place("Voss", "Vestland")
        self.assertEqual(review.detail(**scope, card=True)["related_places"][0]["problem"], "PLACE_CHANGED")
        self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["status"], "STALE")

    def test_alias_oslo_two_levels_no_city_no_foreign_guess_and_optional_skip(self):
        scope = self.prepare(dict(original_place_value="Oslove", country_code="NO"),
                             dict(original_place_value="Larvik", country_code="NO", kind="CITY"),
                             dict(original_place_value="Larvik", country_code="SE"),
                             dict(locality="Larvik", country_code="NO"))
        rows = review.detail(**scope, card=True)["related_places"]
        self.assertEqual({p["kind"] for p in rows[0]["catalog_options"]}, {"REGION", "MUNICIPALITY"})
        self.assertTrue(all(not row["catalog_offer"] for row in rows))
        self.assertTrue(all(not row["catalog_options"] for row in rows[1:]))
        self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["problem_count"], 4)
        with self.assertRaises(jobs.DraftError):
            self.save(scope, 0, self.command(rows[0]["catalog_options"][0], 2))
        self.save(scope, 0, {"type": "UNRESOLVED"})
        for row in rows:
            self.save(scope, row["ordinal"], self._omit(row))
        self.save(scope, 5, {"type": "APPROVE"})
        after = review.detail(**scope, card=True)["related_places"]
        self.assertTrue(all(row["status"] == "SKIPPED" for row in after))
        self.assertEqual([r["label"] for r in rows], [r["label"] for r in after])

    def _omit(self, row):
        return dict(type="PROFILE_PLACE", mode="OMIT", place_id=None, place_revision=None,
                    place_ordinal=row["ordinal"], expected_place_revision=row["revision"])

    def test_active_register_first_and_no_double_group_offer_for_aliases(self):
        active = self.place("Larvik", "Vestfold")
        scope = self.prepare(dict(original_place_value="Larvik", country_code="NO", kind="MUNICIPALITY"))
        row, = review.detail(**scope, card=True)["related_places"]
        self.assertEqual(row["offer"]["id"], active["id"])
        self.assertEqual(row["catalog_options"], [])
        self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["problem_count"], 0)
        scope = self.prepare(*[dict(original_place_value=name, kind="MUNICIPALITY", country_code="NO")
                               for name in ("Oslo", "Oslove")])
        rows = review.detail(**scope, card=True)["related_places"]
        self.assertTrue(all(not row["catalog_offer"] for row in rows))
        self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["problem_count"], 2)

    def test_concurrent_approvals_of_two_different_levels_store_one_revision(self):
        scope = self.prepare(dict(original_place_value="Oslo", country_code="NO"))
        first, second = review.detail(**scope, card=True)["related_places"][0]["catalog_options"]
        gate = Barrier(2)

        def invoke(option):
            try:
                gate.wait(timeout=5)
                return self.save(scope, 0, self.command(option))["committed_revision"]
            except review.ReviewError as exc:
                return str(exc)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(invoke, (first, second)))
        self.assertCountEqual(results, [1, "STALE_REVISION"])
        chosen = review.detail(**scope, card=True)["related_places"][0]["catalog"]
        self.assertEqual(chosen, (first, second)[results.index(1)])
        self.assertEqual(ImportReviewRevision.objects.count(), 2)
        self.assertFalse(Place.objects.exists())

    def test_duplicate_catalog_reference_rejected(self):
        scope = self.prepare(*[dict(original_place_value=name, country_code="NO") for name in ("Oslo", "Oslove")])
        first = review.detail(**scope, card=True)["related_places"][0]["catalog_options"][0]
        self.save(scope, 0, self.command(first))
        with self.assertRaises(review.ReviewBlocked) as caught:
            self.save(scope, 1, self.command(first, 2))
        self.assertEqual(caught.exception.problems[0]["code"], "PLACE_DUPLICATE")
        self.assertFalse(Place.objects.exists())

    def test_catalog_disabled_for_ordinary_job_and_explicit_when_added_without_source(self):
        option, = [r["draft_source"] for r in place_sources.search_sources("Larvik") if r["current"]]
        scope = self.prepare(dict(original_place_value="Larvik", kind="MUNICIPALITY", country_code="NO"), trial=False)
        self.assertEqual(review.detail(**scope, card=True)["related_places"][0]["catalog_options"], [])
        with self.assertRaisesRegex(jobs.DraftError, "ACCESS_DENIED"):
            self.save(scope, 0, self.command(option))
        scope = self.prepare()
        self.assertIsNone(review.detail(**scope, card=True)["additional_place"])
        self.save(scope, 0, self.command(option, None))
        self.assertEqual(review.detail(**scope, card=True)["additional_place"]["catalog"], option)
        self.save(scope, 1, {"type":"APPROVE"})
        self.assertFalse(Place.objects.exists())

    def test_confirm_researched_municipality_once_and_reopen_after_sources_expire(self):
        scope = self.prepare()
        location = dict(name="Voss", kind="MUNICIPALITY", country_code="NO", source_url="https://example.org/kilde")
        proposal = dict(place=location, stamp="verified")
        with patch("crm.services.import_v2.research_package.offer", return_value=proposal):
            detail = review.detail(**scope, card=True)
            option = detail["card"]["research"]["place"]["option"]
            self.assertNotIn("option", location)
            self.assertEqual(option["name"], "Voss")
            self.assertIsNone(profile_places.research_option(detail, dict(location, kind="CITY")))
            choice = dict(type="PROFILE_PLACE", mode="RESEARCH", research_stamp="verified",
                          place_ordinal=None, expected_place_revision=None,
                          option_key=option["key"], option_version=option["source_digest"])
            for override in (dict(research_stamp="stale"), dict(option_key="another"), dict(option_version="stale")):
                with self.assertRaisesRegex(jobs.DraftError, "PLACE_CHANGED"):
                    self.save(scope, 0, choice | override)
            self.save(scope, 0, choice)
            self.assertIsNone(review.detail(**scope, card=True)["card"]["research"]["place"]["option"])
        self.save(scope, 1, self.card(review.detail(**scope, card=True)))
        after = review.detail(**scope, card=True)
        self.assertEqual(after["review"]["status"], "APPROVED")
        self.assertEqual(after["additional_place"]["evidence_url"], location["source_url"])
        self.assertEqual(after["additional_place"]["catalog"], option)
        self.assertFalse(Place.objects.exists())

    def test_active_place_wins_research_and_removal_is_not_undone(self):
        active = self.place("Voss", "Vestland")
        scope = self.prepare()
        location = dict(name="Voss", kind="MUNICIPALITY", country_code="NO", source_url="https://example.org/kilde")
        choice = dict(type="PROFILE_PLACE", mode="RESEARCH", research_stamp="verified",
                      place_ordinal=None, expected_place_revision=None,
                      option_key=active["id"], option_version=active["revision"])
        with self.assertRaisesRegex(jobs.DraftError, "PLACE_CHANGED"):
            self.save(scope, 0, choice)
        with patch("crm.services.import_v2.research_package.offer", return_value=dict(place=location, stamp="verified")):
            self.save(scope, 0, choice)
            selected = review.detail(**scope, card=True)["additional_place"]
            self.assertEqual(selected["selected"]["id"], active["id"])
            self.assertFalse(selected["is_public"])
            self.save(scope, 1, dict(type="PROFILE_PLACE", mode="OMIT", place_ordinal=None,
                                     expected_place_revision=None, place_id=None, place_revision=None))
            self.assertIsNone(review.detail(**scope, card=True)["card"]["research"]["place"]["option"])
        self.assertFalse(OrganizationPlace.objects.exists())

    def test_defer_free_text_with_and_without_source_requires_later_resolution(self):
        for sourced in (True, False):
            scope = self.prepare(*([dict(original_place_value="Ukjent")] if sourced else []))
            cmd = dict(type="PROFILE_PLACE", mode="DEFER", place_ordinal=1 if sourced else None,
                       expected_place_revision=0 if sourced else None, text="Prøvevik")
            for bad in (" ", "\nTest", "X"*101, None):
                with self.assertRaises(jobs.DraftError):
                    self.save(scope, 0, cmd | {"text": bad})
            self.save(scope, 0, cmd)
            detail = review.detail(**scope, card=True)
            item = detail["related_places"][0] if sourced else detail["additional_place"]
            self.assertEqual(item["unresolved"], "Prøvevik")
            self.assertNotIn("selected", item)
            self.assertEqual(review_queue.page(cards=True, **self.job)["rows"][0]["problem_count"], 1)
            with self.assertRaises(review.ReviewBlocked):
                self.save(scope, 1, self.card(detail))
            option = place_sources.exact_records("Voss")[0]
            resolved = self.command(place_sources.draft_source(place_sources.record_key(option)), 1 if sourced else None)
            if sourced:
                resolved["expected_place_revision"] = 1
            self.save(scope, 1, resolved)
            self.save(scope, 2, self.card(review.detail(**scope, card=True)))
            self.assertEqual(review.detail(**scope, card=True)["review"]["status"], "APPROVED")
            self.assertFalse(Place.objects.exists())
        with self.assertRaisesRegex(jobs.DraftError, "ACCESS_DENIED"):
            self.save(self.prepare(trial=False), 0, cmd)

    @override_settings(PLACE_PROVIDER_LOOKUP_ENABLED=False)
    def test_scoped_ssr_search_never_opens_general_lookup_and_receipt_outlives_token(self):
        from io import BytesIO
        import json
        from rest_framework.test import APIClient
        from crm.services.import_v2 import research_automation
        scope = self.prepare()
        api = APIClient()
        api.force_authenticate(self.user)
        route = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{scope['job_id']}/review/0/place-lookup/"
        payload = dict(query="Prøvevik", revision=scope["revision"], expected_revision=0, public_place=True)

        class Reply(BytesIO):
            def geturl(self):
                return "https://ws.geonorge.no/stedsnavn/v1/sted"

        body = {"navn": [dict(stedsnummer=321, stedstatus="aktiv", navneobjekttype="Bydel",
            stedsnavn=[{"skrivemåte": "Prøvevika", "skrivemåtestatus": "godkjent og prioritert"}],
            kommuner=[dict(kommunenummer="5001", kommunenavn="Testby")], fylker=[dict(fylkesnavn="Prøvefylke")],
            representasjonspunkt={"nord": 123}, contact="never")]}
        with patch("crm.services.place_sources.build_opener") as opener:
            self.assertEqual(api.post(route, payload, format="json").status_code, 403)
            opener.assert_not_called()
            with patch.object(research_automation, "discovery_allowed", return_value=True):
                for overrides in (dict(query="Gate 7"), dict(query="a@a.no"), dict(public_place=False)):
                    self.assertEqual(api.post(route, payload | overrides, format="json").status_code, 400)
                opener.assert_not_called()
                opener.return_value.open.return_value = Reply(json.dumps(body).encode())
                response = api.post(route, payload, format="json")
                self.assertEqual(response.status_code, 200)
                result, = response.json()["sources"]
                self.assertNotIn("contact", result)
                self.assertNotIn("representasjonspunkt", result)
                self.assertEqual(result["place_type"], "Bydel")
                self.assertIn("fuzzy=true", opener.return_value.open.call_args.args[0].full_url)
                token = result["confirmation_token"]
                command = dict(type="PROFILE_PLACE", mode="SSR", place_ordinal=None,
                               expected_place_revision=None, confirmation_token=token)
                with self.assertRaisesRegex(jobs.DraftError, "PLACE_CHANGED"):
                    self.save(scope, 0, command | dict(confirmation_token=token+"invalid"))
                with self.assertRaisesRegex(place_sources.SourceError, "PROVIDER_LOOKUP_DISABLED"):
                    place_sources.confirmed_source(confirmation_token=token)
                self.save(scope, 0, command)
                with self.assertRaisesRegex(jobs.DraftError, "PLACE_CHANGED"):
                    self.save(scope, 1, command)
            self.save(scope, 1, self.card(review.detail(**scope, card=True)))
            after = review.detail(**scope, card=True)
            self.assertEqual(after["review"]["status"], "APPROVED")
            self.assertEqual(after["additional_place"]["catalog"]["name"], "Prøvevika")
            self.assertNotIn(token, json.dumps(after, default=str))
            self.assertEqual(opener.call_count, 1)
            self.assertFalse(Place.objects.exists())

    def test_scoped_ssr_rechecks_access_after_fetch_and_never_contacts_for_people(self):
        from crm.services.import_v2 import place_lookup, research_automation
        scope = self.prepare()
        params = dict(query="Prøveby", expected_revision=0, public_place=True)
        with patch.object(research_automation, "discovery_allowed", side_effect=[True, False]), \
                patch.object(place_sources, "_ssr_records", return_value=[]) as fetch:
            with self.assertRaisesRegex(jobs.DraftError, "ACCESS_DENIED"):
                place_lookup.search(**scope, **params)
            fetch.assert_called_once_with("Prøveby", variants=True)
        _, people = self.ready({"PERSONER": [dict(person_source_id="p", full_name="Syntetisk Navn")]})
        with patch.object(research_automation, "discovery_allowed", return_value=True), \
                patch.object(place_sources, "_ssr_records") as fetch:
            with self.assertRaisesRegex(jobs.DraftError, "ACCESS_DENIED"):
                place_lookup.search(**people, **params)
            fetch.assert_not_called()
