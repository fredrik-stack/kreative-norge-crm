import importlib.util
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from io import StringIO

spec = importlib.util.spec_from_file_location("history",Path(__file__).resolve().parents[1]/"import_history.py")
history = importlib.util.module_from_spec(spec)
spec.loader.exec_module(history)


class ErasureAnchorTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.identity = str(uuid4())
        self.record = dict(version=1,reference=self.identity,status="COMPLETED",erased_at="2026-12-26T02:00:00+00:00")
        self.records = {self.identity:self.record}

    def test_missing_or_out_of_sequence_archive_is_not_a_checkpoint(self):
        entries = [dict(name=history.PREFIX+f"{i:012d}-{status}") for i,status in enumerate(["sealed","pending","sealed"])]
        self.assertEqual(history.latest(dict(archives=entries[::-1])),entries[-1]['name'])
        for sequence in [entries[1:],entries[::2],entries+entries,[dict(name=history.PREFIX+"000000000000-pending")]]:
            with self.assertRaises(ValueError):
                history.latest(dict(archives=sequence))

    def test_payload_has_no_import_values_and_never_loses_older_proof(self):
        self.assertNotEqual(history.validate(self.records),history.validate({}))
        for bad in [{}, {self.identity:dict(self.record,status='CANCELLED')},
                    {self.identity:dict(self.record,rows=['private value'])}]:
            with self.assertRaises(ValueError):
                history.advance(self.records,bad)
        with self.assertRaises(ValueError):
            history.validate({self.identity:dict(self.record,name='Synthetic')})

    def test_export_and_check_cannot_release_resurrected_source(self):
        anchor=self.root/'anchor'
        anchor.write_bytes(history.encode(self.records))
        copy=self.root/'proof'
        with patch('sys.stdout',new=StringIO()):
            history.run('unpack',str(anchor),str(copy))
            history.run('compare',str(anchor),str(copy))
            with patch('sys.stdin',new=StringIO('["'+str(uuid4())+'"]')):
                history.run('restore-check',str(anchor))
            with patch('sys.stdin',new=StringIO('["'+self.identity+'"]')), self.assertRaises(ValueError):
                history.run('restore-check',str(anchor))
        (copy/'unfinished.intent').write_text('{}')
        with self.assertRaises(ValueError):
            history.local(copy)

    def test_remote_pending_stops_recovery_after_loss_or_rollback(self):
        anchor=self.root/'anchor'
        anchor.write_bytes(history.encode({}))
        plan=self.root/'plan'
        check=self.root/'check'
        check.write_bytes(history.encode(dict(expired=1,history_digest=history.validate({}),references=[self.identity])))
        old=self.root/'old'
        copy=self.root/'copy'
        copy.mkdir(mode=0o700)
        with patch('sys.stdout',new=StringIO()):
            history.run('prepare',str(anchor),str(check),str(plan))
            with self.assertRaises(ValueError):
                history.run('resume',str(plan),str(copy),str(old))
            with self.assertRaises(ValueError):
                history.run('settled',str(plan),str(anchor))
            (copy/(self.identity+'.intent')).write_bytes(history.encode(self.record))
            history.run('resume',str(plan),str(copy),str(old))
            self.assertEqual(old.read_bytes(),anchor.read_bytes())
            new=self.root/'next'
            new.write_bytes(history.encode(self.records))
            history.run('settled',str(plan),str(new))

    def test_reject_malformed_restore_selection(self):
        archive=self.root/'anchor'
        archive.write_bytes(history.encode({}))
        for value in ['{}','null','["bad"]','[3]']:
            with patch('sys.stdin',new=StringIO(value)),self.assertRaises(ValueError):
                history.run('restore-check',str(archive))
