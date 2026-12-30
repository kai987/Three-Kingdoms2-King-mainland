"""Recompute matched gates solely from archived monthly/tick samples and frozen plans."""
from collections import Counter
from pathlib import Path
from statistics import median
import json
import runpy
import sys


ROOT = Path('docs/verification/trade34')
PLAN = json.loads((ROOT/'plan.json').read_text())
PRIOR = json.loads(Path(PLAN['config']).read_text())
REF = runpy.run_path('tools/population-balance/report.py')
assert PRIOR['economic'] == REF['PLAN']['economic']
CASES = Path(PRIOR['scenarioList']).read_text().splitlines()
assert len(set(CASES)) == PLAN['cases'] == len(CASES)
assert len(set(PLAN['seeds'])) >= 2


def measure(doc):
    severe = Counter()
    for row in doc['rows']:
        if 'deficits' in row:
            deficits = row.pop('deficits')
            bill = row['bill']
            assert sum(d[1] for d in deficits.values()) == bill.get('unpaid',0)
            for col, key in ((2, 'gold'), (3, 'grain')):
                assert sum(d[col] for d in deficits.values()) == bill.get(key,0)-bill.get(key+'_paid',0)
            for key, d in deficits.items():
                if d[11] >= 30:
                    severe['largePayrollUnpaid'] += d[1]
                if row['realms'].get(d[0], [0])[0] == 1:
                    severe['lastCityUnpaid'] += d[1]
    ticks = doc['rows'][1:]
    bill = REF['charges'](ticks)
    winter = REF['winter'](ticks)
    result = Counter(cpu=sum(t.pop('cpu') for t in ticks), turns=len(ticks),
                     goldGap=bill['gold']-bill['gold_paid'], grainGap=bill['grain']-bill['grain_paid'],
                     persons=bill['persons'], unpaid=bill['unpaid'],
                     hungry=sum(w[4] for w in winter), winter=sum(w[0] for w in winter),
                     finalGrain=REF['world'](ticks[-1])[2])
    result.update(severe)
    result.update(fullCityTicks=sum(r['peak'][0] >= doc['capacity'] for r in ticks),
                  peak80Ticks=sum(r['peak'][0] >= 80 for r in ticks))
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
    # v4 adds three accounting counters, all zero on the opening frame.
    for field in ('district_gold','district_grain','district_grants'):
        assert opening['actions'].get(field, 0) == 0
        for row in doc['rows']:
            row['actions'].setdefault(field, 0)
        result[field] = ticks[-1]['actions'][field]
    for key in ('sent_gold', 'borrowed', 'repaid', 'convoys', 'in_kind_credit'):
        result[key] = ticks[-1]['actions'][key]
    opening.pop('cpu')
    opening.pop('age', None)
    opening.pop('prices', None)
    months = [t for t in ticks if t['date'][2]==1]
    assert len(months) == PLAN['turns']//3
    for row in months:
        price, cities, peak = row.pop('prices')
        assert 0 < price <= cities*peak
        result.update(price=price, quotes=cities)
        age = row.pop('age')
        assert 0 <= age['lost'] <= age['exposed'] and 0 <= age['60'] <= age['36'] <= age['0']
        result.update(lost=age['lost'], exposed=age['exposed'], bought=age['bought'], sold=age['sold'])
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


def report(folder, corrections=None):
    arms = ('base','budget')
    pooled = {arm:Counter() for arm in arms}
    paired, stops, missing, penalties, ratios = [], [], [], Counter(), []
    years = [Counter() for _ in range(PLAN['turns']//36)]
    replayed = []
    trigger = json.loads((ROOT/'correction.json').read_text())['trigger']
    for case in CASES:
        for seed in PLAN['seeds']:
            data = {}
            for arm in arms:
                name = Path(arm)/str(seed)/str(PLAN['stage'])/(case+'.json.gz')
                path = name
                doc, stop = REF['read'](folder/path,case,seed,PLAN['stage'],PLAN['turns'])
                if stop:
                    stops.append(dict(file=str(path),stop=stop))
                if corrections is not None and arm == 'budget' and not stop:
                    # Each month's new ledger is a subset of billed receipts,
                    # pruned (never enlarged) until the next settlement.
                    upper = max(r['bill'].get('unpaid',0) for r in doc['rows'])
                    rerun = corrections / name
                    if upper >= trigger:
                        first = doc
                        doc, stop = REF['read'](rerun,case,seed,PLAN['stage'],PLAN['turns'])
                        if stop:
                            stops.append(dict(file=str(rerun),stop=stop))
                        else:
                            replayed.append(dict(case=case,seed=seed,peak=upper,
                                                 sameSave=first['save']==doc['save']))
                    elif rerun.exists():
                        raise ValueError(f'Unexpected replay {rerun}')
                if not stop:
                    data[arm] = doc
            if len(data)!=2:
                missing.append([case,seed,sorted(set(arms)-data.keys())])
                continue
            for year, sums in enumerate(years, 1):
                age = data['budget']['rows'][year*36]['age']
                for k in ('0','36','60'):
                    sums[k] += age[k]
            values = {a:measure(data[a]) for a in arms}
            for arm in arms:
                pooled[arm].update(values[arm])
            gates = REF['economic_pair'](*(data[a] for a in arms))
            ratios.append(100*(values['budget']['cpu']/values['base']['cpu']-1))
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
    if corrections is not None and paired and not missing:
        previous = report(folder)
        for field in ('goldGap','hungry','unpaid'):
            if pooled['budget'][field] > previous['counts']['budget'][field]:
                fails.append('correction.' + field)
        for field in ('arrearsPct', 'winterPct'):
            if overall['budget'][field] > previous['metrics']['budget'][field]:
                fails.append('correction.' + field)
    if paired and overall['budget']['arrearsPct'] >= overall['base']['arrearsPct']:
        fails.append('pooledArrears')
    return dict(pairs=len(paired), failedPairs=sum(bool(row['checks']['fail']) for row in paired),
                failedGates=penalties,extra=extra,extraFail=fails,metrics=overall,counts=pooled,
                admissible=not (missing or penalties or fails or not paired),
                stops=stops,unpaired=missing,replayed=replayed,yearEnd=years,results=paired)


if __name__ == '__main__':
    result = report(Path(sys.argv[1]), Path(sys.argv[3]) if len(sys.argv)>3 else None)
    blob = json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if len(sys.argv)>2:
        Path(sys.argv[2]).write_text(blob)
    print(json.dumps({k:v for k,v in result.items() if k not in ('results','unpaired','stops','replayed')},ensure_ascii=False))
