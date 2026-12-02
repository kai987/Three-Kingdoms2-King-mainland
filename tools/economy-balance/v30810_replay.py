"""Same-checkpoint experiments. Diagnostic overrides are confined to the observation process."""
import argparse
from collections import Counter
from copy import deepcopy
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from common import to_json
from remake import command_books, facilities, faction_economy, grain_market, logistics
from remake import monsoon_cargo, monsoon_followup, transport_candidates, transport_coordination as scheduler
from remake.campaign import digest
from v3081_observe import Recorder, engine
from v3086_results import read
from v308_pairs import write


def public_snapshot(game, state, city, plan):
    target = state.cities[city]
    forecast = plan.cities[city]
    inbound = []
    for item in forecast.convoy_receipts:
        row = next(r for r in state.extension['logistics']['convoys'] if r['id'] == item['convoy'])
        inbound.append(dict(item, monsoon=monsoon_cargo.shipment_view(game, state, row)))
    budget = plan.budgets[city]
    return dict(grain=target.grain, gold=target.gold, owner=target.owner,
                market=deepcopy(grain_market.row(state, city)), wages=budget['wage_gold'],
                books=command_books.remaining(state, target.owner), inbound=inbound,
                timeline=forecast.timeline, gaps=forecast.gaps, next_cost=forecast.timeline[0][1])


def summary_row(row):
    return dict(scheduler._row_view(row), installments=list(row.demand.installments),
                current_deadline=row.demand.deadline, remaining=row.demand.remaining)


def replay(save, out, city, ident, start, end, mode, archive_turns=None):
    saved = read(save)
    game = engine(saved['scenario'].removeprefix('mainland'))
    game.load_save(saved, 0)
    if mode == 'followup':
        monsoon_followup.configure(game.state,monsoon_followup.VERSION)
        game.validate(game.state)
    assert start == game.state.turn
    recorder = Recorder()
    decisions, phases, days = [], [], []
    totals = Counter()
    target_convoys = {}
    active, changed = False, False
    real_recovery, real_select, real_dispatch = scheduler._try_recovery, scheduler.select, scheduler.run

    route_by_token, public_routes = {}, {}
    candidate_pass = transport_candidates.Pass
    granary_quote = candidate_pass._granary_quote
    ordinary = candidate_pass._ordinary
    market_route = candidate_pass._market_route

    def note_granary(operation, network, option, demand, trip):
        result = granary_quote(operation, network, option, demand, trip)
        if result and demand.target == city and operation.state.turn == start:
            route_by_token[result['token']] = option['route']
        return result

    def track(candidate, route):
        if candidate and route:
            interval = monsoon_cargo.arrival_range(route, candidate.net)
            public_routes[id(candidate)] = (candidate, dict(path=route['path'], interval=interval,
                low=interval['low'] if interval else candidate.conservative_net,
                high=interval['high'] if interval else candidate.net))
        return candidate

    def note_ordinary(operation, demand, plan, raw, back):
        candidate = ordinary(operation, demand, plan, raw, back)
        if operation.state.turn == start and demand.target == city:
            return track(candidate,raw[3])
        return candidate

    def note_market(operation, demand, quote, trip, **details):
        candidate = market_route(operation, demand, quote, trip, **details)
        if operation.state.turn == start and demand.target == city:
            route = route_by_token.get(quote['token'])
            if details['channel'] == 'regional' and operation.regional:
                route = operation.regional.route_details[quote['token']][0]
            return track(candidate,route)
        return candidate

    def offer(row):
        result = summary_row(row)
        if id(row) in public_routes:
            result['public_route'] = public_routes[id(row)][1]
        return result

    def recovery(g, state, choices, books, reserve, operation, work, refused, plan):
        def select(options, available, **kwargs):
            nonlocal active, changed
            winner = real_select(options, available, **kwargs)
            if not winner or state.turn != start:
                return winner
            if not active and (winner.demand.kind == 'city' and winner.target == city and winner.mode
                               and logistics._pool(state)['next_id'] == ident):
                active = True
                options_here = [r for r in options if r.demand == winner.demand]
                local = real_select([r for r in options_here if r.channel == 'local'], available, **kwargs)
                decisions.append(dict(turn=state.turn, world=digest(g.to_dict(state)), rng=g.to_dict(state)['rng'],
                    selected=offer(winner), alternatives=[offer(r) for r in options_here],
                    payable_local=summary_row(local) if local else None,
                    public=public_snapshot(g, state, city, plan)))
                if mode == 'route' and id(winner) in public_routes:
                    original = public_routes[id(winner)][1]
                    alternatives = [r for r in options_here if id(r) in public_routes and
                        public_routes[id(r)][1]['low'] > original['high'] and
                        r.conservative_arrival <= winner.conservative_arrival and r.rations <= winner.rations
                        and r.gold <= winner.gold and r.command_books <= winner.command_books]
                    better = real_select(alternatives, available, **kwargs)
                    if better:
                        changed = True
                        return better
                if mode == 'local' and local is not None:
                    changed = True
                    return local
            if active and mode == 'wait' and winner.demand.kind == 'city' and winner.target == city and winner.mode:
                changed = True
                return real_select([r for r in options if not (
                    r.demand.kind == 'city' and r.target == city and r.mode)], available, **kwargs)
            return winner
        with patch.object(scheduler, 'select', select):
            return real_recovery(g, state, choices, books, reserve, operation, work, refused, plan)

    def phase(g, state, owner, name):
        if city == 'wuling' and owner == state.cities[city].owner:
            plan = faction_economy.plan(g, state, owner, granary=True, coordinated=True)
            snap = public_snapshot(g, state, city, plan)
            quote = facilities.emergency_quote(g, state, state.cities[city], snap['next_cost'])
            phases.append(dict(turn=state.turn, phase=name, quote=quote, **snap))
        return real_dispatch(g, state, owner, name)

    with ExitStack() as stack:
        recorder.install(stack)
        stack.enter_context(patch.object(candidate_pass, '_granary_quote', note_granary))
        stack.enter_context(patch.object(candidate_pass, '_ordinary', note_ordinary))
        stack.enter_context(patch.object(candidate_pass, '_market_route', note_market))
        stack.enter_context(patch.object(scheduler, '_try_recovery', recovery))
        stack.enter_context(patch.object(scheduler, 'run', phase))
        for turn in range(start, end+1):
            with recorder.audit.command(game, 'observe_turn'):
                game.command('observe_turn', {}, game.revision)
            world = game.to_dict()
            world_hash = digest(world)
            if archive_turns is not None and mode != 'followup' and not changed:
                assert world_hash == archive_turns[turn-1]['world'] and world['rng'] == archive_turns[turn-1]['rng'], turn
            ledger = []
            for event in sorted(recorder.rows, key=lambda e:e['seq']):
                kind = event['event']
                row = event.get('data', event)
                if kind == 'city_meal_settled':
                    totals['all_unpaid'] += row['missing_grain']
                    if row['city'] == city or row['city'] == 'wuling' and city == 'fufeng':
                        if row['city'] != city:
                            ledger.append(['wuling_meal', row])
                            continue
                        ledger.append([kind, row])
                        totals['unpaid'] += row['missing_grain']
                        totals['due'] += row['required_grain']
                        totals['paid'] += row['paid_grain']
                elif kind == 'unit_meal_settled' and row['unit_kind'] == 'convoy':
                    totals['escort_rations'] += row['paid_grain']
                    totals['escort_days'] += row['escorts']
                    totals['escort_losses'] += row['losses']
                    if row['unit_id'] in target_convoys:
                        target_convoys[row['unit_id']]['rations'] += row['paid_grain']
                        target_convoys[row['unit_id']]['person_days'] += row['escorts']
                elif kind in ('dispatch','dispatch_failed') and row['demand_target'] == city:
                    ledger.append([kind,row])
                    totals['target_support_books'] += row['books_used']
                elif kind == 'departure' and row['target'] == city:
                    target_convoys[row['id']] = dict(turn=turn, source=row['source'], load=row['cargo']['grain'],
                        officers=row['officers'], rations=0, person_days=0, receipt=0, terminal=None)
                elif kind in ('delivery','terminal') and row['id'] in target_convoys:
                    if kind == 'delivery':
                        target_convoys[row['id']]['receipt'] += row['cargo']['grain']
                    else:
                        target_convoys[row['id']]['terminal'] = row
                elif kind == 'posting' and row['city'] == city and row['resource'] in ('grain','gold','ownership'):
                    ledger.append([kind,{k:row[k] for k in ('resource','category','delta','balance_before','balance_after','seq')}])
            days.append(dict(turn=turn, world=world_hash, rng=world['rng'], ledger=ledger))
            recorder.rows.clear()
    assert not recorder.audit.errors
    if ident:
        assert len(decisions) == 1, (ident, len(decisions))
    out.parent.mkdir(parents=True, exist_ok=True)
    write(out,dict(city=city, id=ident, mode=mode, start=start, end=end, input_checksum=saved['checksum'],
        diagnostic_override=changed, decisions=decisions, phases=phases, turns=days, totals=dict(totals), transports=target_convoys))


def reference(folder):
    from v3081_analysis import events_at
    import json
    with events_at(folder) as events:
        return [json.loads(line)['data'] for line in events if b'"stream":"run"' in line]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('save',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('city')
    parser.add_argument('id',type=int)
    parser.add_argument('start',type=int)
    parser.add_argument('end',type=int)
    parser.add_argument('mode',choices=['normal','wait','local','route','followup'])
    parser.add_argument('--reference',type=Path)
    args=parser.parse_args()
    replay(args.save,args.out,args.city,args.id,args.start,args.end,args.mode,
           reference(args.reference) if args.reference else None)
