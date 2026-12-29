"""Paired native observer timing. No simulation stubs, no skipped views or saves."""
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter_ns, process_time_ns

ROOT = Path('docs/verification/winter-supply')
PLAN = json.loads((ROOT/'plan.json').read_text())
P = PLAN['speed']
BASE = json.loads(Path('docs/verification/population-balance/plan.json').read_text())


def measure(mode):
    from remake.session import CampaignSession
    opts = (json.loads(Path(BASE['rules']).read_text())
            | json.loads(Path(BASE['options']).read_text())['options']
            | BASE['override'] | dict(seed=P['seed'], operational_rules=P['stage'], realm_support=True))
    if mode == 'enabled':
        opts['winter_supply'] = True
    session = CampaignSession([Path('game/data/campaigns')/(P['case']+'.json')], record_journal=False)
    session.command('new', opts, 0)
    save = session.export_save(compact=True)
    session.load_save(save, session.revision)
    assert save == session.export_save(compact=True)
    series = []
    for i in range(P['warmup'] + P['turns']):
        turn = session.game.state.turn
        wall, cpu = perf_counter_ns(), process_time_ns()
        view = session.command('observe_turn', {}, session.revision)
        after = process_time_ns()
        snapshot = session.export_save(compact=True)
        blob = json.dumps(snapshot, sort_keys=True, separators=(',',':')).encode()
        response = json.dumps(view, separators=(',',':')).encode()
        used, elapsed = process_time_ns()-cpu, perf_counter_ns()-wall
        assert session.game.state.turn == turn+1 and view and snapshot
        series.append(dict(turn=turn+1, cpuNs=used, commandNs=after-cpu, wallNs=elapsed,
                           view=sha256(response).hexdigest(), save=sha256(blob).hexdigest()))
    return series


def compare(data):
    keys = ['base','optimized','enabled']
    n = P['warmup']
    summary = {}
    for k in keys:
        runs = data[k]
        assert len(runs) == P['repeat'] and all(len(r)==P['turns']+n for r in runs)
        for r in runs:
            for a,b in zip(r,data['enabled' if k=='enabled' else 'base'][0]):
                assert all(a[f]==b[f] for f in ('turn','save','view')), (k,a,b)
        summary[k] = {f[:-2]+'Ms': median(sum(t[f] for t in r[n:])/1e6/P['turns'] for r in runs)
                      for f in ('cpuNs','wallNs','commandNs')}
    summary['cpuReductionPct'] = 100*(1-summary['optimized']['cpuMs']/summary['base']['cpuMs'])
    return summary


if __name__=='__main__':
    if sys.argv[1]=='one':
        print(json.dumps(measure(sys.argv[2])))
    elif sys.argv[1]=='verify':
        data = json.loads(Path(sys.argv[2]).read_text())
        assert compare(data['data']) == data['summary']
        print(data['summary'])
    else:
        before, dest = sys.argv[1:]
        data = {k:[] for k in ['base','optimized','enabled']}
        for i in range(P['repeat']):
            for k in (list(data) if i%2==0 else list(reversed(data))):
                path = before if k=='base' else 'source'
                env = dict(os.environ,PYTHONPATH=path+os.pathsep+os.environ['PYTHONPATH'])
                row = json.loads(subprocess.check_output([sys.executable,__file__,'one',k],env=env))
                data[k].append(row)
                print(i,k,sum(r['cpuNs'] for r in row[P['warmup']:])/1e9,flush=True)
                Path(dest).write_text(json.dumps(dict(data=data),indent=2)+'\n')
        result = compare(data)
        Path(dest).write_text(json.dumps(dict(data=data,summary=result),indent=2)+'\n')
        print(result)
