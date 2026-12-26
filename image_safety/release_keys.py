from __future__ import annotations

import re
import uuid
from collections.abc import Iterable


SQUARE_PROFILE = "pillow-square-v4"
SQUARE_SIZE = (512, 512)
SQUARE_VARIANTS = frozenset({"square"})
# Legacy sets and public-key allowlist still include every historic variant.
REQUIRED_RELEASE_VARIANTS = frozenset({"square", "landscape", "share"})
PUBLIC_RELEASE_EXTENSIONS = {
    "jpeg": "jpg",
    "png": "png",
    "webp": "webp",
}


class InvalidPublicReleaseKeyError(ValueError):
    pass


def canonical_release_id(release_id: uuid.UUID | str) -> str:
    try:
        value = uuid.UUID(str(release_id))
    except (AttributeError, TypeError, ValueError) as error:
        raise InvalidPublicReleaseKeyError(
            "Release ID must be a valid UUIDv4."
        ) from error
    if value.version != 4:
        raise InvalidPublicReleaseKeyError("Release ID must be UUIDv4.")
    return str(value)


def build_public_release_key(
    release_id: uuid.UUID | str,
    variant: str,
    output_format: str,
) -> str:
    canonical_id = canonical_release_id(release_id)
    if variant not in REQUIRED_RELEASE_VARIANTS:
        raise InvalidPublicReleaseKeyError("Unsupported public image variant.")
    try:
        extension = PUBLIC_RELEASE_EXTENSIONS[output_format]
    except KeyError as error:
        raise InvalidPublicReleaseKeyError(
            "Unsupported public image output format."
        ) from error
    return f"releases/{canonical_id}/{variant}.{extension}"


def required_variants(processing_version: str) -> frozenset[str]:
    return SQUARE_VARIANTS if processing_version == SQUARE_PROFILE else REQUIRED_RELEASE_VARIANTS


def complete_renditions(processing_version: str, renditions) -> bool:
    expected = required_variants(processing_version)
    return (
        len(renditions) == len(expected)
        and {r.variant for r in renditions} == expected
        and (processing_version != SQUARE_PROFILE or all(
            (r.width, r.height) == SQUARE_SIZE and r.output_format in {"png", "webp"}
            for r in renditions
        ))
    )


def complete_artifacts(
    items: Iterable[tuple[str, str, str, str]], *, tenant_id: int | None = None,
) -> bool:
    """Verify variant/key/format/sha at boundaries without ORM profile metadata.

    The immutable artifact path carries the processing version. Never infer a
    new release from a damaged legacy set with only its square left.
    """
    items = tuple(items)
    if len(items) == 3 and {variant for variant, *_ in items} == REQUIRED_RELEASE_VARIANTS:
        return all(f"/artifacts/{SQUARE_PROFILE}/" not in key for _, key, _, _ in items)
    if len(items) != 1:
        return False
    variant, key, fmt, sha = items[0]
    if variant != "square" or fmt not in {"png", "webp"} or not re.fullmatch("[0-9a-f]{64}", sha):
        return False
    tenant = "[1-9][0-9]*" if tenant_id is None else str(tenant_id)
    return bool(re.fullmatch(
        rf"tenants/{tenant}/artifacts/{SQUARE_PROFILE}/[0-9a-f]{{64}}/[0-9a-f]{{64}}/square-{sha}\.{fmt}",
        key,
    ))
