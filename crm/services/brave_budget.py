"""One owner trial on staging. Debits are final, including lost responses.

Only the three distinct web purposes need deduplication keys. Image records
never identify an actor, account, query, image, import or editor operation.
"""
import time

from django.conf import settings
from django.db import DatabaseError, connection
from django.db.models import Max, Q
from django.utils import timezone
from django.utils.crypto import salted_hmac

from crm.models import BraveTrialReservation as Debit, ImportSiteSearch

LIMIT = 5000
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


def remaining():
    if not enabled():
        return None
    return max(0, LIMIT - (Debit.objects.aggregate(last=Max("id"))["last"] or 0))


def _tokens(keys, query):
    def token(kind, value):
        return salted_hmac("brave-budget:" + kind, value, algorithm="sha256").hexdigest()
    # Pseudonymous within a single analysis only, including the original
    # salted name key. Do not link searches on a business across analyses.
    return {k: token(k, v) for k, v in keys.items()} | {
        "query_key": token("web", keys["name_key"] + ":" + " ".join(query.casefold().split())),
    }


def status(keys, purpose, query):
    if purpose == "OFFICIAL" and ImportSiteSearch.objects.filter(Q(*keys.items(), _connector=Q.OR)).exists():
        return "USED"
    tokens = _tokens(keys, query)
    duplicate = Q(query_key=tokens.pop("query_key")) | (Q(purpose=purpose) & Q(*tokens.items(), _connector=Q.OR))
    if Debit.objects.filter(duplicate).exists():
        return "USED"
    return "AVAILABLE" if remaining() else "EXHAUSTED"


def _allocate(cursor):
    cursor.execute("SELECT pg_advisory_xact_lock(73623, 2)")
    cursor.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM crm_bravetrialreservation")
    value, = cursor.fetchone()
    return value if value <= LIMIT else None


def reserve_web(keys, purpose, query, lease_until):
    """Inside the review transaction, after the provider lock and before commit."""
    if not connection.in_atomic_block or not enabled() or purpose not in PURPOSES:
        return "DISABLED", None
    with connection.cursor() as cursor:
        seat = _allocate(cursor)
    result = status(keys, purpose, query)
    if result != "AVAILABLE":
        return result, None
    return result, Debit.objects.create(id=seat, purpose=purpose, lease_until=lease_until, **_tokens(keys, query))


def finish_web(seat, outcome, started, count):
    Debit.objects.filter(pk=seat.pk, outcome="LEASED").update(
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
            seat = _allocate(cursor)
            if seat is None:
                raise BraveImageSearchError("provider_rate_limited", "Felles søkebudsjett for Brave er brukt.")
            cursor.execute("""
                INSERT INTO crm_bravetrialreservation (id, purpose, created_at, lease_until, outcome, offered)
                VALUES (%s, 'IMAGE', clock_timestamp(), clock_timestamp() + INTERVAL '30 seconds', 'LEASED', 0)
                RETURNING lease_until
            """, [seat])
            expires, = cursor.fetchone()
        db.commit()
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
                 WHERE id=%s AND purpose='IMAGE' AND outcome='LEASED'
            """, [outcome, _elapsed(started), count, seat])
    except DatabaseError:
        # The debit remains spent and its missing outcome remains observable.
        pass
    finally:
        db.close()
