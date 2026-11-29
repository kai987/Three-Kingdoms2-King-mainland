"""Independently check the frozen one-action comparisons and real convoy receipts."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path

from v3051_verify import receipt_outstanding, save
from v305_verify import (RoadLedger, Warehouse, actual_consumption, check, check_files,
                         city_accounts, csv_file, events, read_json, read_save, sha)

ARMS = {'ordinary': 'xiapi', 'pengcheng': 'pengcheng', 'donghai': 'donghai'}


def review(root, prior, output):
    controls = []
    all_options = []
    account = []
    for arm, destination in ARMS.items():
        folder = root / arm
        manifest = read_json(folder / 'execution.json')
        check_files(folder, manifest['files'])
        check(manifest['used_commands'] == 13 and manifest['verified_original_prefix_commands'] == 11, manifest)
        choices = read_json(folder / 'decision.json')
        cmds = read_json(folder / 'command-hashes.json')
        check(choices['variant'] == arm and choices['chosen'] == destination
              and choices['hypothesis_destination'] == 'pengcheng', choices)
        controls.append((choices['state_hash'], choices['rng'], manifest['frozen_opening_sha256'],
                         manifest['catalogue'], manifest['source_tree'], choices['actual_options']))
        if arm == 'ordinary':
            old = read_json(prior / 'command-hashes.json')[11:24]
            check(len(old) == len(cmds) and all({k:x[k] for k in y} == y for x,y in zip(cmds, old)), arm)
        opening, _, cat = read_save(folder / 'opening.save.json.gz')
        terminal, _, end_cat = read_save(folder / 'terminal.save.json.gz')
        check(cat == end_cat == manifest['catalogue'] and manifest['closing']['rng'] == terminal['rng'], arm)
        warehouse = Warehouse(opening)
        road = RoadLedger(opening, None)
        trail = folder / 'events.jsonl.gz'
        postings = []
        transitions = []
        for e in events(trail):
            warehouse.record(e, 1)
            road.record(e)
            if e['kind'] in ('convoy_reroute','convoy_terminal') and e.get('id') == 2:
                transitions.append(e)
            if e['kind'] == 'warehouse_posting' and e['city'] == destination and e.get('convoy_id') == 2 and e['category'] == 'convoy_receipt':
                postings.append(e)
        check(warehouse.accounts == city_accounts(terminal), arm)
        meal = actual_consumption(trail, warehouse)
        ledger = road.close(terminal)
        data = receipt_outstanding(trail, opening, terminal)
        check(len(transitions) == 2 and transitions[0]['target'] == transitions[1]['city'] == destination, arm)
        reroute, receipt = transitions
        cargo = receipt['cargo_receipt']
        check(receipt['hunger_losses'] == 0 and receipt['received_officers'] == [769]
              and receipt['outcome'] == 'received_elsewhere' and cargo['cargo_returned'] > 0, receipt)
        check(sum(row['delta'] for row in postings if row['resource']=='grain') ==
              cargo['cargo_returned']+receipt['rations']['remaining'], (arm,postings))
        check(sum(row['delta'] for row in postings if row['resource']=='gold') == choices['carried']['cargo']['gold'],
              (arm,postings))
        # A terminal's latest delivered amount can be zero. The return cargo and
        # linked debits are separate from the original destination's delivery.
        all_options.extend(dict(arm=arm, **p) for p in choices['actual_options'])
        account.append(dict(arm=arm,destination=destination,prior_funding=choices['carried'],
             reroute_sequence=reroute['sequence'],terminal_sequence=receipt['sequence'],
             receive_tick=receipt['end_tick'],days_in_quote=reroute['days'],reusable_turn=receipt['reusable_turn'],
             cargo_returned=cargo['cargo_returned'],ration_remaining=receipt['rations']['remaining'],
             receipt_officers=receipt['received_officers'],convoy_hunger_losses=receipt['hunger_losses'],
             related_postings=postings,actual_consumption=dict(meal),road=ledger,
             open_duties=data['open_responsibilities'],terminal_checksum=sha(folder/'terminal.save.json.gz')))
    check(all(entry == controls[0] for entry in controls[1:]), 'The native alternatives, full state, and RNG must match')
    output.mkdir(parents=True,exist_ok=True)
    save(output/'same-state-audit.json',dict(in_command_state_sha256=controls[0][0], rng=controls[0][1],
          exact_normal_commands=13, exact_shared_prefix=11, candidates=len(controls[0][-1]), arms=account))
    csv_file(output/'same-state-actual-outcomes.csv',[
        {k:r[k] for k in ('arm','destination','receive_tick','days_in_quote','reusable_turn','cargo_returned',
                         'ration_remaining','convoy_hunger_losses')} | dict(r['actual_consumption']) for r in account])
    csv_file(output/'actual-refuge-quotes.csv',all_options)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('trials',type=Path)
    cli.add_argument('prior',type=Path)
    cli.add_argument('output',type=Path)
    args = cli.parse_args()
    review(args.trials,args.prior,args.output)


if __name__ == '__main__':
    main()
