"""Global staging research. One durable ledger across trials and grants. No provider content in accounting."""
import hashlib
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from crm.models import ImportModelBudget, Tenant
from crm.services import sharing_access
from . import model_provider, research_web as web

CAP = 250_000_000
WARNING = CAP * 3 // 4
HOLD = 8_000_000  # five owner slots at 1,521,792 micro-USD each, rounded up
# global-01 charged + entire outstanding historical reservation (including reconciled slots).
BASELINE = 48_296 + 254_800
PATH = Path("/ledger/research-v1.sqlite3")
GRANT = Path("/grant/approved.json")
CLOSED = ("LEADS", "AMBIGUOUS", "NONE", "NO_CITATIONS", "INVALID", "REFUSED", "FAILED",
          "TRUNCATED", "TRANSIENT", "NO_SEARCH", "TOOL_FAILED")


@dataclass(frozen=True)
class Batch:
    """The pin is the digest of the complete operator-controlled grant."""
    first: int
    last: int
    pin: str
    kind: str
    rounds: int = 1
    verified: bool = False

    def __post_init__(self):
        if (type(self.first) is not int or type(self.last) is not int
                or type(self.rounds) is not int or not 1 <= self.rounds <= 3
                or not 111 <= self.first <= self.last < 2**63
                or self.first + (self.last-self.first+1)*self.rounds > 2**63
                or self.kind not in ("operator", "editor")
                or type(self.verified) is not bool or self.verified and self.kind != "editor"
                or self.last - self.first >= (60 if self.kind == "operator" else 12 if self.verified else 5)
                or not isinstance(self.pin, str) or not re.fullmatch("[0-9a-f]{64}", self.pin)):
            raise ValueError("bad_batch")

    @property
    def slots(self):
        return range(self.first, self.first + len(self.initial)*self.rounds)

    @property
    def initial(self):
        return range(self.first, self.last+1)

    def slot(self, first, index):
        if (type(first) is not int or first not in self.initial or type(index) is not int
                or index < 0 or index >= self.rounds):
            raise ValueError("bad_round")
        return first + len(self.initial)*index


def batch_for(grant, pin, kind):
    """Both the API and worker derive the interval from the same pinned manifest."""
    if "batch" not in grant:
        return None
    data = grant["batch"]
    if (not isinstance(data, dict) or set(data) != {"version", "kind", "first", "last"}
            or type(data["version"]) is not int or data["version"] != 2 or data["kind"] != kind):
        raise ValueError("bad_batch")
    return Batch(data["first"], data["last"], pin, kind, grant.get("rounds", 1),
                 grant.get("discovery") == "verified-v1")


def _claim(db, batch):
    # Keep the entire interval, including unused places, bound after grant expiry.
    db.execute("CREATE TABLE IF NOT EXISTS batch_v2 (slot INTEGER PRIMARY KEY, pin TEXT NOT NULL)")
    previous = db.execute("SELECT slot,pin FROM batch_v2 WHERE slot BETWEEN ? AND ? OR pin=?",
                          (batch.first, batch.slots[-1], batch.pin)).fetchall()
    expected = [(slot, batch.pin) for slot in batch.slots]
    if previous:
        if sorted(previous) != expected:
            raise ValueError("batch_overlap")
    else:
        if db.execute("SELECT 1 FROM debit WHERE slot BETWEEN ? AND ?", (batch.first, batch.slots[-1])).fetchone():
            raise ValueError("batch_overlap")
        db.executemany("INSERT INTO batch_v2(slot,pin) VALUES(?,?)", expected)


def verify_baseline():
    if list(ImportModelBudget.objects.values_list("calls", "reserved", "confirmed", "accounted", "halted")) != [
            (5, 254800, 5, 9904, False)]:
        raise PermissionError()


def _operator_batch(grant, digest):
    batch = batch_for(grant, digest, "operator")
    keys = {"version", "issued", "expiry", "owner", "office", "agreement", "strategies", "cases"}
    if batch:
        keys.add("batch")
    if batch and "rounds" in grant:
        if grant.get("discovery") != "name-only-v1":
            raise PermissionError()
        keys.update({"rounds", "discovery"})
    cases = grant["cases"]
    if (set(grant) != keys or grant["strategies"] != [[web.ASTRA, 8, 8192]]
            or any(type(limit) is not int for limit in grant["strategies"][0][1:])
            or not isinstance(cases, dict) or not 1 <= len(cases) <= 60
            or any(type(grant[k]) is not int or grant[k] < 1 for k in ("owner", "office", "agreement"))):
        raise PermissionError()
    allowed = {str(i) for i in (batch.initial if batch else range(46, 106))}
    if not cases.keys() <= allowed or (batch and cases.keys() != allowed):
        raise PermissionError()
    seen = set()
    for case in cases.values():
        if not isinstance(case, dict) or set(case) != {"name", "place"}:
            raise PermissionError()
        web.request(**case, model=web.ASTRA, tools=8)
        normalized = " ".join(case["name"].casefold().split())
        if normalized in seen:
            raise PermissionError()
        seen.add(normalized)


def authorized(digest, index, now=None, *, c1=False):
    if (settings.DEBUG or settings.IMPORT_WORKER_ENVIRONMENT != "staging"
            or settings.PUBLIC_SITE_ORIGIN != "https://staging.northernsound.no"
            or type(index) is not int or type(c1) is not bool
            or not ((46 <= index <= 105 or index >= 111) if c1 else 1 <= index <= 45)):
        raise PermissionError()
    raw = model_provider.private_bytes(GRANT, 32768 if c1 else 16384)
    if hashlib.sha256(raw).hexdigest() != digest or digest != os.environ.get("KN_RESEARCH_PIN"):
        raise PermissionError()
    grant = model_provider.parse(raw)
    now = timezone.now().timestamp() if now is None else now
    try:
        if (not grant["issued"] <= now < grant["expiry"] <= grant["issued"] + 86400
                or grant["version"] != web.VERSION):
            raise PermissionError()
        if c1:
            _operator_batch(grant, digest)
        entry = grant["cases"][str(index)]
        if set(entry) != {"name", "place"}:
            raise PermissionError()
    except (TypeError, ValueError, KeyError, AttributeError):
        raise PermissionError() from None
    user = settings.BRAVE_IMAGE_SEARCH_USER_ID
    tenant = Tenant.objects.get(slug="musikkontoretnord")
    if not user or tenant.pk != grant["office"] or user != grant["owner"]:
        raise PermissionError()
    for capability in (sharing_access.Capability.MANAGE_IMPORT_DRAFT, sharing_access.Capability.SHARED_MATCH):
        permission = sharing_access.assess_access(user_id=user, tenant_id=tenant.pk,
            sharing_domain_id=tenant.sharing_domain_id, capability=capability)
        if not permission.allowed or permission.agreement_id != grant["agreement"]:
            raise PermissionError()
    verify_baseline()
    return entry, grant


def reserve(path, index, model, tools, outputs, *, retry=False, c1=False, batch=None):
    maximum = web.limits(model, tools, outputs)
    if batch is not None and (not isinstance(batch, Batch) or not c1):
        raise ValueError("bad_batch")
    slots = batch.slots if batch else range(46, 111) if c1 else range(1, 46)
    if type(c1) is not bool or type(index) is not int or index not in slots:
        raise ValueError("bad_slot")
    if c1 and (model != web.ASTRA or tools != 8 or outputs != 8192 or retry is not False):
        raise ValueError("bad_strategy")
    # Operator provisions the ledger once, outside the short-lived evidence directory.
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        states = {row[0] for row in db.execute("SELECT DISTINCT state FROM debit")}
        if (states.difference(CLOSED, {"EXTERNAL_RECONCILED"})
                or db.execute("SELECT 1 FROM debit WHERE typeof(amount) != 'integer' OR amount < 0").fetchone()
                or db.execute("SELECT slot FROM debit WHERE slot >= 46 GROUP BY slot HAVING COUNT(*) > 1").fetchone()):
            raise ValueError("reconcile_first")
        if batch is not None:
            _claim(db, batch)
        rows = db.execute("SELECT model,tools,outputs,state FROM debit WHERE slot=?", (index,)).fetchall()
        if batch and index > batch.last:
            parent = db.execute("SELECT state FROM debit WHERE slot=?", (index-len(batch.initial),)).fetchone()
            if not parent or parent[0] not in ("LEADS", "AMBIGUOUS", "NONE"):
                raise ValueError("missing_predecessor")
        equivalent = [r for r in rows if r[:3] == (model,tools,outputs)]
        if retry:
            if len(equivalent) != 1 or equivalent[0][3] != "TRANSIENT":
                raise ValueError("no_retry")
        elif equivalent or (index > 8 and rows):
            raise ValueError("duplicate")
        if outputs != 8192 and not any(r[0:2] == (model,tools) and r[3] == "TRUNCATED" for r in rows):
            raise ValueError("no_truncation")
        total = db.execute("SELECT coalesce(sum(amount),0) FROM debit").fetchone()[0]
        reserved = BASELINE + total + maximum
        owner = 41 <= index <= 45 or 106 <= index <= 110
        if reserved > CAP - (0 if owner else HOLD):
            raise ValueError("capacity")
        key = db.execute("INSERT INTO debit(slot,model,tools,outputs,state,amount) VALUES(?,?,?,?,'PENDING',?)",
                         (index, model, tools, outputs, maximum)).lastrowid
        return key, reserved >= WARNING


def provision(path):
    with path.open("xb"):
        path.chmod(0o600)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE debit(id INTEGER PRIMARY KEY, slot INTEGER NOT NULL,
            model TEXT NOT NULL, tools INTEGER NOT NULL, outputs INTEGER NOT NULL, state TEXT NOT NULL,
            amount INTEGER NOT NULL, metrics TEXT)""")


def settle(path, key, state, metrics):
    if (type(key) is not int or key < 1 or state not in CLOSED or not isinstance(metrics, dict)
            or type(metrics.get("cost")) is not int or metrics["cost"] <= 0):
        raise ValueError("accounting_mismatch")
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("UPDATE debit SET state=?,amount=?,metrics=? WHERE id=? AND state='PENDING' AND amount>=?",
                      (state,metrics["cost"],json.dumps(metrics),key,metrics["cost"])).rowcount != 1:
            raise ValueError("accounting_mismatch")


def run(index, model, tools, digest, *, outputs=8192, retry=False, c1=False, round_index=0, focus=None):
    from . import research_clearance
    if not research_clearance.legacy_allowed():
        raise PermissionError()
    entry, grant = authorized(digest, index, c1=c1)
    if ([model, tools, outputs] not in grant["strategies"] or
            (index > 8 and len(grant["strategies"]) != 1)):
        raise PermissionError()
    key = model_provider.credential()
    if not key:
        raise PermissionError()
    batch = batch_for(grant, digest, "operator") if c1 else None
    if bool(round_index) != (focus is not None) or round_index and not batch:
        raise PermissionError()
    slot = batch.slot(index, round_index) if batch else index
    body = web.request(**entry, model=model, tools=tools, outputs=outputs, focus=focus)
    ticket, warning = reserve(PATH, slot, model, tools, outputs, retry=retry, c1=c1, batch=batch)
    if warning:
        print("C1_BUDGET_75" if c1 else "RESEARCH_BUDGET_75", flush=True)
    # Failure from here leaves a durable pending debit, blocking every subsequent call.
    if authorized(digest, index, c1=c1) != (entry, grant):
        raise PermissionError()
    status = {}
    start = time.monotonic()
    response = model_provider.send(body, key, timeout=240, status=status, research=True)
    elapsed = round((time.monotonic()-start)*1000)
    if not response:
        return dict(status="HALTED", warning=warning, http=status.get("http"), elapsed_ms=elapsed)
    try:
        metrics = web.account(response, model=model, tools=tools, outputs=outputs)
    except (KeyError, TypeError, AttributeError, ValueError):
        # Keep the PENDING debit. Record only typed counters for operator reconciliation.
        observed = {"elapsed_ms": elapsed}
        usage = response.get("usage")
        if isinstance(usage, dict):
            for k in ("input_tokens", "output_tokens"):
                if type(usage.get(k)) is int and 0 <= usage[k] < 10**7:
                    observed[k] = usage[k]
        for item in response.get("output") or []:
            if not isinstance(item, dict) or item.get("type") != "web_search_call":
                continue
            action = item.get("action")
            kind = action.get("type") if isinstance(action, dict) else None
            key = kind if kind in ("search", "open_page", "find_in_page") else "unknown"
            key += "_completed" if item.get("status") == "completed" else "_other"
            observed[key] = observed.get(key, 0) + 1
        with closing(sqlite3.connect(PATH.as_uri()+"?mode=rw", uri=True)) as db, db:
            db.execute("UPDATE debit SET metrics=? WHERE id=? AND state='PENDING' AND metrics IS NULL",
                       (json.dumps(observed), ticket))
        return dict(status="HALTED", warning=warning, observed=observed)
    metrics["elapsed_ms"] = elapsed
    if authorized(digest, index, c1=c1) != (entry, grant):
        raise PermissionError()
    state, leads = web.read(response)
    # Only an unambiguous, billed, closed provider failure may be repeated by operator.
    if (state == "FAILED" and response.get("status") == "failed" and
            (response.get("error") or {}).get("code") == "server_error"):
        state = "TRANSIENT"
    settle(PATH, ticket, state, metrics)
    return dict(status=state, metrics=metrics, warning=warning, leads=leads)
