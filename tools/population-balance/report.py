"""Recalculate all gates from raw observations, without importing the engine."""
from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import sys

ARCHIVE = Path('docs/verification/population-balance')
PLAN = json.loads((ARCHIVE/'plan.json').read_text())
EXTENDED = json.loads((ARCHIVE/'extended.json').read_text())
CASES = Path(PLAN['scenarios']).read_text().splitlines()
FIELDS = 'cities gold grain population hungry officers'.split()
REGISTER = 'internal seek secondary history births serving spouses clerks waiting minors'.split()
assert len(CASES) == len(set(CASES)) == 30
assert len(set(PLAN['seeds'])) == len(PLAN['seeds']) >= 2


def percent(a,b):
    return 100*a/max(1,b)


def world(r):
    return r['total'] if 'total' in r else list(map(sum,zip(*r['realms'].values())))


def charges(rows):
    b = Counter()
    for r in rows:
        b.update(r['bill'])
    return b


def payroll_rate(rows):
    b = charges(rows)
    return percent(b['unpaid'], b['persons'])


def read(path, case, seed, arm, steps):
    if not path.is_file():
        return None,'missing'
    doc = json.loads(gzip.decompress(path.read_bytes()))
    assert (case,seed,arm)==(doc['case'],doc['seed'],doc['arm'])
    if doc['status'] != 'complete':
        return None,dict(stop=doc['status'],reason=doc.get('reason'),steps=len(doc['rows'])-1)
    rows = doc['rows']
    assert doc['fields']==FIELDS and len(rows)==steps+1 and doc['capacity']==100
    observer = isinstance(arm,int)
    if observer:
        assert len(bytes.fromhex(doc['save']))==32
    else:
        assert doc['income']>0
    previous = None
    for n,r in enumerate(rows):
        y,m,d = r['date']
        tick = (12*y+m)*3+(d-1)//10
        assert previous is None or tick-previous==(1 if observer else 3)
        previous = tick
        assert 0 <= r['peak'][0] <= doc['capacity'] and r['serving']<=r['births']
        assert min(world(r))>=0
        if 'realms' in r:
            assert all(len(v)==len(FIELDS) and min(v)>=0 for v in r['realms'].values())
        b = r['bill']
        if n and d==1:
            assert 0 <= b['unpaid'] <= b['persons'] and 0 <= b.get('offspring',0) <= b['persons']
            assert all(0<=b[f+'_paid']<=b[f] for f in ('gold','grain'))
        else:
            assert not b
    return doc,None


def family_pair(control,active):
    assert control['income']==active['income']
    rules = PLAN['family']
    result = {}
    for label, start in (('all',1),('late',active['months']//2+1),('last',-12)):
        a,b = [doc['rows'][start:] for doc in (control,active)]
        result[label+'WageDelta'] = percent(charges(b)['gold']-charges(a)['gold'],active['income']*len(a))
        result[label+'UnpaidDelta'] = payroll_rate(b)-payroll_rate(a)
    result['peakPct'] = max(percent(r['peak'][0],active['capacity']) for r in active['rows'])
    result['maxWaiting'] = max(r['waiting'] for r in active['rows'])
    result['fail'] = ','.join(k for k,v in result.items() if
        (k.endswith('WageDelta') and v>rules['extraPayrollIncomePoints']) or
        (k.endswith('UnpaidDelta') and v>rules['extraUnpaidPoints']) or
        (k=='peakPct' and v>=rules['saturationPct']) or
        (k=='maxWaiting' and v>rules['waitingAdults']))
    return result


def winter(rows):
    return [world(r) for r in rows if r['date'][1] in (12,1,2)]


def hunger(rows):
    months = winter(rows)
    return percent(sum(r[4] for r in months), sum(r[0] for r in months))


def economic_pair(control,active):
    a,b = control['rows'],active['rows']
    assert a[0] == b[0]
    opening = {k for k,v in a[0]['realms'].items() if v[0]<=2}
    result = dict(worldPct=0,realmPct=0,oneSided=0,
                  arrearsPoints=payroll_rate(b[1:])-payroll_rate(a[1:]),
                  shortagePoints=hunger(b[1:])-hunger(a[1:]),
                  smallLossPoints=percent(len(opening-b[-1]['realms'].keys())-
                                          len(opening-a[-1]['realms'].keys()),len(opening)))
    first, worst, single = 0, '', ''
    for n,(r,s) in enumerate(zip(a,b)):
        assert r['date']==s['date']
        if r!=s and not first:
            first=n
        left,right=r['realms'],s['realms']
        diff = left.keys() ^ right.keys()
        result['oneSided'] += len(diff)
        if diff and not single:
            single = f'{n}/{",".join(sorted(diff))}'
        for k in ['*',*sorted(left.keys() & right.keys())]:
            field = 'worldPct' if k=='*' else 'realmPct'
            x,y = (world(r),world(s)) if k=='*' else (left[k],right[k])
            for j in (1,2,3):
                v = percent(abs(y[j]-x[j]),x[j])
                if v>result[field]:
                    result[field]=v
                    if k!='*':
                        worst=f'{n}/{k}/{FIELDS[j]}/{x[j]}/{y[j]}'
    result['fail'] = ','.join(k for k,limit in PLAN['economic'].items() if result[k]>limit)
    result.update(first=first,firstOneSided=single,worst=worst)
    return result


def stats(doc):
    rows = doc['rows']
    counts = charges(rows)
    census = Counter()
    for key in REGISTER:
        census[key]=rows[-1][key]
    peak,city,n = max((*r['peak'],i) for i,r in enumerate(rows))
    result = dict(start=world(rows[0])[5],end=world(rows[-1])[5],peak=peak,city=city,step=n,
                  maxWaiting=max(r['waiting'] for r in rows),maxOfficers=max(world(r)[5] for r in rows),
                  **census)
    if 'income' in doc:
        result['income'] = doc['income']
        result['months']=doc['months']
        if 'cohorts' in doc:
            result['grandchildren']=sum(v[0] for k,v in doc['cohorts'].items() if int(k)>1)
            result['grandchildrenServing']=sum(v[1] for k,v in doc['cohorts'].items() if int(k)>1)
        for label,first in [('late',doc['months']//2+1),('last',-12)]:
            bill = charges(rows[first:])
            result[label+'Wages'] = bill['gold']
            result[label+'Unpaid'] = bill['unpaid']
            result[label+'Billed'] = bill['persons']
        for month in (60,180,240,300,360):
            result['officers'+str(month)]=world(rows[month])[5]
            result['children'+str(month)]=rows[month]['serving']
    else:
        w = winter(rows[1:])
        opening = {k for k,v in rows[0]['realms'].items() if v[0]<=2}
        result.update(winterCities=sum(r[0] for r in w),hungryCities=sum(r[4] for r in w),
                      small=len(opening),lost=len(opening-rows[-1]['realms'].keys()))
        for label,i in zip(('goldStock','grainStock','population'),(1,2,3)):
            result[label]=world(rows[-1])[i]
            result['initial'+label]=world(rows[0])[i]
    for field in ('persons','unpaid','gold','gold_paid','grain','grain_paid','offspring'):
        result[field]=counts[field]
    return result


def totals(cases):
    group = Counter()
    for row in cases:
        group.update({k:v for k,v in row.items() if k not in ('arm','seed','step','months') and type(v) is int})
    group['runs']=len(cases)
    for k in ['maxWaiting','maxOfficers','peak']:
        group[k]=max(r[k] for r in cases)
    group['unpaidPct']=percent(group['unpaid'],group['persons'])
    if 'income' in group:
        for prefix,duration in (('last',12),('late',cases[0]['months']//2)):
            group[prefix+'PayrollPct']=percent(group[prefix+'Wages'],duration*group['income'])
            group[prefix+'UnpaidPct']=percent(group[prefix+'Unpaid'],group[prefix+'Billed'])
    else:
        group['winterPct']=percent(group['hungryCities'],group['winterCities'])
        group['lossPct']=percent(group['lost'],group['small'])
    return dict(group)


def write_csv(file, rows):
    if rows:
        with file.open('w',newline='') as stream:
            w=csv.DictWriter(stream,list(rows[0]),lineterminator='\n')
            w.writeheader()
            for row in rows:
                w.writerow({k:round(v,6) if type(v) is float else v for k,v in row.items()})


def report(raw, dst):
    dst.mkdir(parents=True,exist_ok=True)
    summary = dict(stops=[],groups={},comparisons={})
    for group,arms,steps in [('panel',PLAN['longArms'],PLAN['months']),
                             ('extended',PLAN['longArms'],EXTENDED['months']),
                             ('observe',PLAN['stages'],PLAN['turns'])]:
        results, pairs = [], []
        for case in CASES:
            for seed in PLAN['seeds']:
                previous = None
                for arm in arms:
                    doc, reason=read(raw/group/str(seed)/str(arm)/(case+'.json.gz'),case,seed,arm,steps)
                    key=dict(case=case,seed=seed,arm=arm)
                    if reason:
                        summary['stops'].append(dict(key,reason=reason))
                    else:
                        if group=='extended':
                            ref=json.loads(gzip.decompress((raw/'panel'/str(seed)/arm/(case+'.json.gz')).read_bytes()))
                            assert ref['rows']==doc['rows'][:PLAN['months']+1], (case,seed,arm,'prefix')
                            assert sum(c[0] for c in doc['cohorts'].values())==doc['rows'][-1]['births']
                            assert sum(c[1] for c in doc['cohorts'].values())==doc['rows'][-1]['serving']
                        results.append(key|stats(doc))
                        if previous:
                            assert previous['rows'][0]==doc['rows'][0]
                            assert [r['date'] for r in previous['rows']]==[r['date'] for r in doc['rows']]
                            compare=economic_pair if group=='observe' else family_pair
                            pairs.append(key|compare(previous,doc))
                    previous=doc
        write_csv(dst/(group+'.csv'),results)
        write_csv(dst/(group+'-pairs.csv'),pairs)
        for arm in arms:
            code = 'extended-'+arm if group=='extended' else arm
            matched = [r for r in results if r['arm']==arm]
            if matched:
                summary['groups'][code]=totals(matched)
            if arm!=arms[0]:
                group_rows = [r for r in pairs if r['arm']==arm]
                counts=Counter(k for r in group_rows for k in r['fail'].split(',') if k)
                summary['comparisons'][code]=dict(pairs=len(group_rows),failed=sum(bool(r['fail']) for r in group_rows),
                                                reasons=counts)
    (dst/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print('missing/stopped',len(summary['stops']),summary['comparisons'])
    return bool(summary['stops'])


if __name__=='__main__':
    sys.exit(int(report(Path(sys.argv[1]),Path(sys.argv[2]))))
