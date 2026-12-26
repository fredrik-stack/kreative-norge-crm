import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('import_files',Path(__file__).resolve().parents[1]/'import_files.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class ImportRestoreTests(unittest.TestCase):
    def test_all_files_not_only_representative_sample(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'objects').mkdir();rows=[]
            for suffix in ('a','b'):
                key='objects/'+suffix*32;data=b'synthetic '+suffix.encode();(root/key).write_bytes(data)
                rows.append(dict(storage_key=key,manifest_version=1,sha256=hashlib.sha256(data).hexdigest(),size=len(data),availability='READY'))
            self.assertEqual(module.verify_chain(root,rows)['ready'],2)
            (root/rows[1]['storage_key']).unlink()
            with self.assertRaisesRegex(ValueError,'MISSING'):module.verify_chain(root,rows)
    def test_traversal_symlinks_version_and_tombstone_are_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'objects').mkdir();key='objects/'+'a'*32;path=root/key
            row=dict(storage_key=key,manifest_version=1,sha256='0'*64,size=1,availability='DELETED')
            self.assertEqual(module.verify_chain(root,[row])['deleted'],1)
            path.write_bytes(b'x')
            with self.assertRaisesRegex(ValueError,'DELETED_FILE_PRESENT'):module.verify_chain(root,[row])
            for changes in ({'storage_key':'../secret'},{'manifest_version':2},{'availability':'MISSING'}):
                with self.assertRaises(ValueError):module.verify_chain(root,[row|changes])
            path.unlink();path.symlink_to(root/'unavailable')
            with self.assertRaisesRegex(ValueError,'SYMLINK'):module.verify_chain(root,[row])

    def test_interrupted_cleanup_with_zero_manifests_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'objects').mkdir()
            for name in ('a'*32,'.pending-synthetic'):
                path=root/'objects'/name
                path.write_bytes(b'orphan')
                with self.assertRaisesRegex(ValueError,'UNTRACKED'):
                    module.verify_chain(root,[])
                path.unlink()
