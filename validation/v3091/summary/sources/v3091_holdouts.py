"""Measure real orders, city and unit meals and arrivals on preregistered campaigns."""
import argparse
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import ROOT, to_json
from remake import command_books, march_supply, facilities
from remake.campaign import digest
from v302_audit import Audit
from v3081_observe import engine
from v3086_results import read
from v308_pairs import write
from v309_observe import Ledger, metrics
from v3091_advance_buy import install as advance_buy

PROTOCOL = read(ROOT / 'docs/frontline-provision-v3091/protocol.json')


class Expenses(Ledger):
    def __init__(self):
        super().__init__()
        self.unit = None
        self.costs = Counter()

    def meal(self, name, row):
        super().meal(name, row)
        if name == 'unit_meal_settled' and row['unit_kind'] == 'convoy':
            assert self.unit['id'] == row['unit_id']
            self.costs['escort_person_days'] += len(self.unit['officers'])
            self.costs['escort_rations'] += row['paid_grain']

    def writerow(self, row):
        if row['resource'] == 'gold' and row['delta'] < 0:
            self.costs['gold_debit/' + row['site']] -= row['delta']

    def install(self, stack):
        super().install(stack)
        settle = facilities._settle_grain_trade
        def trade(game, state, city, actor, direction, batches, grain, gold, rate, **kwargs):
            result = settle(game,state,city,actor,direction,batches,grain,gold,rate,**kwargs)
            if direction == 'buy':
                self.costs['city_grain_purchase_gold'] += result['gold']
                self.costs['city_grain_purchased'] += result['grain']
            return result
        stack.enter_context(patch.object(facilities,'_settle_grain_trade',trade))
        advance = march_supply.advance_unit
        spend = command_books.spend
        def day(game, state, unit, *args, **kwargs):
            previous, self.unit = self.unit, unit
            try:
                return advance(game, state, unit, *args, **kwargs)
            finally:
                self.unit = previous
        def order(state, city, kind, **kwargs):
            paid = spend(state, city, kind, **kwargs)
            self.costs['books/' + kind] += paid
            return paid
        stack.enter_context(patch.object(march_supply, 'advance_unit', day))
        stack.enter_context(patch.object(command_books, 'spend', order))


def run(out, index, mode):
    case = PROTOCOL['independent'][index]
    folder = out / (case['scenario'] + '-' + str(case['seed']))
    folder.mkdir(parents=True, exist_ok=True)
    game = engine(case['scenario'])
    opening = folder / 'opening.json.gz'
    if mode == 'prepare':
        rules = read(ROOT / 'docs/personnel-competition-v3075/opening.json')
        game.command('new', dict(rules, seed=case['seed']), 0)
        write(opening, game.export_save(compact=True))
        return
    game.load_save(read(opening), 0)
    costs = Expenses()
    audit = Audit(costs)
    if mode == 'advance':
        folder = folder/'advance'
        folder.mkdir(exist_ok=True)
    turns, events, intervention = [], [], []
    with ExitStack() as hooks:
        if mode in ('observed','advance'):
            costs.install(hooks)
            hooks.enter_context(audit.install())
        if mode == 'advance':
            advance_buy(hooks,game,costs,intervention)
        for _ in range(case['turns']):
            if mode in ('observed','advance'):
                with audit.command(game, 'observe_turn'):
                    game.command('observe_turn', {}, game.revision)
            else:
                game.command('observe_turn', {}, game.revision)
            state = game.to_dict()
            turns.append(dict(turn=game.state.turn, world=digest(state), rng=state['rng'],
                              battles=game.state.battle_counter, costs=dict(costs.costs)))
            events.extend(costs.rows)
            costs.costs.clear()
            costs.rows.clear()
            if game.state.phase == 'finished':
                break
    write(folder / (mode + '-turns.json.gz'), turns)
    write(folder / (mode + '-terminal.json.gz'), game.export_save(compact=True))
    if mode in ('observed','advance'):
        assert not audit.errors
        write(folder / 'events.json.gz', events)
        measured, trips = metrics(events, game.state.turn)
        write(folder / 'reinforcements.json.gz', trips)
        combined = Counter()
        for turn in turns:
            combined.update(turn['costs'])
        to_json(folder / 'summary.json', dict(case, **measured, intervention=intervention,costs=dict(combined),
                                              battles=game.state.battle_counter, actual_turns=len(turns)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('index', type=int, choices=[0, 1])
    parser.add_argument('mode', choices=['prepare', 'plain', 'observed','advance'])
    args = parser.parse_args()
    run(args.out, args.index, args.mode)
