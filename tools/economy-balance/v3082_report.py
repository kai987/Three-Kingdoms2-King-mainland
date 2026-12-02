"""Reduce V3.0.8.2 dated decisions, matched splits and independent controls."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from v3081_analysis import read, table


def corridor_rows(root):
    rows = []
    for prefix in ('line', 'independent-line'):
        for line in range(1, 4):
            folder = root / f'{prefix}{line}'
            inventory = read(folder / 'meal-inventory.json')
            for case in inventory:
                counts = Counter()
                eligible = 0
                days = 0
                if case['selected']:
                    directory = folder / case['case']
                    report = read(directory / 'result.json')
                    days = report['matched_turns']
                    eligible = len(report['eligible_unpaid'])
                    path = directory / 'decisions.jsonl'
                    stream = path.open() if path.exists() else gzip.open(path.with_suffix('.jsonl.gz'), 'rt')
                    with stream:
                        for event in stream:
                            record = json.loads(event)
                            if record['actual_missing']:
                                counts[record['reason']] += 1
                rows.append(dict(sample=prefix, line=line, scenario_seed=case['case'], comparison_turns=days,
                                 meals=case['meals'], due=case['total_due'], paid=case['total_paid'],
                                 unpaid_meals=len(case['missing']), missing=case['total_due']-case['total_paid'],
                                 eligible_unpaid_quotes=eligible, decision_reasons=json.dumps(counts,sort_keys=True)))
    return rows


def order_rows(root):
    rows = []
    for path in sorted((root / 'orders').glob('*/*.json')):
        r = read(path)
        c = r['certificate']
        ctl, skip = r['control'], r['skip_once']
        if not ctl['target_meals'] or ctl['decision'] != skip['decision'] or ctl['end'] != skip['end']:
            raise ValueError(f'Unpaired fork at {path}')
        facts = ctl['decision']['projections']
        ct = sum(m[3] for m in ctl['target_meals'])
        ex = sum(m[3] for m in skip['target_meals'])
        prior_received = sum(receipt['cargo']['grain'] for e in r['earlier'] for receipt in e['receipts']
                             if receipt['target']==c['city'])
        forecast_bills = dict(ctl['decision']['dated_gaps'])
        known_at_purchase = all(f['status'] == 'reliable' for f in facts) and len(facts)==len(r['earlier'])
        wanted = sum(forecast_bills.values())
        names = ('due','paid','missing','escort_grain','escort_hunger_losses','dispatches','books')
        status = sorted({f['status'] for f in facts})
        rows.append(dict(scenario=c['scenario'], seed=c['seed'], turn=c['turn'], city=c['city'],
                         owner=c['owner'], order=c['order'], earlier=c['related'], channel=c['channel'],
                         same_turn_prior=any(e['order']['turn']==r['order']['turn'] for e in r['earlier']),
                         original_deadline=c['original_deadline'], current_deadline=r['order']['current_deadline'],
                         credit_status='|'.join(status), all_priors_present=len(facts)==len(r['earlier']),
                         reliable_prior_net=sum(f['net'] for f in facts if f['status']=='reliable'),
                         earlier_received=prior_received,
                         forecast_after_inbound=wanted,
                         earlier_fully_credited=known_at_purchase,
                         forecast_remaining=ctl['decision']['remaining'], original_receipt=c['removable_grain'],
                         earlier_returns_logged=sum(bool(e['terminal'] and e['terminal']['received_officers']) for e in r['earlier']),
                         local_or_closed=bool(c['channel']=='local' or r['terminal']),
                         paired_target_meals=len(ctl['target_meals']),
                         skipped_target_meals=len(skip['target_meals']), baseline_target_gap=ct,
                         skip_target_gap=ex, target_gap_delta=ex-ct, **{
                             'world_delta_'+k:skip['totals'].get(k,0)-ctl['totals'].get(k,0) for k in names}))
    if len(rows)!=29 or sum(r['channel']=='local' for r in rows)!=9:
        raise ValueError('Expected all 29 certified orders')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    for name, rows in [('corridor-meals',corridor_rows(args.raw)),('order-attribution',order_rows(args.raw))]:
        table(args.output / f'{name}.csv', rows, list(rows[0]))


if __name__=='__main__':
    main()
