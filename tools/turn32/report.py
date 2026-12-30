"""Independent recomputation of technical stops, controls and paired economic gates."""
from collections import Counter
from copy import deepcopy
import json
import runpy
import sys
from pathlib import Path

ROOT = Path('docs/verification/turn32')
plan = json.loads((ROOT/'plan.json').read_text())
prior = json.loads(Path(plan['config']).read_text())
ref = runpy.run_path('tools/population-balance/report.py')
for k in ('economic','family'):
    assert ref['PLAN'][k] == prior[k]
arms = ('before','optimized','pilot','grants','tight','medium-run')


def measure(doc):
    bill = ref['charges'](doc['rows'][1:])
    rows = ref['winter'](doc['rows'][1:])
    return Counter(persons=bill['persons'], unpaid=bill['unpaid'], goldGap=bill['gold']-bill['gold_paid'],
                   grainGap=bill['grain']-bill['grain_paid'], hungry=sum(w[4] for w in rows),
                   winter=sum(w[0] for w in rows))


def totals(raw, mode, records, stops, *, groups=arms, selection=None):
    observer = mode == 'observer'
    stage, count = (24,plan['turns']) if observer else ('active',plan['months'])
    pooled = {arm:Counter() for arm in groups}
    cities = {arm:{} for arm in groups}
    if selection is None:
        selection = [(case,seed) for case in plan[mode] for seed in plan['seeds']]
    for case,seed in selection:
        baseline = None
        for arm in groups:
            path = raw/arm/mode/str(seed)/str(stage)/(case+'.json.gz')
            doc, stop = ref['read'](path,case,seed,stage,count)
            key = dict(mode=mode,case=case,seed=seed,arm=arm)
            if stop:
                stops.append(dict(**key,reason=stop))
                continue
            if arm == 'before':
                baseline = doc
            if baseline is None:
                stops.append(dict(**key,reason='missing control'))
                continue
            if arm == 'optimized':
                assert doc['rows'] == baseline['rows'], key
                assert doc.get('save') == baseline.get('save'), key
            for x in doc['rows']:
                for city, amounts in x['deficits'].items():
                    cities[arm].setdefault(city,Counter()).update(
                        unpaid=amounts[1],goldGap=amounts[2],grainGap=amounts[3])
                missing = x['deficits'].values()
                assert sum(v[1] for v in missing) == x['bill'].get('unpaid',0)
                for index, category in ((2,'gold'), (3,'grain')):
                    assert sum(v[index] for v in missing) == (x['bill'].get(category,0) -
                                                            x['bill'].get(category+'_paid',0))
            a = deepcopy(baseline)
            # The new trial has three extra cumulative counters, zero at start.
            for x in a['rows']:
                for field in doc['rows'][0]['actions']:
                    x['actions'].setdefault(field,0)
            assert a['rows'][0] == doc['rows'][0]
            fn = ref['economic_pair' if observer else 'family_pair']
            diff = fn(a,doc)
            counts = measure(doc)
            pooled[arm].update(counts)
            last = doc['rows'][-1]['actions']
            records.append(dict(**key,**counts,unpaidPct=ref['payroll_rate'](doc['rows'][1:]),
                                districtGold=last.get('district_gold',0),districtGrain=last.get('district_grain',0),
                                **diff))
    result = {}
    for arm in groups:
        stats = pooled[arm]
        matches = [r for r in records if r['mode']==mode and r['arm']==arm]
        result[arm] = dict(**stats,pairs=len(matches),failed=sum(bool(r['fail']) for r in matches),
                           unpaidPct=ref['percent'](stats['unpaid'],stats['persons']))
        result[arm]['cities'] = dict(sorted(cities[arm].items(),key=lambda pair:(-pair[1]['unpaid'],pair[0])))
        if observer:
            result[arm]['winterPct'] = ref['percent'](stats['hungry'],stats['winter'])
    return result


def report(raw):
    records, stops = [], []
    summary = {mode:totals(raw,mode,records,stops) for mode in ('observer','panel')}
    check = json.loads((ROOT/'storage-check.json').read_text())
    extra = []
    summary['storage'] = totals(raw/'storage','observer',extra,stops,
                                groups=check['arms']+['revised'],selection=check['cases'])
    return dict(summary=summary, stops=stops, runs=records, storageRuns=extra)


if __name__ == '__main__':
    raw = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'raw'
    result = report(raw)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    assert not result['stops'], result['stops']
