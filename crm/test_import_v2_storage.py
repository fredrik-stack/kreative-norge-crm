import hashlib
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from django.db import transaction, DatabaseError, connection, InterfaceError
from crm.models import ImportJob, ImportFileSnapshot, Tenant
from crm.services.import_v2 import storage


class ImportStorageTests(TransactionTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.options=override_settings(IMPORT_PRIVATE_ROOT=str(Path(self.tmp.name).resolve()));self.options.enable();self.addCleanup(self.options.disable)
        self.user=get_user_model().objects.create_user(username='synthetic-import-storage')
        self.tenant=Tenant.objects.create(name='Synthetic',slug='synthetic-import-storage')
        self.job=ImportJob.objects.create(tenant=self.tenant,created_by=self.user,workflow_version=2,source_type='XLSX',import_mode='COMBINED')
    def write(self,**kw):
        return storage.snapshot(**(dict(job_id=self.job.pk,user_id=self.user.pk,kind='ORIGINAL',content=b'synthetic original',source={'format':'CSV','origin':'SYNTHETIC'})|kw))
    def test_ready_file_is_durable_immutable_private_and_versioned(self):
        item=self.write();second=self.write();report=self.write(kind='REPORT')
        self.assertEqual((item.version,second.version,report.version),(1,2,1))
        self.assertEqual(storage.read(item),b'synthetic original')
        self.assertEqual(storage.file_path(item.storage_key).stat().st_mode&0o777,0o600)
        for change in ({'storage_key':'objects/'+uuid.uuid4().hex},{'job_id':999},{'source':{}},{'sha256':'0'*64}):
            with self.assertRaises(DatabaseError),transaction.atomic():ImportFileSnapshot.objects.filter(pk=item.pk).update(**change)
        with self.assertRaises(DatabaseError),transaction.atomic():item.delete()
    def test_missing_corrupt_and_restart_use_actual_bytes(self):
        item=self.write();storage.file_path(item.storage_key).write_bytes(b'corrupt')
        self.assertEqual(storage.verify(item),'CORRUPT')
        with self.assertRaisesMessage(storage.StorageError,'UNAVAILABLE'):storage.read(item)
        storage.file_path(item.storage_key).unlink();self.assertEqual(storage.verify(item),'MISSING')
    def test_failed_db_commit_keeps_orphan_and_never_marks_ready(self):
        with patch.object(ImportFileSnapshot.objects,'create',side_effect=InterfaceError('synthetic')):
            with self.assertRaises(storage.StorageError):self.write()
        self.assertEqual(ImportFileSnapshot.objects.count(),0)
        self.assertEqual(len(list((Path(self.tmp.name)/'objects').iterdir())),1)
        self.assertEqual(self.write().version,1)
    def test_file_failure_cannot_create_ready_reference(self):
        with patch.object(storage.os,'fsync',side_effect=OSError('synthetic')):
            with self.assertRaises(OSError):self.write()
        self.assertEqual(ImportFileSnapshot.objects.count(),0)
    def test_safety_paths_bad_source_and_legacy_job_rejected(self):
        with override_settings(IMPORT_PRIVATE_ROOT='//app/imports'):
            with self.assertRaises(storage.StorageError):storage.root()
        for key in ('../secret','objects/../secret','/etc/passwd'):
            with self.assertRaises(storage.StorageError):storage.file_path(key)
        with override_settings(IMPORT_PRIVATE_ROOT=str(Path(self.tmp.name).resolve()/'link')):
            (Path(self.tmp.name).resolve()/'link').symlink_to(Path(self.tmp.name),target_is_directory=True)
            with self.assertRaises(storage.StorageError):self.write()
        for source in ({'origin':'PROVIDER','url':'https://example.test/secret'},{'origin':'SYNTHETIC','raw_provider':{}},{'origin':'SYNTHETIC','format':{'raw_provider':'secret'}},{'origin':'SYNTHETIC','format':'https://secret.test/?token=x'},{'origin':'SYNTHETIC','format':'CSV','contract':{'token':'secret'}},{'origin':'SYNTHETIC','format':'CSV','sheets':['https://secret.test/?token=x']}):
            with self.assertRaises(storage.StorageError):self.write(source=source)
        with self.assertRaises(DatabaseError),transaction.atomic():ImportJob.objects.filter(pk=self.job.pk).update(workflow_version=1)
    def test_tombstone_precedes_unlink_and_retry_finishes_after_crash(self):
        item=self.write();refs=dict(policy_reference='SYNTHETIC-POLICY',approval_reference='SYNTHETIC-APPROVAL',backup_reference='SYNTHETIC-BACKUP')
        with patch.object(Path,'unlink',side_effect=OSError('synthetic crash')):
            with self.assertRaises(OSError):storage.delete_snapshot(snapshot_id=item.pk,**refs)
        with self.assertRaises(storage.StorageError):storage.read(item)
        item.refresh_from_db();self.assertEqual(item.availability,'DELETED')
        with self.assertRaises(storage.StorageError):storage.read(item)
        self.assertEqual(storage.delete_snapshot(snapshot_id=item.pk,**refs),'DELETED')
        self.assertEqual(storage.verify(item),'DELETED')
        with self.assertRaises(storage.StorageError):storage.delete_snapshot(snapshot_id=item.pk,**(refs|{'policy_reference':'OTHER'}))
    def test_restore_verifies_every_manifest_and_detects_corruption(self):
        from ops.backup.import_files import verify_chain
        a=self.write();b=self.write(kind='REPORT')
        rows=list(ImportFileSnapshot.objects.values('storage_key','manifest_version','sha256','size','availability'))
        self.assertEqual(verify_chain(self.tmp.name,rows)['ready'],2)
        storage.file_path(b.storage_key).write_bytes(b'broken report')
        with self.assertRaisesMessage(ValueError,'CORRUPT'):verify_chain(self.tmp.name,rows)
    def test_legacy_services_and_api_do_not_accept_v2_job(self):
        import importlib
        for module,name in [('preview','run_import_preview'),('commit','commit_import_job')]:
            with self.assertRaisesMessage(ValueError,'Legacy import'):getattr(importlib.import_module('crm.services.import.'+module),name)(self.job)
    def test_backup_lock_excludes_deletion_until_archive_window_ends(self):
        import threading,time
        from django.db import close_old_connections
        item=self.write();done=threading.Event();errors=[]
        def remove():
            close_old_connections()
            try:storage.delete_snapshot(snapshot_id=item.pk,policy_reference='SYNTHETIC-POLICY',approval_reference='SYNTHETIC-APPROVAL',backup_reference='SYNTHETIC-BACKUP')
            except Exception as error:errors.append(type(error).__name__)
            finally:close_old_connections();done.set()
        with storage.storage_lock(shared=True):
            worker=threading.Thread(target=remove);worker.start()
            self.assertFalse(done.wait(0.15))
            self.assertTrue(storage.file_path(item.storage_key).exists())
        worker.join(5);self.assertTrue(done.is_set());self.assertEqual(errors,[])
        item.refresh_from_db();self.assertEqual(storage.verify(item),'DELETED')

    @override_settings(SECURE_SSL_REDIRECT=False)
    def test_legacy_admin_cannot_list_read_create_or_mutate_v2(self):
        from django.test import Client
        from django.contrib import admin
        self.user.is_staff=True;self.user.is_superuser=True;self.user.set_password('synthetic-only');self.user.save()
        client=Client();client.force_login(self.user)
        detail=f'/admin/crm/importjob/{self.job.pk}/change/'
        self.assertEqual(client.get(detail).status_code,302)
        self.assertEqual(client.post(detail,{'status':'COMPLETED'}).status_code,302)
        self.job.refresh_from_db();self.assertEqual(self.job.status,'DRAFT')
        request=type('Request',(),{'user':self.user})()
        model_admin=admin.site._registry[ImportJob]
        self.assertNotIn('workflow_version',model_admin.get_form(request).base_fields)
        self.assertFalse(model_admin.get_queryset(request).filter(pk=self.job.pk).exists())

    def test_reverse_requires_unused_history_and_read_committed(self):
        import importlib
        guard=importlib.import_module('crm.migrations.0055_private_import_storage').require_unused
        from django.apps import apps
        with self.assertRaisesMessage(RuntimeError,'history'),transaction.atomic():
            with connection.schema_editor() as editor:guard(apps,editor)
        with self.assertRaisesMessage(RuntimeError,'READ COMMITTED'),transaction.atomic():
            with connection.cursor() as cursor:cursor.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            with connection.schema_editor() as editor:guard(apps,editor)
