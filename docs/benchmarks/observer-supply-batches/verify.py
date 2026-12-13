"""Recompute from browser receipts and worker profiles. No timing samples are discarded."""
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
LAST=HERE.parent/'observer-decision-cycle'
sys.path.insert(0,str(HERE.parent/'observer-allocations'))
import compare
import analyze

compare.RAW=analyze.RAW=RAW
read=compare.read
if not __debug__:
    raise RuntimeError('Assertions must remain enabled')


def summed(group, key):
    totals = {}
    for item in group:
        for name,value in item['detail'][key].items():
            totals[name] = totals.get(name,0) + value
    return totals


def profile(work, phases):
    return dict(wide=summed(work,'wide'), small=summed(work,'small'),
                exclusive_ms=summed(phases,'exclusive_ms'),
                phase_calls=summed(phases,'calls'))


def group_summary(records, size):
    rows = [g for sample in records for g in sample['detail']['groups']
            if (g[0]>2)==(size=='wide')]
    return dict(batches=len(rows), pairs=sum(n*m for n,m,_,_ in rows),
                fresh=sum(sum(c.values()) for _,_,c,_ in rows),
                channels={k:sum(c.get(k,0) for _,_,c,_ in rows)
                          for k in sorted({k for _,_,c,_ in rows for k in c})})


def batches(arm):
    reference=read('736-'+arm)
    records=read('work-736-'+arm)['samples']
    groups=records[0]['detail']['groups']
    totals={'all':[], 'small':[], 'wide':[]}
    for i in (1,2,3):
        diag=read(f'batches-{i}-{arm}')
        assert diag['browser']==reference['browser'] and diag['mode']=='batches'
        rec,=diag['samples']
        assert all(rec[k]==reference['views'][0][k] for k in ('turn','save','rng'))
        rows=rec['detail']
        for (n,m,qty,elapsed),(w,h,channels,_) in zip(rows,groups,strict=True):
            assert (n,m,qty)==(w,h,sum(channels.values())) and elapsed>=0
        for name in totals:
            totals[name].append(sum(dt for n,_,_,dt in rows if name=='all' or (n>2)==(name=='wide')))
    return {k:dict(observations=v, median_ms=median(v)) for k,v in totals.items()}


def parity():
    checks=compare.compare()
    profiles={}
    populations={}
    for t in compare.TURNS:
        original=json.loads((LAST/'raw'/f'{t}-B.json').read_bytes())
        observations={}
        for arm in 'AB':
            answers=read(f'{t}-{arm}')
            assert all(answers[k]==original[k] for k in ('browser','runtime','views','input','replay')), (arm,t)
            traces=[]
            for kind in ('work','phases'):
                diag=read(f'{kind}-{t}-{arm}')
                assert diag['browser']==answers['browser'] and diag['mode']==kind
                traces.append(diag['samples'])
                for sample,view in zip(diag['samples'],answers['views'],strict=True):
                    assert all(sample[k]==view[k] for k in ('turn','save','rng')), (kind,arm,t)
            work,phases=traces
            first=profile(work[:1],phases[:1])
            if t==736:
                owners=read(f'owners-{arm}')
                assert owners['checksum']==answers['views'][0]['save'] and owners['measured']['turn']==t
                assert owners['canonical_view']==answers['views'][0]['view']
                first['buckets']=owners['buckets']
            observations[arm]=dict(first=first,five=profile(work,phases))
        profiles[t]=observations
        populations[t]={scope:{size:group_summary(rec,size) for size in ('small','wide')}
                        for scope,rec in [('first',work[:1]),('five',work)]}
        for left,right in zip(*(read(f'work-{t}-{arm}')['samples'] for arm in 'AB'),strict=True):
            a,b=[item['detail'] for item in (left,right)]
            assert a['groups']==b['groups'],(t,left['turn'],'ordered fresh offers')
            for size in ('wide','small'):
                for k in ('unique_trips','unique_capacity','unique_directed','logistics._eligible',
                          'Network._eligible','Pass._ordinary','transport_capacity.loading',
                          'logistics_rules.minimum_shipment','Network.shipment','Pass._search_routes',
                          'Planner.options','Planner._source_offer','regional_procurement._meal'):
                    assert a[size].get(k,0)==b[size].get(k,0), (left['turn'],size,k)
            for k in ('Pass.trip','logistics._safe_options','transport_capacity.physical'):
                assert a['small'].get(k,0)==b['small'].get(k,0)
    july=profiles[736]
    sizes=populations[736]['first']
    assert sizes['wide']['batches']==25 and sizes['small']['batches']==58
    assert sizes['wide']['fresh']==431 and sizes['small']['fresh']==9
    for key,unique in [('Pass.trip','unique_trips'),('logistics._safe_options','unique_directed'),
                       ('transport_capacity.physical','unique_capacity')]:
        a,b=(july[arm]['first']['wide'] for arm in 'AB')
        assert 0<b[key]==b[unique]<a[key],key
    for key in ('winter_forecast._project','logistics_rules.leg_parts','winter_travel._planning_forecasts'):
        a,b=(sum(july[arm]['first'][size][key] for size in ('wide','small')) for arm in 'AB')
        assert b<a,key
    first=read('736-B')['replay']
    pages=[p for p in first['pages'] if p['turn']==736]
    assert len(pages)==70 and sum(p['offers'] for p in pages)==1910
    assert first['receipts']['rows'][0]['order_entries']==107
    return dict(counts=checks,profiles=profiles,groups=populations,batches={arm:batches(arm) for arm in 'AB'})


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


def qualify(item):
    a,b=(item[key]['pooled'] for key in ('control','candidate'))
    return item['passed'] and b['median']<=1350 and b['p95']<a['p95']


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
            if t==736:
                item['legacy_passed']=item['passed']
                item['passed']=qualify(item)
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
    if sys.argv[1:2]==['--qualify']:
        sys.exit(0 if qualify(json.loads(Path(sys.argv[2]).read_bytes())) else 1)
    result=parity()
    if sys.argv[1:]!=['--parity']:
        result.update(timings(), recovery=recoveries())
    print(json.dumps(result,indent=2))
