"""Read optional public presentation metadata without touching the database."""
import json

from django.core.exceptions import ImproperlyConfigured


def read_public_contact_layout(value):
    """Entries are [sharing domain, actor, [previously visible edge IDs in order]]."""
    if not value:
        return {}
    error = "Invalid PUBLIC_CONTACT_LAYOUT"
    if len(value) > 32768:
        raise ImproperlyConfigured(error)
    result = {}
    try:
        entries = json.loads(value)
        if type(entries) is not list:
            raise ValueError
        for entry in entries:
            if type(entry) is not list:
                raise ValueError
            domain, actor, edges = entry
            if type(edges) is not list or any(
                type(i) is not int or not 0 < i <= 2**63 - 1 for i in (domain, actor, *edges)
            ):
                raise ValueError
            if len(set(edges)) != len(edges) or (domain, actor) in result:
                raise ValueError
            result[domain, actor] = tuple(edges)
    except (ValueError, TypeError, RecursionError):
        raise ImproperlyConfigured(error) from None
    return result
