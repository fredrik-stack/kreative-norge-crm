"""Synthetic HTML and transport only. No lookup of the test actors."""
import json
from unittest.mock import Mock

from django.test import SimpleTestCase

from crm.services.import_v2 import enrichment, site_search


class SourceProfilesTests(SimpleTestCase):
    def page(self, html):
        page = enrichment.OfficialPage("https://scene.example.org/om-oss")
        page.feed(html)
        page.close()
        return page

    def test_new_collection_rejects_personal_posts_events_and_sharing(self):
        paths = ("facebook.com/events/100", "facebook.com/groups/scene", "facebook.com/share.php",
                 "facebook.com/people", "instagram.com/p/id", "instagram.com/stories",
                 "instagram.com/scene/reels", "linkedin.com/in/person", "linkedin.com/posts/post",
                 "youtube.com/watch?v=clip", "youtube.com/shorts/clip", "tiktok.com/@scene/video/100")
        page = self.page("".join(f'<a href="https://{p}">Profil</a>' for p in paths))
        self.assertFalse(page.social)

    def test_distinguishes_profiles_from_partners_and_hidden_links(self):
        bad = '<a href="https://instagram.com/other">Instagram</a>'
        page = self.page(f'<aside>{bad}</aside><section class="festival-partners"><div>{bad}</div>{bad}</section>'
                         f'<nav hidden>{bad}</nav><div aria-hidden="true">{bad}</div>'
                         '<a href="https://facebook.com/other"><span>Vår sponsor</span></a>'
                         '<a href="https://facebook.com/arena"><img alt="Spillestedets Facebook"></a>'
                         '<footer><a href="https://instagram.com/scene/?ref=example">Instagram</a></footer>'
                         '<a href="https://www.facebook.com/scene">Egen Facebook</a>'
                         '<a href="https://youtube.com/@scene">Kanal</a>'
                         '<a href="https://linkedin.com/company/scene/">LinkedIn</a>'
                         '<a href="https://tiktok.com/@scene">TikTok</a>')
        self.assertEqual(page.social, {"https://instagram.com/scene/", "https://www.facebook.com/scene",
                                       "https://youtube.com/@scene", "https://linkedin.com/company/scene/",
                                       "https://tiktok.com/@scene"})

    def test_partner_heading_cannot_displace_own_icon_link(self):
        page = self.page('<section><h2>Våre <strong>samarbeidspartnere</strong></h2>'
                         '<div><a href="https://instagram.com/other">Profil</a></div></section>'
                         '<footer><a href="https://instagram.com/scene" aria-label="Instagram">'
                         '<svg aria-hidden="true"><path></path></svg></a></footer>')
        self.assertEqual(page.social, {"https://instagram.com/scene"})

    def test_nested_heading_does_not_end_outer_sponsor_list(self):
        for heading in ("<h3>Gull</h3>", "<section><h3>Partnere</h3></section>", "<div><h2>Andre</h2></div>"):
            with self.subTest(heading=heading):
                page = self.page(f'<section><h2>Sponsorer</h2>{heading}'
                                 '<a href="https://instagram.com/other">Instagram</a>'
                                 '<h2>Følg oss</h2><a href="https://instagram.com/scene">Instagram</a></section>')
                self.assertEqual(page.social, {"https://instagram.com/scene"})

    def test_hidden_links_are_not_decorative_icons(self):
        page = self.page('<div><h3>Sponsorer</h3><a href="https://instagram.com/other">Instagram</a>'
                         '<h3>Følg oss</h3><a href="https://instagram.com/scene"><span hidden>Ikon</span></a></div>'
                         '<a hidden href="https://instagram.com/hidden">Skjult</a>')
        self.assertEqual(page.social, {"https://instagram.com/scene"})

    def test_excerpt_and_contact_path_are_not_taken_from_sponsor(self):
        page = self.page('<section class="sponsor"><p>Partneren er et kulturhus med et helt eget lokalt konsertprogram.</p>'
                         '<a href="/kontakt">Kontakt</a></section>'
                         '<p>Scenen er et kulturhus med helårsprogram for barn og voksne.</p>')
        self.assertTrue(page.excerpt.startswith("Scenen"))
        self.assertFalse(page.links)

    def test_social_leads_ignore_events_and_posts_before_display(self):
        fake = Mock(return_value=(200, "application/json", json.dumps({"web": {"results": [
            {"url": "https://facebook.com/events/100"}, {"url": "https://instagram.com/p/post"},
            {"url": "https://instagram.com/scene/?ref=unused"}]}}).encode()))
        status, hits = site_search._lookup("Prøvescene", fake, "SOCIAL")
        self.assertEqual(status, "FOUND")
        self.assertEqual([d["url"] for d in hits], ["https://instagram.com/scene/"])
        fake.assert_called_once()
