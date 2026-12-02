"""Recalculate V3.0.9 admission from the signed source saves and actual settlement receipts."""
import argparse
import gzip
import json
from pathlib import Path

from common import to_csv
from v3086_results import read
from v309_observe import SPEC, metrics
from remake.campaign import digest, verified_save_content


def fixed_reports(raw, out):
    cases, choices, postings = [], [], []
    for lane, expected_missing in [('official',0),('3089',308),('30810',170)]:
        common = None
        control_worlds = None
        for mode in ('normal','other','delay-same','delay'):
            folder = raw/'fixed'/f'{lane}-{mode}'
            result = read(folder/'result.json')
            first = result['opportunities'][0]
            prefix = (read(folder/'before.json.gz')['checksum'],first['world'],first['rng'])
            if common is None:
                common = prefix
            assert common == prefix and not result['audit']['city_resource_mismatches']
            donors = first['donors']
            eligible = [d for d in donors if d['selected']]
            assert len(donors)==87 and [d['source'] for d in eligible]==['wuling']
            if mode=='normal':
                control_worlds = result['worlds']
                for d in donors:
                    supply=[q for q in d['route_tests'] if q.get('check')=='supply' and not q['passes']]
                    choices.append(dict(lane=lane,city=d['source'],available_troops=d['troops'],people=d['eligible'],
                        outcome=d['reason'],quote=d['selected'],routes=[q for q in d['route_tests'] if 'mode' in q],
                        unfunded=supply))
            elif mode=='other':
                assert result['worlds']==control_worlds
            events=read(folder/'events.json.gz')
            meals=[m for m in events if m['event']=='city_meal' and m['city']=='wuling']
            first_meal,second_meal=meals[:2]
            assert [first_meal['settlement_tick'],second_meal['settlement_tick']]==[1200,1210]
            decision=next(d for d in result['decisions'] if 517 in d['crew'])
            own=next(t for t in result['transfers'] if t['id']==decision['march'])
            days=[r for r in events if r['event']=='march_meal' and r['unit_id']==own['id']]
            receipt,=[r for r in events if r['event']=='march' and r['action']=='city_received'
                      and r['id']==own['id'] and r['city']=='lingling']
            original=mode in ('normal','other')
            assert own['arrival']==(122 if original else 123) and 517 in receipt['people']
            assert own['troops']==own['received_troops']==(20000 if mode=='delay' else 10000)
            assert not sum(d['losses'] for d in days) and own['arrival']==own['eta']
            journal=[r for r in read(folder/'postings.json.gz') if r['city']=='wuling' and r['turn']==120 and r['resource']=='grain']
            for r in journal:
                postings.append(dict(lane=lane,mode=mode,seq=r['posting_seq'],category=r['category'],
                   delta=r['delta'],balance_before=r['balance_before'],balance_after=r['balance_after'],
                   convoy=r.get('convoy_id')))
            if original:
                assert first['world']==decision['world'] and first['rng']==decision['rng']
                spend,=[r for r in journal if r['category']=='travel._queue_march']
                meal,=[r for r in journal if r['category']=='city_consumption']
                deliveries=[r for r in journal if r['category']=='convoy_delivery']
                assert decision['books_before']-decision['books_after']==1 and spend['delta']==-3485
                assert spend['balance_after']==decision['budget']['after']
                assert spend['posting_seq']<meal['posting_seq']<min(r['posting_seq'] for r in deliveries)
                assert [(r['convoy_id'],r['delta']) for r in deliveries]==[(221,4548),(223,3)]
                assert meal['balance_before']==first_meal['grain_before_settlement']
                assert first_meal['missing_grain']==expected_missing and own['id']==337
                assert first_meal['required_grain']==decision['budget']['projected_due']
            measured,trips=metrics(events,result['worlds'][-1]['turn']+1)
            assert measured==result['summary'] and trips==result['transfers']
            attacks=[r for r in events if r['event']=='march' and r['action']=='departed' and r['kind']=='attack']
            cases.append(dict(lane=lane,mode=mode,prefix_hash=first['world'],actual_id=own['id'],
                source=own['source'],target=own['target'],officers=own['people'],depart=own['start'],
                arrival=own['arrival'],days_later_than_original=(own['arrival']-122)*10,received=own['received_troops'],
                loading=decision['budget']['load'],march_paid=sum(d['paid_grain'] for d in days),
                returned_to_city_bag=receipt['bag'],march_hungry_days=sum(d['hunger_day'] for d in days),
                march_losses=sum(d['losses'] for d in days),at_order=decision['budget'],
                day1200_due=first_meal['required_grain'],day1200_paid=first_meal['paid_grain'],
                day1200_missing=first_meal['missing_grain'],day1210_missing=second_meal['missing_grain'],
                window_city_unpaid=sum(d['missing_grain'] for d in meals),
                window_all_unpaid=measured['missing'],attacks=len(attacks),
                lingling_attacks=sum(r['source']=='lingling' for r in attacks),
                terminal_battles=result['worlds'][-1]['battles']))
    to_csv(out/'wuling-comparison.csv',cases)
    to_csv(out/'donor-quotes.csv',choices)
    to_csv(out/'wuling-postings.csv',postings)


def economic_reports(raw,out):
    cohort, trials, contexts, matched_arrivals=[],[],[],[]
    for case in SPEC['holdouts']:
        label=f"{case['scenario']}-{case['seed']}"
        opening=None
        for lane in ('official','3089','30810'):
            folder=raw/'natural'/label/lane
            state=verified_save_content(read(folder/'opening.json.gz'))['state']
            flags=state['extension']
            assert flags.pop('monsoon_cargo_rules_version',0)==(0 if lane=='official' else 3089)
            assert flags.pop('monsoon_followup_rules_version',0)==(30810 if lane=='30810' else 0)
            if opening is None: opening=state
            assert opening==state
            assert read(folder/'parity.json')==dict(turns=case['turns'],identical=True)
            ref=read(folder/'result.json')
            terminal=verified_save_content(read(folder/'terminal.json.gz'))['state']
            assert terminal['battle_counter']==ref['battles'] and digest(terminal)==read(folder/'worlds.json')[-1][1]
            with gzip.open(folder/'events.jsonl.gz','rt') as stream:
                totals,trips=metrics(map(json.loads,stream),case['turns']+1)
            assert trips==read(folder/'transfers.json.gz') and all(ref[k]==v for k,v in totals.items())
            cohort.append(economic_row(case,lane,totals,ref['battles']))
        normal=read(raw/'screen'/label/'normal/result.json')
        impacted=normal['screen']
        for policy in ('normal','other','delay'):
            folder=raw/'screen'/label/policy
            r=read(folder/'result.json'); override=r['override']
            totals,trips=metrics(read(folder/'events.json.gz'),case['turns']+1)
            assert totals==r['metrics'] and trips==read(folder/'trips.json.gz')
            original_worlds=read(raw/'natural'/label/'official/worlds.json')
            worlds=read(folder/'worlds.json.gz')
            terminal=verified_save_content(read(folder/'terminal.json.gz'))['state']
            assert terminal['battle_counter']==r['battles'] and digest(terminal)==worlds[-1][1]
            expected=original_worlds[:override['turn']-1] if override else original_worlds
            assert worlds[:len(expected)]==expected and len(worlds)==case['turns']
            if override:
                matched=next(d for d in impacted if d['world']==override['world'])
                assert matched['rng']==override['rng']
            trials.append(dict(**economic_row(case,policy,totals,r['battles']),departures_screened_as_risk=len(r['screen']),
                substitution_available=sum(any(x['equivalent'] for x in d['options']) for d in r['screen']),
                original_turn=override['turn'] if override else None))
        first=impacted[0] if impacted else None
        if first:
            for lane in ('normal','delay'):
                trips=read(raw/'screen'/label/lane/'trips.json.gz')
                movements=[t for t in trips if t['source']==first['city'] and t['target']==first['target']
                           and t['owner']==first['owner'] and t['start']>=first['turn'] and t['arrival'] is not None]
                movements.sort(key=lambda t:(t['arrival'],t['start'],t['id']))
                focal=next((t for t in movements if set(first['crew'])<=set(t['people'])),None)
                matched_arrivals.append(dict(case=label,policy=lane,first_order=first['turn'],source=first['city'],
                    target=first['target'],expected_turn=first['eta'],people=first['crew'],troops=first['soldiers'],
                    matched=focal,late_days=(focal['arrival']-first['eta'])*10 if focal else None,
                    first_replacement=movements[0] if movements else None))
        for d in impacted:
            contexts.append(dict(case=label,turn=d['turn'],source=d['city'],target=d['target'],crew=d['crew'],
                reference_eta=d['eta'],outgoing_troops=d['soldiers'],depart_gap=d['budget']['projected_gap'],
                stay_gap=d['stay']['projected_gap'],options=d['options']))
    to_csv(out/'independent-campaigns.csv',cohort)
    to_csv(out/'independent-interventions.csv',trials)
    to_csv(out/'independent-donor-opportunities.csv',contexts)
    to_csv(out/'independent-first-receipts.csv',matched_arrivals)


def economic_row(case,lane,values,battles):
    fields=('due','paid','missing','short_city_turns','march_due','march_paid','march_hungry_days','march_hunger_losses',
            'reinforcements','on_time','late','due_unreceived','not_yet_due','transfer_departures','attack_departures')
    row={k:values.get(k,0) for k in fields}
    assert row['due']==row['paid']+row['missing']
    assert row['reinforcements']==sum(row[k] for k in ('on_time','late','due_unreceived','not_yet_due'))
    return dict(scenario=case['scenario'],seed=case['seed'],turns=case['turns'],group=lane,**row,battles=battles)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    fixed_reports(a.raw,a.out)
    economic_reports(a.raw,a.out)
