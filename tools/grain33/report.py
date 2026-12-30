"""Recompute matched gates solely from archived monthly/tick samples and frozen plans."""
from collections import Counter
from pathlib import Path
from statistics import median
import json
import runpy
import sys


ROOT = Path('docs/verification/grain33')
PLAN = json.loads((ROOT/'plan.json').read_text())
PRIOR = json.loads(Path(PLAN['config']).read_text())
REF = runpy.run_path('tools/population-balance/report.py')
assert PRIOR['economic'] == REF['PLAN']['economic']
CASES = Path(PRIOR['scenarioList']).read_text().splitlines()
assert len(set(CASES)) == PLAN['cases'] == len(CASES)
assert len(set(PLAN['seeds'])) >= 2


def measure(doc, treatment):
    ticks = doc['rows'][1:]
    bill = REF['charges'](ticks)
    winter = REF['winter'](ticks)
    result = Counter(cpu=sum(t.pop('cpu') for t in ticks), turns=len(ticks),
                     goldGap=bill['gold']-bill['gold_paid'], grainGap=bill['grain']-bill['grain_paid'],
                     persons=bill['persons'], unpaid=bill['unpaid'],
                     hungry=sum(w[4] for w in winter), winter=sum(w[0] for w in winter),
                     finalGrain=REF['world'](ticks[-1])[2])
    # Separate shortages in the actual resource units. The saved payroll
    # receipt aggregates the whole map, so a mixed month is not assignable.
    for row in ticks:
        entry = row['bill']
        if not entry.get('unpaid'):
            continue
        money = entry['gold_paid'] < entry['gold']
        grain = entry['grain_paid'] < entry['grain']
        assert money or grain
        key = 'mixed' if money and grain else 'cashOnly' if money else 'grainOnly'
        result[key+'Months'] += 1
        result[key+'Unpaid'] += entry['unpaid']
    assert sum(result[k+'Unpaid'] for k in ('mixed','cashOnly','grainOnly')) == result['unpaid']
    opening = doc['rows'][0]
    opening.pop('cpu')
    opening.pop('age', None)
    opening.pop('prices', None)
    months = [t for t in ticks if t['date'][2]==1]
    assert len(months) == PLAN['turns']//3
    for row in months:
        price, cities, peak = row.pop('prices')
        assert 0 < price <= cities*peak
        result.update(price=price, quotes=cities)
        if treatment:
            age = row.pop('age')
            assert 0 <= age['lost'] <= age['exposed'] and 0 <= age['60'] <= age['36'] <= age['0']
            result.update(lost=age['lost'], exposed=age['exposed'], bought=age['bought'], sold=age['sold'])
    if treatment:
        result.update(endingStock=age['0'], endingOld=age['36'], endingFive=age['60'])
    return result


def rates(s):
    if not s:
        return {}
    pct = REF['percent']
    r = dict(winterPct=pct(s['hungry'],s['winter']), arrearsPct=pct(s['unpaid'],s['persons']),
             meanBuy=s['price']/s['quotes'], cpuMs=s['cpu']/s['turns']/1e6)
    if s['exposed']:
        r.update(annualLossPct=pct(12*s['lost'],s['exposed']),
                 end36Pct=pct(s['endingOld'],s['endingStock']), end60Pct=pct(s['endingFive'],s['endingStock']))
    return {k:round(v,5) for k,v in r.items()}


def report(folder):
    arms = ('base','rotation')
    pooled = {arm:Counter() for arm in arms}
    paired, stops, missing, penalties, ratios = [], [], [], Counter(), []
    years = [Counter() for _ in range(PLAN['turns']//36)]
    repeated = []
    for case in CASES:
        for seed in PLAN['seeds']:
            data = {}
            for arm in arms:
                name = Path(arm)/str(seed)/str(PLAN['stage'])/(case+'.json.gz')
                path = name
                doc, stop = REF['read'](folder/path,case,seed,PLAN['stage'],PLAN['turns'])
                if stop:
                    stops.append(dict(file=str(path),stop=stop))
                # A recorded full replay supersedes the pilot even when
                # outcome is worse. Never mix checkpoints across versions.
                if (folder/'retry'/name).exists():
                    first = doc
                    path = Path('retry')/name
                    doc, stop = REF['read'](folder/path,case,seed,PLAN['stage'],PLAN['turns'])
                    if stop:
                        stops.append(dict(file=str(path),stop=stop))
                    elif first:
                        for sample in (first,doc):
                            assert len(sample['rows']) == PLAN['turns']+1
                        repeated.append(dict(case=case,seed=seed,sameSave=first['save']==doc['save'],
                                             sameEconomy=all({k:v for k,v in a.items() if k!='cpu'} ==
                                                             {k:v for k,v in b.items() if k!='cpu'}
                                                             for a,b in zip(first['rows'],doc['rows']))))
                if not stop:
                    data[arm] = doc
            if len(data)!=2:
                missing.append([case,seed,sorted(set(arms)-data.keys())])
                continue
            for year, sums in enumerate(years, 1):
                age = data['rotation']['rows'][year*36]['age']
                for k in ('0','36','60'):
                    sums[k] += age[k]
            values = {a:measure(data[a],a=='rotation') for a in arms}
            for arm in arms:
                pooled[arm].update(values[arm])
            gates = REF['economic_pair'](*(data[a] for a in arms))
            ratios.append(100*(values['rotation']['cpu']/values['base']['cpu']-1))
            if gates['fail']:
                penalties.update(gates['fail'].split(','))
            paired.append(dict(case=case,seed=seed,metrics={a:rates(v) for a,v in values.items()},
                               bills={a:{k:v[k] for k in ('persons','unpaid','goldGap','grainGap',
                                      'cashOnlyUnpaid','grainOnlyUnpaid','mixedUnpaid')}
                                      for a,v in values.items()}, checks=gates))
    overall = {a:rates(v) for a,v in pooled.items()}
    extra = {}
    if paired:
        a,b = (overall[x] for x in arms)
        extra.update(medianCpuIncreasePct=round(median(ratios),4),
                     meanPriceDeviationPct=round(abs(b['meanBuy']/a['meanBuy']-1)*100,4),
                     annualLossBelowPct=b['annualLossPct'])
    fails = [key for key,x in extra.items() if x>=PLAN['extra'][key]]
    return dict(pairs=len(paired), failedPairs=sum(bool(row['checks']['fail']) for row in paired),
                failedGates=penalties,extra=extra,extraFail=fails,metrics=overall,counts=pooled,
                admissible=not (missing or penalties or fails or not paired),
                stops=stops,unpaired=missing,repeated=repeated,yearEnd=years,results=paired)


if __name__ == '__main__':
    result = report(Path(sys.argv[1]))
    blob = json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if len(sys.argv)>2:
        Path(sys.argv[2]).write_text(blob)
    print(json.dumps({k:v for k,v in result.items() if k not in ('results','unpaired','stops','repeated')},ensure_ascii=False))
