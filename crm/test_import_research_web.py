from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sqlite3
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from django.test import SimpleTestCase
from crm.services.import_v2 import research_web as web, research_campaign as campaign


def fixture(text, calls=("search",), **kw):
    annotations = []
    offset = 0
    for line in text.splitlines(keepends=True):
        if "[source]" in line:
            i = offset + line.index("[source]")
            annotations.append(dict(start_index=i,end_index=i+8,type="url_citation",url="https://scene.example.org/om"))
        offset += len(line)
    return dict(status="completed", model=web.SOL, service_tier="default",
        output=[dict(type="web_search_call", status="completed", action=dict(type=a)) for a in calls] +
               [dict(type="message",status="completed",role="assistant",
                     content=[dict(type="output_text",text=text,annotations=annotations)])],
        usage=dict(input_tokens=8000,output_tokens=1000,input_tokens_details=dict(cached_tokens=0))) | kw


class ResearchTests(SimpleTestCase):
    def test_independent_fields_and_tool_accounting(self):
        reply = fixture("website | https://scene.example.org/festival | [source]\n"
            "facebook_url | https://facebook.com/events/111 | [source]\n"
            "instagram_url | https://instagram.com/scene | [source]\n"
            "category | kunst-design | [source]\nsubcategory | Konsertarrangører | [source]\n"
            "org_number | 123456789 | insufficient\nphone | 11111111 | [source]",
            ("search","open_page","find_in_page","search"))
        state, fields = web.read(reply)
        self.assertEqual(state,"LEADS")
        self.assertEqual(set(fields),{"website","instagram_url","category"})
        self.assertTrue(fields["website"]["value"].endswith("/festival"))
        self.assertEqual(web.account(reply,model=web.SOL,tools=8)["cost"],66000)
        self.assertEqual(web.limits(web.SOL,8,8192),440448)
        self.assertEqual(web.limits(web.ASTRA,8,8192),1521792)
        with self.assertRaises(ValueError):
            web.account(reply,model=web.SOL,tools=1)

    def test_no_inferred_citation_or_tool(self):
        for calls,status in [((),"NO_SEARCH"), (("open_page",),"NO_SEARCH"), (("search",),"NO_CITATIONS")]:
            self.assertEqual(web.read(fixture("website | https://scene.example.org/ | missing", calls)),(status,{}))
        self.assertEqual(web.read(fixture("AMBIGUOUS")),("AMBIGUOUS",{}))
        self.assertEqual(web.read(fixture("NONE",status="incomplete",incomplete_details={"reason":"max_output_tokens"})),("TRUNCATED",{}))
        self.assertEqual(web.read(fixture("website | https://scene.example.org/ | [source]\n"*2))[1],{})
        self.assertFalse(web.read(fixture("description | post@example.org | [source]"))[1])

    def test_filter_and_unknown_action_are_not_a_depth_signal(self):
        self.assertEqual(web.read(fixture("NONE", status="incomplete",
            incomplete_details={"reason": "content_filter"})), ("FAILED", {}))
        with self.assertRaises(ValueError):
            web.account(fixture("NONE", ("search", "unpriced")), model=web.SOL, tools=8)
        self.assertEqual(web.read(fixture("AMBIGUOUS\nbrand | Eksempel | [source]"))[1], {})
        self.assertFalse(web._source("https://example.org/view?id=2"))
        for host in ("tiktok", "youtube"):
            self.assertTrue(web._value(host+"_url", "https://"+host+".com/@scene"))

    def test_citation_with_whitespace_and_tracking_stays_on_its_line(self):
        reply = fixture("category | musikk | [source]\nbrand | Ikke dokumentert | tom")
        ann = reply["output"][-1]["content"][0]["annotations"][0]
        ann["end_index"] += 1
        ann["url"] = "https://scene.example.org/festival?utm_source=openai&utm_medium=web"
        self.assertEqual(set(web.read(reply)[1]), {"category"})
        ann["end_index"] += 1
        self.assertFalse(web.read(reply)[1])
        self.assertFalse(web._source("https://scene.example.org/?utm_source=openai&id=1"))

    def test_request_projection_and_cost_rejection(self):
        for model in (web.SOL,web.ASTRA):
            body=json.loads(web.request("Prøvescenen","",model=model,tools=8))
            self.assertEqual(json.loads(body["input"]),{"name":"Prøvescenen"})
            self.assertFalse(body["store"])
            self.assertEqual(body["include"], ["web_search_call.action.sources"])
            self.assertEqual(body["tools"],[dict(type="web_search",external_web_access=True)])
        with self.assertRaises(ValueError):
            web.request("kontakt@example.org","",model=web.SOL,tools=1)
        for key,value in [("model","other"),("service_tier","priority")]:
            with self.assertRaises(ValueError):
                web.account(fixture("NONE",**{key:value}),model=web.SOL,tools=1)

    def setUp(self):
        self.path=Path(self.enterContext(TemporaryDirectory()))/"ledger"
        campaign.provision(self.path)

    def test_legacy_grant_cannot_reserve_even_with_credentials(self):
        with patch.object(campaign, "authorized") as grant, patch.object(campaign, "reserve") as reserve:
            with self.assertRaises(PermissionError):
                campaign.run(1, web.SOL, 8, "old")
            grant.assert_not_called()
            reserve.assert_not_called()

    @patch("crm.services.import_v2.research_clearance.legacy_allowed", new=lambda: True)
    def test_reserve_before_send_stop_on_unknown_no_replay(self):
        grant={"strategies":[[web.SOL,8,8192]]}
        with patch.object(campaign,"authorized",return_value=({"name":"Prøvescenen","place":""},grant)), \
             patch.object(campaign,"PATH",self.path),patch.object(campaign.model_provider,"credential",return_value="mock"), \
             patch.object(campaign.model_provider,"send",return_value=None) as send:
            self.assertEqual(campaign.run(1,web.SOL,8,"x")["status"],"HALTED")
            with self.assertRaises(ValueError):
                campaign.run(2,web.SOL,8,"x")
            send.assert_called_once()

    @patch("crm.services.import_v2.research_clearance.legacy_allowed", new=lambda: True)
    def test_extra_events_preserve_counters_and_full_debit(self):
        grant = {"strategies": [[web.ASTRA, 1, 8192]]}
        reply = fixture("private", ("search","open_page"), model=web.ASTRA)
        reply["output"][1]["status"] = "failed"
        with patch.object(campaign,"authorized",return_value=({"name":"Prøvescenen","place":""},grant)), \
             patch.object(campaign,"PATH",self.path), patch.object(campaign.model_provider,"credential",return_value="mock"), \
             patch.object(campaign.model_provider,"send",return_value=reply):
            result = campaign.run(1,web.ASTRA,1,"x")
        self.assertEqual(result["status"], "HALTED")
        self.assertEqual(result["observed"]["open_page_other"], 1)
        with closing(sqlite3.connect(self.path)) as db:
            state, amount, metrics = db.execute("SELECT state,amount,metrics FROM debit").fetchone()
        self.assertEqual((state,amount), ("PENDING",1451792))
        self.assertNotIn("private",metrics)
        with self.assertRaisesRegex(ValueError, "reconcile_first"):
            campaign.reserve(self.path,2,web.SOL,8,8192)

    def test_parallel_books_only_one(self):
        def book(_):
            try:return campaign.reserve(self.path,1,web.SOL,1,8192)[0]
            except ValueError:return None
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(set(pool.map(book,range(2))),{1,None})

    def test_hard_limit_warning_and_hold(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("INSERT INTO debit(slot,model,tools,outputs,state,amount) VALUES (1,'prior',1,1,'EXTERNAL_RECONCILED',241000000)")
        key,warn=campaign.reserve(self.path,2,web.SOL,8,8192)
        self.assertTrue(warn)
        campaign.settle(self.path,key,"NONE",dict(cost=440448))
        with self.assertRaisesRegex(ValueError,"capacity"):
            campaign.reserve(self.path,3,web.SOL,8,8192)
        for slot in (41,42,43,44,45):
            k,_=campaign.reserve(self.path,slot,web.ASTRA,8,8192)
            campaign.settle(self.path,k,"NONE",dict(cost=1521792))
        with self.assertRaisesRegex(ValueError,"capacity"):
            campaign.reserve(self.path,106,web.ASTRA,8,8192,c1=True)
