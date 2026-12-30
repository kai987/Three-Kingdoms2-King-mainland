"""Recompute paired gates from raw runs without simulating, dropping or imputing cases."""
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import runpy
import sys

ROOT = Path('docs/verification/perf31')
RAW = Path(os.environ.get('PERF31_RAW', ROOT/'raw'))
PLAN = json.loads((ROOT/'plan.json').read_text())
previous = runpy.run_path('tools/civic/report.py')
ref = previous['ref']
for key in ('turns','months','economic','family','technical','seeds'):
    assert PLAN[key] == previous['PLAN'][key]
cases = Path(PLAN['scenarioList']).read_text().splitlines()
assert len(set(cases)) == 30 and cases == previous['CASES']


def collect(mode, out, retries):
    actual = mode == 'observer'
    stage, count = (24, PLAN['turns']) if actual else ('active', PLAN['months'])
    compare = ref['economic_pair' if actual else 'family_pair']
    pairs, census, local, stops, replays = [], [], [], [], []
    for case in cases:
        for seed in PLAN['seeds']:
            key = dict(case=case,seed=seed)
            docs, counters, before = {}, {}, {}
            source = 'initial'
            for arm in PLAN['arms']:
                relative = Path(arm)/mode/str(seed)/str(stage)/(case+'.json.gz')
                path = RAW/relative
                doc, stop = ref['read'](path,case,seed,stage,count)
                if stop:
                    stops.append(dict(**key,arm=arm,reason=stop))
                    continue
                if arm == 'adaptive':
                    for version in retries:
                        cutoff = next((n for n,r in enumerate(doc['rows'])
                                       if r['actions']['in_kind_cities']),count+1)
                        if actual and cutoff>count:
                            source += '-shared'
                            break
                        source = version
                        candidate = RAW/version/relative.relative_to(arm)
                        retry, stop = ref['read'](candidate,case,seed,stage,count)
                        if stop:
                            stops.append(dict(**key,arm=source,reason=stop))
                            break
                        assert doc['rows'][:cutoff]==retry['rows'][:cutoff], key
                        doc = retry
                    if stop:
                        continue
                # Both arms include the original civic trial. Compare only state,
                # not additional intervention counters on the new save schema.
                old = ROOT/'stopped'/relative
                if old.exists():
                    trial = json.loads(gzip.decompress(old.read_bytes()))
                    n = len(trial['rows'])
                    replays.append(dict(**key,arm=arm,prior=trial['status'],steps=n-1,
                                        reason=trial.get('reason',''),prefixMatched=trial['rows']==doc['rows'][:n]))
                if arm == 'adaptive':
                    first = next((n for n,r in enumerate(doc['rows'])
                                  if r['actions']['in_kind_cities']), count+1)
                before[arm] = [r.get('local') for r in doc['rows']]
                actions = previous['read_actions'](doc,'civic')
                actions.pop('emergencySales')
                for name in ('in_kind_credit','in_kind_cities','in_kind_grain'):
                    if arm == 'base':
                        assert name not in actions
                        actions[name] = 0
                    else:
                        assert name in actions
                for n,row in enumerate(doc['rows']):
                    if 'local' in row:
                        cities,gold,grain,population = row.pop('local')
                        assert case == '184-02' and min(gold,grain,population)>=0
                        local.append(dict(**key,arm=arm,step=n,cities=cities,gold=gold,
                                          grain=grain,population=population))
                docs[arm], counters[arm] = doc, actions
            if len(docs) != 2:
                continue
            a,b = (docs[k] for k in PLAN['arms'])
            assert a['rows'][0] == b['rows'][0]
            matched = (a['rows'][:first] == b['rows'][:first] and
                       before['base'][:first] == before['adaptive'][:first])
            pairs.append(dict(**key, **compare(a,b), source=source, firstRelief=first if first<=count else '',
                              beforeReliefMatched=matched))
            for arm, doc in docs.items():
                census.append(dict(**key, arm=arm, **previous['measure'](doc, counters[arm])))
    cohorts = previous['pooled'](census, PLAN['arms'])
    for row in census:
        row.update(row.pop('actions'))
    for label, rows in [('runs',census),('pairs',pairs),('local',local)]:
        ref['write_csv'](out/f'{mode}-{label}.csv', rows)
    if replays:
        ref['write_csv'](out/f'{mode}-replays.csv',replays)
    failed = sum(bool(r['fail']) for r in pairs)
    missing = len(cases)*len(PLAN['seeds'])-len(pairs)
    return dict(matched=len(pairs),unpaired=missing,stops=stops,cohorts=cohorts,
                sources=dict(Counter(r['source'] for r in pairs)),
                prefixMismatches=sum(not r['beforeReliefMatched'] for r in pairs),
                replayMismatches=sum(not r['prefixMatched'] for r in replays),
                firstAttempts=dict(Counter(r['prior'] for r in replays)),
                failedPairs=failed,passed=not(failed or missing),
                failures=dict(Counter(k for row in pairs for k in row['fail'].split(',') if k)))


def report(out, retries):
    out.mkdir(parents=True,exist_ok=True)
    result = {mode:collect(mode,out,retries) for mode in ('observer','panel')}
    for mode, row in result.items():
        print(mode,row['matched'],row['failures'])
        for name, stats in row['cohorts'].get('all',{}).items():
            print(name,{k:stats[k] for k in ('unpaidPct','winterPct','lossPct','goldGap','grainGap',
                                                 'peak','maxWaiting') if k in stats})
    totals = result['observer']['cohorts'].get('all',{})
    result['technical'] = all(not (r['unpaired'] or r['stops'] or r['prefixMismatches']
                                   or r['replayMismatches']) for r in result.values())
    result['lowerArrears'] = bool(totals and totals['adaptive']['unpaidPct'] < totals['base']['unpaidPct'])
    result['admitted'] = (result['technical'] and result['lowerArrears']
                          and result['observer']['passed'] and result['panel']['passed'])
    (out/'summary.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')


if __name__ == '__main__':
    out = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT
    report(out/'initial', [])
    report(out/'revision', ['revision'])
    report(out, ['revision','connected'])
