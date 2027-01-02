"""S3 control pairs. All organisations and provider replies are synthetic."""
from django.test import SimpleTestCase, override_settings

from crm import test_c7_evidence as fx
from crm.services.import_v2 import research_sources as sources

TITLE = f"<title>Forside - {fx.NAME}</title>"
BOX = f"<p>{fx.BOX}</p>"
META = '<meta property="og:site_name" content="{}">'
CLAIM = "Norges første profesjonelle teater med tegnspråk som scenespråk."
LABELED = META.format(f"{fx.NAME} – {CLAIM}")


@override_settings(**fx.FLAGS)
class BusinessLabels(SimpleTestCase):
    setUp = fx.Evidence.setUp
    collect = fx.Evidence.collect

    def home(self, markup):
        return self.collect([fx.page(fx.HOME, markup)])

    def test_qualified_business_name_needs_independent_title_domain_and_contact(self):
        for description in (CLAIM, "Norges eneste teater som har nynorsk som scenespråk!"):
            with self.subTest(description=description):
                meta = META.format(f"{fx.NAME} - {description}")
                for markup in (TITLE+meta+BOX, meta+TITLE+BOX):
                    fields = self.home(markup)
                    self.assertEqual(fields["website"]["value"], fx.HOME)
                    self.assertEqual(fields["email"]["value"], fx.BOX)

    def test_unknown_owner_or_incomplete_evidence_still_blocks_the_card(self):
        good = TITLE+LABELED+BOX
        for body in (
            TITLE+LABELED, LABELED+BOX, TITLE+LABELED+'<div hidden>'+BOX+'</div>',
            TITLE+LABELED+'<h2>Privat</h2>'+BOX, good.replace("post@", "ansatt@"),
            good.replace(fx.BOX, "post@nabo.example"), good+META.format("Nabo"),
            good+LABELED, good+TITLE, good+META.format(fx.NAME+" AS"), META.format("Nabo")+good,
            good.replace("Forside", "Avdeling Nord"), good+"<h1>Fjord filmklubb</h1>",
            good.replace("Forside", "Nabo"), good.replace("Fjordgløtt –", "Scenen –"),
            good.replace(CLAIM, "Norges første teater AS"),
            good.replace(CLAIM, "Norges første teater ENK"),
            good.replace(CLAIM, "Norges eneste teater for Nordstrand"),
            good.replace(CLAIM, "Norges eneste teater - filial Vest"),
            good.replace(CLAIM, "Norges første teater | Nabo"),
            good.replace(CLAIM, "Norges første teater med besøksadresse i Oslo"),
            good.replace("Forside - ", "").replace(fx.NAME+"</title>", "Forside</title>"),
        ):
            with self.subTest(body=body):
                self.assertNotIn("website", self.home(body))
        for root, branch in (("https://nabo.example/", ""), (fx.HOME+"no/", "/no"),
                             (fx.HOME+"kontakt/", "")):
            page = sources._parse(root, branch, good.replace("fjordglott.example",sources.enrichment.website_host(root)),
                                  name=fx.NAME)
            self.assertTrue(page.identity_conflict)

    def test_plain_and_descriptive_labels_are_consistent_but_not_two_proofs(self):
        plain = META.format(fx.NAME)
        for pair in (plain+LABELED, LABELED+plain):
            with self.subTest(pair=pair):
                self.assertIn("email", self.home(TITLE+pair+BOX))
                for bad in (pair+BOX, TITLE+pair, TITLE+pair+META.format("Kino")+BOX,
                            TITLE+pair+BOX+"<h1>Stiftelsen Naboen</h1>"):
                    self.assertNotIn("website", self.home(bad))

    def test_multiple_programme_headlines_do_not_override_a_different_owner(self):
        body = TITLE + LABELED + BOX
        program = "<main><h1>Vårens forestillinger</h1><h1>Høstens forestillinger</h1></main>"
        self.assertIn("email", self.home(body+program))
        for other in ("En annen filmklubb", "Annet kulturhus", "Avdeling Nord", "Prosjekt ENK",
                      "Kontakt Naboen", "Fjordgløtt AS - Vest filial"):
            with self.subTest(other=other):
                self.assertNotIn("website", self.home(body+program.replace("Vårens forestillinger", other)))
        for extra in ("<title>Nabo</title>", "<h1>Nabo</h1>", META.format("Nabo")):
            self.assertNotIn("website", self.home(body+program+extra))

    def test_no_owner_exemption_by_position_or_number_of_headings(self):
        channel = f'<a href="{fx.IG}" title="{fx.NAME} på Instagram"></a>'
        program = "<h1>Høstens forestillinger</h1>"
        for other in ("Stiftelsen Naboen", "Foreningen Annen Eier", "Naboen AS", "Avdeling Vest"):
            for title in (other, f'<a href="/forestilling/abc">{other}</a>'):
                heading = f"<h1>{title}</h1>"
                for main in (heading+program, program+heading):
                    for content in (LABELED+BOX, channel):
                        with self.subTest(main=main, content=content):
                            self.assertFalse(self.home(TITLE+content+"<main>"+main+"</main>"))

    def test_only_explicit_program_links_are_neutral_on_described_homepages(self):
        core = TITLE+LABELED+BOX
        link = '<a href="/forestilling/en-vinter">En vinter</a>'
        program = "<main><h1>Våre forestillinger</h1><h1>{}</h1></main>"
        for role in ("forestilling", "produksjoner"):
            self.assertIn("website", self.home(core+program.format(link.replace("forestilling", role))))
        for unknown in ("Naboen", "En vinter", link.replace("forestilling", "medlem"),
                        link.replace("/forestilling", "https://nabo.example/forestilling"),
                        link+" og Naboen", link.replace("en-vinter", "en-vinter?person=1")):
            with self.subTest(unknown=unknown):
                self.assertNotIn("website", self.home(core+program.format(unknown)))

    def test_named_platform_title_cannot_override_account_or_owner(self):
        def link(label, href=fx.IG, text=""):
            return f'<a href="{href}" title="{label}">{text}</a>'
        label = f"{fx.NAME} på Instagram"
        self.assertEqual(self.home(TITLE+link(label))["instagram_url"]["value"],fx.IG)
        for html in (link(label, fx.FB), link(label, fx.IG+"privat"), link(label, text="En annen"),
                     link("Annen på Instagram"), link("Instagram", text="Facebook"),
                     "<h2>Privat</h2>"+link(label), "<h2>Partnere</h2>"+link(label),
                     "<h1>Annen filmklubb</h1>"+link(label), '<div hidden>'+link(label)+'</div>'):
            with self.subTest(html=html):
                self.assertFalse({"facebook_url","instagram_url"} & self.home(TITLE+html).keys())
