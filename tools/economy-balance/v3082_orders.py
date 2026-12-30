"""Trace each previously certified duplicate to the contemporaneous funding decision.

Skip exactly one quote in an isolated alternative run. The normal scheduler can
still choose any other legal quote and may submit the original order again later.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import csv
import json
from pathlib import Path
from unittest.mock import patch

from v3081_analysis import events_at, read
from v3081_observe import engine
from v308_pairs import write
from remake import faction_economy, logistics_strategy, transport_capacity
from remake import transport_coordination as scheduler, transport_infrastructure as wharf
from remake.campaign import digest


def world(game):
    domain = game.to_dict()
    domain['extension'].pop(wharf.FIELD)
    return digest(domain)


def events(folder, ids):
    orders, receipts, terminals, expected = {}, {}, {}, {}
    wanted = set(ids)
    with events_at(folder) as stream:
        for line in stream:
            if not any(kind in line for kind in (b'"stream":"schedule"', b'"stream":"run"', b'"stream":"ordinary"')):
                continue
            event = json.loads(line)
            row = event['data']
            if event['stream'] == 'run':
                expected[row['turn']] = row['world']
            elif event['stream'] == 'ordinary':
                ident = f"c{row['id']}"
                if ident in wanted:
                    if event['event'] == 'terminal':
                        terminals[ident] = row
                    if event['event'] == 'delivery':
                        receipts.setdefault(ident, []).append(row)
            elif event['event'] == 'dispatch':
                ident = f"c{row['convoy']}" if row['convoy'] is not None else f"l{event['seq']}"
                if ident in wanted:
                    orders[ident] = row
    return orders, receipts, terminals, expected


def fork(saved, scenario, spec, ident, earlier, expected, *, skip, end):
    game = engine(scenario)
    game.load_save(saved, 0)
    paid, meal_log, captures = Counter(), [], []
    commit = scheduler._commit

    def intercept(live, state, candidate):
        d = candidate.demand
        if not captures and state.turn == spec['turn'] and d.episode == spec['demand_id'] and (
                candidate.channel, candidate.source, candidate.target, candidate.load, candidate.escorts,
                candidate.arrival) == (spec['channel'], spec['source'], spec['target'], spec['load'],
                                        tuple(spec['escorts']), spec['arrival']):
            if ident.startswith('c'):
                assert state.extension['logistics']['next_id'] == int(ident[1:])
            plan = faction_economy.plan(live, state, d.owner, granary=True, coordinated=True)
            forecast = plan.cities[d.target]
            captures.append(dict(state=digest(live.to_dict(state)), city_stock=state.cities[d.target].grain,
                                 reserved=plan.budgets[d.target]['reserved_grain'], dated_gaps=d.installments,
                                 inbound=forecast.receipts, conditional=forecast.conditional_receipts,
                                 projections=[r for r in forecast.convoy_receipts if f"c{r['convoy']}" in earlier],
                                 timeline=forecast.timeline, requested=d.requested, remaining=d.remaining))
            if skip:
                return False, False, 'single_quote_replay'
        return commit(live, state, candidate)

    def observer(event, row):
        if event == 'city_meal_settled':
            paid.update(due=row['required_grain'], paid=row['paid_grain'], missing=row['missing_grain'])
            if row['owner'] == spec['owner'] and row['city'] == spec['target']:
                meal_log.append([row['settlement_tick'], row['required_grain'], row['paid_grain'], row['missing_grain']])
        elif event == 'unit_meal_settled' and row['unit_kind'] == 'convoy':
            paid.update(escort_grain=row['paid_grain'], escort_hunger_losses=row['losses'])
        elif event == 'departure':
            paid.update(dispatches=1, books=row['command_books'])
    with ExitStack() as stack:
        stack.enter_context(patch.object(scheduler, '_commit', intercept))
        stack.enter_context(logistics_strategy.observing(observer))
        stack.enter_context(transport_capacity.observing(observer))
        while game.state.turn < end and game.state.phase != 'finished':
            game.command('observe_turn', {}, game.revision)
            if not skip:
                assert world(game) == expected[game.state.turn], (scenario, ident, game.state.turn)
    assert len(captures) == 1, (scenario, ident, 'decision did not match')
    return dict(decision=captures[0], totals=dict(paid), target_meals=meal_log, end=game.state.turn)


def trace_case(args):
    folder, output, certs = args
    related = {k for c in certs for k in [c['order'], *c['related'].split('|')]}
    orders, receipts, terminals, expected = events(folder, related)
    assert set(orders) == related
    game = engine(certs[0]['scenario'])
    game.load_save(read(folder.parent / 'opening.json.gz'), 0)
    wharf.initialize(game, game.state, 308)
    output.mkdir(parents=True, exist_ok=False)
    for cert in sorted(certs, key=lambda x: int(x['turn'])):
        ident = cert['order']
        order = orders[ident]
        turn = int(cert['turn'])
        while game.state.turn < turn:
            game.command('observe_turn', {}, game.revision)
            assert world(game) == expected[game.state.turn]
        saved = game.export_save(compact=True)
        write(output / f'turn-{turn}.json.gz', saved)
        earlier = cert['related'].split('|')
        end = min(int(cert['last_installment']) // 10 + 1, max(expected))
        arms = [fork(saved, cert['scenario'], order, ident, earlier, expected, skip=alt, end=end) for alt in (False, True)]
        assert arms[0]['decision'] == arms[1]['decision']
        write(output / f'{ident}.json', dict(certificate=cert, opening=saved['checksum'], earlier=[
              dict(id=k, order=orders[k], receipts=receipts.get(k, []), terminal=terminals.get(k)) for k in earlier],
              order=order, receipts=receipts.get(ident, []), terminal=terminals.get(ident), control=arms[0], skip_once=arms[1]))
    return folder.parent.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--workers', type=int, default=5)
    args = parser.parse_args()
    groups = defaultdict(list)
    with (args.archive / 'summary/data/overlapping-orders.csv').open() as handle:
        for c in csv.DictReader(handle):
            if c['version'] == '308' and c['confirmed'] == '1':
                groups[c['stage'], f"{c['scenario']}-{c['seed']}"].append(c)
    jobs = [(args.archive / 'raw' / stage / case / '308', args.output / case, certs)
            for (stage, case), certs in groups.items()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for case in pool.map(trace_case, jobs):
            print(case, flush=True)


if __name__ == '__main__':
    main()
