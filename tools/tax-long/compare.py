"""Rebuild the acceptance reports from gzipped observations, without the engine."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
from statistics import median
import sys

DOC = Path('docs/verification/tax-long')
PLAN = json.loads((DOC/'plan.json').read_text())
STEPS = json.loads((DOC/'steps.json').read_text())
LIMITS = PLAN['thresholds']
COLS = 'cities gold grain population hungry arrears hidden private owed overdue days wages shortage levies returns'.split()
STOCK = COLS[1:4]
ZERO = [0]*len(COLS)


def world(rows):
    return [sum(column) for column in zip(*rows.values())] if rows else ZERO.copy()


def ratio(x,y):
    return 100*(y-x)/max(1,x)


def read(path,arm,key,total):
    item = json.loads(gzip.decompress(path.read_bytes()))
    assert item['key']==key and item['stage']==arm and item['fields']==COLS
    rows = item['rows']
    assert item['status'] in ('complete','finished','error')
    assert len(rows)<=total+1
    if item['status']=='complete':
        assert len(rows)==total+1 and len(item['save'])==64
    last = None
    for year,month,day,owners in rows:
        date = (year*12+month)*3+day//10
        assert last is None or date==last+1
        last = date
        for value in owners.values():
            assert len(value)==len(COLS) and all(type(x) is int and x>=0 for x in value)
            assert value[6]<=value[3] and value[4]<=value[0] and value[9]<=value[8]
    return item


def examine(key,base,trial,n,issues):
    a,b = base['rows'],trial['rows']
    left,right = Counter(),Counter()
    small = {k for k,r in a[0][3].items() if r[0]<=2}
    peak = {scope:{s:0 for s in STOCK} for scope in ('world','realm')}
    err = Counter()
    first = {}
    bad = set()
    count = 0
    end = {}
    def flag(i,kind,who,col,x,y,diff):
        err[kind] += 1
        first.setdefault(kind,i)
        issues.writerow([base['stage'],trial['stage'],key,i,kind,who,col,x,y,diff])
    for i in range(n+1):
        if i>=len(a) or i>=len(b) or a[i][:3]!=b[i][:3]:
            flag(i,'unpaired','','',i<len(a),i<len(b),'')
            continue
        _,month,day,u = a[i]
        v = b[i][-1]
        if u!=v:
            first.setdefault('any',i)
        if u.keys()!=v.keys() or any(u[k][0]!=v[k][0] for k in u):
            first.setdefault('realmCityCount',i)
        if i==0 and u!=v:
            flag(i,'opening','','','','','')
        x,y = world(u),world(v)
        if i:
            for book,rows,totals in ((left,u,x),(right,v,y)):
                book.update(dict(zip(COLS,totals)))
                if month in (12,1,2):
                    book.update(winterCities=totals[0],winterHungry=totals[4])
                if i==n:
                    book.update(small=len(small),smallLost=len(small-rows.keys()))
            if (x[2:4]!=y[2:4] or x[1]-y[1]!=right['wages']-left['wages']):
                first.setdefault('beyondWages',i)
        if i==n:
            end = dict(base=x,trial=y,change={s:round(ratio(x[j],y[j]),5) for j,s in enumerate(STOCK,1)})
        count += len(u.keys() & v.keys())
        for k in sorted(u.keys() ^ v.keys()):
            flag(i,'oneSided',k,'cities',u.get(k,ZERO)[0],v.get(k,ZERO)[0],'')
        for k in ['*',*sorted(u.keys() & v.keys())]:
            scope = 'world' if k=='*' else 'realm'
            lhs,rhs = (x,y) if k=='*' else (u[k],v[k])
            for j,s in enumerate(STOCK,1):
                l,r = lhs[j],rhs[j]
                diff = ratio(l,r)
                peak[scope][s] = max(peak[scope][s],abs(diff))
                if 100*abs(l-r)>LIMITS[scope+'Pct']*max(1,l):
                    flag(i,scope,k,s,l,r,round(diff,5))
                    if k!='*':
                        bad.add(k)
    for values in peak.values():
        for s in STOCK:
            values[s] = round(values[s],5)
    rates = {}
    for kind,numer,denom,cap in (
        ('winter','winterHungry','winterCities','shortagePoints'),
        ('arrears','arrears','cities','arrearsPoints'),
        ('smallLoss','smallLost','small','smallLossPoints')):
        if min(left[denom],right[denom])==0:
            rates[kind] = None
            continue
        p,q = (100*c[numer]/c[denom] for c in (left,right))
        rates[kind] = [round(p,6),round(q,6),round(q-p,6)]
        if (right[numer]*left[denom]-left[numer]*right[denom])*100>LIMITS[cap]*left[denom]*right[denom]:
            flag(n,kind,'*',numer,*rates[kind])
    return dict(key=key,base=left,trial=right,peak=peak,first=first,end=end,rates=rates,
                violations=err,pairedRealms=count,badRealms=sorted(bad),pairs=n+1-err['unpaired'])


def aggregate(cases):
    totals = {}
    for side in ('base','trial'):
        counter = Counter()
        for c in cases:
            counter.update(c[side])
        totals[side] = counter
    by_type,rows = Counter(),Counter()
    for c in cases:
        rows.update(c['violations'])
        by_type.update(c['violations'].keys())
    peaks = {s:max(c['peak']['world'][s] for c in cases) for s in STOCK}
    ends = [c['end'] for c in cases if c['end']]
    mid = {s:median(t['change'][s] for t in ends) for s in STOCK} if ends else {}
    return dict(scenarios=len(cases),pairedFrames=sum(c['pairs'] for c in cases),
                pairedRealms=sum(c['pairedRealms'] for c in cases),failed=sum(bool(c['violations']) for c in cases),
                scenariosByViolation=by_type,rowsByViolation=rows,peak=peaks,medianFinal=mid,**totals)


def main(root,out):
    out.mkdir(exist_ok=True,parents=True)
    keys = [line.strip() for line in (DOC/'scenarios.txt').read_text().splitlines()]
    assert len(set(keys))==len(keys)==PLAN['scenarios']
    start,end = PLAN['arms']
    steps = [start,*STEPS['stages'],end]
    raw = {k:{a:read(root/str(a)/(k+'.json.gz'),a,k,PLAN['turns'] if a in (start,end) else STEPS['turns'])
              for a in steps} for k in keys}
    buf = io.StringIO()
    flags = csv.writer(buf,lineterminator='\n')
    flags.writerow('base trial scenario index type realm field baseline candidate delta'.split())
    result = {}
    for a,b in [(start,end),*zip(steps,steps[1:])]:
        size = PLAN['turns'] if (a,b)==(start,end) else STEPS['turns']
        cases = [examine(k,raw[k][a],raw[k][b],size,flags) for k in keys]
        tag = str(12+a)+'-'+str(12+b)
        result[tag] = aggregate(cases)
        (out/(tag+'.json')).write_text(json.dumps(cases,sort_keys=True,indent=1)+'\n')
        print(tag,result[tag]['pairedFrames'],result[tag]['scenariosByViolation'])
    result['stops'] = [[k,a,d['status'],len(d['rows'])-1,d.get('reason','')] for k,v in raw.items()
                       for a,d in v.items() if d['status']!='complete']
    result['accepted'] = not result['stops'] and all(not result[tag]['failed'] for tag in list(result)[:-1])
    (out/'exceptions.csv.gz').write_bytes(gzip.compress(buf.getvalue().encode(),mtime=0))
    (out/'report.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
