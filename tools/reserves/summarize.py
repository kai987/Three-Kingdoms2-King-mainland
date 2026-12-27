"""Recompute both comparisons from frozen observer frames. No engine imports."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, 'tools/fiscal')
import report as prior

DOC = Path('docs/verification/reserves')
PLAN = json.loads((DOC/'plan.json').read_text())
BASE = prior.DOC/'raw'
READ = prior.read
KEYS, SEEDS, END = prior.KEYS, prior.SEEDS, prior.END
assert END == 180 and len(KEYS)==30 and len(SEEDS)==3
FIELDS = 'seed scenario arm status turns saveSHA256 reason'.split()


def output(path, header, rows):
    with path.open('w', newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def ledger(doc, start=37, end=180):
    rows = doc['rows'][start:end+1]
    shu = [frame[3]['shu'] for frame in rows if 'shu' in frame[3]]
    return Counter(cityTurns=sum(r[0] for r in shu), officerTurns=sum(r[5] for r in shu),
                   present=len(shu), absent=len(rows)-len(shu))


def rate(row):
    return 100*row['officerTurns']/row['cityTurns'] if row['cityTurns'] else None


def measure(a,b):
    x,y = ledger(a),ledger(b)
    both = [i for i in range(37,min(181,len(a['rows']),len(b['rows'])))
            if 'shu' in a['rows'][i][3] and 'shu' in b['rows'][i][3]]
    result = dict(left=x,right=y)
    for key,doc in (('pairedLeft',a),('pairedRight',b)):
        result[key] = Counter(cityTurns=sum(doc['rows'][i][3]['shu'][0] for i in both),
                              officerTurns=sum(doc['rows'][i][3]['shu'][5] for i in both),present=len(both))
    return result


def aggregate(cases):
    data = prior.combine(cases)
    data['shu'] = {}
    for group in ('left','right','pairedLeft','pairedRight'):
        record = Counter()
        for case in cases:
            record.update(case['shu'][group])
        data['shu'][group] = dict(record,rate=rate(record))
    return data


def described(doc):
    return dict(years=[ledger(doc,36*n+1,36*n+36) for n in range(5)],
                unpaid=ledger(doc), shortage=sum(sum(r[12] for r in f[3].values()) for f in doc['rows'][1:]),
                final=prior.compare.world(doc['rows'][-1][3]),counts=prior.totals(doc,END))


def annual_rows(seed, key, docs):
    """Keep the initial one/two-city cohort fixed, including after territorial changes."""
    opening = docs['original']['rows'][0][3]
    small = {k for k, r in opening.items() if r[0] in (1, 2)}
    for arm in ('original','candidate','final'):
        doc = docs[arm]
        for turn in range(36, min(len(doc['rows']), END+1), 36):
            owners = doc['rows'][turn][3]
            small_towns = [r for k,r in owners.items() if k in small]
            total = sum(r[2] for r in owners.values())
            grain = sum(r[2] for r in small_towns)
            other = sum(r[2] for k,r in owners.items() if k not in small)
            assert grain+other == total
            shu = ledger(doc, turn-35, turn)
            yield [seed,key,turn//36,arm,total,len(small_towns),
                   sum(r[0] for r in small_towns),grain,other,
                   shu['present'],shu['cityTurns'],shu['officerTurns']]


def frames(a,b):
    lines = prior.curves(a,b)
    for doc,points in zip((a,b),lines[1:]):
        arrears = delayed = present = 0
        for i,(_,_,_,realms) in enumerate(doc['rows']):
            if i>36 and 'shu' in realms:
                arrears += realms['shu'][5]
                present += 1
            if i:
                delayed += sum(v[12] for v in realms.values())
            points[i].extend([arrears,delayed,present])
    return lines


def chart(series, cases, summary):
    template = Path('tools/fiscal/chart.html').read_text()
    template = template.replace('⑰改','NEWLABEL').replace('⑰','⑰改').replace('NEWLABEL','⑰再改')
    template = template.replace('留俸、施政與小勢力的五年變化','工程、協餉與官倉的五年變化')
    template = template.replace('賦役與小勢力 ·','工程與協餉 ·')
    template = template.replace('<option value="3">總人口</option>', '''<option value="3">總人口</option>
<option value="7">第二年起蜀漢累積欠俸人次</option><option value="8">累積缺工人旬</option>''')
    template = template.replace('dec=m>=4?2:0','dec=m>=4&&m<=6?2:0')
    template = template.replace("el('note').textContent=m===6?", """el('note').textContent=m===7?
  '從第 37 旬起有城的旬數 '+x[t][9]+' → '+y[t][9]+'。沒有城池時不再累加。':
  m===8?'自開局起每旬未排足人手的合計。':m===6?""")
    data = dict(series=series,keys=KEYS,seeds=SEEDS,summary=summary['total'],bySeed=summary['bySeed'],
                cases={f"{c['seed']}/{c['key']}":c['violations'] for c in cases})
    return template.replace('/*DATA*/',json.dumps(data,separators=(',',':')))


def run(root,out):
    out.mkdir(exist_ok=True,parents=True)
    series, focus = {}, {}
    current, historical, isolation, runs, rows = [], [], [], [], []
    annual = []
    changes = io.StringIO()
    writer = csv.writer(changes,lineterminator='\n')
    writer.writerow('seed pair scenario turn flag realm field control trial difference'.split())
    for seed in SEEDS:
        for key in KEYS:
            name = f'{seed}/{key}'
            docs = dict(original=READ(BASE,'baseline',seed,key),candidate=READ(BASE,'candidate',seed,key))
            for arm in (PLAN['arms'] if name in PLAN['isolation'] else ['final']):
                docs[arm] = READ(root,arm,seed,key)
            for arm,doc in docs.items():
                runs.append([seed,key,arm,doc['status'],len(doc['rows'])-1,doc.get('save',''),doc.get('reason','')])
                if arm not in ('original','candidate'):
                    for i,r in enumerate(doc['counters']):
                        assert r.get('paid',0)==r.get('covered',0)
                        # Audit starts at internal turn 37, which is frame 36.
                        # Use only the 48 monthly receipts in frames 37..180.
                        if i <= 36:
                            r.pop('shuCovered',None)
                            r.pop('shuMissing',None)
            if name in PLAN['diagnosis']:
                focus[name] = {arm:described(doc) for arm,doc in docs.items()}
            annual.extend(annual_rows(seed,key,docs))
            def pair(left,right,step):
                a,b=docs[left],docs[right]
                p=prior.pair(key,seed,a,b,END,writer,step)
                p['shu']=measure(a,b)
                return p
            if name in PLAN['isolation']:
                for first,second in zip(['candidate',*PLAN['arms']],PLAN['arms']):
                    isolation.append(pair(first,second,first+'-'+second))
            c=pair('candidate','final','full')
            h=pair('original','final','original-final')
            current.append(c)
            historical.append(h)
            if c['pairs']==181:
                series[name]=frames(docs['candidate'],docs['final'])
            x,y=c['shu']['left'],c['shu']['right']
            rows.append([seed,key,c['pairs'],c['base']['shortage'],c['trial']['shortage'],
                x['cityTurns'],x['officerTurns'],y['cityTurns'],y['officerTurns'],rate(x),rate(y),
                *(c['rates'].get('arrears') or ['',''])[:2],*(c['rates'].get('winter') or ['',''])[:2],
                *c['loss'].get('180',['','','']),*(c['end'].get('change',{}).get(k,'') for k in prior.compare.STOCK),
                h['end'].get('change',{}).get('grain',''),'|'.join(sorted(c['violations']))])
    assert len(runs)==len({tuple(r[:3]) for r in runs})==278
    assert len(current)==len(historical)==90 and len(isolation)==12
    stops=[r for r in runs if r[3]!='complete']
    checks=not stops and all(not (set(c['violations'])&{'opening','unpaired'})
                             for c in current+historical+isolation)
    merged,original = aggregate(current),aggregate(historical)
    result=dict(technical=checks,stops=stops,total=merged,original=original,
                bySeed={s:aggregate([c for c in current if c['seed']==s]) for s in SEEDS},
                steps={s:aggregate([c for c in isolation if c['step']==s]) for s in sorted({c['step'] for c in isolation})})
    if checks:
        target = PLAN['targets']
        shu = merged['shu']
        result['targets']=dict(
            crews=merged['trial']['shortage']<=target['laborShortMax'],
            funded=merged['audit']['mines']>0 and merged['audit']['unfunded']<=target['unfundedMax'],
            shu=shu['right']['rate']<=target['shuArrearsPer100AfterYear1RelativeMax']*shu['left']['rate'],
            grain=abs(original['medianFinal']['grain'])<=target['medianFinalGrainAbsPctVsOriginalMax'],
            winter=merged['rates']['winter'][2]<=target['winterIncreasePointsMax'],
            survival=merged['rates']['loss'][2]<=target['smallLossIncreasePointsMax'])
        (out.parent/'index.html').write_text(chart(series,current,result))
    result['eligible']=checks and all(result['targets'].values()) and not (merged['failed'] or original['failed'])
    prior.write(out/'summary.json',result)
    prior.write(out/'cases.json',dict(full=current,steps=isolation,historical=historical))
    prior.write(out/'focus.json',focus)
    prior.write(out/'scenarios.json',{k:aggregate([c for c in current if c['key']==k]) for k in KEYS})
    output(out/'runs.csv',FIELDS,runs)
    output(out/'annual.csv',('seed scenario year arm grain smallRealms smallCities smallGrain '
        'otherGrain shuPresent shuCityTurns shuArrears').split(),annual)
    output(out/'cases.csv',('seed scenario pairs missingLaborBefore missingLaborAfter shuCityTurnsBefore '
        'shuArrearsBefore shuCityTurnsAfter shuArrearsAfter shuRateBefore shuRateAfter arrearsBefore '
        'arrearsAfter winterBefore winterAfter initialSmall lostBefore lostAfter goldPct grainPct '
        'populationPct grainPctVsOriginal flags').split(),rows)
    (out/'exceptions.csv.gz').write_bytes(gzip.compress(changes.getvalue().encode(),mtime=0))
    print('integrity',checks,'passed targets',result.get('targets'),'eligible',result['eligible'])
    return not checks


if __name__=='__main__':
    sys.exit(run(Path(sys.argv[1]),Path(sys.argv[2])))
