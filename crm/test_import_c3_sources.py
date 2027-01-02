"""C3 local evidence. Only synthetic actors and in-memory pages, no provider calls."""
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm.services.import_v2 import official_site, research_build, research_discovery, research_package, research_sources
from crm.test_import_research_sources import FLAGS, page

NAME = "Testfjord museum"
ROOT = "https://testfjord.example/"
CONTACT = ROOT + "kontakt"
ABOUT = ROOT + "om-museet"


def proposal(value, *urls):
    return dict(provider="MODEL", value=value, urls=list(urls))


@override_settings(**FLAGS)
class LocalProofTests(SimpleTestCase):
    def setUp(self):
        self.transport = self.enterContext(patch.object(official_site, "_fetch_page"))

    def fields(self, pages, leads=None, *, root=ROOT):
        self.transport.side_effect = lambda url, **kw: page(url, pages[url])
        site = research_discovery._verified_site(NAME, root, leads or {}, lambda: True, set(), {})
        proof = research_discovery._verified_leads(NAME, leads or {}, site)
        actor = research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
            research=("LEADS", proof), official=site, registry={}, directories=[], private=set(), tags=[])
        return actor["fields"]

    def test_new_clause_order_and_two_independent_claims(self):
        claim = f"{NAME} viser malerier og arrangerer konserter."
        evidence = "På museet viser vi malerier. Vi arrangerer konserter."
        fields = self.fields({ROOT:f'<title>{NAME}</title><a href="/om-museet">Om museet</a>',
                              ABOUT:f"<p>{evidence}</p>"}, {"description":proposal(claim, ABOUT)})
        self.assertEqual(fields["description"], proposal(claim, ABOUT))

    def test_local_summary_from_named_first_party_activity_retains_its_source(self):
        pages = {ROOT:f'<title>{NAME}</title><a href="/om-museet">Om museet</a>',
                 ABOUT:f"<p>{NAME} er det nasjonale museet for populærmusikk.</p>"}
        summary = self.fields(pages)["description"]
        self.assertEqual(summary, dict(value=f"{NAME} er et museum med populærmusikk som fagområde.",
                                       urls=[ABOUT], provider="OFFICIAL"))
        for body in (f"{NAME} var et museum for populærmusikk.",
                     f"{NAME} er et museum for populærmusikk bare i navnet.",
                     f"{NAME} arrangerer ikke konserter.",
                     f"{NAME} arrangerer konserter i samarbeid med et annet museum.",
                     "Et annet museum arrangerer konserter.", "Konserter og festivaler.",
                     "Vi arrangerer konserter.", "På museet arrangerer gjesteartister konserter."):
            with self.subTest(body=body):
                self.assertNotIn("description", self.fields({**pages, ABOUT:f"<p>{body}</p>"}))
        pages[ABOUT] = f"<p>{NAME} arrangerer konserter.</p>"
        self.assertEqual(self.fields(pages)["description"]["value"], f"{NAME} er arrangør av konserter.")

    def test_neither_word_overlap_nor_a_related_actor_is_a_proof(self):
        claim = f"{NAME} viser malerier."
        for passage in (
            f"{NAME} viser ikke malerier.",
            f"{NAME} viser filmer om malerier.",
            f"{NAME} viser hvordan man restaurerer malerier.",
            f"{NAME} viser sjelden malerier.",
            f"{NAME} viser bilder av tidligere malerier.",
            "På museet viste vi malerier.",
            "På museet viser en gjesteartist malerier.",
            "På museet viser en samarbeidspartner malerier.",
            "Et annet museum viser malerier.",
            "På museet planlegger vi å vise malerier.",
            claim,
        ):
            with self.subTest(passage=passage):
                self.assertFalse(research_discovery._supports(NAME, claim, [passage]))
        for other in ("viser plakater", "viser malerier i to saler", "viser malerier og skulpturer"):
            self.assertFalse(research_discovery._supports(NAME, f"{NAME} {other}.", ["Vi viser malerier."]))

    def test_mutually_exclusive_values_are_not_combined(self):
        self.assertFalse(research_discovery._supports(NAME, f"{NAME} viser malerier i Oslo.",
            ["Vi viser malerier i Bergen. Vi arrangerer konserter i Oslo."]))

    def test_matched_contact_context_in_local_language_branch(self):
        root = ROOT+"no/"
        contact = root+"om-museet/kontakt-oss"
        fields = self.fields({root:f'<h1>{NAME}</h1><nav><a href="{contact}">Kontakt</a></nav>',
            contact:f"""<section><h2>Kontakt {NAME}</h2><p>Telefon: <a href="tel:+4722222222">22 22 22 22</a></p>
            <p>Felles e-post: <a href="mailto:sekretariat@testfjord.example">sekretariat@testfjord.example</a></p>
            </section>"""}, root=root)
        self.assertEqual(fields["phone"]["value"], "+4722222222")
        self.assertEqual(fields["email"]["value"], "sekretariat@testfjord.example")
        self.assertEqual(fields["email"]["urls"], [contact])

    def test_switchboard_heading_and_adjacent_number(self):
        for prefix in ("", "Tlf. "):
            fields = self.fields({ROOT:f'<h1>{NAME}</h1><footer><h3>Sentralbord</h3><p>{prefix}22 22 22 22</p></footer>'})
            self.assertEqual(fields["phone"]["value"], "+4722222222")
        for html in ("<p>Telefon 22 22 22 22</p>",
                     "<section><h3>Sentralbord</h3></section><p>22 22 22 22</p>",
                     "<p>Sentralbord</p><p>Kontor</p><p>22 22 22 22</p>"):
            self.assertNotIn("phone", self.fields({ROOT:f"<title>{NAME}</title>{html}"}))

    def test_refuse_staff_departments_and_ambiguous_sources(self):
        for title in ("Ansatte", "Pressevakt", "Billettkontor", "Annen avdeling", "Navn Navnesen"):
            with self.subTest(title=title):
                body = f"""<h1>{NAME}</h1><section><h2>{title}</h2>
                    <p>post@testfjord.example</p><p>Sentralbord 22 22 22 22</p></section>"""
                fields = self.fields({ROOT:body})
                self.assertFalse(fields.keys() & {"phone","email"})
        fields = self.fields({ROOT:f"""<title>{NAME}</title><p>post@testfjord.example</p>
            <p>kontakt@testfjord.example</p><p>Sentralbord 22 22 22 22</p>
            <p>Sentralbord 22 22 22 23</p>"""})
        # C4A keeps individually documented alternatives for explicit choice.
        # None of these four values may be included by default.
        for key in ("phone", "email"):
            proposal = research_package._field(key, fields[key], {"name":NAME, "url":ROOT}, "testfjord.example", set())
            self.assertTrue(proposal["confirm"])
            self.assertEqual(len(proposal["options"]), 2)

    def test_citation_of_actual_about_page_takes_priority_within_quota(self):
        claim = f"{NAME} viser malerier."
        root = f'<title>{NAME}</title><a href="/om">Om</a><a href="/musikk">Musikk</a>'
        fields = self.fields({ROOT:root, ROOT+"om":"", ROOT+"musikk":"", ABOUT:"<p>Vi viser malerier.</p>"},
                             {"description":proposal(claim, ABOUT)})
        self.assertEqual(fields["description"], proposal(claim, ABOUT))
        self.assertLessEqual(self.transport.call_count, 4)

    def test_named_contact_heading_never_applies_to_person_or_different_unit(self):
        for label in ("Privat", "Pressemelding", "Eksempel Eksempel", "Billettkontor", "Øst avdeling"):
            with self.subTest(label=label):
                body = f"""<h1>{NAME}</h1><section><h2>Kontakt {NAME}</h2>
                    <p>{label}</p><p>Telefon 22 22 22 22</p></section>"""
                self.assertNotIn("phone", self.fields({ROOT:body}))
        fields = self.fields({ROOT:f"""<h1>{NAME}</h1><section><h2>Presse</h2>
            <h3>Sentralbord</h3><p>22 22 22 22</p></section>"""})
        self.assertNotIn("phone", fields)

    def test_mailto_telephone_and_visible_contact_must_be_consistent(self):
        for body in ('<p><a href="mailto:person@testfjord.example">post@testfjord.example</a></p>',
                     '<p>Sentralbord <a href="tel:+4722334455">22 22 22 22</a></p>',
                     '<p>Sentralbord <a href="tel:+4722222222">22 22 22 22</a><a href="tel:22222223"></a></p>'):
            fields = self.fields({ROOT:f"<h1>{NAME}</h1>{body}"})
            self.assertFalse(fields.keys() & {"phone", "email"})

    def test_official_marketing_name_must_be_explicit_and_agree_across_pages(self):
        for about, expected in (("", "Testrock"), (f"{NAME} bruker markedsnavnet Annenrock.", None)):
            self.transport.side_effect = [
                page(ROOT, f'<h1>{NAME}</h1><a href="/om-oss">Om</a><p>{NAME} bruker markedsnavnet Testrock.</p>'),
                page(ROOT+"om-oss", f"<p>{about}</p>")]
            site = research_discovery._verified_site(NAME, ROOT, {}, lambda:True, set(), {})
            self.assertEqual(site.get("verified_alias", {}).get("value"), expected)

    def test_prioritize_confirmable_entry_before_unrelated_music_page_and_count_limits(self):
        import os
        first = "https://catalog.example/medlemmer/testfjord-museum"
        second = "https://catalog.example/medlemmer"
        social = "https://instagram.com/testfjordmuseum"
        home = f"""<h1>{NAME}</h1><a href="/kontakt">Kontakt</a>
            <a href="/om-oss">Om</a><a href="/musikk">Musikk</a>"""
        data = {ROOT:home, CONTACT:"", ROOT+"om-oss":"", ROOT+"musikk":"",
                first:f'<article><h2>{NAME}</h2><a href="{social}">Instagram</a></article>', second:""}
        self.transport.side_effect = lambda url, **kw: page(url, data[url])
        leads = {"website":proposal(ROOT, ROOT), "name":proposal(NAME, first),
                 "instagram_url":proposal(social, second)}
        case = dict(name=NAME, place="", discover=True, _evidence={"registry":{}})
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="catalog.example"):
            _, site, directories, _ = research_discovery.discover(case, ("LEADS", leads), lambda: True, set())
        self.assertEqual([call.args[0] for call in self.transport.call_args_list],
                         [ROOT, CONTACT, ROOT+"om-oss", first])
        self.assertEqual(site["pages_used"], 4)
        self.assertEqual(site["deferred_pages"], 1)
        self.assertEqual(directories[0]["profiles"]["instagram_url"], [social])

    def test_branded_switchboard_in_footer_and_named_role_mailbox(self):
        footer = """<footer><div><strong>Testfjord museum</strong>
            <span>Adresse:</span><span>Testgata 12</span><span>0123 Byen</span>
            <span><strong>Telefon:</strong>22 22 22 22</span>
            <span><strong>E-post:</strong><a href="mailto:testfjord.post@samling.example">testfjord.post@samling.example</a></span>
            </div></footer>"""
        fields = self.fields({ROOT:f"<title>{NAME}</title>"+footer})
        self.assertEqual(fields["phone"]["value"], "+4722222222")
        self.assertEqual(fields["email"]["value"], "testfjord.post@samling.example")
        nested = footer.replace("22 22 22 22", "(+47) 22 22 22 22").replace("</div>", "<div></div></div>")
        extra = self.fields({ROOT:f"<title>{NAME}</title>"+nested})
        self.assertEqual(extra, fields)
        address = "<span>Adresse:</span><span>Testgata 12</span><span>0123 Byen</span>"
        for between in ("", address.replace("Testgata", "Fjord allé")):
            clean = footer.replace(address, between)
            self.assertEqual(self.fields({ROOT:f"<title>{NAME}</title>"+clean}), fields)
        for label in ("Byen", "Ola Nordmann", "Kari Hansen, kurator", "Biblioteket", "Vestfløyen"):
            for body in (footer.replace(address, f"<span>{label}</span>"),
                         footer.replace("Testgata 12", label),
                         footer.replace("0123 Byen", label),
                         footer.replace(NAME, NAME+" – "+label),
                         footer.replace("</div>", f"<span>{label}</span></div>")):
                with self.subTest(label=label):
                    self.assertFalse(self.fields({ROOT:f"<title>{NAME}</title>"+body}).keys() & {"phone","email"})
        for bad in (footer.replace(NAME, "Annet museum"),
                    footer.replace("testfjord.post@", "feil.post@"),
                    footer.replace("testfjord.post@", "testfjord.presse@"),
                    footer.replace("testfjord.post@", "testfjord.per@"),
                    footer.replace("testfjord.post@", "feil.post@", 1),
                    footer.replace("Byen", "Pressevakt"),
                    footer.replace("Byen", "Daglig leder")):
            with self.subTest(html=bad):
                self.assertFalse(self.fields({ROOT:f"<title>{NAME}</title>"+bad}).keys() & {"phone","email"})

    def test_contact_link_below_own_about_path_instead_of_another_department(self):
        path = ROOT + "om-testfjord/kontakt-oss/"
        home = f"""<h1>{NAME}</h1><a href="/om-annen/kontakt-oss/">Kontakt</a>
                   <a href="{path}">Kontakt oss</a>"""
        fields = self.fields({ROOT: home, path:'<p>kontakt@testfjord.example</p>'})
        self.assertEqual(fields["email"]["urls"], [path])

    def test_shared_operator_never_becomes_the_venue_through_the_title_or_slug(self):
        import json
        owner = {"@type":"Organization", "url":ROOT, "name":"Testfjord AS"}
        for identity in ("<h1>Testfjord AS</h1>", "<h1>Testfjord scene</h1>",
                         '<meta property="og:site_name" content="Testfjord AS">',
                         f'<script type="application/ld+json">{json.dumps(owner)}</script>'):
            with self.subTest(identity=identity):
                html = f"""<title>{NAME} | Testfjord AS</title>{identity}
                    <a href="https://instagram.com/testfjord">Instagram</a>"""
                self.assertFalse(self.fields({ROOT:html}))
        for identity in ("<h1>Testfjord AS</h1>", "<h1>Testfjord scene</h1>",
                         '<meta property="og:site_name" content="Testfjord AS">',
                         f'<script type="application/ld+json">{json.dumps(owner)}</script>'):
            with self.subTest(identity=identity):
                self.assertFalse(self.fields({ROOT:f"<title>{NAME}</title>{identity}"}))

    def test_another_branch_on_an_about_or_contact_page_does_not_supply_fields(self):
        for url in (ABOUT, CONTACT):
            for marker in ("<title>Annet museum</title>", "<h1>Kontakt Annet museum</h1>",
                           "<h1>Om Annet museum</h1>", "<h1>Testfjord AS</h1>"):
                with self.subTest(url=url, marker=marker):
                    pages = {ROOT:f'<h1>{NAME}</h1><a href="{url}">Åpne</a>',
                             url:f"""{marker}<p>{NAME} arrangerer konserter.</p>
                             <a href="https://instagram.com/testfjord">Instagram</a>
                             <footer><p>post@testfjord.example</p></footer>"""}
                    # C7: a lone heading and generic link do not prove ownership.
                    # The foreign child must contribute nothing in either case.
                    self.assertFalse(self.fields(pages))
                    pages[ROOT] = f"<title>{NAME}</title>" + pages[ROOT]
                    self.assertEqual(set(self.fields(pages)), {"website"})

    def test_one_shared_word_as_social_slug_needs_explicit_venue_corroboration(self):
        page = f'<title>{NAME}</title><a href="https://instagram.com/testfjord">Instagram</a>'
        self.assertEqual(set(self.fields({ROOT:page})), {"website"})
        self.assertFalse(self.fields({ROOT:page+"<h1>Testfjord</h1>"}))
        verified = f'<meta property="og:site_name" content="{NAME}">'+page
        self.assertEqual(set(self.fields({ROOT:verified})), {"website", "instagram_url"})
        self.assertFalse(self.fields({ROOT:verified+"<h1>Testfjord</h1>"}))

    def test_explicit_sole_trader_identity_wins_over_internal_name_variants(self):
        for marker in (f"<title>{NAME} ENK</title>",f"<h1>{NAME} ENK</h1>",
                       f'<meta property="og:site_name" content="{NAME} Enkeltpersonforetak">',
                       f'<script type="application/ld+json">{{"@type":"Organization","name":"{NAME} ENK"}}</script>',
                       f'<script type="application/ld+json">{{"@type":"Organization","legalName":"{NAME} ENK"}}</script>'):
            with self.subTest(identity=marker):
                html = marker + f'<h1>{NAME}</h1><a href="https://instagram.com/testfjord">Instagram</a>'
                self.transport.side_effect = lambda url, **kw: page(url, html)
                site = research_discovery._verified_site(NAME + " AS", ROOT, {}, lambda:True, set(), {})
                self.assertFalse(site.get("discovered") or site.get("fields"))
        self.assertIn("website", self.fields({ROOT:f"<title>{NAME}</title><p>Kurs for ENK.</p>"}))

    def test_sole_trader_in_directory_label_cannot_match_target(self):
        from crm.test_import_c1_sources import DIRECTORY, IG, NAME as title
        for heading, link in ((title+" ENK","Instagram"),(title,title+" ENK")):
            with self.subTest(heading=heading):
                html = f'<article><h2>{heading}</h2><a href="{IG}">{link}</a></article>'
                self.transport.return_value = page(DIRECTORY, html)
                result = research_sources.directory(DIRECTORY, name=title, authorize=lambda:True)
                self.assertFalse(result.get("profile_sources"))
                self.assertNotEqual(result["status"], "DISABLED")
