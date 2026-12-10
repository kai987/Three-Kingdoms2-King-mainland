"""Recompute a free-native-computation allowance. No candidate timings are used."""
import json
from pathlib import Path
from statistics import median,mean
import sys

def budget(directory):
    def records(name):
        return json.loads((directory/name).read_bytes())['samples']
    rows=[]
    for pair in range(1,5):
        control,scope,boundary=[records(f'budget-{pair}-{mode}.json') for mode in ('control','scope','registered')]
        assert len(control)==len(scope)==len(boundary)==3
        for pos,(a,b,c) in enumerate(zip(control,scope,boundary),1):
            assert a['checksum']==b['save']==c['save'] and b['view']==c['view']
            assert b['probe']['calls']['seasonal_misses']==c['probe']['calls']['native_calls']==679
            stats=c['probe']['calls']
            assert stats['snapshots']==stats['released']==1
            original=b['probe']['elapsed_ms']['seasonal_miss_body']
            integration=sum(c['probe']['elapsed_ms'].values())
            rows.append(dict(pair=pair,restore=pos,control_ms=a['ms'],displaced_ms=original,
                             integration_ms=integration,free_budget_ms=original-integration))
    controls=[r['control_ms'] for r in rows]
    illustrative=[r['control_ms']-r['free_budget_ms'] for r in rows]
    costs={}
    for pos in (1,2,3):
        group=[r for r in rows if r['restore']==pos]
        costs[str(pos)]={k:median(x[k] for x in group) for k in ('displaced_ms','integration_ms','free_budget_ms')}
    return dict(rows=rows,by_position=costs,control_median=median(controls),
                gate_ms=median(controls)*.0125,budget_median=median(r['free_budget_ms'] for r in rows),
                budget_mean=mean(r['free_budget_ms'] for r in rows),
                illustrative_median_delta_ms=median(controls)-median(illustrative))

if __name__=='__main__':
    print(json.dumps(budget(Path(sys.argv[1])),indent=2))
