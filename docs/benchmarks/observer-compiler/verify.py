"""Compare real browser workers and their separate chronological decision traces."""
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
RAW = HERE/'raw'
TURNS = (1, 181, 721, 736)
INPUTS = json.loads((HERE.parent/'observer-negative-lane-optimization/identity.json').read_text())['inputs']


def read(name):
    return json.loads((RAW/(name+'.json')).read_text())


def compare():
    totals = {}
    for turn in TURNS:
        stock = read(f'{turn}-A')
        for arm in 'ABLP':
            data = read(f'{turn}-{arm}')
            assert data['browser'] == stock['browser'] and data['input'] == INPUTS[str(turn)]
            assert data['runtime']['python'].startswith('3.14.2 ') and data['runtime']['wasm']
            assert data['runtime']['emscripten'] == [5, 0, 3]
            assert all(data[key]['allocator']=='malloc' for key in ('boot','loaded','end'))
            for key in ('views','replay'):
                assert data[key] == stock[key], (turn, arm, key)
            replay = data['replay']
            assert len(data['views']) == 5 and replay['receipts']['checkpoint']==data['input']
            for i,(view,receipt) in enumerate(zip(data['views'],replay['receipts']['rows'],strict=True)):
                assert view['turn']==turn+i==receipt['turn']-1
                assert view['save']==receipt['save'] and view['rng']==receipt['rng']
        totals[turn] = dict(orders=sum(r['order_entries'] for r in replay['receipts']['rows']),
                            pages=len(replay['pages']),offers=sum(p['offers'] for p in replay['pages']))
    assert sum(row['orders'] for row in totals.values()) == 2100
    assert sum(row['pages'] for row in totals.values()) == 669
    assert sum(row['offers'] for row in totals.values()) == 6946
    return totals


if __name__ == '__main__':
    print(json.dumps(compare(),indent=2))
