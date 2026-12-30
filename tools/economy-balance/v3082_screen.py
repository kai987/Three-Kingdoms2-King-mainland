"""Screen real unmet city meals against legal wharf service at 30412 decision points."""
import argparse
from collections import defaultdict
from contextlib import contextmanager
from itertools import chain
import json
from pathlib import Path
from unittest.mock import patch

from common import ROOT
from remake import command_books, grain_units, logistics, transport_capacity
from remake import transport_coordination as coordination
from remake import transport_infrastructure as wharf
from remake.campaign import digest
from v3081_analysis import events_at, read
from v3081_observe import engine
from v308_pairs import write

PROTOCOL = json.loads((ROOT / 'docs/wharf-scheduling-v3082/protocol.json').read_text())
WHARF_VERSION = PROTOCOL['screen_version']


def observed(folder, corridor):
    meals, turns = [], {}
    with events_at(folder) as handle:
        for line in handle:
            if b'"stream":"run"' in line:
                row = json.loads(line)['data']
                turns[row['turn']] = row
            elif b'"event":"city_meal_settled"' in line:
                row = json.loads(line)['data']
                if row['city'] in corridor:
                    meals.append(row)
    assert len(turns) == read(folder / 'run.json')['turns']
    return meals, turns


def archived_arms(root, version=WHARF_VERSION):
    return sorted(chain(root.glob(f'discovery/*/{version}'), root.glob(f'holdout/*/{version}')))


def quote_service(game, state, owner, route, source, need, deadline, exportable):
    """Size the largest legal load up to one dated installment."""
    if not command_books.can_spend(state, owner, wharf.ORDER) or not wharf.books_available(state, owner):
        return None, 'books'
    max_load = min(need, grain_units.amount(wharf.STORAGE), exportable)
    if max_load < 1:
        return None, 'source_safety'
    best = None
    high = max_load
    low = 1
    amount = max_load
    blocker = None
    while low <= high:
        offer = wharf.quote(game, state, owner, route, source, [amount], deadline, automatic=True)
        blocker = offer['blocked']
        if not blocker and amount + offer['rations'] > exportable:
            blocker = 'source_safety'
        if not blocker:
            best = offer
            low = amount + 1
        elif blocker in ('source_safety', 'grain_or_capacity', 'storage', 'deadline'):
            high = amount - 1
        else:
            return None, blocker
        amount = (low + high) // 2
    if not best:
        return None, blocker
    return (best, 'eligible') if best['net_low'] else (None, 'no_net_delivery')


def route_at(game, corridor):
    return next(route for route, raw in game.catalog.infrastructure_routes.items()
                if {raw['from'], raw['to']} == set(corridor))


def inspect(game, state, owner, phase, plan, discovered, corridor, route, bill, now):
    target = bill['city']
    source = next(c for c in corridor if c != target)
    end_tick = bill['settlement_tick']
    start = state.cities.get(source)
    end = state.cities.get(target)
    dates = {due: grain for d in discovered if d.kind == 'city' and d.target == target for due, grain in d.installments}
    policy = logistics._pool(state)['cities'][source]['policy'] if start else {}
    forecast = plan.cities.get(target)
    offset = (end_tick - now) // 10
    need = dates.get(end_tick, 0)
    unspent = command_books.unspent(state, owner)
    reserved = wharf.outstanding_books(state, owner)
    row = dict(city=target, source=source, owner=owner, phase=phase, turn=state.turn,
               now=now, due=end_tick, actual_due=bill['required_grain'], actual_missing=bill['missing_grain'],
               source_owner=start.owner if start else None, target_owner=end.owner if end else None,
               target_stock=end.grain if end else None, source_stock=start.grain if start else None,
               source_exportable=plan.budgets.get(source, {}).get('exportable'),
               source_policy_enabled=policy.get('enabled'), policy_target=policy.get('target_city'),
               forecast_need=need, ordinary_inbound=forecast.receipts.get(offset, 0) if forecast else None,
               wharf_inbound=forecast.wharf_receipts.get(offset, 0) if forecast else None,
               conditional_inbound=forecast.conditional_receipts.get(offset, 0) if forecast else None,
               available_books=command_books.remaining(state, owner), unspent_books=unspent,
               outstanding_wharf_books=reserved, already_paid=list(state.extension['command_books']['factions'][owner]['orders']),
               source_dispatches=0)
    if start:
        row['source_dispatches'] = transport_capacity.dispatch_count(state, source)
    if not start or not end:
        reason = 'inactive_endpoint'
    elif start.owner != owner or end.owner != owner:
        reason = 'permission'
    elif not policy['enabled'] or policy['target_city'] not in (None, target):
        reason = 'source_policy'
    elif not need:
        reason = 'no_forecast_gap_at_actual_deadline'
    else:
        offer, reason = quote_service(game, state, owner, route, source, need, end_tick,
                                      row['source_exportable'])
        if offer:
            row['offer'] = offer
            row['no_month_boundary'] = offer['eta'] - now <= 31 - state.day
    return dict(row, reason=reason)


@contextmanager
def observe_scheduler(corridor, route, meals, on_record):
    recover, discover = coordination._run_recovery, coordination._discover
    context = None
    window = PROTOCOL['screen_horizon_turns'] * 10

    def run(game, state, owner, phase):
        nonlocal context
        if phase not in PROTOCOL['screen_phases']:
            return recover(game, state, owner, phase)
        now = (state.turn - 1) * 10
        relevant = [row for row in meals if row['owner'] == owner and now < row['settlement_tick'] <= now + window]
        context = (phase, relevant, now)
        try:
            return recover(game, state, owner, phase)
        finally:
            context = None

    def observe(game, state, owner, plan, priority, additional):
        rows, army, convoys = result = discover(game, state, owner, plan, priority, additional)
        if context:
            phase, relevant, now = context
            for bill in relevant:
                row = inspect(game, state, owner, phase, plan, rows, corridor, route, bill, now)
                on_record(row, game, state)
        return result

    with patch.object(coordination, '_run_recovery', run), patch.object(coordination, '_discover', observe):
        yield


def replay(folder, corridor, output, *, broad=False):
    all_meals, expected = observed(folder, corridor)
    missing = [m for m in all_meals if m['missing_grain']]
    opening = read(folder.parent / 'opening.json.gz')
    metadata = read(folder / 'run.json')
    game = engine(metadata['scenario'])
    game.load_save(opening, 0)
    wharf.initialize(game, game.state, WHARF_VERSION)
    state = game.state
    assert opening['checksum'] == metadata['opening_checksum']
    assert state.extension['ai_logistics_strategy_version'] == 212
    assert state.extension[coordination.FIELD] == 30412
    assert state.extension['transport_capacity']['features']['double_dispatch']
    assert 'personnel_reservation_rules_version' not in state.extension
    initial = game.to_dict()
    del initial['extension'][wharf.FIELD]
    assert digest(initial) == metadata['initial_world']

    output.mkdir(parents=True, exist_ok=False)
    route = route_at(game, corridor)
    valid = []
    turns = []
    until = max(expected) if broad else max(m['settlement_tick'] // 10 + 1 for m in missing)
    with (output / 'decisions.jsonl').open('w') as records:
        def record(row, live, candidate):
            if row['reason'] == 'eligible' and row['actual_missing']:
                # Capture the transaction's candidate state, not the committed
                # Campaign.state from before observe_turn.
                row['offer_id'] = len(valid) + 1
                row['stage_state'] = digest(live.to_dict(candidate))
                row['checkpoint'] = f"turn-{row['turn']}.json.gz"
                checkpoint = output / row['checkpoint']
                if not checkpoint.exists():
                    assert live.state.turn == row['turn']
                    write(checkpoint, live.export_save(compact=True))
                valid.append(row)
            records.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')

        with observe_scheduler(corridor, route, all_meals if broad else missing, record):
            while game.state.turn < until:
                game.command('observe_turn', {}, game.revision)
                domain = game.to_dict()
                domain['extension'].pop(wharf.FIELD)
                prior = expected[game.state.turn]
                assert (digest(domain), domain['rng']) == (prior['world'], prior['rng']), (
                    folder.parent.name, game.state.turn, 'archived replay diverged')
                turns.append(prior)
    write(output / 'result.json', dict(
        scenario=metadata['scenario'], seed=metadata['seed'], opening_checksum=metadata['opening_checksum'],
        corridor=corridor, route=route, archived_meals=len(all_meals), unpaid_meals=missing,
        matched_turns=len(turns), matched_worlds=turns, eligible_unpaid=valid))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior_raw', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('line', type=int, choices=[1, 2, 3])
    args = parser.parse_args()
    corridor = tuple(PROTOCOL['corridor_order'][args.line - 1])
    count = []
    args.output.mkdir(parents=True, exist_ok=True)
    folders = archived_arms(args.prior_raw)
    if not folders:
        parser.error('No paired campaign ledgers at the supplied path')
    for folder in folders:
        meals, _ = observed(folder, corridor)
        gaps = [m for m in meals if m['missing_grain']]
        broad = folder.parent.name == '227-02-2026'
        count.append(dict(case=folder.parent.name, meals=len(meals),
                          total_due=sum(m['required_grain'] for m in meals),
                          total_paid=sum(m['paid_grain'] for m in meals), missing=gaps,
                          selected=bool(gaps or broad)))
        if gaps or broad:
            replay(folder, corridor, args.output / folder.parent.name, broad=broad)
            print(folder.parent.name, [m['settlement_tick'] for m in gaps], flush=True)
    write(args.output / 'meal-inventory.json', count)


if __name__ == '__main__':
    main()
