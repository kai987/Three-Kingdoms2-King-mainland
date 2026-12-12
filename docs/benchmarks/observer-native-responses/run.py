"""Serial native HTTP public-command comparison, one process and tab per session."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
from statistics import median

HERE = Path(__file__).resolve().parent
RAW = HERE / 'raw'
IDENTITIES = json.loads((HERE.parent/'observer-negative-lane-optimization/identity.json').read_text())['inputs']
evaluate = runpy.run_path(str(HERE.parent/'observer-prepared-cargo-evaluation/recompute.py'))['evaluate']


def read(name):
    return json.loads((RAW/(name+'.json')).read_text())


def run(arm, turn, mode, name):
    file = RAW/(name+'.json')
    if file.exists():
        raise FileExistsError(file)
    save = base/'735.json' if turn == 736 else base/'inputs'/f'{turn-1:03}.json'
    print(name, flush=True)
    subprocess.run(['node', HERE/'local.mjs', sys.executable, control if arm=='A' else '.',
                    save,mode,file],check=True)
    assert read(name)['input']==IDENTITIES[str(turn)]


def check_orders():
    orders = read('orders-A')
    assert orders==read('orders-B')
    assert sum(len(v['pages']) for v in orders.values())==669
    assert sum(r['order_entries'] for v in orders.values() for r in v['receipts']['rows'])==2100
    return orders


def check_rows(a,b):
    assert a['browser']==b['browser'] and a['input']==b['input']
    for x,y in zip(a['samples'],b['samples'],strict=True):
        for field in ('turn','view','checksum','rng'):
            assert x[field]==y[field], (field,x['turn'])


def gate(stage):
    schedule='ABBABAAB' if stage=='screen' else 'BAABABBAABBABAAB'
    reference=None
    for i,arm in enumerate(schedule,1):
        name=f"{stage}-{i}-"+('control' if arm=='A' else 'candidate')
        run(arm,736,'gate',name)
        if reference is None:
            reference=read(name)
        check_rows(reference,read(name))
    result=evaluate(RAW,stage)
    (RAW/(stage+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(stage,result['passed'],result['median_saved_percent'],flush=True)
    return result['passed']


def window_summary(turn):
    samples={'A':[],'B':[]}
    expected=read('orders-A')[str(turn)]['receipts']['rows']
    for block in (1,2):
        pair=[read(f'window-{turn}-{block}-{arm}') for arm in 'AB']
        check_rows(*pair)
        for arm,data in zip('AB',pair):
            for r,x in zip(data['samples'],expected,strict=True):
                assert r['checksum']==x['save'] and r['rng']==x['rng'] and r['turn']+1==x['turn']
                samples[arm].append(r['ms'])
    a,b=(median(samples[arm]) for arm in 'AB')
    return dict(control=a,candidate=b,saving_percent=100*(1-b/a),passed=b<=a+max(25,.03*a))


if __name__=='__main__':
    control,base=map(Path,sys.argv[1:3])
    check_orders()
    for arm in 'AB':
        run(arm,736,'details','details-'+arm)
    check_rows(read('details-A'),read('details-B'))
    for i,turn in enumerate((1,181,721,736)):
        for block in (1,2):
            for arm in ('BA' if (block+i)%2 else 'AB'):
                run(arm,turn,'window',f'window-{turn}-{block}-{arm}')
        print(window_summary(turn),flush=True)
    if gate('screen') and gate('confirm') and all(window_summary(t)['passed'] for t in (1,181,721,736)):
        for arm in 'AB':
            run(arm,736,'memory','memory-'+arm)
