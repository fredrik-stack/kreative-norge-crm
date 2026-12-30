"""Operator-only Del B trial. Isolated durable ledger. No provider content in accounting."""
import hashlib
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from crm.models import ImportModelBudget, Tenant
from crm.services import sharing_access
from . import model_provider, research_web as web

CAP = 25_000_000
HOLD = 3_000_000
# global-01 charged + entire outstanding historical reservation (including reconciled slots).
BASELINE = 48_296 + 254_800
PATH = Path("/ledger/research-v1.sqlite3")
GRANT = Path("/grant/approved.json")


def authorized(digest, index, now=None):
    if (settings.DEBUG or settings.IMPORT_WORKER_ENVIRONMENT != "staging"
            or settings.PUBLIC_SITE_ORIGIN != "https://staging.northernsound.no"
            or type(index) is not int or not 1 <= index <= 45):
        raise PermissionError()
    raw = model_provider.private_bytes(GRANT, 16384)
    if hashlib.sha256(raw).hexdigest() != digest or digest != os.environ.get("KN_RESEARCH_PIN"):
        raise PermissionError()
    grant = model_provider.parse(raw)
    now = now or timezone.now().timestamp()
    if (not grant["issued"] <= now < grant["expiry"] <= grant["issued"] + 86400
            or grant["version"] != web.VERSION):
        raise PermissionError()
    entry = grant["cases"][str(index)]
    if set(entry) != {"name", "place"}:
        raise PermissionError()
    user = settings.BRAVE_IMAGE_SEARCH_USER_ID
    tenant = Tenant.objects.get(slug="musikkontoretnord")
    if not user or tenant.pk != grant["office"] or user != grant["owner"]:
        raise PermissionError()
    for capability in (sharing_access.Capability.MANAGE_IMPORT_DRAFT, sharing_access.Capability.SHARED_MATCH):
        permission = sharing_access.assess_access(user_id=user, tenant_id=tenant.pk,
            sharing_domain_id=tenant.sharing_domain_id, capability=capability)
        if not permission.allowed or permission.agreement_id != grant["agreement"]:
            raise PermissionError()
    if list(ImportModelBudget.objects.values_list("calls", "reserved", "confirmed", "accounted", "halted")) != [
            (5, 254800, 5, 9904, False)]:
        raise PermissionError()
    return entry, grant


def reserve(path, index, model, tools, outputs, *, retry=False, c1=False):
    maximum = web.limits(model, tools, outputs)
    if type(index) is not int or not (46 <= index <= 110 if c1 else 1 <= index <= 45):
        raise ValueError("bad_slot")
    if c1 and (model != web.ASTRA or tools != 8 or outputs != 8192 or retry):
        raise ValueError("bad_strategy")
    # Operator provisions the ledger once, outside the short-lived evidence directory.
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM debit WHERE state IN ('PENDING','STOP')").fetchone():
            raise ValueError("reconcile_first")
        rows = db.execute("SELECT model,tools,outputs,state FROM debit WHERE slot=?", (index,)).fetchall()
        equivalent = [r for r in rows if r[:3] == (model,tools,outputs)]
        if retry:
            if len(equivalent) != 1 or equivalent[0][3] != "TRANSIENT":
                raise ValueError("no_retry")
        elif equivalent or (index > 8 and rows):
            raise ValueError("duplicate")
        if outputs != 8192 and not any(r[0:2] == (model,tools) and r[3] == "TRUNCATED" for r in rows):
            raise ValueError("no_truncation")
        total, ordinary = db.execute("SELECT coalesce(sum(amount),0),"
            "coalesce(sum(CASE WHEN slot<=40 THEN amount ELSE 0 END),0) FROM debit").fetchone()
        if BASELINE + total + maximum > CAP - (HOLD if c1 and index <= 105 else 0) or (index <= 40 and BASELINE + ordinary + maximum > CAP-HOLD):
            raise ValueError("capacity")
        key = db.execute("INSERT INTO debit(slot,model,tools,outputs,state,amount) VALUES(?,?,?,?,'PENDING',?)",
                         (index, model, tools, outputs, maximum)).lastrowid
        return key, (BASELINE+total+maximum)*4 >= CAP*3


def provision(path):
    with path.open("xb"):
        path.chmod(0o600)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE debit(id INTEGER PRIMARY KEY, slot INTEGER NOT NULL,
            model TEXT NOT NULL, tools INTEGER NOT NULL, outputs INTEGER NOT NULL, state TEXT NOT NULL,
            amount INTEGER NOT NULL, metrics TEXT)""")


def settle(path, key, state, metrics):
    with closing(sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("UPDATE debit SET state=?,amount=?,metrics=? WHERE id=? AND state='PENDING' AND amount>=?",
                      (state,metrics["cost"],json.dumps(metrics),key,metrics["cost"])).rowcount != 1:
            raise ValueError("accounting_mismatch")


def run(index, model, tools, digest, *, outputs=8192, retry=False):
    entry, grant = authorized(digest, index)
    if ([model, tools, outputs] not in grant["strategies"] or
            (index > 8 and len(grant["strategies"]) != 1)):
        raise PermissionError()
    key = model_provider.credential()
    if not key:
        raise PermissionError()
    body = web.request(**entry, model=model, tools=tools, outputs=outputs)
    ticket, warning = reserve(PATH, index, model, tools, outputs, retry=retry)
    # Failure from here leaves a durable pending debit, blocking every subsequent call.
    if authorized(digest, index) != (entry, grant):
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
    if authorized(digest, index) != (entry, grant):
        raise PermissionError()
    state, leads = web.read(response)
    # Only an unambiguous, billed, closed provider failure may be repeated by operator.
    if (state == "FAILED" and response.get("status") == "failed" and
            (response.get("error") or {}).get("code") == "server_error"):
        state = "TRANSIENT"
    settle(PATH, ticket, state, metrics)
    return dict(status=state, metrics=metrics, warning=warning, leads=leads)
