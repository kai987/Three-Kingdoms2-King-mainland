"""Verify four independent worker replay pairs, plus the untimed browser digests."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / 'raw'
TURNS = (1, 181, 721, 736)
INPUTS = json.loads((HERE.parent/'observer-negative-lane-optimization/identity.json').read_text())['inputs']


def read(name):
    return json.loads((RAW / (name + '.json')).read_text())


def compare():
    totals = {}
    for t in TURNS:
        a, b = [read(f'{t}-{arm}') for arm in 'AB']
        assert a['input'] == b['input'] == INPUTS[str(t)]
        assert a['browser'] == b['browser'] and a['runtime'] == b['runtime']
        assert a['runtime']['wasm'] and b['runtime']['mimalloc'] == 1
        for phase in ('boot','loaded','end'):
            assert a[phase]['allocator'] == 'malloc' and b[phase]['allocator'] == 'mimalloc'
        assert a['replay'] == b['replay'], ('AI receipts',t)
        assert a['views'] == b['views'], ('full views',t)
        receipts = a['replay']['receipts']
        assert receipts['checkpoint'] == a['input']
        assert len(a['views']) == 5
        for i,(view,row) in enumerate(zip(a['views'],receipts['rows'],strict=True)):
            assert view['turn'] == t+i == row['turn']-1
            assert view['save'] == row['save'] and view['rng'] == row['rng']
        totals[t] = dict(pages=len(a['replay']['pages']),turns=len(a['views']),
                         actions=sum(r['order_entries'] for r in receipts['rows']),
                         offers=sum(p['offers'] for p in a['replay']['pages']))
    assert sum(row['actions'] for row in totals.values()) == 2100
    assert sum(row['pages'] for row in totals.values()) == 669
    return totals


if __name__ == '__main__':
    print(json.dumps(compare(), indent=2))
