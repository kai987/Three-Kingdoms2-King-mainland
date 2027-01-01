"""Read-only city and sortie budgets for AI using the versioned logistics rules."""
from collections import defaultdict

from . import city_economy, economy_rules, grain_units, logistics_rules, payroll
from . import historical_campaigns, logistics_strategy, march_supply

REAR_MONTHS = 3
FRONT_MONTHS = 6
GRANARY_MONTHS = 12
REPLACEMENT_PERCENT = 20
CONTINGENCY_PERCENT = 10
LOW_PRICE_MONTHS = (10, 11)


def enabled(state):
    return logistics_rules.version(state) == logistics_rules.CURRENT


def active_garrison(state, city, absent):
    return sum(state.officers[ident].troops for ident in city.roster.officer_ids
               if ident not in absent and state.officers[ident].alive
               and state.officers[ident].faction_id == city.owner)


def faction_active_troops(state):
    """The live faction ledger and strategic rankings count the same soldiers."""
    from . import southern_mission

    deployed = ({unit['id']: unit['troops'] for side in ('attackers', 'defenders')
                 for unit in state.battle[side]} if state.battle else {})
    totals = defaultdict(int)
    for ident, officer in state.officers.items():
        if officer.alive and officer.faction_id is not None:
            totals[officer.faction_id] += deployed.get(ident, officer.troops)
    totals[southern_mission.OWNER] += southern_mission.in_transit_troops(state)
    for f in state.extension.get('strategy_council',{}).get('fleets',{}).values():
        if f.get('crew'):
            totals[f['owner']] += f['crew']
    return totals


def garrison(game, state, city, active, reserves):
    return city_economy.garrison_grain_cost(game.catalog.data,city.id,state.year,state.month,active,reserves)


def fixed_expenses(game,state,city,active, *, wages=None):
    development=state.extension.get('city_development',{}).get('cities',{}).get(city.id,{})
    town=city_economy.town_level(game,state,city.id)
    civilian=city_economy.civilian_grain(development.get('population',0),town,state=state)
    if wages is None:
        wages=payroll.monthly_due(state,city)
    return dict(active=active,residents=civilian,wage_grain=wages['grain'],wage_gold=wages['gold'],
                garrison=garrison(game,state,city,active,city.reserves))


def stocked_for_turns(game, state, cities, turns):
    """Compare current warehouses with fixed bills at the current calendar position."""
    absent = city_economy.absent_troops(game, state)
    start = (state.day - 1) // 10
    stop = start + turns
    paydays = stop // 3
    stock = due = 0
    for city in cities:
        stock += city.grain
        bill = fixed_expenses(game, state, city, active_garrison(state, city, absent))
        meals = bill['residents'] + bill['garrison']
        due += meals * stop // 3 - meals * start // 3 + paydays * bill['wage_grain']
    return stock >= due


def frontline_stocks(troops, officers):
    """Gold and grain for a defended front, including a battle and two turns of movement."""
    from .battle_supply import BUDGET_DAYS
    return 1500, max(grain_units.amount(3000), march_supply.required_grain(troops, officers, BUDGET_DAYS + 20))


def _staffed_budget(state, city, absent, ruler, staff):
    active = gold = grain = 0
    buyer = False
    for ident in city.roster.officer_ids:
        person = state.officers[ident]
        if not person.alive:
            continue
        present = ident not in absent
        if present:
            active += person.troops
        if person.faction_id == city.owner:
            if not buyer and present and person.health > 0 and (ident not in staff or staff[ident].get('working', True)):
                buyer = True
            if ident != ruler:
                g, f = payroll.wage_pair(person)
                gold += g
                grain += f
    return active, buyer, gold, grain


class ReportInputs:
    """One synchronous view. Rebuild after any command, even on the same day."""

    def __init__(self, game, state, absent, seats):
        self.absent = absent
        self.seats = seats
        self.holdings = {}
        for key, city in state.cities.items():
            if city.owner != 'neutral':
                self.holdings.setdefault(city.owner, {})[key] = city
        self.graph = game._directional_neighbors(game._known_routes(state), {})


def budgets(game,state,owner,*,stationed=None,incomes=None,inbound_cache=None,memo=None,roster_memo=None,
            dependencies=None, report=None):
    """Only one absent-person, front and shipment scan for this faction quote."""
    from . import domestic, facilities, grain_market, logistics

    if not enabled(state) or owner=='neutral':
        return {}
    cities = (report.holdings.get(owner) if report is not None else
              {city.id:city for city in state.cities.values() if city.owner==owner})
    if not cities:
        return {}
    inputs = report if report is not None else dependencies
    absent = inputs.absent if inputs is not None else city_economy.absent_troops(game,state)
    ruler = state.extension.get('leaders', {}).get(owner)
    staff = state.extension.get('civil_staff', {}).get('people', {})
    graph = report.graph if report is not None else None
    front = {city.id for city in logistics._fronts(game, state, owner, holdings=cities, graph=graph)}
    data=game.catalog.data
    granaries=set(data.get('logistics_granary_cities',()))
    in_transit=defaultdict(int)
    within_three_months=defaultdict(int)
    committed_convoys=defaultdict(int)
    committed_marches=defaultdict(int)
    # Reuse the owner scan in the rest of this synchronous plan only.
    for row in state.extension.get('logistics',{}).get('convoys',()):
        if row['owner']!=owner:
            continue
        if dependencies is not None:
            dependencies.convoys.append(row)
        journey=row['journeys'][-1]
        committed_convoys[row['source']]+=row['cargo']['grain']+journey['supply']['remaining']
        if (row['status']=='outbound' and row['target_march'] is None
                and 'convoy_relief' not in row and not row['delivery_done']):
            arrival=journey['arrival_turn']-state.turn
            projected=logistics.planning_inbound(game,row,state)
            if inbound_cache is not None:
                inbound_cache[row['id']] = projected
            in_transit[row['target']]+=projected
            if 0<=arrival<=9:
                within_three_months[row['target']]+=projected
    threat = set()
    for row in state.extension['travel']['marches']:
        if row['owner'] == owner:
            committed_marches[row['source']] += row['supply']['remaining']
            if dependencies is not None:
                dependencies.away.update(row['officers'])
        elif (row['kind'] == 'attack' and row['target'] in cities
              and not historical_campaigns.allied(state, owner, row['owner'])):
            threat.add(row['target'])
    phase = getattr(game, '_ai_routes', None)
    fixed_cache = (phase[1].setdefault('city_fixed_bills', {})
                   if phase is not None and phase[0] is game.catalog.data else None)
    result={}
    for key,city in cities.items():
        if roster_memo is None:
            staffed = _staffed_budget(state, city, absent, ruler, staff)
        else:
            # Only the synchronous transport scheduler supplies this cache.
            # Its known city orders invalidate both endpoints; compound orders clear it.
            if key not in roster_memo:
                roster_memo[key] = _staffed_budget(state, city, absent, ruler, staff)
            staffed = roster_memo[key]
        active, has_buyer, wage_gold, wage_grain = staffed
        if dependencies is not None:
            dependencies.garrisons[key] = active
        if stationed is not None:
            active = stationed.get(key, 0)
        if memo is not None or dependencies is not None:
            # Recovery owns a short-lived memo and invalidates order endpoints.
            # Wider AI reads also verify the economic inputs below. Neither
            # can infer changes to incoming or committed stock from cash.
            signature = (city.grain, city.gold, city.reserves, active, has_buyer, wage_gold, wage_grain,
                         in_transit.get(key, 0), within_three_months.get(key, 0), committed_convoys.get(key, 0),
                         committed_marches.get(key, 0), key in threat, key in front)
            cached = memo.get(key) if memo is not None else None
            if cached is not None and cached[0] == signature:
                # Only plan() may borrow a base row. It detaches on the
                # first write or replaces it with a private complete row.
                result[key] = cached[1] if dependencies is not None else cached[1].copy()
                continue
            if dependencies is not None:
                price_key = signature, dependencies.basis(city)
                cached = dependencies.prices.get(key)
                if cached is not None and cached[0] == price_key:
                    if memo is not None:
                        memo[key] = signature, cached[1]
                    result[key] = cached[1]
                    continue
        income=incomes[key] if incomes is not None else city_economy.monthly_income(game,key,state)
        bonus=domestic.earned_grain(state,key,income)
        cached_bill = None
        if fixed_cache is not None:
            population = state.extension.get('city_development', {}).get('cities', {}).get(key, {}).get('population', 0)
            basis = (state.year, state.month, city.reserves, active, wage_gold, wage_grain,
                     population, city_economy.town_level(game, state, key), economy_rules.version(state),
                     grain_units.denominator(), grain_units.current_rations())
            cached_bill = fixed_cache.get(key)
        if cached_bill is None or cached_bill[0] != basis:
            bill = fixed_expenses(game, state, city, active, wages=dict(gold=wage_gold, grain=wage_grain))
            extra = garrison(game,state,city,active,city.reserves+100)-bill['garrison']
            if fixed_cache is not None:
                fixed_cache[key] = basis, bill, extra
        else:
            _, bill, extra = cached_bill
        fixed=bill['residents']+bill['wage_grain']+bill['garrison']
        net=income['grain']+bonus-fixed
        frontier=city_economy.frontier_outpost_at(data,key,state.year,state.month)
        months=GRANARY_MONTHS if key in granaries else FRONT_MONTHS if key in front or frontier else REAR_MONTHS
        stock_target=fixed*months
        market=grain_market.row(state,key)
        result[key]=dict(bill,stock=city.grain,regular=income['grain'],earned=bonus,
            regular_gold=income['gold'],front=key in front or bool(frontier),
            fixed=fixed,net=net,months=months,target=stock_target,deficit=max(0,stock_target-city.grain-in_transit[key]),
            stock_months=round(city.grain/fixed,2) if fixed else None,
            depletion_months=round(city.grain/-net,2) if net<0 else None,
            convoy_grain=committed_convoys[key],march_grain=committed_marches[key],
            inbound=in_transit[key],timely=within_three_months[key],
            market_stock=market['stock'] if market else 0,
            market_affordable=facilities.emergency_quote(game,state,city,fixed)['grain']
                if market and fixed and has_buyer and facilities._ready(state,owner) else 0,
            additional_reserve_rations_100=extra,
            threatened=key in threat,
            next_installment=city_economy.turn_rations(fixed,(state.day-1)//10+1))
        if memo is not None or dependencies is not None:
            frozen = result[key] if dependencies is not None else result[key].copy()
            if memo is not None:
                memo[key] = signature, frozen
            if dependencies is not None:
                dependencies.prices[key] = price_key, frozen
    return result


def recruitment(game,state,city,requested,budget):
    """Cap the delegated order without reserving or debiting any forecast income."""
    if not requested or not budget:
        return requested
    reserved = budget.get('reserved_grain', 0)
    stock = city.grain - reserved
    if logistics_strategy.enabled(state, logistics_strategy.GARRISON) and city.owner != state.player:
        from . import faction_economy
        if 'next_natural_reserves' in budget:
            requested = faction_economy.recruitment_limit(state, city, budget, requested)
    emergency=budget['threatened']
    if (not emergency and state.extension.get('civic_affairs', {}).get('version') == 4
            and city.owner != state.player):
        from . import local_finance
        if not local_finance.can_expand(state, city, budget['wage_gold']):
            return 0
    active=budget['active']
    old_garrison=garrison(game,state,city,active,city.reserves)
    fixed=budget['wage_grain']+budget['residents']+old_garrison
    months=1 if emergency else REAR_MONTHS
    installment=(state.day-1)//10+1
    projected=stock+months*budget['regular']+budget['earned']+(0 if emergency else budget['timely'])
    floor=fixed if emergency else min(budget['target'],REAR_MONTHS*fixed)
    cost_per_hundred=grain_units.amount(30)
    low,high=0,requested
    while low<high:
        count=(low+high+1)//2
        immediate=logistics_rules.ceil_div(count*cost_per_hundred,100)
        reserve=garrison(game,state,city,active,city.reserves+count)
        future_active=garrison(game,state,city,active+count,city.reserves)
        next_installment=city_economy.turn_rations(fixed+reserve-old_garrison,installment)
        fixed_future=fixed+max(reserve,future_active)-old_garrison
        if stock>=immediate+next_installment and projected>=immediate+months*fixed_future+floor:
            low=count
        else:
            high=count-1
    return low


def battle_days(soldiers, *, defenders=0, incoming=False, return_days=0, limited_market=False,
                prolonged=False):
    baseline = (7 if soldiers <= 10000 else 10 if soldiers <= 30000 else
                15 if soldiers <= 50000 else 20 if soldiers <= 100000 else 30)
    risk = (
        (5 if defenders * 4 >= soldiers * 3 and defenders else 0)
        + (5 if incoming else 0) + (3 if defenders and limited_market else 0)
        + (3 if return_days >= 20 else 0)
    )
    return 30 if prolonged else min(30, baseline + risk)


def sortie(game,state,city,target,ids,quote,back,*,absent=None,defenders=0,
           incoming=False,recovery=None,held=0):
    """One consistent outbound, home defence and replacement calculation."""
    from . import army_ration_budget, battle_supply, winter_travel

    soldiers=sum(state.officers[ident].troops for ident in ids)
    travel=march_supply.quote_supply(quote,soldiers,len(ids),game=game,version=logistics_rules.CURRENT,state=state)
    adaptive = logistics_strategy.enabled(state, logistics_strategy.WAR)
    battle = (battle_days(soldiers, defenders=defenders, incoming=incoming,
                          return_days=winter_travel.quote_days(game,state,back) if back else 0,
                          limited_market=target.grain < march_supply.cost(soldiers,len(ids),3))
              if adaptive else battle_supply.BUDGET_DAYS)
    battle_stock=march_supply.cost(soldiers,len(ids),battle)
    back_stock=(march_supply.quote_supply(back,soldiers,len(ids),game=game,version=logistics_rules.CURRENT,state=state)
                if back is not None else None)
    absent=city_economy.absent_troops(game,state) if absent is None else absent
    left=max(0,active_garrison(state,city,absent)-soldiers)
    bill=fixed_expenses(game,state,city,left)
    home=bill['residents']+bill['wage_grain']+bill['garrison']
    expected_days=1 if target.owner=='neutral' else min(8,3+soldiers//3000)
    expected_battle=march_supply.cost(soldiers,len(ids),expected_days)
    safety=logistics_rules.ceil_div((travel+(back_stock or 0)+expected_battle)*CONTINGENCY_PERCENT,100)
    if adaptive:
        safety = logistics_rules.ceil_div((travel + (back_stock or 0) + battle_stock)
                                          * CONTINGENCY_PERCENT, 100)
    losses=logistics_rules.ceil_div(soldiers*REPLACEMENT_PERCENT,100)
    replacement=losses*3
    replacement_gold=logistics_rules.ceil_div(losses,5)
    # The real carry reserves 30 battle days. Replacement is a planning
    # reserve and may be supported by future city income or other friendly cities.
    immediate=travel+battle_stock+(back_stock or 0)+safety
    total=immediate+home+replacement
    city_income=city_economy.monthly_income(game,city.id,state)
    immediate_home=city_economy.turn_rations(home,(state.day-1)//10+1)
    safe_return=back is not None or target.owner=='neutral'
    if adaptive:
        installment = (state.day-1)//10+1
        immediate_home = city_economy.turn_rations(bill['residents']+bill['garrison'], installment)
        if installment == 3:
            immediate_home += bill['wage_grain']
        required_grain = immediate + immediate_home
        required_gold = 0  # Departing loads grain. Refilling troops is a later paid order.
    else:
        required_grain = max(immediate+immediate_home, total-city_income['grain'])
        required_gold = max(0, bill['wage_gold']+replacement_gold-city_income['gold'])
    available = max(0, city.grain-held)
    segment = army_ration_budget.segment(game, state, quote, city.owner)
    if segment is not None:
        units = soldiers + len(ids) * march_supply.OFFICER_UNITS
        divisor = march_supply.denominator() * logistics_rules.RATION_SCALE
        minimum = max(0, segment.need(units, divisor, insurance=False) - travel)
        excess = min(max(0, available - required_grain - minimum),
                     segment.need(units, divisor) - segment.need(units, divisor, insurance=False))
        # Keep the previously committed battle, return and safety balances intact.
        added = minimum + excess
        travel += added
        immediate += added
        total += added
        required_grain += added
    can_depart = safe_return and available>=required_grain and city.gold>=required_gold
    result = dict(outbound=travel,battle=battle_stock,expected_battle=expected_battle,returning=back_stock,
                  home=home,replacement_grain=replacement,replacement_gold=replacement_gold,
                  safety=safety,total=total,immediate=immediate,required_grain=required_grain,
                  required_gold=required_gold,safe_return=safe_return,can_depart=can_depart)
    if adaptive:
        recovery = recovery or {}
        future = dict(grain=replacement+max(0, home-immediate_home), gold=replacement_gold+bill['wage_gold'])
        grain_gap = max(0, future['grain'] - (max(0, available-required_grain)+city_income['grain']
                                            + recovery.get('grain',0)))
        gold_gap = max(0, future['gold'] - city.gold - city_income['gold'] - recovery.get('gold',0))
        risk = (min(100, grain_gap*100//max(1, future['grain']))
                + min(100, gold_gap*100//max(1, future['gold'])))
        result.update(hard_grain=required_grain, available_grain=available, home_next=immediate_home,
                      planning_grain=future['grain'], planning_gold=future['gold'],
                      planning_grain_gap=grain_gap, planning_gold_gap=gold_gap, recovery_risk=risk,
                      battle_days=battle, return_city=back['path'][-1] if back else None)
    return result


def buy_reserves(game,state,owner,*,outlook=None):
    """Buy at most a month's fixed expenses per eligible city and actual stock."""
    from . import command_books, facilities
    from .officers import ref_sort_key

    if owner==state.player or not enabled(state) or not facilities._ready(state,owner):
        return 0
    if not command_books.can_spend(state,owner,'trade_grain'):
        return 0
    outlook = budgets(game, state, owner) if outlook is None else outlook
    planned = logistics_strategy.enabled(state, logistics_strategy.WAR)
    priority=sorted(outlook,key=lambda key:(outlook[key]['net']>=0,
        -outlook[key]['deficit'],key))
    if planned:
        priority.sort(key=lambda key: (
            outlook[key].get('zero_in') is None,
            outlook[key].get('zero_in') if outlook[key].get('zero_in') is not None else 99,
            not outlook[key].get('reserved_grain'), key))
    purchased=0
    for key in priority:
        if not command_books.can_spend(state,owner,'trade_grain'):
            break
        city,plan=state.cities[key],outlook[key]
        if not plan['deficit'] or not plan['market_stock'] or state.month not in LOW_PRICE_MONTHS and plan['net']>=0:
            continue
        if plan['stock']<plan['next_installment']:
            continue  # The existing emergency path has priority.
        if planned and (plan.get('zero_in') is not None and plan['zero_in'] <= 3
                        or plan['stock'] >= plan['target']):
            continue
        town=city_economy.town_level(game,state,key)
        quote=facilities._trade_quote(game,state,city,town,'buy')
        reserved_gold=plan['wage_gold']+facilities._pool(state)['factions'][owner]['gold_floor']
        ceiling=min(plan['fixed'],plan['deficit'])
        if planned and state.month not in LOW_PRICE_MONTHS:
            ceiling=min(ceiling, max(0, plan.get('safety_reserve', 0) - city.grain
                - plan.get('timely_grain', 0) + plan.get('reserved_grain', 0)))
        batches=min(quote['max_batches'],ceiling//quote['batch_grain'],
                    max(0,city.gold-reserved_gold)//quote['rate'])
        if batches<=0:
            continue
        actors=[ident for ident in city.roster.officer_ids if
                facilities._resident(game,state,city,ident,working=True,healthy=True)]
        if not actors:
            continue
        actor=min(actors,key=lambda ident:(-state.officers[ident].profile.intellect,ref_sort_key(ident)))
        facilities.trade(game,state,dict(city=key,actor=actor,direction='buy',batches=batches),owner)
        purchased+=batches*quote['batch_grain']
        if planned:
            break  # Keep books for development, dispatch and defence.
    return purchased
