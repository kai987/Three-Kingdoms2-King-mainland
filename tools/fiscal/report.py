"""Rebuild fiscal acceptance from raw dated frames, without importing the game."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path('tools/tax-long').resolve()))
import compare

DOC = Path('docs/verification/fiscal')
SPEC = json.loads((DOC/'plan.json').read_text())
KEYS = Path(SPEC['catalogs']).read_text().splitlines()
SEEDS = SPEC['seeds']
END = SPEC['turns']
STAGE = SPEC['stage']
TINY = SPEC['isolation']
GATES = SPEC['thresholds']
TARGET = SPEC['targets']
assert all(compare.LIMITS[k]==v for k,v in GATES.items())
assert len(KEYS)==len(set(KEYS))==compare.PLAN['scenarios']
assert len(SEEDS)==len(set(SEEDS))==3


def base_path(root,arm,seed):
    if arm=='baseline' and seed==SEEDS[0]:
        return compare.DOC/'raw'
    return root/arm/str(seed)


def write(path,data):
    path.write_text(json.dumps(data,sort_keys=True,ensure_ascii=False,indent=1)+'\n')


def read(root,arm,seed,key):
    path = base_path(root,arm,seed)
    n = TINY['turns'] if arm in ('budget','books') else END
    doc = compare.read(path/str(STAGE)/(key+'.json.gz'),STAGE,key,n)
    if arm!='baseline':
        audit = json.loads((path/'audit'/(key+'.json')).read_text())
        assert (audit['arm'],audit['seed'],audit['key'])==(arm,seed,key)
        assert len(doc['rows'])==len(audit['counts'])
        assert all(type(v) is int and v>=0 for row in audit['counts'] for v in row.values())
        doc['counters'] = audit['counts']
    return doc


def totals(doc,n):
    result = Counter()
    for row in doc.get('counters',[])[1:n+1]:
        result.update(row)
    return result


def rates(merged):
    result = {}
    for name,num,den in [('pay','arrears','cities'),('winter','winterHungry','winterCities'),
                         ('hunger','hungry','cities'),('loss','smallLost','small')]:
        if all(merged[k][den] for k in ('base','trial')):
            p,q = [100*merged[k][num]/merged[k][den] for k in ('base','trial')]
            result[name] = [p,q,q-p]
    return result


def pair(key,seed,a,b,n,writer,step):
    class Issues:
        @staticmethod
        def writerow(row):
            writer.writerow([seed,step,*row[2:]])
    case = compare.examine(key,a,b,n,Issues)
    case.update(seed=seed,step=step,counts=totals(b,n))
    small = {k for k,r in a['rows'][0][3].items() if r[0] in (1,2)}
    case['loss'] = {}
    for i in (12,36,90,180):
        if i<=n and i<min(len(a['rows']),len(b['rows'])) and a['rows'][i][:3]==b['rows'][i][:3]:
            case['loss'][str(i)] = [len(small),*[len(small-doc['rows'][i][3].keys()) for doc in (a,b)]]
    return case


def combine(cases):
    merged = compare.aggregate(cases)
    merged['rates'] = rates(merged)
    loss = {}
    for turn in ('12','36','90','180'):
        rows = [c['loss'][turn] for c in cases if turn in c['loss']]
        if rows:
            size,left,right = map(sum,zip(*rows))
            loss[turn] = dict(size=size,base=left,trial=right,delta=100*(right-left)/size)
    merged['loss'] = loss
    merged['audit'] = Counter()
    for c in cases:
        merged['audit'].update(c['counts'])
    for item in ('routineBooks','unfunded','policyBooks','paidLevyBooks'):
        merged['audit'].setdefault(item,0)
    return merged


def tuning(merged):
    loss = merged['loss']
    counts = merged['audit']
    return dict(arrears=merged['rates']['pay'][2]<=TARGET['officerArrearsPer100CityTurnsDeltaMax'],
                loss36='36' in loss and loss['36']['delta']<=TARGET['openingSmallLossPointsDeltaMaxAt36'],
                loss180='180' in loss and loss['180']['delta']<=TARGET['openingSmallLossPointsDeltaMaxAt180'],
                routine=counts['routine']>0 and counts['routineBooks']<=TARGET['routineFiscalBooks'],
                funded=counts['mines']+counts['repair']>0 and counts['unfunded']<=TARGET['unfundedProjects'])


def curves(a,b):
    # Authoritative flagging uses unrounded raw observations, never these display series.
    small = {k for k,r in a['rows'][0][3].items() if r[0]<=2}
    def points(doc):
        result = []
        for y,m,d,items in doc['rows']:
            city,cash,food,pop,hunger,arrears = compare.world(items)[:6]
            result.append([city,cash,food,pop,hunger,arrears,len(small-items.keys())])
        return result
    return [len(small),points(a),points(b)]


def main(root,out):
    out.mkdir(parents=True,exist_ok=True)
    stops,failed,paired,steps,series = [],[],[],[],{}
    changes = io.StringIO()
    writer = csv.writer(changes,lineterminator='\n')
    writer.writerow('seed step scenario turn flag realm field base trial percentOrPoints'.split())
    for seed in SEEDS:
        for key in KEYS:
            data = {}
            isolated = seed==TINY['seed'] and key in TINY['keys']
            for arm in (['baseline',*TINY['stages']] if isolated else SPEC['arms']):
                doc = data[arm] = read(root,arm,seed,key)
                stops.append([seed,key,arm,doc['status'],len(doc['rows'])-1,doc.get('save',''),doc.get('reason','')])
                if doc['status']!='complete':
                    failed.append(stops[-1])
            a,b = data['baseline'],data['candidate']
            paired.append(pair(key,seed,a,b,END,writer,'full'))
            series[str(seed)+'/'+key] = curves(a,b)
            if isolated:
                order = ['baseline',*TINY['stages']]
                for before,after in zip(order,order[1:]):
                    steps.append(pair(key,seed,data[before],data[after],TINY['turns'],writer,before+'-'+after))
    cases = len(SEEDS)*len(KEYS)
    assert len(paired)==cases and len(steps)==len(TINY['keys'])*len(TINY['stages'])
    assert len(stops)==2*cases+2*len(TINY['keys'])==len({tuple(row[:3]) for row in stops})
    summary = combine(paired)
    by_seed = {seed:combine([c for c in paired if c['seed']==seed]) for seed in SEEDS}
    by_scenario = {k:combine([c for c in paired if c['key']==k]) for k in KEYS}
    isolation = {s:combine([c for c in steps if c['step']==s]) for s in sorted({c['step'] for c in steps})}
    for result in [summary,*by_seed.values()]:
        result['targets'] = tuning(result)
    technical = not failed and all(not c['violations'].get(k) for c in paired+steps for k in ('unpaired','opening'))
    release = technical and not summary['failed'] and all(summary['targets'].values())
    with (out/'runs.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['seed','scenario','arm','status','turns','saveSHA256','reason'])
        w.writerows(stops)
    with (out/'cases.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('seed scenario frames pass arrearsBefore arrearsAfter winterBefore winterAfter openingSmall lost36Before lost36After lost180Before lost180After goldPct grainPct populationPct flags'.split())
        for c in paired:
            loss = c['loss']
            w.writerow([c['seed'],c['key'],c['pairs'],int(not c['violations']),
                        *(c['rates'].get('arrears') or ['',''])[:2],*(c['rates'].get('winter') or ['',''])[:2],
                        *loss.get('36',['']*3),*loss.get('180',['']*3)[1:],
                        *(c['end'].get('change',{}).get(s,'') for s in compare.STOCK),
                        '|'.join(sorted(c['violations']))])
    (out/'exceptions.csv.gz').write_bytes(gzip.compress(changes.getvalue().encode(),mtime=0))
    write(out/'summary.json',dict(technical=technical,eligible=release,stops=failed,
                                 total=summary,bySeed=by_seed,isolation=isolation))
    write(out/'cases.json',dict(full=paired,steps=steps))
    write(out/'scenarios.json',by_scenario)
    print('integrity',technical,'eligible',release,'cases',cases,'exceeded',summary['failed'])
    print('targets',summary['targets'],'audit',dict(summary['audit']))
    print('rates',summary['rates'],'loss',summary['loss'])
    if technical:
        chart = Path(__file__).with_name('chart.html').read_text()
        payload = dict(series=series,keys=KEYS,seeds=SEEDS,summary=summary,bySeed=by_seed,
                       cases={f"{c['seed']}/{c['key']}":c['violations'] for c in paired})
        (out.parent/'index.html').write_text(chart.replace('/*DATA*/',json.dumps(payload,separators=(',',':'))))
    return not technical


if __name__=='__main__':
    sys.exit(main(Path(sys.argv[1]),Path(sys.argv[2])))
