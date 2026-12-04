"""Invoke from the directory containing the published raw JSONL evidence."""
import json
from pathlib import Path
from statistics import median, mean

def rows(name):
    return [json.loads(line) for line in Path(name+'.jsonl').read_text().splitlines()]

runs = [rows('clean-'+label) for label in ('base1','final1','final2','base2')]
assert all(len(run)==4 for run in runs)
native_base = rows('reference') + rows('summer-base')
native_candidate = rows('final-replay')
checks = {}
for a,b in zip(native_base,native_candidate,strict=True):
    assert a['checkpoint']==b['checkpoint'] and len(a['rows'])==len(b['rows'])==5
    for x,y in zip(a['rows'],b['rows']):
        for k in ('turn','order_count','orders','rng','save','view'):
            assert x[k]==y[k]
    checks[a['checkpoint']] = sum(x['order_count'] for x in a['rows'])
for base,final,repeat,again in zip(*runs,strict=True):
    for r in (final,repeat,again):
        for k in ('save_sha256','view_checksums','save_checksums','parity_turns'):
            assert r[k]==base[k]
    left = base['control_ms']+again['control_ms']
    right = final['control_ms']+repeat['control_ms']
    print(json.dumps(dict(turn=base['samples'][0]['turn'],events=checks[base['save_sha256']],
        base_median=median(left),new_median=median(right),base_mean=mean(left),new_mean=mean(right),
        median_reduction_percent=round(100*(1-median(right)/median(left)),1),
        base_max=max(left),new_max=max(right))))
