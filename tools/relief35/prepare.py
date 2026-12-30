"""Resolve the exact published controls including Trade 34 replay priority."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

PLAN=json.loads(Path('docs/verification/relief35/plan.json').read_text())
SRC=Path('docs/verification/trade34')
ref=json.loads((SRC/'results.json').read_text())
hashes={k.split('/archive/')[1]:h for h,k in
        (line.split('  ',1) for line in (SRC/'archive.sha256').read_text().splitlines())}
reruns={(r['case'],r['seed']) for r in ref['replayed']}
assert len(ref['results'])==len(PLAN['seeds'])*PLAN['cases']
archive,out=map(Path,sys.argv[1:3])
for row in ref['results']:
    case,seed=row['case'],row['seed']
    name=f'{seed}/24/{case}.json.gz'
    source=('correction' if (case,seed) in reruns else 'raw')+'/budget/'+name
    path=archive/source
    assert sha256(path.read_bytes()).hexdigest()==hashes[source]
    d=json.load(gzip.open(path))
    assert (d['case'],d['seed'],d['status'],len(d['rows']))==(case,seed,'complete',PLAN['turns']+1)
    assert sum(t['bill'].get('unpaid',0) for t in d['rows'])==row['bills']['budget']['unpaid']
    dest=out/'base'/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(path,dest)
