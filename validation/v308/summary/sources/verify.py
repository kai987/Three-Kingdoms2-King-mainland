"""Recompute the compact tables from stock postings, receipts, meals and saves."""
import base64
import csv
import gzip
import hashlib
import json
from pathlib import Path
import zlib

root=Path(__file__).resolve().parents[2]
raw=root/'raw'

def read(p):
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())

def digest(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def domain(path):
    envelope=read(path)
    assert envelope['checksum']==digest({k:v for k,v in envelope.items() if k!='checksum'})
    return json.loads(zlib.decompress(base64.b64decode(envelope['deflate'])))

def table(name,rows):
    with (root/'summary/data'/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

rows=[]
costs=[]
for source in ('fuling','cangwu','wei'):
    py=raw/'python/paired'/source
    rust=raw/'rust/paired'/source
    assert digest(domain(py/'opening.json.gz'))==digest(domain(rust/'opening.json.gz'))
    fixture=read(py/'fixture.json')
    owner,target=fixture['owner'],fixture['target']
    for mode in ('scheduled','ordered'):
        for ver in (0,3043,308):
            d=rust/f'{mode}-{ver}'
            mirror=py/d.name
            events=read(d/'events.json.gz')
            assert events==read(mirror/'events.json.gz')
            for name in ('mid.json.gz','terminal.json.gz'):
                assert digest(domain(d/name))==digest(domain(mirror/name))
            initial=domain(rust/'opening.json.gz')['extension']
            assert initial['ai_logistics_strategy_version']==212 and initial['transport_capacity']['features']['double_dispatch']
            assert initial['transport_coordination_rules_version']==30412
            assert 'personnel_reservation_rules_version' not in initial
            meals=[r for r in events if r['event']=='city_meal_settled' and r['city']==target]
            assert len(meals)==12
            for r in meals:
                assert r['paid_grain']+r['missing_grain']==r['required_grain']
                assert r['grain_before_settlement']-r['grain_after_settlement']==r['paid_grain']
            receipt=return_day=officer=None
            if mode=='ordered' and ver:
                postings=[r['entry'] for r in events if r.get('stream')=='wharf' and r['event']=='grain' and r['chain']==1]
                assert [r['serial'] for r in postings]==list(range(1,len(postings)+1))
                balances={}
                for post in postings:
                    a,b,q=post['source'],post['target'],post['grain']
                    balances.setdefault(a,0);balances.setdefault(b,0)
                    assert [balances[a],balances[b]]==post['before']
                    balances[a]+=q if a=='input' else -q
                    balances[b]+=q
                    assert [balances[a],balances[b]]==post['after'] and min(balances.values())>=0
                    if post['city_delta']:
                        city,start,final=post['city_delta']
                        assert final-start==(-q if a=='input' else q)
                end,=[r for r in events if r.get('stream')=='wharf' and r['event']=='terminal' and r['chain']==1]
                assert end['receipt']['city']==source and end['books']==3
                assert all(q==balances.get(k,0) for k,q in end['balances'].items())
                assert balances['input']==sum(n for k,n in balances.items() if k!='input')
                receipt,return_day,officer=end['actual_arrival'],end['receipt']['tick'],end['person']
                delivered=balances['delivery']
            elif mode=='ordered':
                delivery,=[r for r in events if r.get('stream')=='convoy' and r['event']=='delivery' and r['id']==1]
                end,=[r for r in events if r.get('stream')=='convoy' and r['event']=='terminal' and r['id']==1]
                receipt,return_day,officer=(delivery['turn']-1)*10,end['end_tick'],end['received_officers'][0]
                delivered=delivery['cargo']['grain']
                assert end['city']==source and end['cargo_receipt']['cargo_delivered']==delivered
            else:
                delivered=None
            if mode=='ordered':
                channel='wharf' if ver else 'convoy'
                dispatch,=[r for r in events if r.get('stream')==channel and r['event']=='departure' and r.get('chain',r.get('id'))==1]
                costs.append(dict(source=source,target=target,version=ver,
                    cargo=dispatch['quote']['requested'] if ver else dispatch['cargo']['grain'],
                    departure_bag=dispatch['quote']['rations'] if ver else dispatch['rations'],
                    delivery=delivered,books=end['books'] if ver else dispatch['command_books'],
                    escort_days=return_day,first_reusable_turn=end['reusable_turn'],
                    route_loss=end['balances']['route_loss'] if ver else end['cargo_receipt']['cargo_route_loss'],
                    weather_loss=end['balances']['weather_loss'] if ver else end['cargo_receipt']['cargo_weather_loss'],
                    consumed=end['balances']['meals'] if ver else end['rations']['consumed'],
                    return_or_onward_refill=0 if ver else end['rations']['received'],
                    officer=officer,arrival_tick=receipt,actual_return_tick=return_day))
            close=events[-1]
            assert close['restored_turns']==11 and close['world']==digest(domain(d/'terminal.json.gz'))
            rows.append(dict(source=source,target=target,mode=mode,version=ver,opening_sha=digest(domain(py/'opening.json.gz')),
                meals=len(meals),due=sum(r['required_grain'] for r in meals),paid=sum(r['paid_grain'] for r in meals),
                missing=sum(r['missing_grain'] for r in meals),first_delivery_day=receipt,first_grain=delivered,
                first_return_day=return_day,first_escort=officer,
                additional_granary_departures_turn_1=sum(r['event']=='dispatch' and r.get('channel')=='granary' and r.get('turn')==1 for r in events),
                open_wharves=len(close['open_wharves']),open_convoys=len(close['open_convoys']),final_hash=close['world']))
table('corridors.csv',rows)
table('first-shipment-costs.csv',costs)
natural=[]
ref=raw/'natural-0'
for ver in (0,3043,308):
    p=raw/f'natural-{ver}'
    assert domain(p/'opening.json.gz')==domain(ref/'opening.json.gz')
    events=read(p/'events.json.gz')
    for source,target in (('fuling','badong'),('cangwu','nanhai'),('wei','dongjun')):
        meals=[r for r in events if r['event']=='city_meal_settled' and r['city']==target]
        natural.append(dict(version=ver,source=source,target=target,turns=len(meals),
            due=sum(r['required_grain'] for r in meals),paid=sum(r['paid_grain'] for r in meals),
            wharf_dispatches=sum(r['event']=='ai_committed' and r['source']==source and r['target']==target for r in events),
            wharf_entry_outcomes=json.dumps([r['outcome'] for r in events if r['event']=='ai_route' and r['source']==source and r['target']==target])))
table('natural.csv',natural)
edges=read(raw/'rust/capture-and-return/checks.json')
assert edges==read(raw/'python/capture-and-return/checks.json')
assert edges['capture']['in_custody'] and edges['capture']['balance']['delivery']==0
assert edges['capture']['reopened_return']['city']=='fuling'
print('18 matched service cases across backends, 36 natural observer turns and mixed-order/ownership checks verified')
