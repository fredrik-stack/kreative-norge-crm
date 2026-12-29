"""Single isolated ten-case comparison. No task queue, CRM queries or public endpoint.

Operators pin the separately graded cases before launch. Only aggregates leave the
process. Even a crash leaves the exclusive campaign file and its last reservation.
"""
from collections import Counter
from hashlib import sha256
from html import escape
import json
import math
import os
from pathlib import Path
from random import SystemRandom
from statistics import median
import time

from django.conf import settings

from . import enrichment, model_package, model_provider as provider, model_rates

LEDGER = Path("/var/lib/import-comparison/global-01.jsonl")
CAP = 2_000_000
TASK = "EXCERPT"
TIMEOUT = 120


def prepare(sources, rubric, models):
    if (not models or len(set(models)) != len(models) or not set(models) <= model_rates.RATES.keys()
            or not isinstance(sources, list) or len(sources) != 10 or not isinstance(rubric, list)
            or len(rubric) != 10 or len(models)*10 > 100):
        raise ValueError()
    cases = []
    for index, (item, grades) in enumerate(zip(sources, rubric)):
        if (set(item) != model_package.ACTOR_KEYS or item["ordinal"] != index
                or item["require_website"] is not False):
            raise ValueError()
        name = item["name"]
        actor = model_package._actor(item, {index: name}, set(), [TASK], model=models[0])
        evidence = actor["evidence"]
        texts = evidence[TASK]
        if (not isinstance(grades, dict) or grades.keys() != texts.keys()
                or not set(grades.values()) <= {"READY", "EDIT", "WRONG", "WEAK"}
                or len(set(texts.values())) != len(texts)):
            raise ValueError()
        requests = {m: provider.request(name, TASK, evidence, model=m) for m in models}
        if not all(requests.values()):
            raise ValueError()
        # Give the existing paragraph rules the very same texts as an About page.
        page = enrichment.OfficialPage(item["url"])
        page.about = True
        for passage in texts.values():
            page.feed("<p>" + escape(passage) + "</p>")
        page.close()
        baseline = next((key for key, text in texts.items() if text == page.excerpt), None)
        cases.append((evidence, requests, grades, baseline))
    if (len({a["name"].casefold() for a in sources}) != 10
            or len({enrichment.website_host(a["url"]) for a in sources}) != 10
            or not any("READY" in r.values() for r in rubric)
            or not any(set(r.values()) == {"WRONG"} for r in rubric)
            or not any(set(r.values()) == {"WEAK"} for r in rubric)):
        raise ValueError()
    return cases


def score(grades, chosen):
    if chosen is None:
        return "missed" if set(grades.values()) & {"READY", "EDIT"} else "correct_abstention"
    return grades[chosen].lower()


def grade_choice(grades, choice):
    """Separate safe non-selection from recognition of a different entity."""
    outcome = score(grades, choice["key"])
    result = Counter([outcome])
    if choice["key"] is None:
        wrong_only = set(grades.values()) == {"WRONG"}
        if choice["reason"] == "WRONG_ENTITY":
            result["recognized_wrong" if wrong_only else "false_wrong"] += 1
        elif wrong_only:
            result["other_safe_reason"] += 1
        elif outcome == "correct_abstention":
            result["weak_abstention"] += 1
    return result


def _append(stream, record):
    stream.write(json.dumps(record, sort_keys=True)+"\n")
    stream.flush()
    os.fsync(stream.fileno())


def _measure(cases, models, credential, expires, stream):
    # Do not reveal the method to scoring. Grades already frozen by candidate ID.
    methods = list(models)
    SystemRandom().shuffle(methods)
    counts = {m: Counter() for m in [*methods, "rules"]}
    times = {m: [] for m in methods}
    spent = 0
    maximum, output, _ = provider.LIMITS[TASK]
    complete = {}
    for i, (evidence, requests, grades, baseline) in enumerate(cases):
        counts["rules"][score(grades, baseline)] += 1
        # Balance positions across ten cases without concurrent sends or retries.
        shift = i % len(methods)
        for model in methods[shift:] + methods[:shift]:
            reserve = model_rates.cost(model, maximum, output)
            if spent + reserve > CAP or time.time()+TIMEOUT >= expires:
                _append(stream, dict(completed_cases=i, comparable=complete, total=spent))
                raise ValueError()
            stats = counts[model]
            stats["calls"] += 1
            _append(stream, dict(model=model, call=stats["calls"], ceiling=spent+reserve))
            status = {}
            start = time.monotonic()
            response = provider.send(requests[model], credential, timeout=TIMEOUT, status=status)
            times[model].append(round(1000*(time.monotonic()-start)))
            if response is None:
                stats["timeout" if status.get("timeout") else "transport_or_rejection"] += 1
                if type(status.get("http")) is int:
                    stats["http_"+str(status["http"])] += 1
                # No usable receipt. Keep the upper bound and terminate, never replay.
                _append(stream, dict(model=model, stopped=dict(stats), upper_bound=spent+reserve,
                                     completed_cases=i, comparable=complete))
                raise ValueError()
            try:
                charge = provider.usage_cost(TASK, response, model=model)
            except ValueError:
                _append(stream, dict(model=model, receipt_mismatch=True, reserved=spent+reserve,
                                     completed_cases=i, comparable=complete))
                raise
            spent += charge
            stats["micro_usd"] += charge
            choices = provider.validate(response, evidence, model=model)
            if not choices:
                reason = response.get("incomplete_details")
                truncated = isinstance(reason, dict) and reason.get("reason") == "max_output_tokens"
                stats["truncated" if truncated else "invalid"] += 1
            else:
                stats.update(grade_choice(grades, choices[TASK]))
            _append(stream, dict(model=model, charged=charge, total=spent, warning=spent*4 >= CAP*3))
            if not choices or stats["wrong"]:
                _append(stream, dict(model=model, stopped=dict(stats), completed_cases=i, comparable=complete))
                raise ValueError()
        complete = {method: dict(summary) for method, summary in counts.items()}
    for model, values in times.items():
        counts[model].update(median_ms=median(values), p95_ms=sorted(values)[math.ceil(.95*len(values))-1])
    result = dict(total_micro_usd=spent, warning=spent*4 >= CAP*3, metrics=counts)
    _append(stream, result)
    return result


def run(raw, key, *, digest, key_digest, models, issued):
    """Private one-shot runner, separate container, no web/worker dispatch path."""
    if (settings.DEBUG or settings.IMPORT_WORKER_ENVIRONMENT != "staging" or settings.IMPORT_MODEL_SCOPE
            or settings.PUBLIC_SITE_ORIGIN != "https://staging.northernsound.no"
            or type(issued) is not int or not issued <= time.time() < issued+86400
            or max(len(raw), len(key)) > 65536
            or sha256(raw).hexdigest() != digest or sha256(key).hexdigest() != key_digest):
        raise ValueError()
    cases = prepare(provider.parse(raw), provider.parse(key), models)
    credential = provider.credential()
    if not credential:
        raise ValueError()
    fd = os.open(LEDGER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as stream:
        _append(stream, dict(standard={model: model_rates.tariff(model) for model in models}))
        directory = os.open(LEDGER.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return _measure(cases, models, credential, issued+86400, stream)
