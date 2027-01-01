"""C2 black-box source checks. All transports are fake and actors synthetic."""
from copy import deepcopy
import os
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import SimpleTestCase, override_settings

from crm.services import editor_brreg
from crm.services.import_v2 import (official_site, research_automation as worker, research_build,
                                    research_package)
from crm.test_import_research_sources import FLAGS, page

NAME = "Fjordens kulturhus"
ROOT = "https://www.fjordenskulturhus.example/"
IG = "https://instagram.com/fjordenskulturhus"
FB = "https://www.facebook.com/fjordenskulturhus/"
CASE = dict(ordinal=0, name=NAME, discover=True, site="", registry="", place="", directories=[])
ITEM = dict(navn=NAME.upper(), organisasjonsnummer="999999999", organisasjonsform={"kode":"AS"},
            forretningsadresse={"kommune":"FJORD", "landkode":"NO"})
UNIT = dict(navn="KULTURSTIFTELSEN AVD FJORDENS KULTURHUS", organisasjonsnummer="999999948",
            overordnetEnhet="999999956", organisasjonsform={"kode":"BEDR"},
            beliggenhetsadresse={"kommune":"FJORD", "landkode":"NO"})


def lead(value, *urls):
    return dict(provider="MODEL", value=value, urls=list(urls or [ROOT]))


def results(*records, units=False):
    return {"page":{"totalElements":len(records)}, "_embedded":{"underenheter" if units else "enheter":list(records)}}


@override_settings(**FLAGS)
class DiscoveryTests(SimpleTestCase):
    def setUp(self):
        self.register = self.enterContext(patch.object(editor_brreg, "_read"))
        self.register.side_effect = [results(), results(units=True)]
        self.transport = self.enterContext(patch.object(official_site, "_fetch_page"))
        self.transport.side_effect = [page(ROOT, f"<title>{NAME}</title>")]

    def collect(self, leads=None, *, case=CASE, private=frozenset(), authorize=lambda:True, status="LEADS"):
        from crm.services.import_v2 import research_discovery
        data = dict(website=lead(ROOT)) if leads is None else leads
        before = deepcopy({k:v for k,v in case.items() if k != "_evidence"})
        filtered, site, directories, registry = worker.check_sources(case, (status, data), authorize, private=private)
        self.assertEqual({k:v for k,v in case.items() if k != "_evidence"}, before)
        ctx = research_discovery.context(site, registry)
        self.assertEqual(research_discovery.validate_context(ctx, private), ctx)
        actor = research_build.build_actor(ordinal=0, name=case["name"], website="", identity_confirmed=True,
            research=filtered, official=site, registry=registry, directories=directories, private=private, tags=[])
        self.assertLessEqual(self.transport.call_count, 4)
        self.assertLessEqual(self.register.call_count, 2)
        return research_package._actor(actor, {0:case["name"]}, private)["fields"], ctx

    def test_name_only_discovers_site_and_independent_channels_after_secondary_failure(self):
        self.transport.side_effect = [
            page(ROOT, f"""<title>Forside – {NAME}</title><footer>
                <a href="{IG}">Instagram</a><a href="{FB}">Facebook</a>
                <p>post@fjordenskulturhus.example</p><p>Sentralbord 22 22 22 22</p>
                <a href="/kontakt">Kontakt</a></footer>"""),
            TimeoutError(),
        ]
        fields, _ = self.collect()
        self.assertEqual(self.register.call_count, 2)
        self.assertEqual(self.transport.call_count, 2)
        self.assertEqual(fields["website"]["value"], ROOT)
        self.assertEqual(fields["facebook_url"]["value"], FB)
        self.assertEqual(fields["instagram_url"]["value"], IG)
        self.assertEqual(fields["email"]["value"], "post@fjordenskulturhus.example")
        self.assertEqual(fields["phone"]["value"], "+4722222222")

    def test_compound_name_uses_consecutive_search_without_extra_calls(self):
        self.register.side_effect = [results(ITEM), results(units=True)]
        fields, ctx = self.collect(leads={})
        self.assertEqual(fields["org_number"]["value"], ITEM["organisasjonsnummer"])
        self.assertEqual(ctx["place"]["name"], "Fjord")
        self.assertEqual(self.register.call_count, 2)
        for call, collection in zip(self.register.call_args_list, ("enheter", "underenheter")):
            url = urlsplit(call.args[0])
            self.assertTrue(url.path.endswith("/"+collection))
            self.assertEqual(parse_qs(url.query), {"navn":[NAME], "size":["5"],
                                                   "navnMetodeForSoek":["FORTLOEPENDE"]})

    def test_narrowed_but_truncated_results_do_not_prove_identity(self):
        result = results(ITEM, *[dict(ITEM, navn="Annet navn") for _ in range(4)])
        result["page"]["totalElements"] = 6
        self.register.side_effect = [result, results(units=True)]
        fields, ctx = self.collect(leads={})
        self.assertEqual(len(ctx["units"]), 1)
        self.assertIsNone(ctx["place"])
        self.assertNotIn("org_number", fields)
        self.assertEqual(self.register.call_count, 2)

    def test_unit_provides_municipality_never_legal_number(self):
        self.register.side_effect = [results(), results(UNIT, units=True)]
        fields, ctx = self.collect()
        self.assertEqual(ctx["units"][0]["kind"], "underenhet")
        self.assertEqual(ctx["units"][0]["parent_number"], UNIT["overordnetEnhet"])
        # Without proof of the parent form C3 must not ingest a branch address.
        self.assertIsNone(ctx["place"])
        self.assertNotIn("org_number", fields)
        self.assertIn("website", fields)

    def test_register_alone_proves_profile_without_a_domain(self):
        self.register.side_effect = [results(dict(ITEM, hjemmeside=FB)), results(units=True)]
        fields, ctx = self.collect({}, status="NONE")
        self.assertEqual(fields["facebook_url"]["provider"], "BRREG")
        self.assertEqual(fields["org_number"]["value"], ITEM["organisasjonsnummer"])
        self.assertEqual(ctx["place"]["source_url"], fields["org_number"]["url"])
        self.transport.assert_not_called()

    def test_distinct_entities_stop_identity_even_when_one_model_url_available(self):
        self.register.side_effect = [results(ITEM, dict(ITEM, organisasjonsnummer="999999964")), results(units=True)]
        fields, ctx = self.collect()
        self.assertEqual(len(ctx["units"]), 2)
        self.assertFalse(fields)
        self.assertIsNone(ctx["place"])
        self.transport.assert_not_called()

    def test_ambiguous_name_never_triggers_role_or_model_hints(self):
        fields, _ = self.collect(status="AMBIGUOUS")
        self.assertFalse(fields)
        self.register.assert_not_called()
        self.transport.assert_not_called()

    def test_registry_failure_does_not_discard_independent_website(self):
        self.register.side_effect = [TimeoutError(), results(units=True)]
        fields, _ = self.collect()
        self.assertEqual(set(fields), {"website"})

    def test_bad_domain_or_path_never_fetches_even_if_cited(self):
        for url in ("https://unrelated.example/", "https://fjordenskulturhus.example.invalid/",
                    ROOT+"person/about", ROOT+"login", ROOT+"?q=1", "https://localhost/",
                    "https://fjordenskulturhus.example@evil.example/", "https://127.0.0.1/",
                    "https://facebook.com/fjordenskulturhus"):
            with self.subTest(url=url):
                self.register.reset_mock()
                self.register.side_effect = [results(), results(units=True)]
                self.assertEqual(self.collect({"website":lead(url,url)})[0], {})
                self.transport.assert_not_called()

    def test_redirect_or_wrong_ownership_loses_site_and_retains_register(self):
        for url, title in [("https://elsewhere.example/", NAME), (ROOT, "Feilvirksomhet")]:
            self.register.reset_mock()
            self.register.side_effect = [results(ITEM), results(units=True)]
            self.transport.side_effect = [page(url, f'<title>{title}</title><a href="{IG}">Instagram</a>')]
            fields, _ = self.collect()
            self.assertEqual(set(fields), {"org_number"})

    def test_seen_page_is_not_itself_evidence_for_every_claim(self):
        self.transport.side_effect = [page(ROOT, f"""<title>{NAME}</title>
            <main><p>{NAME} arrangerer konserter og teater hele året.</p></main>""")]
        fields, _ = self.collect({"website":lead(ROOT), "description":lead(f"{NAME} ble åpnet i Bergen i 1984.")})
        self.assertNotIn("description", fields)
        self.assertIn("website", fields)

    def test_authorization_is_checked_again_between_collections(self):
        with self.assertRaises(PermissionError):
            self.collect(authorize=lambda: self.register.call_count == 0)
        self.assertEqual(self.register.call_count, 1)
        self.transport.assert_not_called()

    def test_unnamed_or_unapproved_directory_never_supplies_an_automatic_profile(self):
        directory = "https://katalog.example/klubber"
        self.transport.side_effect = [page(directory, f'<article><h2>{NAME}</h2><a href="{IG}">Instagram</a></article>')]
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"):
            fields, _ = self.collect({"instagram_url":lead(IG,directory)})
        self.assertTrue(fields["instagram_url"]["confirm"])
        self.assertEqual(fields["instagram_url"]["provider"], "DIRECTORY")

    def test_directory_path_and_host_limited_even_for_exact_name(self):
        for url in ("https://other.example/klubber", "https://katalog.example/logg-inn",
                    "https://katalog.example/artister/feil", "https://katalog.example/klubber?x"):
            with self.subTest(url=url), patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"):
                self.register.reset_mock()
                self.register.side_effect = [results(), results(units=True)]
                fields, _ = self.collect({"instagram_url":lead(IG,url)})
                self.assertNotIn("instagram_url", fields)
                self.transport.assert_not_called()

    def test_shared_home_branch_and_context(self):
        target = "https://fjordens.kommune.no/kultur/kulturhuset/"
        self.transport.side_effect = [page(target, f"""<h1>{NAME}</h1>
            <main><a href="{IG}">Instagram</a></main>
            <footer><a href="https://facebook.com/fjordens">Eieren</a><p>post@fjordens.kommune.no</p></footer>""")]
        fields, _ = self.collect({"website":lead(target,target)})
        self.assertEqual(fields["website"]["value"], target)
        self.assertEqual(set(fields), {"website","instagram_url"})

    def test_related_secondary_citations_and_failing_contact_do_not_drop_a_supported_sentence(self):
        about = ROOT + "om-oss/om-museet"
        html = f'<title>{NAME}</title><a href="/om-oss/kontakt">Kontakt oss</a>'
        self.transport.side_effect = [
            page(ROOT, html), TimeoutError(), page(about, f"<p>{NAME} viser kunsten i to store saler.</p>")]
        claim = f"{NAME} viser kunsten i to saler."
        fields, _ = self.collect({"website": lead(ROOT), "description": lead(claim, about, ROOT+"om-oss/kontakt")})
        self.assertEqual(self.transport.call_count, 3)
        self.assertEqual(fields["description"]["urls"], [about])
        self.assertEqual(fields["description"]["value"], claim)

    def test_norwegian_navigation_binds_both_pages_to_actor(self):
        about, contact = ROOT+"nb/om-oss", ROOT+"nb/kontakt"
        self.transport.side_effect = [
            page(ROOT, f'<title>{NAME}</title><nav><a href="/nb/kontakt">Kontakt</a>'
                       '<a href="/nb/om-oss">Om oss</a></nav>'),
            page(contact, f'<title>Kontakt – {NAME}</title><p>Sentralbord 22 22 22 22</p>'
                          '<p>post@fjordenskulturhus.example</p>'),
            page(about, f'<title>Om oss | {NAME}</title><p>{NAME} lager lyddesign for film.</p>'),
        ]
        fields, _ = self.collect(dict(website=lead(ROOT), category=lead("film", about),
                                     subcategory=lead("Filmlyd", about)))
        self.assertEqual([c.args[0] for c in self.transport.call_args_list], [ROOT, contact, about])
        self.assertEqual(fields["email"]["value"], "post@fjordenskulturhus.example")
        self.assertEqual(fields["phone"]["value"], "+4722222222")
        self.assertEqual(fields["phone"]["urls"], [contact])
        self.assertEqual(fields["subcategory"]["value"], "Filmlyd")
        self.assertEqual(fields["category"]["urls"], [about])

    def test_named_switchboard_page_does_not_supply_ticket_office(self):
        contact = ROOT+"om-oss/telefon-og-adresser"
        self.transport.side_effect = [
            page(ROOT, f'<h1>{NAME}</h1><a href="{contact}">Telefon og adresser</a>'),
            page(contact, f'<title>Telefon og adresser | {NAME}</title><h1>Telefon og adresser</h1>'
                          '<section><h2>Billettkontor</h2>'
                          '<p>Telefon 23 23 23 23</p></section><p>Sentralbord 22 22 22 22</p>'),
        ]
        fields, _ = self.collect()
        self.assertEqual(fields["phone"]["value"], "+4722222222")
        self.assertEqual(fields["phone"]["urls"], [contact])

    def test_language_paths_require_unambiguous_navigation_from_home(self):
        for links in (
            '<a href="/nb/kontakt">Booking</a>', '<a href="/nb/kontakt">Presse</a>',
            '<a href="/nb/ansatt">Kontakt</a>', '<a href="/nb/om-oss?x=1">Om oss</a>',
            '<a href="/nb/kontakt">Kontakt</a><a href="/nn/kontakt">Kontakt</a>',
            '<a href="https://annen.example/nb/kontakt">Kontakt</a>',
            '<a href="/avdeling/nb/kontakt">Kontakt</a>',
            '<a hidden href="/nb/kontakt">Kontakt</a>',
        ):
            with self.subTest(links=links):
                self.register.side_effect = [results(), results(units=True)]
                self.register.reset_mock()
                self.transport.reset_mock()
                self.transport.side_effect = [page(ROOT, f"<title>{NAME}</title>{links}")]
                fields, _ = self.collect()
                self.assertEqual(self.transport.call_count, 1)
                self.assertEqual(set(fields), {"website"})

    def test_phone_page_heading_alone_never_qualifies_a_number(self):
        contact = ROOT+"telefon-og-adresse"
        self.transport.side_effect = [
            page(ROOT, f'<title>{NAME}</title><a href="{contact}">Kontakt</a>'),
            page(contact, f'<title>{NAME}</title><h1>Telefon og adresse</h1><p>Telefon 22 22 22 22</p>'
                          '<h2>Presse</h2><h3>Telefon og adresse</h3><p>Sentralbord 23 23 23 23</p>'),
        ]
        fields, _ = self.collect()
        self.assertEqual(self.transport.call_count, 2)
        self.assertEqual(set(fields), {"website"})

    def test_existing_routes_take_priority_over_new_contact_even_if_it_conflicts(self):
        about = ROOT+"om-oss"
        contact = ROOT+"no/kontakt"
        self.transport.side_effect = [
            page(ROOT, f'<title>{NAME}</title><a href="{contact}">Kontakt oss</a>'
                       f'<a href="{about}">Om oss</a>'),
            page(about, f"<p>{NAME} lager lyddesign for film.</p>"),
            page(contact, "<title>En annen scene</title><p>Sentralbord 22 22 22 22</p>"),
        ]
        fields, _ = self.collect(dict(website=lead(ROOT), category=lead("film", about)))
        self.assertEqual([c.args[0] for c in self.transport.call_args_list], [ROOT, about, contact])
        self.assertEqual(fields["category"]["value"], "film")
        self.assertNotIn("phone", fields)

    def test_unverified_secondary_page_cannot_supply_contacts_or_activity(self):
        for title in ("Kontakt", "Et annet teater", NAME+" – Annen eier", NAME+" ENK"):
            with self.subTest(title=title):
                self.register.side_effect = [results(), results(units=True)]
                self.register.reset_mock()
                self.transport.reset_mock()
                about = ROOT+"nn/om-oss"
                self.transport.side_effect = [
                    page(ROOT, f'<title>{NAME}</title><a href="{about}">Om oss</a>'),
                    page(about, f"<title>{title}</title><p>Vi lager lyddesign for film.</p>"
                                "<p>Sentralbord 22 22 22 22</p>"),
                ]
                fields, _ = self.collect(dict(website=lead(ROOT), category=lead("film", about)))
                self.assertEqual(self.transport.call_count, 2)
                self.assertEqual(set(fields), {"website"})

    def test_second_sentence_cannot_smuggle_an_unverified_claim(self):
        self.transport.side_effect = [page(ROOT, f"<title>{NAME}</title><p>{NAME} viser kunsten i to store saler.</p>")]
        claim = f"{NAME} viser kunsten i to saler. Huset har tre gallerier."
        fields, _ = self.collect({"website": lead(ROOT), "description":lead(claim)})
        self.assertNotIn("description", fields)

    def test_empty_grant_rejects_private_overlap_and_externally_supplied_answer(self):
        for kwargs in (dict(private={("fjordens",)}), dict(case=dict(CASE, site=ROOT)),
                       dict(case=dict(CASE, directories=[ROOT])), dict(case=dict(CASE, registry="999999999"))):
            with self.subTest(options=kwargs), self.assertRaises(PermissionError):
                self.collect(**kwargs)
        self.transport.assert_not_called()
        self.register.assert_not_called()

    def test_registry_search_contact_values_and_person_entity_are_never_proposed(self):
        self.register.side_effect = [results(dict(ITEM, organisasjonsform={"kode":"ENK"}, hjemmeside=FB)),
            results(dict(UNIT, epostadresse="post@fjordenskulturhus.example", telefon="22222222"),units=True)]
        fields, ctx = self.collect({}, status="NONE")
        self.assertFalse(fields)
        self.assertEqual(len(ctx["units"]), 1)
        self.assertNotIn("post@", str(ctx))
        self.assertNotIn("22222222", str(ctx))

    def test_owned_subunit_and_owner_are_separate_and_context_tampering_is_rejected(self):
        from crm.services.import_v2.research_discovery import validate_context
        self.register.side_effect = [results(ITEM), results(dict(UNIT,overordnetEnhet=ITEM["organisasjonsnummer"]),units=True)]
        fields, ctx = self.collect()
        self.assertEqual(fields["org_number"]["value"], ITEM["organisasjonsnummer"])
        self.assertEqual(ctx["units"][1]["parent_name"], ITEM["navn"])
        for attr, value in [("number", "000000000"), ("kind",{}), ("parent_number", "wrong"),
                            ("parent_name","Annet foretak"), ("url", "https://other.example/")]:
            bad = deepcopy(ctx)
            bad["units"][1][attr] = value
            with self.assertRaises(ValueError):
                validate_context(bad, set())
        ctx["place"]["name"] = "Annet sted"
        with self.assertRaises(ValueError):
            validate_context(ctx, set())

    def test_model_hint_does_not_manufacture_local_evidence(self):
        fields, _ = self.collect({"website":lead(ROOT), "facebook_url":lead(FB), "instagram_url":lead(IG)})
        self.assertEqual(set(fields), {"website"})

    def test_compound_name_and_canonical_redirect_keep_clickable_final_url(self):
        name = "Fjordens Kulturhus"
        target = "https://fjordkult.example/"
        final = "https://www.fjordkult.example/no/"
        self.transport.side_effect = [page(final, f"<title>{name}</title>")]
        fields, _ = self.collect({"website":lead(target,target)}, case=dict(CASE,name=name))
        self.assertEqual(fields["website"]["value"], final)
        self.assertEqual(fields["website"]["url"], final)
        self.assertEqual(self.transport.call_args.kwargs["max_redirects"], 1)
        self.assertTrue(self.transport.call_args.kwargs["canonical_site_only"])

    def test_followups_share_lookups_and_page_budget_but_another_actor_cannot_reuse_them(self):
        case = dict(CASE, _evidence={})
        first = "https://katalog.example/klubber"
        second = "https://katalog.example/medlemmer"
        third = "https://katalog.example/medlemsklubber"
        self.transport.side_effect = [
            page(ROOT, f'<title>{NAME}</title><a href="/kontakt">Kontakt</a>'), TimeoutError(),
            page(first, f'<article><h2>{NAME}</h2><a href="{IG}">Instagram</a></article>'),
            page(second, f'<article><h2>{NAME}</h2><a href="{FB}">Facebook</a></article>'),
        ]
        fields, _ = self.collect(case=case)
        self.assertIn("website", fields)
        self.assertEqual(self.transport.call_count, 2)
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"):
            leads = {"website":lead(ROOT), "instagram_url":lead(IG,first)}
            fields, _ = self.collect(leads, case=case)
            self.assertEqual(self.transport.call_count, 3)
            self.assertTrue(fields["instagram_url"]["confirm"])
            fields, _ = self.collect(dict(leads,facebook_url=lead(FB,second,third)), case=case)
            self.assertEqual(self.transport.call_count, 4)
            self.assertIn("instagram_url", fields)
            self.assertIn("facebook_url", fields)
        self.assertEqual(self.register.call_count, 2)
        with self.assertRaises(PermissionError):
            self.collect(case=dict(case, name="Annen virksomhet"))
        with self.assertRaises(PermissionError):
            self.collect(case=case, authorize=lambda:False)

    def test_conflicting_late_site_suppresses_proposal_even_on_replay(self):
        case = dict(CASE, _evidence={})
        other = "https://fjordenskulturhus.no/"
        self.register.side_effect = [results(ITEM), results(units=True)]
        first, _ = self.collect(case=case)
        self.assertIn("website", first)
        for leads in ({"website":lead(other,other)}, {"website":lead(ROOT)}):
            fields, _ = self.collect(leads,case=case)
            self.assertEqual(set(fields), {"org_number"})
        self.assertEqual(self.transport.call_count, 1)
        self.assertEqual(self.register.call_count, 2)

    def test_late_ambiguity_cannot_be_cleared_by_a_new_lead(self):
        case = dict(CASE, _evidence={})
        self.collect(case=case)
        self.assertFalse(self.collect(case=case,status="AMBIGUOUS")[0])
        self.assertFalse(self.collect(case=case)[0])
        self.assertEqual(self.transport.call_count, 1)
        self.assertEqual(self.register.call_count, 2)

    def test_guest_activity_on_same_page_cannot_support_a_business_claim(self):
        self.transport.side_effect = [
            page(ROOT, f"<title>{NAME}</title><p>Et annet kulturhus viser kunsten i to store saler.</p>")]
        fields, _ = self.collect({"website":lead(ROOT), "description":lead(f"{NAME} viser kunsten i to saler.")})
        self.assertNotIn("description", fields)
        self.assertIn("website", fields)
