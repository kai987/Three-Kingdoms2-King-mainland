"""Independent reconstruction from dated snapshots, freight manifests and local receipts."""
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import sys

sys.path.insert(0,'tools/reserves')
import summarize as prev
from summarize import prior, READ, BASE, KEYS, SEEDS, END, output

DOC = Path('docs/verification/grain-flow')
PLAN = json.loads((DOC/'plan.json').read_text())
assert (SEEDS, END, prior.STAGE)==(PLAN['seeds'],PLAN['turns'],PLAN['stage'])
ARMS = PLAN['arms']


def diagnosis(folder,seed,key,control):
    root = folder/str(seed)
    trace = json.loads(gzip.decompress((root/(key+'.json.gz')).read_bytes()))
    replay = prior.compare.read(root/'5'/(key+'.json.gz'),5,key,END)
    assert replay=={k:v for k,v in control.items() if k!='counters'}
    assert trace['save']==control['save']
    gaps = [r for r in trace['rows'] if r[11] and r[1] in (12,1,2)]
    return dict(gaps=len(gaps),zeroCash=sum(r[6]==0 for r in gaps),
                sufficientMarket=sum(r[9]>=r[11] for r in gaps),cities=Counter(r[2] for r in gaps))


def work_check(root,seed,key,doc,totals):
    """Independently count failed shift prerequisites, without a treasury proxy."""
    folder=root.parent/'workers'/str(seed)
    replay=prior.compare.read(folder/'5'/(key+'.json.gz'),5,key,END)
    assert replay=={k:v for k,v in doc.items() if k!='counters'}
    detail=json.loads((folder/(key+'.json')).read_text())
    assert detail['save']==doc['save']
    for row in detail['records']:
        lost=0
        for job in row['jobs']:
            if not job['staffed']:
                reason='crew'
            elif job['grain']<job['required']:
                reason='rations'
            elif job['deposit']<job['full']:
                reason='wages'
            else:
                continue
            lost+=job['workers']
            totals['short_'+reason]+=job['workers']
        assert lost==row['shift']['short']
    assert totals['missedWork']==sum(totals['short_'+reason] for reason in ('crew','rations','wages'))


def freight(root,arm,seed,key,doc,manifest):
    data = json.loads((root/arm/str(seed)/'flow'/(key+'.json')).read_text())
    assert len(data['rows'])==len(doc['rows'])
    totals = Counter()
    debt = 0
    for row in data['rows']:
        assert all(type(v) is int and v>=0 for v in row.values())
        debt += row.get('borrowed',0)-row.get('repaid',0)
        assert debt==row['balance'], (arm,seed,key,row,debt)
        assert row.get('smallSold',0)<=row.get('sold',0)<=row.get('processed',0)
        totals.update(row)
    totals['balance']=debt
    if arm=='final':
        assert totals['missedWork']==sum(r[12] for frame in doc['rows'][1:] for r in frame[3].values())
        if totals['missedWork']:
            work_check(root,seed,key,doc,totals)
    orders = {r[1] for r in data['orders']}
    pending = set(data['pending'])
    arrived = {r[1]:r for r in data['deliveries']}
    assert len(orders)==len(data['orders']) and len(arrived)==len(data['deliveries'])
    assert len(pending)==len(data['pending']) and not pending.intersection(arrived)
    assert orders==pending|arrived.keys()
    cities,buyers=set(),set()
    for turn,oid,a,b,seller,buyer,grain,cash,fee,days in data['orders']:
        assert a!=b and (turn,a) not in cities and (turn,b) not in cities
        cities.update(((turn,a),(turn,b)))
        assert (turn,buyer) not in buyers
        buyers.add((turn,buyer))
        assert grain in (100,200,300) and 0<days<=60 and fee>=5
        kind = 'internal' if seller==buyer else 'external'
        assert (cash==0)==(seller==buyer)
        totals[kind+'Shipped']+=grain
        end = ''
        status = 'Pending'
        if oid in arrived:
            end,_,returned,escrow = arrived[oid]
            assert turn<=end and cash==escrow
            status = 'Returned' if returned else 'Delivered'
            if not returned:
                totals['exportIncome']+=cash
        totals[kind+status]+=grain
        totals[status.lower()]+=1
        manifest.append([arm,seed,key,oid,turn,a,b,seller,buyer,grain,cash,fee,days,status,end])
    for kind in ('internal','external'):
        assert totals[kind+'Shipped']==sum(totals[kind+s] for s in ('Delivered','Pending','Returned'))
    assert totals['sent']==totals['ordered']==totals['internalShipped']+totals['externalShipped']
    assert totals['internal']+totals['external']==len(orders)
    assert totals['freight']==sum(r[8] for r in data['orders'])
    return totals


def merge(rows):
    result = prev.aggregate(rows)
    result['flow']=Counter()
    for row in rows:
        result['flow'].update(row['flow'])
    return result


def chart(series,cases,result):
    html = prev.chart(series,cases,result)
    html = html.replace('⑰再改','⑱').replace('⑰改','⑰再改')
    html = html.replace('工程、協餉與官倉的五年變化','餘糧交易與冬季缺糧的五年變化')
    html = html.replace('工程與協餉 ·','糧市與冬賑 ·')
    html = html.replace('<option value="1">','<option value="10" selected>累積冬季缺糧城旬</option><option value="1">')
    html = html.replace("el('note').textContent=m===7?", """el('note').textContent=m===10?
  '十二月至二月，每旬結算後仍缺糧的城池，每城累計一次。':m===7?""")
    html = html.replace('<small id="issues"></small>', """<small id="issues"></small>
<h3>⑱ 糧食去向</h3>
<section><table><thead><tr><th>民間加工</th><th>小勢力本地售糧</th><th>送達</th><th>退回</th><th>仍在途</th><th>尚欠市糧款</th></tr></thead>
<tbody><tr id="flow"></tr></tbody></table></section>
<small>前四欄累計至所選旬末，在途量與尚欠金額取當旬餘額。商隊只計本次新增的例行糧運。</small>""")
    html = html.replace("el('stamp').textContent", """el('flow').innerHTML=y[t].slice(11).map((value,i)=>
    '<td>'+fmt(value,0)+(i===5?' 金':' 糧')+'</td>').join('');
 el('stamp').textContent""")
    return html


def series_for(before,after,flows):
    lines=prev.frames(before,after)
    for points,doc in zip(lines[1:],(before,after)):
        hungry=0
        for i,(_,month,_,owners) in enumerate(doc['rows']):
            if i and month in (12,1,2):
                hungry+=sum(r[4] for r in owners.values())
            points[i].append(hungry)
    # Dispatch happens after advancing the calendar. Delivery happens at the
    # end of an existing turn, before advancing. Keep the two clocks distinct.
    received=Counter()
    volume={r[1]:r[6] for r in flows['orders']}
    for turn,oid,back,_ in flows['deliveries']:
        received[turn,back]+=volume[oid]
    sent=done=returned=processed=small=0
    for i,record in enumerate(flows['rows']):
        sent+=record.get('ordered',0)
        done+=received[i,0]
        returned+=received[i,1]
        processed+=record.get('processed',0)
        small+=record.get('smallSold',0)
        left=sent-done-returned
        assert left>=0
        lines[2][i].extend([processed,small,done,returned,left,record['balance']])
    assert left==sum(volume[oid] for oid in flows['pending'])
    return lines


def targets(merged,original):
    limits = PLAN['targets']
    flow = merged['flow']
    # All projects use prepaid crews. The observer verifies deposits on every active mine
    # and the engine validates the civic account. Unstaffed or grain-starved shifts are separate.
    return dict(grain=abs(original['medianFinal']['grain'])<=limits['absoluteMedianGrainVsOriginalPct'],
                winter=merged['rates']['winter'][1]<=limits['winterHungryPct'],
                survival=merged['rates']['loss'][2]<=limits['maxSmallLossIncreasePoints'],
                funded=merged['audit']['mines']>0 and merged['audit']['unfunded']<=limits['maxUnfunded'],
                pay=merged['rates']['pay'][2]<=limits['maxUnpaidIncreasePer100'],
                labor=flow['short_wages']<=limits['maxShortageDueToWages'],
                circulation=not limits['smallSalesAndTransferRequired'] or
                    min(flow['internalDelivered'],flow['externalDelivered'],flow['smallSold'],flow['exportIncome'])>0)


def run(root,out):
    out.mkdir(exist_ok=True,parents=True)
    series,focus = {},{}
    current,historical,isolation,runs,rows,annual,orders = [],[],[],[],[],[],[]
    changes = io.StringIO()
    writer = csv.writer(changes,lineterminator='\n')
    writer.writerow('seed pair scenario turn flag realm field control trial difference'.split())
    for seed in SEEDS:
        for key in KEYS:
            name = f'{seed}/{key}'
            docs = dict(original=READ(BASE,'baseline',seed,key),candidate=READ(prev.DOC/'raw','final',seed,key))
            flow = {}
            if name in PLAN['focus']:
                focus[name]=diagnosis(root.parent/'diagnosis',seed,key,docs['candidate'])
            for arm in (ARMS if name in PLAN['focus'] else ['final']):
                docs[arm]=READ(root,arm,seed,key)
                flow[arm]=freight(root,arm,seed,key,docs[arm],orders)
            for arm,doc in docs.items():
                runs.append([seed,key,arm,doc['status'],len(doc['rows'])-1,doc.get('save',''),doc.get('reason','')])
                for i,r in enumerate(doc.get('counters',[])):
                    assert r.get('paid',0)==r.get('covered',0)
                    if i<=36:
                        r.pop('shuCovered',None)
                        r.pop('shuMissing',None)
            annual.extend(prev.annual_rows(seed,key,docs))

            def pair(left,right,step):
                a,b=docs[left],docs[right]
                p=prior.pair(key,seed,a,b,END,writer,step)
                p.update(shu=prev.measure(a,b),flow=flow[right])
                return p

            if name in PLAN['focus']:
                for first,second in zip(['candidate',*ARMS],ARMS):
                    isolation.append(pair(first,second,first+'-'+second))
            c=pair('candidate','final','full')
            h=pair('original','final','original-final')
            current.append(c)
            historical.append(h)
            if c['pairs']==END+1:
                flows=json.loads((root/'final'/str(seed)/'flow'/(key+'.json')).read_text())
                series[name]=series_for(docs['candidate'],docs['final'],flows)
            rows.append([seed,key,c['pairs'],*(c['rates'].get('winter') or ['',''])[:2],
                 *(c['rates'].get('arrears') or ['',''])[:2],*c['loss'].get('180',['','','']),
                 *(c['end'].get('change',{}).get(k,'') for k in prior.compare.STOCK),
                 h['end'].get('change',{}).get('grain',''),
                 *(flow['final'][k] for k in ('processed','smallSold','internalDelivered','externalDelivered','balance')),
                 '|'.join(sorted(c['violations']))])
    assert len(runs)==len({tuple(r[:3]) for r in runs})==278
    assert len(current)==len(historical)==90 and len(isolation)==12
    stops=[r for r in runs if r[3]!='complete']
    checks=not stops and all(not (set(c['violations'])&{'opening','unpaired'})
                             for c in current+historical+isolation)
    merged,original=merge(current),merge(historical)
    result=dict(technical=checks,stops=stops,total=merged,original=original,
        bySeed={s:merge([c for c in current if c['seed']==s]) for s in SEEDS},
        originalBySeed={s:merge([c for c in historical if c['seed']==s]) for s in SEEDS},
        steps={s:merge([c for c in isolation if c['step']==s]) for s in sorted({c['step'] for c in isolation})})
    if checks:
        result['targets']=targets(merged,original)
        (out.parent/'index.html').write_text(chart(series,current,result))
    result['eligible']=checks and all(result['targets'].values()) and not (merged['failed'] or original['failed'])
    prior.write(out/'summary.json',result)
    prior.write(out/'cases.json',dict(full=current,steps=isolation,historical=historical))
    prior.write(out/'diagnosis.json',focus)
    prior.write(out/'scenarios.json',{k:merge([c for c in current if c['key']==k]) for k in KEYS})
    output(out/'orders.csv','arm seed scenario id start source target seller buyer grain escrow freight days status end'.split(),orders)
    output(out/'runs.csv',prev.FIELDS,runs)
    output(out/'annual.csv',('seed scenario year arm grain smallRealms smallCities smallGrain '
        'otherGrain shuPresent shuCityTurns shuArrears').split(),annual)
    output(out/'cases.csv',('seed scenario pairs winterBefore winterAfter arrearsBefore arrearsAfter '
        'initialSmall lostBefore lostAfter goldPct grainPct populationPct grainPctVsOriginal processed '
        'smallSold internalDelivered externalDelivered balance flags').split(),rows)
    (out/'exceptions.csv.gz').write_bytes(gzip.compress(changes.getvalue().encode(),mtime=0))
    print('integrity',checks,'passed targets',result.get('targets'),'eligible',result['eligible'])
    return not checks


if __name__=='__main__':
    sys.exit(run(Path(sys.argv[1]),Path(sys.argv[2])))
