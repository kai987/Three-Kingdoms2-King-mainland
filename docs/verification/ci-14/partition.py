"""Replay deterministic and greedy schedules on prior receipts. No CI input changes."""
from pathlib import Path
from statistics import median
import json,sys
sys.path.insert(0,'tools/ci')
import run_campaign_tests as r
root=Path(__file__).resolve().parent
ids=['52083135956','52085255147','52092209648','52107404482']
def loads(n,b):
    reports=[json.loads((root/n/f'{b}-{k}.json').read_text()) for k in range(1,7)]
    assert all(x['passed'] and x['backend']==b and len(x['workers'])==2 for x in reports)
    return {r.ROOT/p:ms for x in reports for p,ms in x['module_ms'].items()}
def evaluate(estimate,cost,schedule):
    loads=[]
    for group in r.partition_files(sorted(cost),durations=estimate):
        if schedule=='balanced':
            times=[sum(cost[p] for p in worker) for worker in r.partition_modules(group,2,durations=estimate)]
        else:
            times=[0,0]
            for p in sorted(group,key=lambda p:(-estimate[p],p)):
                times[times.index(min(times))]+=cost[p]
        loads.append(round(max(times)/1000,1))
    return loads
def simulate():
    samples={b:[loads(n,b) for n in ids] for b in r.BACKENDS}
    for b,rows in samples.items():
        orig=r.load_durations(b)
        for n,row in enumerate(rows):
            est={p:round(median(c[p] for k,c in enumerate(rows) if k!=n)) for p in row}
            print(b,ids[n],*[round(sum(evaluate(e,row,s))) for e,s in [(orig,'balanced'),(est,'balanced'),(orig,'dynamic'),(est,'dynamic')]])
if __name__=='__main__':simulate()
