"""C4A. All HTML and contacts are synthetic. No database, DNS or transport."""
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm.services.import_v2 import (official_site, research_build, research_discovery,
                                    research_package, research_sources)
from crm.test_import_research_sources import FLAGS, page

NAME = "Fjordgløtt"
ROOT = "https://fjordglott.example/"
EMAIL = "post@fjordglott.example"
PHONE = "+4722000000"


@override_settings(**FLAGS)
class ContactBlockTests(SimpleTestCase):
    def site(self, html, extra=None):
        bodies = {ROOT: f"<title>{NAME}</title>{html}", **(extra or {})}
        with patch.object(official_site, "_fetch_page", side_effect=lambda url, **k: page(url, bodies[url])):
            return research_discovery._verified_site(NAME, ROOT, {}, lambda: True, set(), {})

    def packaged(self, site):
        actor = research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
            research=("NONE", {}), official=site, registry={}, directories=[], private=set(), tags=[])
        return research_package._actor(actor, {0: NAME}, set())["fields"]

    def test_inline_staff_boundary_and_conflicting_account_owner(self):
        for attr in ('class="staff"', 'itemtype="https://schema.org/Person"', 'class="ansatt"'):
            with self.subTest(attr=attr):
                fields = self.packaged(self.site(
                    f'<h2>Kontakt {NAME}</h2><p>{EMAIL}</p><span {attr}>Kari Navnesen</span>'
                    '<div>Telefon 22 00 00 00</div>'))
                self.assertNotIn("phone", fields)
                self.assertIn("email", fields)
        for label in ("Naboklubbens konto", "Forbundets konto", "Vår gjest", "Partnerens side"):
            with self.subTest(label=label):
                fields = self.packaged(self.site(
                    f'<a href="https://instagram.com/fjordglott">{label}</a>'
                    '<a href="https://facebook.com/fjordglott">Facebook</a>'))
                self.assertNotIn("instagram_url", fields)
                self.assertIn("facebook_url", fields)

    def test_named_contact_both_orders_and_split_labels(self):
        for left, right in (
            (f"<p>E-post: {EMAIL}</p>", "<p>Telefon 22 00 00 00</p>"),
            (f'<li><a href="mailto:{EMAIL}">{EMAIL}</a></li>',
             '<li>Telefon: <a href="tel:+4722000000">22 00 00 00</a></li>'),
            (f"<tr><th>E-post</th><td>{EMAIL}</td></tr>",
             "<tr><th>Telefon</th><td>22 00 00 00</td></tr>"),
            (f"<dt>Fellespost</dt><dd>{EMAIL}</dd>", "<dt>Telefon</dt><dd>22 00 00 00</dd>"),
            (f"<div>{EMAIL}</div>", "<p>Telefon:</p><p>22 00 00 00</p>"),
            (f"<p>{EMAIL}</p>", "<h3>Telefon</h3><p>22 00 00 00</p>"),
        ):
            container = "table" if left.startswith("<tr>") else "ul" if left.startswith("<li>") else "div"
            for body in (left + right, right + left):
                with self.subTest(body=body):
                    site = self.site(f"<footer><h2>Kontakt {NAME}</h2><{container}>{body}</{container}></footer>")
                    self.assertEqual(site["fields"].get("phone"), dict(value=PHONE, url=ROOT, role="SWITCHBOARD"))
                    self.assertEqual(site["fields"]["phone_country"]["value"], "NO")
                    self.assertEqual(site["fields"]["email"], dict(value=EMAIL, url=ROOT, role="MAILBOX"))
                    fields = self.packaged(site)
                    for key, value in (("phone", PHONE), ("email", EMAIL)):
                        self.assertEqual(fields[key]["value"], value)
                        self.assertEqual(fields[key]["url"], ROOT)
                        self.assertFalse(fields[key].get("confirm"))

    def test_contact_scope_does_not_escape_or_survive_unrelated_text(self):
        for lead in ("<section>", "<article>", "<p>Navn Navnesen</p>", "<h3>Pressevakt</h3>",
                     "<p>Privat</p>", "<p>Billettkontor</p>", "<h3>Booking</h3>",
                     "<h3>Annen avdeling</h3>", '<div itemtype="https://schema.org/Person">'):
            with self.subTest(lead=lead):
                site = self.site(f"<h2>Kontakt {NAME}</h2><p>{EMAIL}</p>{lead}<p>Telefon 22 00 00 00</p>")
                self.assertNotIn("phone", site["fields"])
        for label in ("<p>Privat</p>", "<h2>Presse</h2>", "<p>Daglig leder</p>", "<p>Booking</p>",
                      "<p>Ansatte</p>", "<h3>Nabo AS</h3>", "<p>Navn Navnesen</p>",
                      '<h3 class="staff">Ansatte</h3>', '<div class="staff">Ansatte</div>'):
            with self.subTest(label=label):
                fields = self.site(f"<h2>Kontakt {NAME}</h2>{label}<p>{EMAIL}</p><p>Sentralbord 22 00 00 00</p>")["fields"]
                self.assertFalse({"email", "phone"} & fields.keys())

    def test_bad_link_targets_do_not_become_new_mailboxes(self):
        for target, label in (("post", "info"), ("kontakt", "privat"), ("ansatt", "post")):
            with self.subTest(target=target):
                fields = self.site(f'<h2>Kontakt {NAME}</h2><p><a href="mailto:{target}@fjordglott.example">'
                                   f'{label}@fjordglott.example</a></p><p>Sentralbord 22 00 00 00</p>')["fields"]
                self.assertNotIn("email", fields)
                self.assertEqual(fields["phone"]["value"], PHONE)
        fields = self.site(f'<h2>Kontakt {NAME}</h2><p>Telefon <a href="tel:22000001">22 00 00 00</a></p>'
                           f'<p>{EMAIL}</p>')["fields"]
        self.assertNotIn("phone", fields)
        self.assertEqual(fields["email"]["value"], EMAIL)
        fields = self.site(f'<h2>Kontakt {NAME}</h2><p><a href="https://annet.example">{EMAIL}</a></p>'
                           '<p>Sentralbord <a href="https://annet.example">22 00 00 00</a></p>')["fields"]
        self.assertFalse({"email", "phone"} & fields.keys())

    def test_branded_footer_both_orders_require_both_claims(self):
        name = "Nordfjord museum"
        url = "https://nordfjord.example/"
        phone = "<span>Telefon:</span><span>22 00 00 00</span>"
        email = '<span>E-post:</span><a href="mailto:nordfjord.post@samling.example">nordfjord.post@samling.example</a>'
        for body in (phone+email, email+phone):
            with self.subTest(body=body):
                html = f"<footer><div><strong>{name}</strong>{body}</div></footer>"
                parsed = research_sources._parse(url, "", html, name=name)
                self.assertEqual(parsed.contacts, {"phone": {PHONE}, "email": {"nordfjord.post@samling.example"}})
                malformed = html.replace("nordfjord.post@", "annen.post@", 1)
                self.assertEqual(research_sources._parse(url, "", malformed, name=name).contacts,
                                 {"phone":set(), "email":set()})

    def test_multiple_official_contacts_remain_distinct_after_deduplication(self):
        url = ROOT + "kontakt"
        html = f'<h2>Kontakt {NAME}</h2><p>{EMAIL}</p><p>Telefon 22 00 00 00</p><a href="/kontakt">Kontakt</a>'
        more = (f"<h2>Kontakt {NAME}</h2><p>POST@fjordglott.example</p><p>Telefon +47 22000000</p>"
                "<p>info@fjordglott.example</p><p>Sentralbord 22 00 00 01</p>"
                "<p>Booking: hei@fjordglott.example</p><p>Sentralbord: 22 00 00 02</p>")
        site = self.site(html, {url: more})
        self.assertFalse({"email", "phone", "phone_country"} & site["fields"].keys())
        self.assertEqual(site["conflicts"], [])
        self.assertCountEqual(site["options"]["email"], [
            dict(value=EMAIL, url=ROOT, role="MAILBOX"),
            dict(value="info@fjordglott.example", url=url, role="MAILBOX"),
        ])
        self.assertCountEqual(site["options"]["phone"], [
            dict(value=PHONE, url=ROOT, role="SWITCHBOARD"),
            dict(value="+4722000001", url=url, role="SWITCHBOARD"),
        ])
        fields = self.packaged(site)
        for key in ("phone", "email"):
            self.assertTrue(fields[key]["confirm"])
            self.assertCountEqual([(o["value"], o["url"]) for o in fields[key]["options"]],
                                  [(o["value"], o["url"]) for o in site["options"][key]])

    def test_incomplete_alternative_sets_do_not_turn_into_defaults(self):
        numbers = "".join(f"<li>Sentralbord 22 00 00 0{i}</li>" for i in range(9))
        site = self.site(f"<section><h2>Kontakt {NAME}</h2><ul>{numbers}</ul><p>{EMAIL}</p></section>")
        self.assertEqual(site["conflicts"], ["phone"])
        self.assertNotIn("phone", site.get("options", {}))
        fields = self.packaged(site)
        self.assertNotIn("phone", fields)
        self.assertEqual(fields["email"]["value"], EMAIL)

    def test_multiple_documented_business_links_survive_per_platform(self):
        first = "https://instagram.com/fjordglott"
        second = "https://instagram.com/fjordgloett"
        fb = "https://facebook.com/fjordglott"
        site = self.site(f'<a href="{first}">Instagram</a><a href="{second}">{NAME}</a>'
                         f'<a href="https://instagram.com/private">Privat</a>'
                         f'<a href="{fb}">Facebook</a>'
                         f'<a href="https://linkedin.com/in/fjordglott">{NAME}</a>')
        self.assertEqual(site["conflicts"], [])
        self.assertEqual(site["profile_sources"], {
            "instagram_url": {first: ROOT, second: ROOT}, "facebook_url": {fb: ROOT}})
        fields = self.packaged(site)
        self.assertTrue(fields["instagram_url"]["confirm"])
        self.assertCountEqual([o["value"] for o in fields["instagram_url"]["options"]], [first, second])
        self.assertEqual(fields["facebook_url"]["value"], fb)
        self.assertFalse(fields["facebook_url"].get("confirm"))

    def test_wrong_profile_owner_has_no_effect_on_distinct_channel(self):
        social = "https://facebook.com/fjordglott"
        for claim in ('<a href="https://instagram.com/privat.konto">Fjordgløtt</a>',
                      '<a href="https://instagram.com/fjordglott">Nabo Museum</a>',
                      '<a href="https://instagram.com/fjordglott">Kari Testsen</a>',
                      '<a href="https://instagram.com/fjordglott">Fjordgløtt billettkontor</a>',
                      '<a href="https://instagram.com/fjordglott">Fjordgløtt ENK</a>'):
            with self.subTest(claim=claim):
                fields = self.packaged(self.site(f'{claim}<a href="{social}">Facebook</a>'))
                self.assertEqual(fields["facebook_url"]["value"], social)
                self.assertNotIn("instagram_url", fields)

    def test_strict_domain_country_and_identity_guards(self):
        for title in ("Pressevakt", "Billettkontor", "Ansatte", "Booking", "Privat"):
            with self.subTest(title=title):
                html = f"<h1>{NAME}</h1><section><p>{title}</p><p>Sentralbord 22 00 00 00</p><p>{EMAIL}</p></section>"
                self.assertFalse({"phone", "email"} & self.site(html)["fields"].keys())
        for email, phone in (("admin@annet.example", "91234567"), ("person@fjordglott.example", "+46 22222222"),
                             ("booking@fjordglott.example", "12 345")):
            site = self.site(f"<h2>Kontakt {NAME}</h2><p>{email}</p><p>Telefon {phone}</p>")
            self.assertFalse({"email", "phone"} & site["fields"].keys())
        site = self.site(f"<h1>Annet museum</h1><p>{EMAIL}</p><p>Sentralbord 22 00 00 00</p>")
        self.assertEqual(site["status"], "CONFLICT")
        self.assertFalse(site["fields"])

    def test_legacy_pages_keep_ambiguous_values_unavailable(self):
        with patch.object(official_site, "_fetch_page", return_value=page(
                ROOT, f"<p>{EMAIL}</p><p>info@fjordglott.example</p>")):
            result = research_sources.official(ROOT, authorize=lambda: True)
        self.assertEqual(result["conflicts"], ["email"])
        self.assertNotIn("options", result)
