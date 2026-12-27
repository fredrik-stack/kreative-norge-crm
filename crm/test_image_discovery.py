from unittest.mock import patch

from django.test import SimpleTestCase

from crm.services.images.brave import BraveImageResult, rank_for_actor
from crm.services.images.discovery import classify, website_candidates
from crm.services.images.fetch import SecureFetchResult
from crm.services.import_v2.image_discovery import official_image_lookup


class DiscoverySelectionTests(SimpleTestCase):
    page = "https://synthetic.example/"

    def test_prefer_identity_and_photo_before_limit_and_preserve_wide_logo(self):
        html = b"""
            <head><meta property="og:image" content="/concert.jpg"></head>
            <section class="partners"><img src="/bank-logo.png"></section>
            <div class="sponsor"><img src="/logo.png"></div>
            <img src="/icons/share.png">
            <img src="/concert.jpg">
            <img src="/first.png"><img src="/second.png"><img src="/third.png"><img src="/fourth.png">
            <img src="/fifth.png"><img src="/sixth.png">
            <header><a class="custom-logo"><picture>
                <source srcset="/wordmark-120x30.png 120w, /wordmark.png 1200w">
                <img src="/wordmark-120x30.png" alt="Synthetic" width="280" height="36">
            </picture></a></header>
        """
        ranked, _ = website_candidates(self.page, html, "Synthetic")
        self.assertEqual([classify(item) for item in ranked[:2]], ["logo", "photo"])
        self.assertIn("wordmark", ranked[0].url)
        self.assertEqual(ranked[1].url, self.page + "concert.jpg")
        self.assertEqual(len(ranked), 6)
        self.assertFalse(any("bank" in item.url or "icons" in item.url or "/logo.png" in item.url for item in ranked))
        self.assertEqual(sum("wordmark" in item.url for item in ranked), 1)
        with patch("crm.services.images.fetch.fetch_external_resource", return_value=SecureFetchResult(
            self.page, self.page, "text/html", html, 0,
        )) as fetch:
            hits = official_image_lookup(self.page, "Synthetic")
        fetch.assert_called_once()
        self.assertEqual([hit["url"] for hit in hits], [item.url for item in ranked])
        self.assertEqual(hits[0]["source_type"], "website_image")

    def test_structured_logo_background_and_lazy_without_platform_or_unsafe_refs(self):
        html = b"""
            <script type="application/ld+json">{"@graph":[{"logo":{"url":"/identity.webp"}}]}</script>
            <script type="application/ld+json">{"logo": 43}</script>
            <script type="application/ld+json">{"logo": invalid}</script>
            <img src="/logo.svg"><img src="/facebook-logo.png"><img src="/sponsor-hero.jpg">
            <img data-src="//localhost/icon"><img data-src="data:image/gif,abc">
            <img src="https://[bad"><img src="/secret.png?token=bad">
            <img data-lazy-src="/photo.jpg" src="/placeholder.png">
            <div class="hero" style="background-image: url('/stage.jpg')"></div>
        """
        ranked, has_svg = website_candidates(self.page, html)
        self.assertTrue(has_svg)
        self.assertEqual(classify(ranked[0]), "logo")
        self.assertEqual({item.url for item in ranked}, {self.page + name for name in ("identity.webp", "photo.jpg", "stage.jpg")})

    def test_proxy_retains_unique_assets_while_deduplicating_exact_urls(self):
        ranked, _ = website_candidates(self.page, b"""
            <header><img alt="logo" src="/media?id=logo"></header>
            <img src="/media?id=concert"><img src="/media?id=concert">
        """)
        self.assertEqual([item.url for item in ranked], [self.page + "media?id=logo", self.page + "media?id=concert"])

    def test_brave_honours_actor_and_kind_before_truncation(self):
        def result(index, title):
            return BraveImageResult(self.page + f"{index}.jpg", None, self.page, "synthetic.example", title, "", 800, 600, index)
        hits = [result(i, "Other event") for i in range(12)]
        hits.extend([result(12, "Synthetic sponsorlogo"), result(13, "Synthetic logo"), result(14, "Synthetic concert")])
        ranked = rank_for_actor(hits, "Synthetic")
        self.assertEqual([item.provider_index for item in ranked[:2]], [13, 14])
        self.assertNotIn(hits[12], ranked)

    def test_unrelated_club_cannot_claim_a_logo_slot_and_weak_photos_stay_uncertain(self):
        from crm.services.images.brave import suggestion
        def hit(index, title, path):
            return BraveImageResult("https://media.example/" + path, None, None, "media.example", title, "", 900, 600, index)
        name = "Fjordvik Jazzklubb"
        other = hit(0, "Dalvik Jazz-klubb logo", "logo.jpg")
        weak = hit(1, "Festival med jazzband", "stage.jpg")
        photo = hit(2, "Fjordvik jazz-klubb", "stage2.jpg")
        logo = hit(3, "Profil", "fjordvik-jazzklubb-logo.png")
        ranked = rank_for_actor([other, weak, photo, logo], name)
        self.assertEqual(ranked[:2], (logo, photo))
        self.assertIsNone(suggestion(weak, name))
        self.assertIsNone(suggestion(other, name))
        self.assertEqual(suggestion(logo, name), "logo")
        self.assertEqual(suggestion(photo, name), "photo")
        self.assertNotIn(other, ranked)
        from dataclasses import replace
        self.assertEqual(rank_for_actor([
            hit(4, "Vestfjordvik Jazzklubb logo", "regional.jpg"),
            replace(logo, source_page_url="https://festival.example/partners/fjordvik-jazzklubb"),
        ], name), ())
        self.assertEqual(rank_for_actor([other, weak], name), (weak,))

    def test_query_variations_do_not_duplicate_assets_or_demote_a_known_site(self):
        from crm.services.images.brave import suggestion
        def hit(index, path):
            return BraveImageResult("https://demo.example/" + path, None, None, "demo.example", None, "", 900, 600, index)
        logo = hit(0, "logo.png")
        ranked = rank_for_actor([logo, hit(1,"logo-160x160.png"), hit(2, "scenery.jpg")], "Test Actor", "www.demo.example")
        self.assertEqual(len(ranked), 2)
        self.assertEqual(suggestion(logo, "Test Actor", "www.demo.example"), "logo")

    def test_nonpublic_place_text_is_never_a_default_query_term(self):
        from crm.models import Organization
        from crm.services.images.brave import search_municipalities, prepare_search_query
        for pk in (None, 123):
            org = Organization(id=pk, name="Test Actor", sharing_domain_id=3, municipalities="Only private")
            self.assertEqual(search_municipalities(org), ())
            self.assertEqual(prepare_search_query(org, query="Test Actor").query, "Test Actor")
