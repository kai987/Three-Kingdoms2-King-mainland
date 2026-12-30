"""Check independently rerun trajectories against the archived first pass."""
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

root = Path('docs/verification/winter-supply')
plan = json.loads((root/'plan.json').read_text())
focus = [tuple(x) for x in plan['pilot']]
order = [(case,s) for case in Path(plan['scenarios']).read_text().splitlines() for s in plan['seeds']]
jobs = [(4,s,n,c) for c,s in focus+[p for p in order if p not in focus] for n in plan['stages']][:96]
jobs += [(k,s,23,c) for k in plan['pilotArms'] for c,s in focus]


def digest(path):
    data = json.loads(gzip.decompress(path.read_bytes()))
    return data, sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def check(folder, out):
    rows = []
    for level,seed,stage,case in jobs:
        rel = Path(str(seed))/str(stage)/(case+'.json.gz')
        stop = root/'stops'/rel
        original = stop if level==4 and stop.exists() else root/'raw'/str(level)/rel
        before, pre = digest(original)
        final, post = digest(folder/str(level)/rel)
        assert final['status']=='complete' and len(final['rows'])==plan['turns']+1
        assert (final['case'],final['seed'],final['arm']) == (case,seed,stage)
        if before['status']=='error':
            assert before['rows']==final['rows'][:len(before['rows'])]
        else:
            assert pre==post
        rows.append([level,seed,stage,case,before['status'],pre,post])
    assert len(rows)==len(set(jobs))==114
    assert sum(r[5]==r[6] for r in rows)==111
    with out.open('w',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['level','seed','stage','case','firstStatus','firstSHA256','replaySHA256'])
        writer.writerows(rows)


if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))
