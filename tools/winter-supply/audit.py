"""Read both archives (no game imports). Rebuild all paired comparisons and exclusions."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys

sys.path.insert(0, 'tools/population-balance')
import report as base

ROOT = Path('docs/verification/winter-supply')
PLAN = json.loads((ROOT/'plan.json').read_text())
ZERO = dict.fromkeys(('months','shipped','spring','relocations','payCredit','defences','retained'),0)
PAIRS = {
    'old22-new23': ('old22','new23'),
    'old23-new23': ('old23','new23'),
    'old22-new22': ('old22','new22'),
    'old24-new24': ('old24','new24'),
    'new22-new23': ('new22','new23'),
    'new23-new24': ('new23','new24'),
}
PILOTS = {
    'earlyGrain': ('old23','early'),
    'relocate': ('early','move'),
    'siege': ('move','siege'),
    'operatingReserve': ('siege','new23'),
}


def verify(doc, level, key, events):
    if not level:
        for r in doc['rows']:
            del r['support']
        return ZERO | {'credit':None}
    last = ZERO.copy()
    for i,row in enumerate(doc['rows']):
        raw = row.pop('winter')
        hungry, gaps = raw.pop('hungry'),raw.pop('grainGap')
        debt = raw.pop('credit')
        values = ZERO | raw
        assert debt >= 0 and set(values)==set(last)
        assert all(type(n) is int and n>=last[k] for k,n in values.items())
        assert values['months']==last['months']+int(bool(row['bill']))
        assert values['shipped']%100==0 and values['spring']<=values['shipped']
        if level < 2:
            assert not values['relocations']
        if level < 3:
            assert not any(values[k] for k in ('payCredit','defences','retained'))
        last = values
    assert last['months']==60
    totals = base.charges(doc['rows'])
    assert totals['grain'] - totals['grain_paid'] == sum(gaps.values())
    assert sum(r[4] for r in base.winter(doc['rows'][1:])) == sum(hungry.values())
    for town in sorted(gaps.keys() | hungry.keys()):
        events.append(dict(key,city=town,hungryCities=hungry.get(town,0),grainGap=gaps.get(town,0)))
    return last | {'credit': debt}


def probes(dest, data):
    rows = []
    for case, seed in PLAN['pilot']:
        items = json.load(gzip.open(ROOT/'probe'/f'{case}-{seed}.json.gz'))
        ref = next(r for r in data if (r['case'],r['seed'],r['arm'])==(case,seed,'old23'))
        bills = Counter()
        for turn, town, kind, gap, grain, gold, stock, supply, debt, roster in items:
            rows.append(dict(case=case,seed=seed,turn=turn,city=town,kind=kind,gap=gap,
                             grain=grain,gold=gold,market=stock,supply=supply,due=debt,roster=roster))
            bills[kind] += 1 if kind=='missing' else gap
        assert bills['grain']==ref['grainGap'] and bills['gold']==ref['goldGap']
        assert bills['missing']==ref['hungryCities']
    base.write_csv(dest/'prior-cities.csv',rows)


def recovered(raw, dest):
    results = []
    for path in sorted((ROOT/'stops').glob('*/*/*.json.gz')):
        stop = json.load(gzip.open(path))
        case, seed, stage = (stop[k] for k in ('case','seed','arm'))
        relative = path.relative_to(ROOT/'stops')
        assert relative == Path(str(seed))/str(stage)/(case+'.json.gz')
        assert stop['status']=='error' and stop['reason'] and 0 < len(stop['rows']) <= PLAN['turns']
        result, error = base.read(raw/str(PLAN['finalLevel'])/relative, case, seed, stage, PLAN['turns'])
        if error:
            continue
        common = 0
        for a, b in zip(stop['rows'],result['rows']):
            if a != b:
                break
            common += 1
        results.append(dict(case=case,seed=seed,stage=stage,completed=len(stop['rows'])-1,
                            reason=stop['reason'],equalThrough=common-1,replayed=len(result['rows'])-1))
    base.write_csv(dest/'recovered.csv',results)
    return results


def shortfalls(dest, data):
    rows = []
    for case, seed in PLAN['postHoc']:
        for version in ('old','new'):
            with gzip.open(ROOT/'shortfalls'/f'{version}-{case}-{seed}.json.gz') as stream:
                items = json.load(stream)
            arm = version+'23'
            ref = next(r for r in data if (r['case'],r['seed'],r['arm'])==(case,seed,arm))
            for gap in ('goldGap','grainGap'):
                assert sum(r[gap] for r in items)==ref[gap]
            assert len(set((r['turn'],r['city']) for r in items))==len(items)
            for r in items:
                assert r['goldGap']>=0 and r['grainGap']>=0 and r['payees']>0
                rows.append(dict(case=case,seed=seed,arm=arm,**r))
    base.write_csv(dest/'shortfalls.csv',rows)


def summarize(rows):
    return dict(pairs=len(rows), passed=sum(not r['fail'] for r in rows),
                failed={key:sum(key in r['fail'].split(',') for r in rows) for key in PLAN['economic']},
                worst={key:max((r[key] for r in rows),default=None) for key in PLAN['economic']})


def measure(doc, support):
    result = base.stats(doc)
    for field in ('gold','grain'):
        result[field+'Gap']=result[field]-result[field+'_paid']
    result.update(support)
    result['unpaidPct'] = base.payroll_rate(doc['rows'])
    result['lossPct'] = base.percent(result['lost'],result['small'])
    result['winterPct'] = base.hunger(doc['rows'][1:])
    return result


def audit(raw, dest):
    assert PLAN['economic']==base.PLAN['economic']
    assert PLAN['seeds']==base.PLAN['seeds'] and PLAN['scenarios']==base.PLAN['scenarios']
    assert PLAN['turns']==base.PLAN['turns']==180 and PLAN['stages']==[22,23,24]
    summary = dict(stops=[],unpaired=[])
    arms, comparisons = defaultdict(list), defaultdict(list)
    data, pilot, events = [],[],[]
    for case in base.CASES:
        for seed in PLAN['seeds']:
            focus = [case,seed] in PLAN['pilot']
            names = {f'{prefix}{n}':(n,level) for prefix,level in [('old',0),('new',PLAN['finalLevel'])] for n in PLAN['stages']}
            if focus:
                names.update(early=(23,1),move=(23,2),siege=(23,3))
            docs = {}
            for arm,(stage,level) in names.items():
                src = raw/str(level) if level else Path(PLAN['reuse'])
                path = src/str(seed)/str(stage)/(case+'.json.gz')
                doc,error = base.read(path,case,seed,stage,PLAN['turns'])
                key = dict(case=case,seed=seed,arm=arm)
                if error:
                    summary['stops'].append(dict(key,reason=error))
                    continue
                support = verify(doc,level,key,events)
                row = key | measure(doc,support)
                docs[arm] = doc
                arms[arm].append(row)
                data.append(row)
                if focus and arm in ('old23','early','move','siege','new23'):
                    pilot.append(row)
            for label,(a,b) in (PAIRS | (PILOTS if focus else {})).items():
                key = dict(case=case,seed=seed,pair=label)
                if a not in docs or b not in docs:
                    summary['unpaired'].append(key)
                    continue
                comparisons[label].append(key | base.economic_pair(docs[a],docs[b]))
    dest.mkdir(parents=True, exist_ok=True)
    summary['recovered']=recovered(raw,dest)
    summary['totals']={k:base.totals(rows) for k,rows in arms.items()}
    summary['perSeed']={s:{k:base.totals(found) for k,rows in arms.items()
                           if (found:=[r for r in rows if r['seed']==s])} for s in PLAN['seeds']}
    summary['checks']={k:summarize(rows) for k,rows in comparisons.items()}
    summary['technical']=not (summary['stops'] or summary['unpaired'])
    required=len(PLAN['seeds'])*len(base.CASES)
    summary['admitted']=summary['technical'] and all(summary['checks'][k]['passed']==required
                    for k in ('old22-new23','new22-new23','new23-new24'))
    summary['newRuns']=sum(len(rows) for k,rows in arms.items() if k.startswith('new'))
    summary['diagnosticRuns']=sum(len(arms[k]) for k in ('early','move','siege'))
    if summary['technical']:
        assert summary['newRuns']==180 and summary['diagnosticRuns']==18
        assert len(pilot)==30
        probes(dest, data)
        shortfalls(dest, data)
        before, after = (summary['totals'][arm] for arm in ('old23','new23'))
        summary['improved'] = {f:after[f] < before[f] for f in ('winterPct','grainGap','goldGap','unpaidPct')}
        summary['admitted'] &= all(summary['improved'][k] for k in ('winterPct','grainGap'))
    base.write_csv(dest/'cities.csv',events)
    base.write_csv(dest/'cases.csv',data)
    base.write_csv(dest/'pilot.csv',pilot)
    base.write_csv(dest/'pairs.csv',[r for rows in comparisons.values() for r in rows])
    (dest/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print('campaigns',summary['newRuns'],'diagnostics',summary['diagnosticRuns'],
          'stops',len(summary['stops']),'unpaired',len(summary['unpaired']),
          'admitted',summary['admitted'])
    for k,v in summary['checks'].items():
        print(k,v['passed'],v['pairs'],v['failed'])
    return summary['technical']


if __name__=='__main__':
    sys.exit(0 if audit(*map(Path,sys.argv[1:])) else 1)
