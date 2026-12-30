"""Price two existing services using only the current decision state."""
from dataclasses import replace

from remake import city_economy, granary_planning
from remake import army_relief, command_books, facilities, faction_economy, grain_dispatch
from remake import strategic_granary, transport_candidates, transport_coordination as scheduler
from remake.transport_demands import Demand, city_shortage
from v309_replay import projected_meal

CITIES = ('wuling', 'nanjun', 'nanxiang')


def city_facts(game, state, plan, key, departing=(), load=0):
    city = state.cities[key]
    f = plan.cities[key]
    now = army_relief._calendar_tick(state)
    budget = projected_meal(game, state, city, departing, load)
    available = max(0, city.grain - plan.budgets[key]['reserved_grain'] - load)
    timeline = f.timeline
    if departing:
        # Reprice subsequent meals with the officers and soldiers actually leaving.
        row = dict(plan.budgets[key], active=budget['active_after'])
        row['garrison'] = city_economy.garrison_grain_cost(game.catalog.data, key, state.year,
                                         state.month, row['active'], city.reserves)
        year, month0 = divmod(state.year*12+state.month, 12)
        income = city_economy.monthly_income(game, key, state, date=(year,month0+1))
        timeline = faction_economy._forecast(game,state,city,row,f.receipts,
                            row['reserved_grain'],3,income,f.wharf_receipts).timeline
    installments = []
    # Use physical grain and dated reliable receipts. Unposted production is separate.
    for ahead in range(1, 4):
        due = budget['projected_due'] if ahead == 1 else timeline[ahead-1][1]
        before = available + f.wharf_receipts.get(ahead, 0)
        gap = max(0, due - before)
        inbound = f.receipts.get(ahead, 0)
        installments.append(dict(tick=now+10*ahead, before=before, due=due, gap=gap,
                                 reliable_before=f.wharf_receipts.get(ahead, 0), reliable_after=inbound))
        available = max(0, before - due) + inbound
    return dict(grain=city.grain, gold=city.gold, reserved=plan.budgets[key]['reserved_grain'],
                meal=budget, installments=installments, convoys=f.convoy_receipts,
                conditional=f.conditional_receipts, posted_production_in_budget=0)


def demand_for(state, target, city):
    gaps = tuple((i['tick'], i['gap']) for i in city['installments'] if i['gap'])
    if not gaps:
        return None
    amount = sum(n for _, n in gaps)
    return Demand(state.cities[target].owner, 'city', target, 1, gaps[0][0], amount, amount,
                  installments=gaps, channels=('local','ordinary'), created=state.turn)


def ordinary_offers(game, state, plan, op, demand, source):
    groups, blockers = grain_dispatch._donors(game, state, plan, coordinated=True, reserve=op.features['reserve'])
    only = {key:[r for r in rows if r[0] == source] for key, rows in groups.items()}
    if source in blockers:
        return [], {blockers[source]:1}
    returns = {}
    options, errors = grain_dispatch._options(game, state, plan, [demand.target], route_cache={},
                   returns=returns, donors=(only, {}), reserve=op.features['reserve'])
    offered = []
    for r in options[demand.target]:
        quote = op._ordinary(demand, plan, r, returns[source,demand.target,r[2]])
        if quote is not None:
            offered.append(quote)
    return offered, dict(errors.get(demand.target, {}))


def source_offers(game, state, plan, op, demand, source, protected=0):
    offers, reasons = ordinary_offers(game, state, plan, op, demand, source)
    if not strategic_granary.enabled(state, 'proactive'):
        return offers, reasons
    network = granary_planning.Network(game, state, plan.owner, plan, automatic=True)
    options = network.collect([demand.target], sources=[source], urgent_targets=[demand.target], include_return=True)
    for raw in options.get(demand.target, ()):
        trip = op.trip(raw['route'], raw['return_quote'], [raw['escort']], strict=True)
        if not trip:
            continue
        usable = [(t, n) for t, n in demand.installments if t > op._arrival(trip[2])]
        if not usable:
            continue
        claim = replace(demand, deadline=usable[0][0], installments=tuple(usable),
                        requested=sum(n for _, n in usable), remaining=sum(n for _, n in usable))
        # Reserve the Nanxiang load and its round trip before sizing an additional shipment.
        raw = dict(raw, limit=min(raw['limit'], raw['free'] - protected - trip[3]))
        quote = op._granary_quote(network, raw, claim, trip) if raw['limit'] > 0 else None
        if quote:
            candidate = op._market_route(claim, quote, trip, channel='granary', mode=quote['mode'],
                                         cargo=quote['load'], rations=quote['rations'], books=1,
                                         officer=quote['escort'])
            if candidate and candidate.conservative_net:
                offers.append(candidate)
    for reason, count in network.rejected[demand.target].items():
        reasons['granary/' + reason] = count
    return [r for r in offers if r.conservative_net], reasons


def assess(game, state, phase, departing=(), load=0):
    owner = state.cities['wuling'].owner
    now = army_relief._calendar_tick(state)
    plan = faction_economy.plan(game, state, owner, granary=strategic_granary.enabled(state), coordinated=True)
    cities = {key:city_facts(game, state, plan, key, departing if key=='wuling' else (),
                   load if key=='wuling' else 0) for key in CITIES if key in plan.cities}
    target = 'wuling'
    f = cities[target]
    need = demand_for(state, target, f)
    headroom = command_books.remaining(state,owner) - scheduler._reserved_books(state,owner) - bool(departing)
    strategy = state.extension['ai_strategy'].get(owner, {})
    orders = [o for o in strategy.get('orders', []) if o['march_id'] is None and o['departure_turn']>=state.turn]
    assigned = set(departing) | {i for o in orders for i in o['officers']}
    op = transport_candidates.Pass(game,state,owner,efficient=True,features=state.extension[scheduler.POOL]['features'])
    # The capacity probe uses one unit if there is no shortage. It can never be committed.
    amount = need.remaining if need else 1
    probe = Demand(owner,'city',target,1,now+300,amount,amount,installments=((now+300,amount),))
    market = facilities.emergency_quote(game,state,state.cities[target],amount)
    local = op._market(need or probe,plan,assigned)
    source = 'nanjun'
    routes, reasons = source_offers(game,state,plan,op,probe,source) if source in cities else ([],{'ownership':1})
    offers = []
    if local: offers.append(local)
    protect = 0
    nx = cities.get('nanxiang')
    if nx:
        their_need = demand_for(state,'nanxiang',nx)
        existing = city_shortage(game, state, plan, 'nanxiang')
        if existing and existing.remaining:
            # Include outstanding dated demand beyond the three-meal screening window.
            dated = dict(their_need.installments if their_need else ())
            for tick, amount in existing.installments:
                dated[tick] = max(dated.get(tick, 0), amount)
            dates = tuple(sorted(dated.items()))
            their_need = replace(existing, priority=1, installments=dates, deadline=dates[0][0],
                                 remaining=sum(dated.values()), requested=sum(dated.values()))
        if their_need and source in cities:
            promised, _ = source_offers(game,state,plan,op,their_need,source)
            covering = [r for r in promised if r.conservative_net >= their_need.after(r.conservative_arrival)
                        and r.original_effect and r.conservative_arrival < their_need.deadline]
            if covering:
                protect = min(r.load+r.rations for r in covering)
            else:
                # Keep the payable contribution for original unmet installments. Never count an
                # unshipped quote as a receipt for Nanxiang. Later actual meals are checked too.
                protect = max((r.load+r.rations for r in promised),default=0)
    if need and source in cities:
        offers.extend(source_offers(game,state,plan,op,need,source,protect)[0])
    selected = {}
    details = []
    for row in sorted(offers, key=lambda r:(r.conservative_arrival, -r.conservative_net, r.rations, r.channel)):
        reason = None
        if need is None: reason = 'no_current_forecast_gap'
        elif row.command_books > headroom: reason = 'command_books'
        elif not need.after(row.conservative_arrival): reason='after_forecast_meals'
        elif row.channel == 'ordinary' and (row.load+row.rations+row.offer['floor']+protect > cities[source]['grain']):
            reason='competes_with_nanxiang_or_source_floor'
        elif row.channel in ('granary','ordinary') and any(i['gap'] for i in
                city_facts(game,state,plan,source,load=row.load+row.rations)['installments']
                if i['tick'] <= row.demand.deadline):
            reason='source_meal_at_risk'
        details.append(dict(**scheduler._row_view(row),blocked=reason))
        key = 'local' if row.channel == 'local' else 'shipment'
        if reason is None and key not in selected:
            selected[key] = row
    record=dict(turn=state.turn,tick=now,phase=phase,owner=owner,orders=orders,known_support=state.extension[scheduler.POOL]['support'].get(owner,{}),
                named_crew=list(departing),approved_load=load,books=command_books.remaining(state,owner),
                free_books=headroom,first_gap=need.deadline if need else None,
                first_gap_amount=next((x['gap'] for x in f['installments'] if x['gap']),0),
                cities=cities,market=market,market_available_actor=list(local.escorts) if local else [],
                nanxiang_protected_cost=protect,nanxiang_dated_claims=list(their_need.installments) if nx and their_need else [],
                nanjun_payable_arrival_ticks=sorted({r.conservative_arrival for r in routes}) if headroom>0 else [],nanjun_raw_routes=[scheduler._row_view(r) for r in routes],
                source_blockers=reasons,offers=details)
    return record, selected
