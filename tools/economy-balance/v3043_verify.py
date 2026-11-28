"""Verify V3043 evidence from the archived records alone (Python 3.11+)."""
from argparse import ArgumentParser
import base64
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import zlib

from v3042_verify import Relay, events, sha

LIMIT = 100_000_000
FIELD = 'transport_infrastructure_rules_version'
POOL = 'transport_infrastructure'
RESOURCES = ('grain', 'gold')
WINTER = (11,12,1,2,3)


def check(condition, detail):
    if not condition:
        raise ValueError(str(detail))


def content_hash(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),
                             allow_nan=False).encode()).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def read_save(path, case=None):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        envelope=json.load(stream)
    checksum=envelope.pop('checksum')
    check(content_hash(envelope)==checksum and envelope['format']=='three-kingdoms-remake-save',path)
    if envelope['version']==3:
        decoder=zlib.decompressobj()
        raw=decoder.decompress(base64.b64decode(envelope['deflate'],validate=True),32*1024*1024+1)
        check(len(raw)<=32*1024*1024 and decoder.eof and not decoder.unused_data, path)
        state=json.loads(raw)
        header=envelope['state']
        check(all(state[key]==value for key,value in header.items() if key!='extension') and
              all(state['extension'][key]==value for key,value in header['extension'].items()), path)
    else:
        check(envelope['version']==2,path)
        state=envelope['state']
    if case:
        check(envelope['scenario']=='mainland'+case['scenario'] and state['seed']==case['seed'],path)
    return state,checksum,envelope['catalog_sha256']


def safe_path(root, key):
    path=PurePosixPath(key)
    check(not path.is_absolute() and '..' not in path.parts and path.parts, key)
    return root.joinpath(*path.parts)


def check_files(root,manifest):
    check(manifest,'Empty file index')
    for name,expected in manifest.items():
        path=safe_path(root,name)
        check(path.is_file() and sha(path)==expected,path)
    return len(manifest)


def percent(numerator,denominator):
    return 100*numerator/denominator if denominator else None


def city_accounts(state):
    return {city:{'ownership':row['owner'], **{k:row[k] for k in RESOURCES}}
            for city,row in state['cities'].items()}


def book_receipts(path):
    ledger={}
    latest={}
    for row in events(path):
        owner=(row['turn'],row['owner'])
        ordinal=row['ordinal']
        prior=latest.get(owner)
        check(ordinal==(prior['ordinal']+1 if prior else 1) and
              row['before']-row['amount']==row['after']>=0 and row['amount']>0,
              ('command books',row))
        if prior:
            check(prior['after']==row['before'], ('book balance',row))
        ledger[(*owner,ordinal)]=row
        latest[owner]=row
    return ledger


def parse_occupancy(row, maximum):
    present=set()
    counts=Counter()
    convoys=row['wharves']+row['convoys']
    for unit in convoys+row['marches']:
        people=unit['officers']
        check(len(set(people))==len(people) and not present.intersection(people),('officer overlap',row['turn'],unit))
        present.update(people)
    for unit in convoys:
        counts[(unit['source'],unit['owner'] if maximum==2 else None)]+=1
    check(max(counts.values(),default=0)<=maximum,('active slots',row['turn'],counts))


class MilitaryRequests:
    """Fold actual receipts into first request identities and preserve cancellation."""

    def __init__(self,start_month):
        self.month=start_month
        self.requests={}
        self.receipts=[]

    def record(self,row):
        kind=row['kind']
        key=row['episode']
        tick=row['tick']
        if kind=='military_request_opened':
            check(key not in self.requests and row['required']>0 and row['deadline']>=tick,row)
            winter=(self.month-1+max(0,tick-1)//30)%12+1 in WINTER
            self.requests[key]=dict(episode=key,army=row['army'],owner=row['owner'],opened=tick,
                original_deadline=row['deadline'],current_deadline=row['deadline'],requested_grain=row['required'],
                remaining=row['required'],credited=0,timely=0,timely_original=0,late=0,
                receipts=0,closed=None,winter=winter,status=None,convoys=[])
            return
        episode=self.requests[key]
        check(episode['closed'] is None and episode['owner']==row['owner'] and episode['army']==row['army'],row)
        if kind=='military_request_updated':
            new=max(0,row['required']-episode['remaining']) if row['required'] is not None else 0
            check(new==row['additional'],row)
            episode['requested_grain']+=new
            episode['remaining']+=new
            episode['current_deadline']=row['deadline']
        elif kind=='military_receipt':
            credit=min(row['actual'],episode['remaining'])
            check(credit==row['credited'] and row['actual']>=0,row)
            episode['remaining']-=credit
            episode['credited']+=credit
            episode['receipts']+=1
            timely=tick<=episode['current_deadline']
            original=tick<=episode['original_deadline']
            episode['timely_original']+=credit*original
            episode['timely']+=credit*timely
            episode['late']+=credit*(not timely)
            self.receipts.append(dict(row,receipt=f"{key}:{episode['receipts']}",winter=episode['winter'],
                                      timely=timely,original_timely=original))
        elif kind=='military_request_closed':
            check(episode['remaining']==row['unmet'],row)
            episode.update(closed=tick,status=row['status'])

    def summary(self,through,raw_orders,active):
        values=Counter()
        def add(episode):
            check(episode['closed'] is not None and episode['requested_grain']==
                  episode['credited']+episode['remaining'], episode)
            if episode['winter']:
                cancelled=episode['remaining'] if episode['status']=='cancelled_no_longer_needed' else 0
                values.update(winter_requests=1,requested_grain=episode['requested_grain'],
                    timely_received_grain=episode['timely'],timely_at_original_deadline=episode['timely_original'],
                    late_received_grain=episode['late'],cancelled_grain=cancelled,
                    unresolved_grain=episode['remaining']-cancelled)
        for episode in self.requests.values():
            add(episode)
        orders=[]
        for ident, records in raw_orders.items():
            first=next((r for r in records if r['event']=='transport_departed'),None)
            if not first:
                continue
            winter=first['month'] in WINTER
            deadline=first['original_eta'] or first['first_arrival_turn']
            delivered=[r for r in records if r['event']=='transport_arrived' and r['grain']>0]
            check(len(delivered)<=1,('duplicate military convoy receipt',ident))
            mature=deadline<=through+1
            timely=any(r['turn']<=deadline for r in delivered)
            received=sum(r['grain'] for r in delivered)
            cancelled=not delivered and ident not in active and any(
                r['event']=='transport_returned' or r['reason'] in ('army_supplied','rendezvous_expired') for r in records)
            orders.append(dict(convoy=ident,army=first['army'],owner=first['owner'],winter=winter,deadline=deadline,
                               matured=mature,timely=timely,received=received,cancelled=cancelled))
            if winter:
                values.update(matured_orders=mature,timely_positive_receipt_orders=mature and timely,
                              late_orders=mature and bool(delivered) and not timely,
                              no_receipt_orders=mature and not delivered, cancelled_orders=cancelled,
                              pending_orders=not mature and not delivered)
        values=dict.fromkeys(('winter_requests','requested_grain','timely_received_grain','timely_at_original_deadline',
                              'late_received_grain','cancelled_grain','unresolved_grain','matured_orders',
                              'timely_positive_receipt_orders','late_orders','no_receipt_orders','cancelled_orders',
                              'pending_orders'),0) | dict(values)
        values.update(timely_grain_rate=percent(values['timely_received_grain'],values['requested_grain']),
                      original_deadline_grain_rate=percent(values['timely_at_original_deadline'],values['requested_grain']),
                      timely_order_rate=percent(values['timely_positive_receipt_orders'],values['matured_orders']))
        return values,orders


class Warehouse:
    def __init__(self,opening):
        self.accounts=city_accounts(opening)
        self.entries=0
        self.commands=0
        self.resource_rows=Counter()
        self.consumption={}
        self.facility={}
        self.orders=defaultdict(list)
        self.military=MilitaryRequests(opening['month'])
        self.turn=opening['turn']

    def record(self,row,maximum):
        kind=row['kind']
        if kind=='warehouse_error':
            raise ValueError(row)
        if kind=='committed_command':
            check(row['seq']==self.commands+1 and row['postings']==self.entries and
                  row['from_turn']==self.turn and row['turn']==self.turn+1,row)
            self.commands+=1
            self.turn=row['turn']
            parse_occupancy(row,maximum)
        elif kind=='warehouse_posting':
            check(row['posting_seq']==self.entries+1 and row['command_seq']==self.commands+1 and
                  row['turn']==self.turn,row)
            self.entries+=1
            field=row['resource']
            key=row['city']
            before,after=row['balance_before'],row['balance_after']
            if key not in self.accounts:
                check(field=='ownership' and row['category']=='city_created' and before is None,row)
                self.accounts[key]=dict(ownership=None,grain=0,gold=0)
            city=self.accounts[key]
            check(city[field]==before and city['ownership']==row['owner'],('discontinuous city account',row,city))
            if field in RESOURCES:
                check(type(after) is int and 0<=after<=LIMIT and before+row['delta']==after,row)
            else:
                check(field=='ownership' and row['delta'] is None and isinstance(after,str),row)
            city[field]=after
            self.resource_rows[field]+=1
            if row['category']=='city_consumption':
                tag=(key,row['event_tick'])
                check(tag not in self.consumption,row)
                self.consumption[tag]=row
            if 'chain_posting' in row:
                tag=row['chain'],row['chain_posting']
                check(tag not in self.facility,row)
                self.facility[tag]=row
        elif kind=='army_convoy':
            self.orders[row['convoy']].append(row)
        elif kind.startswith(('military_request_', 'military_receipt')):
            self.military.record(row)


def actual_consumption(path,warehouse):
    totals=Counter()
    active={}
    identities=set()
    for row in events(path):
        kind=row['event']
        if kind in ('city_meal_settled','unit_meal_settled'):
            due,paid,missing=(row[field+'_grain'] for field in ('required','paid','missing'))
            check(0<=paid<=due and paid+missing==due,row)
        if kind=='city_meal_settled':
            city,tick=row['city'],row['settlement_tick']
            key=city,tick
            before,after=row['grain_before_settlement'],row['grain_after_settlement']
            posting=warehouse.consumption.pop(key,None)
            check(key not in identities and before-after==paid and due==row['resident_due']+row['garrison_due'] and
                  (not posting if paid==0 else posting is not None and
                   (posting['balance_before'],posting['balance_after'],posting['owner'])==(before,after,row['owner'])),row)
            totals.update(city_food_required=due,city_food_paid=paid,city_food_missing=missing,
                          shortage_city_turns=int(missing>0),resident_due=row['resident_due'],
                          garrison_due=row['garrison_due'])
            old=active.get(city)
            streak=(old[2]+1 if old and old[:2]==(row['owner'],tick-10) else 1) if missing else 0
            active[city]=(row['owner'],tick,streak)
            totals['longest_city_shortage_streak']=max(totals['longest_city_shortage_streak'],streak)
            totals['maximum_single_city_food_gap']=max(totals['maximum_single_city_food_gap'],missing)
            identities.add(key)
        elif kind=='unit_meal_settled':
            label=row['unit_kind']
            key=label,row['unit_id'],row['tick']
            check(key not in identities,row)
            totals.update({f'{label}_food_required':due,f'{label}_food_paid':paid,f'{label}_food_missing':missing,
                           f'{label}_hunger_days':int(row['hunger_day']),f'{label}_hunger_losses':row['losses']})
            if label=='march' and row['refill']:
                totals.update(transit_requested=row['refill']['requested_refill'],
                              transit_received=row['refill']['actual_received_grain'])
            identities.add(key)
        elif kind=='battle_settled':
            key='battle',row['record']['details']['battle_id']
            check(key not in identities,row)
            identities.add(key)
            totals.update(battles=1,battle_troops_lost=row['record']['details']['lost'])
        elif kind=='ai_sortie':
            totals.update(ai_sorties=1)
        elif kind=='forecast_requote':
            totals.update(requotes_observed=1)
    check(not warehouse.consumption,('unmatched city debits',len(warehouse.consumption)))
    return totals


def facility_accounts(path, opening, terminal, warehouse, books, maximum):
    origins={}
    chains={}
    counts=Counter()
    decisions={}
    entries={}
    routes={}
    visits=Counter()
    confirmed=set()
    receipts=set()
    paid=set()
    roles={}
    captured=Counter()
    unclaimed=Counter()
    affected=set()
    compare_days=[]
    nodes=opening['extension'].get(POOL,{}).get('nodes',{})
    owners={site:row['owner'] for site,row in nodes.items()}
    check(all(not row['lots'] for row in nodes.values()),'Formal opening has pre-existing warehouse lots')
    captured.update({site:row['seized'] for site,row in nodes.items()})
    unclaimed.update({site:row['unclaimed'] for site,row in nodes.items()})
    storage=None
    for row in events(path):
        kind=row['event']
        visits[kind]+=1
        if kind=='ai_entry':
            key=(row['turn'],row['owner'])
            check(key not in entries,row)
            entries[key]=row
            counts['faction_turn:'+row['outcome']]+=1
            if row['version']:
                counts['city_turn:outside_corridors']+=row['holdings']-len(row['covered_targets'])
            continue
        if kind in ('ai_route','choice','ai_committed','quote_limits'):
            key=row['turn'],row['owner'],row['target'],row['source'],row['route']
            if kind in ('ai_route','choice'):
                check(key not in routes,row)
                routes[key]=row
            if kind=='choice':
                counts['quote_attempts']+=1
                counts['bids_formed']+=int('net' in row['relay'])
                counts['bid:'+row['reason']]+=1
                counts['selections']+=int(row['selected'])
                deadline=row['original_deadline']
                check(row['demand_id']==[row['owner'],row['target'],deadline],row)
                positive=[(ahead,n) for ahead,n in row['remaining'] if n>0]
                check(positive and row['tick']+positive[0][0]*10==deadline and
                      positive[0][1]==row['required'],row)
                demand=tuple(row['demand_id'])
                decisions.setdefault(demand,[]).append(row['tick'])
            elif kind=='ai_committed':
                check(key in routes and routes[key].get('selected'), row)
                confirmed.add(row['chain'])
            elif kind=='quote_limits':
                counts['quote_limit:'+row['reason']]+=1
            else:
                counts['route:'+row['outcome']]+=1
            continue
        if kind=='ownership':
            site=row['site']
            check(owners[site]==row['old_owner'] and captured[site]==row['seized'] and
                  unclaimed[site]==row['unclaimed_to_seized'],row)
            captured[site]+=unclaimed[site]
            unclaimed[site]=0
            owners[site]=row['owner']
            continue
        if 'chain' not in row:
            continue
        ident=row['chain']
        relay=chains.setdefault(ident,Relay())
        relay.record(row)
        if kind in ('departure','book'):
            city=row.get('city',row.get('location'))
            key=(row['turn'],row['owner'],row['book_ordinal'])
            book=books[key]
            check(key not in paid and book['city']==city and book['command']=='dispatch_transport' and
                  book['amount']==row.get('amount',row.get('books')),row)
            paid.add(key)
        if kind=='departure':
            quote=row['quote']
            source=quote['source']
            key=row['turn'],source
            check(key not in origins and row['dispatch_count']==1 and row['active_slots']<=maximum,row)
            origins[key]=ident
            person=row['person']
            check(person not in roles,row)
            roles[person]=ident
            storage=row['storage_capacity']
            for site,bank in row['banks'].items():
                check(owners[site]==row['owner'] and bank['stock']<=storage and
                      bank['reserved']+bank['seized']+bank['unclaimed']<=storage,row)
            check(relay.balances['input']==quote['requested']+quote['rations'],row)
        elif kind=='grain':
            entry=row['entry']
            delta=entry['city_delta']
            if delta:
                posting=warehouse.facility.pop((ident,entry['serial']),None)
                check(posting is not None and [posting[k] for k in ('city','balance_before','balance_after')]==delta and
                      posting['event_tick']==entry['tick'],row)
            if entry['kind'] in ('seizure','release_stock'):
                site=relay.departure['quote']['banks'][int(entry['source'][-1])]
                (captured if entry['kind']=='seizure' else unclaimed)[site]+=entry['grain']
            if entry['kind']=='unload':
                site=relay.departure['quote']['banks'][int(entry['target'][-1])]
                live=captured[site]+unclaimed[site]+sum(
                    item.balances[f"bank{item.departure['quote']['banks'].index(site)}"]
                    for item in chains.values() if item.departure and
                    site in item.departure['quote']['banks'])
                check(live<=storage,row)
        elif kind=='meal':
            check(row['required']==row['paid']+row['missing'],row)
            counts['relay_hunger_days']+=int(row['missing']>0)
            counts['relay_hunger_losses']+=row['troops_lost']
        elif kind=='delivery' and row['grain']>0:
            key=(ident,row['receipt_serial'])
            check(key not in receipts and row['receipt_serial']==relay.serial,row)
            receipts.add(key)
        elif kind=='terminal':
            check(roles.pop(row['person'])==ident,row)
            receipt=row['receipt']
            if receipt['city'] is not None:
                compare_days.append((row['tick'],(row['reusable_turn']-1)*10))
        if kind in ('cancel','deadline_cancel','wait'):
            affected.add(ident)
    check(not warehouse.facility,('unmatched facility city postings', warehouse.facility))
    check(confirmed=={k for k,trip in chains.items() if trip.departure} and
          counts['selections']==len(confirmed),('selection and commit',confirmed,counts))
    check(len(routes)==sum(len(row['covered_targets']) for row in entries.values() if row['version']),
          ('corridor diagnostics do not exhaust the evaluated targets',len(routes),len(entries)))
    for entry_key,entry in entries.items():
        if entry['version']:
            evaluated={k[2] for k in routes if k[:2]==entry_key}
            check(evaluated==set(entry['covered_targets']),entry)
    waits={key:len(set(ticks)) for key,ticks in decisions.items()}
    counts.update(faction_entries=len(entries),corridor_candidates=len(routes),original_deadlines=len(decisions),
                  demand_rechecks=sum(n-1 for n in waits.values()),chains=len(chains),confirmed=len(confirmed),
                  terminal_returns=len(compare_days),chains_with_wait_or_cancel=len(affected),sampled_out=0)
    final=terminal['extension'].get(POOL,{})
    active={int(k):v for k,v in final.get('jobs',{}).items()}
    for ident,relay in chains.items():
        terminal_row=relay.terminal
        if terminal_row is None:
            check(ident in active and active[ident]['serial']==relay.serial and
                  all(active[ident]['balances'][k]==relay.balances[k] for k in active[ident]['balances']),ident)
        else:
            check(ident not in active,ident)
        costs=relay.summary()
        counts.update(relay_received=costs['delivery'],relay_timely=costs['timely_grain'],
            relay_books=costs['command_books'],relay_invested=costs['input'],
            relay_open=int(costs['open']),relay_throughput=costs['wharf_throughput'])
    check(set(active)==set(roles.values()),('open wharf escrows',active.keys(),roles))
    for site,node in final.get('nodes',{}).items():
        check((owners[site],captured[site],unclaimed[site])==(node['owner'],node['seized'],node['unclaimed']),site)
        rebuilt={}
        for ident,job in active.items():
            if site in job['banks']:
                account=f"bank{job['banks'].index(site)}"
                lots=[[lot,amount] for lot,(where,amount) in chains[ident].lots.items() if where==account]
                if lots:
                    rebuilt[str(ident)]=lots
        check(rebuilt==node['lots'],(site,rebuilt,node['lots']))
    return counts,origins


def ordinary_dispatches(path, origins, maximum):
    totals=Counter()
    by_turn=set(origins)
    launches=set()
    for row in events(path):
        if row['event']=='departure':
            key=row['turn'],row['source']
            check(key not in by_turn and row['dispatch_count']==1 and row['active']<=maximum,row)
            check(row['id'] not in launches and len(set(row['officers']))==len(row['officers']),row)
            by_turn.add(key)
            launches.add(row['id'])
            totals['convoy_departures']+=1
        elif row['event']=='delivery':
            totals['ordinary_delivered_grain']+=row['cargo']['grain']
    return totals


def outcome(starts,ends):
    a=Counter(row['owner'] for row in starts['cities'].values() if row['owner']!='neutral')
    b=Counter(row['owner'] for row in ends['cities'].values() if row['owner']!='neutral')
    small={owner for owner,n in a.items() if n<=3}
    surviving=len(small & b.keys())
    return dict(final_gold=sum(row['gold'] for row in ends['cities'].values()),
                final_grain=sum(row['grain'] for row in ends['cities'].values()),
                final_population=sum(row['population'] for row in ends['extension']['city_development']['cities'].values()),
                final_active_troops=sum(p['troops'] for p in ends['officers'].values()
                                        if p['alive'] and p['faction_id'] in b),
                small_factions=len(small),surviving_small_factions=surviving,
                small_faction_survival_rate=percent(surviving,len(small)))


def normalized(state):
    ext={k:v for k,v in state['extension'].items() if k not in (FIELD,POOL)}
    return content_hash(dict(state,extension=ext))


def verify_run(root,meta):
    spec=meta['case']
    check(meta['full_ledger'] and meta['failure'] is None and meta['outcome'] in ('complete','natural_end'),spec)
    base=safe_path(root,meta['id'])
    verify_count=check_files(base,meta['sha256'])
    path=safe_path(root,meta['path'])
    check(path.is_relative_to(base),path)
    before,_,catalog=read_save(path/'opening-save.json.gz',spec)
    after,checksum,end_catalog=read_save(path/'terminal-save.json.gz',spec)
    check(catalog==end_catalog and normalized(before)==meta['opening']['domain_sha256'] and
          normalized(after)==meta['closing']['domain_sha256'] and after['rng']==meta['closing']['rng'] and
          checksum==meta['terminal_checksum'],meta['id'])
    check(before['turn']==1 and after['turn']-1==meta['completed_turns'],meta['id'])
    backend=read_json(path/'run-v3041.json')['result']
    maximum=2 if spec['group'].startswith('C') else 1
    warehouse=Warehouse(before)
    for row in events(path/'events.jsonl.gz'):
        warehouse.record(row,maximum)
    check(warehouse.commands==meta['completed_turns'] and warehouse.accounts==city_accounts(after),
          ('city ledger does not close',meta['id']))
    actual=actual_consumption(base/'actual.jsonl.gz',warehouse)
    for key,value in backend['observed_actual_grain'].items():
        check(actual.get(key,0)==value,(meta['id'],key,actual.get(key,0),value))
    books=book_receipts(base/'books.jsonl.gz')
    relay,origins=facility_accounts(base/'facility.jsonl.gz',before,after,warehouse,books,maximum)
    direct=ordinary_dispatches(path/'capacity.jsonl.gz',origins,maximum)
    totals,army_orders=warehouse.military.summary(meta['completed_turns'],warehouse.orders,
        {row['id'] for row in after['extension']['logistics']['convoys']})
    with (path/'supply-episodes-weather-aware.csv').open(newline='',encoding='utf-8') as source:
        episodes=list(csv.DictReader(source))
    check(len(episodes)==len(warehouse.military.requests),meta['id'])
    for row in episodes:
        raw=warehouse.military.requests[row['supply_episode_id']]
        expected=(raw['requested_grain'],raw['timely'],raw['late'],raw['remaining'],raw['status'])
        observed=(int(row['original_required_grain'])+int(row['additional_required_grain']),
                  int(row['timely_delivered_grain']),int(row['late_delivered_grain']),
                  int(row['remaining_unmet_grain']),row['terminal_status'])
        check(expected==observed,('military totals disagree',expected,observed,meta['id'],row))
    user_stats=outcome(before,after)
    check(warehouse.entries==backend['warehouse_audit']['posting_rows'] and
          warehouse.commands==backend['warehouse_audit']['audited_commands'] and
          backend['warehouse_audit']['city_resource_mismatches']==0,meta['id'])
    fields=['ai_sorties','battles','battle_troops_lost','shortage_city_turns','city_food_missing',
            'march_food_missing','march_hunger_days','march_hunger_losses','convoy_hunger_losses']
    metrics=dict.fromkeys(fields,0)|dict(actual)|totals|dict(relay)|dict(direct)|user_stats
    metrics.update(relay_received=relay['relay_received'],relay_timely=relay['relay_timely'],
                   relay_books=relay['relay_books'],mean_turn_cpu=backend['performance']['mean_turn_cpu_seconds'],
                   p95_turn_cpu=backend['performance']['p95_turn_cpu_seconds'])
    summary=dict(spec,id=meta['id'],completed_turns=meta['completed_turns'],final_checksum=checksum,
                 bytes_verified=verify_count,city_grain_rows=warehouse.resource_rows['grain'],
                 city_gold_rows=warehouse.resource_rows['gold'],ownership_rows=warehouse.resource_rows['ownership'],
                 cities_closed=len(warehouse.accounts),book_receipts=len(books),**metrics)
    return summary,dict(requests=list(warehouse.military.requests.values()),
                        receipts=warehouse.military.receipts,orders=army_orders)


def compare(scores, protocol):
    indexed={(s['scenario'],s['seed'],s['strategy'],s['group']):s for s in scores}
    main=protocol['economics']
    thresholds={key:('percent',main['negative_ratio_pct']) for key in main['warning_metrics']['20_percent']}
    thresholds.update({key:('percentage_points',main['military_rate_percentage_points'])
                       for key in main['warning_metrics']['5_percentage_points']})
    thresholds.update({key:('percentage_points',main['survival_percentage_points'])
                       for key in main['warning_metrics']['10_percentage_points']})
    thresholds['mean_turn_cpu']=('percent',main['mean_cpu_ratio_pct'])
    fields=set(thresholds)|{'city_food_required','city_food_paid','resident_due','garrison_due','requested_grain',
        'timely_received_grain','timely_at_original_deadline','cancelled_grain','late_received_grain',
        'matured_orders','timely_positive_receipt_orders','final_grain','final_gold','final_population',
        'final_active_troops','convoy_departures','relay_received','relay_timely','relay_books',
        'longest_city_shortage_streak','ai_sorties','battles','p95_turn_cpu'}
    pairs,alerts=[],[]
    for case in sorted({k[:3] for k in indexed}):
        for left,right in protocol['pairs']:
            a,b=indexed.get((*case,left)),indexed.get((*case,right))
            if a is None or b is None:
                continue
            comparable=a['completed_turns']==b['completed_turns']
            for key in sorted(fields):
                old,new=a.get(key),b.get(key)
                delta=new-old if comparable and old is not None and new is not None else None
                relative=percent(delta,old) if delta is not None else None
                row=dict(scenario=case[0],seed=case[1],strategy=case[2],baseline=left,candidate=right,
                         metric=key,before=old,after=new,delta=delta,relative_pct=relative,matched=comparable)
                pairs.append(row)
                if key not in thresholds or delta is None:
                    continue
                kind,value=thresholds[key]
                if (kind=='percentage_points' and delta<value or kind=='percent' and
                        (relative is not None and relative>value or old==0 and delta>0)):
                    alerts.append(dict(row,unit='zero_baseline' if old==0 and kind=='percent' else kind,
                                       threshold=value))
    return pairs,alerts


def csv_file(path,rows,*,headers=()):
    path.parent.mkdir(parents=True,exist_ok=True)
    columns=list(dict.fromkeys(key for row in rows for key in row)) or headers
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,columns,lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k:json.dumps(v,ensure_ascii=False,separators=(',',':'))
                             if isinstance(v,(dict,list)) else v for k,v in row.items()})


def verify(root,protocol,out):
    plan=read_json(root/'plan.json')
    cases=read_json(root/'completed.json')
    expected=protocol['matrix'] if plan['mode']=='matrix' else plan['cases']
    check(plan['cases']==expected and len(cases)==len(expected),'Incomplete frozen matrix')
    check(len({m['id'] for m in cases})==len(cases),'Repeated run identity')
    scores=[]
    lineage=[]
    ledgers=defaultdict(list)
    for meta in sorted(cases,key=lambda r:r['id']):
        check(meta['case'] in expected and meta['source']==plan['source'] and
              read_json(safe_path(root,meta['id'])/'identity.json')==meta,meta['id'])
        score,details=verify_run(root,meta)
        scores.append(score)
        lineage.append(dict(id=meta['id'],opening=meta['opening'],closing=meta['closing'],sha256=meta['sha256']))
        for key,rows in details.items():
            ledgers[key].extend(dict(run=meta['id'],**r) for r in rows)
    openings={}
    for score in lineage:
        match=score['id'].split('-',1)[1]
        actual=score['opening']['domain_sha256']
        pseudo=(score['id'][0],match)
        openings.setdefault(pseudo,actual)
        check(openings[pseudo]==actual,('different opening state',pseudo))
    pairs,alerts=compare(scores,protocol)
    csv_file(out/'data/scenario-scores.csv',scores)
    csv_file(out/'data/pairwise.csv',pairs)
    csv_file(out/'data/balance-alerts.csv',alerts,headers=('scenario','seed','strategy','baseline','candidate','metric'))
    for key,name in [('requests','military-grain-request-ledger'),('receipts','military-grain-receipt-ledger'),
                     ('orders','winter-order-ledger')]:
        csv_file(out/f'data/{name}.csv',ledgers[key],headers=('run',key))
    index=out/'checks/independent-recompute.json'
    index.parent.mkdir(parents=True,exist_ok=True)
    summary=dict(status='pass',mode=plan['mode'],planned=len(expected),recorded=len(scores),
                full_horizon=sum(s['completed_turns']==s['turns'] for s in scores),source=plan['source'],
                city_grain_rows=sum(s['city_grain_rows'] for s in scores),
                city_gold_rows=sum(s['city_gold_rows'] for s in scores),
                ownership_rows=sum(s['ownership_rows'] for s in scores),
                city_accounts=sum(s['cities_closed'] for s in scores),pairs=len({(
                    r['scenario'],r['seed'],r['strategy'],r['baseline'],r['candidate']) for r in pairs}),
                facility_arrived=sum(s['relay_received'] for s in scores),alerts=len(alerts),
                episode_rows=len(ledgers['requests']),receipt_rows=len(ledgers['receipts']),
                boundary='city grain and gold, facility custody, paid meals, original and updated winter deadlines')
    index.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))
    return summary


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('observations',type=Path)
    parser.add_argument('protocol',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    verify(args.observations,read_json(args.protocol),args.output)
