"""Private, bounded copy of formatted cells. No Google credentials, refresh or formula execution."""
import json
import re

from django.conf import settings

from . import schema


def client_id():
    value = settings.IMPORT_GOOGLE_CLIENT_ID
    # Never echo a secret, credentials document or non-Google endpoint.
    if isinstance(value, str) and re.fullmatch(r"[0-9]+(?:-[A-Za-z0-9_-]+)?\.apps\.googleusercontent\.com", value):
        return value
    return ""


def inspect_copy(content):
    from .sources import MAX_CELL, MAX_COLUMNS, MAX_ROWS, MAX_TEXT_BYTES, SourceError, _table

    def invalid():
        return SourceError("INVALID_SHEETS_COPY")

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise invalid()
        return result

    if not isinstance(content, bytes) or not content or len(content) > MAX_TEXT_BYTES:
        raise SourceError("IMPORT_FILE_SIZE")
    try:
        data = json.loads(content.decode("utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise invalid() from None
    if not isinstance(data, dict) or set(data) != {"version", "sheets"}:
        raise invalid()
    tabs = data["sheets"]
    if type(data["version"]) is not int or data["version"] != 1 or not isinstance(tabs, list) or not 1 <= len(tabs) <= 20:
        raise invalid()
    result = {}
    remaining = MAX_ROWS
    for tab in tabs:
        if not isinstance(tab, dict) or set(tab) != {"title", "values"}:
            raise invalid()
        name, rows = tab["title"], tab["values"]
        if (not isinstance(name, str) or not name.strip() or len(name) > 80 or name in result
                or any(not c.isprintable() or c in "/\\:?#" for c in name)):
            raise invalid()
        if not isinstance(rows, list) or not rows or not rows[0]:
            raise SourceError("SOURCE_HEADERS_REQUIRED_UNIQUE")
        remaining -= len(rows) - 1
        if remaining < 0:
            raise SourceError("SOURCE_ROW_LIMIT")
        for row in rows:
            if not isinstance(row, list) or len(row) > MAX_COLUMNS:
                raise SourceError("SOURCE_COLUMN_LIMIT")
            for value in row:
                if not isinstance(value, str) or "\0" in value or len(value) > MAX_CELL:
                    raise invalid()
                try:
                    value.encode("utf-8")
                except UnicodeError:
                    raise invalid() from None
        result[name] = _table(rows)
    if not any(tab["rows"] for tab in result.values()):
        raise SourceError("SHEETS_COPY_EMPTY")
    package = set(result) == set(schema.SHEETS) and all(
        set(result[name]["headers"]) == set(fields) for name, fields in schema.SHEETS.items()
    )
    return {"format": "GOOGLE_SHEET", "contract": schema.VERSION if package else None, "sheets": result}
