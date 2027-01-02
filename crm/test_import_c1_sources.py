"""C1 source fixtures. All addresses, pages, users and transports are synthetic."""
import json
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from crm.services import editor_brreg
from crm.services.images.fetch import SecureImageFetchError, fetch_external_resource
from crm.services.import_v2 import enrichment, official_site, research_sources, review_choices
from crm.test_image_candidates import FakeConnectionFactory, FakeResponse
from crm.test_import_research_sources import FLAGS, page

ROOT = "https://fkf.example/"
NAME = "Fjordens kulturfond"
CONTACT = ROOT + "kontakt.110533.no.html"
ABOUT = ROOT + "om-fkf.120533.no.html"
DIRECTORY = "https://katalog.example/klubber"
FB = "https://www.facebook.com/profile.php?id=123456789"
IG = "https://instagram.com/fjordenskulturfond/"
YT = "https://www.youtube.com/channel/UCabCD"


def permitted():
    return True


@override_settings(**FLAGS)
class NamedSourceTests(SimpleTestCase):
    def setUp(self):
        self.get = self.enterContext(patch.object(official_site, "_fetch_page"))

    def collect(self, html, *additional, url=ROOT, final=ROOT):
        self.get.side_effect = [page(final, html), *additional]
        return research_sources.official(url, name=NAME, authorize=permitted)

    def test_contact_and_about_cms_navigation_and_visible_organizational_mailbox(self):
        result = self.collect("""
            <nav><a href="/kontakt.111.no.html">Annen side</a>
            <a href="https://other.example/kontakt">Kontakt</a>
            <a href="/om-anne.333.no.html">Om Anne</a>
            <a href="/om-fkf.120533.no.html">Om FKF</a>
            <a href="/kontakt.110533.no.html"><span>Kontakt</span></a></nav>""",
            page(CONTACT, """<p>Fellespost: <a href="mailto:fkf@fkf.example">fkf@fkf.example</a></p>
                <p>Anne Ansatt, anne@fkf.example</p><p>Ola Eksempel, ola@fkf.example</p>
                <a href="/musikk">Musikk</a>"""),
            page(ABOUT, """<p>Fondet er en tilskuddsordning som deler ut midler til konserter og festivaler.</p>"""))
        self.assertEqual([c.args[0] for c in self.get.call_args_list], [ROOT, CONTACT, ABOUT])
        self.assertEqual(result["fields"]["email"], dict(value="fkf@fkf.example", role="MAILBOX", url=CONTACT))
        self.assertEqual(result["fields"]["description"]["url"], ABOUT)
        self.assertNotIn("anne", str(result))
        self.assertTrue(research_sources.mailbox("fkf@fkf.example", "fkf.example", CONTACT))
        self.assertFalse(research_sources.mailbox("fkf@fkf.example", "fkf.example", ABOUT))
        self.assertFalse(research_sources.mailbox("anne@fkf.example", "fkf.example", CONTACT))

    def test_main_address_only_in_context_and_errors_are_not_negative_checks(self):
        html = '<a href="/kontakt.110533.no.html">Kontakt</a>'
        for text in ("E-post: fkf@fkf.example", "Fellespost: anne@fkf.example",
                     "Fellespost: fkf@other.example", "Daglig leder fkf@fkf.example"):
            result = self.collect(html, page(CONTACT, f"<p>{text}</p>"))
            self.assertNotIn("email", result["fields"])
        result = self.collect(html, TimeoutError())
        self.assertEqual((result["status"], result["outcomes"]), ("PARTIAL", ["FOUND", "FAILED"]))

    def test_footer_icons_json_ld_and_equivalent_links_count_once_per_channel(self):
        entity = {"@type":"Organization", "url":ROOT, "name":NAME, "sameAs":[FB, YT, IG]}
        graph = [entity, {**entity, "@type":"Person", "sameAs":["https://instagram.com/private"]},
                 {**entity, "name":"Annen scene", "sameAs":["https://instagram.com/other"]},
                 {**entity, "url":ROOT+"annen", "sameAs":["https://instagram.com/branch"]}]
        result = self.collect(f"""
            <script type="application/ld+json">{json.dumps({"@graph":graph})}</script>
            <section class="artist"><a href="https://instagram.com/fkf">Instagram</a></section>
            <section><h2>Samarbeidspartnere</h2><a href="https://facebook.com/fkf">FB</a></section>
            <a href="https://instagram.com/lise.hansen">Instagram</a>
            <footer><a href="{IG}?utm_medium=test"><svg aria-hidden="true"></svg></a>
            <a href="https://www.instagram.com/fjordenskulturfond">Følg oss</a></footer>""")
        self.assertEqual(set(result["profiles"]), {"facebook_url", "youtube_url", "instagram_url"})
        self.assertFalse(result["conflicts"])
        self.assertEqual(result["profile_sources"]["facebook_url"], {FB: ROOT})
        self.assertEqual(result["profiles"]["youtube_url"], [YT])
        self.assertEqual(list(map(enrichment.profile_key, result["profiles"]["instagram_url"])),
                         [enrichment.profile_key(IG)])

    def test_directory_contains_only_one_named_entry_never_host_or_sibling(self):
        html = f"""<header><a href="{FB}">Fjordens kulturfond</a></header>
            <article><h2>Fjordens kulturfond</h2><a href="{IG}">Instagram</a>
            <div class="partner"><a href="https://instagram.com/fkf">Fjordens kulturfond</a></div>
            <a href="https://instagram.com/daglig.leder">Leder</a></article>
            <article><h2>Annen klubb</h2><a href="https://facebook.com/annen">Facebook</a></article>
            <footer><a href="https://instagram.com/katalog">Instagram</a></footer>"""
        self.get.return_value = page(DIRECTORY, html)
        result = research_sources.directory(DIRECTORY, name=NAME, authorize=permitted)
        self.assertEqual(result["profile_sources"], {"instagram_url": {IG: DIRECTORY}})
        self.assertEqual(self.get.call_count, 1)
        self.get.return_value = page(DIRECTORY, html * 2)
        duplicate = research_sources.directory(DIRECTORY, name=NAME, authorize=permitted)
        self.assertEqual((duplicate["status"], duplicate["profiles"]), ("CONFLICT", {}))
        revoked = research_sources.directory(DIRECTORY, name=NAME, authorize=Mock(side_effect=[True, False]))
        self.assertEqual((revoked["status"], revoked["profile_sources"]), ("REVOKED", {}))

    def test_artist_program_keeps_only_the_exact_artist_entry_and_its_channel(self):
        html = f"""<main><article class="artist"><h1>Fjordens kulturfond</h1>
            <a href="{IG}">Instagram</a><a href="https://facebook.com/arrangor">Facebook</a>
            </article><footer><a href="{FB}">Fjordens kulturfond</a></footer></main>"""
        self.get.return_value = page(DIRECTORY, html)
        result = research_sources.directory(DIRECTORY, name=NAME, authorize=permitted)
        self.assertEqual(result["profile_sources"], {"instagram_url": {IG: DIRECTORY}})
        self.get.return_value = page(DIRECTORY, html.replace(NAME, "Annen virksomhet", 1))
        self.assertFalse(research_sources.directory(DIRECTORY, name=NAME, authorize=permitted)["profiles"])

    def test_program_detail_requires_exact_visible_title_path_and_profile_in_one_wrapper(self):
        link = f'<a href="{IG}">Instagram</a>'
        title = f'<h1>{NAME}</h1>'
        strip = f'<div><div>{title}</div><div>{link}</div></div>'
        article = f'<article><header>{title}</header><div><div><ul><li>{link}</li></ul></div></div></article>'
        inline = f'<article>{title}{link}</article>'
        for branch, html in (("lineup-archive", strip), ("artister", article), ("artists", inline)):
            url = f"https://festival.example/{branch}/fjordens-kulturfond"
            with self.subTest(branch=branch):
                self.get.return_value = page(url, html)
                result = research_sources.directory(url, name=NAME, authorize=permitted)
                self.assertEqual(result["profile_sources"], {"instagram_url": {IG: url}})
                self.assertEqual(set(result["profiles"]), {"instagram_url"})
            for variant in (
                html.replace(NAME, NAME + " junior"), html + title, html[:-1],
                html.replace(title, f'<div hidden>{title}</div>'),
                f'<div style="opacity:0">{html}</div>', f'<nav>{html}</nav>', f'<footer>{html}</footer>',
                f'<section itemscope itemtype="https://schema.org/Person">{html}</section>',
                html.replace(link, f'<div typeof="Person">{link}</div>'),
                html.replace("<a ", '<a itemtype="https://schema.org/Person" '),
                html.replace(IG, "https://instagram.com/festival"),
                html.replace(IG, "https://instagram.com/fjordenskultur.fond"),
                html.replace(link, f'<a href="https://instagram.com/festival">{NAME}</a>'),
                html.replace(link, '<h2>Andre artister</h2>' + link),
                html.replace(link, f'<section>{link}</section>'),
                html.replace(link, "") + f'<div>{link}</div>',
                *[html.replace("<a ", f'<a {attr} ') for attr in (
                    'aria-hidden="true"', 'class="staff"', 'title="partner"', 'class="owner"', 'hidden')],
            ):
                with self.subTest(branch=branch, variant=variant):
                    self.get.return_value = page(url, variant)
                    self.assertFalse(research_sources.directory(url, name=NAME, authorize=permitted)["profiles"])
            wrong_urls = [url.replace("fjordens-kulturfond", "annen"), url.replace("festival", "fjordenskulturfond")]
            if html != inline:
                wrong_urls.append(url.replace(branch, "ansatte"))
            for wrong in wrong_urls:
                with self.subTest(wrong=wrong):
                    self.get.return_value = page(wrong, html)
                    self.assertFalse(research_sources.directory(wrong, name=NAME, authorize=permitted)["profiles"])
            self.get.return_value = page(url, f"<article>{title}{link}</article>")
            self.assertEqual(research_sources.directory(url, name=NAME, authorize=permitted)["profiles"],
                             {"instagram_url": [IG]})

    def test_root_language_redirect_needs_name_and_matching_branch(self):
        html = f"""<title>{NAME} | Forside</title><a href="/kontakt">Kontakt</a>
            <a href="/no/kontakt">Kontakt</a><a href="/no-annen/om">Om</a>"""
        result = self.collect(html, page(ROOT + "no/kontakt", f'<a href="{IG}">Instagram</a>'),
                              final=ROOT + "no")
        self.assertTrue(result["language_home"])
        self.assertTrue(self.get.call_args_list[0].kwargs["allow_norwegian_home"])
        self.assertEqual(result["profile_sources"]["instagram_url"], {IG: ROOT + "no/kontakt"})
        self.assertEqual(self.collect("<h1>Annen</h1>", final=ROOT + "no")["status"], "CONFLICT")
        self.assertEqual(self.collect(html, final=ROOT + "no/annen")["status"], "CONFLICT")
        self.assertEqual(self.collect(html, url=ROOT + "klubb", final=ROOT + "no")["status"], "CONFLICT")


class BusinessLinkTests(SimpleTestCase):
    def test_literal_relative_language_home_resolves_only_at_named_root(self):
        for path, target, enabled, accepted in (
                ("", "no", True, True), ("", "no/", True, True),
                ("", "no/", False, False), ("other/", "no/", True, False),
                ("", "./no/", True, False), ("", "../no", True, False),
                ("", "no/#x", True, False), ("", "no?query=1", True, False),
                ("", "//other.example/no", True, False), ("", "no/annet", True, False)):
            with self.subTest(path=path, target=target, enabled=enabled):
                factory = FakeConnectionFactory([FakeResponse(302, {"Location": target}),
                    FakeResponse(200, {"Content-Type": "text/html"}, b"<html>ok</html>")])
                def read():
                    return fetch_external_resource(ROOT + path, expected="html", max_redirects=1,
                        canonical_site_only=True, allow_norwegian_home=enabled,
                        resolver=lambda *_: ("93.184.216.34",), connection_factory=factory)
                if accepted:
                    self.assertEqual(read().final_url, ROOT + target)
                    self.assertEqual(len(factory.calls), 2)
                else:
                    with self.assertRaises(SecureImageFetchError):
                        read()
                    self.assertEqual(len(factory.calls), 1)

    def test_only_named_home_has_transport_opt_in(self):
        for target in ("/no", "/no/", "/no/other", "/other", "https://other.example/no", "/no?id=5", "/../no"):
            factory = FakeConnectionFactory([FakeResponse(302, {"Location":target}),
                                             FakeResponse(200, {"Content-Type":"text/html"}, b"<html>ok</html>")])
            def read():
                return fetch_external_resource(ROOT, expected="html", max_redirects=1,
                                               canonical_site_only=True, allow_norwegian_home=True,
                                               resolver=lambda *_: ("93.184.216.34",), connection_factory=factory)
            if target in ("/no", "/no/"):
                self.assertEqual(read().final_url, ROOT.rstrip("/") + target)
            else:
                with self.assertRaises(SecureImageFetchError):
                    read()
                self.assertEqual(len(factory.calls), 1)

    def test_numeric_id_case_legacy_names_and_unknown_parameters(self):
        for url in (FB + "&utm_medium=test", "https://m.facebook.com/pages/Fjord%C3%B8y/123456789/",
                    "https://facebook.com/123456789"):
            self.assertEqual(enrichment.profile_key(url), "https://facebook.com/123456789")
            value = enrichment.profile_url(url)
            self.assertEqual(review_choices.validated_value("facebook_url", value, kind="actor"), value)
        self.assertEqual(enrichment.profile_url(FB+"&fbclid=unused"), FB)
        self.assertNotEqual(enrichment.profile_key(YT), enrichment.profile_key(YT.lower()))
        for url in (FB+"&id=67890", IG+"?other=user", "https://instagram.com/artistfanpage",
                    "https://facebook.com/people/Test/123456", "https://facebook.com/group",
                    "https://facebook.com/posts/123456789", "https://linkedin.com/in/person",
                    "https://youtube.com/watch?v=xyz", "https://tiktok.com/@name/video/1"):
            self.assertFalse(enrichment.profile_url(url))

    def test_registry_classification_never_creates_a_matching_domain(self):
        raw = dict(organisasjonsnummer="123456785", navn=NAME, hjemmeside=FB, organisasjonsform={"kode":"AS"})
        candidate = editor_brreg._candidate(raw, "enheter", raw["organisasjonsnummer"])
        self.assertEqual(candidate["facebook_url"], FB)
        self.assertNotIn("website_url", candidate)
        _, result = enrichment.brreg_lookup("123456785", 0, fetch=lambda url, **_: page(url, json.dumps(raw)))
        self.assertEqual(result["registry"]["profiles"], {"facebook_url": FB})
        self.assertNotIn("official_website", result["values"])
        self.assertFalse(enrichment.website_host(FB))


@override_settings(**FLAGS)
class OfflineFixtureTests(SimpleTestCase):
    def test_simulated_transport_is_independent_of_enabled_live_services(self):
        from crm.services.import_v2 import research_automation as worker
        case = dict(ordinal=7, name=NAME, site="https://fkf.example.org/om-oss",
                    directories=["https://oversikt.example.org/kultur"], registry="")
        with patch.object(worker, "_paid", side_effect=AssertionError), \
             patch.object(enrichment, "brreg_lookup", side_effect=AssertionError), \
             patch.object(official_site, "_fetch_page", side_effect=AssertionError), \
             patch.object(research_sources, "_read", side_effect=AssertionError):
            research, site, directories, registry = worker._gather(case, "fixture", permitted)
            self.assertEqual(research[1]["category"]["provider"], "MODEL")
            self.assertEqual(site["profiles"]["instagram_url"], ["https://instagram.com/fkf"])
            self.assertEqual(directories[0]["profiles"]["facebook_url"], ["https://facebook.com/knsyntetisk7"])
            self.assertIsNone(registry)
            research, site, directories, _ = worker._gather(dict(case, site=""), "fixture", permitted)
            self.assertEqual((research, site), (("NONE", {}), {}))
            self.assertEqual(directories[0]["status"], "FOUND")
            for change in (dict(registry="123456785"), dict(site=ROOT), dict(directories=[DIRECTORY])):
                with self.assertRaises(PermissionError):
                    worker._gather(case | change, "fixture", permitted)
