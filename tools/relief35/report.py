"""Independently derive both arms from complete per-tick observations. No engine import."""
from collections import Counter
from pathlib import Path
from statistics import median
import json
import runpy
import sys

from replay import shortage
from extend import affected, cash

ROOT = Path('docs/verification/relief35')
PLAN = json.loads((ROOT/'plan.json').read_text())
prev = runpy.run_path('tools/trade34/report.py')
ref = prev['REF']
ARMS = ('base', 'budget')
assert len(prev['CASES']) == PLAN['cases']
assert PLAN['seeds'] == prev['PLAN']['seeds'] and PLAN['turns'] == prev['PLAN']['turns']


def counts(doc):
    rows = doc['rows']
    minor = {f for f, row in rows[0]['realms'].items() if 0 < row[0] <= 2}
    result = prev['measure'](doc)
    result['minor'] = len(minor)
    for i in range(1, 6):
        result[f'loss{i}'] = len(minor - rows[i*36]['realms'].keys())
    # A realm's last city and its number of paid officers are recorded separately.
    result['isolated40'] = sum(
        v[0] == 1 and v[5] >= 40 for r in rows[1:] for v in r['realms'].values())
    result['peak60'] = sum(r['peak'][0] >= 60 for r in rows[1:])
    return result


def summarize(values):
    pooled = sum(values, Counter())
    if not pooled:
        return {}
    result = prev['rates'](pooled)
    result.update({k: pooled[k] for k in ('persons', 'unpaid', 'goldGap', 'grainGap', 'winter', 'hungry',
                        'fullCityTicks', 'peak80Ticks', 'peak60', 'isolated40', 'largePayrollUnpaid',
                        'lastCityUnpaid', 'minor', 'loss1', 'loss2', 'loss3', 'loss4', 'loss5',
                        'borrowed', 'repaid', 'convoys', 'sent_gold', 'lost', 'exposed')})
    return result


def report(root, *, corrected, partial=False, emergency=False, island=False):
    totals = {a: [] for a in ARMS}
    pairs, retries, missing, stops, ratios, scenarios = [], [], [], [], [], []
    gates = Counter()
    extra_sales, rear = [], []
    for case in prev['CASES']:
        samples = {a: [] for a in ARMS}
        for seed in PLAN['seeds']:
            data = {}
            for arm in ARMS:
                rel = Path(arm)/str(seed)/'24'/(case+'.json.gz')
                doc, stop = ref['read'](root/'raw'/rel, case, seed, 24, PLAN['turns'])
                if not stop and arm == 'budget' and corrected:
                    before = shortage(doc)
                    rerun = root/'settled'/rel
                    if before:
                        doc, stop = ref['read'](rerun, case, seed, 24, PLAN['turns'])
                        if not stop:
                            retries.append(dict(case=case, seed=seed, before=before, after=shortage(doc)))
                    elif rerun.exists():
                        raise ValueError(f'Unexpected market replay {rel}')
                    if not stop and emergency and affected(doc):
                        folder = 'liquidation' if [case,seed] in cash['pilots'] else 'extended'
                        path = root/folder/rel
                        if (root/'retry'/folder/rel).exists():
                            path = root/'retry'/folder/rel
                        doc, stop = ref['read'](path, case, seed, 24, PLAN['turns'])
                        extra_sales.append([case,seed])
                    if island and not stop and shortage(doc):
                        district = 'rear-cash' if emergency else 'rear'
                        doc, stop = ref['read'](root/district/rel, case, seed, 24, PLAN['turns'])
                        rear.append([case,seed])
                if stop:
                    stops.append(dict(case=case, seed=seed, arm=arm, reason=stop))
                else:
                    data[arm] = doc
            if len(data) != 2:
                missing.append([case, seed])
                continue
            values = {}
            for arm, doc in data.items():
                values[arm] = counts(doc)
                assert values[arm]['fullCityTicks'] == 0 or max(r['peak'][0] for r in doc['rows']) <= doc['capacity']
                totals[arm].append(values[arm])
                samples[arm].append(values[arm])
            checks = ref['economic_pair'](data['base'], data['budget'])
            ratios.append(100 * (values['budget']['cpu']/values['base']['cpu'] - 1))
            if checks['fail']:
                gates.update(checks['fail'].split(','))
            pairs.append(dict(case=case, seed=seed, checks=checks, **{
                a: dict(summarize([values[a]]), peak=max(r['peak'][0] for r in data[a]['rows'])) for a in ARMS}))
        if samples['base']:
            scenarios.append(dict(case=case, samples=len(samples['base']), **{a:summarize(samples[a]) for a in ARMS}))
    if not partial and missing:
        raise ValueError(stops)
    overall = {a: summarize(totals[a]) for a in ARMS}
    extra, unmet = {}, []
    if pairs:
        left, right = (overall[a] for a in ARMS)
        extra = dict(medianCpuIncreasePct=round(median(ratios), 4),
                     meanPriceDeviationPct=round(abs(right['meanBuy']/left['meanBuy'] - 1)*100, 4),
                     annualLossBelowPct=right['annualLossPct'])
        unmet = [k for k, v in extra.items() if v >= prev['PLAN']['extra'][k]]
        unmet += [k for k in ('arrearsPct', 'grainGap', 'goldGap', 'lastCityUnpaid', 'peak80Ticks',
                              'loss1', 'loss5', 'isolated40') if right[k] >= left[k]]
        for row in scenarios:
            if row['case'] in PLAN['priority'][:2] and row['budget']['arrearsPct'] >= row['base']['arrearsPct']:
                unmet.append(row['case'])
    return dict(pairs=len(pairs), failedPairs=sum(bool(t['checks']['fail']) for t in pairs),
                failedGates=gates, extra=extra, unmet=unmet, metrics=overall, replayed=retries, emergency=extra_sales, rear=rear,
                admissible=not (missing or gates or unmet or not pairs), unpaired=missing, stops=stops,
                scenarios=scenarios, results=pairs)


VARIANTS = ('initial', 'settled', 'emergency', 'island', 'islandcash')


def selection(results, pilots):
    from pilots import accepted
    use_cash = accepted(pilots)
    chosen = 'emergency' if use_cash else 'settled'
    next_arm = 'islandcash' if use_cash else 'island'
    a = results[chosen]['metrics']['budget']
    b = results[next_arm]['metrics']['budget']
    base = results[chosen]['metrics']['base']
    fail = [k for k in ('unpaid', 'hungry', 'loss1', 'loss5') if b[k] > a[k]]
    if b['grainGap'] >= min(a['grainGap'], base['grainGap']):
        fail.append('grainGap')
    if b['goldGap'] >= base['goldGap']:
        fail.append('goldGap')
    return dict(before=chosen, proposed=next_arm, fail=fail, choice=chosen if fail else next_arm)


def variant(folder, name, partial=False):
    return report(folder, corrected=name != 'initial', emergency=name in ('emergency','islandcash'),
                  island=name in ('island','islandcash'), partial=partial)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    results = {}
    for name in VARIANTS:
        result = results[name] = variant(folder, name, partial='--preview' in sys.argv)
        if '--preview' not in sys.argv:
            (ROOT/(name+'.json')).write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
        print(name, result['pairs'], result['failedGates'], result['unmet'], result['extra'])
        for arm, values in result['metrics'].items():
            print(arm, *(values.get(k) for k in ('arrearsPct','unpaid','goldGap','grainGap','lastCityUnpaid',
                      'peak80Ticks','isolated40','winterPct','minor','loss1','loss5')))

    if '--preview' not in sys.argv:
        gate = json.loads((ROOT/'pilots.json').read_text())
        decision = selection(results, gate)
        (ROOT/'decision.json').write_text(json.dumps(decision, indent=2)+'\n')
        choice = decision['choice']
        (ROOT/'results.json').write_bytes((ROOT/(choice+'.json')).read_bytes())
        print('Selected', choice)
