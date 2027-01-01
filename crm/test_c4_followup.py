"""Synthetic member cards and bounded follow-up decisions, no external transport."""
import os
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from crm.services.import_v2 import (official_site, research_adaptive as adaptive, research_build,
                                    research_discovery, research_package, research_sources)
from crm.test_import_research_sources import FLAGS, page
from crm.test_import_c2_discovery import NAME, IG, FB, lead

LIST = "https://katalog.example/klubber"
MEMBER = f'<div class="member"><h3>{NAME}</h3><p><a href="{IG}">Instagram</a></p></div>'


@override_settings(**FLAGS)
class DirectoryChecks(SimpleTestCase):
    def check(self, body):
        with patch.object(official_site, "_fetch_page", return_value=page(LIST, body)):
            source = research_sources.directory(LIST, authorize=lambda:True, name=NAME)
        actor = research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
            research=("NONE", {}), official={}, registry={}, directories=[source], private=set(), tags=[])
        return research_package._actor(actor, {0:NAME}, set())["fields"]

    def test_no_implicit_domain_or_new_route(self):
        for host, path in (("", "klubber"), ("andre.example", "klubber"), ("katalog.example", "filmklubber")):
            with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=host):
                self.assertFalse(list(research_discovery._catalogues(
                    NAME, {"instagram_url":lead(IG, "https://katalog.example/"+path)}, set())))

    def test_named_member_between_neighbours_without_site(self):
        neighbour = f'<div class="member"><h3>{NAME} Nord</h3><a href="{FB}">Facebook</a></div>'
        footer = f'<footer><a href="{FB}">Facebook</a></footer>'
        fields = self.check("<main>"+neighbour+MEMBER+neighbour+footer+"</main>")
        self.assertEqual(set(fields), {"instagram_url"})
        self.assertTrue(fields["instagram_url"]["confirm"])
        self.assertEqual(fields["instagram_url"]["value"], IG)
        self.assertEqual(fields["instagram_url"]["urls"], [LIST])
        self.assertFalse(self.check(MEMBER+MEMBER))

    def test_shared_target_and_conflicting_title_are_not_choices(self):
        for duplicate in ('<div class="member"><h3>Vest klubb</h3>'
                          '<a href="https://www.instagram.com/nabo/">Vest klubb</a></div>',
                          '<footer><a href="https://instagram.com/nabo">Instagram</a></footer>', ''):
            title = '' if duplicate else 'title="Forbundets konto"'
            own = (f'<div class="member"><h3>{NAME}</h3><a href="{IG}">Instagram</a>'
                   f'<a href="https://instagram.com/nabo" {title}>{NAME}</a></div>')
            for html in (own + duplicate, duplicate + own):
                with self.subTest(html=html):
                    field = self.check(html)["instagram_url"]
                    self.assertEqual(field["value"], IG)
                    self.assertNotIn("options", field)

    def test_no_cross_entry_or_parent_links(self):
        for body in (f'<a href="{IG}">Forbundets konto</a>',
                     f'<div class="member"><a href="{IG}">Instagram</a></div>',
                     f'<footer><a href="{IG}">Instagram</a></footer>',
                     f'<a href="https://instagram.com/privat.konto">{NAME}</a>',
                     f'<a href="{IG}/p/abc">Instagram</a>', f'<a href="{IG}">Personlig</a>'):
            with self.subTest(body=body):
                self.assertFalse(self.check(f"<article><h2>{NAME}</h2>{body}</article>"))

    def test_two_individually_attributed_choices_in_one_entry(self):
        other = "https://instagram.com/kulturhusetvest"
        links = "".join(f'<a href="{url}">{NAME}</a>' for url in (IG, other, IG))
        fields = self.check(f"<article><h2>{NAME}</h2>{links}</article>")
        self.assertEqual({x["value"] for x in fields["instagram_url"]["options"]}, {IG,other})
        self.assertTrue(fields["instagram_url"]["confirm"])


class FollowupChecks(SimpleTestCase):
    def test_no_unverifiable_retry_or_directory_without_room(self):
        gaps = dict.fromkeys(adaptive.MEASURE, "REJECTED_LOCALLY")
        gaps.update(website="NOT_FOUND", instagram_url="NOT_FOUND")
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=""):
            self.assertIsNone(adaptive.choose("NONE", gaps, {}, {}, set()))
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"):
            self.assertIsNone(adaptive.choose("LEADS", gaps, {}, {}, {"website"}, listing_slots=0))

    def test_third_round_needs_a_checkable_path(self):
        gaps = dict.fromkeys(adaptive.MEASURE, "VERIFIED")
        gaps.update(description="REJECTED_LOCALLY", instagram_url="NOT_FOUND")
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"):
            self.assertEqual(adaptive.choose("LEADS", gaps, {}, {}, {"channels"}).strategy,"directory")
            gaps.update(instagram_url="EDITOR_CHOICE")
            self.assertIsNone(adaptive.choose("LEADS", gaps, {}, {}, {"channels"}))

    @override_settings(**FLAGS)
    def test_simulated_serial_wait_and_no_value_second_round(self):
        from crm.services import editor_brreg
        from crm.test_import_c2_adaptive import HOME, HTML
        from crm.test_import_c2_discovery import CASE, ROOT, results

        elapsed, seen, ready = 0, [], []
        def observe(index, focus, status, actor, *unused):
            if actor["fields"]:
                seen.append(elapsed)

        def call(index, focus):
            nonlocal elapsed
            elapsed += (8, 5, 4)[index]
            return "LEADS", replies[index]

        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=""), \
             patch.object(editor_brreg, "_read", side_effect=[results(),results(units=True)]*2), \
             patch.object(official_site,"_fetch_page",return_value=page(ROOT,HTML)):
            for replies in ([HOME, {"instagram_url":lead(IG)}], [HOME, HOME]):
                adaptive.investigate(dict(CASE, rounds=3),lambda:True,set(),[],call,observe=observe)
                ready.append(elapsed)
        self.assertEqual(seen, [8, 13, 21, 26])
        self.assertEqual(ready, [13, 26])

    @override_settings(**FLAGS)
    def test_fresh_social_citation_can_point_to_same_permitted_about_path(self):
        from crm.services import editor_brreg
        from crm.test_import_c2_discovery import CASE, ROOT, results
        from crm.test_import_c2_adaptive import HOME, HTML
        about = ROOT+"om-oss"
        fetched = [page(ROOT,HTML),page(about,f'<a href="{IG}">Instagram</a>')]
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=""), \
             patch.object(editor_brreg, "_read", side_effect=[results(), results(units=True)]), \
             patch.object(official_site,"_fetch_page", side_effect=fetched) as web:
            replies = [HOME, {"instagram_url":lead(IG,ROOT+"private",about)}, {}]
            actor = adaptive.investigate(dict(CASE, rounds=3),lambda:True,set(),[],
                                         lambda i,f:("LEADS",replies[i]))
            self.assertEqual([c.args[0] for c in web.call_args_list],[ROOT,about])
            self.assertEqual(actor["fields"]["instagram_url"]["urls"],[about])

    @override_settings(**FLAGS)
    def test_single_member_options_survive_worker_memory(self):
        from crm.services import editor_brreg
        from crm.test_import_c2_discovery import CASE, results
        other = "https://instagram.com/kulturhusetvest"
        profiles = "".join(f'<a href="{url}">{NAME}</a>' for url in (IG,other))
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"), \
             patch.object(editor_brreg, "_read", side_effect=[results(), results(units=True)]), \
             patch.object(official_site,"_fetch_page",return_value=page(LIST,
                 f"<article><h2>{NAME}</h2>{profiles}</article>")) as web:
            actor = adaptive.investigate(dict(CASE, rounds=1),lambda:True,set(),[],
                                         lambda i,f:("LEADS",{"instagram_url":lead(IG,LIST)}))
            self.assertEqual(web.call_count,1)
            actor.pop("discovery")
            actor.pop("language_home")
            fields = research_package._actor(actor,{0:NAME},set())["fields"]
            self.assertEqual({o["value"] for o in fields["instagram_url"]["options"]},{IG,other})


@override_settings(**FLAGS)
class FreshPathTests(SimpleTestCase):
    def simulate(self, body, about, replies):
        from crm.services import editor_brreg
        from crm.test_import_c2_discovery import CASE, ROOT, results
        from crm.test_import_c2_adaptive import HTML
        self.calls = []

        def ask(index, focus):
            self.calls.append(focus.strategy if focus else "baseline")
            return "LEADS", replies[index] if index < len(replies) else {}

        pages = [page(ROOT, HTML+body), page(ROOT+"om-oss", about)]
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS=""), \
             patch.object(editor_brreg, "_read", side_effect=[results(), results(units=True)]), \
             patch.object(official_site,"_fetch_page",side_effect=pages):
            return adaptive.investigate(dict(CASE, rounds=3), lambda:True, set(), [], ask)

    def test_no_uncheckable_channels_or_categories_after_about(self):
        from crm.test_import_c2_adaptive import GOOD, HOME
        text = f"<p>{NAME} viser kunsten i to store saler.</p>"
        self.simulate('<a href="/om-oss">Om oss</a>', text, [dict(HOME, description=GOOD["description"])])
        self.assertEqual(self.calls, ["baseline"])

    def test_category_citation_requires_first_party_about_evidence(self):
        from crm.test_import_c2_adaptive import GOOD, HOME, SOCIAL
        from crm.test_import_c2_discovery import ROOT
        text = f"<p>{NAME} viser kunsten i to store saler.</p>"
        actor = self.simulate(SOCIAL + text, "<p>Vi arrangerer konserter.</p>",
                              [dict(HOME, description=GOOD["description"]),
                               {"category":lead("musikk",ROOT+"om-oss")}])
        self.assertEqual(self.calls, ["baseline","activity"])
        self.assertEqual(actor["fields"]["category"]["urls"], [ROOT+"om-oss"])
