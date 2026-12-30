"""Read raw evidence only. No engine or repository history is required."""
import json, gzip, runpy, statistics
from collections import Counter
from pathlib import Path

root = Path('docs/verification/relief43')
raw = root/'archive'
report = runpy.run_path('tools/relief43/report.py')
compare = runpy.run_path('tools/trade34/speed.py')['compare']
load=lambda file: json.loads(file.read_bytes())
result = load(root/'results.json')
assert result['revised']['paired']==60
checks={}
for k in ('control','revised','local','supply','trial','rescue','seats','pay'):
    files=sorted((raw/k).glob('*/*/*.gz'))
    assert len(files)==(60 if k=='control' else 2*len((report['arms']|{'pay':['209-06','210-11']})[k]))
    for f in files:
        d=json.load(gzip.open(f))
        assert d['status']=='complete' and len(d['rows'])==181
    checks[k]=len(files)
stops=[]
for k in ['failed-control','early','incomplete','no-survey','old-control']:
    for f in sorted((raw/k).glob('*/*/*.gz')):
        d=json.load(gzip.open(f))
        assert d['status']=='error'
        stops.append([str(f.relative_to(raw)),len(d['rows'])-1,d.get('reason')])
for arm in report['arms']:
    assert not result[arm]['stops']
control=[Counter(m['control']) for m in result['revised']['matches']]
assert report['summary'](control)==result['revised']['control']
main = result['revised']['matches']
cases={}
for name in report['CASES']:
    rows=[r for r in main if r['case']==name]
    assert len(rows)==2
    cases[name]={k:report['summary']([Counter(r[k]) for r in rows]) for k in ('control','active')}
    cases[name]['failed']=[(r['seed'],r['gate']['fail']) for r in rows if r['gate']['fail']]
payPlan=load(root/'inputs/pay-plan.json')
pay=report['pairs'](raw,'pay',payPlan['cases'])
assert pay['paired']==4 and not pay['stops']
payChanges={}
for seed in (18402,20810):
    end='' if seed==18402 else '-20810'
    folder=raw/'pay-openings'
    items=json.load(gzip.open(folder/('local-openings'+end+'.json.gz')))
    sums=load(folder/('opening-digests'+end+'.json'))
    assert len(items)==59
    changes={}
    for key,cities in items.items():
        diff={}
        for city,row in cities.items():
            before,after=row['before'],row['after']
            assert before[1:]==after[1:]
            if before[0]!=after[0]:
                diff[city]=after[0]-before[0]
        assert bool(diff)==(sums[key][0]!=sums[key][1]) and sum(diff.values())==0
        if diff:
            changes[key]=diff
    assert {k.split('/')[1] for k in changes if k.startswith('full/')}==set(payPlan['cases'])
    payChanges[seed]=changes
time={}
for name,prefix in [('initial','speed-'),('freight','fast/speed-'),('alternating','paired-')]:
    time[name]={t:compare(load(raw/(prefix+str(t)+'.json'))) for t in (99,153)}
paths={}
for name in ['base','fast-input']:
    rows=list(map(json.loads,(raw/f'freight-{name}.jsonl').read_text().splitlines()))
    assert [r['checkpoint'] for r in rows]==[99,153]
    for row in rows:
        assert len(row['timeNs'])==7
        key=row['checkpoint']
        cell=paths.setdefault(key,dict(cities=row['cities'],hash=row['hash']))
        assert cell['cities']==row['cities'] and cell['hash']==row['hash']
        cell[name]=statistics.median(row['timeNs'])/1e6
assert len((raw/'ui.jsonl').read_text().splitlines())==24
print(json.dumps(dict(scenarios=cases,complete=checks,stopped=stops,timing=time,routeSearchMs=paths,
                      cashPilot=pay,cashChanges=payChanges),sort_keys=True,indent=1))
