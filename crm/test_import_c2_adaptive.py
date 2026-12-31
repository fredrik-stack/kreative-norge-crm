"""Synthetic adaptive runs. Neither the search provider nor a public page is contacted."""
import json
import os
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from crm.services import editor_brreg
from crm.services.import_v2 import official_site, research_adaptive as adaptive, research_web
from crm.test_import_c2_discovery import CASE, FB, IG, ITEM, NAME, ROOT, lead, results
from crm.test_import_research_sources import FLAGS, page

HOME = {"website":lead(ROOT)}
HTML = f'<title>{NAME}</title>'
GOOD = HOME | {"category":lead("musikk"), "subcategory":lead("Konsertarrangører"),
               "description":lead(f"{NAME} viser kunsten i to saler.")}
SOCIAL = f'<footer><a href="{IG}">Instagram</a><a href="{FB}">Facebook</a></footer>'
COVERED = HTML + SOCIAL + f"<p>{NAME} viser kunsten i to store saler.</p><p>Vi arrangerer konserter gjennom året.</p>"


@override_settings(**FLAGS)
class AdaptiveTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=""))
        self.register = self.enterContext(patch.object(editor_brreg, "_read"))
        self.web = self.enterContext(patch.object(official_site, "_fetch_page"))
        self.register.side_effect = [results(), results(units=True)]
        self.web.side_effect = [page(ROOT, HTML)]
        self.steps = []

    def run_case(self, *replies, count=3, control=False, authorize=lambda: True):
        def observe(index, focus, status, actor, evidence, leads, site, registry):
            self.steps.append((index, focus, status, actor, evidence, leads, site, registry))

        self.ask = Mock(side_effect=[("LEADS", reply) if isinstance(reply, dict) else (reply, {}) for reply in replies])
        return adaptive.investigate(dict(CASE, rounds=count), authorize, set(), [], self.ask,
                                    observe=observe, control=control)

    def test_no_model_followup_for_ambiguous_name_or_unresolved_registration(self):
        actor = self.run_case("AMBIGUOUS", control=True)
        self.assertEqual(self.ask.call_count, 1)
        self.assertFalse(actor["fields"])
        self.assertEqual(set(actor["abstentions"].values()), {"AMBIGUOUS"})
        self.register.assert_not_called()
        self.web.assert_not_called()

    def test_conflicting_owners_have_no_automatic_choice(self):
        self.register.side_effect = [results(ITEM, dict(ITEM,organisasjonsnummer="999999964")), results(units=True)]
        actor = self.run_case(HOME)
        self.assertEqual(self.ask.call_count, 1)
        self.assertFalse(actor["fields"])
        self.assertEqual(len(actor["discovery"]["units"]), 2)
        self.assertEqual(self.steps[0][4]["website"], "CONFLICT")
        self.web.assert_not_called()

    def test_distinct_meaningful_rounds_stop_at_cap_without_resending_data(self):
        actor = self.run_case({"brand":lead(NAME), "legal":lead("En annen stiftelse")},
                              HOME, {"instagram_url":lead(IG)})
        self.assertEqual(self.ask.call_count, 3)
        self.assertEqual([step[0] for step in self.steps], [0,1,2])
        self.assertIsNone(self.steps[0][1])
        self.assertEqual([step[1].strategy for step in self.steps[1:]], ["identity", "channels"])
        self.assertEqual(self.register.call_count, 2)
        self.assertEqual(self.web.call_count, 1)
        self.assertEqual(self.steps[2][4]["instagram_url"], "REJECTED_LOCALLY")
        self.assertNotIn("instagram_url", actor["fields"])
        for _, focus, *_ in self.steps[1:]:
            request = research_web.request(NAME, "", model=research_web.ASTRA, tools=8, focus=focus)
            self.assertEqual(json.loads(json.loads(request)["input"]), {"name": NAME})
            for forbidden in (ROOT, IG, "En annen stiftelse"):
                self.assertNotIn(forbidden, request.decode())

    def test_first_baseline_is_a_hard_single_call_limit(self):
        self.run_case(HOME, count=1, control=True)
        self.assertEqual(self.ask.call_count, 1)

    def test_satisfactory_primary_coverage_stops_without_extra_search(self):
        self.web.side_effect = [page(ROOT, COVERED)]
        self.run_case(GOOD)
        self.assertEqual(self.ask.call_count, 1)
        self.assertTrue(all(self.steps[0][4][field] == "VERIFIED"
                            for field in (*adaptive.PRIMARY, *adaptive.ACTIVITY)))

    def test_taxonomy_without_a_child_does_not_trigger_an_impossible_search(self):
        self.web.side_effect = [page(ROOT, COVERED)]
        self.run_case(dict(HOME, category=lead("litteratur"), description=GOOD["description"]))
        self.assertEqual(self.ask.call_count, 1)

    def test_control_only_explores_unresolved_secondary_channels_once(self):
        self.web.side_effect = [page(ROOT, COVERED)]
        self.run_case(GOOD, {"linkedin_url":lead("https://linkedin.com/company/fjordenskulturhus")}, control=True)
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(self.steps[1][1].strategy, "control")
        self.assertTrue(set(self.steps[1][1].missing).isdisjoint(adaptive.PRIMARY))

    def test_empty_followup_preserves_every_observed_field_and_does_not_retry(self):
        actor = self.run_case(HOME, "NONE")
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(len(self.steps), 2)
        self.assertEqual(self.steps[1][2], "NONE")
        self.assertEqual(self.steps[1][3:], self.steps[0][3:])
        self.assertEqual(actor["fields"]["website"]["value"], ROOT)

    def test_supported_profile_without_website_is_distinct_from_missing_or_local_failure(self):
        self.register.side_effect = [results(dict(ITEM, hjemmeside=FB)), results(units=True)]
        actor = self.run_case("NONE", "NONE")
        self.assertEqual(self.steps[0][4]["website"], "NOT_FOUND")
        self.assertEqual(self.steps[1][4]["website"], "LIKELY_ABSENT")
        self.assertEqual(self.steps[1][4]["facebook_url"], "VERIFIED")
        self.assertEqual(actor["fields"]["facebook_url"]["value"], FB)

    def test_truncated_search_is_not_evidence_of_an_absent_website(self):
        self.register.side_effect = [results(dict(ITEM, hjemmeside=FB)), results(units=True)]
        actor = self.run_case("NONE", "TRUNCATED")
        self.assertEqual(self.steps[1][2], "TRUNCATED")
        self.assertEqual(self.steps[1][4]["website"], "NOT_FOUND")
        self.assertEqual(actor["fields"]["facebook_url"]["value"], FB)

    def test_wrong_website_identity_is_a_conflict_not_a_timeout(self):
        self.web.side_effect = [page(ROOT, "<title>Et annet kulturhus</title>")]
        actor = self.run_case(HOME)
        self.assertEqual(self.ask.call_count, 1)
        self.assertFalse(actor["fields"])
        self.assertEqual(self.steps[0][4]["website"], "CONFLICT")

    def test_language_equivalent_homepage_is_not_a_conflict(self):
        actor = self.run_case(HOME, {"website":lead(ROOT + "no")})
        self.assertEqual(actor["fields"]["website"]["value"], ROOT)
        self.assertEqual(self.web.call_count, 1)

    def test_technical_failure_is_not_a_new_search_opportunity(self):
        self.web.side_effect = [TimeoutError()]
        self.run_case(HOME, control=True)
        self.assertEqual(self.ask.call_count, 1)
        self.assertEqual(self.steps[0][4]["website"], "TECHNICAL_FAILURE")

    def test_empty_local_transport_is_not_fixed_by_new_model_calls(self):
        self.register.side_effect = [TimeoutError(), results(units=True)]
        actor = self.run_case(HOME)
        self.assertEqual(self.ask.call_count, 1)
        self.assertEqual(self.steps[0][4]["legal"], "TECHNICAL_FAILURE")
        self.assertIn("website", actor["fields"])

    def test_ambiguous_followup_withdraws_all_identity_dependent_fields(self):
        result = self.run_case(HOME, "AMBIGUOUS")
        self.assertTrue(self.steps[0][3]["fields"])
        self.assertFalse(result["fields"])
        self.assertEqual(self.steps[1][4]["website"], "CONFLICT")

    def test_unrelated_late_domain_cannot_replace_the_confirmed_homepage(self):
        confirmed = "https://fjordenskulturhus.no/"
        actor = self.run_case(HOME, {"website":lead(confirmed,confirmed)})
        self.assertNotIn("website", actor["fields"])
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(self.steps[-1][4]["website"], "CONFLICT")
        self.assertEqual(self.web.call_count, 1)

    def test_unchanged_evidence_ends_the_pilot(self):
        self.run_case(HOME, HOME)
        self.assertEqual(self.ask.call_count, 2)

    def test_no_further_requests_after_exhausting_the_local_page_limit(self):
        self.web.side_effect = [
            page(ROOT, HTML + '<a href="/kontakt">Kontakt</a><a href="/om">Om</a><a href="/musikk">Musikk</a>'),
            *[page(ROOT+path, HTML) for path in ("kontakt","om","musikk")]]
        self.run_case(HOME)
        self.assertEqual(self.web.call_count, 4)
        self.assertEqual(self.ask.call_count, 1)

    def test_all_costly_operations_are_bounded_and_revocable(self):
        for count in (-1, 0, True, 4):
            with self.assertRaises(PermissionError):
                self.run_case(HOME, count=count)
            self.ask.assert_not_called()
        with self.assertRaises(PermissionError):
            self.run_case(HOME, authorize=lambda:False)
        self.ask.assert_not_called()
        with self.assertRaises(PermissionError):
            self.run_case(HOME, authorize=lambda:self.ask.call_count == 0)
        self.assertEqual(self.ask.call_count, 1)
        self.register.assert_not_called()
        self.web.assert_not_called()

    def test_only_predefined_focus_can_be_transmitted(self):
        for strategy, fields in (("outside", ("brand",)), ("website", ("website","website")),
                                 ("channels", (FB,)), ("identity", ("address",)), ("control", ())):
            with self.assertRaises(ValueError):
                adaptive.Focus(strategy, fields).instruction()


class MunicipalFocusTest(SimpleTestCase):
    def test_unplaced_branch_uses_public_municipal_site_but_not_a_rejected_location(self):
        gaps = dict.fromkeys(adaptive.MEASURE, "NOT_FOUND")
        registry = {"units":[{"kind":"underenhet"}]}
        focus = adaptive.choose("NONE", gaps, {}, registry, set())
        self.assertEqual(focus.strategy, "municipal")
        self.assertIn("place", focus.missing)
        gaps["place"] = "REJECTED_LOCALLY"
        self.assertNotIn("place", adaptive.choose("NONE", gaps, {}, registry, set()).missing)
