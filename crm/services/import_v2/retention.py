"""ADR-013. Work retention is separate from CRM and legacy history."""
from datetime import timedelta, datetime
from hashlib import sha256
import json
import os
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.core.files.storage import storages
from django.db import connection, transaction
from django.db.models.functions import Now

from crm import models as m
from crm.services.images.runtime_lock import acquire_image_storage_cleanup_lock
from . import jobs, storage


class RetentionError(Exception):
    pass


def _one(sql, *params):
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()[0]


def _now():
    return _one("SELECT clock_timestamp()")


def _eligible():
    return m.ImportJob.objects.filter(workflow_version=2, v2_draft__isnull=False)


def _lock(job_id):
    # Same domain fence as all typed 7A–D writes. No provider calls in the fence.
    domain_id = _eligible().filter(pk=job_id).values_list('v2_draft__sharing_domain_id',flat=True).first()
    if not domain_id:
        raise RetentionError('NO_PRIVATE_JOB')
    m.SharingDomain.objects.select_for_update().get(pk=domain_id)
    return _eligible().select_related('v2_draft').select_for_update().get(pk=job_id)


def notice_deadlines(user_id, tenant_id):
    notice = m.ImportInactivityNotice.objects.filter(job__created_by_id=user_id,job__tenant_id=tenant_id,
                                                      job__workflow_version=2,job__status='DRAFT')
    return {k:(v+timedelta(days=30)).isoformat() for k,v in notice.values_list('job_id','sent_at')}


def notify():
    sent = 0
    for pk in _eligible().filter(status='DRAFT').values_list('id', flat=True):
        with transaction.atomic(durable=True):
            job = _lock(pk)
            last = _one("SELECT crm_import_activity(%s)", job.pk)
            now = _now()
            notice = m.ImportInactivityNotice.objects.filter(job=job)
            if job.status != 'DRAFT' or last > now - timedelta(days=90):
                notice.delete()
                continue
            if not notice.filter(sent_at__gte=last+timedelta(days=90)).exists():
                m.ImportInactivityNotice.objects.update_or_create(job=job, defaults={'sent_at':now})
                sent += 1
    return sent


def action(*, user_id, tenant_id, job_id, expected_revision, action):
    from . import analysis
    if action not in ('cancel','resume') or type(expected_revision) is not int:
        raise jobs.DraftError('INVALID_RETENTION_ACTION')
    with jobs.boundary():
        jobs.authorize(user_id=user_id, tenant_id=tenant_id)
        state, _ = jobs._state(job_id, user_id, tenant_id)
        job = state.job
        if job.created_by_id != user_id:
            raise jobs.DraftError('ACCESS_DENIED')
        if state.revision != expected_revision:
            raise jobs.DraftError('STALE_REVISION')
        if action == 'cancel' and job.status == 'CANCELLED':
            return {'status':job.status}
        if job.status != 'DRAFT':
            raise jobs.DraftError('JOB_CLOSED')
        notice = m.ImportInactivityNotice.objects.filter(job=job)
        if action == 'resume' and not notice.exists():
            raise jobs.DraftError('STALE_REVISION')
        if action == 'cancel':
            for run in m.ImportAnalysisRun.objects.select_for_update().filter(draft__job=job,stop_code=''):
                analysis._stop(run, 'STALE', _now())
            job.status = 'CANCELLED'
        notice.delete()
        m.ImportJob.objects.filter(pk=job.pk).update(status=job.status,updated_at=Now())
        return {'status':job.status}


def _foreign_refs(obj, exclude):
    for relation in obj._meta.related_objects:
        model = relation.related_model
        if model not in exclude and model._base_manager.filter(**{relation.field.name:obj.pk}).exists():
            return True
    return False


def _images(job):
    """Conservative: SQL ownership, no other preparer, no reference from any CRM/audit table."""
    prep = m.ImportImagePreparation.objects
    ours = prep.filter(run__draft__job=job)
    other = prep.exclude(run__draft__job=job)
    assets = m.ImageAsset.objects.select_for_update().filter(
        importoriginal__isnull=False, pk__in=ours.values('asset_id')).order_by('pk')
    sets = m.ImageRenditionSet.objects.select_for_update().filter(
        importrenditions__isnull=False,pk__in=ours.values('rendition_set_id')).order_by('pk')
    files, drop_sets, drop_assets = [], [], []
    for group in sets:
        if other.filter(rendition_set=group).exists() or _foreign_refs(group, {
                m.ImportImagePreparation, m.ImportRenditions, m.ImageRendition}):
            continue
        items = list(group.renditions.select_for_update())
        if any(_foreign_refs(item,set()) for item in items):
            continue
        drop_sets.append(group.pk)
        files.extend(['image_renditions_public', item.artifact_storage_key, item.checksum_sha256] for item in items)
    for asset in assets:
        if other.filter(asset=asset).exists() or asset.rendition_sets.exclude(pk__in=drop_sets).exists():
            continue
        if _foreign_refs(asset,{m.ImportImagePreparation,m.ImportOriginal,m.ImageRenditionSet}):
            continue
        drop_assets.append(asset.pk)
        files.append(['image_originals_private',asset.private_storage_key,asset.checksum_sha256])
    return files, drop_sets, drop_assets


def _delete(query):
    # SQL constraints remain active. Django's Collector cannot order the
    # append-only chain with deferred FKs. No cascading through CRM relations.
    query._raw_delete(query.db)


def _clear_job(job, sets, assets):
    runs = m.ImportAnalysisRun.objects.filter(draft__job=job)
    tasks = m.ImportAnalysisTask.objects.filter(run__in=runs)
    _delete(m.ImageRendition.objects.filter(rendition_set_id__in=sets))
    _delete(m.ImageRenditionSet.objects.filter(pk__in=sets))
    _delete(m.ImageAsset.objects.filter(pk__in=assets))
    _delete(m.ImportRenditions.objects.filter(rendition_set_id__in=sets))
    _delete(m.ImportOriginal.objects.filter(asset_id__in=assets))
    _delete(m.ImportDelivery.objects.filter(completion__job=job))
    _delete(m.ImportCompletion.objects.filter(job=job))
    _delete(m.ImportReviewRevision.objects.filter(job=job))
    _delete(m.ImportPreparedImageApproval.objects.filter(run__in=runs))
    _delete(m.ImportImagePreparation.objects.filter(run__in=runs))
    _delete(m.ImportImageRenewal.objects.filter(run__in=runs))
    _delete(m.ImportModelOffer.objects.filter(run__in=runs))
    _delete(m.ImportSearchAttempt.objects.filter(run__in=runs))
    _delete(m.ImportSearchSelection.objects.filter(run__in=runs))
    _delete(m.ImportRegistrySearch.objects.filter(run__in=runs))
    _delete(m.ImportOfficialLookup.objects.filter(run__in=runs))
    _delete(m.ImportAnalysisResult.objects.filter(task__in=tasks))
    _delete(m.ImportAnalysisAttempt.objects.filter(task__in=tasks))
    _delete(tasks)
    _delete(runs)
    _delete(m.ImportDraftRevision.objects.filter(job=job))
    _delete(m.ImportFileSnapshot.objects.filter(job=job))
    _delete(m.ImportInactivityNotice.objects.filter(job=job))
    _delete(m.ImportDraftState.objects.filter(job=job))
    _delete(m.ImportJob.objects.filter(pk=job.pk,workflow_version=2))


def _directory(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or not path.is_dir() or path == Path('/'):
        raise RetentionError('INDEPENDENT_HISTORY_REQUIRED')
    import_root = storage.root()
    if path == import_root or import_root in path.parents or path in import_root.parents:
        raise RetentionError('SEPARATE_HISTORY_REQUIRED')
    st = path.stat()
    if st.st_uid != os.geteuid() or st.st_mode & 0o077:
        raise RetentionError('PRIVATE_HISTORY_REQUIRED')
    return path


def _write_once(path, value):
    encoded = json.dumps(value,sort_keys=True,separators=(',',':')).encode()
    if path.is_symlink():
        raise RetentionError('UNSAFE_HISTORY_FILE')
    if path.exists():
        if path.read_bytes() != encoded:
            raise RetentionError('HISTORY_CONFLICT')
        return
    temporary = path.with_suffix('.writing')
    with os.fdopen(os.open(temporary,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as out:
        out.write(encoded)
        out.flush()
        os.fsync(out.fileno())
    os.link(temporary,path)
    temporary.unlink()
    storage._sync_dir(path.parent)


def _target(alias,key):
    if alias == 'import':
        return storage.file_path(key)
    if alias not in ('image_originals_private','image_renditions_public'):
        raise RetentionError('INVALID_FILE_KIND')
    backend = storages[alias]
    root = Path(backend.location).resolve()
    path = root/key
    if path.resolve() != path or root not in path.parents or not key.startswith('tenants/'):
        raise RetentionError('INVALID_IMAGE_PATH')
    return path


def _finish_files(journal):
    if journal.is_symlink():
        raise RetentionError('UNSAFE_HISTORY_FILE')
    if not journal.exists():
        return
    payload = json.loads(journal.read_bytes())
    if not m.ImportErasureReceipt.objects.filter(reference=UUID(journal.stem)).exists():
        raise RetentionError('UNCOMMITTED_ERASURE')
    with transaction.atomic(durable=True):
        acquire_image_storage_cleanup_lock()
        for alias,key,checksum in payload:
            path = _target(alias,key)
            if not path.exists():
                continue
            # A concurrent ingest can have readopted immutable content.
            if (m.ImageAsset.objects.filter(private_storage_key=key).exists()
                    or m.ImageRendition.objects.filter(artifact_storage_key=key).exists()
                    or m.ImportFileSnapshot.objects.filter(storage_key=key).exists()):
                continue
            if not path.is_file() or path.stat().st_nlink!=1 or sha256(path.read_bytes()).hexdigest()!=checksum:
                raise RetentionError('FILE_IDENTITY_CHANGED')
            path.unlink()
            storage._sync_dir(path.parent)
    journal.unlink()
    storage._sync_dir(journal.parent)


def _erase_locked(job, folder, *, restore=None):
    acquire_image_storage_cleanup_lock()
    status = _one('SELECT crm_import_due(%s)',job.pk) if restore is None else restore['status']
    if status is None:
        raise RetentionError('NOT_DUE')
    reference = str(job.v2_draft.source_id)
    now = _now()
    if restore is None and (m.ImportAnalysisAttempt.objects.filter(task__run__draft__job=job,lease_until__gt=now,
                              outcome='LEASED').exists() or m.ImportImageRenewal.objects.filter(
                              run__draft__job=job,lease_until__gt=now,outcome='LEASED').exists()
                              or m.ImportRegistrySearch.objects.filter(run__draft__job=job, lease_until__gt=now, outcome='LEASED').exists()
                              or m.ImportOfficialLookup.objects.filter(run__draft__job=job, lease_until__gt=now, outcome='LEASED').exists()):
        raise RetentionError('ACTIVE_LEASE')
    manifests = list(job.file_snapshots.all())
    images,sets,assets = _images(job)
    files = [['import',item.storage_key,item.sha256] for item in manifests] + images
    for alias, key, checksum in files:
        path = _target(alias,key)
        if path.exists() and (not path.is_file() or path.stat().st_nlink!=1 or sha256(path.read_bytes()).hexdigest()!=checksum):
            raise RetentionError('FILE_IDENTITY_CHANGED')
    journal = folder/(reference+'.pending')
    intent = folder/(reference+'.intent')
    event = dict(reference=reference,version=1,status=status,erased_at=now.isoformat())
    if restore is not None:
        if restore['reference'] != reference or _one('SELECT current_database()')!='restore_smoke':
            raise RetentionError('ISOLATED_RESTORE_ONLY')
        event = restore
    elif intent.exists() or journal.exists() or (folder/(reference+'.proof')).exists():
        raise RetentionError("UNRESOLVED_HISTORY")
    m.ImportErasureReceipt.objects.create(reference=reference, transaction_id=0, status=status,
        erased_at=now if restore is None else datetime.fromisoformat(event['erased_at']),
        files=len(manifests),revisions=job.draft_revisions.count())
    _clear_job(job, sets, assets)
    with connection.cursor() as cursor:
        cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
    _write_once(journal, files)
    if restore is None:
        _write_once(intent, event)
    return journal


def _confirm(intent):
    # Only a different transaction can confirm durability, including after a lost COMMIT reply.
    if connection.in_atomic_block or intent.is_symlink():
        raise RetentionError('CONFIRM_OUTSIDE_COMMIT')
    event = json.loads(intent.read_bytes())
    receipt = m.ImportErasureReceipt.objects.filter(reference=UUID(intent.stem)).first()
    if not receipt or event != dict(reference=str(receipt.reference), status=receipt.status,
                                    version=receipt.version, erased_at=receipt.erased_at.isoformat()):
        raise RetentionError('UNCONFIRMED_ERASURE')
    _write_once(intent.with_suffix('.proof'),event)
    intent.unlink()
    storage._sync_dir(intent.parent)


def erase(job_id,folder):
    """Operator only. Excludes backups and normal private-file readers until fsync."""
    with storage.storage_lock():
        folder = _directory(folder)
        with transaction.atomic(durable=True):
            journal = _erase_locked(_lock(job_id),folder)
        _confirm(journal.with_suffix('.intent'))
        _finish_files(journal)


def history_digest(folder):
    """Trusted comparison value must come from independent operations custody."""
    folder = _directory(folder)
    entries = sorted(folder.iterdir())
    digest = sha256(b'KN-IMPORT-STAGING-1')
    for path in entries:
        if path.is_symlink() or not path.is_file() or path.suffix != '.proof':
            raise RetentionError('HISTORY_NOT_SETTLED')
        if str(UUID(path.stem))!=path.stem:
            raise RetentionError('UNKNOWN_PROOF')
        digest.update(path.name.encode()+b':' + sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _isolated(folder):
    if _one('SELECT current_database()')!='restore_smoke':
        raise RetentionError('ISOLATED_RESTORE_ONLY')
    root = Path('/run/kn-import-restore')
    targets = {
        'imports': settings.IMPORT_PRIVATE_ROOT, 'proof': folder,
        'originals': storages['image_originals_private'].location,
        'renditions': storages['image_renditions_public'].location,
    }
    if (settings.PUBLIC_SITE_ORIGIN=='https://staging.northernsound.no'
            or getattr(settings,'IMPORT_WORKER_ENVIRONMENT','')=='staging'
            or root.resolve()!=root or not root.is_dir()
            or any(not value or Path(value)!=root/name or Path(value).resolve()!=root/name
                   or not Path(value).is_dir() for name,value in targets.items())):
        raise RetentionError('ISOLATED_FILES_REQUIRED')


def reconcile(folder, *, restore=False, expected_digest=None):
    if restore:
        _isolated(folder)
    with storage.storage_lock():
        folder = _directory(folder)
        if list(folder.glob('*.writing')):
            raise RetentionError('INTERRUPTED_HISTORY_WRITE')
        if restore:
            if not expected_digest or history_digest(folder)!=expected_digest:
                raise RetentionError('INDEPENDENT_HISTORY_MISMATCH')
        else:
            for intent in folder.glob('*.intent'):
                _confirm(intent)
        for proof in sorted(folder.glob('*.proof')):
            if proof.is_symlink():
                raise RetentionError('UNSAFE_HISTORY_FILE')
            item = json.loads(proof.read_bytes())
            reference = UUID(proof.stem)
            if item['reference']!=str(reference) or item['version']!=1:
                raise RetentionError('INVALID_HISTORY')
            pk = _eligible().filter(v2_draft__source_id=reference).values_list('pk',flat=True).first()
            if pk:
                if not restore:
                    raise RetentionError('LIVE_JOB_CONFLICTS_WITH_PROOF')
                with transaction.atomic(durable=True):
                    _erase_locked(_lock(pk),folder,restore=item)
            elif m.ImportFileSnapshot.objects.filter(pk=reference).exists():
                raise RetentionError('ORPHANED_SOURCE')
        for journal in folder.glob('*.pending'):
            _finish_files(journal)
        for reference in m.ImportErasureReceipt.objects.values_list('reference',flat=True):
            if not (folder/(str(reference)+'.proof')).is_file():
                raise RetentionError('INCOMPLETE_HISTORY')
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM crm_importerasurereceipt WHERE erased_at+interval '12 months'<=statement_timestamp()")
        return history_digest(folder)


def expired_ids():
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM crm_importjob WHERE workflow_version=2 AND crm_import_due(id) IS NOT NULL ORDER BY id")
        return [r[0] for r in cursor.fetchall()]
