"""C6. No real identities, credentials, DNS or traffic."""
import os
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from crm.services.import_v2 import research_adaptive, research_package, research_sources, research_discovery, official_site
from crm.test_import_research_sources import FLAGS, page
from crm.test_c4_sources import NAME, ROOT, PHONE, EMAIL


@override_settings(**FLAGS)
class CoreTests(SimpleTestCase):
    def parse(self, body, branch=""):
        return research_sources._parse(ROOT + branch.strip("/"), branch, f"<title>{NAME}</title>"+body, name=NAME)

    def test_inline_contacts_on_confirmed_site(self):
        mail = f'<a href="mailto:{EMAIL}">{EMAIL}</a>'
        number = '<a href="tel:+4722000000">22 00 00 00</a>'
        for first, second in ((mail, "Sentralbord "+number), ("Hovednummer "+number, "E-post: "+mail)):
            contacts = self.parse(f'<footer><p>{first} · {second}</p></footer>').contacts
            self.assertEqual(contacts, dict(email={EMAIL}, phone={PHONE}))
        self.assertEqual(self.parse(f'<h2>Kontakt {NAME}</h2>Telefon 22 00 00 00 / {EMAIL}<br>').contacts,
                         dict(email={EMAIL}, phone={PHONE}))

    def test_mixed_line_does_not_override_owner_or_ambiguous_link(self):
        valid = f"{EMAIL} | Sentralbord 22 00 00 00"
        for contents in ("Booking: "+valid, "Billettkontor "+valid, "Presse "+valid, "Kari Eksempel "+valid,
                         f'<a href="mailto:info@fjordglott.example">{EMAIL}</a> · Sentralbord 22 00 00 00',
                         f'{EMAIL} / Hovednummer <a href="tel:22222222">22 00 00 00</a>',
                         f'<section class="staff">{valid}</section>', f'<h2>Annen avdeling</h2>{valid}'):
            with self.subTest(html=contents):
                self.assertFalse(any(self.parse(f'<footer>{contents}</footer>').contacts.values()))
        self.assertFalse(any(self.parse(f"<main>{valid}</main>", "/avdeling").contacts.values()))

    def test_confirmed_contact_ahead_of_about_and_directory_slot_preserved(self):
        contact = ROOT+"nb/kontakt"
        pages = {ROOT:f'<title>{NAME}</title><a href="/om-oss">Om oss</a>'
                      '<a href="/musikk">Musikk</a><a href="/nb/kontakt">Kontakt</a>',
                 contact:f'<title>Kontakt | {NAME}</title><p>{EMAIL}</p>',
                 ROOT+"om-oss":f"<title>{NAME}</title>"}
        with patch.object(official_site,"_fetch_page",side_effect=lambda url, **kw: page(url,pages[url])) as read:
            result = research_discovery._verified_site(NAME, ROOT, {}, lambda:True, set(), {}, reserve_listing=True)
        self.assertEqual([c.args[0] for c in read.call_args_list], [ROOT, contact, ROOT+"om-oss"])
        self.assertEqual(result["fields"]["email"]["value"], EMAIL)

    def test_missing_activity_never_drives_another_call(self):
        gaps = dict.fromkeys(research_adaptive.MEASURE, "VERIFIED")
        gaps.update(dict.fromkeys(research_adaptive.ACTIVITY, "NOT_FOUND"))
        with patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"):
            self.assertIsNone(research_adaptive.choose("LEADS",gaps,{},{},set()))
            for k in research_adaptive.PRIMARY:
                focus = research_adaptive.choose("LEADS",gaps|{k:"NOT_FOUND"},{},{},{"channels"})
                self.assertEqual((focus.strategy,focus.missing),("directory",(k,)))
                self.assertIsNone(research_adaptive.choose("LEADS",gaps|{k:"REJECTED_LOCALLY"},{},{},set()))

    def test_independent_sources_keep_confirmation_when_site_disagrees(self):
        fields = {"org_number":{"provider":"BRREG"}, "website":{"provider":"OFFICIAL"},
                  "instagram_url":{"provider":"DIRECTORY","confirm":True},
                  "facebook_url":{"provider":"OFFICIAL"}, "email":{"provider":"OFFICIAL"}}
        independent = research_package._independent_fields
        for prior, choice in ((ROOT+"other", None), (ROOT, {"mode":"KEEP"}),
                              (ROOT, {"mode":"VALUE","value":ROOT+"other"})):
            subset = independent(fields,ROOT,prior,choice)
            self.assertEqual(set(subset), {"website","org_number","instagram_url"})
            self.assertTrue(subset["instagram_url"]["confirm"])
        self.assertEqual(independent(fields,ROOT,ROOT[:-1],None),fields)
        self.assertEqual(independent(fields,ROOT,"",{"mode":"VALUE","value":ROOT[:-1]}),fields)

    def test_staff_section_next_to_named_footer_and_two_distinct_mailboxes(self):
        contacts = self.parse(f'<section><h2>Ansatte</h2><p>Direkte 22 11 11 11</p></section>'
                              f'<footer><h2>Kontakt {NAME}</h2><p>{EMAIL}</p><p>info@fjordglott.example</p>'
                              '<p>Telefon 22 00 00 00</p></footer>').contacts
        self.assertEqual(contacts,dict(email={EMAIL,"info@fjordglott.example"},phone={PHONE}))
