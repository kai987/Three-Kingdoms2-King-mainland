"""Replay the same observer with independent seeds and cumulative pilot switches."""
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

ROOT = Path('docs/verification/winter-supply')
PLAN = json.loads((ROOT/'plan.json').read_text())
spec = importlib.util.spec_from_file_location('observer', 'tools/population-balance/run.py')
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


def execute(dst, case, seed, stage, level):
    from remake import winter_supply as policy, ai_garrison, grain_flow, grain_security, payroll
    engine.PLAN['override'].update(PLAN['new'])
    assert engine.PLAN['turns'] == PLAN['turns']
    totals = Counter()
    sample, pay, defend = engine.sample, payroll.pay_city, policy.defend
    balance, dispatch, clearing = grain_flow.balance, ai_garrison._dispatch, grain_security.clearing
    gaps = Counter()
    hungry = Counter()

    def shipments(game, state):
        balance(game, state)
        totals['months'] += 1
        rows = [a['flow'] for a in state.extension['taxation']['cities'].values()]
        sent = sum(r['sent'] for r in rows)
        totals['shipped'] += sent
        if state.month in (3, 4, 5, 6):
            totals['spring'] += sent

    def move(*args, **kwargs):
        ok = dispatch(*args, **kwargs)
        if ok and kwargs.get('relief'):
            totals['relocations'] += len(args[1].extension['travel']['marches'][-1]['officers'])
        return ok

    def load(state, city, amount, daily, divisor):
        result = defend(state, city, amount, daily, divisor)
        assert 0 <= result <= amount <= city.grain
        totals['defences'] += 1
        totals['retained'] += amount - result
        return result

    def clear(game, state, accounts, *args):
        before = sum(a['flow']['borrowed'] for a in accounts.values())
        clearing(game, state, accounts, *args)
        totals['payCredit'] += sum(a['flow']['borrowed'] for a in accounts.values()) - before

    def wages(state, city, previous, shortfalls):
        result = pay(state, city, previous, shortfalls)
        for r in result.values():
            if r['grain'] > r['grain_paid']:
                gaps[city.id] += r['grain'] - r['grain_paid']
        return result

    def record(game, billed):
        result = sample(game,billed)
        state = game.state
        assert policy.enabled(state) and policy.LEVEL == level
        if state.month in (12,1,2):
            for key, c in state.cities.items():
                if c.owner != 'neutral' and state.extension['food']['cities'][key]['meal'].get('missing'):
                    hungry[key] += 1
        result['winter'] = dict(totals, grainGap=dict(gaps), hungry=dict(hungry),
            credit=sum(a['flow']['due'] for a in state.extension['taxation']['cities'].values()))
        return result

    with ExitStack() as stack:
        for obj,name,value in [(engine,'sample',record),(policy,'LEVEL',level),(policy,'defend',load),
                (payroll,'pay_city',wages),(ai_garrison,'_dispatch',move),(grain_flow,'balance',shipments),
                (grain_security,'clearing',clear)]:
            stack.enter_context(patch.object(obj,name,value))
        return engine.run(dst,case,seed,stage)


def complete(folder, case, seed, stage):
    path = Path(folder)/str(seed)/str(stage)/(case+'.json.gz')
    if not path.is_file():
        return False
    with gzip.open(path) as stream:
        doc = json.load(stream)
    assert (doc['case'],doc['seed'],doc['arm']) == (case,seed,stage)
    return (doc['status']=='complete' and len(doc['rows'])==PLAN['turns']+1
            and len(bytes.fromhex(doc['save']))==32)


if __name__=='__main__':
    dst, mode, *args = sys.argv[1:]
    if mode=='one':
        seed, stage, level = map(int,args[1:])
        if complete(dst,args[0],seed,stage):
            sys.exit(0)
        sys.exit(execute(dst,args[0],seed,stage,level))
    assert mode in ('pilot','full')
    pilots = [(case,seed) for case,seed in PLAN['pilot']]
    keys = [(case,seed) for case in engine.CASES for seed in PLAN['seeds']]
    if mode=='pilot':
        jobs = [(case,seed,23,level) for level in PLAN['pilotArms'] for case,seed in pilots]
    else:
        jobs = [(case,seed,stage,PLAN['finalLevel']) for case,seed in pilots+[k for k in keys if k not in pilots]
                for stage in PLAN['stages']]

    def launch(job):
        case,seed,stage,level=job
        folder = Path(dst)/str(level)
        if complete(folder,case,seed,stage):
            return 0
        return subprocess.call([sys.executable,__file__,str(folder),'one',*map(str,job)])
    with ThreadPoolExecutor(max_workers=int(args[0])) as pool:
        sys.exit(int(any(list(pool.map(launch,jobs)))))
