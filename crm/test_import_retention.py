from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.db import DatabaseError, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from crm import models as m, test_import_v2_start as start, test_import_v2_image_preparation as images
from crm.services.import_v2 import jobs, retention, storage, image_preparation


def history(test):
    directory = TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    test.ledger = Path(directory.name).resolve()


def old_cancel(job):
    m.ImportJob.objects.filter(pk=job).update(status='CANCELLED',updated_at=timezone.now()-timedelta(days=31))


@override_settings(**start.FLAGS)
class RetentionTests(TransactionTestCase):
    create = start.ImportStartTests.create
    command = start.ImportStartTests.command

    def setUp(self):
        start.ImportStartTests.setUp(self)
        history(self)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_inactivity_notice_then_resume_or_controlled_erasure(self):
        with patch('django.utils.timezone.now',return_value=timezone.now()-timedelta(days=125)):
            left, right = self.create(), self.create()
        recent = self.create()
        self.assertEqual(retention.notify(),2)
        self.assertEqual(retention.notify(),0)
        overview = {j['id']:j for j in jobs.list_jobs(**self.ctx)}
        self.assertIsNone(overview[recent['id']]['delete_after'])
        self.assertTrue(overview[left['id']]['delete_after'])
        with self.assertRaisesMessage(retention.RetentionError,'NOT_DUE'):
            retention.erase(left['id'],self.ledger)
        m.ImportInactivityNotice.objects.update(sent_at=timezone.now()-timedelta(days=31))
        url=f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{left['id']}/retention/"
        self.assertEqual(self.client.post(url,dict(action='resume',expected_revision=2),format='json').status_code,409)
        self.assertEqual(self.client.post(url,dict(action='resume',expected_revision=1),format='json').status_code,200)
        with self.assertRaisesMessage(retention.RetentionError,'NOT_DUE'):
            retention.erase(left['id'],self.ledger)
        retention.erase(right['id'],self.ledger)
        self.assertEqual(m.ImportErasureReceipt.objects.get().status,'INACTIVE')
        self.assertEqual(m.ImportJob.objects.count(),2)
        self.assertEqual(retention.notify(),0)

    def test_server_denies_premature_receipt_and_history_deletes(self):
        state=self.create()
        with self.assertRaises(DatabaseError),transaction.atomic():
            m.ImportErasureReceipt.objects.create(reference=state['source_id'],status='CANCELLED',
                erased_at=timezone.now(),transaction_id=0,files=1,revisions=1)
        with self.assertRaises(DatabaseError),transaction.atomic():
            m.ImportDraftRevision.objects.all().delete()
        with self.assertRaisesMessage(retention.RetentionError,'ISOLATED_RESTORE_ONLY'):
            retention.reconcile(self.ledger,restore=True)
        with self.assertRaisesMessage(retention.RetentionError,'SEPARATE_HISTORY_REQUIRED'):
            retention.erase(state['id'],storage.root())

    def test_cancel_replay_full_chain_and_recover_after_commit(self):
        state=self.create()
        state=self.command(state,dict(kind='SETTINGS',settings=self.choices|{'name':'Another private name'}))
        command=dict(**self.ctx,job_id=state['id'],expected_revision=2,action='cancel')
        for _ in range(2):
            self.assertEqual(retention.action(**command)['status'],'CANCELLED')
        with self.assertRaisesMessage(jobs.DraftError,'JOB_CLOSED'):
            self.command(state,dict(kind='SETTINGS',settings=self.choices))
        with self.assertRaisesMessage(retention.RetentionError,'NOT_DUE'):
            retention.erase(state['id'],self.ledger)
        old_cancel(state['id'])
        legacy=m.ImportJob.objects.create(created_by=self.user,tenant=self.tenant,source_type='CSV',import_mode='COMBINED')
        with self.assertRaisesMessage(retention.RetentionError,'NO_PRIVATE_JOB'):
            retention.erase(legacy.pk,self.ledger)
        original=storage.file_path(m.ImportFileSnapshot.objects.get().storage_key)
        with patch.object(retention,'_finish_files',side_effect=OSError()),self.assertRaises(OSError):
            retention.erase(state['id'],self.ledger)
        self.assertTrue(original.is_file())
        self.assertEqual(m.ImportJob.objects.get().pk,legacy.pk)
        self.assertFalse(m.ImportDraftRevision.objects.exists())
        self.assertFalse(m.ImportFileSnapshot.objects.exists())
        retention.reconcile(self.ledger)
        retention.reconcile(self.ledger)
        self.assertFalse(original.exists())
        receipt = m.ImportErasureReceipt.objects.get()
        self.assertEqual(receipt.revisions,2)
        self.assertNotIn("private name",next(self.ledger.glob('*.proof')).read_text())
        self.assertFalse(list(self.ledger.glob('*.pending')))
        with self.assertRaises(DatabaseError),transaction.atomic():
            receipt.delete()

    def test_operator_requires_the_same_offsite_selection_before_erasing(self):
        from django.core.management import call_command, CommandError
        from io import StringIO
        import hashlib,json
        state=self.create()
        old_cancel(state['id'])
        def operate(*args):
            out=StringIO()
            with patch('crm.management.commands.maintain_imports.validate_runtime'):
                call_command('maintain_imports',*args,'--history',str(self.ledger),'--database-identity',
                             'postgresql:1:test_kn','--synthetic',stdout=out)
            return json.loads(out.getvalue())
        # Substitute the runtime pin for arbitrary CI test database names.
        with patch('crm.management.commands.maintain_imports.database_identity',return_value='postgresql:1:test_kn'), \
                patch('crm.services.domain_backfill.database_identity',return_value='postgresql:1:test_kn'):
            plan=operate('check')
            self.assertEqual(plan['references'],[str(m.ImportFileSnapshot.objects.get().pk)])
            opts=['apply','--history-digest',plan['history_digest'],'--selection-digest']
            with self.assertRaisesMessage(CommandError,'DUE_SET_CHANGED'):
                operate(*opts,'0'*64)
            self.assertTrue(m.ImportJob.objects.exists())
            selection=hashlib.sha256(json.dumps(plan['references'],separators=(',',':')).encode()).hexdigest()
            self.assertEqual(operate(*opts,selection)['erased'],1)
            self.assertFalse(m.ImportJob.objects.exists())

    def test_rollback_after_intent_never_certifies_or_deletes_after_reopen(self):
        state=self.create()
        old_cancel(state['id'])
        def interrupt(path,value):
            original_write(path,value)
            if path.suffix=='.intent':
                raise OSError('crash before commit')
        original_write=retention._write_once
        with patch.object(retention,'_write_once',side_effect=interrupt),self.assertRaises(OSError):
            retention.erase(state['id'],self.ledger)
        self.assertFalse(list(self.ledger.glob('*.proof')))
        self.assertFalse(m.ImportErasureReceipt.objects.exists())
        with self.assertRaisesMessage(retention.RetentionError,'UNCONFIRMED_ERASURE'):
            retention.reconcile(self.ledger)
        self.assertEqual(storage.verify(m.ImportFileSnapshot.objects.get()),'READY')
        with self.assertRaisesMessage(retention.RetentionError,'HISTORY_NOT_SETTLED'):
            retention.history_digest(self.ledger)

    def test_lost_commit_reply_confirms_before_cleaning_bytes(self):
        state=self.create()
        old_cancel(state['id'])
        self.assertEqual(retention.expired_ids(),[state['id']])
        source=storage.file_path(m.ImportFileSnapshot.objects.get().storage_key)
        prior=retention.history_digest(self.ledger)
        with patch.object(retention,'_confirm',side_effect=OSError()),self.assertRaises(OSError):
            retention.erase(state['id'],self.ledger)
        self.assertTrue(source.exists())
        self.assertFalse(list(self.ledger.glob('*.proof')))
        self.assertNotEqual(retention.reconcile(self.ledger),prior)
        self.assertFalse(source.exists())
        self.assertEqual(len(list(self.ledger.glob('*.proof'))),1)

    def test_restore_requires_isolated_roots_and_complete_external_proof(self):
        with patch.object(retention,'_one',return_value='restore_smoke'),self.assertRaisesMessage(
                retention.RetentionError,'ISOLATED_FILES_REQUIRED'):
            retention.reconcile(self.ledger,restore=True)
        with patch.object(retention,'_isolated'),self.assertRaisesMessage(
                retention.RetentionError,'INDEPENDENT_HISTORY_MISMATCH'):
            retention.reconcile(self.ledger,restore=True,expected_digest='0'*64)

    def test_missing_durable_proof_rolls_back_database(self):
        state=self.create()
        old_cancel(state['id'])
        with patch.object(retention,'_write_once',side_effect=OSError()),self.assertRaises(OSError):
            retention.erase(state['id'],self.ledger)
        self.assertTrue(m.ImportDraftRevision.objects.exists())
        self.assertEqual(storage.verify(m.ImportFileSnapshot.objects.get()),'READY')
        self.assertFalse(m.ImportErasureReceipt.objects.exists())


@override_settings(**start.FLAGS,IMPORT_V2_ANALYSIS_ENABLED=True,IMPORT_V2_MATCHING_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_ENABLED=True,IMPORT_V2_IMAGE_PREP_ENABLED=True,
                   IMPORT_V2_IMAGE_NETWORK_ENABLED=False,IMAGE_ASSET_FEATURE_ENABLED=True)
class RetainUsedImageTests(TransactionTestCase):
    create = start.ImportStartTests.create
    command = start.ImportStartTests.command
    start = images.PrivateImagePreparationTests.start
    encoded_image = images.PrivateImagePreparationTests.encoded_image

    def setUp(self):
        images.PrivateImagePreparationTests.setUp(self)
        history(self)

    def test_shared_asset_retained_until_last_preparation(self):
        states=[]
        for _ in range(2):
            state=self.start()
            states.append(state['id'])
            prepared=image_preparation.prepare(operation_id=uuid4(),kind='UPLOAD',options=self.options,
                                             upload=self.encoded_image(),**self.scope)
            image_preparation.approve(operation_id=uuid4(),preparation_id=prepared['id'],expected_revision=0,
                                     rights=True,alt_text='',credit='',**self.scope)
        self.assertEqual(m.ImportOriginal.objects.count(),1)
        self.assertEqual(m.ImportRenditions.objects.count(),1)
        for index,job_id in enumerate(states):
            old_cancel(job_id)
            retention.erase(job_id,self.ledger)
            for model in (m.ImageAsset,m.ImageRenditionSet,m.ImportAnalysisRun,m.ImportImagePreparation):
                self.assertEqual(model.objects.count(),1-index)
        self.assertFalse(m.ImageRendition.objects.exists())
        self.assertFalse(m.ImportAnalysisResult.objects.exists())
        self.assertFalse(m.ImportAnalysisAttempt.objects.exists())
