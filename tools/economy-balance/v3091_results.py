"""Recount actual receipts, food, assigned people and costs from the V3.0.9.1 archive."""
import argparse
from collections import Counter
from pathlib import Path
from common import to_csv, to_json
from v3086_results import read
from v309_observe import metrics
from v3091_quotes import CITIES


def fixed_tables(raw, out):
    comparisons, chronology, purchases, convoys, meals, checks = [], [], [], [], [], []
    movements = []
    for path in sorted((raw/'paired').iterdir()):
        report=read(path/'report.json')
        rows=read(path/'events.json.gz')
        obs=read(path/'decisions.json.gz')
        lane,policy=report['lane'],report['policy']
        base=raw/'paired'/(lane+'-normal-113')
        original=read(base/'report.json')
        metadata=dict(lane=lane,case=path.name)
        received, dispatched, returned = {}, {}, {}
        city_totals=Counter()
        by_tick={}
        market_totals=Counter()
        expenses=Counter()
        for r in rows:
            d=r.get('data',r)
            event=r['event']
            if event=='city_meal_settled':
                assert d['required_grain']==d['missing_grain']+d['paid_grain']
                city_totals[d['city']]+=d['missing_grain']
                if d['city'] in CITIES:
                    by_tick[d['city'],d['settlement_tick']]=d
                    meals.append(dict(metadata,order_turn=r['decision_turn'],seq=r['seq'],**d))
            if event=='unit_meal_settled' and d['unit_kind']=='convoy':
                expenses['escort_days']+=d['escorts']
            if event=='departure' and d['source']=='nanjun' and d['target'] in ('wuling','nanxiang'):
                dispatched[d['id']]=dict(turn=r['decision_turn'],load=d['cargo']['grain'],target=d['target'],
                                         actors=d['officers'],book=d['command_books'])
            if event=='delivery' and d['id'] in dispatched:
                assert d['id'] not in received
                received[d['id']]=dict(by=r['decision_turn'],received=d['cargo']['grain'],seq=r['seq'])
            if event=='terminal' and d['id'] in dispatched:
                returned[d['id']]=dict(end=d['end_tick'],people=d['received_officers'],rations=d['ration_spent'],
                                        result=d['outcome'])
            if event=='dispatch' and d['target']=='wuling' and d['channel']=='local':
                assert d['source_gold_before']-d['source_gold_after']==d['gold']
                market_totals['paid']+=d['gold']
                market_totals['received']+=d['immediate_received']
                market_totals['books']+=d['books_used']
                purchases.append(dict(metadata,turn=r['decision_turn'],seq=r['seq'],actor=d['escorts'],
                    gold=d['gold'],grain=d['immediate_received'],books=d['books_used']))
        for ident,tr in dispatched.items():
            receipt,terminal=received.get(ident,{}),returned.get(ident,{})
            convoys.append(dict(metadata,id=ident,**tr,unloaded_in=receipt.get('by'),net=receipt.get('received'),
                            terminal_tick=terminal.get('end'),returned_people=terminal.get('people'),
                            escort_food=terminal.get('rations'),outcome=terminal.get('result')))
        for m in report['movements']:
            movements.append(dict(metadata,**m))
        named=[m for m in report['movements'] if m['action']=='departed' and m['turn']==120 and m['people']==[517]]
        arr=[m for m in report['movements'] if named and m['id']==named[0]['id'] and m['action']=='city_received'
             and m['where']=='lingling']
        assert len(named)==len(arr)==1 and named[0]['troops']==arr[0]['troops']==10000
        bill=by_tick['wuling',1200]
        comparisons.append(dict(metadata,channel=policy,earliest_test_turn=report['minimum_turn'],
            action=report['attempts'],wuling_due=bill['required_grain'],wuling_paid=bill['paid_grain'],
            wuling_missing=bill['missing_grain'],wuling_window=city_totals['wuling'],
            nanjun_window=city_totals['nanjun'],nanxiang_window=city_totals['nanxiang'],all_unpaid=sum(city_totals.values()),
            force=named[0]['troops'],load=named[0]['bag'],received=arr[0]['troops'],arrival=arr[0]['turn'],
            march_losses=arr[0]['losses'],grain_at_destination=arr[0]['bag'],market_gold=market_totals['paid'],
            market_grain=market_totals['received'],market_books=market_totals['books'],all_escort_days=expenses['escort_days']))
        first=next((a for a in report['attempts'] if a['effective']),None)
        if first:
            pair=read(base/'decisions.json.gz')
            assert any(r['world']==first['pre'] and r['phase']==first['phase'] for r in pair)
        else:
            assert report['turns']==original['turns']
        if policy!='normal':
            continue
        assert bill['missing_grain']=={'official':0,'3089':308,'30810':170}[lane]
        assert named[0]['id']==337 and arr[0]['turn']==122 and arr[0]['losses']==0
        settled=next(r['seq'] for r in rows if r['event']=='city_meal_settled' and r['data']==bill)
        late=[r for r in rows if r['decision_turn']==120 and r['event']=='posting' and r['city']=='wuling'
              and r['resource']=='grain' and r.get('convoy_id') in (221,223) and r['delta']>0]
        assert sum(r['delta'] for r in late)==4551 and all(r['seq']>settled for r in late)
        for o in obs:
            w=o['cities']['wuling']
            chronology.append(dict(lane=lane,turn=o['turn'],phase=o['phase'],tick=o['tick'],
                named=o['named_crew'],load=o['approved_load'],standing_first_deadline=o['first_gap'],
                first_forecast_gap=o['first_gap_amount'],visible_due_and_receipts=w['installments'],
                wuling_grain=w['grain'],gold=w['gold'],books=o['books'],market=o['market']['market_stock'],
                buyer=o['market_available_actor'],nanjun_grain=o['cities']['nanjun']['grain'],
                nanxiang_grain=o['cities']['nanxiang']['grain'],nanxiang_claims=o['nanxiang_dated_claims'],
                nanxiang_protection=o['nanxiang_protected_cost'],raw_routes=o['nanjun_raw_routes'],
                eligible_after_protection=[v for v in o['offers'] if not v['blocked']],nanjun_blocked=o['source_blockers'],
                orders=o['orders'],world=o['world']))
        checks.append(dict(lane=lane,notice_city=next(o['turn'] for o in obs if o['first_gap']),
            first_visible_1200=next((o['turn'] for o in obs if any(i['tick']==1200 and i['gap']
                for i in o['cities']['wuling']['installments'])),None),
            named_turn=next(o['turn'] for o in obs if o['turn']>115 and o['named_crew']==[517]),
            named_tick=next(o['tick'] for o in obs if o['turn']>115 and o['named_crew']==[517]),
            late_receipts=[dict(convoy=r['convoy_id'],actual=r['delta'],seq=r['seq']) for r in late],
            meal_seq=settled))
    assert len(comparisons)==15 and len(checks)==3
    for file,table in [('paired-decisions',comparisons),('warning-timeline',chronology),('settled-meals',meals),
                       ('market-payments',purchases),('source-convoys',convoys),('troop-receipts',movements)]:
        to_csv(out/(file+'.csv'),table)
    to_json(out/'milestones.json',checks)


def holdouts(raw,out):
    result=[]
    for seed in sorted((raw/'holdouts').iterdir()):
        reference=read(seed/'plain-turns.json.gz')
        for mode in ('observed','advance'):
            folder=seed if mode=='observed' else seed/mode
            turns=read(folder/(mode+'-turns.json.gz'))
            costs=Counter()
            for t in turns:
                costs.update(t['costs'])
            case=read(folder/'summary.json')
            totals, trips=metrics(read(folder/'events.json.gz'),turns[-1]['turn'])
            assert trips==read(folder/'reinforcements.json.gz') and case['costs']==costs
            assert all(case[k]==v for k,v in totals.items())
            unchanged=0
            for t,b in zip(turns,reference):
                if (t['world'],t['rng'])!=(b['world'],b['rng']):break
                unchanged+=1
            interventions=case.get('intervention',[])
            if mode=='observed' or not interventions:
                assert unchanged==len(turns)==len(reference)
                assert read(folder/(mode+'-terminal.json.gz'))==read(seed/'plain-terminal.json.gz')
            else:
                assert unchanged>=interventions[0]['turn']-1
            result.append(dict(scenario=case['scenario'],seed=case['seed'],mode=mode,
                turns=len(turns),identical_prefix=unchanged,city_due=totals['due'],city_paid=totals['paid'],
                city_unpaid=totals['missing'],short_city_turns=totals['short_city_turns'],
                march_hunger_losses=totals['march_hunger_losses'],timely=totals.get('on_time',0),
                reinforcements=totals['reinforcements'],attacks=totals.get('attack_departures',0),battles=turns[-1]['battles'],
                grain_purchase_gold=costs['city_grain_purchase_gold'],grain_purchased=costs['city_grain_purchased'],
                all_gold_debits=sum(v for k,v in costs.items() if k.startswith('gold_debit/')),
                all_books=sum(v for k,v in costs.items() if k.startswith('books/')),trade_books=costs['books/trade_grain'],
                shipment_books=costs['books/dispatch_transport'],escort_days=costs['escort_person_days'],
                escort_food=costs['escort_rations'],intervention=[{k:v for k,v in i.items() if k not in ('budget','offer')} for i in interventions]))
    assert len(result)==4
    to_csv(out/'independent-seeds.csv',result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    fixed_tables(args.raw,args.out)
    holdouts(args.raw,args.out)
