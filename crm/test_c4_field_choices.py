"""The client selects a documented alternative by index, never by supplying its value."""
from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.utils import timezone
from django.test import TransactionTestCase, override_settings

from crm import test_import_research_card as fixture
from crm.services.import_v2 import research_build, research_package, review


@override_settings(**fixture.ResearchCardTests._overridden_settings)
class C4FieldTests(TransactionTestCase):
    setUp = fixture.ResearchCardTests.setUp
    create = fixture.ResearchCardTests.create
    configure = fixture.ResearchCardTests.configure
    start = fixture.ResearchCardTests.start
    command = fixture.ResearchCardTests.command

    def configure_options(self):
        second = fixture.proposed("info@scene.example.org", "OFFICIAL")
        self.fields["email"]["options"] = [deepcopy(self.fields["email"]), second]
        self.fields["description"]["review"] = True
        self.file.unlink()
        self.configure()
        self.start()

    def test_alternatives_require_fresh_explicit_choice_and_only_one_persists(self):
        self.configure_options()
        command = self.command(["email"])
        for changes in ({}, {"confirmed":["email"]}, {"picks":{"email":1}},
                        *({"confirmed":["email"],"picks":{"email":x}} for x in (True,-1,2,"1",None))):
            with self.subTest(changes=changes), self.assertRaises(review.ReviewError):
                review.save(**self.args, operation_id=uuid4(),
                            command=command | {"research":command["research"] | changes})
        command["research"].update(confirmed=["email"], picks={"email":1})
        with patch.object(timezone, "now", return_value=timezone.now()+timedelta(days=1)):
            with self.assertRaises(review.ReviewError):
                review.save(**self.args, operation_id=uuid4(), command=command)
        result = review.save(**self.args, operation_id=uuid4(), command=command)
        fields = result["review"]["decisions"]["fields"]
        self.assertEqual(fields["email"]["value"], "info@scene.example.org")
        self.assertNotIn("options", fields["email"])
        self.assertNotIn("description", fields)

    def test_reviewed_text_can_be_skipped_or_edited_without_claiming_source_verification(self):
        self.configure_options()
        command = self.command(["description"])
        with self.assertRaises(review.ReviewError):
            review.save(**self.args, operation_id=uuid4(), command=command)
        edit = dict(type="FIELD", field="description", mode="VALUE", value="Min egen tekst.",
                    research_edit={"stamp":command["research"]["stamp"]})
        result = review.save(**self.args, operation_id=uuid4(), command=edit)
        field = result["review"]["decisions"]["fields"]["description"]
        self.assertTrue(field["model_edited"])
        self.assertEqual(field["model_source"], "MODEL")
        self.assertEqual(field["value"], edit["value"])
        with self.assertRaises(review.ReviewError):
            review.save(**dict(self.args, expected_revision=1), operation_id=uuid4(), command=command)
        self.assertNotIn("description", review.detail(**self.card_scope)["card"]["research"]["fields"])

    def test_several_local_contacts_survive_packaging_but_never_default(self):
        url = fixture.trial.URL
        local = dict(status="FOUND", fields=dict(website=dict(value=url,url=url,role="OFFICIAL")),
                     options=dict(email=[dict(value=x+"@scene.example.org", url=url, role="MAILBOX")
                                         for x in ("post","info")]))
        actor = research_build.build_actor(ordinal=0, name=fixture.trial.NAME, website=url,
            identity_confirmed=True, research=("NONE",{}), official=local, private=set(), tags=[])
        fields = research_package._actor(actor,{0:fixture.trial.NAME},set())["fields"]
        self.assertTrue(fields["email"]["confirm"])
        self.assertEqual(len(fields["email"]["options"]), 2)
