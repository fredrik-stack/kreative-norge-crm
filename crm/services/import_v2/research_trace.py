"""Bounded decision counters for the existing short-lived trial measurement.

Only fixed keys. No values, identities, URLs, exception text or persistent logs.
First occurrence order is meaningful within a field/source in each round.
"""
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar

_ACTIVE = ContextVar("trial_counters", default=None)
_SOURCES = frozenset("main unit register site home child directory model package editor".split())
_FIELDS = frozenset("identity org_number place website email phone facebook_url instagram_url".split())
_EVENTS = frozenset("""
    empty truncated failed multiple owner parent branch selected missing unmatched ambiguous
    none format path citation disagree eligible attempt cached limit fetched parsed redirected
    redirect downgrade large timeout network decoding http absent not_found rate content denied confirmed
    unproven conflict blocked unbound invalid wrong_owner alternatives available unavailable
    submitted skipped candidate observed no_contact found no_source no_entry repeated
    """.split())


@contextmanager
def capture():
    counters = Counter()
    token = _ACTIVE.set(counters)
    try:
        yield counters
    finally:
        _ACTIVE.reset(token)


def mark(source, field, event):
    counters = _ACTIVE.get()
    if counters is not None and source in _SOURCES and field in _FIELDS and event in _EVENTS:
        counters[f"{source}.{field}.{event}"] += 1


def drain():
    counters = _ACTIVE.get()
    if not counters:
        return {}
    result = dict(counters)
    counters.clear()
    return result
