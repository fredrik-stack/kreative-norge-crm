"""Synthetic, offline regression checks for the meaning of a mixed source row."""
from collections import Counter
from unittest.mock import Mock, patch
from uuid import uuid4
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_field_mapping as mapping, test_import_sheets as sheets, test_import_v2_start as fixture
from crm.models import ImportDraftRevision, ImportSearchAttempt
from crm.services.import_v2 import analysis, candidates, image_discovery, jobs, review_queue, schema, sources
from scripts.import_group_sample import extract


def mixed(**options):
    return dict(profile_type="mixed", entities={"AKTØRER": {"name": "Aktør"},
                "PERSONER": {"full_name": "Kontaktperson"}}, **options)


def pairs(titles):
    headers = ["Aktør", "Kontaktperson"] + (["Tittel"] if titles is not None else [])
    rows = [[f"Scene {i}", f"Person {i}"] + ([titles[i]] if titles is not None else []) for i in range(5)]
    spec = mixed(link_rows=True)
    if titles is not None:
        spec["entities"]["KOBLINGER"] = {"title": "Tittel"}
    return [headers, *rows], spec


def files(rows):
    yield "CSV", "CSV", "\n".join(";".join(row) for row in rows).encode()
    with patch.object(schema, "VERSION", ""), patch.object(schema, "SHEETS", {"Liste": rows[0]}):
        book = fixture.package({"Liste": [dict(zip(rows[0], r)) for r in rows[1:]]})
    yield "XLSX", "Liste", book
    yield "GOOGLE_SHEET", "Liste", sheets.copy(("Liste", rows))


class RowLinkTests(SimpleTestCase):
    def test_only_confirmed_pairs_include_every_titleless_row(self):
        for titles, legacy in [(None, 0), ([""] * 5, 0), (["Leder"] * 2 + [""] * 3, 2), (["Leder"] * 5, 5)]:
            rows, spec = pairs(titles)
            for kind, sheet, data in files(rows):
                with self.subTest(kind=kind, titles=titles):
                    source = sources.inspect(data, kind)
                    result = candidates.build(source, "CUSTOM", {sheet: spec})
                    self.assertEqual(Counter(c["type"] for c in result["candidates"]), dict(actor=5, person=5, link=5))
                    self.assertFalse(any(c["problems"] for c in result["candidates"]))
                    original = {key: val for key, val in spec.items() if key != "link_rows"}
                    old = candidates.build(source, "CUSTOM", {sheet: original})
                    self.assertEqual(sum(c["type"] == "link" for c in old["candidates"]), legacy)

    def test_stable_ids_repeated_channels_and_independent_profiles(self):
        table = sources.inspect(("Aktør;Kontaktperson;A;P;Epost;Tittel\n"
            "Scene;Ola;A1;P1;one@example.org;Leder\nScene;Ola;A1;P1;two@example.org;Leder\n"
            "Scene;Ola;A2;P1;one@example.org;Produsent\nScene;Ola;A2;P2;;\n"
            "Alene;;A3;;;\n;Alene;;P3;;").encode(), "CSV")
        spec = mixed(link_rows=True, contacts=[dict(kind="EMAIL", column="Epost", owners="person")])
        spec["entities"]["AKTØRER"]["actor_source_id"] = "A"
        spec["entities"]["PERSONER"]["person_source_id"] = "P"
        spec["entities"]["KOBLINGER"] = {"title": "Tittel"}
        parsed = candidates.build(table, "CUSTOM", {"CSV": spec})["candidates"]
        self.assertEqual(Counter(c["type"] for c in parsed), dict(actor=3, person=3, link=3))
        self.assertEqual([c["fields"].get("title") for c in parsed if c["type"] == "link"],
                         ["Leder", "Produsent", None])
        self.assertFalse(any(c["problems"] for c in parsed))
        self.assertEqual(len(next(c for c in parsed if c["key"] == "person:P1")["contacts"]), 2)

    def test_conflicting_explicit_reference_is_never_overwritten(self):
        src = sources.inspect(b"A;P;Actor;Person;Ref\na;p;Scene;Ola;b\nb;q;Other;Anders;b", "CSV")
        fields = {"AKTØRER": {"actor_source_id": "A", "name": "Actor"},
                  "PERSONER": {"person_source_id": "P", "full_name": "Person"},
                  "KOBLINGER": {"actor_source_id": "Ref"}}
        mapping = {"CSV": dict(profile_type="mixed", link_rows=True, entities=fields)}
        with self.assertRaisesMessage(sources.SourceError, "ROW_REFERENCE_CONFLICT"):
            candidates.build(src, "CUSTOM", mapping)

    def test_later_explicit_link_id_and_actor_reference_survive_row_reordering(self):
        spec = mixed(link_rows=True)
        spec["entities"]["AKTØRER"]["actor_source_id"] = "A"
        spec["entities"]["PERSONER"]["person_source_id"] = "P"
        spec["entities"]["KOBLINGER"] = {"link_source_id": "K"}
        rows = ["Scene;Ola;A1;P1;", ";Ola;A1;P1;L1", ";Kari;A1;P2;L2", ";Eli;;P3;"]
        for order in (rows, rows[::-1]):
            src = sources.inspect(("Aktør;Kontaktperson;A;P;K\n"+"\n".join(order)).encode(), "CSV")
            result = candidates.build(src, "CUSTOM", {"CSV": spec})["candidates"]
            links = {c["source_id"]: c["fields"]["person_source_id"] for c in result if c["type"]=="link"}
            self.assertEqual(links, {"L1": "P1", "L2": "P2"})
            self.assertFalse(any(c["problems"] for c in result))

    def test_generated_keys_must_not_merge_with_explicit_ids(self):
        spec = mixed(link_rows=True)
        spec["entities"]["AKTØRER"]["actor_source_id"] = "ID"
        src = sources.inspect("Aktør;Kontaktperson;ID\nScene;Ola;\nScene;Eli;CSV:2:actor".encode(), "CSV")
        with self.assertRaisesMessage(sources.SourceError, "ROW_REFERENCE_CONFLICT"):
            candidates.build(src, "CUSTOM", {"CSV": spec})

    def test_subset_follows_only_selected_edges_even_for_shared_contact_and_equal_ids(self):
        data = {"AKTØRER": [dict(actor_source_id=i, name="Scene "+i) for i in ("A", "B")],
                "PERSONER": [dict(person_source_id="B", full_name="Ola", contact_source_id="C",
                                  contact_value="one@example.org", contact_type="EMAIL")],
                "KOBLINGER": [dict(link_source_id=i, actor_source_id=i, person_source_id="B", contact_source_id="C")
                              for i in ("B", "A")],
                "STEDER": [dict(place_assignment_source_id=t, entity_type=t, entity_source_id="B",
                                original_place_value="Alta") for t in ("actor", "person")]}
        sample = extract(fixture.package(data), ["A"])
        source = sources.inspect(sample, "XLSX")
        self.assertEqual(source["contract"], schema.VERSION)
        self.assertEqual([c["key"] for c in candidates.build(source, "PACKAGE", {})["candidates"]],
                         ["actor:A", "person:B", "link:A", "place:person"])


@override_settings(**fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
    IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
    SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True, IMPORT_V2_IMAGE_NETWORK_ENABLED=False,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False, IMPORT_GOOGLE_CLIENT_ID=sheets.CLIENT)
class RowJourneyTests(TransactionTestCase):
    setUp = fixture.ImportStartTests.setUp
    create = fixture.ImportStartTests.create
    command = fixture.ImportStartTests.command
    start = mapping.MappingJourneyTests.start

    @override_settings(IMPORT_V2_SITE_SEARCH_ENABLED=True, BRAVE_IMAGE_SEARCH_API_KEY="fixture-only",
                       IMPORT_V2_IMAGE_NETWORK_ENABLED=True, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True)
    def test_people_only_keep_all_contacts_without_external_search(self):
        self.choices["enrichment"] = "EXTENDED"
        self.enterContext(override_settings(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk))
        provider = Mock(side_effect=AssertionError("person sent to provider"))
        for count, kind, branch in [(29, "XLSX", "CUSTOM"), (11, "XLSX", "CHECKIN"), (12, "GOOGLE_SHEET", "CUSTOM")]:
            with self.subTest(count=count):
                if count == 29:
                    content = mapping.workshop()
                    spec = mapping.participants("Epostadresse", "Telefonnummer")
                    spec["ignored"] = ["Adresse", "Sted", "Fylke", "Hvor vil du delta?"]
                else:
                    rows = [["Navn", "E-post", "Telefon"], *mapping.people(count)]
                    content = next(data for fmt, _, data in files(rows) if fmt == kind)
                    spec = mapping.participants()
                state = self.create(format=kind, branch=branch, content=content)
                state = self.command(state, dict(kind="MAPPING", mapping={"Liste": spec}))
                self.assertEqual(state["summary"]["counts"], dict(person=count, actor=0, link=0, place=0))
                self.assertEqual(sum(len(c["contacts"]) for c in state["payload"]["candidates"]), count * 2)
                scope = dict(self.ctx, job_id=state["id"])
                analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4())
                while analysis.run_one(provider_runner=provider):
                    pass
                page = review_queue.page(**scope, revision=state["revision"], cards=True)
                provider.assert_not_called()
                self.assertEqual(page["total"], count)
                self.assertFalse(ImportSearchAttempt.objects.exists())

    def test_ambiguous_rows_need_confirmation_and_cannot_silently_merge(self):
        state = self.create(content="Aktør;Kontaktperson\nScene;Ola\nScene;Kari\nScene;Ola".encode(),
                            format="CSV", branch="CUSTOM")
        job = dict(self.ctx, job_id=state["id"], expected_revision=state["revision"])
        api = APIClient()
        api.force_authenticate(self.user)
        url = f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{state['id']}/source/"
        missing = api.post(url, dict(expected_revision=state["revision"], mapping={"CSV": mixed()}), format="json")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.json()["code"], "ROW_MEANING_REQUIRED")
        spec = {"CSV": mixed(link_rows=True)}
        preview = jobs.preview_mapping(**job, mapping=spec)
        self.assertTrue(preview["groups_pending"])
        self.assertEqual(preview["main_cards"], 3)
        self.assertEqual([(q["key"], q["rows"]) for q in preview["row_groups"]],
                         [("actor:2", [2, 3, 4]), ("person:2", [2, 4])])
        with self.assertRaisesMessage(jobs.DraftError, "ROW_GROUP_REQUIRED"):
            self.command(state, dict(kind="MAPPING", mapping=spec))
        spec["CSV"]["row_groups"] = {"actor:2": True, "person:2": False}
        grouped = jobs.preview_mapping(**job, mapping=spec)
        self.assertFalse(grouped["groups_pending"])
        self.assertEqual(grouped["counts"], dict(actor=1, person=3, link=3, place=0))
        saved = self.command(state, dict(kind="MAPPING", mapping=spec))
        page = review_queue.page(**self.start(saved), cards=True)
        self.assertEqual(grouped["main_cards"], page["total"])
        self.assertEqual(page["rows"][0]["person_count"], 3)

    def test_google_copy_remaps_without_reloading_and_all_queues_have_five_actor_cards(self):
        rows, spec = pairs(None)
        for fmt, sheet, data in files(rows):
            state = self.create(content=data, format=fmt, branch="CUSTOM")
            job = dict(self.ctx, job_id=state["id"])
            independent = {sheet: mixed(link_rows=False)}
            state = self.command(state, dict(kind="MAPPING", mapping=independent))
            self.assertEqual(state["summary"]["main_cards"], 10)
            previous = self.start(state)
            self.assertEqual(review_queue.page(**previous, cards=True)["total"], 10)
            with override_settings(IMPORT_GOOGLE_CLIENT_ID=""):
                preview = jobs.preview_mapping(**job, expected_revision=state["revision"], mapping={sheet: spec})
                self.assertEqual(preview["main_cards"], 5)
                self.assertTrue(preview["correction"] and preview["analyzed"])
                new = self.command(state, dict(kind="REMAP", basis=preview["basis"], mapping={sheet: spec}))
                self.assertEqual(new["source_id"], state["source_id"])
                self.assertEqual(jobs.read(**job), new)
                self.assertEqual(ImportDraftRevision.objects.get(job_id=state["id"],
                                 revision=state["revision"]).payload["mapping"], independent)
                with patch.object(image_discovery, "invoke", side_effect=AssertionError):
                    page = review_queue.page(**self.start(new), cards=True)
                self.assertEqual(page["total"], 5)
                self.assertEqual([r["person_count"] for r in page["rows"]], [1] * 5)
