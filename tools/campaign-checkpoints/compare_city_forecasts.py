"""Replay public observer saves through scalar and batched forecasts on the same native engine."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'source'))
from remake import command_books, faction_economy
from remake.campaign import digest
from remake.march_core import using_backend
from remake.session import CampaignSession


def replay(catalog, save, turns, native_forecast):
    session = CampaignSession([catalog], record_journal=False)
    session.load_save(save, 0)
    records = []
    spent = command_books.spend
    batched = faction_economy._forecast_batch
    orders = []
    actions = []
    report = session.game._report_ai

    def report_action(state, city, action, target=None):
        report(state, city, action, target)
        actions.append((state.turn, city.owner, city.id, action, target))

    calls = sent = 0
    invoke = faction_economy.ai_core.invoke

    def count_call(operation, **kwargs):
        nonlocal calls, sent
        if operation == 'city_grain_forecasts':
            calls += 1
            sent += len(kwargs['cities'])
        return invoke(operation, **kwargs)

    batches = cities = 0

    def spend(state, city, kind, **kwargs):
        cost = spent(state, city, kind, **kwargs)
        orders.append((city.owner, city.id, kind, cost))
        return cost

    def forecast(game, state, jobs, horizon):
        nonlocal batches, cities
        expected = {key: faction_economy._forecast(game, state, state.cities[key], row, inbound,
                    held, horizon, income, docks) for key, (row, inbound, held, income, docks) in jobs.items()}
        if jobs:
            batches += 1
            cities += len(jobs)
        if native_forecast:
            actual = batched(game, state, jobs, horizon)
            if actual != expected:
                raise AssertionError((state.turn, next(key for key in jobs if actual[key] != expected[key])))
            return actual
        return expected

    with (patch.object(faction_economy, '_forecast_batch', forecast),
          patch.object(faction_economy.ai_core, 'invoke', count_call),
          patch.object(session.game, '_report_ai', report_action),
          patch.object(command_books, 'spend', spend)):
        for _ in range(turns):
            orders.clear()
            actions.clear()
            batches = cities = 0
            view = session.command('observe_turn', {}, session.revision)
            saved = session.export_save()
            state = saved['state']
            records.append(dict(turn=state['turn'], batches=batches, cities=cities, orders=len(orders),
                                reported_actions=len(actions),
                                order_digest=digest([orders, actions, state['extension'].get('ai_strategy')]),
                                rng=state['rng'], save=saved['checksum'], view=digest(view)))
    return records, dict(abi_calls=calls, city_inputs=sent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('saves', type=Path, nargs='+')
    parser.add_argument('--turns', type=int, default=7)
    args = parser.parse_args()
    with using_backend('rust'):
        for path in args.saves:
            save = json.loads(path.read_bytes())
            catalog = ROOT / 'game/data/campaigns' / (save['scenario'].removeprefix('mainland') + '.json')
            reference, _ = replay(catalog, save, args.turns, False)
            actual, work = replay(catalog, save, args.turns, True)
            if actual != reference:
                raise AssertionError((path.name, 'order, RNG, forecast count or checksum diverged'))
            print(json.dumps(dict(scenario=save['scenario'], turns=actual, **work)), flush=True)


if __name__ == '__main__':
    main()
