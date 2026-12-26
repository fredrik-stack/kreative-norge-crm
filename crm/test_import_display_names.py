from copy import deepcopy

from django.test import SimpleTestCase

from crm.services.import_v2 import candidates, display_names, review_choices, rules


class NameProposalTests(SimpleTestCase):
    def test_preserves_case_and_diacritics(self):
        for source, expected in [
            ("NORDNORSK JAZZKLUBB AS", "Nordnorsk Jazzklubb AS"),
            ("ÅSE EKSEMPEL", "Åse Eksempel"), ("TROMSØ", "Tromsø"),
            ("ÆRLIG-ØYVIND O’NEILL", "Ærlig-Øyvind O’Neill"), ("o'brien", "O'Brien"),
            ("GUOVDAGEAIDNU", "Guovdageaidnu"), ("ČÁHPPES", "Čáhppes"),
            ("NRK SÁPMI", "NRK Sápmi"), ("dama Di", "dama Di"), ("iTromsø", "iTromsø"),
            ("nord-norge", "Nord-Norge"), ("DJ ÅSE", "DJ Åse"), ("Å", "Å"),
        ]:
            with self.subTest(source=source):
                self.assertEqual(display_names.proposal(source), expected)

    def test_business_name_source_alias_survives_header_case(self):
        source = {"sheets": {"Ark": {"headers": ["VIRKSOMHETSNAVN"], "rows": []}}}
        self.assertEqual(candidates.mapping_suggestions(source)["Ark"][0]["target"], ["AKTØRER", "name"])

    def test_short_place_is_not_a_company_suffix(self):
        self.assertEqual(display_names.proposal("ÅS", kind="place"), "Ås")
        self.assertEqual(display_names.proposal("nordlys scene as"), "Nordlys Scene AS")

    def test_source_provenance_and_explicit_edit_survive_rules(self):
        values = {"Navn": "NORDLYS SCENE AS", "By": "TROMSØ"}
        source = {"sheets": {"Ark": {"headers": list(values), "rows": [{"row": 2, "values": values}]}}}
        before = deepcopy(source)
        mapping = {"Ark": {"entities": {"AKTØRER": {"name": "Navn"}, "STEDER": {"original_place_value": "By"}}}}
        result = candidates.build(source, "CUSTOM", mapping)
        actor, place = rules.effective(dict(result, rules=[], settings={"phone_country": "", "enrichment": "NONE"}))
        self.assertEqual(actor["original_fields"], {"name": values["Navn"]})
        self.assertEqual(actor["fields"]["name"], "Nordlys Scene AS")
        self.assertEqual(place["original_fields"], {"original_place_value": "TROMSØ"})
        self.assertEqual(place["fields"]["original_place_value"], "Tromsø")
        self.assertEqual(source, before)
        decision = {"fields": {"name": {"mode": "VALUE", "value": "nordLYS"}}}
        self.assertEqual(review_choices.effective_value(actor, decision, "name"), "nordLYS")
        self.assertIsNone(review_choices.effective_value(actor, {"fields": {"name": {"mode": "KEEP"}}}, "name"))

    def test_conflicts_and_ids_remain_literal(self):
        candidate = {"type": "person", "source_id": "CODE", "fields": {"full_name": "IDA NORD", "title": "CEO"},
                     "conflicts": {"full_name": ["IDA NORD", "Ida Nord"]}}
        display_names.suggest(candidate)
        self.assertEqual(candidate["fields"], {"full_name": "Ida Nord", "title": "CEO"})
        self.assertEqual(candidate["source_id"], "CODE")
        self.assertEqual(candidate["conflicts"]["full_name"], ["IDA NORD", "Ida Nord"])
