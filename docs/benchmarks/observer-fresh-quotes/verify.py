"""Validate Stage 4.8 against the frozen inputs, traces and latency gates."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parent/'observer-supply-reuse'
sys.path.insert(0, str(HERE.parent/'observer-allocations'))
import compare
import analyze

# Only redirect the data source for the archived, shared comparison code.
compare.RAW = analyze.RAW = HERE / 'raw'
read = compare.read


def profiles():
    counts = compare.compare()
    for turn in compare.TURNS:
        current = read(f'{turn}-A')
        prior = json.loads((PREV/'raw'/f'{turn}-B.json').read_bytes())
        assert all(current[k] == prior[k] for k in ('input','replay','views'))
    diagnostics = {}
    for arm in 'AB':
        expected = read('736-'+arm)
        for key in ('phases',):
            trace = read(key+'-'+arm)
            assert trace['browser'] == expected['browser'] and trace['mode'] == key
            for row, view in zip(trace['samples'], expected['views'], strict=True):
                assert all(row[k] == view[k] for k in ('save','turn','rng'))
        first = expected['views'][0]
        for key in ('owners','functions','offers'):
            observed = read(key+'-'+arm)
            assert observed['checksum'] == first['save'] and observed['measured']['turn'] == first['turn']
        owners = read('owners-'+arm)
        offers = read('offers-'+arm)
        assert owners['canonical_view'] == offers['canonical_view'] == first['view']
        jul = [p for p in expected['replay']['pages'] if p['turn']==736]
        assert len(jul) == 70 and sum(p['offers'] for p in jul) == 1910
        diagnostics[arm] = dict(exclusive_ms=read('phases-'+arm)['samples'][0]['detail']['exclusive_ms'],
                                owner_ms=owners['buckets'],
                                supply_exclusive_ms=offers['python']['exclusive_ms'],
                                work=[r['detail'] for r in read('work-736-'+arm)['samples']])
    original, candidate = (read('offers-'+arm)['python'] for arm in 'AB')
    assert original['batches'] == candidate['batches']
    for key in set(original['calls']) | set(candidate['calls']):
        if key not in ('physical input construction','route shape lookup'):
            assert original['calls'].get(key) == candidate['calls'].get(key), key
    # These underlying work counts change. Logical quotes and actual projections stay fixed.
    implementation = {'winter_travel._parts_for_leg', 'unscoped_requests', 'logistics_rules.cargo_loss',
                      'winter_forecast._legs','winter_travel._planning_forecasts', 'physical_requests',
                      'winter_agriculture.planning_multiplier','winter_agriculture.multiplier',
                      'logistics_rules._apply_weights'}
    def logical(data):
        return {k:v for k,v in data['counts'].items() if k not in implementation
                and k not in ('Demand.__eq__','page_counter_updates')}
    for turn in compare.TURNS:
        traces = {}
        for arm in 'AB':
            data = read(f'work-{turn}-{arm}')
            ref = read(f'{turn}-{arm}')
            assert data['mode'] == 'work' and data['browser'] == ref['browser']
            for row, view in zip(data['samples'], ref['views'], strict=True):
                assert all(row[k] == view[k] for k in ('save','turn','rng'))
            traces[arm] = [row['detail'] for row in data['samples']]
        for a,b in zip(traces['A'],traces['B'],strict=True):
            assert logical(a) == logical(b), (turn, logical(a), logical(b))
            assert a['distinct'] == b['distinct']
    # Recheck isolated components including a fresh diagnostic control.
    isolated = {}
    for feature in ('control','routes','cargo','economy','receipts'):
        trace = read('only-'+feature)
        expected = read('736-A')
        assert trace['browser'] == expected['browser'] and trace['mode'] == 'work'
        for row, view, reference in zip(trace['samples'], expected['views'], diagnostics['A']['work'], strict=True):
            assert all(row[k] == view[k] for k in ('save','turn','rng'))
            assert logical(row['detail']) == logical(reference)
        isolated[feature] = trace['samples'][0]['detail']['counts']
    return dict(counts=counts, profiles=diagnostics, isolation=isolated, allocation_calls=compare.allocations())


def timing_passed():
    return (analyze.gates().get('confirm',{}).get('passed',False)
            and all(r['passed'] for r in analyze.windows().values()))


if __name__ == '__main__':
    if sys.argv[1:] == ['--turns']:
        print(100 if timing_passed() else 20)
    elif sys.argv[1:] == ['--profile']:
        print(json.dumps(profiles(), indent=2))
    else:
        data = analyze.summary()
        data['profiles'] = profiles()['profiles']
        print(json.dumps(data, indent=2))
