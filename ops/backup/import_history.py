"""Append-only encrypted Borg checkpoints, separate from rotating application backups."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
from uuid import UUID

PREFIX = 'kn-import-erasure-staging-v1-'
NAME = re.compile(PREFIX+r'([0-9]{12})-(pending|sealed)')


def require(condition):
    if not condition:
        raise ValueError("unverified erasure history")


def latest(manifest):
    names=sorted(item['name'] for item in manifest['archives'])
    for index,name in enumerate(names):
        match=NAME.fullmatch(name)
        require(match and int(match[1])==index and match[2]==('pending' if index%2 else 'sealed'))
    return names[-1] if names else 'NONE'


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(',',':')).encode()


def validate(records):
    require(isinstance(records,dict))
    digest=hashlib.sha256(b'KN-IMPORT-STAGING-1')
    for key,event in sorted(records.items()):
        require(str(UUID(key))==key)
        require(set(event)=={'version','reference','status','erased_at'} and event['version']==1)
        require(event['reference']==key and event['status'] in ('INACTIVE','COMPLETED','CANCELLED'))
        require(datetime.fromisoformat(event['erased_at']).tzinfo is not None)
        digest.update((key+'.proof:').encode()+hashlib.sha256(encode(event)).digest())
    return digest.hexdigest()


def local(root):
    require(root.is_dir() and root.resolve()==root and not root.stat().st_mode&0o077)
    result={}
    for path in sorted(root.iterdir()):
        require(path.is_file() and not path.is_symlink() and path.suffix=='.proof')
        data=path.read_bytes()
        event=json.loads(data)
        require(encode(event)==data)
        result[path.stem]=event
    validate(result)
    return result


def advance(old,new):
    require(all(key in new and new[key]==event for key,event in old.items()))
    return validate(new)


def selection(items):
    require(isinstance(items,list) and items and sorted(set(items))==items)
    require(all(isinstance(key,str) and str(UUID(key))==key for key in items))
    return hashlib.sha256(encode(items)).hexdigest()


def run(command,*args):
    if command=='latest':
        print(latest(json.load(sys.stdin)))
        return
    if command=='pack':
        records=local(Path(args[0]))
        if len(args)>1:
            prior=json.loads(Path(args[1]).read_bytes())
            advance(prior,records)
        sys.stdout.buffer.write(encode(records))
        return
    if command=='resume':
        body=json.loads(Path(args[0]).read_bytes())
        prior,expected=body['prior'],body['expected']
        validate(prior)
        selection(expected)
        folder=Path(args[1])
        require(not set(prior).intersection(expected))
        for key,event in prior.items():
            require((folder/(key+'.proof')).read_bytes()==encode(event))
        for key in expected:
            # Pending before COMMIT is insufficient evidence after host loss.
            require(any((folder/(key+extension)).is_file() for extension in ('.proof','.intent')))
        Path(args[2]).write_bytes(encode(prior))
        return
    if command=='settled':
        body=json.loads(Path(args[0]).read_bytes())
        records=json.loads(Path(args[1]).read_bytes())
        advance(body['prior'],records)
        require(sorted(set(records)-set(body['prior']))==body['expected'])
        return
    records=json.loads(Path(args[0]).read_bytes())
    digest=validate(records)
    if command=='prepare':
        check=json.loads(Path(args[1]).read_bytes())
        items=check['references']
        require(check['expired']==len(items) and check['history_digest']==digest)
        require(not set(items).intersection(records))
        value=selection(items)
        Path(args[2]).write_bytes(encode(dict(prior=records,expected=items)))
        print(value)
        return
    if command=='unpack':
        target=Path(args[1])
        target.mkdir(mode=0o700)
        for name,item in records.items():
            with (target/(name+'.proof')).open('xb') as out:
                out.write(encode(item))
        require(validate(local(target))==digest)
    elif command=='compare':
        require(records==local(Path(args[1])))
    elif command=='restore-check':
        ids=json.load(sys.stdin)
        require(isinstance(ids,list) and all(isinstance(v,str) and str(UUID(v))==v for v in ids))
        active=set(ids)
        require(not active.intersection(records))
    elif command!='digest':
        raise ValueError('unknown history operation')
    print(digest)


if __name__=='__main__':
    try:
        run(*sys.argv[1:])
    except (ValueError,TypeError,KeyError,IndexError,OSError):
        raise SystemExit("IMPORT_HISTORY_UNVERIFIED") from None
