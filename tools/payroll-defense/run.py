"""Independent five-year battles. Retain partial records and failures on disk."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import gzip
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

ROOT = Path('docs/verification/payroll-defense')
PLAN = json.loads((ROOT/'plan.json').read_text())
spec = importlib.util.spec_from_file_location('observer', 'tools/population-balance/run.py')
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


def execute(dst, case, seed, stage, level):
    from remake import realm_support as policy
    engine.PLAN['override'].update(PLAN['new'])
    assert engine.PLAN['turns']==PLAN['turns']
    totals = Counter()
    pay, retreat, guard = policy.emergency_pay, policy.retreat, policy.guard
    sample = engine.sample

    def settle(state, groups, accounts, due):
        totals['settlements'] += 1
        before = sum(c.gold for c in state.cities.values())
        bills = [r['settlement'] for r in accounts.values()]
        previous = sum(r['covered'] for r in bills)
        pay(state,groups,accounts,due)
        paid = before - sum(c.gold for c in state.cities.values())
        assert paid == sum(r['covered'] for r in bills)-previous
        assert sum(r['covered']-r['paid'] for r in bills)==0 and paid>=0
        totals['emergencyGold'] += paid

    def refuges(*args):
        assigned = set()
        for key, town in retreat(*args):
            if town:
                totals['evacuated'] += 1
                assigned.add(town.id)
            yield key,town
        totals['splits'] += int(len(assigned)>1)

    def reserve(*args):
        need = guard(*args)
        totals['guardChecks'] += int(need>0)
        return need

    def record(game, billed):
        result = sample(game,billed)
        assert policy.enabled(game.state) and policy.LEVEL==level
        assert totals['settlements'] == len_months[0] + int(bool(billed))
        len_months[0]=totals['settlements']
        result['support'] = dict(totals)
        return result

    len_months = [0]
    with ExitStack() as stack:
        for obj,name,value in [(engine,'sample',record),(policy,'LEVEL',level),
                (policy,'emergency_pay',settle),(policy,'retreat',refuges),(policy,'guard',reserve)]:
            stack.enter_context(patch.object(obj,name,value))
        return engine.run(dst,case,seed,stage)


if __name__=='__main__':
    dst, mode, *args = sys.argv[1:]
    if mode=='one':
        sys.exit(execute(dst,args[0],*map(int,args[1:])))
    assert mode in ('pilot','full')
    pilots = [(case,seed) for case,seed in PLAN['pilot']]
    keys = [(case,seed) for case in engine.CASES for seed in PLAN['seeds']]
    if mode=='pilot':
        jobs = [(case,seed,23,level) for level in (1,2) for case,seed in pilots]
    else:
        jobs = [(case,seed,stage,3) for case,seed in pilots+[k for k in keys if k not in pilots]
                for stage in PLAN['stages']]

    def launch(job):
        case,seed,stage,level=job
        folder = Path(dst)/str(level)
        path = folder/str(seed)/str(stage)/(case+'.json.gz')
        if path.exists() and json.load(gzip.open(path))['status']=='complete':
            return 0
        return subprocess.call([sys.executable,__file__,str(folder),'one',*map(str,job)])
    with ThreadPoolExecutor(max_workers=int(args[0])) as pool:
        sys.exit(int(any(list(pool.map(launch,jobs)))))
