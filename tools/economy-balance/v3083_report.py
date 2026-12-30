"""Independently reduce case receipts and holdout campaign accounts."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from v3081_analysis import read, table
from v308_pairs import write
from v3083_holdout import report as natural_report


def delta(rows, key):
    return rows[1]['totals'].get(key,0)-rows[0]['totals'].get(key,0)


def case_row(path):
    fact=read(path)
    spec=fact['certificate']
    a,b=fact['control'],fact['candidate']
    if a['decision']!=b['decision'] or a['end_turn']!=b['end_turn']:
        raise ValueError(f'Unmatched case {path}')
    dates=[{m[0]:m for m in arm['target_meals']} for arm in (a,b)]
    gaps=[sum(m[3] for m in records.values()) for records in dates]
    proof=fact['protected_meal']
    deferred=[r for r in b['actions'] if r['event']=='grain_deferred']
    later=[r for r in b['actions'] if r['event']=='dispatch' and deferred and r['turn']>deferred[0]['turn']]
    deadline=a['decision']['first_bill']
    return dict(scenario=spec['scenario'],seed=spec['seed'],order=spec['order'],channel=spec['channel'],
                city=spec['city'],turn=spec['turn'],sample='protected' if proof else 'duplicate',
                opening_checksum=fact['opening'],decision_hash=a['decision']['world'],
                first_forecast_bill=deadline,protected_tick=proof['tick'] if proof else None,
                actual_grain_needed_from_receipt=proof['missing_without_receipt'] if proof else None,
                eligible_at_original_quote=a['decision']['fallback'], deferral_count=len(deferred),
                first_deferral=deferred[0]['turn'] if deferred else None,
                first_later_order=later[0]['turn'] if later else None,
                target_gap_control=gaps[0],target_gap_candidate=gaps[1],target_gap_delta=gaps[1]-gaps[0],
                matched_meal_dates=dates[0].keys()==dates[1].keys(),
                protected_gap_control=dates[0].get(proof['tick'],[None]*4)[3] if proof else None,
                protected_gap_candidate=dates[1].get(proof['tick'],[None]*4)[3] if proof else None,
                first_forecast_gap_control=dates[0].get(deadline,[None]*4)[3],
                first_forecast_gap_candidate=dates[1].get(deadline,[None]*4)[3],
                still_in_transit_control=len(a['open_convoys']),still_in_transit_candidate=len(b['open_convoys']),
                **{'delta_'+k:delta((a,b),k) for k in ('due','paid','missing','dispatches','scheduler_books',
                    'transport_books','march_hunger_losses','convoy_hunger_losses','convoy_rations')})


def reduce(raw,output):
    natural_report(raw/'holdout',output)
    cases=[case_row(f) for f in sorted((raw/'cases').glob('*/*.json'))]
    if Counter(c['sample'] for c in cases)!=dict(protected=14,duplicate=55):
        raise ValueError('Historical sample incomplete')
    table(output/'same-save-orders.csv',cases,list(cases[0]))
    with (output/'runs.csv').open() as f:
        runs=list(csv.DictReader(f))
    keys=('due','paid','missing','shortage_turns','march_hunger_losses','convoy_hunger_losses','convoy_rations',
          'convoy_rationed_person_days','city_grain_security_books','convoy_books','convoy_departures','convoy_open',
          'confirmed_repeat_shipments','confirmed_repeat_local_buys','deferrals')
    groups={v:{k:sum(int(r[k]) for r in runs if r['version']==v) for k in keys} for v in ('0','3083')}
    paired=[]
    for base,trial in zip(runs[::2],runs[1::2]):
        assert (base['scenario'],base['seed'],base['version'])==(trial['scenario'],trial['seed'],'0') and trial['version']=='3083'
        paired.append(dict(scenario=base['scenario'],seed=base['seed'],**{k:int(trial[k])-int(base[k]) for k in keys}))
    table(output/'paired-effects.csv',paired,list(paired[0]))
    write(output/'totals.json',groups)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    reduce(args.raw,args.output)
