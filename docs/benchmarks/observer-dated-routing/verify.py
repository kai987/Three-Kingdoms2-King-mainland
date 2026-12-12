"""Recompute from browser receipts and raw ABI records. No timing samples are discarded."""
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
LAST=HERE.parent/'observer-resident-planning'
sys.path.insert(0,str(HERE.parent/'observer-allocations'))
import compare
import analyze

compare.RAW=analyze.RAW=RAW
read=compare.read
if not __debug__:
    raise RuntimeError('Assertions must remain enabled')


def values(calls):
    out={k:sum(c[k] for c in calls) for k in ('in_bytes','out_bytes','pack_ms','unpack_ms',
                                               'request_ms','wasm_ms','js_in_ms','js_out_ms','bridge_ms')}
    out['calls']=len(calls)
    out['bytes']=out['in_bytes']+out['out_bytes']
    out['json_ms']=out['pack_ms']+out['unpack_ms']
    out['abi_ms']=out['js_in_ms']+out['js_out_ms']
    out['outside_wasm_ms']=out['request_ms']-out['wasm_ms']
    out['solved']=sum(c.get('solved',0) for c in calls)
    return out


def routing(c):
    return c.get('kind') in {'prepare','dense','integrated'}


def traffic(samples):
    calls = [c for s in samples for c in s['calls']]
    routes = [r for r in calls if routing(r)]
    batches = [item for s in samples for item in s['batches']]
    groups = sorted({r['kind'] for r in calls if 'kind' in r})
    kinds = {k:values([r for r in calls if r.get('kind')==k]) for k in groups}
    # Control collects legs before entering the native quote method. Winter
    # water preparation in B is nested. Count neither of those calls twice.
    full = sum(b['inclusive_ms'] for b in batches) + sum(
        r['request_ms'] for r in routes if r['kind']=='prepare' and not r['nested'])
    counts = {k:sum(c.get(k,0) for c in routes)
              for k in ('fresh','compact','full','blocked','directions')}
    counts['prepared_directions'] = counts['directions'] + 2*counts['fresh']
    return dict(bridge=values(calls), routing=values(routes), by_kind=kinds,
                by_op={op:values([c for c in calls if c['op']==op]) for op in sorted({c['op'] for c in calls})},
                roads=counts, requested_pairs=sum(b['pairs'] for b in batches),
                opening_graphs=sum(b['opening'] for b in batches),
                quote_count=sum(b['new_quotes'] for b in batches),
                query_count=len(batches), quote_construction_ms=sum(b['quote_ms'] for b in batches),
                inclusive_quote_ms=full, route_assembly_ms=full-values(routes)['request_ms'],
                all_supply_paths_ms=sum(sum(s['paths_ms']) for s in samples),
                auxiliary_wasm_bytes=max(c['linear_bytes'] for c in calls))


def parity():
    checks = compare.compare()
    profiles = {}
    for t in compare.TURNS:
        observed = {}
        original = json.loads((LAST/'raw'/f'{t}-A.json').read_text())
        reference = json.loads((LAST/'raw'/f'transfer-{t}-A.json').read_text())
        for arm in 'AB':
            answers = read(f'{t}-{arm}')
            assert all(answers[k]==original[k] for k in ('browser','runtime','views','input','replay')), (arm,t)
            diag = read(f'transfer-{t}-{arm}')
            assert diag['browser']==answers['browser'] and diag['input']==answers['input']
            samples = observed[arm] = diag['samples']
            for sample,view,ref in zip(samples,answers['views'],reference['samples'],strict=True):
                assert all(sample[key]==view[key] for key in ('turn','save','rng','view'))
                assert sample['quote_sha256']==ref['quote_sha256']
                assert all(x>=0 for x in sample['paths_ms'])
                for row in sample['calls']:
                    assert row['in_bytes']>0 and row['out_bytes']>0
                    if row['op']=='restore_route_legs':
                        assert row['kind'] in ('prepare','validation')
                        if row['kind']=='prepare':
                            assert row['directions']==2*row['roads']
                            assert row['nested']==(arm=='B')
                    elif row['op']=='supply_forest':
                        assert 0 < row['solved'] <= row['nodes'] <= 512
                        if row['kind']=='integrated':
                            assert arm=='B' and row['fresh'] <= row['roads'] <= 4096
                            assert 2*row['fresh']==row['compact']+row['full']+row['blocked']
                        else:
                            assert row['kind']=='dense'
                    else:
                        assert 'kind' not in row
                integrated = sum(c.get('kind')=='integrated' for c in sample['calls'])
                assert integrated == (sum(q['opening'] for q in sample['batches']) if arm=='B' else 0)
        for a,b in zip(observed['A'],observed['B'],strict=True):
            def signature(s):
                return ([(q['origins'],q['pairs'],q['new_quotes'],q['opening']) for q in s['batches']],
                        [(c['op'],c['in_bytes'],c['out_bytes']) for c in s['calls'] if not routing(c)],
                        [(c['nodes'],c['solved']) for c in s['calls'] if c['op']=='supply_forest'],
                        len(s['paths_ms']))
            assert signature(a)==signature(b), (t,a['turn'])
        profiles[t]={k:dict(first=traffic(v[:1]),five=traffic(v)) for k,v in observed.items()}
    july = profiles[736]
    assert july['A']['first']['roads']['directions']==792
    assert july['B']['first']['roads']['directions']==0
    assert july['B']['first']['roads']['compact']>0
    assert profiles[721]['B']['first']['roads']['directions']>0
    assert profiles[181]['B']['first']['roads']['directions']>0
    assert all(profiles[1][k]['first']['routing']['calls']==0 for k in 'AB')
    first = read('736-B')['replay']
    pages = [p for p in first['pages'] if p['turn']==736]
    assert len(pages)==70 and sum(p['offers'] for p in pages)==1910
    assert first['receipts']['rows'][0]['order_entries']==107
    return dict(counts=checks,transfer=profiles)


def recoveries():
    expected=read('736-A')['views']
    for device in ('desktop','touch'):
        a,b=(read(f'recovery-{device}-{arm}') for arm in 'AB')
        assert a==b and a['device']==device and a['browser']==read('736-A')['browser']
        assert a['restart_checksum']==expected[1]['save']
        assert [s['failure'] for s in a['results']]==['control','missing_employee','stale_catalog','unknown_version']
        for r in a['results']:
            assert r['checksum']==expected[0]['save'] and r['commands']==1 and r['fullReads']==int(r['failure']!='control')
    return True


def timings():
    screens={}
    for t in compare.TURNS:
        path=RAW/str(t)
        reference=read(f'{t}-A')
        trials={}
        for name in (['screen','confirm'] if t==736 else ['screen']):
            item=analyze.evaluate(path,name)
            assert item==json.loads((path/(name+'.json')).read_text())
            for f in path.glob(name+'-*-*.json'):
                session=json.loads(f.read_text())
                assert session['input']==reference['input'] and session['browser']==reference['browser']
                assert all(s['turn']==t and s['checksum']==reference['views'][0]['save'] for s in session['samples'])
            trials[name]=item
            if not item['passed']:
                assert not list(path.glob('confirm*.json')) or name=='confirm'
                break
        screens[t]=trials
    windows=analyze.windows()
    rows=list(map(json.loads,(RAW/'windows.jsonl').read_text().splitlines()))
    for i,t in enumerate(compare.TURNS):
        def times(label):
            return {(r['block'],s['turn']):s['ms'] for r in rows[4*i:4*i+4] if r['build']==label for s in r['rows']}
        x,y=times('control'),times('candidate')
        assert len(x)==10 and x.keys()==y.keys()
        diffs=[x[k]-y[k] for k in x]
        windows[t].update(median_paired_saving_ms=median(diffs),faster=sum(n>0 for n in diffs))
    def safe(w):
        old=w['control']['pooled']['median']
        return w['candidate']['pooled']['median']<=old+max(25,0.03*old)
    other=all(safe(trials['screen']) for t,trials in screens.items() if t!=736)
    passed=all(w['passed'] for w in windows.values()) and screens[736].get('confirm',{}).get('passed',False)
    return dict(windows=windows,restores=screens,other_stable=other,latency_passed=passed and other)


if __name__=='__main__':
    result=parity()
    if sys.argv[1:]!=['--parity']:
        result.update(timings(), recovery=recoveries())
    print(json.dumps(result,indent=2))
