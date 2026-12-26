"""Immutable private files: fsync file+directory before a READY database reference.

One host lock coordinates publication/deletion with Borg's dump/archive window.
Orphans after a failed DB commit are preserved; never recycled or auto-pruned.
No web/media route exposes this root. No transient provider content accepted.
"""
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path
import fcntl
import hashlib
import os
import re
import stat
import tempfile
import uuid
from django.conf import settings
from django.db import connection, transaction, DatabaseError, InterfaceError
from django.db.models import Max
from django.utils import timezone
from crm.models import ImportJob, ImportFileSnapshot

MAX_FILE_BYTES = 20 * 1024 * 1024

class StorageError(Exception):
    pass


def root():
    value = getattr(settings, 'IMPORT_PRIVATE_ROOT', None)
    if not value:
        raise StorageError('IMPORT_STORAGE_NOT_CONFIGURED')
    path = Path(value)
    if str(value)!=str(path) or str(value).startswith('//') or not path.is_absolute() or '..' in path.parts or path == Path('/'):
        raise StorageError('IMPORT_STORAGE_UNSAFE')
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current /= part
        if current.is_symlink():
            raise StorageError('IMPORT_STORAGE_UNSAFE')
    protected = [settings.BASE_DIR, settings.IMAGE_ORIGINALS_ROOT, settings.IMAGE_RENDITIONS_ROOT, settings.PUBLIC_IMAGE_DELIVERY_ROOT, settings.STATIC_ROOT]
    for item in protected:
        other = Path(item).resolve()
        if path == other or other in path.parents or path in other.parents:
            raise StorageError('IMPORT_STORAGE_OVERLAPS_PROTECTED_PATH')
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.stat().st_mode & 0o077:
        raise StorageError('IMPORT_STORAGE_PERMISSIONS')
    return path


@contextmanager
def storage_lock(*, shared=False):
    path = root() / '.maintenance.lock'
    # The worker may only read snapshots. Use the existing lock on its
    # read-only mount, creating it only on an initial writable API setup.
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW) if shared else os.open(
            path, os.O_RDWR | os.O_NOFOLLOW,
        )
    except FileNotFoundError:
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def file_path(key):
    if not isinstance(key,str) or not re.fullmatch(r'objects/[0-9a-f]{32}',key):
        raise StorageError('INVALID_IMPORT_FILE_KEY')
    path = root()/key
    if path.parent.is_symlink() or path.is_symlink():
        raise StorageError('IMPORT_STORAGE_UNSAFE')
    return path


def _sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _validate_snapshot(kind,content,source):
    if kind not in ImportFileSnapshot.Kind.values or not isinstance(source,dict) or set(source)-{'format','contract','sheets','origin'}:
        raise StorageError('INVALID_IMPORT_SOURCE')
    if source.get('origin') not in ('USER_UPLOAD','GENERATED_REPORT','SYNTHETIC','GOOGLE_SHEET'):
        raise StorageError('INVALID_IMPORT_SOURCE')
    if not isinstance(content,bytes) or not content or len(content)>MAX_FILE_BYTES:
        raise StorageError('IMPORT_FILE_SIZE')
    if not isinstance(source.get('format'),str) or source.get('format') not in {'CSV','XLSX','JSON','GOOGLE_SHEET'} or source.get('contract') not in (None,'KN_IMPORT/1'):
        raise StorageError('INVALID_IMPORT_SOURCE')
    if (source.get('origin')=='GOOGLE_SHEET') != (source.get('format')=='GOOGLE_SHEET'):
        raise StorageError('INVALID_IMPORT_SOURCE')
    sheets=source.get('sheets',[])
    if not isinstance(sheets,list) or len(sheets)>20 or any(not isinstance(v,str) or not 1<=len(v)<=80 or any(c in v for c in '/\\:?#') for v in sheets):
        raise StorageError('INVALID_IMPORT_SOURCE')
    if len(str(source))>8192:
        raise StorageError('INVALID_IMPORT_SOURCE')


def _publish(content):
    """Internal primitive; caller holds storage_lock across publication + DB commit."""
    key = 'objects/'+uuid.uuid4().hex
    target = file_path(key)
    target.parent.mkdir(mode=0o700,exist_ok=True)
    _sync_dir(target.parent.parent)
    fd,tmp = tempfile.mkstemp(prefix='.pending-',dir=target.parent)
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(content);stream.flush();os.fsync(stream.fileno())
        # A new unpredictable key, and link() will not overwrite any old file.
        os.link(tmp,target,follow_symlinks=False)
        _sync_dir(target.parent)
    finally:
        os.unlink(tmp)
    return key,hashlib.sha256(content).hexdigest(),len(content)


def snapshot(*, job_id, user_id, kind, content, source):
    """Trusted orchestrator only. Authorization belongs to the calling job service.

    Caller cannot select a path, version, hash, availability, tenant or MIME type.
    The strict source schema excludes arbitrary provider payloads and URL secrets.
    """
    if connection.vendor != 'postgresql' or connection.in_atomic_block or not connection.get_autocommit():
        raise StorageError('IMPORT_STORAGE_OUTER_TRANSACTION')
    _validate_snapshot(kind,content,source)
    with storage_lock():
        key,checksum,size = _publish(content)
        try:
            with transaction.atomic(durable=True):
                job=ImportJob.objects.select_for_update().get(pk=job_id,workflow_version=2,created_by_id=user_id)
                version=(job.file_snapshots.filter(kind=kind).aggregate(n=Max('version'))['n'] or 0)+1
                return ImportFileSnapshot.objects.create(job=job,created_by_id=user_id,kind=kind,version=version,
                    storage_key=key,sha256=checksum,size=size,source=source)
        except (DatabaseError,InterfaceError):
            raise StorageError('IMPORT_FILE_OUTCOME_REQUIRES_READBACK') from None


def verify(item):
    """No state mutation; restore and user reads share the exact verification."""
    if item.availability=='DELETED':
        return 'DELETED' if not file_path(item.storage_key).exists() else 'DELETED_FILE_PRESENT'
    try:
        with file_path(item.storage_key).open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        return 'READY' if digest==item.sha256 and file_path(item.storage_key).stat().st_size==item.size else 'CORRUPT'
    except FileNotFoundError:
        return 'MISSING'



_worker_source_proofs = OrderedDict()


def _file_identity(info):
    return (info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size, info.st_mode, info.st_uid, info.st_nlink)


def verify_worker_source(item):
    """Caller holds the shared storage lock; memoize digest only for an unchanged file."""
    path = file_path(item.storage_key)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != item.size or info.st_nlink != 1 or info.st_mode & 0o077:
            return False
        identity = _file_identity(info)
        key = (str(path), item.pk, item.sha256, identity)
        if key in _worker_source_proofs:
            return True
        if hashlib.file_digest(stream, "sha256").hexdigest() != item.sha256 or _file_identity(os.fstat(stream.fileno())) != identity:
            return False
        _worker_source_proofs[key] = True
        if len(_worker_source_proofs) > 32:
            _worker_source_proofs.popitem(last=False)
        return True

def read(item):
    if connection.in_atomic_block or not connection.get_autocommit():
        raise StorageError('IMPORT_STORAGE_OUTER_TRANSACTION')
    with storage_lock(shared=True):
        # Never trust a stale READY instance after a tombstone commit/crash.
        current=ImportFileSnapshot.objects.get(pk=item.pk)
        if current.availability!='READY' or verify(current)!='READY':
            raise StorageError('IMPORT_FILE_UNAVAILABLE')
        return file_path(current.storage_key).read_bytes()


def delete_snapshot(*, snapshot_id, policy_reference, approval_reference, backup_reference):
    """Operator-only, no endpoint/scheduler. Explicit approved deletion references.

    Lock excludes backup and ingestion; tombstone commits before unlink. A crash
    leaves a denied file for this same idempotent command to finish on retry.
    Backup retention/purge is a separate required operator action, never promised
    by deleting the live file. Database source/draft purge belongs to job retention.
    """
    if connection.vendor!='postgresql' or connection.in_atomic_block:
        raise StorageError('IMPORT_STORAGE_OUTER_TRANSACTION')
    refs=dict(policy=policy_reference,approval=approval_reference,backup=backup_reference)
    if any(not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9_.:/-]{3,180}',v) for v in refs.values()):
        raise StorageError('IMPORT_DELETION_APPROVAL_REQUIRED')
    with storage_lock():
        with transaction.atomic(durable=True):
            item=ImportFileSnapshot.objects.select_for_update().get(pk=snapshot_id)
            if item.availability=='DELETED':
                if item.deletion_receipt!=refs:raise StorageError('IMPORT_DELETION_RECEIPT_CONFLICT')
            else:
                item.availability='DELETED';item.deleted_at=timezone.now();item.deletion_receipt=refs
                item.save(update_fields=['availability','deleted_at','deletion_receipt'])
        path=file_path(item.storage_key)
        path.unlink(missing_ok=True)
        if path.parent.exists():_sync_dir(path.parent)
        return 'DELETED'
