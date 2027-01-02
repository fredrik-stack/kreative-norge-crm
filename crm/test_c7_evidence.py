"""C7 negative and paired controls. No outbound calls or personal fixtures."""
import os
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from crm.services import editor_brreg
from crm.services.import_v2 import research_trace as trace
from crm.services.images.fetch import SecureImageFetchError
from crm.services.import_v2 import (official_site, research_adaptive as adaptive,
                                    research_discovery as discovery, research_package)
from crm.test_import_c2_discovery import CASE, FLAGS, ITEM, lead, page, results

NAME = "Fjordgløtt"
HOME = "https://fjordglott.example/"
LIST = "https://katalog.example/klubber"
FB = "https://facebook.com/fjordglott"
IG = "https://instagram.com/fjordglott"
BOX = "post@fjordglott.example"
SITE = dict(website=lead(HOME, HOME))


def html(title=NAME, h1=NAME):
    return (f"<html><head><title>{title}</title></head><body><h1>{h1}</h1>"
            f"<section><h2>Kontakt {NAME}</h2><p>{BOX}</p></section></body></html>")


@override_settings(**FLAGS)
class Evidence(SimpleTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"))
        self.register = self.enterContext(patch.object(editor_brreg, "_read"))
        self.web = self.enterContext(patch.object(official_site, "_fetch_page"))

    def collect(self, responses, replies=(SITE,), records=()):
        self.register.side_effect = [results(*records), results(units=True)]
        self.web.reset_mock()
        self.web.side_effect = responses
        self.steps = []
        self.ask = Mock(side_effect=[("LEADS", v) if v else ("NONE", {}) for v in replies])
        actor = adaptive.investigate(dict(CASE, name=NAME, rounds=len(replies)), lambda: True, set(), [], self.ask,
                                     observe=lambda *step: self.steps.append(step))
        actor.pop("discovery")
        actor.pop("language_home")
        return research_package._actor(actor, {0:NAME}, set())["fields"]

    def test_typography(self):
        for title in (NAME, NAME+" – Musikk ved havet", NAME+": Musikk ved havet"):
            with self.subTest(title=title):
                fields = self.collect([page(HOME, html(title))])
                self.assertEqual(fields["website"]["value"], HOME)
                self.assertEqual(fields["email"]["value"], BOX)

    def test_neutral_or_slogan_requires_corroboration_and_no_other_owner(self):
        meta = f'<meta property="og:site_name" content="{NAME}">'
        for title in ("Forside", "Musikk ved havet"):
            with self.subTest(title=title):
                self.assertFalse(self.collect([page(HOME, html(title, "Program"))]))
                self.assertFalse(self.collect([page(HOME, html(title))]))
                self.assertIn("email", self.collect([page(HOME, meta+html(title))]))
        for body in (html("Annet Kulturhus"), html(NAME+": Annet Kulturhus"),
                     html(NAME+": Avdeling Nord"), html(NAME+" ENK"), html(NAME, "Kontakt Annet Kulturhus"),
                     '<meta property="og:site_name" content="Nabo">'+html()):
            with self.subTest(body=body):
                self.assertFalse(self.collect([page(HOME, meta+body)]))

    def test_bad_subpage_never_overrides_home_and_never_fetched(self):
        pair = dict(name=lead(NAME, HOME), brand=lead(NAME, HOME+"no/"))
        hint = lead(HOME+"om-oss", HOME+"om-oss")
        for inputs in (pair, dict(pair, website=hint)):
            fields = self.collect([page(HOME, html())], [inputs])
            self.assertIn("email", fields)
            self.assertEqual([c.args[0] for c in self.web.call_args_list], [HOME])
        for value in (HOME+"ansatte", HOME+"om-oss?x=y", "https://annen.example/om-oss"):
            self.assertFalse(self.collect([], [dict(pair, website=lead(value, value))]))
            self.web.assert_not_called()
        self.assertFalse(self.collect([], [dict(name=pair["name"], website=hint)]))
        self.assertFalse(self.collect([page(HOME, html("Annet Kulturhus"))], [pair]))

    def test_contact_role_in_exact_domain_only(self):
        url = HOME+"kontakt-oss/"
        address = "kontoret@fjordglott.example"
        anchor = f'<a href="mailto:{address}">{address}</a>'
        home = f'<title>{NAME}</title><a href="{url}">Kontakt oss</a>'
        for body, accepted in ((anchor, True), ('<section class="staff">'+anchor+'</section>', False),
                               (anchor.replace("fjordglott.", "andre."), False),
                               (anchor.replace("kontoret", "post", 1), False)):
            with self.subTest(body=body):
                fields = self.collect([page(HOME, home), page(url, f"<title>Kontakt – {NAME}</title>"+body)])
                self.assertEqual("email" in fields, accepted)

    def test_profile_gap_with_and_without_home(self):
        for with_site in (True, False):
            actor = dict(fields=dict(instagram_url={}), discovery=dict(place=True), abstentions={})
            if with_site:
                actor["fields"]["website"] = {}
            registry = dict(selected={"kind":"enhet"})
            for leads in ({}, dict(facebook_url=lead(FB, HOME))):
                gaps = adaptive.gaps(leads, actor, {}, registry, 1)
                focus = adaptive.choose("LEADS", gaps, leads, registry, set() if with_site else {"website"},
                                        listing_slots=2, about_open=False)
                self.assertIsNotNone(focus)
                self.assertEqual(focus.strategy, "directory")
                self.assertIn("facebook_url", focus.missing)
                self.assertNotIn(FB, focus.instruction())
                self.assertIsNone(adaptive.choose("LEADS", gaps, leads, registry, {"website","directory"},
                                                  listing_slots=2, about_open=False))

    def test_directory_after_unverified_hint_proves_its_own_numeric_id(self):
        wrong = lead(FB, HOME)
        link = "https://www.facebook.com/profile.php?id=123456789"
        listing = f'<div class="member"><h3>{NAME}</h3><a href="{link}">{NAME}</a></div>'
        site = html()+f'<a href="{IG}">Instagram</a>'
        fields = self.collect([page(HOME, site), page(LIST, listing)],
                              [dict(SITE, facebook_url=wrong), dict(facebook_url=lead(FB, LIST))])
        self.assertEqual(self.ask.call_count, 2)
        self.assertEqual(fields["instagram_url"]["provider"], "OFFICIAL")
        self.assertEqual(fields["facebook_url"]["value"], link)
        self.assertTrue(fields["facebook_url"]["confirm"])
        self.assertEqual(fields["facebook_url"]["urls"], [LIST])

    def test_secondary_failure_preserves_home_and_stops_followup(self):
        for error in (TimeoutError(), SecureImageFetchError("response_too_large", ""),
                      SecureImageFetchError("http_error", "", http_status=429)):
            responses = [page(HOME, html()+'<a href="/kontakt">Kontakt</a>'), error]
            fields = self.collect(responses, [SITE, SITE])
            self.assertEqual(fields["email"]["value"], BOX)
            self.assertEqual(self.web.call_count, 2)
            self.assertEqual(self.ask.call_count, 1)

    def test_counters_are_scoped_and_only_enumerate_decisions(self):
        original = self.collect([page(HOME, html())])
        with trace.capture() as counts:
            self.assertEqual(original, self.collect([page(HOME, html())]))
            trace.mark(NAME, "website", "found")
            trace.mark("home", BOX, "found")
            trace.mark("child", "email", HOME)
            self.assertEqual(counts["site.website.attempt"], self.web.call_count)
            self.assertEqual(counts["main.org_number.empty"], 1)
            self.assertEqual(counts["unit.org_number.empty"], 1)
            self.assertEqual(counts["home.identity.confirmed"], 1)
            self.assertEqual(counts["home.email.found"], 1)
            self.assertEqual(counts["package.email.available"], 1)
            summary = str(trace.drain())
            self.assertFalse(counts)
            for value in (HOME, BOX, NAME, IG):
                self.assertNotIn(value, summary)
        self.assertFalse(trace.drain())

    def test_first_loss_distinct_from_its_consequence(self):
        for response, expected in [
            (SecureImageFetchError("response_too_large", ""), "site.website.large"),
            (SecureImageFetchError("https_downgrade", ""), "site.website.downgrade"),
            (SecureImageFetchError("invalid_redirect", ""), "site.website.redirect"),
            (SecureImageFetchError("http_error", "", http_status=404), "site.website.not_found"),
            (SecureImageFetchError("http_error", "", http_status=429), "site.website.rate"),
            (OSError(), "site.website.network"),
            (TimeoutError(), "site.website.timeout"),
            (page(HOME, html("Annet Kulturhus")), "home.identity.conflict"),
            (page(HOME, html("Forside", "Program")), "home.identity.unproven"),
        ]:
            with self.subTest(expected=expected), trace.capture() as counts:
                self.assertFalse(self.collect([response]))
                self.assertEqual(counts[expected], 1)
                self.assertEqual(counts["site.email.unavailable"], 1)
                self.assertFalse(counts["home.email.absent"])
        with trace.capture() as counts:
            self.collect([page(HOME, f"<title>{NAME}</title>")])
            self.assertTrue(counts["home.email.absent"])
            self.assertTrue(counts["home.email.no_contact"])
            self.assertFalse(counts["site.email.unavailable"])

    def test_second_member_source_without_home_empty_reply_preserves_choice(self):
        record = dict(ITEM, navn=NAME)
        member = f'<article><h2>{NAME}</h2><a href="{IG}">Instagram</a></article>'
        initial = dict(instagram_url=lead(IG, LIST), facebook_url=lead(FB, HOME))
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example,klubber.example"):
            fields = self.collect([page(LIST, member)], [initial, None], [record])
            self.assertEqual(self.steps[1][1].strategy, "directory")
            self.assertTrue(fields["instagram_url"]["confirm"])
            self.assertNotIn("facebook_url", fields)
            self.assertNotIn("website", fields)
            self.assertEqual(self.web.call_count, 1)

    def test_stops_when_only_weak_unsafe_or_exhausted_hint_remains(self):
        site = html() + f'<a href="{IG}">Instagram</a>'
        for link in ("https://facebook.com/privat.person", "https://facebook.com/annenklubb",
                     "https://facebook.com/people/person", "https://facebook.com/12345678"):
            with self.subTest(link=link):
                self.collect([page(HOME, site)], [dict(SITE, facebook_url=lead(link, HOME)), None])
                self.assertEqual(self.ask.call_count, 1)
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=""):
            self.collect([page(HOME, site)], [dict(SITE, facebook_url=lead(FB, HOME)), None])
            self.assertEqual(self.ask.call_count, 1)
        self.assertFalse(self.collect([page(HOME, f"<h1>{NAME}</h1>")]))

    def test_contact_conflict_does_not_remove_verified_home(self):
        url = HOME+"kontakt/"
        site = html()+f'<a href="{url}">Kontakt</a>'
        fields = self.collect([page(HOME, site), page(url, html("Annet Kulturhus"))], [SITE, None])
        self.assertEqual(fields["website"]["value"], HOME)
        self.assertEqual(fields["email"]["value"], BOX)
        self.assertEqual(self.ask.call_count, 1)

    def test_other_channel_owner_cannot_trigger_a_lookup(self):
        site = html()+f'<a href="{IG}">Instagram</a><a href="{FB}">Annen klubb</a>'
        fields = self.collect([page(HOME, site)], [dict(SITE, facebook_url=lead(FB, HOME)), None])
        self.assertEqual(self.ask.call_count, 1)
        self.assertNotIn("facebook_url", fields)
        self.assertIn("instagram_url", fields)

    def test_branch_and_bare_heading_are_not_home_evidence(self):
        for title in (NAME, NAME+": Musikk ved havet", NAME+" – Musikk ved havet"):
            for label in (NAME+" – Avdeling Nord", NAME+" avdeling Sør", NAME+" – Filial Vest"):
                self.assertNotIn("website", self.collect([page(HOME, html(title, label))]))
        first = f'<h1>{NAME}</h1><a href="/kontakt">Kontakt</a>'
        self.assertNotIn("website", self.collect([page(HOME, first), page(HOME+"kontakt", "")]))

    def test_diagnostics_do_not_mistake_navigation_for_mail(self):
        for body, code in (('<a href="/kontakt">Kontakt</a>', None),
                           ('post@annen.example', "wrong_owner"),
                           (f'<a href="mailto:{BOX}">info@fjordglott.example</a>', "disagree")):
            with trace.capture() as counts:
                self.collect([page(HOME, f"<title>{NAME}</title>"+body), page(HOME+"kontakt", "")])
                self.assertEqual([k for k in counts if k.startswith("site.email.")],
                                 [] if code is None else ["site.email."+code])

    def test_registry_conflict_precedes_absence_of_place(self):
        from crm.test_import_c3_privacy import RegistryProof
        with trace.capture() as counts:
            self.assertTrue(RegistryProof().resolve(dict(ITEM, organisasjonsform={"kode":"ENK"}))["conflict"])
            self.assertEqual(counts["main.identity.conflict"], 1)
            self.assertNotIn("register.place.absent", counts)

    def test_member_link_for_neighbour_is_not_an_unproven_hint(self):
        owner = f'<article><h2>{NAME}</h2><a href="{IG}">Instagram</a></article>'
        leads = dict(instagram_url=lead(IG, LIST), facebook_url=lead(FB, LIST))
        record = dict(ITEM, navn=NAME)
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example,klubber.example"):
            for slug, calls in (("fjordglott", 1), ("annenklubb", 2)):
                neighbour = f'<article><h2>Annen klubb</h2><a href="https://www.facebook.com/{slug}/">Facebook</a></article>'
                fields = self.collect([page(LIST, owner+neighbour)], [leads, None], [record])
                self.assertEqual(self.ask.call_count, calls)
                self.assertEqual(fields["instagram_url"]["provider"], "DIRECTORY")
                self.assertNotIn("facebook_url", fields)

    def test_alias_must_name_the_whole_actor(self):
        for prefix, valid in (("", True), ("Vest", False), ("I går sa ", False)):
            body = f"<h1>{NAME}</h1><p>{prefix}{NAME} bruker markedsnavnet Jazzlyd.</p>"
            self.assertEqual("website" in self.collect([page(HOME, body)]), valid)
