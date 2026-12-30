"""Verify V305 evidence from the archived records alone (Python 3.11+)."""
from argparse import ArgumentParser
import base64
from collections import Counter, defaultdict
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import zlib

def events(path):
    with gzip.open(path,'rt',encoding='utf-8') as stream:
        for line in stream:
            yield json.loads(line)


def sha(path):
    with path.open('rb') as stream:
        from hashlib import file_digest
        return file_digest(stream, 'sha256').hexdigest()

LIMIT = 100_000_000
FIELD = 'route_safety_rules_version'
POOL = 'route_safety'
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


def parse_occupancy(row, maximum):
    present=set()
    counts=Counter()
    convoys=row['convoys']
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
        self.orders=defaultdict(list)
        self.military=MilitaryRequests(opening['month'])
        self.turn=opening['turn']

    def record(self,row,maximum):
        kind=row['kind']
        if kind=='warehouse_error':
            raise ValueError(row)
        if kind=='committed_command':
            check(row['seq']==self.commands+1 and row['postings']==self.entries and
                  row['from_turn']==self.turn and self.turn<=row['turn']<=self.turn+1,row)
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
        elif kind=='army_convoy':
            self.orders[row['convoy']].append(row)
        elif kind.startswith(('military_request_', 'military_receipt')):
            self.military.record(row)


def actual_consumption(path,warehouse):
    totals=Counter()
    active={}
    identities=set()
    for row in events(path):
        kind=row['kind']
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
    ext={k:v for k,v in state['extension'].items() if k not in (FIELD,POOL,'route_safety_mode')}
    return content_hash(dict(state,extension=ext))


def csv_file(path,rows,*,headers=()):
    path.parent.mkdir(parents=True,exist_ok=True)
    columns=list(dict.fromkeys(key for row in rows for key in row)) or headers
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,columns,lineterminator='\n')
        writer.writeheader()
        for row in rows:
            writer.writerow({k:json.dumps(v,ensure_ascii=False,separators=(',',':'))
                             if isinstance(v,(dict,list)) else v for k,v in row.items()})



class RoadLedger:
    """Validate road debits, movements, bookings and receipts from independent logs."""

    def __init__(self,before,focus):
        self.requests={}
        self.orders={}
        self.handoffs={}
        self.returns={}
        self.ends={}
        self.cancels={}
        self.positions={}
        self.trace=Counter()
        self.cargo={row['id']:row['cargo'] for row in before['extension']['logistics']['convoys']}
        self.assets={}
        self.book_balance={}
        self.book_matches=Counter()
        self.debits=Counter()
        self.money=Counter()
        self.road_debit={}
        self.dispatch_turns=set()
        self.focus=tuple(focus) if focus else None
        self.focus_result={}
        self.prepare_books(before)

    def prepare_books(self,state):
        ledger=state['extension']['command_books']
        for owner,row in ledger['factions'].items():
            self.book_balance[(ledger['turn'],owner)]=(len(row['orders']),row['total']-row['used'])

    def record(self,row):
        kind=row['kind']
        if kind=='book_spend':
            key=row['turn'],row['owner']
            ordinal,balance=self.book_balance.get(key,(0,row['before']))
            check(row['ordinal']==ordinal+1 and row['before']==balance
                  and row['after']==balance-row['amount']>=0 and row['amount']>0,row)
            self.book_balance[key]=(row['ordinal'],row['after'])
            if row['action']=='dispatch_transport':
                self.book_matches[(row['turn'],row['city'],row['owner'])]+=row['amount']
        elif kind=='warehouse_posting' and row['category']=='convoy_load':
            key=row.get('convoy_id'),row['city']
            check(row['delta']<=0,row)
            if row['resource']=='grain':
                self.debits[key]-=row['delta']
            elif row['resource']=='gold':
                self.money[key]-=row['delta']
        elif kind=='convoy_event':
            if row['event']=='transport_departed':
                ident=row['unit_id']
                check(ident not in self.cargo,row)
                self.cargo[ident]=row['cargo']
                check(self.debits[(ident,row['source'])]==row['cargo']['grain']+row['bag']
                    and self.money[(ident,row['source'])]==row['cargo']['gold'],row)
            if self.focus==('convoy',row['unit_id'],row['owner']) and row['event']=='transport_returned':
                self.focus_result=dict(row)
        elif kind=='convoy_departure':
            key=row['turn'],row['source'],row['owner'],row['dispatch_count']
            check(key not in self.dispatch_turns,row)
            self.dispatch_turns.add(key)
            self.trace['convoy_departures']+=1
        elif kind=='cargo_posting':
            ident=row['convoy']
            check(self.cargo[ident]==row['before'] and all(value>=0 for value in row['after'].values()),row)
            self.cargo[ident]=row['after']
            if row['operation']=='road_supply':
                mission=row['reference']['mission']
                check(mission not in self.road_debit,row)
                self.road_debit[mission]=row
        elif kind=='road_request':
            check(row['episode'] not in self.requests and row['required']>0,row)
            self.requests[row['episode']]=dict(row,credited=0,timely_total=0)
        elif kind=='road_order':
            key=row['event_turn'],row['source'],row['owner']
            check(row['id'] not in self.orders and row['episode'] in self.requests
                  and self.book_matches[key]>=row['order_cost']>0
                  and self.debits[(row['sender'],row['source'])]==row['before']-row['after']
                  ==row['cargo']+row['sender_provisions'],row)
            self.book_matches[key]-=row['order_cost']
            self.orders[row['id']]=row
        elif kind=='road_position':
            if row['mission'] in self.handoffs and row['tick']==self.handoffs[row['mission']]['tick']:
                self.positions[row['mission'],row['side']]=row
        elif kind=='road_handoff':
            ident=row['mission']
            order=self.orders[ident]
            debit=self.road_debit[ident]
            request=self.requests[order['episode']]
            amount=row['grain']
            check(ident not in self.handoffs and debit['tick']==row['tick']<=order['wait_until']
                  and debit['convoy']==order['sender']==row['sender']
                  and debit['reference']['target']==order['target']==row['receiver']
                  and row['road']==order['road']==debit['reference']['road']
                  and row['receiver_after']-row['receiver_before']==amount
                  and debit['before']['grain']-debit['after']['grain']==amount
                  and row['sender_rations']+row['cargo_after']>=row['protected']
                  and 0<amount<=min(row['need'],row['room']),row)
            timely=min(amount,request['required']-request['timely_total']) if row['tick']<=request['deadline'] else 0
            check(row['timely']==timely,row)
            request['credited']+=amount
            request['timely_total']+=timely
            self.handoffs[ident]=row
        elif kind=='road_reverse':
            check(row['work']+row['opposite_work']==row['road_length'],row)
        elif kind=='road_redirect':
            check(row['work']==row['opposite_work'],row)
        elif kind=='road_sender_return':
            order=self.orders[row['mission']]
            check(row['mission'] not in self.returns and row['city'] in (order['source'],order['origin'])
                  and row['reusable_turn']>=row['event_turn'],row)
            self.returns[row['mission']]=row
        elif kind=='road_receiver_end':
            self.ends[row['mission']]=row
        elif kind=='road_cancel':
            self.cancels[row['mission']]=row
        elif kind=='road_planner':
            self.trace.update(eligible_units=row['opportunities'],route_searches=row['searches'],
                              escort_candidates=row['candidates'],viable_candidates=row['viable'])
            self.trace.update({f'rejected_{key}':value for key,value in row['rejected'].items()})
        elif kind=='command_assets':
            self.assets=row
        if kind=='unit_meal_settled' and self.focus==(row['unit_kind'],row['unit_id'],row['owner']):
            self.trace.update(focus_meal_days=1,focus_food_required=row['required_grain'],
                              focus_food_paid=row['paid_grain'],focus_food_missing=row['missing_grain'],
                              focus_hunger_days=int(row['hunger_day']),focus_losses=row['losses'])
            self.trace.update(focus_city_refills=(row.get('refill') or {}).get('actual_received_grain',0))

    def close(self,terminal):
        ext=terminal['extension']
        for convoy in ext['logistics']['convoys']:
            check(self.cargo.get(convoy['id'])==convoy['cargo'],('open cargo balance',convoy['id']))
        check(set(self.handoffs)==set(self.road_debit),'Unpaired road shipment debit')
        for ident,receipt in self.handoffs.items():
            order=self.orders[ident]
            for side in ('receiver','sender'):
                pos=self.positions[ident,side]
                stop=order['target_stop' if side=='receiver' else 'sender_stop']
                check(pos['city'] is None and pos['work']==stop and pos['clock']==receipt['tick']
                    and receipt['road'] in pos['route'],pos)
        pool=ext.get(POOL,{})
        duties=pool.get('missions',{})
        completed=pool.get('history',[])
        for row in (*duties.values(),*completed):
            order=self.orders.get(row['id'])
            if order is None:  # Existing duty from an original opening snapshot.
                continue
            if row['handoff'] is not None:
                check(self.handoffs[row['id']]['grain']==row['received'],row)
            if row['returned'] and row['returned']['city']:
                check(row['id'] in self.returns,row)
        return dict(self.trace,road_requests=len(self.requests),road_orders=len(self.orders),
                    road_handoffs=len(self.handoffs),road_receipt_grain=sum(r['grain'] for r in self.handoffs.values()),
                    road_timely_grain=sum(r['timely'] for r in self.handoffs.values()),
                    road_requested_grain=sum(r['required'] for r in self.requests.values()),
                    road_receiver_end=sum(bool(row['city']) for row in self.ends.values()),
                    road_sender_returns=len(self.returns),road_cancellations=len(self.cancels),road_open=len(duties))


def verify_run(root,meta):
    case=meta['case']
    base=safe_path(root,case['id'])
    files=check_files(base,meta['sha256'])
    before,_,catalog=read_save(base/'opening.save.json.gz',case)
    after,checksum,end_catalog=read_save(base/'terminal.save.json.gz',case)
    check(catalog==end_catalog and normalized(before)==meta['opening'] and meta['closing']==normalized(after)
          and after['rng']==meta['rng'] and after['turn']-before['turn']==meta['completed_turns'],case['id'])
    warehouse=Warehouse(before)
    warehouse.military.month=int(case['scenario'].split('-')[1])
    road=RoadLedger(before,case.get('focus'))
    maximum=2 if before['extension'].get('transport_capacity',{}).get('features',{}).get('concurrency') else 1
    raw=base/'events.jsonl.gz'
    sequence=0
    for row in events(raw):
        if 'sequence' in row:
            check(row['sequence']==sequence+1,('event sequence',case['id'],row['sequence'],sequence))
            sequence=row['sequence']
        warehouse.record(row,maximum)
        road.record(row)
    check(warehouse.turn==after['turn'] and warehouse.accounts==city_accounts(after),
          ('open city grain or gold balance',case['id']))
    meals=actual_consumption(raw,warehouse)
    coverage,military=warehouse.military.summary(after['turn']-1,warehouse.orders,
        {row['id'] for row in after['extension']['logistics']['convoys']})
    warehouse_totals=dict(warehouse.resource_rows)
    fields=('city_food_missing','shortage_city_turns','march_food_missing','march_hunger_days',
        'march_hunger_losses','convoy_hunger_losses','city_food_required','city_food_paid','convoy_food_missing',
        'march_food_paid','march_food_required','convoy_food_required','convoy_food_paid','ai_sorties','battles')
    samples=sorted(row['cpu'] for row in meta['cpu_turns'])
    score=dict(case,completed_turns=meta['completed_turns'],outcome=meta['outcome'],files_verified=files,
        raw_sequences=sequence,warehouse_rows=warehouse_totals,final_checksum=checksum,
        mean_turn_cpu=sum(samples)/len(samples) if samples else None,
        p95_turn_cpu=samples[(95*len(samples)+99)//100-1] if samples else None,
        peak_mib=meta['peak_mib'],flush_wall=meta['flush_wall'],
        **(dict.fromkeys(fields,0)|dict(meals)),**coverage,**road.close(after),**outcome(before,after))
    details=dict(requests=list(warehouse.military.requests.values()),receipts=warehouse.military.receipts,
        orders=military,road_orders=list(road.orders.values()),road_handoffs=list(road.handoffs.values()),
        road_returns=list(road.returns.values()))
    if case.get('focus'):
        score['focus_terminal']=road.focus_result or next((unit for unit in road.assets.get('units',())
            if (unit['unit_kind'],unit['unit_id'],unit['owner'])==tuple(case['focus'])),None)
    return score,details


def compare(scores,protocol):
    index={(r['scenario'],r['seed'],r['strategy'],r['group']):r for r in scores}
    policy=protocol['economics']
    pairs,alerts=[],[]
    fields=set(policy['negative_counts'])|set(policy['timely_fields'])|{
        'small_faction_survival_rate','mean_turn_cpu','p95_turn_cpu','city_food_required','city_food_paid',
        'march_food_required','march_food_paid','road_requests','road_orders','road_handoffs','road_sender_returns',
        'road_open','road_receipt_grain','road_timely_grain','requested_grain','matured_orders','final_grain',
        'final_gold','final_population','final_active_troops','ai_sorties','battles'}
    for case in sorted({key[:3] for key in index}):
        for left,right in protocol['paired_comparisons']:
            a,b=index[(*case,left)],index[(*case,right)]
            complete=a['completed_turns']==b['completed_turns']==protocol['turns_per_case']
            for field in sorted(fields):
                old,new=a.get(field),b.get(field)
                delta=new-old if complete and old is not None and new is not None else None
                relative=percent(delta,old) if delta is not None else None
                row=dict(scenario=case[0],seed=case[1],strategy=case[2],baseline=left,candidate=right,
                    metric=field,before=old,after=new,delta=delta,relative_pct=relative,paired=complete)
                pairs.append(row)
                if delta is None:
                    continue
                threshold=None
                if field in policy['negative_counts'] or field=='mean_turn_cpu':
                    threshold=policy['count_relative_warning'] if field!='mean_turn_cpu' else protocol['performance']['turn_mean_warning']
                    flagged=old==0 and new>0 or relative is not None and relative>threshold
                elif field in policy['timely_fields'] or field=='small_faction_survival_rate':
                    threshold=policy['small_faction_point_drop'] if field not in policy['timely_fields'] else policy['timely_point_drop']
                    flagged=delta < -threshold
                else:
                    flagged=False
                if flagged:
                    alerts.append(dict(row,threshold=threshold))
    return pairs,alerts


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('protocol',type=Path)
    parser.add_argument('summary',type=Path)
    args=parser.parse_args()
    plan=read_json(args.raw/'plan.json')
    manifest=read_json(args.raw/'completed.json')
    check(len(plan['cases'])==len(manifest) and {c['id'] for c in plan['cases']}==
          {r['case']['id'] for r in manifest},'Missing or repeated planned cases')
    scores=[]
    ledgers=defaultdict(list)
    for meta in manifest:
        check(meta['source']==plan['source'] and read_json(args.raw/meta['case']['id']/'identity.json')==meta,meta['case'])
        score,details=verify_run(args.raw,meta)
        scores.append(score)
        for key,rows in details.items():
            ledgers[key].extend(dict(run=score['id'],**row) for row in rows)
    csv_file(args.summary/'scenario-scores.csv',scores)
    for name,rows in ledgers.items():
        csv_file(args.summary/(name.replace('_','-')+'.csv'),rows,headers=('run',))
    if plan['phase']=='matrix':
        pairs,alerts=compare(scores,read_json(args.protocol))
        csv_file(args.summary/'pairwise.csv',pairs)
        csv_file(args.summary/'balance-alerts.csv',alerts,headers=('scenario','seed','strategy','baseline','candidate','metric'))
    print(f'Recomputed {len(scores)} runs from raw transactions')


if __name__=='__main__':
    main()
