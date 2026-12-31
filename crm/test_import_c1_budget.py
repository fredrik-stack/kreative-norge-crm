"""Synthetic grants and a private temporary ledger. No credentials or external calls."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from crm import test_import_research_web as replies
from crm.services.import_v2 import research_campaign as campaign, research_package, research_web as web


@override_settings(DEBUG=False, IMPORT_WORKER_ENVIRONMENT="staging",
                   PUBLIC_SITE_ORIGIN="https://staging.northernsound.no", BRAVE_IMAGE_SEARCH_USER_ID=7)
class BudgetTests(SimpleTestCase):
    def setUp(self):
        # Exercise downstream synthetic transports under an isolated authorization.
        self.enterContext(patch("crm.services.import_v2.research_clearance.legacy_allowed", return_value=True))
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.path = self.root / "ledger"
        campaign.provision(self.path)
        self.enterContext(patch.object(campaign, "PATH", self.path))
        self.enterContext(patch.object(campaign, "GRANT", self.root / "grant.json"))
        self.enterContext(patch.dict(os.environ, KN_RESEARCH_PIN=""))
        self.enterContext(patch.object(campaign.Tenant.objects, "get",
            return_value=SimpleNamespace(pk=3, sharing_domain_id=4)))
        self.access = self.enterContext(patch.object(campaign.sharing_access, "assess_access",
            return_value=SimpleNamespace(allowed=True, agreement_id=9)))
        self.baseline = self.enterContext(patch.object(campaign.ImportModelBudget.objects, "values_list",
            return_value=[(5, 254800, 5, 9904, False)]))
        self.enterContext(patch.object(campaign.model_provider, "credential", return_value="test"))
        self.send = self.enterContext(patch.object(campaign.model_provider, "send",
            return_value=replies.fixture("NONE", model=web.ASTRA)))
        now = int(campaign.timezone.now().timestamp())
        self.data = dict(version=web.VERSION, issued=now-1, expiry=now+3600, owner=7, office=3, agreement=9,
                         cases=self.cases(46, 105), strategies=[[web.ASTRA, 8, 8192]])

    def cases(self, first, last):
        return {str(i): dict(name=f"Syntetisk scene {i}", place="") for i in range(first, last+1)}

    def grant(self, **changes):
        data = json.dumps(self.data | changes).encode()
        campaign.GRANT.write_bytes(data)
        campaign.GRANT.chmod(0o600)
        pin = hashlib.sha256(data).hexdigest()
        os.environ["KN_RESEARCH_PIN"] = pin
        return pin

    def reserve(self, slot, **kwargs):
        return campaign.reserve(self.path, slot, web.ASTRA, 8, 8192, c1=True, **kwargs)

    def test_boundaries_include_old_reservations_warn_at_75_and_never_reset(self):
        self.assertEqual(campaign.BASELINE, 303096)
        self.assertEqual(campaign.WARNING, 187_500_000)
        self.assertEqual(campaign.CAP, 250_000_000)
        maximum = web.limits(web.ASTRA, 8, 8192)
        self.assertGreaterEqual(campaign.HOLD, 5*maximum)
        old = campaign.WARNING - maximum - campaign.BASELINE - 1
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO debit(slot,model,tools,outputs,state,amount) VALUES(1,'prior',1,1,'EXTERNAL_RECONCILED',?)", (old,))
        key, warning = self.reserve(46)
        self.assertFalse(warning)
        campaign.settle(self.path, key, "LEADS", {"cost": 1})
        key, warning = self.reserve(47)
        self.assertTrue(warning)
        campaign.settle(self.path, key, "NONE", {"cost": maximum})
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT amount FROM debit WHERE slot=1").fetchone(), (old,))
            db.execute("INSERT INTO debit(slot,model,tools,outputs,state,amount) VALUES(2,'prior',1,1,'EXTERNAL_RECONCILED',?)",
                       (campaign.CAP - maximum - campaign.WARNING,))
        with self.assertRaisesRegex(ValueError, "capacity"):
            self.reserve(48)
        key, _ = self.reserve(106)
        campaign.settle(self.path, key, "NONE", {"cost": maximum})
        with self.assertRaisesRegex(ValueError, "capacity"):
            self.reserve(107)

    def test_approved_operator_60_only_and_no_duplicate_or_retry(self):
        pin = self.grant()
        for slot in (45, 106, 110, 111, True, 46.0):
            with self.assertRaises(PermissionError):
                campaign.authorized(pin, slot, c1=True)
        for slot in (46, 105):
            reply = campaign.run(slot, web.ASTRA, 8, pin, c1=True)
            self.assertEqual(reply["status"], "NONE")
            self.assertEqual(reply["metrics"]["cost"], 114000)
        for retry in (False, True):
            with self.assertRaises(ValueError):
                campaign.run(46, web.ASTRA, 8, pin, c1=True, retry=retry)
        self.assertEqual(self.send.call_count, 2)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertNotIn("Syntetisk", str(db.execute("SELECT * FROM debit").fetchall()))

    def test_legacy_budget_drift_or_unapproved_data_stops_before_reservation(self):
        for changes in (dict(cases={"46":dict(name="Scene",place="",email="test@example.org")}),
                        dict(cases=self.cases(46, 106)), dict(strategies=[[web.SOL, 8, 8192]]),
                        dict(agreement=1), dict(office=4), dict(owner=2), dict(expiry=self.data["issued"])):
            with self.assertRaises(PermissionError):
                campaign.run(46, web.ASTRA, 8, self.grant(**changes), c1=True)
        self.baseline.return_value = [(5, 254800, 5, 9904, True)]
        with self.assertRaises(PermissionError):
            campaign.run(46, web.ASTRA, 8, self.grant(), c1=True)
        self.send.assert_not_called()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM debit").fetchone(), (0,))

    def test_future_technical_batch_locks_unused_slots_even_across_new_pin(self):
        config = dict(version=2, kind="operator", first=111, last=170)
        pin = self.grant(cases=self.cases(111, 170), batch=config)
        self.assertEqual(campaign.run(111, web.ASTRA, 8, pin, c1=True)["status"], "NONE")
        self.assertEqual(campaign.run(170, web.ASTRA, 8, pin, c1=True)["status"], "NONE")
        with self.assertRaisesRegex(ValueError, "bad_slot"):
            self.reserve(112)
        with self.assertRaisesRegex(ValueError, "batch_overlap"):
            self.reserve(116, batch=campaign.Batch(112, 116, "0"*64, "editor"))
        with self.assertRaisesRegex(ValueError, "batch_overlap"):
            self.reserve(171, batch=campaign.Batch(171, 171, pin, "operator"))
        for changes in (dict(first=110), dict(last=171), dict(version=1), dict(kind="editor"),
                        dict(first=True), dict(last=112.0), dict(extra=True), dict(last=169)):
            with self.assertRaises(PermissionError):
                campaign.authorized(self.grant(cases=self.cases(111, 170), batch=config | changes), 111, c1=True)
        self.assertEqual(self.send.call_count, 2)

    def test_uncertain_charge_keeps_maximum_and_stops_all_batches(self):
        key, _ = self.reserve(46)
        maximum = web.limits(web.ASTRA, 8, 8192)
        for value in (-1, 0, True, 3.5, maximum+1, None):
            with self.assertRaisesRegex(ValueError, "accounting_mismatch"):
                campaign.settle(self.path, key, "NONE", {"cost": value})
        with self.assertRaisesRegex(ValueError, "reconcile_first"):
            self.reserve(106)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state, amount FROM debit").fetchone(), ("PENDING", maximum))

    def test_unrecognized_ledger_status_is_not_an_authorized_settlement(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO debit(slot,model,tools,outputs,state,amount) VALUES(1,'prior',1,1,'UNKNOWN',123)")
        with self.assertRaisesRegex(ValueError, "reconcile_first"):
            self.reserve(106)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT state,amount FROM debit").fetchall(), [("UNKNOWN",123)])

    def test_live_preview_uses_maximum_per_clearance(self):
        package = research_package.Package("mock", web.ASTRA, dict.fromkeys(range(5)), campaign.timezone.now(), "live")
        self.assertEqual(package.preview()["max_usd"], 7.608960)

    def test_discovery_rounds_have_separate_non_reusable_ledger_entries(self):
        from .services.import_v2.research_adaptive import Focus
        config = dict(version=2, kind="operator", first=111, last=170)
        pin = self.grant(cases=self.cases(111, 170), batch=config, rounds=3, discovery="name-only-v1")
        def request(index, strategy=None):
            focus = Focus(strategy, ("website",)) if strategy else None
            return campaign.run(111, web.ASTRA, 8, pin, c1=True, round_index=index, focus=focus)
        with self.assertRaisesRegex(ValueError, "missing_predecessor"):
            request(1, "website")
        request(0)
        with self.assertRaises(PermissionError):
            request(1)
        request(1, "website")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            request(1, "website")
        request(2, "identity")
        with self.assertRaisesRegex(ValueError, "bad_round"):
            request(3, "identity")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(list(db.execute("SELECT slot FROM debit ORDER BY slot")), [(111,), (171,), (231,)])
        self.assertEqual(self.send.call_count, 3)
