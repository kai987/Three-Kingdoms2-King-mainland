"""Rebuild the delivery checks from the retained compressed records."""
from pathlib import Path
import gzip
import json
import sys

import report

root = Path(sys.argv[1])
out = report.report(root)
assert len(out['results']) == report.PLAN['cases'] * len(report.PLAN['seeds'])
assert not out['unpaired']
assert all(row['turns'] == report.PLAN['turns'] * out['pairs'] for row in out['counts'].values())

# An abbreviated or interrupted pass can never replace the missing tail.
# Compare all earlier completed steps, ignoring only machine time.
replays = []
for path in sorted((root/'retry').rglob('*.json.gz')):
    name = path.relative_to(root/'retry')
    first, second = (json.loads(gzip.decompress(f.read_bytes())) for f in (root/name, path))
    assert second['status']=='complete'
    assert len(second['rows']) == report.PLAN['turns']+1
    assert all(second[k]==first[k] for k in ('seed','case','arm','fields','capacity'))
    for doc in first,second:
        for row in doc['rows']:
            assert row.pop('cpu') > 0
    changes=[n for n,(a,b) in enumerate(zip(first['rows'],second['rows'])) if a!=b]
    replays.append(dict(path=str(name),status=first['status'],turns=len(first['rows'])-1,
                        firstDifference=min(changes,default=None),
                        saveMatch=first.get('save')==second['save'] if 'save' in first else None))

def extremes(field):
    return [{k:r[k] for k in ('case','seed','metrics','bills')} for r in sorted(out['results'],
             key=lambda r:r['metrics']['rotation'][field]-r['metrics']['base'][field],reverse=True)[:3]]


def changes(field):
    diff = [r['metrics']['rotation'][field]-r['metrics']['base'][field] for r in out['results']]
    return dict(increased=sum(v>0 for v in diff),decreased=sum(v<0 for v in diff),equal=diff.count(0))


print(json.dumps(dict(replays=replays,annual=out['yearEnd'],
                 directions={k:changes(k) for k in ('winterPct','arrearsPct','cpuMs')},
                 largestArrearsIncreases=extremes('arrearsPct'),largestWinterIncreases=extremes('winterPct')),
                 indent=2,ensure_ascii=False))
