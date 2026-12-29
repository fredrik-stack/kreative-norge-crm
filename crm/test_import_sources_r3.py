from types import SimpleNamespace
from django.test import SimpleTestCase
from crm.services.images.brave import BraveImageResult, rank_for_actor
from crm.services.import_v2.enrichment import official_lookup


class SourceQualityTests(SimpleTestCase):
    def test_about_heading_must_describe_this_site_and_pass_text_filters(self):
        site = "https://www.klangrom.no/om-oss/"
        text = "Klangrom er tilskuddsordningen for scener og øvingsrom for musikk."
        def fields(html, url=site):
            def read(url, **_):
                return SimpleNamespace(final_url=url, body=html.encode())
            return official_lookup(url, fetch=read)[1]["values"]
        self.assertEqual(fields("<h3>"+text+"</h3>"), {"description": text})
        hidden = "<div hidden><div></div><h3>"+text+"</h3></div>"
        self.assertEqual(fields(hidden), {})
        self.assertEqual(fields(hidden+"<h2>"+text+"</h2>"), {"description": text})
        self.assertEqual(fields("<h2>"+text+"</h2>", site.replace("klangrom", "annet")), {})
        self.assertEqual(fields("<h2>"+text+"</h2>", site.replace("om-oss", "kontakt")), {})
        for html in ("<nav><h2>"+text+"</h2></nav>", "<h3 hidden>"+text+"</h3>",
                     "<h3>"+text.replace("scener","<span aria-hidden='true'>scener</span>")+"</h3>",
                     "<h3>"+text.replace("musikk.", "Ola Nordmann.")+"</h3>",
                     "<h2>"+text.replace("musikk.", "musikk i 2027.")+"</h2>",
                     "<h3>"+text.replace("scener", "sponsorer")+"</h3>",
                     "<h3>"+text[:-1]+"</h3>"):
            self.assertEqual(fields(html), {})

    def test_about_excludes_ads_contacts_and_hidden_content(self):
        site = "https://scene.example.org/om-oss"
        excerpt = "Festivalen arrangerer konserter og formidler musikk til et lokalt publikum."
        noise = ["Kjøp billetter til festivalen her i den nye nettbutikken vår.",
                 "Samtykke til alle informasjonskapsler gjør festivalsiden enda bedre.",
                 "Festivalen arrangeres hvert år av den lokale ildsjelen Ola Nordmann.",
                 "Festivalen presenterer nye utøvere under festivalen i mars 2027."]
        html = '<meta name="description" content="Kjøp billetter"><nav><p>'+excerpt+' Meny.</p></nav>'
        html += "".join("<p>"+p+"</p>" for p in noise)
        def read(url, **_):
            return SimpleNamespace(final_url=url, body=html.encode())
        self.assertEqual(official_lookup(site, fetch=read)[0], "NO_RESULT")
        html += "<p>"+excerpt+"</p>"
        self.assertEqual(official_lookup(site, fetch=read)[1]["values"], {"description":excerpt})
        self.assertEqual(official_lookup(site.replace("om-oss","kontakt"), fetch=read)[0], "NO_RESULT")

    def test_import_prefers_permanent_logo_and_representative_photo(self):
        def item(i, title):
            return BraveImageResult(f"https://example.org/{i}.jpg", None, None, "example.org",
                                    "Prøveklubben "+title, "", 800, 600, i)
        hits = [item(0,"logo 2021"), item(1,"plakat"), item(2,"logo"), item(3,"konsert")]
        self.assertEqual(rank_for_actor(hits,"Prøveklubben",import_review=True)[:2],tuple(hits[2:]))
        self.assertEqual(rank_for_actor(hits,"Prøveklubben")[:2],tuple(hits[:2]))
