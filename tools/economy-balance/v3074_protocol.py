"""Pinned inputs, receipts and cross-worktree execution accounting."""
from collections import Counter
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
from time import time_ns
import sys

from v3073_bindings import ROOT, git
from v3073_protocol import exclusive, file_identity, identity, read, read_rows, require

DOC = ROOT/'docs/personnel-competition-v3074'
P = read(DOC/'protocol.json')
BASE = Path(git('rev-parse','--path-format=absolute','--git-common-dir').decode().strip())/'tk2-evidence/v3074'
ARCHIVE = read(DOC/'inputs.json')['commit']
RAW = 'validation/v3073/history/raw/T/attempt-1'


def raw(path):
    data = git('show', f'{ARCHIVE}:{path}')
    require(identity(data) == read(DOC/'inputs.json')['files'][path], ('reference bytes',path))
    return data


def old(n, name):
    data = raw(f'{RAW}/{n}/{name}')
    if name.endswith('.gz'):
        data = gzip.decompress(data)
    return [json.loads(line) for line in data.splitlines()] if '.jsonl' in name else json.loads(data)


def bindings():
    for key in ('inputs','bindings'):
        require(file_identity(DOC/(key+'.json')) == P[key], key)
    for path, entry in read(DOC/'bindings.json').items():
        require(file_identity(ROOT/path)['sha256'] == entry['sha256'], path)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data=json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    with path.open('xb') as stream:
        stream.write(gzip.compress(data,mtime=0) if path.suffix=='.gz' else data+b'\n')


def get(path):
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes())


def log(group, event, label, **extra):
    directory=BASE
    if 'GITHUB_RUN_ID' in os.environ and os.environ.get('GITHUB_ACTIONS')=='true':
        require(group=='controlled','history forbidden in CI')
        directory=ROOT/'build/v3074-ci'/os.environ['GITHUB_JOB']/str(os.getpid())
    path=directory/(group+'.jsonl')
    with exclusive(path.with_suffix('.lock')):
        rows=read_rows(path)
        limits={'controlled':{'runner':12,'entered':16},'history':{'entered':2}}
        require(sum(row['event']==event for row in rows)<limits[group].get(event,10**7),('budget',group,event))
        record=dict(event=event,label=label,seq=len(rows)+1,pid=os.getpid(),at=time_ns(),**extra)
        with path.open('a') as f:
            f.write(json.dumps(record)+'\n'); f.flush(); os.fsync(f.fileno())
        if os.environ.get('GITHUB_ACTIONS')=='true':
            print('V3074 invocation '+json.dumps(dict(record,run=os.environ['GITHUB_RUN_ID'],
                    job=os.environ['GITHUB_JOB'],attempt=os.environ.get('GITHUB_RUN_ATTEMPT'))),
                  file=sys.stderr,flush=True)
        return directory,record['seq']
