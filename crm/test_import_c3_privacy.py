"""No live traffic. Scope deliberately includes a labelled actor and a linked person."""
import json
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import SimpleTestCase, TransactionTestCase, override_settings

from crm import test_import_enrichment_round2 as v2
from crm.services.import_v2 import enrichment, image_preparation, image_renewal, review, site_search


class RegisterPrivacy(SimpleTestCase):
    def test_enk_and_unresolved_department_do_not_return_contact_or_address(self):
        for slot, form in [(0, 'ENK'), (1, 'BEDR')]:
            item = dict(organisasjonsnummer="987654325", organisasjonsform={"kode": form},
                        navn="Prøveforetak", hjemmeside="https://private.example.org/",
                        forretningsadresse={"kommune": "Privat"}, naeringskode1={"kode": "90.010"})
            fetch = Mock(return_value=SimpleNamespace(body=json.dumps(item), final_url="https://example.org/"))
            status, data = enrichment.brreg_lookup(item['organisasjonsnummer'], slot, fetch=fetch)
            self.assertEqual(status, 'FOUND')
            self.assertEqual(set(data['values']), {'official_name','organization_number'})
            self.assertEqual(data['registry']['legal_form'], form)
            self.assertNotIn('municipality', data['registry'])


@override_settings(**v2.ReviewSuggestionTests._overridden_settings)
class NoOutboundTests(TransactionTestCase):
    create = v2.ReviewSuggestionTests.create
    command = v2.ReviewSuggestionTests.command
    start = v2.ReviewSuggestionTests.start
    setUp = v2.ReviewSuggestionTests.setup_transport

    def test_no_automatic_or_manual_lookup_for_uncleared_actor(self):
        for name in ('Prøveforetak ENK', 'Uavklart scene'):
            state = self.create({'AKTØRER':[{'actor_source_id':'a','name':name}]})
            runner = Mock(return_value=('NO_RESULT', []))
            scope = self.start(state, runner)
            runner.assert_not_called()
            detail = review.detail(**scope)
            self.assertIsNone(detail['site_search'])
            with self.assertRaises(review.ReviewError):
                site_search.search(**scope, expected_revision=0, public_name=name, transport=self.web)
            with self.assertRaises(image_preparation.ImagePreparationError):
                image_renewal.renew(**scope, organization_id=None, operation_id=uuid4(), query=name)
            self.images.assert_not_called()
            self.web.assert_not_called()

    def test_registered_actor_with_number_only_uses_the_register(self):
        state = self.create({"AKTØRER":[{"actor_source_id":"a","name":"Prøveforetak ENK",
                            "org_number":"999999999","website":"https://arena.example.org/"}]})
        runner = Mock(return_value=("NO_RESULT", {}))
        scope = self.start(state, runner)
        self.assertTrue(runner.called)
        self.assertTrue(all(c.args == ("BRREG",) and c.kwargs["slot"] in (0, 1) for c in runner.call_args_list))
        detail = review.detail(**scope)
        self.assertTrue(detail["external_restricted"])
        self.assertIsNone(detail["official_site"])
        self.assertIsNone(detail["site_search"])
        self.images.assert_not_called()

    def test_unresolved_name_cannot_be_used_for_name_search(self):
        state = self.create({"AKTØRER":[{"actor_source_id":"a","name":"Test Deltaker"}]})
        runner = Mock(return_value=("NO_RESULT", []))
        scope = self.start(state, runner)
        runner.assert_not_called()
        self.assertIsNone(review.detail(**scope)["brreg_search"])


class RegistryProof(SimpleTestCase):
    def resolve(self, item, *, parent=None, kind="enhet", count=None):
        from hashlib import sha256
        from crm import test_import_c2_discovery as data
        from crm.services.import_v2 import research_clearance
        def pin(number):
            return sha256(number.encode()).hexdigest()
        main = data.results(item) if parent is None else data.results(data.ITEM)
        sub = data.results(units=True) if parent is None else data.results(item, units=True)
        if count is not None:
            main = data.results(item, *[dict(data.ITEM, organisasjonsnummer="888888888")]*4)
            main["page"]["totalElements"] = count
        case = dict(name=data.NAME, place="", clearance=dict(form="AS", kind=kind,
                    legal_digest=pin(item["navn"]), unit_digest=pin(item["organisasjonsnummer"]),
                    parent_digest=pin(item["overordnetEnhet"]) if parent is not None else ""))
        with patch.object(data.editor_brreg, "_read", side_effect=[main, sub, parent]) as transport:
            result = research_clearance.lookup(case, frozenset(), lambda:True)
            self.assertNotIn(item["organisasjonsnummer"], transport.call_args_list[0].args[0])
            return result

    def test_department_verifies_owner_but_never_inherits_its_website_or_place(self):
        from crm.test_import_c2_discovery import ITEM, UNIT
        owner = dict(ITEM, organisasjonsnummer=UNIT["overordnetEnhet"], navn="Kulturstiftelsen AS",
                     hjemmeside="https://eier.example/", forretningsadresse={"kommune":"KYST","landkode":"NO"})
        result = self.resolve(UNIT, parent=owner, kind="underenhet")
        self.assertEqual(result["selected"]["municipality"], "Fjord")
        self.assertEqual(result["selected"]["number"], UNIT["organisasjonsnummer"])
        self.assertFalse(result["website"])
        for change in [dict(organisasjonsform={"kode":"ENK"}), dict(organisasjonsform=None),
                       dict(organisasjonsnummer=ITEM["organisasjonsnummer"])]:
            self.assertTrue(self.resolve(UNIT, parent=owner | change, kind="underenhet")["conflict"])

    def test_wrong_kind_status_or_truncated_listing_is_not_a_verified_link(self):
        from crm.test_import_c2_discovery import ITEM
        self.assertTrue(self.resolve(ITEM)["confirmed"])
        for item in (dict(ITEM, organisasjonsform={"kode":"ENK"}), dict(ITEM, konkurs=True)):
            self.assertTrue(self.resolve(item)["conflict"])
        with self.assertRaises(PermissionError):
            self.resolve(ITEM, kind="underenhet")
        self.assertFalse(self.resolve(ITEM, count=6)["confirmed"])
