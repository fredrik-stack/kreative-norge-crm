"""Synthetic web citations and first-party pages through the ordinary card and receipt."""
import json
import os
from pathlib import Path
import subprocess
from unittest.mock import patch
from uuid import uuid4

from django.test import LiveServerTestCase, SimpleTestCase, override_settings
from crm import test_import_research_card as card
from crm.test_c4_journey import NAME, ROOT
from crm.test_import_c2_discovery import results
from crm.test_import_research_sources import page
from crm.services import editor_brreg
from crm.services.import_v2 import official_site, research_build, research_discovery, research_web, review, schema

CASES = {
    "musikk": {
        "Artister & Band": "Vi gir ut egen musikk som band.",
        "Konsertarrangører": "Vi arrangerer konserter.",
        "Musikere": "Vi spiller som studiomusikere på innspillinger.",
        "Musikkbransjen": "Vi driver et plateselskap.",
    },
    "film": {
        "Produsent": "Vi er filmprodusent for norske dokumentarfilmer.",
        "Regi & Manus": "Vi skriver manus til dokumentarfilmer.",
        "Foto/ Lys": "Vi utfører lyssetting på filmopptak.",
        "Filmlyd": "Vi lager lyddesign for film.",
        "Filmproduksjon": "Vi produserer filmer.",
    },
    "kunst-design": {
        "Visuell kunst": "Vi skaper skulpturer i bronse.",
        "Grafisk design": "Vi utformer visuelle identiteter og trykksaker.",
        "Klesdesign": "Vi designer klær i ull.",
    },
    "scenekunst": {
        "Teater": "Vi produserer teaterforestillinger.",
        "Dans": "Vi viser danseforestillinger.",
    },
    "kreativ-teknologi": {"": "Vi utvikler interaktive kunstinstallasjoner."},
    "litteratur": {"": "Vi utgir diktsamlinger og romaner."},
}


def collect(parent, child, activity, *, cite=True, title=NAME):
    text, annotations = "", []
    for key, value in (("website", ROOT), ("category", parent), ("subcategory", child),
                       ("description", "Fjordgløtt arrangerer sirkus hver uke.")):
        if not value:
            continue
        text += f"{key} | {value} | "
        if cite or key == "website":
            annotations.append(dict(type="url_citation", url=ROOT, start_index=len(text), end_index=len(text)+3))
        text += "(1)\n"
    response = dict(status="completed", output=[
        dict(type="web_search_call", status="completed", action=dict(type="search")),
        dict(role="assistant", type="message", status="completed", content=[
            dict(type="output_text", text=text, annotations=annotations)])])
    parsed = research_web.read(response)
    html = f"<title>{title}</title><main><p>{activity}</p></main>"
    case = dict(ordinal=0, name=NAME, discover=True, site="", registry="", place="", directories=[])
    with patch.object(editor_brreg, "_read", side_effect=[results(), results(units=True)]), \
            patch.object(official_site, "_fetch_page", side_effect=lambda url, **kw: page(url, html)):
        research, site, listings, registry = research_discovery.discover(case, parsed, lambda: True, set())
        return research_build.build_actor(ordinal=0, name=NAME, website="", identity_confirmed=True,
            research=research, official=site, registry=registry, directories=listings, private=set(), tags=[])


@override_settings(IMPORT_V2_SITE_SEARCH_ENABLED=True, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True)
class Structure(SimpleTestCase):
    def test_contract_and_request(self):
        contract = json.loads((Path(__file__).resolve().parents[1]/"frontend/src/editorTaxonomyContract.json").read_text())
        self.assertEqual(list(CASES), list(contract))
        self.assertEqual(schema.CATEGORY_NAMES, {p:v["name"] for p,v in contract.items()})
        expected = {p:v["children"] for p,v in contract.items()}
        self.assertEqual({p:list(filter(bool, cases)) for p,cases in CASES.items()}, expected)
        body = json.loads(research_web.request(NAME, "", model=research_web.ASTRA, tools=8))
        self.assertIn(json.dumps(expected, ensure_ascii=False), body["instructions"])

    def test_block_unowned_or_unsupported_claims(self):
        for parent, cases in CASES.items():
            for child, activity in cases.items():
                with self.subTest(parent=parent, child=child):
                    for bad in (activity.replace("Vi ", "Nabohuset "), activity.replace(activity.split()[1]+" ", activity.split()[1]+" ikke ", 1)):
                        fields = collect(parent, child, bad)["fields"]
                        self.assertFalse({"category","subcategory"} & fields.keys())
        for parent, child, source in (
            ("musikk","Artister & Band","Vi presenterer et gjesteband som gir ut egen musikk."),
            ("film","Filmlyd","Vi viser en film med lyddesign av et annet studio."),
            ("film","Filmlyd","Vi lager ikke lyddesign for film."),
            ("film","Filmlyd","Vi lager lyddesign for film. Vi lager ikke lenger lyddesign for film."),
            ("film","Filmlyd","Vi selger billetter til filmfestivalen."),
        ):
            self.assertNotIn("subcategory", collect(parent,child,source)["fields"])
        for kw in (dict(cite=False),dict(title="Fjordgløttens venner")):
            self.assertNotIn("category", collect("film","Filmlyd","Vi lager lyddesign for film.",**kw)["fields"])

    def test_judgment_and_alternative_placement(self):
        fields = collect("musikk","Artister & Band","Vi gir ut egen musikk.")["fields"]
        self.assertNotIn("review",fields["category"])
        self.assertTrue(fields["subcategory"]["review"])
        fields = collect("film","Filmlyd","Vi jobber fast med filmlyd. Vi arrangerer konserter.")["fields"]
        self.assertEqual([v["value"] for v in fields["category"]["options"]], ["musikk","film"])
        self.assertEqual([v["value"] for v in fields["subcategory"]["options"]], ["Konsertarrangører","Filmlyd"])
        command = dict(stamp="s",fields=["category","subcategory"],confirmed=["category","subcategory"],
                       picks=dict(category=0,subcategory=1))
        from crm.services.import_v2 import research_package
        with self.assertRaises(review.ReviewError):
            research_package.selected({"card":{"research":dict(stamp="s",fields=fields)}},command)

    def test_specialty_is_not_a_credit_or_a_partner(self):
        for parent, label in schema.CATEGORY_NAMES.items():
            fields = collect(parent,"","Vi spesialiserer oss på "+label+".")["fields"]
            self.assertTrue(fields["category"]["review"])
        fields = collect("musikk","Artister & Band","Vi jobber med artister og band.")["fields"]
        self.assertNotIn("subcategory", fields)

    def test_second_activity_and_semantic_veto(self):
        first = "Vi lager lyddesign for film. "
        for line in ("Vi har sluttet med filmlyd.", "Vi lager ikke lenger filmlyd."):
            self.assertNotIn("category", collect("film","Filmlyd",first+line)["fields"])
        for body in (first,"Vi arrangerer konserter."):
            source = "</p><h2>Om morselskapet</h2><p>"+body
            self.assertNotIn("category", collect("film","Filmlyd",source)["fields"])
        both = collect("film","Filmlyd",first+"Vi gir ut egen musikk som band.")["fields"]
        self.assertEqual({o["value"] for o in both["category"]["options"]},{"musikk","film"})
        self.assertEqual({o["value"] for o in both["subcategory"]["options"]},{"Artister & Band","Filmlyd"})
        siblings = collect("film","Filmlyd",first+"Vi utfører lyssetting på filmopptak.")["fields"]
        self.assertEqual(siblings["category"]["value"],"film")
        self.assertEqual({o["value"] for o in siblings["subcategory"]["options"]},{"Foto/ Lys","Filmlyd"})

    def test_invalid_child_does_not_hide_supported_parent(self):
        fields = collect("film","Dans","Vi lager lyddesign for film.")["fields"]
        self.assertEqual(fields["category"]["value"],"film")
        self.assertNotIn("subcategory",fields)


@override_settings(**card.ResearchCardTests._overridden_settings, IMPORT_V2_SITE_SEARCH_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True, SESSION_COOKIE_SECURE=False,
                   CSRF_COOKIE_SECURE=False, ALLOWED_HOSTS=["localhost","127.0.0.1","testserver"])
class Card(LiveServerTestCase):
    host = "127.0.0.1"
    start = card.ResearchCardTests.start
    setUp = card.ResearchCardTests.setUp

    def create(self, rows):
        return card.ResearchCardTests.create(self, {"AKTØRER":[dict(actor_source_id="a", name=NAME)]})

    def configure(self):
        parent, child, activity, mode = self.example
        self.manifest.update(actors=[collect(parent,child,activity)], model_id=research_web.ASTRA)
        card.ResearchCardTests.configure(self)

    def check_card(self):
        parent, child, activity, mode = self.example
        self.start()
        data = review.detail(**self.card_scope)["card"]
        offer = data["research"]
        fields = offer["fields"]
        expected = {"category":parent}
        if child:
            expected["subcategory"] = child
        for key, value in expected.items():
            self.assertEqual(fields[key]["value"],value)
            self.assertEqual(fields[key]["provider"],"MODEL")
            self.assertEqual(fields[key]["urls"],[ROOT])
        self.assertNotIn("description",fields)
        if mode in ("child","omit_child"):
            self.assertFalse(fields["category"].get("confirm"))
            self.assertTrue(fields["subcategory"]["confirm"])
        if mode in ("pair","skip","switch"):
            self.assertTrue(fields["category"]["confirm"] and fields["subcategory"]["confirm"])
            self.assertNotIn("options", fields["category"])
        if mode and os.environ.get("C5_BROWSER") == "synthetic":
            self.user.set_password("synthetic-import-only")
            self.user.save()
            subprocess.run(["node","frontend/tests/e2e/c5-journey.mjs",self.live_server_url,
                            str(self.scope["job_id"]),mode],check=True,timeout=60)
            if mode == "switch":
                expected = {"category":"film","subcategory":None}
        else:
            names = [k for k in fields if not fields[k].get("confirm") or mode not in ("skip","omit_child")]
            selected = dict(stamp=offer["stamp"],fields=names,
                            confirmed=sorted(k for k in names if fields[k].get("confirm")))
            review.save(**self.args,operation_id=uuid4(),command=dict(type="CARD",action="APPROVE",
                stamp=data["stamp"],image_revision=data["image_revision"],research=selected))
        receipt = review.detail(**self.card_scope)["review"]
        self.assertEqual(receipt["status"],"APPROVED")
        saved = receipt["decisions"]["fields"]
        for key, value in expected.items():
            self.assertEqual(saved.get(key,{}).get("value"), None if mode=="skip" or (mode=="omit_child" and key=="subcategory") else value)


def example(*args):
    def check(self):
        self.check_card()
    check.example = args
    return check


for number,(parent,cases) in enumerate(CASES.items()):
    for index,(child,activity) in enumerate(cases.items()):
        mode = {"Filmlyd":"film","Grafisk design":"pair"}.get(child,"empty" if parent=="kreativ-teknologi" else "")
        setattr(Card, f"test_choice_{number}_{index}", example(parent,child,activity,mode))
Card.example = property(lambda self: getattr(self,self._testMethodName).example)
for action in ("skip","switch"):
    setattr(Card, "test_"+action, example("kunst-design","Grafisk design",CASES["kunst-design"]["Grafisk design"],action))
Card.test_child = example("musikk","Artister & Band","Vi gir ut egen musikk.","child")
Card.test_omit_child = example("musikk","Artister & Band","Vi gir ut egen musikk.","omit_child")
