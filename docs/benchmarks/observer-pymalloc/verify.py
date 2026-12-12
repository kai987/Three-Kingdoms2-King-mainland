"""Require the exact same simulation, receipts and displayed state in three real workers."""
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
TURNS=(1,181,721,736)
INPUTS=json.loads((HERE.parent/'observer-negative-lane-optimization/identity.json').read_text())['inputs']


def read(name):
    return json.loads((RAW/(name+'.json')).read_text())


def compare():
    totals={}
    for turn in TURNS:
        first=read(f'{turn}-A')
        for arm in 'ABC':
            row=read(f'{turn}-{arm}')
            assert row['browser']==first['browser'] and row['input']==INPUTS[str(turn)]
            assert row['runtime']['wasm'] and row['runtime']['python'].startswith('3.14.2 ')
            assert row['runtime']['emscripten']==[5,0,3]
            for phase in ('boot','loaded','end'):
                assert row[phase]['allocator']==('pymalloc' if arm=='C' else 'malloc')
            assert row['views']==first['views'] and row['replay']==first['replay'],(arm,turn)
            replay=row['replay']
            assert len(row['views'])==5 and replay['receipts']['checkpoint']==row['input']
            for i,(v,r) in enumerate(zip(row['views'],replay['receipts']['rows'],strict=True)):
                assert v['turn']==turn+i==r['turn']-1
                assert (v['rng'],v['save'])==(r['rng'],r['save'])
        totals[turn]=dict(orders=sum(e['order_entries'] for e in replay['receipts']['rows']),
                          pages=len(replay['pages']),offers=sum(p['offers'] for p in replay['pages']))
    assert sum(v['orders'] for v in totals.values())==2100
    assert sum(v['pages'] for v in totals.values())==669
    return totals


if __name__=='__main__':
    print(json.dumps(compare(),indent=2))
