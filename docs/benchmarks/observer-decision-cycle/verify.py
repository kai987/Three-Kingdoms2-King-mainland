"""Recompute from browser receipts and worker profiles. No timing samples are discarded."""
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
RAW=HERE/'raw'
LAST=HERE.parent/'observer-dated-routing'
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
    return dict(counts=summed(work,'counts'), exclusive_ms=summed(phases,'exclusive_ms'),
                phase_calls=summed(phases,'calls'))


def parity():
    checks=compare.compare()
    profiles={}
    for t in compare.TURNS:
        original=json.loads((LAST/'raw'/f'{t}-A.json').read_bytes())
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
            first['distinct']=work[0]['detail']['distinct']
            if t==736:
                owners=read(f'owners-{arm}')
                assert owners['checksum']==answers['views'][0]['save'] and owners['measured']['turn']==t
                first['buckets']=owners['buckets']
            observations[arm]=dict(first=first,five=profile(work,phases))
        profiles[t]=observations
        for left,right in zip(*(read(f'work-{t}-{arm}')['samples'] for arm in 'AB'),strict=True):
            a,b=[item['detail'] for item in (left,right)]
            assert a['distinct']==b['distinct']
            for key in ('StrategicAI.provisioned','staging_supply.assess','army_ration_budget.plan',
                        'Pass.build','Pass.trip','Pass.next_plan','faction_economy.plan',
                        'faction_economy._monthly_schedule','military_budget.budgets','command_books.can_spend'):
                assert a['counts'].get(key,0)==b['counts'].get(key,0), (t,left['turn'],key)
    july=profiles[736]
    for key in ('army_ration_budget.segment','winter_travel._parts_for_leg','Demand.key',
                'Demand.__eq__','winter_agriculture.planning_multiplier'):
        for scope in ('first','five'):
            assert 0 < july['B'][scope]['counts'][key] < july['A'][scope]['counts'][key], key
    first = read('736-B')['replay']
    pages = [p for p in first['pages'] if p['turn']==736]
    assert len(pages)==70 and sum(p['offers'] for p in pages)==1910
    assert first['receipts']['rows'][0]['order_entries']==107
    return dict(counts=checks,profiles=profiles)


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
