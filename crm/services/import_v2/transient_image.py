"""Short-lived unselected image results. Refuse anything outside a shared tmpfs."""
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time
from uuid import uuid4

from django.conf import settings

from .image_preparation import ImagePreparationError

TTL_SECONDS = 30 * 60
ENTRY_LIMIT = 24 * 1024
ACTOR_FILE_FORMAT = re.compile(r"actor-[0-9a-f]{32}")
FILE_FORMAT = re.compile(r"[0-9]+-[0-9]+-[0-9a-f]{32}\.json")


def _process_cannot_swap():
    """A private cgroup v2 with a zero swap budget also protects tmpfs writes."""
    try:
        group = next(line.removeprefix("0::/") for line in Path("/proc/self/cgroup").read_text().splitlines()
                     if line.startswith("0::/"))
        base = Path("/sys/fs/cgroup") / group
        return all((base / name).read_text().strip() == "0" for name in ("memory.swap.max", "memory.swap.current"))
    except (OSError, StopIteration):
        return False


def root():
    configured = settings.IMPORT_IMAGE_TRANSIENT_ROOT
    if not configured:
        raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE")
    path = Path(configured)
    approved = Path("/run/kreative-norge-import-previews")
    if path != approved or path.resolve() != path:
        raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE")
    durable_roots = (
        settings.BASE_DIR, settings.STATIC_ROOT, settings.MEDIA_ROOT, settings.IMPORT_PRIVATE_ROOT,
        settings.IMAGE_ORIGINALS_ROOT, settings.IMAGE_RENDITIONS_ROOT, settings.PUBLIC_IMAGE_DELIVERY_ROOT,
        "/srv/kreative-norge", "/var/lib/kreative-norge-backup",
    )
    for configured_root in durable_roots:
        if configured_root:
            durable = Path(configured_root).resolve()
            if path == durable or path in durable.parents or durable in path.parents:
                raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE")
    try:
        info = path.stat()
        lines = Path("/proc/self/mountinfo").read_text().splitlines()
        active_swap = len(Path("/proc/swaps").read_text().splitlines()) > 1
    except OSError:
        raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE") from None
    mounts = []
    for line in lines:
        left, separator, right = line.partition(" - ")
        if separator:
            mount = Path(left.split()[4])
            if path == mount or mount in path.parents:
                filesystem, _, super_options = right.split()[:3]
                mounts.append((len(mount.parts), filesystem, super_options.split(",")))
    if (not mounts or max(mounts)[1] != "tmpfs" or (active_swap and "noswap" not in max(mounts)[2] and not _process_cannot_swap())
            or not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid()):
        raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE")
    return path


def _key(run_id, ordinal, cache_id):
    if not isinstance(cache_id, str) or not re.fullmatch(r"[0-9a-f]{32}", cache_id):
        raise ImagePreparationError("IMAGE_CANDIDATE_UNAVAILABLE")
    return f"{int(run_id)}-{int(ordinal)}-{cache_id}.json"


def write(run_id, ordinal, records):
    path = root()
    payload = {"expires_at": int(time.time()) + TTL_SECONDS,
               "candidates": [dict(record, ref=uuid4().hex) for record in records[:6]]}
    encoded = json.dumps(payload, ensure_ascii=True).encode()
    if len(encoded) > ENTRY_LIMIT:
        raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE")
    temporary = None
    cache_id = uuid4().hex
    try:
        fd, temporary = tempfile.mkstemp(dir=path, prefix=".candidate-")
        with os.fdopen(fd, "wb") as target:
            target.write(encoded)
        os.replace(temporary, path / _key(run_id, ordinal, cache_id))
    except OSError:
        raise ImagePreparationError("IMAGE_TRANSIENT_UNAVAILABLE") from None
    finally:
        if temporary:
            Path(temporary).unlink(missing_ok=True)
    return cache_id, len(payload["candidates"])


def candidate_window(run_id, ordinal, cache_id):
    """Return the original absolute deadline with this exact in-memory result."""
    path = root() / _key(run_id, ordinal, cache_id)
    try:
        fd = os.open(path, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_size > ENTRY_LIMIT:
                return [], None
            payload = json.loads(source.read(ENTRY_LIMIT + 1))
        remaining = payload["expires_at"] - time.time()
        if 0 < remaining <= TTL_SECONDS:
            return payload["candidates"], payload["expires_at"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return [], None


def list_candidates(run_id, ordinal, cache_id):
    return candidate_window(run_id, ordinal, cache_id)[0]


def select(run_id, ordinal, cache_id, ref):
    selected = next((candidate for candidate in list_candidates(run_id, ordinal, cache_id) if candidate["ref"] == ref), None)
    if not selected:
        raise ImagePreparationError("IMAGE_CANDIDATE_UNAVAILABLE")
    return selected


def sweep():
    if not settings.IMPORT_IMAGE_TRANSIENT_ROOT:
        return
    try:
        path = root()
        cutoff = time.time() - TTL_SECONDS
        for item in path.iterdir():
            if FILE_FORMAT.fullmatch(item.name) or ACTOR_FILE_FORMAT.fullmatch(item.name) or item.name.startswith(".candidate-"):
                if item.lstat().st_mtime <= cutoff:
                    item.unlink(missing_ok=True)
    except (ImagePreparationError, OSError):
        return
