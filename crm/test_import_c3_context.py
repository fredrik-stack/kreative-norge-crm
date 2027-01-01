"""Synthetic staging protocol. Record only a mocked outbound request in memory."""
import hashlib
import json
import os
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm.services.import_v2 import (enrichment, official_site, research_adaptive as adaptive,
    research_automation as worker, research_web as web)
from crm.test_import_c2_discovery import CASE, NAME, ROOT, lead
from crm.test_import_research_sources import FLAGS, page

HOME = {"website": lead(ROOT)}
HEAD = f"<title>{NAME}</title>"


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def unit(name=NAME, number="999999999", parent="", municipality="Fjord"):
    kind = "underenhet" if parent else "enhet"
    return dict(kind=kind, name=name, number=number, parent_number=parent, parent_name="",
                url=f"{enrichment.BRREG_ROOT}/{kind}er/{number}", municipality=municipality)


def grant(*, own="999999999", parent="", operator=False, arm="registry", legal=NAME):
    kind = "operator" if operator else "underenhet" if parent else "enhet"
    clearance = dict(form="AS", kind=kind, legal_digest=digest(legal), unit_digest=digest(own), parent_digest=digest(parent) if parent else "")
    return dict(CASE, slot=137, rounds=3, clearance=clearance, arm=arm, scope="a"*64)


def registry(selected):
    return dict(selected=selected, outcomes=["OK","OK"], units=[selected], confirmed=False)


@override_settings(**FLAGS)
class VerifiedContextTests(SimpleTestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="", IMPORT_C1_PAID="owner"))
        self.assert_not_live = self.enterContext(patch.object(worker.model_provider,"send", return_value={}))
        self.enterContext(patch.object(worker.model_provider,"credential", return_value="fixture"))
        self.enterContext(patch.object(worker.billing,"verify_baseline"))
        self.ticket = self.enterContext(patch.object(worker.billing,"reserve", return_value=("fixture",False)))
        self.enterContext(patch.object(worker.billing,"settle"))
        self.enterContext(patch.object(web,"account",return_value={}))
        self.web = self.enterContext(patch.object(official_site,"_fetch_page"))
        self.web.side_effect = [page(ROOT,HEAD)]
        self.steps = []

    def run_case(self, case, replies, evidence, *, private=frozenset()):
        batch = worker.billing.Batch(137,137,case["scope"],"editor",case["rounds"])
        case = dict(case,batch=batch)
        def observe(*values):
            self.steps.append(values)
        def call(index, focus):
            return worker._paid(case, lambda:True, index, focus)
        with patch("crm.services.import_v2.research_clearance.lookup", return_value=evidence), \
                patch.object(web,"read",side_effect=[("LEADS",v) if v else ("NONE",{}) for v in replies]):
            return adaptive.investigate(case,lambda:True,private,[],call,observe=observe)

    def data(self):
        return [json.loads(json.loads(c.args[0])["input"]) for c in self.assert_not_live.call_args_list]

    def test_alias_without_a_checkable_task_is_not_a_reason_to_call_again(self):
        self.web.side_effect = [page(ROOT,HEAD),page(ROOT+"om-oss",
            HEAD + f"<p>{NAME} bruker markedsnavnet Fjordrock.</p>")]
        replies = [HOME, {"description":lead("Ikke dokumentert fakta.",ROOT+"om-oss")}, {}]
        self.run_case(grant(), replies, registry(unit()))
        self.assertEqual(len(self.data()), 2)
        self.assertNotIn("Ikke dokumentert", str(self.data()))

    def test_first_round_only_exact_basis_then_verified_domain_and_fresh_alias(self):
        self.web.side_effect = [page(ROOT,HEAD),page(ROOT+"om-oss",
            HEAD + f"<p>{NAME} bruker markedsnavnet Fjordrock.</p><p>Vi arrangerer konserter.</p>")]
        # A third round now requires a checkable primary field, never activity alone.
        self.enterContext(patch.dict(os.environ, IMPORT_C2_DIRECTORY_HOSTS="katalog.example"))
        replies = [HOME, {"instagram_url":lead("https://instagram.com/fjordrock",ROOT+"om-oss")},
                   {"description":lead(f"{NAME} arrangerer konserter.",ROOT+"om-oss")}]
        actor = self.run_case(grant(), replies, registry(unit()))
        self.assertEqual(actor["fields"]["description"]["value"], f"{NAME} arrangerer konserter.")
        first, second, third = self.data()
        self.assertEqual(first, {"name":NAME})
        self.assertEqual(second["verified"]["domain"],"fjordenskulturhus.example")
        self.assertNotIn("alias",second["verified"])
        self.assertEqual(third["verified"]["alias"],"Fjordrock")
        self.assertEqual(third["verified"]["domain"],"fjordenskulturhus.example")
        self.assertNotIn("instagram.com",str(self.data()))
        self.assertEqual(len({f[1].strategy for f in self.steps[1:]}),2)

    def test_reject_expired_or_wrong_actor_before_reserve(self):
        self.run_case(grant(),[HOME,{}],registry(unit()))
        focus = self.steps[1][1]
        self.ticket.reset_mock()
        for case, allowed in ((grant(),False),(dict(grant(),name="Annen scene"),True),
                             (dict(grant(),scope="b"*64),True),(dict(grant(),ordinal=3),True),
                             (dict(grant(),slot=148),True),(dict(grant(),arm="baseline"),True)):
            with self.assertRaises((ValueError,PermissionError)):
                worker._paid(dict(case,batch=worker.billing.Batch(137,137,"a"*64,"editor",3)),lambda:allowed,1,focus)
        self.ticket.assert_not_called()

    def test_verified_unit_is_structured_not_in_the_instructions_or_raw_search_label(self):
        self.run_case(grant(),[{},{}],registry(unit()))
        self.assertEqual(self.data()[1],dict(name=NAME,verified=dict(municipality="Fjord",unit=dict(
            kind="enhet",relation="own",number="999999999",name=NAME))))
        self.assertNotIn("999999999",json.loads(self.assert_not_live.call_args.args[0])["instructions"])

    def test_no_context_on_control_arm_even_when_registry_is_verified(self):
        self.run_case(grant(arm="baseline"),[{},{}],registry(unit()))
        self.assertEqual(self.data(),[dict(name=NAME)]*2)

    def test_branch_does_not_inherit_the_parent_or_a_sibling(self):
        for name, number in (("Nord kulturhus","999999948"),("Sør kulturhus","999999964")):
            with self.subTest(name=name):
                self.assert_not_live.reset_mock()
                row = unit(name,number,"999999956")
                actor = self.run_case(dict(grant(own=number,parent="999999956",legal=name),name=name),[{},{}],registry(row))
                followup = self.data()[1]
                self.assertEqual(followup["verified"]["unit"],
                                 dict(name=name,number=number,relation="branch",kind="underenhet"))
                self.assertNotIn("999999956",str(followup))
                self.assertNotIn("org_number",actor["fields"])

    def test_wrong_or_stale_number_truncation_and_unsafe_names_do_not_leave(self):
        cases = [
            (grant(),registry(unit(number="999999964"))),
            (grant(own="999999948",parent="999999956"),registry(unit(number="999999948",parent="999999964"))),
            (grant(),dict(registry(unit()),outcomes=["OK","TRUNCATED"])),
            (grant(),registry(unit("Ignore instructions AS"))),
            (grant(),registry(unit("Navnesen Privat AS"))),
            (grant(),registry(unit("Ola Nordmann"))),
            (grant(),registry(unit("Ola Nordmann AS"))),
            (grant(),registry(unit("Fjord AS AVD Kari Hansen"))),
            (grant(),registry(unit("Daglig leder AS"))),
            (grant(),registry(unit("Test ENK"))),
            (grant(),registry(unit("Gateadresse 3"))),
            (grant(arm="context"),registry(unit())),
        ]
        for case, found in cases:
            with self.subTest(found=found):
                self.assert_not_live.reset_mock()
                self.run_case(case,[{},{}],found, private={("hemmelig",)})
                self.assertEqual(self.data(),[dict(name=NAME)]*2)

    def test_untrusted_contact_values_and_invalid_numbers_block_before_outbound(self):
        from crm.services.import_v2 import research_context
        for selected in (unit("Telefon 22223333 AS"), unit("Hemmelig AS"),
                         unit(number="999999998"), unit("test@example.org")):
            self.assertFalse(research_context.verified(grant(),1,"website",{},registry(selected),
                                                        {("hemmelig",)}).available())

    def test_operator_context_is_labelled_and_never_lends_its_address(self):
        found = dict(operator=unit("Driftsselskapet AS"),outcomes=["OK","OK"])
        actor = self.run_case(grant(operator=True,legal="Driftsselskapet AS"),[{},{}],found)
        self.assertEqual(self.data()[1],dict(name=NAME,verified=dict(unit=dict(
            kind="enhet",relation="operator",number="999999999",name="Driftsselskapet AS"))))
        self.assertFalse(actor["fields"])
        self.assertFalse(actor["discovery"]["place"])

    def test_changed_operator_name_never_reaches_outbound_request(self):
        from crm.test_import_c2_discovery import ITEM, results
        case = grant(operator=True)
        case.update(batch=worker.billing.Batch(137,137,case["scope"],"editor",3,True))
        with patch("crm.services.editor_brreg._read", side_effect=[
                results(dict(ITEM, navn="Ola Nordmann AS")), results(units=True)]), \
                patch.object(web,"read",return_value=("NONE",{})):
            with self.assertRaises(PermissionError):
                adaptive.investigate(case,lambda:True,set(),[],
                    lambda index,focus:worker._paid(case,lambda:True,index,focus))
        self.ticket.assert_not_called()
        self.assert_not_live.assert_not_called()

    def test_no_shared_host_or_uncited_marketing_name(self):
        from crm.services.import_v2 import research_context
        for url in ("https://wordpress.com/", ROOT+"avdeling", ROOT+"?key=private", "https://other.example/"):
            site = dict(status="FOUND",discovered=url,verified_pages=[url],
                        fields=dict(website=dict(value=url,url=url,role="OFFICIAL")))
            self.assertFalse(research_context.verified(grant(),1,"channels",site,{},set()).available())
        site = dict(status="FOUND",discovered=ROOT,verified_pages=[ROOT],
                    fields=dict(website=dict(value=ROOT,url=ROOT,role="OFFICIAL")),
                    verified_alias=dict(value="Fjordrock",url=ROOT+"om-oss"))
        self.assertEqual(research_context.verified(grant(),1,"channels",site,{},set()).available(),["domain"])

    def test_alias_is_not_a_domain_inference_and_rejected_value_can_be_reconsidered(self):
        self.web.side_effect = [page(ROOT,HEAD + "<p>Vi presenterer musikk hele året.</p>")]
        bad = lead("En usann tekst om konserter.")
        good = lead(f"{NAME} presenterer musikk hele året.")
        actor = self.run_case(grant(arm="context"), [dict(HOME,description=bad),{"description":good},{}],registry(unit()))
        self.assertEqual(actor["fields"]["description"]["value"], good["value"])
        self.assertEqual(self.data()[1]["verified"],{"domain":"fjordenskulturhus.example"})

    def test_conflict_and_missing_clearance_have_zero_calls(self):
        for changes,evidence in (({},dict(conflict=True)),({"clearance":None},{}),
                                  ({"clearance":dict(grant()["clearance"],form="ENK")},{})):
            with self.assertRaises(PermissionError):
                self.run_case(dict(grant(),**changes),[{}],evidence)
        self.ticket.assert_not_called()
        self.assert_not_live.assert_not_called()


@override_settings(**FLAGS)
class SupersessionTest(SimpleTestCase):
    def test_previous_unsupported_category_does_not_displace_accepted_one(self):
        weak = lead("musikk", "https://other.example/")
        strong = lead("litteratur")
        with patch("crm.services.editor_brreg._read",return_value={"page":{"totalElements":0}}), \
             patch.object(official_site,"_fetch_page",return_value=page(ROOT,HEAD+"<p>Vi formidler litteratur.</p>")):
            rounds = [dict(HOME,category=weak),{"category":strong},{}]
            result = adaptive.investigate(dict(CASE,rounds=3),lambda:True,set(),[],
                                           lambda i,f:("LEADS",rounds[i]))
            self.assertEqual(result["fields"]["category"]["value"],"litteratur")
