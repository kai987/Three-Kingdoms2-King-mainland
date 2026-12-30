"""Controlled service comparison. The second urgent demand is a test bid, never a natural case."""
import argparse
from collections import Counter
import json
from pathlib import Path

from common import Catalog, HeadlessCampaign, ROOT
from remake import command_books, domestic, faction_economy, grain_market, grain_units, logistics
from remake import logistics_strategy, market_pricing, personnel_reservation as rule, regional_market
from remake import transport_candidates, transport_coordination as scheduler, transport_infrastructure
from remake.transport_allocation import Candidate
from remake.transport_demands import Demand
from v3075_screen import write


def engine():
    return HeadlessCampaign(Catalog(ROOT/'game/data/campaigns/227-02.json'), record_journal=False)


def checkpoint():
    game = engine()
    settings = json.loads((ROOT/'docs/personnel-competition-v3075/opening.json').read_text())
    game.command('new', dict(settings, faction='wu', seed=2026), 0)
    game.command('end_turn', {}, game.revision)
    state = game.state
    domestic.prepare_ai(game, state, 'wei')
    source, front, food = (state.cities[k] for k in ('jiujiang','hefei','runan'))
    policy = logistics._pool(state)['cities'][source.id]['policy']
    policy.update(enabled=True, target_city=None, reserve_officers=len(source.roster.officer_ids)-1)
    source.reserves += front.reserves
    front.reserves, front.grain = 0, 100
    food.gold = 10_000
    for city,stock in ((food,15_000),(source,25_000)):
        state.extension[grain_market.FIELD][city.id] = grain_market._restock(
            stock-10_000, 10_000, market_pricing.month_key(state))
    market_pricing.pool(state)['turn'] = 0
    market_pricing.refresh(state)
    with grain_units.using(state):
        opening = faction_economy.plan(game, state, 'wei', coordinated=True, granary=True)
        food.grain = sum(bill for _, bill, _ in opening.cities[food.id].timeline[:2]) + 10
    game.validate(state)
    return game.export_save(compact=True)


def bids(game):
    state = game.state
    food, source = state.cities['runan'], state.cities['jiujiang']
    plan = faction_economy.plan(game, state, 'wei', coordinated=True, granary=True)
    operation = transport_candidates.Pass(game, state, 'wei', efficient=True)
    need = plan.cities[food.id].timeline[2][1] + 100
    # The current route takes two turns. Stock is needed after receipt.
    due = operation.now + 30
    demand = Demand('wei','city',food.id,1,due,need,need,installments=((due,need),),channels=('local','regional'))
    local = operation._market(demand, plan, set())
    market = regional_market.Planner(game,state,'wei',decision=plan,automatic=True,include_routes=True,coordinated=True)
    offers, _ = market.options(food, need, source=source.id, deadline=30, recovery_reserve=True)
    quote = offers[0]
    # Use the actual posted route/escort/cargo. Both trade and dispatch reprice at execution.
    trip = (quote['days'],quote['return_days'],quote['days'],quote['escort_rations'],None,None)
    regional = operation._market_route(demand,quote,trip,channel='regional',mode=quote['route_mode'],
        cargo=quote['cargo'],rations=quote['escort_rations'],books=2,officer=quote['actor'])
    # Inject only this competing bid to reach the normal allocator's look-ahead branch.
    # It shares the local buyer's city but uses another person and fits the surplus.
    peer_need = Demand('wei','city','guangling',1,30,5,5,installments=((30,5),))
    peer = Candidate(peer_need,'ordinary',food.id,'guangling',(logistics._eligible(game,state,food)[0],),
                     'land',10,10,5,5,5,2,8,8,1,None)
    return plan, operation, [local,regional,peer]


def replay(saved, enabled):
    game = engine()
    game.load_save(saved, 0)
    state = game.state
    if enabled:
        rule.configure(state, rule.VERSION)
    source, front, food = (state.cities[k] for k in ('jiujiang','hefei','runan'))
    events = []
    def record(kind, row):
        if (kind in ('dispatch','receipt','personnel_reservation','transport_departed')
                or kind == 'city_meal_settled' and row['city'] == food.id
                or kind == 'road_march_transition' and row['source'] == source.id):
            events.append(dict(kind=kind, **row))
    def snapshot():
        return dict(turn=state.turn,food=food.grain,gold=food.gold,market=grain_market.row(state,food.id)['stock'],
                    source_gold=source.gold,source_grain=source.grain,
                    source_present=logistics._present_count(game,state,source),front_roster=list(front.roster.officer_ids),
                    books=command_books.remaining(state,'wei'))
    with grain_units.using(state), scheduler.observing(record), logistics_strategy.observing(record):
        opening = snapshot()
        plan, operation, choices = bids(game)
        local, regional, peer = choices
        assert scheduler.select(choices,opening['books'],efficient=True) is regional
        assert rule.compare(game,state,regional,choices,plan,operation.now,opening['books'])
        assert scheduler._try_recovery(game,state,choices,opening['books'],0,operation,Counter(),set(),plan)
        settled = snapshot()
        game.validate(state)
        for _ in range(3):
            game._complete_turn(state)
            transport_infrastructure.synchronize(game,state)
            if state.phase == 'arrivals':
                game._arrivals(state,{})
            game.validate(state)
        return dict(enabled=enabled,save_checksum=saved['checksum'],test_only_peer=True,opening=opening,
                    after_dispatch=settled,after_deadline=snapshot(),events=events)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    dest = parser.parse_args().output
    dest.mkdir(parents=True,exist_ok=False)
    saved = checkpoint()
    write(dest/'input.save.json.gz',saved)
    for enabled in (False,True):
        write(dest/('enabled.json' if enabled else 'disabled.json'),replay(saved,enabled))
