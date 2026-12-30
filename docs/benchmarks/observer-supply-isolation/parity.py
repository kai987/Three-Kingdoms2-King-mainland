"""Verify the 20 browser commands, every fresh supply group and recovery independently."""
from collections import Counter
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / 'observer-supply-batches'
RAW = HERE / 'raw'
ARMS = 'ARFB'
TURNS = (736, 721, 181, 1)
sys.path.append(str(HERE.parent/'observer-allocations'))
import compare
compare.RAW = RAW

if not __debug__:
    raise RuntimeError('Use an interpreter with assertions enabled')


def read(name, folder=RAW):
    return json.loads((folder / (name + '.json')).read_bytes())


def parity():
    counts = compare.compare()
    work = {}
    for t in TURNS:
        control = read(f'{t}-A', PRIOR/'raw')
        reference = read(f'work-{t}-A', PRIOR/'raw')['samples']
        work[t] = {}
        for arm in ARMS:
            answers = read(f'{t}-{arm}')
            for k in ('browser', 'runtime', 'views', 'input', 'replay'):
                assert answers[k] == control[k], (arm, t, k)
            assert all(answers[k]['allocator']=='malloc' for k in ('boot','loaded','end'))
            diag = read(f'work-{t}-{arm}')
            assert diag['mode']=='work' and diag['browser']==control['browser']=='156.0.8078.4'
            wide = Counter()
            for row, ref, view in zip(diag['samples'], reference, control['views'], strict=True):
                assert all(row[k]==view[k] for k in ('turn','save','rng'))
                a, b = ref['detail'], row['detail']
                assert a['groups']==b['groups'], (arm,row['turn'],'candidate order or value')
                for size in ('wide','small'):
                    for k in ('unique_trips','unique_capacity','unique_directed','logistics._eligible',
                              'Network._eligible','Pass._ordinary','transport_capacity.loading',
                              'logistics_rules.minimum_shipment','Network.shipment','Pass._search_routes',
                              'Planner.options','Planner._source_offer','regional_procurement._meal'):
                        assert a[size].get(k,0)==b[size].get(k,0), (arm,row['turn'],size,k)
                for k in ('Pass.trip','logistics._safe_options','transport_capacity.physical'):
                    assert a['small'].get(k,0)==b['small'].get(k,0)
                wide.update(b['wide'])
            work[t][arm] = {'first':diag['samples'][0]['detail']['wide'],'five':dict(wide)}
        for phase in ('first','five'):
            a,r,f,b = (work[t][k][phase] for k in ARMS)
            for key in ('Pass.trip','logistics._safe_options','transport_capacity.physical'):
                assert a.get(key,0)==f.get(key,0) and r.get(key,0)==b.get(key,0)
    rows = [x for x in read('736-A')['replay']['pages'] if x['turn']==736]
    assert len(rows)==70 and sum(p['offers'] for p in rows)==1910
    a,r,f,b = [work[736][k]['first'] for k in ARMS]
    for key in ('Pass.trip','logistics._safe_options','transport_capacity.physical'):
        assert 0 < r[key] < a[key]
    assert f.get('winter_forecast._project',0)<a['winter_forecast._project']
    for device in ('desktop','touch'):
        expected = read(f'recovery-{device}-A', PRIOR/'raw')
        for arm in ARMS:
            assert read(f'recovery-{device}-{arm}')==expected
        assert [r['failure'] for r in expected['results']]==[
            'control','missing_employee','stale_catalog','unknown_version']
        for r in expected['results']:
            assert r['commands']==1 and r['fullReads']==int(r['failure']!='control')
            assert r['checksum']==read('736-A')['views'][0]['save']
    return dict(counts=counts, july_first=dict(pages=len(rows),offers=1910), wide_work=work,
                recovery=['desktop','touch'])


if __name__=='__main__':
    print(json.dumps(parity(),indent=2))
