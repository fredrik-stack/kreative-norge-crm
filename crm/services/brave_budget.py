"""One owner trial on staging. Debits are final, including lost responses.

Only the three distinct web purposes need deduplication keys. Image records
never identify an actor, account, query, image, import or editor operation.
"""
import logging
import time

from django.conf import settings
from django.db import DatabaseError, connection, transaction
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone
from django.utils.crypto import salted_hmac

from crm.models import BraveTrialReservation as Debit, ImportSiteSearch

LIMIT = 50_000
WARNING = 37_500
logger = logging.getLogger(__name__)
PURPOSES = ("OFFICIAL", "SOCIAL", "REFINED")
ORIGIN = "https://staging.northernsound.no"


def enabled():
    return (settings.BRAVE_SHARED_BUDGET_ENABLED is True and settings.PUBLIC_SITE_ORIGIN == ORIGIN
            and type(settings.BRAVE_IMAGE_SEARCH_USER_ID) is int and settings.BRAVE_IMAGE_SEARCH_USER_ID > 0
            and bool(settings.BRAVE_IMAGE_SEARCH_API_KEY))


def paused():
    # Switching off the flag after activation cannot reopen the old trial or
    # exempt paid image requests from the limit. Never widen a misplaced flag.
    return not enabled() and (settings.BRAVE_SHARED_BUDGET_ENABLED is True or
                              (settings.PUBLIC_SITE_ORIGIN == ORIGIN and Debit.objects.exists()))


def _ledger(cursor):
    # The old 20-seat trial and the shared ledger were mutually exclusive
    # writes. Both remain charged. A hole is never permission to reuse an ID.
    cursor.execute("""
        SELECT COALESCE(MAX(id) FILTER (WHERE shared), 0),
               COALESCE(MAX(id) FILTER (WHERE NOT shared), 0), COUNT(*),
               BOOL_OR(outcome = 'LEASED' AND lease_until > statement_timestamp()),
               BOOL_OR(outcome NOT IN ('FOUND', 'EMPTY', 'RATE_LIMITED', 'REVOKED', 'LEASED')
                       OR (outcome = 'LEASED' AND lease_until <= statement_timestamp()))
        FROM (
            SELECT id, outcome, lease_until, TRUE AS shared FROM crm_bravetrialreservation
            UNION ALL
            SELECT id, outcome, lease_until, FALSE AS shared FROM crm_importsitesearch
        ) AS reservations
    """)
    last, legacy, count, active, unknown = cursor.fetchone()
    used = last + legacy
    if unknown or count != used:
        state = "DISABLED"
    elif used >= LIMIT:
        state = "EXHAUSTED"
    else:
        state = "BUSY" if active else "AVAILABLE"
    return state, used, last


def remaining():
    if not enabled():
        return None
    with connection.cursor() as cursor:
        _, used, _ = _ledger(cursor)
    return max(0, LIMIT - used)


def _warn(used):
    if used == WARNING:
        logger.warning("Brave staging: 75%% av rammen er reservert (%d kall, 187,50 USD).", used)


def _tokens(keys, query):
    def token(kind, value):
        return salted_hmac("brave-budget:" + kind, value, algorithm="sha256").hexdigest()
    # Pseudonymous within a single analysis only, including the original
    # salted name key. Do not link searches on a business across analyses.
    return {k: token(k, v) for k, v in keys.items()} | {
        "query_key": token("web", keys["name_key"] + ":" + " ".join(query.casefold().split())),
    }


def _used(keys, purpose, query):
    if purpose == "OFFICIAL" and ImportSiteSearch.objects.filter(Q(*keys.items(), _connector=Q.OR)).exists():
        return True
    tokens = _tokens(keys, query)
    duplicate = Q(query_key=tokens.pop("query_key")) | (Q(purpose=purpose) & Q(*tokens.items(), _connector=Q.OR))
    return Debit.objects.filter(duplicate).exists()


def status(keys, purpose, query):
    if _used(keys, purpose, query):
        return "USED"
    if not enabled():
        return "DISABLED"
    with connection.cursor() as cursor:
        state, _, _ = _ledger(cursor)
    return state


def _allocate(cursor):
    cursor.execute("SELECT pg_advisory_xact_lock(73623, 2)")
    state, used, last = _ledger(cursor)
    return state, used + 1, last + 1


def reserve_web(keys, purpose, query, lease_until):
    """Inside the review transaction, after the provider lock and before commit."""
    if not connection.in_atomic_block or not enabled() or purpose not in PURPOSES:
        return "DISABLED", None
    with connection.cursor() as cursor:
        state, used, seat = _allocate(cursor)
    if state != "AVAILABLE":
        return state, None
    if _used(keys, purpose, query):
        return "USED", None
    debit = Debit.objects.create(id=seat, purpose=purpose, lease_until=lease_until, **_tokens(keys, query))
    transaction.on_commit(lambda: _warn(used))
    return state, debit


def finish_web(seat, outcome, started, count):
    Debit.objects.filter(pk=seat.pk, outcome="LEASED", lease_until__gt=Now()).update(
        outcome=outcome, elapsed_ms=_elapsed(started), offered=count)


def _elapsed(started):
    return max(0, int((time.monotonic() - started) * 1000))


def reserve_image():
    """Editor image searches can run in a managed profile transaction.

    Use a short, independent transaction on the same database. Even if the
    caller rolls back or disappears, the seat must not become available again.
    Never hold the counter lock over the provider call.
    """
    from .images.brave import BraveImageSearchError
    if not enabled():
        if paused():
            raise BraveImageSearchError("provider_rate_limited", "Brave-prøven er stanset.")
        return None
    db = connection.copy()
    try:
        db.set_autocommit(False)
        with db.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            cursor.execute("SET LOCAL lock_timeout='2s'")
            state, used, seat = _allocate(cursor)
            if state == "EXHAUSTED":
                raise BraveImageSearchError("provider_rate_limited", "Felles søkebudsjett for Brave er brukt.")
            if state != "AVAILABLE":
                raise BraveImageSearchError("provider_rate_limited", "Brave-prøven er stanset.")
            cursor.execute("""
                INSERT INTO crm_bravetrialreservation (id, purpose, created_at, lease_until, outcome, offered)
                VALUES (%s, 'IMAGE', clock_timestamp(), clock_timestamp() + INTERVAL '30 seconds', 'LEASED', 0)
                RETURNING lease_until
            """, [seat])
            expires, = cursor.fetchone()
        db.commit()
        _warn(used)
    except DatabaseError:
        raise BraveImageSearchError("provider_unavailable", "Kunne ikke bekrefte reservasjonen for bildesøk.") from None
    finally:
        db.close()
    if not enabled() or timezone.now() >= expires:
        raise BraveImageSearchError("provider_unavailable", "Reservasjonen for bildesøk utløp.")
    return seat


def finish_image(seat, outcome, started, count=0):
    if seat is None:
        return
    db = connection.copy()
    try:
        with db.cursor() as cursor:
            cursor.execute("""
                UPDATE crm_bravetrialreservation SET outcome=%s, elapsed_ms=%s, offered=%s
                 WHERE id=%s AND purpose='IMAGE' AND outcome='LEASED' AND lease_until > statement_timestamp()
            """, [outcome, _elapsed(started), count, seat])
    except DatabaseError:
        # The debit remains spent and its missing outcome remains observable.
        pass
    finally:
        db.close()
