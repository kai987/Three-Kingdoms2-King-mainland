"""Recompute matched natural-campaign results using committed event order and official saves."""
import argparse
from collections import Counter, defaultdict
import csv
from contextlib import contextmanager
import gzip
import hashlib
import json
from pathlib import Path

from v3081_observe import PROTOCOL
from remake.campaign import digest, verified_save_content


def read(path):
    data=path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix=='.gz' else data)


def variant_bytes(line):
    if b'"stream":"wharf","event":"ai_entry"' in line:
        return line.replace(b'"version":3043,',b'"version":308,',1)
    return line


@contextmanager
def events_at(folder):
    path=folder/'events.jsonl.gz'
    if path.exists():
        with gzip.open(path,'rb') as handle:
            yield handle
        return
    if folder.name!='308':
        raise FileNotFoundError(path)
    reference=read(folder/'events.ref.json')
    h=hashlib.sha256()
    with gzip.open(folder.parent/'3043/events.jsonl.gz','rb') as handle:
        def reproduce():
            for line in handle:
                value=variant_bytes(line)
                h.update(value)
                yield value
        yield reproduce()
    if h.hexdigest()!=reference['uncompressed_sha256']:
        raise ValueError(f'Invalid event reference for {folder}')


def table(path, rows, columns):
    with path.open('w',encoding='utf-8',newline='') as handle:
        writer=csv.DictWriter(handle,fieldnames=columns,lineterminator='\n',extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


def accounts(state):
    return {key:{'gold':c['gold'],'grain':c['grain'],'ownership':c['owner']} for key,c in state['cities'].items()}


def assess_overlap(orders, stocks, meals):
    """Only confirm a removable later receipt across its complete billed window.

    Require a previously ordered, still outstanding shipment to the same city and
    a shared dated installment. Removing the later receipt cannot make any actual
    grain posting negative. Removing the earlier timely receipts as well must cause
    a shortfall. Disjoint credited windows avoid reusing the same balance twice.
    """
    groups=defaultdict(list)
    for order in orders:
        groups[order['owner'],order['city']].append(order)
    result=[]
    for (owner,city),group in groups.items():
        ordered=sorted(group,key=lambda o:o['ordered'])
        locked_until=-1
        for index,order in enumerate(ordered):
            earlier=[p for p in ordered[:index] if (p.get('receipt_seq') or float('inf'))>order['ordered']
                     and p.get('closed',float('inf'))>order['ordered'] and order['bills'] & p['bills']]
            if not earlier:
                continue
            row=dict(city=city,owner=owner,order=order['id'],channel=order['channel'],turn=order['turn'],
                     related='|'.join(p['id'] for p in earlier),wharf_involved=any(p['channel']=='wharf' for p in [order,*earlier]),
                     original_deadline=order.get('original'),last_installment=max(order['bills']),
                     receipt_seq=order.get('receipt_seq'),received=order.get('received'),confirmed=0,removable_grain=0)
            result.append(row)
            common=set().union(*(p['bills'] for p in earlier)) & order['bills']
            last=max(order['bills'])
            end=meals.get((owner,city,last))
            if not end or not order.get('receipt_seq'):
                row['status']='open_or_without_city_receipt'
                continue
            check=[m for (o,c,t),m in meals.items() if o==owner and c==city and
                   (order['turn']-1)*10<t<=last]
            if any(m['missing'] for m in check):
                row['status']='actual_meal_unpaid'
                continue
            deadlines=[meals.get((owner,city,t),{}).get('seq',-1) for t in common]
            timely=[p for p in earlier if p.get('received',0)>0 and
                    any(0<p.get('receipt_seq',0)<meals.get((owner,city,t),{}).get('seq',-1) and
                        order['receipt_seq']<meals.get((owner,city,t),{}).get('seq',-1)
                        for t in p['bills'] & order['bills'])]
            if order['receipt_seq']>=max(deadlines) or not timely:
                row['status']='no_two_timely_receipts'
                continue
            postings=[v for v in stocks[city] if order['ordered']<=v[0]<=end['seq']]
            if any(v[1]=='ownership' for v in postings) or order['ordered']<=locked_until:
                row['status']='owner_changed_or_window_already_credited'
                continue
            new=order['received']
            audit=[(seq,balance-(new if seq>=order['receipt_seq'] else 0)) for seq,field,balance in postings
                   if field=='grain']
            # Each receipt seq is the physical warehouse credit (not a quotation).
            if not audit or new<=0:
                row['status']='insufficient_postings'
            elif min(n for _,n in audit)<0:
                row['status']='additional_grain_used'
            elif sum(p['received'] for p in timely)<new:
                row['status']='partial_prior_coverage'
            elif not any(n-sum(p['received'] for p in timely if p['receipt_seq']<=seq)<0 for seq,n in audit):
                row['status']='prior_supply_not_decisive'
            else:
                row.update(status='confirmed',confirmed=1,removable_grain=new)
                locked_until=end['seq']
    return result


def summarize(folder):
    meta=read(folder/'run.json')
    initial=read(folder.parent/'opening.json.gz')
    assert initial['checksum']==meta['opening_checksum']
    opening=verified_save_content(initial)['state']
    terminal=verified_save_content(read(folder/'terminal.json.gz'))['state']
    stock=accounts(opening)
    stocks=defaultdict(list)
    meal_index={}
    city_stats=defaultdict(Counter)
    costs=Counter()
    reasons=Counter()
    regular,wharves={},{}
    purchases={}
    supply=[]
    turn_state=[]
    previous_seq=0
    last_local={}
    physical={}
    with events_at(folder) as handle:
        for line in handle:
            item=json.loads(line)
            seq,stream,kind=item['seq'],item['stream'],item['event']
            assert seq>previous_seq
            previous_seq=seq
            if stream=='city':
                k,field=item['city'],item['resource']
                record=stock.setdefault(k,dict(gold=0,grain=0,ownership=None))
                assert record[field]==item['balance_before'], (folder,k,field,seq)
                record[field]=item['balance_after']
                if field!='ownership':
                    assert item['balance_before']+item['delta']==record[field]>=0
                if field in ('grain','ownership'):
                    stocks[k].append((seq,field,record[field]))
                if field=='grain' and item['delta']>0:
                    if item.get('supply_channel')=='local_market':
                        last_local[k]=(seq,item['delta'])
                    if 'convoy_id' in item and item['site']=='logistics._unload':
                        physical['convoy',item['convoy_id'],k]=(seq,item['delta'])
                    if item['site']=='transport_infrastructure._deliver':
                        physical['wharf',item['chain'],k]=(seq,item['delta'])
                continue
            r=item['data']
            if stream=='run':
                turn_state.append(r)
            elif stream=='logistics' and kind=='city_meal_settled':
                city,owner,tick=r['city'],r['owner'],r['settlement_tick']
                assert r['paid_grain']+r['missing_grain']==r['required_grain']
                assert r['grain_before_settlement']-r['grain_after_settlement']==r['paid_grain']
                assert (owner,city,tick) not in meal_index
                meal_index[owner,city,tick]=dict(seq=seq,missing=r['missing_grain'])
                cs=city_stats[owner,city]
                cs.update(meals=1,due=r['required_grain'],paid=r['paid_grain'],missing=r['missing_grain'],
                          shortage_turns=int(r['missing_grain']>0),resident_due=r['resident_due'],
                          garrison_due=r['garrison_due'],population_sum=r['population'],
                          active_sum=r['active_garrison'],reserves_sum=r['reserve_troops'])
                cs['streak']=cs['streak']+1 if r['missing_grain'] and tick==cs['tick']+10 else int(r['missing_grain']>0)
                cs['longest']=max(cs['longest'],cs['streak'])
                cs['tick']=tick
            elif stream=='logistics':
                unit=r['unit_kind']
                costs[unit+'_rations']+=r['paid_grain']
                costs[unit+'_hunger_losses']+=r['losses']
                costs[unit+'_hunger_days']+=r['hunger_day']
                costs[unit+'_rationed_person_days']+=r['escorts']
            elif stream=='wharf':
                if kind in ('ai_route','choice'):
                    reasons[r['owner'],r['source'],r['target'],kind,r.get('outcome') or r['reason']]+=1
                elif kind=='departure':
                    q=r['quote']
                    assert r['chain'] not in wharves
                    order=dict(id=f"w{r['chain']}",owner=r['owner'],city=q['target'],channel='wharf',turn=r['turn'],
                               ordered=seq,bills={q['original_deadline']},original=q['original_deadline'],start=r['tick'],
                               source=q['source'],dispatched=q['requested'],officers=[r['person']])
                    supply.append(order)
                    wharves[r['chain']]=order
                    costs.update(wharf_departures=1,wharf_grain_sent=q['requested'],wharf_books=r['books'])
                elif kind=='book':
                    costs['wharf_books']+=r['amount']
                elif kind=='meal':
                    costs.update(wharf_rations=r['paid'],wharf_hunger_losses=r['troops_lost'],
                                 wharf_hunger_days=int(r['missing']>0),wharf_rationed_person_days=1)
                elif kind=='delivery':
                    order=wharves[r['chain']]
                    if r['grain']:
                        pos,amount=physical['wharf',r['chain'],r['city']]
                        assert amount==r['grain']
                        order.update(receipt_seq=pos,received=amount)
                    costs.update(wharf_deliveries=int(r['grain']>0),wharf_received=r['grain'],
                                 wharf_timely_received=r['grain'] if r['timely'] else 0)
                elif kind=='terminal':
                    balance=r['balances']
                    assert balance['input']==sum(v for k,v in balance.items() if k!='input')
                    wharves[r['chain']].update(closed=seq,end=r['tick'],return_city=r['receipt']['city'],
                        reusable_turn=r['reusable_turn'],outcome=r['receipt']['reason'])
                    costs.update(wharf_closed=1,wharf_returned=int(r['receipt']['city'] is not None))
                elif kind=='grain' and r['entry']['kind'] in ('route_loss','weather_loss'):
                    costs['wharf_freight_loss']+=r['entry']['grain']
            elif stream=='ordinary':
                if kind=='departure':
                    assert r['id'] not in regular
                    regular[r['id']]=dict(start=(r['turn']-1)*10,ordered=seq,source=r['source'],target=r['target'],
                                          owner=r['owner'],officers=r['officers'],purpose=r['purpose'],
                                          dispatched=r['cargo']['grain'],books=r['command_books'],delivered=0)
                    costs.update(convoy_departures=1,convoy_books=r['command_books'],convoy_grain_sent=r['cargo']['grain'])
                elif kind=='delivery':
                    regular[r['id']]['delivered']+=r['cargo']['grain']
                    costs.update(convoy_received=r['cargo']['grain'])
                elif kind=='terminal':
                    regular[r['id']].update(end=r['end_tick'],closed=seq,return_city=r['city'],outcome=r['outcome'],
                        reusable_turn=r['reusable_turn'],freight_loss=r['cargo_receipt']['cargo_route_loss']+
                        r['cargo_receipt']['cargo_weather_loss'],rations=r['ration_spent'],returned_crew=r['received_officers'])
                    costs.update(convoy_closed=1,convoy_returned=int(bool(r['received_officers'])))
            elif stream=='schedule' and kind=='dispatch' and r['target_kind']=='city':
                tag=r['convoy']
                bills={int(t) for t,n in r['installments'] if n>0}
                if not bills:
                    bills={r['current_deadline']}
                order=dict(id=f'c{tag}' if tag is not None else f'l{seq}',owner=r['owner'],city=r['target'],
                           channel=r['channel'],turn=r['turn'],ordered=seq,bills=bills,original=r['original_deadline'])
                costs['city_grain_security_books']+=r['books_used']
                costs['city_scheduled_orders']+=1
                if r['channel']=='local':
                    costs['city_bought_local']+=r['immediate_received']
                if tag is None and r['immediate_received']:
                    pos,amount=last_local[order['city']]
                    assert amount==r['immediate_received']
                    order.update(ordered=pos,receipt_seq=pos,received=amount,closed=seq)
                elif tag is not None:
                    purchases[tag]=order
                supply.append(order)
            elif (stream=='schedule' and kind=='receipt' and r['target_kind']=='city'
                    and r['convoy'] in purchases and r.get('outcome')=='transport_arrived' and r['credited']>0):
                key=('convoy',r['convoy'],r['target'])
                # The city posting precedes the receipt. Some transfers can unload at an intermediate node.
                if key in physical:
                    pos,amount=physical[key]
                    assert amount==r['received']
                    purchases[r['convoy']].update(receipt_seq=pos,received=amount)
    assert stock==accounts(terminal)
    assert len(turn_state)==meta['turns']==PROTOCOL['turn_limit'] or (
        terminal['phase']=='finished' and len(turn_state)==meta['turns'])
    end=(terminal['turn']-1)*10
    for ident,order in purchases.items():
        if ident in regular and 'closed' in regular[ident]:
            order['closed']=regular[ident]['closed']
    overlaps=assess_overlap(supply,stocks,meal_index)
    costs.update(overlaps=len(overlaps),confirmed_duplicates=sum(r['confirmed'] for r in overlaps),
                 duplicate_grain=sum(r['removable_grain'] for r in overlaps),
                 wharf_overlaps=sum(r['wharf_involved'] for r in overlaps),
                 confirmed_repeat_shipments=sum(r['confirmed'] for r in overlaps if r['channel']!='local'),
                 confirmed_repeat_local_buys=sum(r['confirmed'] for r in overlaps if r['channel']=='local'),
                 wharf_duplicates=sum(r['confirmed'] for r in overlaps if r['wharf_involved']))
    costs['convoy_slot_days']=sum(t.get('end',end)-t['start'] for t in regular.values())
    jobs=terminal['extension']['transport_infrastructure']['jobs']
    costs['wharf_slot_days']=sum(row.get('end',end)-row['start'] for row in wharves.values())
    from remake import logistics
    for job in terminal['extension']['logistics']['convoys']:
        ledger=logistics.grain_receipt(job)
        regular[job['id']]['freight_loss']=ledger['cargo_route_loss']+ledger['cargo_weather_loss']
        regular[job['id']]['rations']=sum(j['supply']['consumed'] for j in job['journeys'])
    costs['convoy_freight_loss']=sum(r['freight_loss'] for r in regular.values())
    costs['convoy_unreturned_grain']=sum(job['cargo']['grain'] for job in terminal['extension']['logistics']['convoys'])
    costs['wharf_unreturned_grain']=sum(sum(job['balances'][k] for k in ('cargo','bank0','bank1')) for job in jobs.values())
    costs['wharf_open']=len(jobs)
    costs['convoy_open']=len(terminal['extension']['logistics']['convoys'])
    assert costs['wharf_departures']==costs['wharf_closed']+costs['wharf_open']
    assert costs['convoy_departures']==costs['convoy_closed']+costs['convoy_open']
    for field in ('due','paid','missing','shortage_turns','meals','resident_due','garrison_due','population_sum','active_sum','reserves_sum'):
        costs[field]=sum(c[field] for c in city_stats.values())
    costs['longest_city_shortage']=max(c['longest'] for c in city_stats.values())
    costs['battles']=terminal['battle_counter']-opening['battle_counter']
    costs['end_grain']=sum(c['grain'] for c in terminal['cities'].values())
    costs['end_gold']=sum(c['gold'] for c in terminal['cities'].values())
    return costs, overlaps, city_stats, reasons, turn_state


MEASURES = '''meals due paid missing shortage_turns longest_city_shortage resident_due garrison_due
population_sum active_sum reserves_sum wharf_departures wharf_closed wharf_returned wharf_open wharf_grain_sent
wharf_deliveries wharf_received wharf_timely_received wharf_books wharf_rations wharf_freight_loss
wharf_hunger_days wharf_hunger_losses wharf_slot_days wharf_rationed_person_days wharf_unreturned_grain
convoy_departures convoy_closed convoy_returned convoy_open convoy_grain_sent convoy_received convoy_books
convoy_rations convoy_freight_loss convoy_slot_days convoy_rationed_person_days convoy_hunger_days
convoy_hunger_losses convoy_unreturned_grain march_rations march_hunger_days march_hunger_losses
overlaps confirmed_duplicates confirmed_repeat_shipments confirmed_repeat_local_buys duplicate_grain
wharf_overlaps wharf_duplicates city_bought_local city_scheduled_orders city_grain_security_books
battles end_gold end_grain'''.split()
CITY = 'meals due paid missing shortage_turns longest resident_due garrison_due population_sum active_sum reserves_sum'.split()


def analyze(raw, output, stages, *, protocol=PROTOCOL):
    output.mkdir(parents=True,exist_ok=True)
    runs, pairs, gaps, decisions, cases = [],[],[],[],[]
    for stage in stages:
        for seed in protocol[stage+'_seeds']:
            for scenario in protocol['scenarios']:
                arms, traces, starts = [], [], []
                for version in protocol['versions']:
                    folder=raw/stage/f'{scenario}-{seed}'/str(version)
                    meta=read(folder/'run.json')
                    assert (meta['scenario'],meta['seed'],meta['version'],meta['backend'])==(scenario,seed,version,'rust')
                    values, overlaps, city, outcomes, states=summarize(folder)
                    labels=dict(stage=stage,scenario=scenario,seed=seed,version=version)
                    row=dict(**labels,turns=len(states),**{k:values[k] for k in MEASURES})
                    runs.append(row)
                    arms.append(row)
                    traces.append(states)
                    starts.append((meta['initial_world'],meta['opening_checksum']))
                    gaps.extend(dict(**labels,owner=k[0],city=k[1],**{f:c[f] for f in CITY}) for k,c in sorted(city.items()))
                    decisions.extend(dict(**labels,owner=k[0],source=k[1],target=k[2],event=k[3],reason=k[4],count=n)
                                     for k,n in sorted(outcomes.items()))
                    cases.extend(dict(**labels,**r) for r in overlaps)
                assert starts[0]==starts[1]
                control,candidate=arms
                common=min(len(trace) for trace in traces)
                equal=sum(a['world']==b['world'] and a['rng']==b['rng'] for a,b in zip(*traces))
                pair=dict(stage=stage,scenario=scenario,seed=seed,common_turns=common,equal_turns=equal,
                          complete_pair=int(control['turns']==candidate['turns']),opening_checksum=starts[0][1])
                for name in MEASURES:
                    pair['delta_'+name]=candidate[name]-control[name]
                pairs.append(pair)
    table(output/'runs.csv',runs,[*runs[0]])
    table(output/'paired.csv',pairs,[*pairs[0]])
    table(output/'city-factions.csv',gaps,[*gaps[0]])
    table(output/'wharf-decisions.csv',decisions,[*decisions[0]])
    table(output/'overlapping-orders.csv',cases,['stage','scenario','seed','version','owner','city','turn','order','channel',
          'related','original_deadline','last_installment','receipt_seq','received','wharf_involved','status','confirmed','removable_grain'])
    stages_result={}
    alerts=[]
    for phase in stages:
        base=[r for r in runs if r['stage']==phase and r['version']==3043]
        candidate=[r for r in runs if r['stage']==phase and r['version']==308]
        def expense(r,area):
            return r['wharf_'+area]+r['convoy_'+area]
        checked=[r for r in pairs if r['stage']==phase]
        improvements=0
        for a,b in zip(base,candidate):
            if a['turns']!=b['turns']:
                alerts.append([phase,a['scenario'],a['seed'],'unmatched_end',a['turns'],b['turns']])
            if (b['missing']<a['missing'] and b['paid']>=a['paid'] and b['due']>=a['due']
                    or b['confirmed_duplicates']<a['confirmed_duplicates'] and b['missing']<=a['missing']):
                improvements+=1
            for name,x,y,guard in (
                ('missing',a['missing'],b['missing'],protocol['shortage_alert_fraction']),
                ('shortage_turns',a['shortage_turns'],b['shortage_turns'],protocol['shortage_alert_fraction']),
                ('escort_rations',expense(a,'rations'),expense(b,'rations'),protocol['escort_cost_alert_fraction']),
                ('escort_person_days',expense(a,'rationed_person_days'),expense(b,'rationed_person_days'),protocol['escort_cost_alert_fraction'])):
                if y>x*(1+guard):
                    alerts.append([phase,a['scenario'],a['seed'],name,x,y])
        exposed={r['scenario'] for r in candidate if r['wharf_departures']}
        stages_result[phase]=dict(pairs=len(base),exposed_scenarios=sorted(exposed),improved_pairs=improvements,
            paired_turns=sum(r['common_turns'] for r in checked),equal_domain_and_rng_turns=sum(r['equal_turns'] for r in checked),
            versions={str(arm[0]['version']):{k:sum(r[k] for r in arm) for k in MEASURES if k!='longest_city_shortage'}
                      for arm in (base,candidate)})
    enough=all(len(r['exposed_scenarios'])>=protocol['min_exposed_scenarios_per_stage']
               for r in stages_result.values())
    result=dict(stages=stages_result,alerts=alerts,sufficient_exposure=enough,
                decision='interim' if len(stages)!=2 else 'retain_3043_insufficient_exposure' if not enough else
                    'retain_3043_no_demonstrated_benefit' if not all(r['improved_pairs'] for r in stages_result.values())
                    else 'requires_case_review' if alerts else 'eligible_for_case_review')
    (output/'decision.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print([(stage,r['exposed_scenarios'],r['equal_domain_and_rng_turns'],r['paired_turns']) for stage,r in stages_result.items()])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--discovery-only',action='store_true')
    args=parser.parse_args()
    analyze(args.raw,args.output,['discovery'] if args.discovery_only else ['discovery','holdout'])
