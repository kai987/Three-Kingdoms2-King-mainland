"""Recompute 19 from raw dated frames, credit ledgers and freight events. No game imports."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import sys

sys.path.insert(0,'tools/grain-flow')
import report_flow as flow
from report_flow import prior, prev, READ, BASE, KEYS, SEEDS, END, output, merge

DOC = Path('docs/verification/grain-security')
PLAN = json.loads((DOC/'plan.json').read_text())
ARMS = PLAN['arms']
assert (SEEDS,END,prior.STAGE)==(PLAN['seeds'],PLAN['turns'],PLAN['stage'])
assert PLAN['input']==str(flow.DOC/'plan.json')


def diagnosis(folder,seed,key,control):
    root=folder/str(seed)
    trace=json.loads((root/(key+'.json')).read_text())
    replay=prior.compare.read(root/'5'/(key+'.json.gz'),5,key,END)
    assert replay=={k:v for k,v in control.items() if k!='counters'} and trace['save']==replay['save']
    result=Counter()
    for values in trace['rows']:
        row=dict(zip(trace['fields'],values,strict=True))
        if row['unpaid']:
            asset='both' if row['lackGold'] and row['lackGrain'] else ('gold' if row['lackGold'] else 'grain')
            result[asset]+=row['unpaid']
        if row['turn']==END+1:
            result['debt']+=row['debt']
    return result


def observe(root,arm,seed,key,doc,orders):
    totals=flow.freight(root,arm,seed,key,doc,orders)
    book=json.loads((root/arm/str(seed)/'flow'/(key+'.json')).read_text())
    if root==flow.DOC/'raw':
        return totals,book
    for r in book['rows']:
        assert r.get('payAid',0)==r.get('paySent',0)<=r.get('payCost',0)
        assert r.get('debtAid',0)==r.get('debtSent',0)<=r.get('repaid',0)
        assert r.get('freightAid',0)==r.get('freightSent',0)==r.get('carrierGrant',0)<=r.get('freight',0)
    # Start is recorded after opening the next turn, arrival before opening it.
    early={r[1]:r[6] for r in book['orders'] if doc['rows'][r[0]-1][1] in (7,8)}
    received=sum(early.get(oid,0) for turn,oid,back,_ in book['deliveries']
                 if not back and doc['rows'][turn-1][1] in (7,8))
    assert len(early)==totals['earlyBooked'] and received==totals['earlyReceived']
    totals['earlyShipped']=sum(early.values())
    return totals,book


def dated(a,b,before,after):
    lines=flow.series_for(a,b,after)
    for side,book in ((1,before),(2,after)):
        borrowed=paid=0
        for i,r in enumerate(book['rows']):
            borrowed+=r.get('borrowed',0)
            paid+=r.get('repaid',0)
            values=lines[side][i]
            if side==1:
                values.extend([0]*5+[r['balance']])
            assert values[16]==borrowed-paid
            values.extend([borrowed,paid])
    return lines


def chart(series,cases,result):
    html=flow.chart(series,cases,result)
    html=html.replace('⑱','⑲').replace('⑰再改','⑱')
    html=html.replace('餘糧交易與冬季缺糧的五年變化','賒糧、工糧與官俸的五年變化')
    html=html.replace('糧市與冬賑 ·','儲糧與清償 ·')
    html=html.replace('<option value="10" selected>', '''<option value="16" selected>尚欠糧款（金）</option>
<option value="17">累計賒購（金）</option><option value="18">累計還款（金）</option><option value="10">''')
    html=html.replace("el('note').textContent=m===10?", """el('note').textContent=m>=16?
  '當旬末尚欠款為累計賒購減去實付還款。含接管城池的舊債，未扣銷本金。':m===10?""")
    return html.replace("y[t].slice(11)","y[t].slice(11,17)").replace('只計本次新增的例行糧運','只計例行糧運')


def targets(total,original,old):
    limits=PLAN['targets']
    f=total['flow']
    return dict(debt=f['balance']<=old['balance']*limits['maxDebtVsControl'],
                works=total['trial']['shortage']<=limits['maxRationShortage'],
                funding=total['audit']['mines']>0 and total['audit']['unfunded']<=limits['maxUnfunded'],
                early=f['earlyReceived']>=limits['minDeliveredBeforeSeptember'],
                winter=total['rates']['winter'][1]<=limits['maxWinterHungryPct'],
                pay=total['rates']['pay'][1]<=limits['maxUnpaidPer100'],
                small=total['rates']['loss'][2]<=limits['maxSmallLossIncreasePoints'],
                grain=abs(original['medianFinal']['grain'])<=limits['maxAbsoluteMedianGrainVsOriginalPct'])


def first_attempt(folder,out):
    """Do not turn the initial interrupted screens into matched economic samples."""
    data=[]
    for arm in ARMS[:-1]:
        for pair in PLAN['focus']:
            seed,key=pair.split('/')
            path=folder/arm/seed/'5'/(key+'.json.gz')
            if not path.exists():
                continue
            doc=prior.compare.read(path,5,key,END)
            n=len(doc['rows'])-1
            data.append([arm,seed,key,doc['status'],n,END-n,doc.get('reason',''),doc.get('save','')])
    if data:
        assert len(data)==15
        output(out/'initial.csv','arm seed key status turns unpaired reason save'.split(),data)


def carry_comparison(root,out):
    """Preserve stopped games, compare their prefixes, and check every full replay."""
    folder=root.parent/'before-carry'
    if not (folder/'started.txt').is_file():
        return
    data=[]
    for arm in ARMS:
        names=(folder/'started.txt').read_text().splitlines() if arm=='final' else PLAN['focus']
        for name in names:
            seed,key=name.split('/')
            file=Path(arm)/seed/'5'/(key+'.json.gz')
            old=prior.compare.read(folder/'raw'/file,5,key,END)
            new=prior.compare.read(root/file,5,key,END)
            n=len(old['rows'])-1
            assert old['rows']==new['rows'][:n+1]
            if old['status']=='complete':
                assert old==new
                for kind in ('audit','flow'):
                    rel=Path(arm)/seed/kind/(key+'.json')
                    assert (folder/'raw'/rel).read_bytes()==(root/rel).read_bytes()
            replay=folder/'replay'/file
            if replay.exists():
                assert old==prior.compare.read(replay,5,key,END)
            data.append([arm,seed,key,old['status'],n,END-n,old.get('reason',''),old.get('save',''),new['status'],new.get('save','')])
    output(out/'recheck.csv','arm seed key status turns unpaired reason save retry retrySave'.split(),data)


YEAR_FIELDS = ('cities arrears winterCities winterHungry goldDue goldMissing grainDue grainMissing '
               'borrowed repaid balance debtAid payGrain raised earlyReceived').split()


def accounts_by_year(doc,ledger):
    """Separate unpaid officer-turns from money or grain short at the actual pay date."""
    opening=0
    for year in range(1,6):
        end=year*36
        if end>=len(doc['rows']):
            break
        yearly=Counter()
        for i in range(end-35,end+1):
            _,month,_,realms=doc['rows'][i]
            cities,_,_,_,hungry,arrears=prior.compare.world(realms)[:6]
            yearly.update(cities=cities,arrears=arrears)
            if month in (12,1,2):
                yearly.update(winterCities=cities,winterHungry=hungry)
            yearly.update(doc['counters'][i])
            yearly.update({k:v for k,v in ledger['rows'][i].items() if k!='balance'})
        closing=ledger['rows'][end]['balance']
        assert opening+yearly['borrowed']-yearly['repaid']==closing
        yearly['balance']=opening=closing
        yield [year,*(yearly[k] for k in YEAR_FIELDS)]


def realm_pressure(before, after):
    """Check whether the direction survives restricting to dates when both realms held a city."""
    counts={}
    for x,y in zip(before['rows'][1:],after['rows'][1:]):
        if x[:3]!=y[:3]:
            continue
        winter=x[1] in (12,1,2)
        for realm in x[3].keys()|y[3].keys():
            both=realm in x[3] and realm in y[3]
            result=counts.setdefault(realm,[0]*16)
            for off,frame in ((0,x),(4,y)):
                if realm not in frame[3]:
                    continue
                v=frame[3][realm]
                for j,value in enumerate((v[0],v[5],v[0] if winter else 0,v[4] if winter else 0)):
                    result[off+j]+=value
                    if both:
                        result[off+8+j]+=value
    for k in sorted(counts):
        yield [k,*counts[k]]


def run(root,out):
    out.mkdir(parents=True,exist_ok=True)
    first_attempt(root.parent/'initial'/'raw',out)
    carry_comparison(root,out)
    series,focus={},{}
    current,historical,isolation,runs,rows,annual,orders=[],[],[],[],[],[],[]
    accounts,realms=[],[]
    changes=io.StringIO()
    writer=csv.writer(changes,lineterminator='\n')
    writer.writerow('seed pair scenario turn flag realm field control trial difference'.split())
    for seed in SEEDS:
        for key in KEYS:
            name=f'{seed}/{key}'
            docs=dict(original=READ(BASE,'baseline',seed,key),candidate=READ(flow.DOC/'raw','final',seed,key))
            indicators,ledgers={},{}
            indicators['candidate'],ledgers['candidate']=observe(flow.DOC/'raw','final',seed,key,docs['candidate'],[])
            if name in PLAN['focus']:
                focus[name]=diagnosis(root.parent/'diagnosis',seed,key,docs['candidate'])
            for arm in (ARMS if name in PLAN['focus'] else ['final']):
                docs[arm]=READ(root,arm,seed,key)
                indicators[arm],ledgers[arm]=observe(root,arm,seed,key,docs[arm],orders)
            for arm,doc in docs.items():
                runs.append([seed,key,arm,doc['status'],len(doc['rows'])-1,doc.get('save',''),doc.get('reason','')])
                for i,r in enumerate(doc.get('counters',[])):
                    assert r.get('paid',0)==r.get('covered',0)
                    if i<=36:
                        r.pop('shuCovered',None)
                        r.pop('shuMissing',None)
            annual.extend(prev.annual_rows(seed,key,docs))
            for arm in ('candidate','final'):
                for year in accounts_by_year(docs[arm],ledgers[arm]):
                    accounts.append([seed,key,arm,*year])

            def pair(left,right,step):
                a,b=docs[left],docs[right]
                case=prior.pair(key,seed,a,b,END,writer,step)
                case.update(shu=prev.measure(a,b),flow=indicators[right],before=indicators.get(left,{}))
                return case

            if name in PLAN['focus']:
                for first,second in zip(['candidate',*ARMS],ARMS):
                    isolation.append(pair(first,second,first+'-'+second))
            c=pair('candidate','final','full')
            h=pair('original','final','original-final')
            current.append(c)
            realms.extend([seed,key,*row] for row in realm_pressure(docs['candidate'],docs['final']))
            historical.append(h)
            if c['pairs']==END+1:
                series[name]=dated(docs['candidate'],docs['final'],ledgers['candidate'],ledgers['final'])
            rows.append([seed,key,c['pairs'],c['before']['balance'],c['flow']['balance'],
                  *(c['rates'].get('winter') or ['',''])[:2],*(c['rates'].get('arrears') or ['',''])[:2],
                  *c['loss'].get('180',['','','']),*(c['end'].get('change',{}).get(k,'') for k in prior.compare.STOCK),
                  h['end'].get('change',{}).get('grain',''),c['base']['shortage'],c['trial']['shortage'],
                  *(c['flow'][k] for k in ('raised','debtAid','payGrain','payCost','earlyReceived','freightAid')),
                  '|'.join(sorted(c['violations']))])
    assert len(runs)==len({tuple(r[:3]) for r in runs})==285
    assert len(current)==len(historical)==90 and len(isolation)==20
    stops=[r for r in runs if r[3]!='complete']
    checks=not stops and all(not (set(c['violations'])&{'opening','unpaired'})
                             for c in current+historical+isolation)
    total,original=merge(current),merge(historical)
    old=Counter()
    for c in current:
        old.update(c['before'])
    result=dict(technical=checks,stops=stops,total=total,original=original,before=old,
        bySeed={s:merge([c for c in current if c['seed']==s]) for s in SEEDS},
        originalBySeed={s:merge([c for c in historical if c['seed']==s]) for s in SEEDS},
        steps={s:merge([c for c in isolation if c['step']==s]) for s in sorted({c['step'] for c in isolation})})
    if checks:
        assert len(accounts)==2*len(current)*5
        for n,group in enumerate(('base','trial')):
            for i,field in enumerate(('cities','arrears','winterCities','winterHungry')):
                assert sum(r[3+4*n+i] for r in realms)==total[group][field]
        result['targets']=targets(total,original,old)
        (out.parent/'index.html').write_text(chart(series,current,result))
    result['eligible']=checks and all(result['targets'].values()) and not (total['failed'] or original['failed'])
    prior.write(out/'summary.json',result)
    prior.write(out/'cases.json',dict(full=current,steps=isolation,historical=historical))
    prior.write(out/'diagnosis.json',focus)
    prior.write(out/'scenarios.json',{k:merge([c for c in current if c['key']==k]) for k in KEYS})
    output(out/'orders.csv','arm seed scenario id start source target seller buyer grain escrow freight days status end'.split(),orders)
    output(out/'runs.csv',prev.FIELDS,runs)
    columns=[scope+'_'+field for scope in ('before','after','pairedBefore','pairedAfter')
             for field in ('cities','arrears','winterCities','winterHungry')]
    output(out/'realms.csv',['seed','scenario','realm',*columns],realms)
    output(out/'treasury.csv',['seed','scenario','arm','year',*YEAR_FIELDS],accounts)
    output(out/'annual.csv',('seed scenario year arm grain smallRealms smallCities smallGrain '
        'otherGrain shuPresent shuCityTurns shuArrears').split(),annual)
    output(out/'cases.csv',('seed scenario pairs debtBefore debtAfter winterBefore winterAfter arrearsBefore arrearsAfter '
        'initialSmall lostBefore lostAfter goldPct grainPct populationPct grainPctVsOriginal missingBefore missingAfter '
        'goodsRevenue debtAid payGrain payCost earlyReceived freightAid flags').split(),rows)
    (out/'exceptions.csv.gz').write_bytes(gzip.compress(changes.getvalue().encode(),mtime=0))
    print('integrity',checks,'passed targets',result.get('targets'),'eligible',result['eligible'])
    return not checks


if __name__=='__main__':
    sys.exit(run(Path(sys.argv[1]),Path(sys.argv[2])))
