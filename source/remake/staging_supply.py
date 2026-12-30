"""Reserve real grain at reachable checkpoints for approved AI columns."""
from collections import defaultdict
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar

from . import army_ration_budget, logistics_rules as rules, logistics_strategy, march_supply, node_refill, winter_travel, winter_weather

FIELD = 'ai_supply_nodes'
EXPIRY_DAYS = 10


_alternatives = ContextVar('staging_alternatives', default=None)


@contextmanager
def comparing_columns(game, state):
    """One read-only enumeration, closed before queueing a march or a delivery."""
    if not (logistics_strategy.staging(state) and army_ration_budget.supported(state)):
        yield
        return
    from .travel import reading_marches
    with reading_marches(game, state), winter_travel.candidate_quotes(game, state):
        protection = node_refill.Protection(game, state) if node_refill.supported(state) else None
        token = _alternatives.set((game, state, protection, {}))
        try:
            yield
        finally:
            _alternatives.reset(token)


def assess(game, state, city, ids, quote, budgets):
    """Return the original first-leg load and the unfunded part at each owned stop."""
    group = _alternatives.get()
    shared = group is not None and group[0] is game and group[1] is state
    if shared:
        protection = group[2] if budgets else None
    else:
        protection = node_refill.Protection(game, state) if budgets and node_refill.supported(state) else None

    def relay_stock(key, budget):
        node = state.cities[key]
        amount = exportable(state, node, budget)
        return min(amount, protection.allowance(node).free) if protection else amount
    if army_ration_budget.supported(state):
        def stock(city_id):
            if city_id == city.id:
                return available(state, city)
            budget = budgets.get(city_id)
            return relay_stock(city_id, budget) if budget is not None else 0

        units = march_supply.ration_units(state, ids)
        divisor = march_supply.denominator() * rules.RATION_SCALE
        itinerary = None
        if shared:
            # The route objects stay alive until the entire comparison ends.
            # No officer, stock, reservation or payment result enters this key.
            key = city.owner, id(quote)
            if key not in group[3]:
                group[3][key] = quote, []
            itinerary = group[3][key][1]
        with nullcontext() if shared else winter_travel.candidate_quotes(game, state):
            segments = army_ration_budget.plan(game, state, quote, city.owner, units, divisor,
                                              stock, itinerary=itinerary)
        if segments:
            started = (state.turn - 1) * 10
            rows = []
            for key, elapsed, budget, load, paid in segments[1:]:
                if load:
                    arrival = started + elapsed
                    rows.append(dict(city=key, route_day=budget.position // winter_travel.QUANTA,
                                     arrival=arrival, required=load, reserved=paid, expires=arrival + EXPIRY_DAYS))
            return segments[0][3], rows
    loaded = march_supply.estimate(state, ids, quote, game=game)
    units = march_supply.ration_units(state, ids)
    divisor = march_supply.denominator() * rules.RATION_SCALE
    parts = rules.plan(quote, march_supply.travel_rules(game))
    dynamic=winter_weather.movement(state)
    stock = loaded * divisor
    progress = 0
    rows = []
    provisional = defaultdict(int)
    started = (state.turn - 1) * 10
    for index, leg in enumerate(quote['routes'][:-1]):
        stock -= units * (march_supply.quoted_weight(game,state,quote,leg['days'],offset=progress)
                          if dynamic else rules.weight(parts, progress, leg['days']))
        progress += leg['days']
        key = quote['path'][index + 1]
        budget = budgets.get(key)
        if budget is None or state.cities[key].owner != city.owner:
            continue
        onward = march_supply.next_supply_days(state, quote, city.owner, progress)
        weight=(march_supply.quoted_weight(game,state,quote,onward,offset=progress)
                if dynamic else rules.weight(parts,progress,onward))
        missing = max(0, rules.ceil_div(units * weight - stock, divisor))
        if missing:
            space = max(0, relay_stock(key, budget) - provisional[key])
            covered = min(missing, space)
            predict=(winter_travel.checkpoint_forecast if winter_weather.corrected(state,winter_weather.PREPARATION)
                     else winter_travel.forecast)
            eta=predict(game,state,quote,stop=progress*winter_travel.QUANTA)[0] if dynamic else progress
            arrival=started+(eta if eta is not None else progress+10)
            rows.append(dict(city=key, route_day=progress, arrival=arrival,
                             required=missing, reserved=covered, expires=arrival + EXPIRY_DAYS))
            provisional[key] += covered
            stock += missing * divisor
    return loaded, rows


def route_key(quote):
    return tuple(quote['path'])


def active(state, *, marches=None, owner=None, city=None):
    rows = state.extension.get(FIELD)
    if not rows:
        return
    for item in rows:
        # Filter the booking, never a cached ownership or march snapshot.
        if owner is not None and item['owner'] != owner:
            continue
        if city is not None and item['city'] != city:
            continue
        if marches is None:
            marches = {row['id']: row for row in state.extension['travel']['marches']}
        row = marches.get(item['army'])
        if (row and row['owner'] == item['owner'] == state.cities[item['city']].owner
                and row['status'] == 'outbound' and not row['supply']['retreat_requested']
                and row['departure_turn'] == item['turn'] and route_key(row['quote']) == tuple(item['path'])
                and row['supply']['route_days'] <= item['route_day']
                and row['supply']['clock_tick'] < item['expires']):
            yield item


def held(state, city, except_army=None):
    return sum(row['reserved'] for row in active(state, city=city) if row['army'] != except_army)


def exportable(state, city, budget):
    floor = max(budget['minimum_export_floor'], budget['safety_reserve'], budget['next_installment'])
    other = budget['reserved_grain'] - budget.get('staging_grain',0)
    return max(0, city.grain - other - floor - held(state,city.id))


def available(state, city, *, army=None):
    return max(0, city.grain - held(state, city.id, army))


def refill_budget(game, state, city, army, route_day, stock, meal_floors, *, next_calendar=False):
    """One warehouse: honor the booking at this node before discretionary draws."""
    from . import city_economy

    protected = all_held = 0
    for row in active(state, city=city.id):
        all_held += row['reserved']
        if row['army'] == army and row['route_day'] == route_day:
            protected += row['reserved']
    if city.id not in meal_floors:
        absent = city_economy.absent_troops(game, state)
        stationed = sum(state.officers[ident].troops for ident in city.roster.officer_ids
                        if ident not in absent and state.officers[ident].alive)
        year, month, reserves = state.year, state.month, city.reserves
        installment = (state.day - 1)//10 + 1
        if next_calendar and installment == 3:
            year, month = year + (month == 12), month % 12 + 1
            reserves += city_economy.monthly_income(game, city.id, state, date=(year, month))['reserves']
        monthly = city_economy.garrison_grain_cost(game.catalog.data, city.id, year, month, stationed, reserves)
        row = state.extension.get('city_development', {}).get('cities', {}).get(city.id, {})
        monthly += city_economy.civilian_grain(row.get('population', 0),
                                             city_economy.town_level(game, state, city.id), state=state)
        meal_floors[city.id] = city_economy.turn_rations(monthly, installment)
    # The stage ledger held other armies, but deliberately excluded this one.
    # A booking for a different stop by the same army still occupies stock.
    own = min(protected, stock, city.grain)
    discretionary = min(stock - own, max(0, city.grain-all_held-meal_floors[city.id]))
    return own + max(0, discretionary), own, meal_floors[city.id]


def reserve(state, row, proposals):
    if not proposals:
        return
    assert all(item['required'] == item['reserved'] for item in proposals)
    plan = f"{row['owner']}:{state.turn}:{row['target']}"
    entries = state.extension.setdefault(FIELD, [])
    for item in proposals:
        booking = dict(item, army=row['id'], plan=plan, owner=row['owner'], turn=state.turn,
                       path=list(row['quote']['path']))
        entries.append(booking)
        logistics_strategy.observe('staging_node', state, status='reserved', **booking)


def settle(state, unit, city_id, grain, tick, *, keep_undrawn=False, marches=None):
    for item in active(state, marches=marches):
        if item['army'] != unit['id'] or item['city'] != city_id or item['route_day'] != unit['supply']['route_days']:
            continue
        if not keep_undrawn:
            state.extension[FIELD].remove(item)
            logistics_strategy.observe('staging_node', state, status='settled', actual_grain=grain,
                                       actual_tick=tick, **item)
        elif grain:
            applied = min(grain, item['reserved'])
            remainder = item['reserved'] - applied
            logistics_strategy.observe('staging_node', state, status='partly_settled' if remainder else 'settled',
                                       actual_grain=grain, actual_reserved=applied, remaining=remainder,
                                       actual_tick=tick, **item)
            if remainder:
                item['reserved'] = remainder
            else:
                state.extension[FIELD].remove(item)
        return


def synchronize(state):
    if FIELD not in state.extension:
        return
    live = {id(row) for row in active(state)}
    available = {key: state.cities[key].grain for key in {row['city'] for row in state.extension[FIELD]}}
    keep = []
    for row in state.extension[FIELD]:
        if id(row) not in live:
            logistics_strategy.observe('staging_node', state, status='released', **row)
            continue
        stock = min(row['reserved'], available[row['city']])
        if stock != row['reserved']:
            logistics_strategy.observe('staging_node', state, status='reduced', remaining=stock, **row)
        if stock:
            keep.append(dict(row, reserved=stock))
            available[row['city']] -= stock
    if keep:
        state.extension[FIELD] = keep
    else:
        del state.extension[FIELD]


def update_weather(game,state):
    if winter_weather.stage(state)<2 or FIELD not in state.extension:
        return
    marches={row['id']:row for row in state.extension['travel']['marches']}
    protected = node_refill.supported(state)
    for item in list(state.extension[FIELD]):
        row=marches.get(item['army'])
        if row is None:
            continue
        book=row['supply']
        stop=item['route_day']*winter_travel.QUANTA
        position=winter_travel.work(book)
        if position>stop or book['clock_tick']>=item['expires']:
            continue
        if protected and position == stop and node_refill.outbound(row) and item['city'] != row['source']:
            continue
        published=winter_weather.corrected(state,winter_weather.PREPARATION)
        predict=winter_travel.checkpoint_forecast if published else winter_travel.forecast
        eta=predict(game,state,row['quote'],position=position,stop=stop)[0]
        if eta is None:
            state.extension[FIELD].remove(item)
            logistics_strategy.observe('staging_node',state,status='released',**item)
            if published:
                winter_weather.action(game,state,'winter_supply_node_released',item['city'],owner=item['owner'],
                                      army=item['army'],commitment=item['plan'],reason='ice',reserved=item['reserved'])
        else:
            arrival=book['clock_tick']+eta
            prior=item['arrival']
            item.update(arrival=arrival,expires=arrival+EXPIRY_DAYS)
            if published and arrival!=prior:
                winter_weather.action(game,state,'winter_supply_node_updated',item['city'],owner=item['owner'],
                                      army=item['army'],commitment=item['plan'],previous=prior,arrival=arrival,
                                      expiry=item['expires'],reserved=item['reserved'])


def validate(state):
    if FIELD not in state.extension:
        return
    rows = state.extension[FIELD]
    keys = {'army','plan','owner','turn','path','city','route_day','arrival','required','reserved','expires'}
    if not logistics_strategy.staging(state) or not isinstance(rows,list) or not rows:
        raise ValueError('Military supply-node reservations')
    positions = set()
    for row in rows:
        if (not isinstance(row,dict) or set(row)!=keys or not isinstance(row['path'],list)
                or any(not isinstance(i,str) or i not in state.cities for i in row['path'])
                or type(row['city']) is not str or row['city'] not in row['path'][1:-1]
                or not isinstance(row['owner'],str) or not isinstance(row['plan'],str)
                or any(type(row[key]) is not int or row[key]<=0 for key in
                       ('army','turn','route_day','arrival','required','reserved','expires'))
                or row['plan']!=f"{row['owner']}:{row['turn']}:{row['path'][-1]}"
                or row['reserved']>row['required'] or row['turn']>state.turn
                or (row['arrival']<(row['turn']-1)*10+row['route_day'] if winter_weather.stage(state)>=2
                    else row['arrival']!=(row['turn']-1)*10+row['route_day'])
                or row['expires']!=row['arrival']+EXPIRY_DAYS
                or (row['army'],row['route_day']) in positions):
            raise ValueError('Military supply-node reservation')
        positions.add((row['army'],row['route_day']))
    troops = {row['id']:row for row in state.extension['travel']['marches']}
    stock = defaultdict(int)
    for row in active(state):
        march = troops[row['army']]
        stock[row['city']] += row['reserved']
        position = 0
        for key, leg in zip(march['quote']['path'][1:], march['quote']['routes']):
            position += leg['days']
            if position==row['route_day'] and key==row['city']:
                break
        else:
            raise ValueError('Military supply node is outside the approved route')
    if len(list(active(state)))!=len(rows) or any(qty>state.cities[key].grain for key,qty in stock.items()):
        raise ValueError('Unbacked military supply-node reservation')
