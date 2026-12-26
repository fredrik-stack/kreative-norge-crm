"""Private presentation metadata for previously blank lists. No contact IDs."""
import json

from django.core.exceptions import ImproperlyConfigured


def read_blank_contact_lists(value):
    if not value:
        return frozenset()
    error = "Invalid PUBLIC_BLANK_CONTACT_LISTS"
    if len(value) > 32768:
        raise ImproperlyConfigured(error)
    try:
        entries = json.loads(value)
        if type(entries) is not list or any(
            type(row) is not list or len(row) != 2 or
            any(type(key) is not int or not 0 < key <= 2**63 - 1 for key in row)
            for row in entries
        ):
            raise ValueError
        return frozenset(tuple(row) for row in entries)
    except (ValueError, TypeError, RecursionError):
        raise ImproperlyConfigured(error) from None
