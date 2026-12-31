"""Independent, synthetic, in-memory pages. No model, CRM data or external I/O."""
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm.services.import_v2 import official_site, research_build, research_discovery
from crm.test_import_research_sources import FLAGS, page

HOME = "https://fjordglott.example/"
NAME = "Fjordgløtt"
CLAIM = "Fjordgløtt arrangerer konserter hele året."


def model(value, url=HOME):
    return dict(value=value, urls=[url], provider="MODEL")


@override_settings(**FLAGS)
class ClaimEvidenceTests(SimpleTestCase):
    def check(self, source, value=CLAIM, **extra):
        body = f"<title>{NAME}</title><p>{source}</p>"
        leads = {"description": model(value), **extra}
        with patch.object(official_site, "_fetch_page", return_value=page(HOME, body)):
            site = research_discovery._verified_site(NAME, HOME, leads, lambda: True, set(), {})
            verified = research_discovery._verified_leads(NAME, leads, site)
        self.assertNotIn("_proof", site)
        return verified, site

    def test_conflicting_activity_or_season_vetoes_automatic_inference(self):
        for line in ("Dette er ikke lenger tilfelle.", "Det gjør vi ikke lenger.",
                     "Vi har sluttet å arrangere konserter.", "Vi har ikke konserter om sommeren.",
                     "Konsertene er avlyst.", "Vi arrangerer ingen konserter om vinteren."):
            with self.subTest(line=line):
                verified, _ = self.check("Vi arrangerer konserter året rundt. " + line)
                self.assertFalse({"description", "category", "subcategory"}.intersection(verified))

    def test_frequency_order_and_subject_are_independently_verified_through_packaging(self):
        for source in ("Vi arrangerer konserter hele året.", "Vi arrangerer konserter året rundt.",
                       "Gjennom hele året arrangerer vi konserter.", "Vi er arrangør av konserter hele året."):
            with self.subTest(source=source):
                verified, site = self.check(source)
                actor = research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
                    research=("LEADS", verified), official=site, registry={}, directories=[], private=set(), tags=[])
                self.assertEqual(actor["fields"]["description"], model(CLAIM))

    def test_no_frequency_inference_or_unowned_activity(self):
        for text in ("Vi arrangerer ikke konserter hele året.", "Vår samarbeidspartner arrangerer konserter hele året.",
                     "Vi arrangerer konserter.", "Gjesten arrangerer konserter hele året.",
                     "Fjordgløtt arrangerte konserter hele året.", "Avdelingen i vest arrangerer konserter hele året.",
                     "Vi skal arrangere konserter hele året.", "Vi arrangerer konserter i Bergen hele året.",
                     "Vi arrangerer konserter hele året, bortsett fra om sommeren.",
                     "Vi arrangerer konserter året rundt. Vi arrangerer ikke lenger konserter.",
                     "Vår gjest:</p><p>Vi arrangerer konserter hele året.",
                     "Vi arrangerer konserter året rundt. Dette gjelder bare avdelingen i vest."):
            with self.subTest(text=text):
                self.assertNotIn("description", self.check(text)[0])

    def test_copying_and_absent_activity_are_different_failures(self):
        for text, reason in ((CLAIM, "COPY"), ("Vi arrangerer ikke konserter.", "CONTRADICTION"),
                             ("Vi har et bygg.", "NO_SUPPORT")):
            with self.subTest(reason=reason):
                verified, site = self.check(text)
                self.assertNotIn("description", verified)
                self.assertEqual(site["assessment"]["description"], reason)

    def test_separate_sentences_distinct_sources_and_preserved_limitations(self):
        two = CLAIM + " Fjordgløtt viser filmer."
        more = HOME + "om-oss"
        lead = dict(model(two), urls=[HOME, more])
        site = {"_proof": {HOME: "Vi arrangerer konserter året rundt.", more: "Vi viser filmer."}}
        result = research_discovery._verified_leads(NAME, {"description": lead}, site)
        self.assertEqual(result["description"], lead)
        self.assertEqual(self.check("Vi arrangerer konserter året rundt.", two)[0]["description"], model(CLAIM))
        self.assertNotIn("description", self.check("Vi arrangerer konserter året rundt.",
                        CLAIM + " Dette gjelder bare i fellesferien.")[0])
        self.assertNotIn("description", self.check("Vi arrangerer konserter året rundt.",
                        CLAIM + " Fjordgløtt har adresse post@privat.example.")[0])

    def test_editorial_frequency_requires_a_supported_cadence_and_opt_in(self):
        proposal = "Fjordgløtt arrangerer konserter jevnlig."
        verified, _ = self.check("Vi arrangerer månedlige konserter.", proposal)
        self.assertEqual(verified["description"], dict(model(proposal), review=True))
        self.assertNotIn("description", self.check("Vi arrangerer konserter.", proposal)[0])

    def test_category_evidence_is_activity_not_a_page_title_or_single_event(self):
        for text in ("Velkommen til Fjordgløtt.", "Vi arrangerer én konsert i helgen.",
                     "En artist arrangerer konserter.", "Vi arrangerer ikke konserter.",
                     "Vi arrangerte konserter tidligere.", "Vi arrangerer konserter i morgen."):
            with self.subTest(text=text):
                checked, _ = self.check(text, category=model("musikk"), subcategory=model("Konsertarrangører"))
                self.assertNotIn("category", checked)
                self.assertNotIn("subcategory", checked)

    def test_current_activity_with_and_without_model_taxonomy(self):
        fields, _ = self.check("Vi arrangerer konserter gjennom året.", category=model("musikk"),
                               subcategory=model("Konsertarrangører"))
        self.assertEqual(fields["category"], model("musikk"))
        self.assertEqual(fields["subcategory"], model("Konsertarrangører"))
        fields, _ = self.check("Vi formidler musikk.")
        self.assertEqual(fields["category"], dict(model("musikk"), provider="OFFICIAL"))
        self.assertNotIn("subcategory", fields)
        fields, _ = self.check("Vi arrangerer konserter året rundt. Vi driver et plateselskap.",
                               category=model("musikk"), subcategory=model("Konsertarrangører"))
        self.assertEqual(fields["category"], model("musikk"))
        self.assertEqual({o["value"] for o in fields["subcategory"]["options"]},
                         {"Konsertarrangører", "Musikkbransjen"})

    def test_never_use_directory_authority_for_descriptions_or_categories(self):
        foreign = "https://oversikt.example/klubber/fjordglott"
        site = {"_proof": {}, "profiles": {"instagram_url": ["https://instagram.com/klubben"]}}
        proposed = {"description": model(CLAIM, foreign), "category": model("musikk", foreign)}
        self.assertFalse(research_discovery._verified_leads(NAME, proposed, site))
        self.assertEqual(site["assessment"]["description"], "NO_VERIFIED_SOURCE")

    def test_holdout_independent_phrasing_is_preserved_but_not_reassigned(self):
        checked, _ = self.check("Konserter arrangeres av oss hele året.",
                                "Året rundt arrangerer Fjordgløtt konserter.")
        self.assertEqual(checked["description"]["value"], "Året rundt arrangerer Fjordgløtt konserter.")
        verified, _ = self.check("Vi arrangerer konserter i Tromsø året rundt.",
                                 "Fjordgløtt arrangerer konserter i Bodø hele året.")
        self.assertNotIn("description", verified)
        for text, proposal in (
            ("Vi arrangerer konserter med Frida.", "Fjordgløtt arrangerer konserter med Frida."),
            ("Vi arrangerer konserter. Dette gjelder forrige sesong.", "Fjordgløtt arrangerer konserter."),
            ("Vi arrangerer konserter. Bortsett fra i år.", "Fjordgløtt arrangerer konserter."),
            ("Vi viser filmer i salen.", "Fjordgløtt viser filmer i salen. Dette gjelder kun i helger."),
        ):
            with self.subTest(text=text):
                self.assertNotIn("description", self.check(text, proposal)[0])

    def test_holdout_conflicting_source_blocks_local_summary_too(self):
        for body in ("Fjordgløtt arrangerer konserter. Vi arrangerer ikke lenger konserter.",
                     "Fjordgløtt arrangerer konserter. Dette gjelder bare i juli."):
            verified, site = self.check(body)
            self.assertNotIn("summary", site)
            self.assertNotIn("category", verified)

    def test_holdout_new_actor_and_valid_unrelated_activity(self):
        source = "Vi arrangerer ikke festivaler. Vi arrangerer konserter året rundt."
        self.assertTrue(research_discovery._supports("Vårscenen", "Vårscenen arrangerer konserter hele året.", [source]))
        checked, _ = self.check("Vi produserer teaterforestillinger.",
                                 category=model("musikk"), subcategory=model("Konsertarrangører"))
        self.assertEqual(checked["category"], dict(model("scenekunst"), provider="OFFICIAL"))
        self.assertEqual(checked["subcategory"]["value"], "Teater")

    def test_unsupported_details_and_personal_attribution_are_not_choices(self):
        checked, _ = self.check("Vi har styreleder Eli.", "Fjordgløtt har styreleder Eli.")
        self.assertNotIn("description", checked)
        checked, _ = self.check("Vi arrangerer ikke lenger konserter. Vi arrangerer konserter året rundt.")
        self.assertNotIn("description", checked)
        checked, _ = self.check("Vi arrangerer konserter og viser filmer kun på forespørsel.")
        self.assertNotIn("description", checked)

    def test_package_review_and_alternatives_keep_separate_provenance(self):
        verified, site = self.check("Vi arrangerer månedlige konserter. Vi driver et plateselskap.",
                                    "Fjordgløtt arrangerer konserter jevnlig.", category=model("musikk"),
                                    subcategory=model("Konsertarrangører"))
        actor = research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
            research=("LEADS", verified), official=site, registry={}, directories=[], private=set(), tags=[])
        fields = actor["fields"]
        self.assertTrue(fields["description"]["review"])
        self.assertEqual(fields["description"]["urls"], [HOME])
        self.assertEqual(fields["category"]["provider"], "MODEL")
        self.assertEqual({o["value"]:o["provider"] for o in fields["subcategory"]["options"]},
                         {"Konsertarrangører":"MODEL", "Musikkbransjen":"OFFICIAL"})
