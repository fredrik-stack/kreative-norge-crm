import hashlib
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm.services.import_v2 import model_comparison as trial, model_rates
from crm.services.import_v2.model_comparison import provider


def sample():
    entries = []
    keys = []
    for i in range(10):
        name = f"Prøvescenen {i}"
        text = f"{name} er en konsertscene med musikk og scenekunst i Prøveby."
        if i == 8:
            text = "Byorkesteret spiller klassisk musikk."
        if i == 9:
            text = "Det skjer i byen."
        entries.append(dict(ordinal=i, name=name, url=f"https://scene{i}.example.org/",
                            provenance="INDEPENDENT_PUBLIC_BUSINESS", require_website=False, excerpts=[text]))
        keys.append({"E1": "READY" if i < 8 else "WRONG" if i == 8 else "WEAK"})
    return entries, keys


def reply(body, secret, *, timeout, status):
    request = json.loads(body)
    decision = "E1" if int(json.loads(request["input"])["actor"][-1]) < 8 else None
    value = dict(excerpt_id=decision, reason="SUPPORTED" if decision else "INSUFFICIENT")
    return dict(model=request["model"], service_tier="default", status="completed",
                usage=dict(input_tokens=500, output_tokens=100),
                output=[dict(type="message", role="assistant", status="completed",
                             content=[dict(type="output_text", text=json.dumps(value))])])


@override_settings(DEBUG=False, IMPORT_WORKER_ENVIRONMENT="staging", IMPORT_MODEL_SCOPE="",
                   PUBLIC_SITE_ORIGIN="https://staging.northernsound.no")
class ComparisonTests(SimpleTestCase):
    def setUp(self):
        self.ledger = Path(self.enterContext(tempfile.TemporaryDirectory())) / "receipt"
        self.enterContext(patch.object(trial, "LEDGER", self.ledger))
        self.enterContext(patch.object(provider, "credential", return_value="fixture"))
        self.send = self.enterContext(patch.object(provider, "send", side_effect=reply))
        self.entries, self.keys = sample()

    def launch(self, **changes):
        raw, key = (json.dumps(v).encode() for v in (self.entries, self.keys))
        args = dict(digest=hashlib.sha256(raw).hexdigest(), key_digest=hashlib.sha256(key).hexdigest(),
                    models=list(model_rates.RATES), issued=int(time.time()))
        return trial.run(raw, key, **(args | changes))

    def test_comparable_and_anonymous_without_database(self):
        result = self.launch()
        self.assertEqual(self.send.call_count, 50)
        for n in range(0, 50, 5):
            requests = [json.loads(c.args[0]) for c in self.send.call_args_list[n:n+5]]
            self.assertEqual({r.pop("model") for r in requests}, model_rates.RATES.keys())
            for r in requests:
                r.pop("prompt_cache_options", None)
                self.assertEqual(r["reasoning"]["effort"], "medium")
                self.assertFalse(r["store"])
                self.assertEqual(r["tools"], [])
            self.assertTrue(all(r == requests[0] for r in requests))
        for name in model_rates.RATES:
            self.assertEqual(result["metrics"][name]["ready"], 8)
            self.assertEqual(result["metrics"][name]["correct_abstention"], 2)
        self.assertEqual(result["total_micro_usd"], sum(model_rates.cost(m, 500, 100)*10 for m in model_rates.RATES))
        self.assertEqual(result["metrics"]["rules"]["ready"], 8)
        for prohibited in ("fixture", "scene0", "Prøve", "E1", "INSUFFICIENT"):
            self.assertNotIn(prohibited, self.ledger.read_text())
        with self.assertRaises(FileExistsError):
            self.launch()
        self.assertEqual(self.send.call_count, 50)

    def test_rejects_unsafe_or_changed_basis_before_reserving(self):
        for change in (dict(digest="changed"), dict(key_digest="changed"), dict(models=["unknown"]),
                       dict(issued=int(time.time())-86401), dict(models=["gpt-6-luna"]*2)):
            with self.assertRaises(ValueError):
                self.launch(**change)
        with self.settings(IMPORT_WORKER_ENVIRONMENT="production"), self.assertRaises(ValueError):
            self.launch()
        self.entries[-1]["excerpts"] = ["privat@example.org"]
        with self.assertRaises(ValueError):
            self.launch()
        self.assertFalse(self.ledger.exists())
        self.send.assert_not_called()

    def test_cost_stop_before_call(self):
        with patch.object(trial, "CAP", 1), self.assertRaises(ValueError):
            self.launch()
        self.send.assert_not_called()

    def test_unknown_outcome_preserves_full_debit_without_replay(self):
        self.send.side_effect = None
        self.send.return_value = None
        with self.assertRaises(ValueError):
            self.launch()
        event = json.loads(self.ledger.read_text().splitlines()[-1])
        self.assertEqual(event["upper_bound"], model_rates.cost(event["model"], 3000, 4096))
        with self.assertRaises(FileExistsError):
            self.launch()
        self.send.assert_called_once()

    def test_identification_is_separate_from_abstaining(self):
        wrong = dict(key=None, reason="WRONG_ENTITY")
        unsure = dict(key=None, reason="INSUFFICIENT")
        self.assertEqual(trial.grade_choice({"E1": "WRONG"}, wrong),
                         {"correct_abstention": 1, "recognized_wrong": 1})
        self.assertEqual(trial.grade_choice({"E1": "WRONG"}, unsure),
                         {"correct_abstention": 1, "other_safe_reason": 1})
        self.assertEqual(trial.grade_choice({"E1": "WEAK"}, wrong),
                         {"correct_abstention": 1, "false_wrong": 1})
        self.assertEqual(trial.grade_choice({"E1": "READY"}, wrong), {"missed": 1, "false_wrong": 1})

    def test_failure_leaves_only_fully_matched_cases_in_summary(self):
        self.keys[1]["E1"] = "WRONG"
        with self.assertRaises(ValueError):
            self.launch()
        final = json.loads(self.ledger.read_text().splitlines()[-1])
        self.assertEqual(final["completed_cases"], 1)
        self.assertEqual(len(final["comparable"]), 6)
        for summary in final["comparable"].values():
            self.assertEqual(summary["ready"], 1)
            self.assertNotIn("wrong", summary)

    def test_wrong_business_stops(self):
        self.keys[0]["E1"] = "WRONG"
        with self.assertRaises(ValueError):
            self.launch()
        self.send.assert_called_once()
