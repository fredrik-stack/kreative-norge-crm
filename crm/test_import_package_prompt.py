from io import BytesIO
from zipfile import ZipFile

from django.test import SimpleTestCase
from crm.services.geography import DEFAULT_RULES
from crm.services.import_v2 import schema, sources, candidates
from crm.test_import_v2_start import package


class PackageTests(SimpleTestCase):
    def test_editor_and_import_use_identical_order_names_and_parents(self):
        import json
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "frontend/src/editorTaxonomyContract.json"
        editor = json.loads(path.read_text(encoding="utf-8"))
        contract = schema.contract()
        self.assertEqual(list(editor), list(contract["categories"]))
        for slug, group in editor.items():
            self.assertEqual(group["name"], contract["categories"][slug])
            self.assertEqual(group["children"], list(contract["subcategories"][slug]))


    def test_instructions_match_accepted_contract_and_exclude_the_order(self):
        prompt = schema.ai_prompt().encode("utf-8").decode("utf-8")
        self.assertTrue(prompt.startswith("KREATIVE NORGE  |  KLARGJØR IMPORTPAKKE"))
        self.assertIn(schema.PROMPT_REVISION, prompt)
        self.assertNotIn("BESTILLING TIL CODEX", prompt)
        self.assertNotIn("AGENTS.md", prompt)
        template = sources.inspect(sources.template(), "XLSX")
        self.assertEqual(template["contract"], schema.VERSION)
        for name, sheet in template["sheets"].items():
            self.assertIn(name + "\n" + ", ".join(sheet["headers"]), prompt)
        self.assertIn('wb.properties.identifier = "' + schema.VERSION + '"', prompt)
        self.assertEqual({code for _,code,_ in DEFAULT_RULES}, set(schema.AREAS))
        self.assertEqual({slug for _,_,slug in DEFAULT_RULES}, set(schema.OFFICES))
        self.assertEqual(len(DEFAULT_RULES), 16)
        for _, code, slug in DEFAULT_RULES:
            line = next(line for line in prompt.splitlines() if line.startswith("• Musikkontoret " + schema.OFFICES[slug]))
            self.assertIn(schema.AREAS[code], line)
        for category, values in schema.SUBCATEGORIES.items():
            self.assertIn(category.ljust(19) + ", ".join(values), prompt)

    def parse(self, content):
        return candidates.build(sources.inspect(content, "XLSX"), "PACKAGE", {})

    def test_real_xlsx_metadata_columns_formula_external_and_text_values(self):
        raw = package({"AKTØRER":[dict(actor_source_id="a", name="Demo", website="https://test.example.org/",
                                        email="post@example.org", is_published="false")]})
        actor = self.parse(raw)["candidates"][0]
        self.assertIs(actor["fields"]["is_published"], False)
        self.assertEqual(actor["fields"]["email"], "post@example.org")
        self.assertEqual(actor["fields"]["website"], "https://test.example.org/")
        for file, old, change, code in [
            ("docProps/core.xml", b"KN_IMPORT/1", b"", "KN_IMPORT_VERSION"),
            ("xl/worksheets/sheet1.xml", b"actor_source_id", b"unknown_id", "KN_IMPORT_COLUMNS"),
            ("xl/worksheets/sheet1.xml", b"<is>", b"<f>1+1</f><is>", "XLSX_FORMULA"),
            ("xl/_rels/workbook.xml.rels", b"<Relationship ", b'<Relationship TargetMode="External" ', "XLSX_EXTERNAL"),
            ("xl/workbook.xml", b"</sheets>", b'<sheet name="Ekstra" sheetId="5" r:id="r1"/></sheets>', "KN_IMPORT_VERSION"),
        ]:
            with self.subTest(file=file,code=code):
                out = BytesIO()
                with ZipFile(BytesIO(raw)) as book, ZipFile(out, "w") as edited:
                    for key in book.namelist():
                        data = book.read(key)
                        if key == file:
                            self.assertIn(old, data)
                            data = data.replace(old, change, 1)
                        edited.writestr(key, data)
                with self.assertRaisesRegex(sources.SourceError, code):
                    self.parse(out.getvalue())

    def test_owner_conflict_and_independent_explicit_false(self):
        data = self.parse(package({
            "AKTØRER":[dict(actor_source_id="a", name="Demo")],
            "PERSONER":[dict(person_source_id=p, full_name="Demo " + p, contact_source_id=c,
                             contact_type="EMAIL", contact_value=p+"@example.org")
                        for p,c in (("p","only-p"),("p","duplicate"),("q","duplicate"))],
            "KOBLINGER":[dict(actor_source_id="a", person_source_id="q", link_source_id="l", publish_person="false",
                              contact_source_id="only-p", publish_contact="")],
        }))
        codes = {issue["code"] for row in data["candidates"] for issue in row["problems"]}
        self.assertTrue({"CONTACT_ID_OWNER_CONFLICT", "CONTACT_REFERENCE_WRONG_PERSON"} <= codes)
        link = next(item for item in data["candidates"] if item["type"] == "link")
        self.assertIs(link["fields"]["publish_person"], False)
        self.assertNotIn("publish_contact", link["contact_choices"][0])
