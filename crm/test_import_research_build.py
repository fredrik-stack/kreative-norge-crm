"""An isolated Del B handoff, using synthetic web citations and first-party HTML."""
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm.services.import_v2 import research_build, research_package, research_sources, research_web
from crm.test_import_research_sources import FLAGS
from crm.test_import_research_web import fixture

ROOT = "https://scene.example.org/"
SITE = ROOT + "nord/"
NAME = "Fjordlyd Eksempel"
TEXT = NAME + " arrangerer en årlig festival med konserter i nord."
NUMBER = "999999999"


@override_settings(**FLAGS)
class ResearchBuildTests(SimpleTestCase):
    def setUp(self):
        response = fixture(f"""website | {SITE} | [source]
instagram_url | https://www.instagram.com/fjordlyd/ | [source]
facebook_url | https://facebook.com/fjordlyd | [source]
linkedin_url | https://linkedin.com/company/fjordlyd | [source]
org_number | {NUMBER} | [source]
description | {TEXT} | [source]
category | musikk | [source]
subcategory | Konsertarrangører | [source]
tags | jazz, UKJENT, festival; Jazz | [source]""")
        for annotation in response["output"][-1]["content"][0]["annotations"]:
            annotation["url"] = SITE + "om"
        html = """<header><a href="https://facebook.com/fjordlyd">Venner</a></header>
            <main><a href="https://instagram.com/fjordlyd">Instagram</a>
            <a href="https://linkedin.com/company/annen">LinkedIn</a>
            <p>post@scene.example.org</p><p>Sentralbord: 22 22 22 22</p></main>"""
        with patch.object(research_sources.official_site, "_fetch_page", return_value=SimpleNamespace(
                final_url=SITE, body=html.encode())):
            official = research_sources.official(SITE, authorize=lambda: True)
        self.kw = dict(ordinal=1, name=NAME, website=SITE, identity_confirmed=True, official=official,
                       research=research_web.read(response), private=set(), tags=["Jazz", "festival"],
                       registry=dict(confirmed=True, value=NUMBER, url="https://data.brreg.no/enhetsregisteret/api/enheter/" + NUMBER))

    def build(self, **kwargs):
        actor = research_build.build_actor(**(self.kw | kwargs))
        research_package._actor(actor, {1: NAME}, self.kw["private"])
        self.assertEqual(set(actor["fields"]) | set(actor["abstentions"]), set(research_package.FIELDS))
        return actor

    def test_conflicting_branch_suppresses_even_cited_model_fields(self):
        actor = self.build(official={"status":"CONFLICT"})
        self.assertEqual(set(actor["fields"]), {"org_number"})
        self.assertEqual(actor["url"], "")

    def test_five_independent_first_party_channels_and_irrelevant_namesake(self):
        websites = {"facebook_url":"https://facebook.com/scene", "instagram_url":"https://instagram.com/scene",
                    "youtube_url":"https://youtube.com/@scene", "linkedin_url":"https://linkedin.com/company/scene",
                    "tiktok_url":"https://tiktok.com/@scene"}
        for field, url in websites.items():
            with self.subTest(field=field):
                source = {"provider":"MODEL", "value":url, "urls":[SITE+"om"]}
                official = self.kw["official"] | {"profiles":{field:[url]}}
                result = self.build(research=("LEADS",{field:source}), official=official)
                self.assertEqual(result["fields"][field]["value"], url)
                self.assertNotIn(field, self.build(research=("LEADS",{field:source}),
                                 official=official, identity_confirmed=False)["fields"])
                self.assertNotIn(field, self.build(research=("LEADS",{field:source}),
                                 official=official | {"profiles":{field:[url+"other"]}})["fields"])

    def test_real_parsers_and_manifest_roundtrip_without_writing_or_mutating_inputs(self):
        original = deepcopy(self.kw)
        fields = self.build()["fields"]
        self.assertEqual(self.kw, original)
        self.assertEqual(set(fields), {"website", "description", "instagram_url", "category", "subcategory",
                                       "editorial_tags", "org_number", "email", "phone"})
        self.assertEqual(fields["website"], dict(value=SITE, urls=[SITE], provider="OFFICIAL"))
        self.assertEqual(fields["description"], dict(value=TEXT, urls=[SITE+"om"], provider="MODEL"))
        self.assertEqual(fields["editorial_tags"]["value"], ["Jazz", "festival"])
        self.assertEqual(fields["phone"]["value"], "+4722222222")
        self.assertEqual(fields["email"]["provider"], "OFFICIAL")
        self.assertEqual(fields["org_number"]["provider"], "BRREG")

    def test_identity_and_source_permission_must_be_independent(self):
        for extra in ({"identity_confirmed": False}, {"identity_confirmed": 1},
                      {"research": ("AMBIGUOUS", {})}):
            actor = self.build(**extra)
            self.assertFalse(actor["fields"])
            self.assertEqual(actor["url"], "")
        with self.assertRaises(PermissionError):
            self.build(official={"status": "REVOKED"})
        with self.assertRaises(ValueError):
            self.build(website=ROOT+"sor/")
        with self.assertRaises(ValueError):
            self.build(private=None)

    def test_invalid_legal_identity_does_not_change_a_supported_website(self):
        for registry in (None, self.kw["registry"] | {"confirmed": False},
                         self.kw["registry"] | {"url": SITE + NUMBER},
                         self.kw["registry"] | {"value": "888888888"}):
            fields = self.build(registry=registry)["fields"]
            self.assertNotIn("org_number", fields)
            self.assertIn("website", fields)

    def test_contain_citations_to_verified_branch_and_exclude_private_or_ambiguous_fields(self):
        leads = self.kw["research"][1]
        leads["description"]["urls"] = [ROOT+"nord-annen/om"]
        leads["category"]["urls"] = [ROOT+"nord/../om"]
        leads["tags"]["urls"] = ["https://search.brave.com/example"]
        local = self.kw["official"]
        local["conflicts"] = ["email", "instagram_url"]
        local["fields"]["phone_country"]["value"] = "SE"
        fields = self.build()["fields"]
        self.assertEqual(set(fields), {"website", "org_number"})

    def test_never_copy_excerpts_or_accept_uncited_or_promotional_text(self):
        local = self.kw["official"]
        lead = self.kw["research"][1]["description"]
        for value in (TEXT, "Opplev denne fantastiske festivalen.", "Kjøp billetter før fredag.",
                      "Festivalen arrangerer konserter i 2026.", "Festivalen drives av Ola Eksempel."):
            local["fields"]["description"] = dict(role="EXCERPT", value=TEXT, url=SITE)
            lead["value"] = value
            self.assertNotIn("description", self.build()["fields"])
        lead.update(value="Festivalen arrangerer en årlig konsertserie.", urls=[])
        self.assertNotIn("description", self.build()["fields"])

    def test_only_verified_local_sources_can_supply_contact_or_legal_values(self):
        leads = self.kw["research"][1]
        leads["email"] = dict(provider="MODEL", value="post@scene.example.org", urls=[SITE])
        leads["phone"] = dict(provider="MODEL", value="+4722334455", urls=[SITE])
        self.kw["official"]["fields"]["email"]["role"] = "EXCERPT"
        self.kw["official"]["fields"]["phone"]["value"] = "+4791234567"
        fields = self.build(registry=None)["fields"]
        self.assertFalse(fields.keys() & {"email", "phone", "org_number"})
        self.assertIn("description", fields)

    def test_no_search_has_no_model_values_and_no_local_read_has_no_contact_or_profile(self):
        fields = self.build(research=("NO_SEARCH", self.kw["research"][1]))["fields"]
        self.assertEqual(set(fields), {"website", "email", "phone", "org_number"})
        fields = self.build(official=dict(status="TOO_LARGE"))["fields"]
        self.assertFalse(fields.keys() & {"email", "phone", "instagram_url"})
        self.assertEqual(fields["website"]["provider"], "MODEL")
        self.assertEqual(fields["website"]["urls"], [SITE + "om"])
