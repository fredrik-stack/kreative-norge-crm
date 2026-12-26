"""Fail-closed private manifest verification, usable without Django in isolated restore."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def verify_chain(root, manifests):
    root=Path(root)
    if root.is_symlink():raise ValueError('IMPORT_RESTORE_UNSAFE_ROOT')
    counts={'files':0,'ready':0,'deleted':0}
    expected=set()
    for item in manifests:
        key=item['storage_key']
        if not re.fullmatch(r'objects/[0-9a-f]{32}',key) or item['manifest_version']!=1:
            raise ValueError('IMPORT_RESTORE_INVALID_MANIFEST')
        path=root/key
        if path.is_symlink() or path.parent.is_symlink():raise ValueError('IMPORT_RESTORE_SYMLINK')
        counts['files']+=1
        if item['availability']=='DELETED':
            if path.exists():raise ValueError('IMPORT_RESTORE_DELETED_FILE_PRESENT')
            counts['deleted']+=1
            continue
        if item['availability']!='READY':raise ValueError('IMPORT_RESTORE_UNAVAILABLE_REFERENCE')
        try:
            with path.open('rb') as stream:
                hasher=hashlib.sha256()
                for chunk in iter(lambda:stream.read(1024*1024),b''):hasher.update(chunk)
                digest=hasher.hexdigest()
        except FileNotFoundError:raise ValueError('IMPORT_RESTORE_MISSING_FILE') from None
        if digest!=item['sha256'] or path.stat().st_size!=item['size']:
            raise ValueError('IMPORT_RESTORE_CORRUPT_FILE')
        expected.add(path)
        counts['ready']+=1
    objects=root/'objects'
    if objects.is_symlink() or (objects.exists() and set(objects.iterdir())!=expected):
        raise ValueError('IMPORT_RESTORE_UNTRACKED_OBJECT')
    return counts


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',required=True);parser.add_argument('--manifests',required=True)
    args=parser.parse_args()
    try:print(json.dumps(verify_chain(args.root,json.loads(Path(args.manifests).read_text()))))
    except (ValueError,KeyError,TypeError,OSError):raise SystemExit('IMPORT_RESTORE_FAILED') from None
