"""Retain diagnostic prefixes, including stopped trials, outside the final panel."""
import csv
import gzip
import json
from pathlib import Path
import sys

from report import PLAN, CASES, family_pair


def collect(root, dst):
    rows = []
    for tag in ('pilot','first-observe','first-panel'):
        for path in sorted((root/tag).glob('*/*/*.json.gz')):
            doc = json.loads(gzip.decompress(path.read_bytes()))
            r = doc['rows'][-1]
            rows.append(dict(trial=tag,case=doc['case'],seed=doc['seed'],arm=doc['arm'],
                        steps=len(doc['rows'])-1,status=doc['status'] if doc['status']!='running' else 'interrupted',
                        internal=r['internal'],seek=r['seek'],secondary=r['secondary'],births=r['births'],
                        serving=r['serving'],waiting=r['waiting']))
    with (dst/'diagnostics.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    out=[]
    for case in CASES:
        for seed in PLAN['seeds']:
            a,b = [root/'first-panel'/str(seed)/arm/(case+'.json.gz') for arm in PLAN['longArms']]
            if a.exists() and b.exists():
                docs=[json.loads(gzip.decompress(p.read_bytes())) for p in (a,b)]
                if all(r['status']=='complete' for r in docs):
                    out.append(dict(case=case,seed=seed,**family_pair(*docs)))
    (dst/'diagnostic-pairs.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__ == '__main__':
    collect(Path(sys.argv[1]),Path(sys.argv[2]))
