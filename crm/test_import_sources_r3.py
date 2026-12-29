from types import SimpleNamespace
from django.test import SimpleTestCase
from crm.services.images.brave import BraveImageResult, rank_for_actor
from crm.services.import_v2.enrichment import official_lookup


class SourceQualityTests(SimpleTestCase):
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
