"""Run the preregistered long campaigns through the normal observer command."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import gzip
import json
from pathlib import Path
from time import process_time

from common import ROOT, TOOL_ROOT
from remake import observer, grain_timing, logistics_strategy, staging_supply, strategic_granary
from remake import transport_capacity, transport_coordination, transport_infrastructure
from remake.campaign import digest
from remake.march_core import backend_status
from v3081_observe import engine
from v308_pairs import write

PROTOCOL = json.loads((TOOL_ROOT / 'docs/long-campaign-v3085/protocol.json').read_text())


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def opened(scenario, seed):
    game = engine(scenario)
    rules = json.loads((ROOT / PROTOCOL['opening']).read_text())
    game.command('new', dict(rules, seed=seed), 0)
    ext = game.state.extension
    assert ext['ai_logistics_strategy_version'] == 212 and transport_capacity.enabled(game.state, 'double_dispatch')
    assert ext[transport_coordination.FIELD] == 30412 and ext[transport_infrastructure.FIELD] == 3043
    assert not ext.get('personnel_reservation_rules_version') and not ext.get(grain_timing.FIELD)
    return game


class Receipts:
    def __init__(self):
        self.totals = Counter()
        self.meals = []
        self.moves = []

    def meal(self, name, row):
        if name not in ('city_meal_settled', 'unit_meal_settled'):
            return
        kind = row.get('unit_kind', 'city')
        for field in ('required_grain', 'paid_grain', 'missing_grain', 'losses'):
            self.totals[kind + '_' + field] += row.get(field, 0)
        if kind == 'city':
            self.totals['short_city_turns'] += int(row['missing_grain'] > 0)
        else:
            self.totals[kind + '_hungry_days'] += int(row['hunger_day'])
        self.meals.append((kind, row.get('unit_id', row.get('city')), row['owner'],
                           row.get('tick', row.get('settlement_tick')), row['required_grain'],
                           row['paid_grain'], row['missing_grain'], row.get('losses', 0)))

    def transport(self, name, row):
        if name in ('departure', 'delivery', 'terminal', 'reroute', 'reroute_blocked'):
            self.moves.append(dict(event=name, **row))


def census(state):
    convoys = {}
    for row in state.extension['logistics']['convoys']:
        leg = row['journeys'][-1]
        supply = leg['supply']
        convoys[row['id']] = dict(start=row['journeys'][0]['departure_turn'], source=row['source'],
            target=row['target'], owner=row['owner'], status=row['status'], reason=row['reason'],
            leg=len(row['journeys']), progress=supply['route_days'], distance=leg['quote']['days'],
            destination=leg['target'], destination_owner=state.cities[leg['target']].owner,
            escorts=row['officers'], ration=supply['remaining'], cargo=row['cargo']['grain'])
    promises = [dict(army=row['army'], city=row['city'], grain=row['reserved'], expires=row['expires'])
                for row in staging_supply.active(state)]
    granary = [dict(id=row['id'], source=row['source'], target=row['target'],
                    grain=row['load'] + row['rations']) for row in strategic_granary.commitments(state)]
    wharves = [dict(id=row['id'], escort=row['escort']) for row in transport_infrastructure.jobs(state)]
    return dict(convoys=convoys, staging=promises, granary=granary, wharves=wharves,
                marches=[dict(id=row['id'], officers=row['officers']) for row in state.extension['travel']['marches']])


def run(args):
    scenario, seed, root, limit, checkpoint = args
    game = opened(scenario, seed)
    opening_year = game.state.year
    if checkpoint:
        game.load_save(json.loads(gzip.decompress(checkpoint.read_bytes())), game.revision)
    directory = root / f'{scenario}-{seed}'
    directory.mkdir(parents=True, exist_ok=False)
    def save(step):
        write(directory / f'turn-{step:03}.json.gz', game.export_save(compact=True))
    initial = game.state.turn - 1
    save(initial)
    with ExitStack() as stack:
        output = stack.enter_context(gzip.open(directory / 'turns.jsonl.gz', 'wt', encoding='utf8', compresslevel=3))
        meals = stack.enter_context(gzip.open(directory / 'meals.jsonl.gz', 'wt', encoding='utf8', compresslevel=3))
        while game.state.turn - 1 < limit and game.state.phase != 'finished':
            previous = game.state
            step = previous.turn - 1
            if (previous.year - opening_year in PROTOCOL['browser_year_offsets'] + [9, 19]
                    and [previous.month, previous.day] in PROTOCOL['browser_windows']):
                save(step)
            rec = Receipts()
            with logistics_strategy.observing(rec.meal), transport_capacity.observing(rec.transport):
                start = process_time()
                game.command('observe_turn', {}, game.revision)
                cpu = process_time() - start
            state = game.state
            completed = state.turn - 1
            if completed != step + 1 and state.phase != 'finished':
                raise ValueError('Observer did not advance one turn')
            domain = game.to_dict()
            snapshot = census(state)
            row = dict(step=step + 1, before=[previous.year, previous.month, previous.day],
                       after=[state.year, state.month, state.day], world=digest(domain), rng=domain['rng'],
                       meals=digest(rec.meals), receipts=digest(rec.moves), totals=rec.totals,
                       moves=rec.moves, phase=state.phase, cpu=cpu, **snapshot)
            output.write(encoded(row) + '\n')
            meals.write(encoded(rec.meals) + '\n')
            if completed and completed % 36 == 0:
                print(scenario, seed, completed, flush=True)
            if completed in (90, 180, 360, 540, 720) or state.phase == 'finished':
                save(completed)
    final = game.state
    save(final.turn - 1)
    write(directory / 'run.json', dict(scenario=scenario, seed=seed, initial=initial, steps=final.turn-1,
          limit=limit, phase=final.phase, winner=observer.winner(final),
          catalog_sha256=game.catalog.sha256, backend=backend_status()['engine']))
    return directory.name


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--cases', nargs='+', help='SCENARIO:SEED (default: registered screen)')
    parser.add_argument('--turns', type=int, default=PROTOCOL['screen_turns'])
    parser.add_argument('--resume', type=Path, help='screen root containing the original turn-180 saves')
    parser.add_argument('--workers', type=int, default=4)
    opts = parser.parse_args()
    cases = ([entry.rsplit(':', 1) for entry in opts.cases] if opts.cases else
             [(sc, seed) for sc in PROTOCOL['scenarios'] for seed in PROTOCOL['seeds']])
    arguments = [(sc, int(seed), opts.output, opts.turns,
                  opts.resume / f'{sc}-{seed}/turn-180.json.gz' if opts.resume else None)
                 for sc, seed in cases]
    with ProcessPoolExecutor(max_workers=opts.workers) as pool:
        for name in pool.map(run, arguments):
            print(name, 'finished', flush=True)
