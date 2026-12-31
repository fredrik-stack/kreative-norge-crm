"""End-to-end C1 checks. Synthetic data, private temp directory, no network."""
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, TransactionTestCase, override_settings

from crm import test_import_research_card as base, test_import_row_links as formats
from crm.models import ImportModelOffer
from crm.services.import_v2 import (
    completion_plan, model_provider, research_automation as worker, research_build, research_campaign as campaign,
    research_package, research_web, review, search_selection, site_search,
)


@override_settings(
    **base.fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True, BRAVE_SHARED_BUDGET_ENABLED=False,
    PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", IMPORT_WORKER_ENVIRONMENT="staging",
    IMPORT_MODEL_SCOPE="", DEBUG=False,
)
class AutomaticTests(TransactionTestCase):
    create = base.ResearchCardTests.create
    def start(self, selected=True, *, ordinals=None):
        base.ResearchCardTests.start(self, selected, ordinals=ordinals)
        if selected:
            for ordinal in ordinals or [0]:
                self.assertEqual(search_selection.dispatch(**dict(self.args, ordinal=ordinal),
                                 purpose="MODEL")["status"], "PENDING")

    def test_analysis_and_reads_never_start_worker(self):
        base.ResearchCardTests.start(self)
        self.assertFalse(worker.run_one())
        self.assertNotIn("research_status", review.detail(**self.card_scope)["card"])
        self.assertFalse(worker.run_one())
        for _ in range(2):
            self.assertEqual(search_selection.dispatch(**self.args, purpose="MODEL")["status"], "PENDING")
        self.assertTrue(worker.run_one())
        self.assertFalse(worker.run_one())

    command = base.ResearchCardTests.command
    configure = base.ResearchCardTests.configure

    def setUp(self):
        base.ResearchCardTests.setUp(self)
        self.enterContext(patch.object(worker, "ROOT", Path(self.tmp.name)))
        self.enterContext(patch.object(worker, "FIRST_JOB", 1))
        case = dict(ordinal=0, name=base.trial.NAME, slot=106, place="", site=base.trial.URL,
                    directories=[], registry="")
        grant = {k:v for k,v in self.manifest.items() if k in {*self.scope, "revision", "basis"}}
        grant.update(cases=[case], agreement=self.agreement.pk, issued=self.manifest["issued_at"],
                     expires=self.manifest["expires_at"], mode="fixture")
        raw = json.dumps(grant).encode()
        path = worker.ROOT/"grant.json"
        path.write_bytes(raw)
        path.chmod(0o400)
        self.enterContext(patch.dict(os.environ, IMPORT_RESEARCH_STAGING_JOB_ID="",
            IMPORT_C1_JOB_ID=str(self.scope["job_id"]), IMPORT_C1_SHA256=hashlib.sha256(raw).hexdigest(),
            IMPORT_C1_MODE="fixture"))

    @override_settings(IMPORT_GOOGLE_CLIENT_ID=formats.sheets.CLIENT)
    def test_file_branches_use_the_same_worker(self):
        rows, spec = formats.pairs(None)
        for fmt, sheet, data in formats.files(rows):
            with self.subTest(fmt=fmt):
                state = self.create(content=data, format=fmt, branch="CUSTOM")
                state = base.fixture.ImportStartTests.command(self,state,
                    dict(kind="MAPPING",mapping={sheet:spec}))
                self.scope = dict(self.ctx,job_id=state["id"])
                self.args = dict(self.scope,revision=state["revision"],ordinal=0,expected_revision=0)
                basis = base.rules.effective(state["payload"])
                ordinal = next(i for i,c in enumerate(basis) if c["type"]=="actor")
                original = json.loads((worker.ROOT/"grant.json").read_bytes())
                original.update(**self.scope,revision=state["revision"],basis=base.jobs.digest(basis))
                original["cases"][0].update(name=basis[ordinal]["fields"]["name"],ordinal=ordinal)
                raw = json.dumps(original).encode()
                path = worker.ROOT/"grant.json"
                path.chmod(0o600)
                path.write_bytes(raw)
                with patch.dict(os.environ,IMPORT_C1_JOB_ID=str(state["id"]),
                                IMPORT_C1_SHA256=hashlib.sha256(raw).hexdigest()):
                    self.start(ordinals=[ordinal])
                    self.assertTrue(worker.run_one())
                    card = review.detail(**dict(self.card_scope,**self.scope,revision=state["revision"],ordinal=ordinal))["card"]
                    self.assertIn("instagram_url",card["research"]["fields"])
                    self.assertEqual(len(card["contacts"]),1)
                    self.assertFalse(worker.run_one())
                    self.assertFalse(model_provider.send.called)

    def test_single_claim_actor_person_link_and_expiry(self):
        overview = search_selection.preview(**self.scope)
        self.assertTrue(overview["model"]["automatic"] and overview["model"]["simulated"])
        self.assertEqual(overview["model"]["max_usd"], 0)
        self.start()
        self.assertEqual(review.detail(**self.card_scope)["card"]["research_status"], "PENDING")
        self.assertTrue(worker.run_one())
        self.assertFalse(worker.run_one())
        self.assertFalse(model_provider.send.called)
        card = review.detail(**self.card_scope)["card"]
        self.assertTrue(card["simulated"])
        queue = base.review_queue.page(**{k:v for k,v in self.card_scope.items() if k not in ("ordinal","card")},cards=True)
        self.assertTrue(queue["rows"][0]["automatic_research"])
        self.assertFalse(queue["rows"][0].get("model_pending"))
        self.assertEqual(set(card["research"]["fields"]), {"website", "category", "instagram_url"})
        request = dict(self.args, card=True, operation_id=uuid4(), command=self.command())
        saved = review.save(**request)
        self.assertEqual(review.save(**request)["review"], saved["review"])
        for item in (saved, *[saved["card"]["contacts"][0][key] for key in ("person","link")]):
            self.assertEqual(item["review"]["status"], "APPROVED")
        os.environ.pop("IMPORT_C1_JOB_ID")
        for path in worker.ROOT.glob("offer-*"):
            path.unlink()
        after = review.detail(**self.card_scope)
        self.assertEqual(after["review"]["decisions"]["fields"]["instagram_url"]["model_urls"], [base.trial.URL])
        self.assertTrue(completion_plan.model_trial(self.scope["job_id"]))

    def test_future_job_batch_uses_the_same_pinned_input_in_api_and_worker(self):
        path = worker.ROOT / "grant.json"
        grant = json.loads(path.read_bytes())
        path.chmod(0o600)
        grant["cases"][0]["slot"] = 111
        def configure(batch):
            raw = json.dumps(grant | {"batch": batch}).encode()
            path.write_bytes(raw)
            os.environ["IMPORT_C1_SHA256"] = hashlib.sha256(raw).hexdigest()
        batch = dict(version=2, first=111, last=111, kind="editor")
        for invalid in (dict(version=1), dict(kind="operator"), dict(last=116),
                        dict(last=112), dict(first=110), dict(first=112, last=112)):
            configure(batch | invalid)
            self.assertFalse(search_selection.preview(**self.scope)["available"])
        configure(batch)
        self.assertTrue(search_selection.preview(**self.scope)["available"])
        self.start()
        self.assertTrue(worker.run_one())
        self.assertIn("research", review.detail(**self.card_scope)["card"])
        model_provider.send.assert_not_called()

    def test_no_traffic_on_decline_or_reopening(self):
        self.start(selected=False)
        self.assertFalse(worker.run_one())
        self.assertNotIn("research", review.detail(**self.card_scope)["card"])
        self.assertTrue(completion_plan.model_trial(self.scope["job_id"]))

    def test_revoked_before_execution(self):
        self.start()
        os.environ["IMPORT_C1_SHA256"] = "0"*64
        with patch.object(worker, "_gather", side_effect=AssertionError) as fetch:
            worker.run_one()
        fetch.assert_not_called()
        self.assertFalse(worker.run_one())
        self.assertFalse(ImportModelOffer.objects.filter(status="RESEARCH").exists())

    def test_late_offer_cannot_overwrite_or_enter_a_submitted_approval(self):
        self.start()
        review.save(**self.args, operation_id=uuid4(), command=dict(type="FIELD",field="instagram_url",
                    mode="VALUE",value="https://instagram.com/redigert"))
        card = review.detail(**self.card_scope)["card"]
        worker.run_one()
        self.assertNotIn("instagram_url",review.detail(**self.card_scope)["card"]["research"]["fields"])
        saved = review.save(**dict(self.args, expected_revision=1), operation_id=uuid4(),
            command=dict(type="CARD", action="APPROVE", stamp=card["stamp"], image_revision=card["image_revision"]))
        self.assertNotIn("website", saved["review"]["decisions"]["fields"])
        self.assertEqual(saved["review"]["decisions"]["fields"]["instagram_url"]["value"],
                         "https://instagram.com/redigert")

    def test_directory_requires_explicit_action_and_source_survives(self):
        self.start()
        url = "https://oversikt.example.org/oversikt"
        result = dict(status="FOUND",profile_sources={"facebook_url":{"https://facebook.com/scene":url}})
        with patch.object(worker, "_gather", return_value=(("NONE",{}),{},[result],None)):
            worker.run_one()
        command = self.command(["facebook_url"])
        with self.assertRaisesMessage(review.ReviewError, "INVALID_REVIEW_COMMAND"):
            review.save(**self.args, operation_id=uuid4(), command=command)
        command["research"]["confirmed"] = ["facebook_url"]
        saved = review.save(**self.args, operation_id=uuid4(), command=command)
        self.assertEqual(saved["review"]["decisions"]["fields"]["facebook_url"]["model_urls"],[url])


class EvidenceTests(SimpleTestCase):
    def test_unseen_model_citation_is_not_a_verified_local_page(self):
        site = "https://scene.example.org/"
        case = dict(name="Eksempelscenen", site=site, directories=[], registry="")
        leads = {"category":{"urls":[site]}, "description":{"urls":[site, site+"andre"]}}
        with patch.object(worker, "_paid", return_value=("LEADS",leads)), \
                patch.object(worker.research_sources,"enabled",return_value=True), \
                patch.object(worker.research_sources,"official",return_value={"verified_pages":[site]}):
            research, _, _, _ = worker._gather(case, "live", lambda: True)
        self.assertEqual(list(research[1]), ["category"])

    def test_register_without_a_website_and_catalogue_disagreement(self):
        url = "https://data.brreg.no/enhetsregisteret/api/enheter/999999999"
        profile = "https://facebook.com/profile.php?id=123456"
        args = dict(ordinal=2,name="Eksempelscenen",website="",identity_confirmed=True,
                    research=("NO_SEARCH",{}),official={},private=set(),tags=[])
        registry = dict(confirmed=True, value="999999999",url=url,profiles={"facebook_url":profile})
        actor = research_build.build_actor(**args,registry=registry)
        self.assertEqual(actor["fields"]["facebook_url"],dict(value=profile,provider="BRREG",urls=[url]))
        self.assertEqual(research_web._value("facebook_url",profile), profile)
        catalogs = [dict(status="FOUND",profile_sources={"facebook_url":{"https://facebook.com/"+slug:
            "https://katalog.example.org/scene"}}) for slug in ("scene","scene2")]
        result = research_build.build_actor(**args,directories=catalogs)
        self.assertEqual(result["abstentions"]["facebook_url"], "AMBIGUOUS")
        self.assertEqual(research_build.build_actor(**args,registry=dict(registry,confirmed=False))["fields"],{})

    def test_separate_platforms_and_no_sharing(self):
        urls = ["facebook.com/scene","instagram.com/scene","linkedin.com/company/scene",
                "youtube.com/@scene","tiktok.com/@scene"]
        for url in urls:
            with self.subTest(url=url):
                self.assertIn("site:"+url.split("/")[0],site_search._query("Scene","SOCIAL"))
                def transport(*args):
                    return 200, "application/json", json.dumps({"web":{"results":[
                        {"url":"https://"+url,"title":"Scene"}, {"url":"https://facebook.com/events/42"}
                    ]}})
                status, hits = site_search._lookup("Scene", transport, "SOCIAL")
                self.assertEqual(status,"FOUND")
                self.assertEqual([hit["url"] for hit in hits], ["https://"+url])

    def test_two_sentences_and_cost_fence(self):
        text = "Scenen arrangerer konserter i byen. Programmet omfatter også kurs."
        self.assertTrue(research_build._description(text,""))
        self.assertFalse(research_build._description(text+" Huset er åpent.",""))
        with TemporaryDirectory() as root:
            path = Path(root)/"ledger"
            campaign.provision(path)
            with patch.object(campaign,"BASELINE",241_000_000):
                with self.assertRaisesMessage(ValueError,"capacity"):
                    campaign.reserve(path,46,research_web.ASTRA,8,8192,c1=True)
                key,warning = campaign.reserve(path,106,research_web.ASTRA,8,8192,c1=True)
                self.assertTrue(warning)
                with self.assertRaisesMessage(ValueError,"reconcile_first"):
                    campaign.reserve(path,107,research_web.ASTRA,8,8192,c1=True)
                campaign.settle(path,key,"LEADS",dict(cost=123))
                with self.assertRaisesMessage(ValueError,"duplicate"):
                    campaign.reserve(path,106,research_web.ASTRA,8,8192,c1=True)

@override_settings(
    **base.fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True, BRAVE_SHARED_BUDGET_ENABLED=False,
    PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", IMPORT_WORKER_ENVIRONMENT="staging",
    IMPORT_MODEL_SCOPE="", DEBUG=False,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True, IMPORT_V2_SITE_SEARCH_ENABLED=True,
)
class DiscoveryTests(TransactionTestCase):
    create = AutomaticTests.create
    command = AutomaticTests.command
    configure = AutomaticTests.configure

    def setUp(self):
        AutomaticTests.setUp(self)
        self.path = worker.ROOT / "grant.json"
        self.path.chmod(0o600)
        self.enterContext(patch.object(worker, "FIRST_VERIFIED_JOB", 1))
        from .services.import_v2 import research_clearance
        self.real_lookup = research_clearance.lookup
        self.registry_gate = self.enterContext(patch.object(research_clearance,"lookup",return_value={}))
        clearance = dict(form="AS",kind="enhet",legal_digest=hashlib.sha256(base.trial.NAME.encode()).hexdigest(),
                         unit_digest=hashlib.sha256(b"999999999").hexdigest(),parent_digest="")
        self.grant = dict(json.loads(self.path.read_bytes()), mode="live", discovery="verified-v1", rounds=3,
            batch=dict(version=2, first=111, last=111, kind="editor"),
            cases=[dict(ordinal=0, name=base.trial.NAME, slot=111, place="", arm="registry",clearance=clearance)])
        self.pin(self.grant)

    def pin(self, data):
        raw = json.dumps(data).encode()
        self.path.write_bytes(raw)
        os.environ.update(IMPORT_C1_MODE="live", IMPORT_C1_SHA256=hashlib.sha256(raw).hexdigest())

    def test_no_upgraded_old_grant_or_personal_form(self):
        case = self.grant["cases"][0]
        original = {key:case[key] for key in ("ordinal","slot","name","place")}
        for change in (dict(discovery="name-only-v1", cases=[original]),dict(cases=[original]),
                       dict(cases=[dict(case,clearance=dict(case["clearance"],form="ENK"))])):
            self.pin(self.grant | change)
            self.assertFalse(search_selection.preview(**self.scope)["available"])
        self.pin(self.grant)
        with patch.object(worker, "FIRST_VERIFIED_JOB",self.scope["job_id"]+1):
            self.assertFalse(search_selection.preview(**self.scope)["available"])
        model_provider.send.assert_not_called()

    def test_reject_answers_excess_rounds_and_expired_approval(self):
        for extra in (dict(rounds=4), dict(rounds=True), dict(cases=[dict(self.grant["cases"][0], site=base.trial.URL)])):
            self.pin(self.grant | extra)
            self.assertFalse(search_selection.preview(**self.scope)["available"])
        self.pin(self.grant)
        self.assertAlmostEqual(search_selection.preview(**self.scope)["model"]["max_usd"], 3*1.521792)
        base.ResearchCardTests.start(self)
        self.assertTrue(review.detail(**self.card_scope)["card"]["discovery"])
        os.environ["IMPORT_C1_SHA256"] = "0"*64
        self.assertNotIn("discovery", review.detail(**self.card_scope)["card"])

    def test_unresolved_identity_waits_for_explicit_choice_without_spending_or_replaying(self):
        self.pin(self.grant | {"rounds": 1})
        base.ResearchCardTests.start(self)
        with patch.object(worker, "_paid", return_value=("NONE",{})) as paid, patch.object(
                worker,"check_sources",return_value=(("NONE",{}),{},[],None)):
            with patch.object(review, "_proposes_create",return_value=False):
                self.assertTrue(worker.run_one())
                self.assertFalse(worker.run_one())
                self.assertEqual(ImportModelOffer.objects.get().status, worker.AWAIT_IDENTITY)
                self.assertNotIn("research_status", review.detail(**self.card_scope)["card"])
                paid.assert_not_called()
            review.save(**self.args, operation_id=uuid4(), command=dict(
                type="IDENTITY", mode="CREATE", target_id=None, target_stamp=None))
            self.assertTrue(worker.run_one())
            self.assertFalse(worker.run_one())
            self.assertIn("research", review.detail(**self.card_scope)["card"])
            paid.assert_called_once()

    def test_one_approval_for_all_rounds_never_replaces_a_manual_value(self):
        from .services.import_v2 import research_fixture
        # No browser visit or MODEL dispatch after the sole start approval.
        base.ResearchCardTests.start(self)
        self.assertEqual(review.detail(**self.card_scope)["card"]["research_status"], "PENDING")
        review.save(**self.args, operation_id=uuid4(), command=dict(type="FIELD",field="facebook_url",
                mode="VALUE",value="https://facebook.com/valgt"))
        def fake(case, research, authorize, **kwargs):
            self.assertTrue(authorize())
            self.assertFalse(case["site"] or case["registry"] or case["directories"])
            _, site, listings, register = research_fixture.simulate(dict(case, site=base.trial.URL))
            site["discovered"] = base.trial.URL
            return research, site, listings, register
        with patch.object(worker, "_paid", side_effect=[("NONE",{}),("NONE",{})]) as paid, patch.object(
                worker,"check_sources",side_effect=fake):
            self.assertTrue(worker.run_one())
            self.assertFalse(worker.run_one())
            self.assertEqual(paid.call_count,2)
        card = review.detail(**self.card_scope)
        self.assertEqual(card["review"]["decisions"]["fields"]["facebook_url"]["value"], "https://facebook.com/valgt")
        self.assertIn("research",card["card"])
        self.assertNotIn("facebook_url",card["card"]["research"]["fields"])
        command = self.command()
        saved = review.save(**dict(self.args,expected_revision=1),card=True,operation_id=uuid4(),command=command)
        self.assertEqual(saved["review"]["status"],"APPROVED")
        self.assertTrue(completion_plan.model_trial(self.scope["job_id"]))
        model_provider.send.assert_not_called()

    def test_real_clearance_path_mixed_package_only_sends_the_approved_business(self):
        from .test_import_c2_discovery import ITEM, results
        from .services.import_v2 import research_registry, rules, jobs, image_preparation
        self.registry_gate.side_effect = self.real_lookup
        name = base.trial.NAME + " AS"
        state = self.create({
            "AKTØRER": [dict(actor_source_id="a", name=name),
                        dict(actor_source_id="b", name="En Prøve ENK"),
                        dict(actor_source_id="c", name="Maria da Silva")],
            "PERSONER": [dict(person_source_id="p", full_name="En Prøve",
                              contact_type="EMAIL", contact_value="kontakt@example.org")],
            "KOBLINGER": [dict(link_source_id="l", actor_source_id="a", person_source_id="p", title="Produsent")],
        })
        self.scope = dict(self.ctx, job_id=state["id"])
        os.environ.update(IMPORT_C1_JOB_ID=str(state["id"]), IMPORT_C1_PAID="owner")
        case = self.grant["cases"][0]
        case.update(name=name)
        case["clearance"]["legal_digest"] = hashlib.sha256(name.upper().encode()).hexdigest()
        self.pin(self.grant | dict(job_id=state["id"], rounds=1, basis=jobs.digest(rules.effective(state["payload"]))))
        with patch.object(research_registry.editor_brreg,"_read",side_effect=[
                results(dict(ITEM,navn=name.upper())),results(units=True)]) as registry, \
             patch.object(worker.billing,"verify_baseline"), patch.object(worker.billing,"settle"), \
             patch.object(worker.billing,"reserve",return_value=("fixture",False)) as reserve, \
             patch.object(worker.model_provider,"credential",return_value="fixture"), \
             patch.object(worker.model_provider,"send",return_value={}) as send, \
             patch.object(worker.web,"account",return_value={}), patch.object(worker.web,"read",return_value=("NONE",{})):
            base.ResearchCardTests.start(self)
            self.assertTrue(worker.run_one())
            self.assertFalse(worker.run_one())
            self.assertEqual(registry.call_count,2)
            self.assertTrue(all("Pr%C3%B8vescenen+AS" in r.args[0] for r in registry.call_args_list))
            reserve.assert_called_once()
            send.assert_called_once()
            self.assertEqual(json.loads(json.loads(send.call_args.args[0])["input"]), {"name":name})
            self.assertTrue((worker.ROOT / "metrics-111.json").exists())
            for ordinal in (1, 2):
                scope = self.scope | dict(ordinal=ordinal,revision=state["revision"])
                self.assertIsNone(review.detail(**scope)["site_search"])
                with override_settings(IMPORT_V2_IMAGE_NETWORK_ENABLED=True):
                    self.assertFalse(image_preparation.current(**scope,organization_id=None)["network_available"])
