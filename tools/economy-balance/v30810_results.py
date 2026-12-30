"""Recompute the closure tables from stored decision, warehouse, payroll and escort records."""
import argparse
from pathlib import Path
from unittest.mock import patch

from common import TOOL_ROOT, to_csv
from remake.campaign import verified_save_content
from v3081_analysis import PROTOCOL as previous, summarize
from v3086_results import read
from v30810_cases import CASES, CHIBI, SHU


def fixed(root, out):
    rows, costs, wuling = [], [], []
    previous_orders = {int(row['order'][1:]): row for row in read(root/'previous-overlaps.json')
                       if row['confirmed'] and row['channel'] != 'local'}
    assert set(previous_orders) == {ident for ident, case in CASES.items() if case[0] == SHU}
    for ident,(scenario,city,start,end) in CASES.items():
        lane = 'xuantu' if ident == 261 else 'candidate'
        cases = {mode:read(root/'fixed'/f'{ident}-{lane}-{mode}.json.gz')
                 for mode in ('normal','wait','local','route','followup')}
        first = cases['normal']['decisions'][0]
        for mode,case in cases.items():
            assert case['start'] == start and case['end'] == end
            assert case['input_checksum'] == cases['normal']['input_checksum']
            if mode != 'followup':
                choice = case['decisions'][0]
                assert (choice['world'],choice['rng']) == (first['world'],first['rng'])
            meals = [d for t in case['turns'] for kind,d in t['ledger'] if kind=='city_meal_settled']
            assert len(meals) == end-start+1 and all(m['paid_grain']+m['missing_grain']==m['required_grain'] for m in meals)
            convoy = case['transports'].get(str(ident),{})
            terminal = convoy.get('terminal') or {}
            costs.append(dict(id=ident,scenario=scenario,city=city,mode=mode,start=start,end=end,
                source=convoy.get('source'),posted=convoy.get('receipt'),escort_rations_to_end=convoy.get('rations'),
                escort_person_days_to_end=convoy.get('person_days'),returned_turn=terminal.get('turn'),
                returned_officers=terminal.get('received_officers'),**case['totals']))
        if ident in previous_orders:
            historical = previous_orders[ident]
            assert (historical['city'],historical['turn'],historical['received']) == (
                city,start,cases['normal']['transports'][str(ident)]['receipt'])
        rows.append(dict(id=ident,city=city,turn=start,bills=first['selected']['installments'],
            earlier=[f['convoy'] for f in first['public']['inbound']],
            risky_earlier=[f['convoy'] for f in first['public']['inbound'] if f['monsoon']],
            source=first['selected']['source'],available_quotes=len(first['alternatives']),
            market_stock=(first['public']['market'] or {}).get('stock'),gold=first['public']['gold'],
            wage_floor=first['public']['wages'],payable_local=first['payable_local'] is not None,
            confirmed_removable=previous_orders.get(ident,{}).get('removable_grain'),
            normal_unpaid=cases['normal']['totals']['unpaid'],wait_unpaid=cases['wait']['totals']['unpaid'],
            wait_change_global_missing=cases['wait']['totals']['all_unpaid']-cases['normal']['totals']['all_unpaid'],
            wait_change_global_escort=cases['wait']['totals']['escort_rations']-cases['normal']['totals']['escort_rations'],
            route_override=cases['route']['diagnostic_override']))
    for lane, mode in [('release','normal'),('candidate','normal'),('candidate','followup')]:
        case=read(root/'fixed'/f'0-{lane}-{mode}.json.gz')
        for turn in case['turns']:
            meal, = [d for k,d in turn['ledger'] if k=='city_meal_settled']
            if turn['turn'] in (119,120):
                wuling.append(dict(lane=lane,mode=mode,turn=turn['turn'],required=meal['required_grain'],
                    paid=meal['paid_grain'],missing=meal['missing_grain'],
                    postings=[d for k,d in turn['ledger'] if k=='posting' and d['resource']=='grain']))
    assert [r['missing'] for r in wuling if r['turn']==120] == [0,308,170]
    six = [r for r in rows if CASES[r['id']][0]==SHU]
    assert len(six)==6 and all(not r['payable_local'] and r['gold']==0 for r in six)
    to_csv(out/'fixed-decisions.csv',rows)
    to_csv(out/'fixed-costs.csv',costs)
    to_csv(out/'wuling-meals.csv',wuling)


def holdouts(root,out):
    spec=read(TOOL_ROOT/'docs/grain-followup-v30810/protocol.json')
    columns=('shortage_turns','due','paid','missing','confirmed_repeat_local_buys','confirmed_repeat_shipments',
             'convoy_rations','convoy_rationed_person_days','convoy_hunger_losses','battles')
    rows=[]
    for case in spec['holdouts']:
        name=f"{case['scenario']}-{case['seed']}"
        opening=None
        for lane in ('official','monsoon','followup'):
            folder=root/'holdouts/paired'/lane/name
            state=verified_save_content(read(folder/'opening.json.gz'))['state']
            extension=state['extension']
            assert extension.pop('monsoon_cargo_rules_version',0) == (0 if lane=='official' else 3089)
            assert extension.pop('monsoon_followup_rules_version',0) == (30810 if lane=='followup' else 0)
            if opening is None:
                opening=state
            assert opening==state
            with patch.dict(previous,turn_limit=case['turns']):
                values, overlaps, _, _, turns = summarize(folder/'observation')
            assert values==read(folder/'costs.json') and overlaps==read(folder/'overlaps.json')
            books=read(root/'holdouts/books'/lane/name/'totals.json')
            second=root/'choices'/name/'books' if lane=='followup' else root/'final-books'/lane/name
            assert books==read(second/'totals.json') and books['matched']==len(turns)==case['turns']
            assert read(second/'debits.json.gz')==read(root/'holdouts/books'/lane/name/'debits.json.gz')
            assert values['paid']+values['missing']==values['due']
            decisions=read(root/'choices'/name/'decisions.json') if lane=='followup' else None
            rows.append(dict(**case,lane=lane,**{k:values.get(k,0) for k in columns},
                support_books=books['support_books'],all_books=books['all_books'],
                substituted=sum(p['accepted'] for p in decisions['changes']) if decisions is not None else None))
    to_csv(out/'independent-comparison.csv',rows)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args()
    fixed(args.root,args.out)
    holdouts(args.root,args.out)
