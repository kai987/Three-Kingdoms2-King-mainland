"""Check the Stage 4.5 archive under the same gates as Stage 4.4."""
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
PREV = HERE.parent / "observer-allocations"
sys.path.insert(0, str(PREV))
import compare
import analyze

# Reuse the prior strict comparisons and timing decision verbatim. Direct
# both readers to this experiment's raw observations.
compare.RAW = analyze.RAW = HERE / 'raw'
read = compare.read


def profiles():
    counts = compare.compare()
    for turn in compare.TURNS:
        baseline = read(f'{turn}-A')
        previous = json.loads((PREV / 'raw' / f'{turn}-B.json').read_bytes())
        assert all(baseline[k] == previous[k] for k in ('input', 'replay', 'views'))
    allocation = compare.allocations()
    streams = {}
    diag = {}
    for arm in 'AB':
        expected = read('736-'+arm)
        for key in ('references','phases'):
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
        refs = [r['detail'] for r in read('references-'+arm)['samples']]
        streams[arm] = [{k:v for k,v in r.items() if k!='replay_ms'} for r in refs]
        sites = read('sites-736-'+arm)['samples'][0]['detail']
        phases = read('phases-'+arm)['samples'][0]['detail']
        diag[arm] = dict(exclusive_ms=phases['exclusive_ms'],
                         owner_ms=owners['buckets'],
                         supply_exclusive_ms=offers['python']['exclusive_ms'],
                         july_lookups=streams[arm][0],
                         reference_medians_ms=[median(r['replay_ms']) for r in refs],
                         top_officer_sites=[r for r in sites['top'] if r[0]=='officers.py'])
    assert streams['A'] == streams['B']
    for k in ('calls','batches'):
        assert read('offers-A')['python'][k] == read('offers-B')['python'][k]
    return dict(counts=counts, profiles=diag, allocation_calls=allocation)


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
