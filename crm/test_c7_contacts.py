"""C7 follow-up after S1. Paired, synthetic controls through the real package."""
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm import test_c7_evidence as fixtures
from crm.services import editor_brreg
from crm.services.import_v2 import official_site, research_trace

NAME, HOME, BOX = fixtures.NAME, fixtures.HOME, fixtures.BOX
ABOUT = HOME + "omfjordglott"
TITLE = f"<title>{NAME}</title>"
LINK = f'<a href="/omfjordglott">Om {NAME}</a>'
CONTACT = f"<h1>Kontakt</h1><p>Generelle henvendelser: {BOX}</p>"


@override_settings(**fixtures.FLAGS)
class ContactScope(SimpleTestCase):
    collect = fixtures.Evidence.collect

    def setUp(self):
        self.register = self.enterContext(patch.object(editor_brreg, "_read"))
        self.web = self.enterContext(patch.object(official_site, "_fetch_page"))

    def test_about_named_by_home_page(self):
        child = TITLE + f"<h1>Om {NAME}</h1>" + CONTACT
        fields = self.collect([fixtures.page(HOME, TITLE + LINK), fixtures.page(ABOUT, child)])
        self.assertEqual(self.web.call_count, 2)
        self.assertEqual(fields["email"]["value"], BOX)
        self.assertEqual(fields["email"]["urls"], [ABOUT])

    def test_only_one_exact_visible_business_link_from_home(self):
        for snippet in (LINK.replace("Om ", "Kontakt "), LINK.replace(NAME, "Fjordgløtt AS Annen"),
                        LINK.replace("glott", "glottansatt"), LINK.replace("/om", "/andre/om"),
                        LINK.replace("/om", "https://annen.example/om"),
                        LINK.replace("/om", "/om?ref="), LINK.replace("<a ", "<a hidden "),
                        LINK + LINK.replace('glott"', 'glott/"'), "<h2>Partnere</h2>" + LINK):
            with self.subTest(snippet=snippet):
                fields = self.collect([fixtures.page(HOME, TITLE + snippet)])
                self.assertEqual(self.web.call_count, 1)
                self.assertNotIn("email", fields)

    def test_unbound_or_conflicting_child_cannot_supply_contact(self):
        for label in ("<title>Kontakt</title>", TITLE + "<h1>Naboen</h1>",
                      "<title>Den andre klubben</title>"):
            with self.subTest(label=label):
                fields = self.collect([fixtures.page(HOME, TITLE + LINK), fixtures.page(ABOUT, label + CONTACT)])
                self.assertEqual(self.web.call_count, 2)
                self.assertEqual(fields["website"]["value"], HOME)
                self.assertNotIn("email", fields)

    def test_visible_role_heading(self):
        for label in ("Skjermbrev", "E-post"):
            with self.subTest(label=label):
                fields = self.collect([fixtures.page(HOME, TITLE + f"<h3>{label}: {BOX}</h3>")])
                self.assertEqual(fields["email"]["value"], BOX)
                self.assertFalse(fields["email"].get("confirm"))

    def test_heading_cannot_reopen_or_extend_scope(self):
        block = f"<h3>Skjermbrev: {BOX}</h3>"
        for snippet in ("<h2>Ansatte</h2>" + block, "<h2>Presse</h2>" + block,
                        "<h2>Andre</h2>" + block, block.replace("post@", "navn@"),
                        block.replace("Skjermbrev", "Privat skjermbrev"), block.replace("glott", "glimt"),
                        block.replace(BOX, f'<a href="mailto:info@fjordglott.example">{BOX}</a>'),
                        block.replace(BOX, f'<a href="/andre">{BOX}</a>'),
                        f"<section hidden>{block}</section>"):
            with self.subTest(snippet=snippet):
                self.assertNotIn("email", self.collect([fixtures.page(HOME, TITLE + snippet)]))
        fields = self.collect([fixtures.page(HOME, TITLE + block + "<p>info@fjordglott.example</p>")])
        self.assertEqual(fields["email"]["value"], BOX)

    def test_partner_after_divider_stays_out_and_is_counted(self):
        body = TITLE + f"<h3>Partnere</h3><hr><div>E-post: {BOX}</div>"
        with research_trace.capture() as counters:
            fields = self.collect([fixtures.page(HOME, body)])
        self.assertNotIn("email", fields)
        self.assertGreater(counters["site.email.wrong_owner"], 0)

    def test_explicitly_cited_secure_home_precedes_www_variant(self):
        record = dict(fixtures.ITEM, navn=NAME.upper(), hjemmeside="www.fjordglott.example/")
        fields = self.collect([fixtures.page(HOME, TITLE + CONTACT)], records=(record,))
        self.assertEqual(self.web.call_count, 1)
        self.assertEqual(self.web.call_args.args[0], HOME)
        self.assertEqual(fields["email"]["value"], BOX)

    def test_no_invention_or_second_attempt_when_www_redirect_is_unsafe(self):
        www = "https://www.fjordglott.example/"
        record = dict(fixtures.ITEM, navn=NAME.upper(), hjemmeside=www)
        for urls in ((www,), (HOME + "konserter",)):
            with self.subTest(urls=urls):
                fields = self.collect([fixtures.SecureImageFetchError("https_downgrade", "denied")],
                                      replies=(dict(website=fixtures.lead(HOME, *urls)),), records=(record,))
                self.assertEqual(self.web.call_count, 1)
                self.assertEqual(self.web.call_args.args[0], www)
                self.assertNotIn("website", fields)
                self.assertNotIn("email", fields)

    def test_citation_cannot_overrule_different_registered_domain(self):
        record = dict(fixtures.ITEM, navn=NAME.upper(), hjemmeside="www.annen.example/")
        fields = self.collect([], records=(record,))
        self.web.assert_not_called()
        self.assertNotIn("website", fields)

    def test_multiple_labelled_headings_require_a_choice_in_either_order(self):
        other = "info@fjordglott.example"
        for first, second in ((BOX, other), (other, BOX)):
            with self.subTest(first=first), research_trace.capture() as counts:
                snippet = (f"<h3>E-post: {first}</h3>\n"
                           f'<h3>Skjermbrev: <a href="mailto:{second}">{second}</a></h3>')
                fields = self.collect([fixtures.page(HOME, TITLE + snippet)])
                self.assertTrue(fields["email"].get("confirm"))
                self.assertEqual({o["value"] for o in fields["email"]["options"]}, {BOX, other})
                self.assertFalse(counts["site.email.wrong_owner"])

    def test_staff_after_a_heading_cannot_be_an_alternative(self):
        for adjacent in ("<h3>Presse</h3>", "<p>Direkte</p>", "<div class='ansatte'></div>",
                         "<section>", "<p>Ansatt</p>"):
            with self.subTest(adjacent=adjacent):
                snippet = f"<h3>E-post: {BOX}</h3>{adjacent}<h3>E-post: info@fjordglott.example</h3>"
                fields = self.collect([fixtures.page(HOME, TITLE + snippet)])
                self.assertFalse(fields["email"].get("options"))
                self.assertEqual(fields["email"]["value"], BOX)

    def test_empty_mail_query_with_exact_visible_role_address_on_named_child(self):
        for suffix in ("", "?"):
            with self.subTest(suffix=suffix), research_trace.capture() as counts:
                child = (TITLE + f"<h1>Om {NAME}</h1><h1>Kontakt</h1>"
                         f'<p>Generelle henvendelser: <a href="mailto:{BOX}{suffix}">{BOX}</a></p>')
                fields = self.collect([fixtures.page(HOME, TITLE + LINK), fixtures.page(ABOUT, child)])
                self.assertEqual(fields["email"]["value"], BOX)
                self.assertEqual(fields["email"]["urls"], [ABOUT])
                self.assertFalse(counts["site.email.invalid"])
                self.assertEqual(self.web.call_count, 2)

    def test_mail_query_never_permits_extra_targets_headers_or_invisible_mailbox(self):
        for suffix in ("??", "?subject=", "?cc=info@fjordglott.example", "?bcc=info@fjordglott.example",
                       "?body=tekst", "?%0A", "? ", "?#", "?subject=test", "%3f", ",info@fjordglott.example?"):
            with self.subTest(suffix=suffix):
                snippet = f'<p><a href="mailto:{BOX}{suffix}">{BOX}</a></p>'
                self.assertNotIn("email", self.collect([fixtures.page(HOME, TITLE + snippet)]))
        for text in ("E-post", "info@fjordglott.example", "post@annen.example",
                     f"<span hidden>{BOX}</span>", f"Presse: {BOX}"):
            with self.subTest(text=text):
                snippet = f'<p><a href="mailto:{BOX}?">{text}</a></p>'
                self.assertNotIn("email", self.collect([fixtures.page(HOME, TITLE + snippet)]))

    def test_wrapping_link_cannot_lose_its_target_at_a_line_boundary(self):
        for target in (BOX, BOX + "?", BOX + "?subject=A", BOX + "?bcc=info@fjordglott.example"):
            for shown in (BOX, "info@fjordglott.example"):
                for content in (f"<div>{shown}</div>", f"<br>{shown}", f"{shown}<br>",
                                f"<div><h3>E-post: {shown}</h3></div>"):
                    with self.subTest(target=target, content=content):
                        snippet = f'<a href="mailto:{target}">{content}</a>'
                        self.assertNotIn("email", self.collect([fixtures.page(HOME, TITLE + snippet)]))

    def test_damaged_link_does_not_block_independent_inline_mail(self):
        snippet = (f'<a href="mailto:{BOX}?bcc=info@fjordglott.example"><div>{BOX}</div></a>'
                   '<p><a href="mailto:info@fjordglott.example?"><span>info@fjordglott.example</span></a></p>')
        fields = self.collect([fixtures.page(HOME, TITLE + snippet)])
        self.assertEqual(fields["email"]["value"], "info@fjordglott.example")
        self.assertNotIn("options", fields["email"])

    def test_ambiguous_anchor_cannot_authorize_mail(self):
        for snippet in (f'<a href="/annen" href="mailto:{BOX}?">{BOX}</a>',
                        f'<a href="/annen"><a href="mailto:{BOX}?">{BOX}</a></a>'):
            with self.subTest(snippet=snippet):
                self.assertNotIn("email", self.collect([fixtures.page(HOME, TITLE + snippet)]))
