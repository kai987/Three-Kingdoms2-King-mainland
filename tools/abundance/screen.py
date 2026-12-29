"""Read the preselected pilot, without importing the game or changing any results."""
import csv
import gzip
import io
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, 'tools/reserves')
from summarize import BASE, DOC, END, READ, aggregate, measure, prior, output

PLAN = json.loads(Path('docs/verification/abundance/plan.json').read_text())


def run(root,out):
    out.mkdir(exist_ok=True,parents=True)
    changes = io.StringIO()
    writer = csv.writer(changes,lineterminator='\n')
    writer.writerow('seed pair scenario turn flag realm field control trial difference'.split())
    pairs,records,low,stops = [],[],[],[]
    high = [0,0]
    for i,name in enumerate(PLAN['pilot']):
        seed,key = name.split('/')
        seed = int(seed)
        a,b = [READ(source,'final',seed,key) for source in (DOC/'raw',root)]
        old = READ(BASE,'baseline',seed,key)
        for arm,doc in (('control',a),('extra',b)):
            if doc['status']!='complete':
                stops.append([name,arm,doc['status'],doc.get('reason','')])
            for frame,row in enumerate(doc['counters']):
                assert row.get('paid',0)==row.get('covered',0)
                if frame<=36:
                    row.pop('shuMissing',None)
                    row.pop('shuCovered',None)
        c=prior.pair(key,seed,a,b,END,writer,'deep')
        c['shu']=measure(a,b)
        pairs.append(c)
        ref=prior.compare.world(old['rows'][-1][3])[2]
        x,y=[prior.compare.world(doc['rows'][-1][3])[2] for doc in (a,b)]
        p,q=[prior.compare.ratio(ref,num) for num in (x,y)]
        if i<3:
            high[0]+=x
            high[1]+=y
        if p < -5:
            low.append(q-p)
        records.append([seed,key,a['save'],b.get('save',''),b['status'],c['pairs'],ref,x,y,p,q,
                        c['base']['shortage'],c['trial']['shortage'],*(c['rates']['winter'] or []),
                        c['shu']['left']['officerTurns'],c['shu']['right']['officerTurns']])
    output(out/'pilot.csv',('seed scenario controlSHA256 trialSHA256 status pairs originalGrain '
        'controlGrain trialGrain controlPct trialPct missingBefore missingAfter winterBefore '
        'winterAfter winterDelta shuArrearsBefore shuArrearsAfter').split(),records)
    group = aggregate(pairs)
    ok = not stops and not any(set(c['violations']) & {'opening','unpaired'} for c in pairs)
    spec=PLAN['screen']
    screen = {}
    if ok:
        screen = dict(
            crews=group['trial']['shortage']<=spec['workersMax'],
            funded=group['audit']['unfunded']<=spec['unfundedMax'] and group['audit']['mines']>0,
            winter=group['rates']['winter'][2]<=spec['winterIncreasePointsMax'],
            shu=group['shu']['right']['rate']<=group['shu']['left']['rate']*spec['shuRateRelativeMax'],
            survival=group['rates']['loss'][2]<=spec['smallLossIncreasePointsMax'],
            high=high[1]<high[0],
            low=median(low)>=-spec['lowCasesMaxMedianDeclinePoints'])
    expand=ok and all(screen.values())
    prior.write(out/'screen.json',dict(technical=ok,expand=expand,tests=screen,stops=stops,
                high=high,low=low,total=group))
    prior.write(out/'pilot.json',pairs)
    (out/'exceptions.csv.gz').write_bytes(gzip.compress(changes.getvalue().encode(),mtime=0))
    print('technical',ok,'screen',screen,'expand',expand)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
