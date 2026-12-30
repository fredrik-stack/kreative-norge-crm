"""Offline regression checks for new Import image suggestions."""
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from crm.services.images import brave, discovery
from crm.services.import_v2 import image_discovery as lookup


class CampaignImageTests(SimpleTestCase):
    page = "https://scene.example.org/"

    def official(self, *names):
        body = "".join(f'<img alt="{n}" src="/{i}.png">' for i, n in enumerate(names)).encode()
        with patch.object(lookup.fetch, "fetch_external_resource",
                          return_value=SimpleNamespace(final_url=self.page, body=body)) as get:
            found = lookup.official_image_lookup(self.page, "Prøvescenen")
        get.assert_called_once()
        return found

    def test_official_campaign_is_not_a_logo_when_no_other_logo_exists(self):
        hits = self.official("Kampanje-logo 2021", "Pressebilde", "Sponsorlogo")
        self.assertEqual([h["suggested_kind"] for h in hits], ["photo", None])
        self.assertEqual(hits[0]["url"], self.page + "1.png")
        # Keep a lead available for manual inspection, without triggering a new search.
        self.assertEqual(self.official("Kampanjelogo")[0]["suggested_kind"], None)

    def test_permanent_identity_and_photo_precede_competing_graphics(self):
        hits = self.official("Plakat", "Line-up", "Flyer", "Campaign logo", "Festivalplakat",
                             "Konsertplakat", "Kampanjebilde", "Fast logo", "Pressefoto")
        self.assertEqual([(h["url"], h["suggested_kind"]) for h in hits[:2]],
                         [(self.page + "7.png", "logo"), (self.page + "8.png", "photo")])
        self.assertEqual(len(hits), discovery.LIMIT)
        self.assertTrue(all(h["suggested_kind"] is None for h in hits[2:]))

    def test_brave_simulation_preserves_editor_and_demotes_campaign_in_import(self):
        items = tuple(brave.BraveImageResult(self.page+f"{i}.png", None, None, "scene.example.org",
                      "Prøvescenen "+title, "", 800, 600, i)
                      for i, title in enumerate(["Kampanjelogo", "Pressefoto", "Sponsorlogo"]))
        self.assertEqual(brave.rank_for_actor(items, "Prøvescenen"), items[:2])
        self.assertEqual(brave.suggestion(items[0], "Prøvescenen"), "logo")
        with patch.object(lookup, "get_user_model") as account, patch.object(brave, "brave_user_allowed", return_value=True), \
             patch.object(brave, "search_brave_images", return_value=items) as get:
            hits = lookup.brave_image_lookup("Prøvescenen", 1)
        account.assert_called_once()
        get.assert_called_once()
        self.assertEqual([h["suggested_kind"] for h in hits], ["photo", None])

    def test_ordinary_year_in_upload_path_does_not_make_logo_a_campaign(self):
        html = b'<img src="/uploads/2025/logo.jpg"><img src="/kampanje/logo.jpg">'
        ordinary = discovery.website_candidates(self.page, html)[0]
        self.assertEqual([discovery.classify(i) for i in ordinary], ["logo","logo"])
        with patch.object(lookup.fetch, "fetch_external_resource",
                          return_value=SimpleNamespace(final_url=self.page, body=html)):
            self.assertEqual([h["suggested_kind"] for h in lookup.official_image_lookup(self.page)], ["logo",None])

    def test_open_graph_cannot_hide_a_campaign_label_on_the_same_responsive_image(self):
        for suffix in ("", "-300x200"):
            html = (f'<meta property="og:image" content="/a{suffix}.jpg">'
                    '<img src="/a.jpg" alt="Kampanjeplakat"><img src="/b.jpg" alt="Pressefoto">')
            with patch.object(lookup.fetch, "fetch_external_resource",
                              return_value=SimpleNamespace(final_url=self.page, body=html.encode())):
                hits = lookup.official_image_lookup(self.page)
            self.assertEqual([(h["suggested_kind"]) for h in hits], ["photo", None])
            self.assertEqual(hits[0]["url"], self.page+"b.jpg")

    def test_provider_duplicate_keeps_first_url_but_never_hides_campaign(self):
        import json
        from django.test import override_settings
        for suffix in ("", "-300x200"):
            rows = [dict(title="Prøvescenen "+label, properties={"url": self.page+file})
                    for label, file in [("Pressefoto", "a.jpg"), ("Kampanje", f"a{suffix}.jpg"),
                                        ("Pressefoto", "b.jpg")]]
            with override_settings(BRAVE_IMAGE_SEARCH_API_KEY="synthetic"):
                items = brave._search_brave_images("Prøvescenen", transport=lambda *_: (
                    200, "application/json", json.dumps(dict(results=rows)).encode()))
            self.assertEqual(brave.rank_for_actor(items, "Prøvescenen")[0].provider_index, 0)
            ranked = brave.rank_for_actor(items, "Prøvescenen", import_review=True)
            self.assertEqual([i.provider_index for i in ranked], [2, 0])
            self.assertIsNone(brave.suggestion(ranked[1], "Prøvescenen", import_review=True))
