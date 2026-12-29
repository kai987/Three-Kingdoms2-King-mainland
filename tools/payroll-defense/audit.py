"""Read both archives (no game imports). Rebuild all paired comparisons and exclusions."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, 'tools/population-balance')
import report as base

ROOT = Path('docs/verification/payroll-defense')
PLAN = json.loads((ROOT/'plan.json').read_text())
ZERO = dict.fromkeys(('settlements','emergencyGold','evacuated','splits','guardChecks'),0)
PAIRS = {
    'old22-new23': ('old22','new23'),
    'old23-new23': ('old23','new23'),
    'old22-new22': ('old22','new22'),
    'old24-new24': ('old24','new24'),
    'new22-new23': ('new22','new23'),
    'new23-new24': ('new23','new24'),
}
PILOTS = {
    'addPay': ('old23','pay'),
    'addRefuge': ('pay','refuge'),
    'addGuard': ('refuge','new23'),
}


def verify(doc, level):
    last = ZERO.copy()
    for row in doc['rows']:
        values = ZERO | row.pop('support')
        assert set(values)==set(last)
        assert all(type(n) is int and n>=last[k] for k,n in values.items())
        assert values['settlements']==last['settlements']+int(bool(row['bill']))
        if not row['bill']:
            assert values['emergencyGold']==last['emergencyGold']
        if level<3:
            assert values['guardChecks']==0
        last = values
    assert last['settlements']==60
    return last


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


def receipts(raw, dest, data, comparisons):
    """Final game replay must reproduce the policy snapshot, including the end-save digest."""
    cases = [r for r in data if r['arm']=='new23']
    cases_to_check = {('210-11',20810)}
    for label in ('old22-new23','old23-new23'):
        for pair in comparisons[label]:
            if 'arrearsPoints' in pair['fail'].split(','):
                cases_to_check.add((pair['case'],pair['seed']))
    for key in ('peak','unpaidPct'):
        row = max(cases, key=lambda r:r[key])
        cases_to_check.add((row['case'],row['seed']))
    output = []
    for case,seed in sorted(cases_to_check):
        relative = Path(str(seed))/'23'/(case+'.json.gz')
        source = json.loads(gzip.decompress((raw/'3'/relative).read_bytes()))
        for row in source['rows']:
            del row['support']
        probe = json.loads(gzip.decompress((raw/'detail'/f'{case}-{seed}-23.json.gz').read_bytes()))
        assert (case,seed,23)==(probe['case'],probe['seed'],probe['arm'])
        assert probe['verified']==sha256(json.dumps(source,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        assert len(probe['peaks'])==181
        ledger = defaultdict(Counter)
        for turn,city,owner,bills in probe['shortfalls']:
            ledger[city,owner].update(bills)
        total = base.charges(source['rows'])
        combined = sum(ledger.values(),Counter())
        for field in ('gold','grain'):
            assert combined[field]==total[field]-total[field+'_paid']
        kinds = ['officerShort','clerkShort','spouseShort','childShort']
        assert sum(combined[k] for k in kinds)==total['unpaid']
        for (city,owner),values in sorted(ledger.items()):
            output.append(dict(case=case,seed=seed,city=city,owner=owner,
                               **{k:values[k] for k in ['gold','grain',*kinds]}))
    base.write_csv(dest/'shortfalls.csv',output)
    return len(cases_to_check)


def audit(raw, dest):
    assert PLAN['economic']==base.PLAN['economic'] and Path(PLAN['reuse'])==base.ARCHIVE
    assert PLAN['seeds']==base.PLAN['seeds'] and PLAN['scenarios']==base.PLAN['scenarios']
    assert PLAN['turns']==base.PLAN['turns']==180 and PLAN['stages']==[22,23,24]
    summary = dict(stops=[],unpaired=[])
    arms, comparisons = defaultdict(list), defaultdict(list)
    data, pilot = [],[]
    for case in base.CASES:
        for seed in PLAN['seeds']:
            focus = [case,seed] in PLAN['pilot']
            names = {f'{prefix}{n}':(n,level) for prefix,level in [('old',0),('new',3)] for n in PLAN['stages']}
            if focus:
                names.update(pay=(23,1),refuge=(23,2))
            docs = {}
            for arm,(stage,level) in names.items():
                src = raw/str(level) if level else base.ARCHIVE/'raw/observe'
                path = src/str(seed)/str(stage)/(case+'.json.gz')
                doc,error = base.read(path,case,seed,stage,PLAN['turns'])
                key = dict(case=case,seed=seed,arm=arm)
                if error:
                    summary['stops'].append(dict(key,reason=error))
                    continue
                support = verify(doc,level) if level else ZERO
                row = key | measure(doc,support)
                docs[arm] = doc
                arms[arm].append(row)
                data.append(row)
                if focus and arm in ('old23','pay','refuge','new23'):
                    pilot.append(row)
            for label,(a,b) in (PAIRS | (PILOTS if focus else {})).items():
                key = dict(case=case,seed=seed,pair=label)
                if a not in docs or b not in docs:
                    summary['unpaired'].append(key)
                    continue
                comparisons[label].append(key | base.economic_pair(docs[a],docs[b]))
    dest.mkdir(parents=True, exist_ok=True)
    summary['totals']={k:base.totals(rows) for k,rows in arms.items()}
    summary['perSeed']={s:{k:base.totals(found) for k,rows in arms.items()
                           if (found:=[r for r in rows if r['seed']==s])} for s in PLAN['seeds']}
    summary['checks']={k:summarize(rows) for k,rows in comparisons.items()}
    summary['technical']=not (summary['stops'] or summary['unpaired'])
    required=len(PLAN['seeds'])*len(base.CASES)
    summary['admitted']=summary['technical'] and all(summary['checks'][k]['passed']==required
                    for k in ('old22-new23','new22-new23','new23-new24'))
    summary['newRuns']=sum(len(rows) for k,rows in arms.items() if k.startswith('new'))
    summary['diagnosticRuns']=len(arms['pay'])+len(arms['refuge'])
    if summary['technical']:
        assert summary['newRuns']==180 and summary['diagnosticRuns']==12
        assert len(pilot)==24
        summary['replayed']=receipts(raw,dest,data,comparisons)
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
