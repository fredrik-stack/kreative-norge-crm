"""Synthetic regressions from S2. No trial names, contacts or website content."""
from hashlib import sha256
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm import test_c7_evidence as fx
from crm.services import editor_brreg
from crm.services.import_v2 import research_clearance, research_registry


def digest(value):
    return sha256(value.encode()).hexdigest()


class Foundation(SimpleTestCase):
    def lookup(self, legal, *, form="STI", override=None, subject=fx.NAME, cleared=True):
        row = dict(fx.ITEM, navn=legal, organisasjonsform={"kode": form})
        row.update(override or {})
        consent = dict(kind="enhet", form=form, unit_digest=digest(fx.ITEM["organisasjonsnummer"]),
                       legal_digest=digest(legal), parent_digest="")
        case = dict(name=subject, place="", clearance=consent)
        with patch.object(editor_brreg, "_read", side_effect=[fx.results(row), fx.results(units=True)]) as reader:
            if cleared:
                result = research_clearance.lookup(case, set(), lambda: True)
            else:
                result = research_registry.lookup(subject, "", set(), lambda: True)
            self.assertNotIn(fx.ITEM["organisasjonsnummer"], reader.call_args.args[0])
        return result

    def test_exact_legal_prefix_after_independent_clearance(self):
        for prefix in ("Stiftinga", "STIFTELSEN"):
            legal = prefix + " " + fx.NAME.upper()
            selected = self.lookup(legal)["selected"]
            self.assertEqual(selected["name"], legal)
            self.assertEqual(selected["number"], fx.ITEM["organisasjonsnummer"])
            self.assertEqual(selected["municipality"], "Fjord")

    def test_legal_form_number_and_complete_name_still_mandatory(self):
        legal = "Stiftinga " + fx.NAME
        for options in (dict(cleared=False), dict(form="AS"), dict(override={"navn": legal.upper()}),
                        dict(override={"organisasjonsform": {"kode": "ENK"}}),
                        dict(override={"organisasjonsnummer": "999999948"}), dict(override={"konkurs": True}),
                        dict(subject=fx.NAME+" AS")):
            with self.subTest(options=options):
                self.assertFalse(self.lookup(legal, **options).get("selected"))
        for changed in (legal + " Sør", legal + " avd A", "Stiftelsen til " + fx.NAME, legal + " ENK"):
            self.assertFalse(self.lookup(changed).get("selected"))


TITLE = f"<title>{fx.NAME}</title>"
META = f'<meta property="og:site_name" content="{fx.NAME}">'
SEASON = f"<title>{fx.NAME} 2027</title>"
BRANDED = f'<a href="{fx.FB}">Besøk {fx.NAME} på Facebook</a>'
CONTACT = f'<a href="{fx.IG}">Kontakt oss på Instagram</a>'
PATH = "informasjon/praktisk-informasjon/"
LINK = f'<a href="/{PATH}">Praktisk informasjon</a>'


@override_settings(**fx.FLAGS)
class Website(SimpleTestCase):
    collect = fx.Evidence.collect
    setUp = fx.Evidence.setUp

    def home(self, body):
        return self.collect([fx.page(fx.HOME, body)])

    def test_edition_title_needs_independent_brand_evidence(self):
        for body in (SEASON + META + BRANDED, META + SEASON + BRANDED):
            fields = self.home(body)
            self.assertEqual(fields["website"]["value"], fx.HOME)
            self.assertEqual(fields["facebook_url"]["value"], fx.FB)

    def test_no_season_inference_from_weak_or_conflicting_evidence(self):
        for body in (SEASON, SEASON+META, SEASON+BRANDED, SEASON+META+CONTACT,
                     SEASON+META+BRANDED.replace(fx.NAME, "Naboen"),
                     SEASON+META+BRANDED.replace("fjordglott", "naboen"),
                     SEASON+META+BRANDED+"<h1>Avdeling Sør</h1>",
                     SEASON+META+BRANDED+META.replace(fx.NAME,"En annen eier"),
                     SEASON+META+"<aside>"+BRANDED+"</aside>",
                     SEASON+META+"<h2>Partnere</h2>"+BRANDED,
                     SEASON.replace("2027","2027 ENK")+META+BRANDED):
            with self.subTest(body=body):
                self.assertNotIn("website", self.home(body))

    def test_platform_specific_link_labels(self):
        fields = self.home(TITLE + BRANDED + CONTACT)
        self.assertEqual(fields["facebook_url"]["value"], fx.FB)
        self.assertEqual(fields["instagram_url"]["value"], fx.IG)
        for body in (CONTACT.replace("Instagram", "Facebook"), BRANDED.replace("Facebook", "Instagram"),
                     BRANDED.replace(fx.NAME, "Naboen"), CONTACT.replace("oss", "artisten"),
                     BRANDED.replace("fjordglott", "fjordglott_nord"), CONTACT.replace("https:", "http:"),
                     '<section hidden>'+CONTACT+'</section>', '<h2>Sponsorer</h2>'+BRANDED):
            with self.subTest(body=body):
                self.assertFalse({"facebook_url","instagram_url"} & self.home(TITLE+body).keys())

    def test_primary_conflict_vetoes_season_even_after_invitation(self):
        for tag in ("<h1>Stiftelsen Naboen</h1>", "<title>Annen eier</title>"):
            for body in (SEASON+META+tag+BRANDED, SEASON+META+BRANDED+tag):
                with self.subTest(body=body):
                    self.assertNotIn("website", self.home(body))

    def test_invitations_scope_and_footer_contact(self):
        line = f"<p>Kontakt oss: {fx.BOX}</p>"
        for label in ("Avdeling Vest", "Booking og billetter", "Presse og media", "Avd. Vest"):
            for tag in ("h2", "p"):
                context = f"<{tag}>{label}</{tag}>"
                with self.subTest(context=context):
                    self.assertNotIn("website", self.home(SEASON+META+context+BRANDED))
                    self.assertNotIn("instagram_url", self.home(TITLE+context+CONTACT))
                    self.assertNotIn("email", self.home(TITLE+"<footer>"+context+line+"</footer>"))
        block = "<section><h2>Avdeling Vest</h2>"+CONTACT+"</section>"
        self.assertIn("instagram_url", self.home(TITLE+block+CONTACT))

    def test_platform_disagreement_in_short_label(self):
        def linked(label):
            return self.home(TITLE+f'<a href="{fx.FB}">{label}</a>')
        for label in ("Facebook", "FB", "Følg oss på Facebook"):
            self.assertEqual(linked(label)["facebook_url"]["value"], fx.FB)
        for label in ("Instagram", "ig", "Følg oss på YouTube"):
            self.assertNotIn("facebook_url", linked(label))
        for title in ("Instagram", f"Besøk {fx.NAME} på Instagram", "Stiftelsen Naboen"):
            mismatch = BRANDED.replace("<a ", f'<a title="{title}" ')
            self.assertNotIn("website", self.home(SEASON+META+mismatch))
        match = BRANDED.replace("<a ", f'<a title="Besøk {fx.NAME} på Facebook" ')
        self.assertIn("website", self.home(SEASON+META+match))
        for label in ("Avdeling Vest", "Booking"):
            fields = self.home(TITLE+f'<h2>{label}</h2><a href="{fx.FB}">Facebook</a>')
            self.assertNotIn("facebook_url", fields)
            self.assertIn("website", fields)

    def test_directory_short_label_and_title_must_match_href(self):
        for label, title in (("Instagram", ""), ("Facebook", "Instagram")):
            listing = (f'<div class="member"><h3>{fx.NAME}</h3>'
                       f'<a href="{fx.FB}" title="{title}">{label}</a></div>')
            home = fx.html()+f'<a href="{fx.IG}">Instagram</a>'
            fields = self.collect([fx.page(fx.HOME, home), fx.page(fx.LIST, listing)],
                                  [dict(fx.SITE, facebook_url=fx.lead(fx.FB, fx.HOME)),
                                   dict(facebook_url=fx.lead(fx.FB, fx.LIST))])
            self.assertEqual(self.web.call_count, 2)
            self.assertNotIn("facebook_url", fields)

    def test_general_role_line_in_footer_only(self):
        line = f"<p>Kontakt oss: {fx.BOX}</p>"
        def footer(body):
            return self.home(TITLE + "<footer>" + body + "</footer>")
        self.assertEqual(footer(line)["email"]["value"], fx.BOX)
        for fragment in ("<h3>Presse</h3>"+line, "<h3>Andre</h3>"+line, "<h3>Partnere</h3>"+line,
                         line.replace("oss", "oss for billetter"), line.replace("post@", "navn@"),
                         line.replace("fjordglott", "annen"), line.replace(fx.BOX, f'<a href="mailto:hei@fjordglott.example">{fx.BOX}</a>')):
            self.assertNotIn("email", footer(fragment))
        self.assertNotIn("email", self.home(TITLE+line))

    def test_exact_practical_information_page(self):
        child = f"<title>Praktisk informasjon – {fx.NAME}</title><h1>Praktisk informasjon</h1><p>{fx.BOX}</p>"
        fields = self.collect([fx.page(fx.HOME, TITLE+LINK), fx.page(fx.HOME+PATH, child)])
        self.assertEqual(fields["email"]["urls"], [fx.HOME+PATH])
        for wrong in ("<title>Praktisk informasjon</title>", TITLE+"<h1>Andre</h1>", "<title>Annet kulturhus</title>"):
            fields = self.collect([fx.page(fx.HOME, TITLE+LINK), fx.page(fx.HOME+PATH, wrong+f"<p>{fx.BOX}</p>")])
            self.assertNotIn("email", fields)
            self.assertIn("website", fields)
        for invalid in (LINK.replace("Praktisk informasjon", "Ansatte"), LINK.replace(PATH, "andre/"+PATH),
                        LINK.replace(PATH,PATH+"?id=3"), LINK.replace('href="/','href="https://annen.example/'),
                        '<h2>Partnere</h2>'+LINK):
            self.home(TITLE+invalid)
            self.assertEqual(self.web.call_count, 1)
