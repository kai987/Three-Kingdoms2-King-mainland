"""Recompute acceptance from sealed actual command, ration, and warehouse streams.

Usage: python3 verify_v306.py RAW_DIR OUTPUT_DIR --protocol frozen-protocol.json
The verifier imports no game engine, forecaster, observer, or aggregate tables.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict, deque
import csv
from fractions import Fraction
import gzip
from hashlib import sha256
import json
from math import ceil
from pathlib import Path


def need(valid, where):
    if not valid:
        raise ValueError(where)


def integer(value):
    need(type(value) is int, value)
    return value


def checksum(path):
    with path.open('rb') as stream:
        return sha256(stream.read()).hexdigest()


def jsonl(path):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for line in stream:
            need(line.endswith('\n'), (path,'unsealed JSONL row'))
            yield json.loads(line)


def obligation(charge, credit, denominator, bag):
    need(all(type(n) is int and n >= 0 for n in (charge, credit, bag))
         and type(denominator) is int and 0 <= credit < denominator, 'ration domain')
    required = ceil(Fraction(max(0, charge-credit), denominator))
    paid = min(bag, required)
    left = credit + paid * denominator - charge
    return required, paid, max(0, -left), max(0, left)


def verify_meal(raw, event):
    key=(raw['commit'],raw['tick'],raw['unit_kind'],raw['unit'])
    charge = integer(raw['units']) * (1 if raw['weight'] is None else integer(raw['weight']))
    needed, paid, missing, credit = obligation(charge, raw['before_credit'], raw['divisor'], raw['bag_before'])
    need(charge==raw['charge'] and missing==raw['missing_scaled'] and raw['paid']==paid
         and raw['after_credit']==credit and raw['bag_after']==raw['bag_before']-paid, (key,'raw bag and credit'))
    need((event['required_grain'],event['paid_grain'],event['missing_grain'],event['unserved_scaled'],
          event['remaining_rations'],event['hunger_day'],event['source'],event['target'],event['route']) ==
         (needed,paid,needed-paid,missing,raw['bag_after'],bool(missing),raw['source'],raw['target'],raw['route'])
         and (missing>0 or not event['losses']) and raw['refill']==event['refill'], (key,'legacy meal linkage'))
    price = raw['price']
    if price is not None:
        need(price['first_meal']==raw['tick'] and price['published']<=raw['tick']
             and price['position']==raw['position_before']<price['stop']
             and raw['unit_kind']=='march' and not raw['on_road_order'], (key,'budget scope/date'))
        need(0<=price['weight']-price['basic']<=100_000, (key,'bounded optional weight'))
        if price['cumulative']:
            steps = price['cumulative']
            need(len(steps)==price['days'] and sorted(steps)==steps and
                 price['weight']==max(price['basic'],min(price['basic']+100_000,steps[-1])), (key,'meal profile'))
        need(raw['quoted_weight']>=price['weight'] and raw['quoted_weight']>=raw['mandatory'], (key,'budget blend'))
    if refill:=event['refill']:
        n=refill['actual_received_grain']
        need(0<=n<=refill['actual_allowed_refill']<=refill['requested_refill']
             and refill['warehouse_after']==refill['warehouse_before']-n>=0,(key,'refill bounds'))
        if raw['unit_kind']=='march':
            funds=(raw['bag_before']-n)*raw['divisor']+raw['before_credit']
            wanted=ceil(Fraction(max(0,raw['units']*raw['quoted_weight']-funds),raw['divisor']))
            need(refill['requested_refill']==wanted,(key,'quoted need was not supported by real balances'))
    return needed, paid, needed-paid


def verify_city(r):
    before, after = r['grain_before_settlement'], r['grain_after_settlement']
    due, paid, missing = (r[k] for k in ('required_grain','paid_grain','missing_grain'))
    need(r['resident_due']+r['garrison_due']==due and paid==min(due,before)
         and missing==due-paid and after==before-paid>=0, (r['city'],r['settlement_tick'],'city meal'))
    residents = (r['population']//100)*missing//(10*due)*100 if missing else 0
    reserves = r['reserve_troops']*missing//(10*due) if missing else 0
    # The signed original city event records active troop totals only. Flooring
    # per officer means those totals cannot yield exact active-garrison deaths.
    active_upper = r['active_garrison']*missing//(10*due) if missing else 0
    return dict(due=due, paid=paid, missing=missing, resident_losses=residents,
                reserve_losses=reserves, active_loss_upper=active_upper, shortages=int(missing>0))


def garrison_accounts(directory, run):
    if run['case']['family'] != 'natural':
        return None
    receipt=json.loads((directory/'city-purity.json').read_bytes())
    need(receipt['status']=='complete' and receipt['experiment']==directory.name
         and receipt['receipt_sha256']==checksum(directory/'execution.json'), (directory,'famine source'))
    keys=('action','state','turn','rng')
    for normal, quiet in zip(run['commands'], receipt['commands'], strict=True):
        need(all(normal[k]==quiet[k] for k in keys), (directory,normal['index'],'observation changed world'))
    rows=receipt['actual_garrison_debits']
    indexed={(row['tick'],row['city'],row['owner']):row for row in rows}
    need(len(indexed)==len(rows),(directory,'duplicate actual city loss'))
    return indexed


def verify_garrison(row, t):
    key=(row['settlement_tick'],row['city'],row['owner'])
    ratio=Fraction(t['missing'],10*t['due'])
    before,after = t['soldiers_before'],t['soldiers_after']
    expected={i:troops - int(troops*ratio) for i,troops in before.items()}
    reserve=t['reserves_before']-int(t['reserves_before']*ratio)
    lost=sum(before.values())-sum(after.values()) + t['reserves_before']-t['reserves_after']
    need((row['required_grain'],row['missing_grain'],row['active_garrison'],row['reserve_troops'])==
         (t['due'],t['missing'],sum(before.values()),t['reserves_before'])
         and expected==after and reserve==t['reserves_after'] and lost==t['loss'], (key,'exact garrison famine'))
    return lost


def lines_by_commit(rows, column):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row[column]].append(row)
    return grouped


def stable_row(row):
    return (row['owner'], tuple(sorted(p['id'] for p in row['people'])), row['source'],
            row['original_target'], tuple(row['path']), row['birth_turn'])


def audit(directory, case, mode, protocol_sha):
    run=json.loads((directory/'execution.json').read_bytes())
    need(run['status']=='complete' and run['case']==case and run['enabled']==(mode=='on')
         and run['protocol']['sha256']==protocol_sha, (directory,'completion identity'))
    for expected in ('rations.jsonl.gz','events.jsonl.gz','terminal.save.json.gz'):
        need(expected in run['files'], (directory,'file receipt',expected))
    for name,value in run['files'].items():
        need('/' not in name and checksum(directory/name)==value, (directory,'hash',name))
    end, start = case['end'], case['start']
    expected = list(range(start+1,end+1))
    need(run['complete']==end and [c['index'] for c in run['commands']]==list(range(1,end+1)),
         (directory,'committed commands'))
    if case['seed']==2026:
        known = end if mode=='off' else start
        need(all(bool(c['legacy']) == (c['index']<=known) for c in run['commands']),
             (directory,'historical exact-prefix coverage'))
    famine=garrison_accounts(directory, run)
    legacy=lines_by_commit(jsonl(directory/'events.jsonl.gz'),'commit')
    precision=lines_by_commit(jsonl(directory/'rations.jsonl.gz'),'commit')
    need(list(legacy)==expected and list(precision)==expected,(directory,'missing or unordered command'))
    meals=[]; cities={}; market=Counter(); convoy_flows=Counter()
    arrivals=[]; starts=[]; assets=[]; last=0; posting=0; last_warehouse={}; open_requests={}
    counters=Counter(); stock_checks=0
    for command in expected:
        rows=legacy[command]
        data=precision[command]
        need(run['commands'][command-1]['diagnostic_rows']==len(data) and
             [r['order'] for r in data]==list(range(1,len(data)+1)), (directory,command,'unsealed measurement'))
        daily={}
        for row in data:
            if row['kind']=='daily_ration':
                key=(row['tick'],row['unit_kind'],row['unit'],row['source'],row['target'])
                need(key not in daily, (directory,command,'duplicate meal',key))
                daily[key]=row
        posts=defaultdict(deque)
        finished=0
        for row in rows:
            need(row['sequence']>last,(directory,command,'original order or duplicate'))
            last=row['sequence']
            kind=row['kind']
            if kind=='warehouse_posting':
                need(row['posting_seq']>posting,(directory,command,'posting sequence'))
                posting=row['posting_seq']
                resource=row['resource']
                key=(row['city'],resource)
                before, after, change = row['balance_before'],row['balance_after'],row['delta']
                arithmetic = (type(before) is str and type(after) is str and change is None) if resource=='ownership' else (
                    before+change==after>=0)
                need(arithmetic and last_warehouse.get(key,before)==before, (directory,command,'stock ledger',row))
                last_warehouse[key]=after
                stock_checks+=1
                if resource=='grain' and row['category']=='march_supply.advance_unit':
                    posts[(row.get('event_tick'),row['city'],row['owner'],before,after)].append(row['sequence'])
                if row['category']=='market_exchange':
                    market[resource]+=change
            elif kind=='unit_meal_settled':
                key=(row['tick'],row['unit_kind'],row['unit_id'],row['source'],row['target'])
                raw=daily.pop(key)
                needed,paid,missing=verify_meal(raw,row)
                row=dict(row, raw=raw)
                meals.append(row)
                if row['unit_kind']=='march' and (refill:=row['refill']) and refill['actual_received_grain']:
                    stock_key=(row['tick'],row['current_city'],row['owner'],
                               refill['warehouse_before'],refill['warehouse_after'])
                    need(posts[stock_key] and raw['after_legacy_sequence']>=posts[stock_key].popleft(),
                         (directory,command,'no legal matching city debit for army pickup',key))
                label=row['unit_kind']
                for k,v in dict(due=needed,paid=paid,missing=missing,losses=row['losses'],
                                hunger_days=int(row['hunger_day']),moving_days=int(raw['moved']>0),
                                raw_days=1).items():
                    counters[f'{label}_{k}']+=v
            elif kind=='city_meal_settled':
                settlement=verify_city(row)
                if famine is not None and settlement['missing']:
                    key=(row['settlement_tick'],row['city'],row['owner'])
                    need(key in famine,(directory,key,'missing exact troops'))
                    settlement['garrison_losses']=verify_garrison(row,famine.pop(key))
                ledger=cities.setdefault(row['city'],dict(totals=Counter(),owners=set(),low=None))
                ledger['totals'].update(settlement)
                ledger['owners'].add(row['owner'])
                low=ledger['low']
                ledger['low']=min(low,row['grain_after_settlement']) if low is not None else row['grain_after_settlement']
            elif kind=='road_march_transition' and row['action']=='departed':
                starts.append(row)
            elif kind=='road_march_transition' and row['action']!='departed':
                arrivals.append(row)
            elif kind=='battle_settled':
                counters['battles']+=1
            elif kind=='book_spend':
                need(row['before']-row['after']==row['amount'],(directory,command,'order book debit'))
                counters['order_books']+=row['amount']
                counters['order_books_'+row['action']]+=row['amount']
            elif kind=='cargo_posting':
                # Preserve loading/unloading separate from actual ration deductions.
                op=row['operation']
                for resource in ('gold','grain','reserves'):
                    convoy_flows[f'{op}_{resource}']+=row['after'][resource]-row['before'][resource]
            elif kind=='command_assets':
                assets=row['units']
            elif kind=='military_request_opened':
                need(row['episode'] not in open_requests, (directory,'duplicate open request',row['episode']))
                open_requests[row['episode']]=row
            elif kind=='military_request_closed':
                open_requests.pop(row['episode'],None)
            elif kind=='committed_command':
                finished+=1
            elif kind=='warehouse_error':
                raise ValueError((directory,'audit mismatch',row))
        need(not daily and finished==1,(directory,command,'missing actual row or commit',len(daily),finished))
    need(not famine, (directory,'unpaired actual city loss',famine))
    counters['departures']=len(starts)
    counters['markets_net_grain']=market['grain']
    counters['markets_net_gold']=market['gold']
    chain={}
    ends=set()
    for r in meals:
        if r['unit_kind']!='march':
            continue
        key=(r['unit_id'],r['raw']['start_tick'],r['source'],r['target'])
        if r['unit_status']!='outbound' or key in ends:
            continue
        still = chain.get(key,0)+1 if not r['raw']['moved'] else 0
        chain[key]=still
        counters['stalled_outbound_days']+=int(still>=5)
        if r['reached_route_endpoint']:
            ends.add(key)
    counters['outbound_completed']=len(ends)
    counters['stock_postings_verified']=stock_checks
    counters['open_marches']=sum(x['unit_kind']=='march' for x in assets)
    counters['open_convoys']=sum(x['unit_kind']=='convoy' for x in assets)
    counters['open_observer_requests_in_window']=len(open_requests)
    return dict(run=run,meals=meals,cities=cities,starts=starts,arrivals=arrivals,assets=assets,
                counts=counters, legacy=legacy, market=market, convoy_flows=convoy_flows, open_requests=open_requests)


def find_local(data, case):
    form = case['formation']
    old = case['segment']
    candidates=[r for r in data['starts'] if (r['owner'],r['source'],r['original_target'],r['path'],
                   [p['id'] for p in r['people']]) ==
                   (form['owner'],form['source'],form['target'],form['path'],form['officers'])]
    need(len(candidates)==1,(case['id'],'original formation exact count',len(candidates)))
    departure=candidates[0]
    suffix=[r for r in data['meals'] if r['unit_kind']=='march' and r['unit_id']==departure['unit_id']]
    outward=[r for r in suffix if r['source']==form['source'] and r['target']==form['target']]
    first=next(i for i,r in enumerate(outward) if r['current_city']==old['node'])
    segment = outward[first:]
    need(segment[-1]['reached_route_endpoint'],(case['id'],'physical terminal before boundary'))
    receipt=segment[0]['refill']
    debits=[r for r in data['legacy'][departure['commit']] if r['kind']=='warehouse_posting'
            and r['category']=='travel._queue_march' and r['city']==form['source']
            and r['owner']==form['owner'] and r['delta']==-departure['bag'] and r['sequence']<departure['sequence']]
    need(bool(debits),(case['id'],'no real departure debit'))
    route=[r['delta'] for r in debits]
    stops={c:{'missing':data['cities'][c]['totals']['missing'],'low':data['cities'][c]['low']} for c in form['path'][:-1]}
    return dict(unit=departure['unit_id'], initial=departure['bag'], departure=departure['tick'],
                node=old['node'], first=segment[0]['tick'], arrival=segment[-1]['tick'],
                budget=segment[0]['raw']['price'], refill=receipt['actual_received_grain'] if receipt else 0,
                warehouse_before=receipt['warehouse_before'] if receipt else None,
                warehouse_after=receipt['warehouse_after'] if receipt else None,
                due=sum(r['required_grain'] for r in segment), paid=sum(r['paid_grain'] for r in segment),
                missing=sum(r['missing_grain'] for r in segment), losses=sum(r['losses'] for r in segment),
                days=len(segment), bag_after=segment[-1]['raw']['bag_after'],
                credit_after=segment[-1]['raw']['after_credit'],
                next_journeys=[r for r in data['arrivals'] if r['unit_id']==departure['unit_id']],
                open_assets=[r for r in data['assets'] if r['unit_kind']=='march' and r['unit_id']==departure['unit_id']],
                settlements=stops, departure_postings=len(route),
                daily=[{k:r[k] for k in ('commit','tick','required_grain','paid_grain','missing_grain','losses','raw')}
                       for r in suffix])


def compare_exposure(old, new):
    before = Counter(map(stable_row,old['starts']))
    after = Counter(map(stable_row,new['starts']))
    all_keys=before.keys()|after.keys()
    return dict(paired=sum(before[k]==after[k]==1 for k in all_keys),
                old_only=sum(before[k] for k in before.keys()-after.keys()),
                new_only=sum(after[k] for k in after.keys()-before.keys()),
                ambiguous=sum(before[k]+after[k] for k in all_keys if before[k]>1 or after[k]>1))


def compare_natural(old,new):
    keys=sorted(set(old['counts'])|set(new['counts']))
    compared={k:[old['counts'][k],new['counts'][k]] for k in keys}
    blockers=[]; city_rows = []
    for key in ('march_missing','march_losses','convoy_missing','convoy_losses','stalled_outbound_days'):
        if new['counts'][key]>old['counts'][key]:
            blockers.append(key)
    for key in ('departures','march_moving_days','outbound_completed','battles'):
        if new['counts'][key]<old['counts'][key]:
            blockers.append(key)
    old_live=set(old['run']['surviving_factions'])
    new_live=set(new['run']['surviving_factions'])
    if old_live-new_live:
        blockers.append('faction_survival')
    for city in sorted(old['cities'].keys()|new['cities'].keys()):
        a,b=old['cities'].get(city),new['cities'].get(city)
        row=dict(city=city, old_present=a is not None,new_present=b is not None)
        t=('due','paid','missing','resident_losses','reserve_losses','garrison_losses','active_loss_upper','shortages')
        pairs={k:[a['totals'][k] if a else None,b['totals'][k] if b else None] for k in t}
        if not a or not b:
            if (a or b)['totals']['missing']:
                blockers.append('city_exposure:'+city)
        elif any(right>left for key,(left,right) in pairs.items()
                 if key in ('missing','resident_losses','garrison_losses')):
            blockers.append('city:'+city)
        row.update(pairs, old_min=a['low'] if a else None, new_min=b['low'] if b else None,
                   owners_before=sorted(a['owners']) if a else None,owners_after=sorted(b['owners']) if b else None)
        city_rows.append(row)
    improved=any(new['counts'][key]<old['counts'][key] for key in ('march_missing','march_losses'))
    first_world=new['run']['first_world']
    first_rng=new['run']['first_rng']
    if new['run']['case']['seed']!=2026:
        for before, after in zip(old['run']['commands'],new['run']['commands'],strict=True):
            if before['rng']!=after['rng'] and first_rng is None:
                first_rng=before['index']
        # Seed 3 has no historical receipt. Off versus on raw event identities
        # identify business divergence without counting version metadata.
        first_world=next((i for i in old['legacy'] if old['legacy'][i]!=new['legacy'][i]),None)
    return dict(metrics=compared, blockers=blockers, improved=improved, exposures=compare_exposure(old,new),
                no_longer_active=sorted(old_live-new_live), new_active=sorted(new_live-old_live),
                first_world=first_world, first_rng=first_rng, cities=city_rows,
                markets=[dict(x['market']) for x in (old,new)], convoy_flows=[dict(x['convoy_flows']) for x in (old,new)],
                open_duties=[x['assets'] for x in (old,new)], open_requests=[x['open_requests'] for x in (old,new)])


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--protocol',type=Path,required=True)
    parser.add_argument('--only-local',action='store_true')
    args=parser.parse_args()
    frozen=json.loads(args.protocol.read_bytes())
    protocol_sha=checksum(args.protocol)
    args.output.mkdir(parents=True,exist_ok=True)
    payload=dict(local={},natural={},runtime={},limits=dict(
        active_city_hunger_losses='exact garrison replay for all natural arms, verified against every command world and RNG',
        city_losses='exact residents, exact combined active and reserve garrison deaths, raw city-total upper bound separately'))
    complete_cases=[]
    for key,case in frozen['cases'].items():
        if case['family']=='natural' and args.only_local:
            continue
        old,new=[audit(args.raw/(key+'-'+mode),case,mode,protocol_sha) for mode in ('off','on')]
        complete_cases.extend([key+'-off',key+'-on'])
        for mode,data in zip(('off','on'),(old,new)):
            run=data['run']
            payload['runtime'][key+'-'+mode]=dict(commands=run['complete'],legacy_original=run['original_events'],
                exact_prefix=run['prefix'],duration=run['duration'],identity=run['runtime'],
                meals=len(data['meals']),postings=data['counts']['stock_postings_verified'])
        if case['family']=='local':
            a,b=find_local(old,case),find_local(new,case)
            control=case['segment']
            need((a['missing'],a['losses'],a['arrival']) ==
                 (control['control_missing'],control['control_losses'],control['control_last_meal']), (key,'control'))
            need(old['run']['prefix']['boundary']==new['run']['prefix']['boundary'],(key,'common committed start'))
            payload['local'][key]=[a,b]
        else:
            payload['natural'][key]=compare_natural(old,new)
    payload['completed']=complete_cases
    payload['local_pass']=all(
        a['missing']>=b['missing'] and a['losses']>=b['losses'] and
        all(b['settlements'][city]['missing']<=r['missing'] for city,r in a['settlements'].items())
        for a,b in payload['local'].values()) and any(
        a['missing']>b['missing'] or a['losses']>b['losses'] for a,b in payload['local'].values())
    payload['natural_pass']=(all(not r['blockers'] for r in payload['natural'].values()) and
                             any(r['improved'] for r in payload['natural'].values())) if not args.only_local else None
    (args.output/'independent-results.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    with (args.output/'local-pairs.csv').open('w',encoding='utf8',newline='') as dest:
        keys=('unit','initial','refill','departure','first','arrival','due','paid','missing','losses','days',
              'warehouse_before','warehouse_after','bag_after','credit_after')
        writer=csv.DictWriter(dest,fieldnames=('formation','rule',*keys))
        writer.writeheader()
        for key, arms in payload['local'].items():
            for mode,row in zip(('off','on'),arms):
                writer.writerow(dict(formation=key,rule=mode,**{k:row[k] for k in keys}))
    if not args.only_local:
        with (args.output/'natural-pairs.csv').open('w',encoding='utf8',newline='') as dest:
            writer=csv.writer(dest)
            writer.writerow(('pair','measurement','off','on'))
            for key,result in payload['natural'].items():
                writer.writerows((key,metric,*values) for metric,values in result['metrics'].items())
        with (args.output/'natural-city-meals.csv').open('w',encoding='utf8',newline='') as dest:
            writer=csv.writer(dest)
            writer.writerow(('pair','city','off_demand','on_demand','off_paid','on_paid','off_missing','on_missing',
                             'off_resident_losses','on_resident_losses','off_reserve_losses','on_reserve_losses',
                             'off_garrison_losses','on_garrison_losses',
                             'off_active_loss_upper','on_active_loss_upper','off_minimum','on_minimum'))
            writer.writerows((key,row['city'],*row['due'],*row['paid'],*row['missing'],*row['resident_losses'],
                              *row['reserve_losses'],*row['garrison_losses'],*row['active_loss_upper'],row['old_min'],row['new_min'])
                             for key,data in payload['natural'].items() for row in data['cities'])
    print('verified',len(complete_cases),'arms')


if __name__=='__main__':
    main()
