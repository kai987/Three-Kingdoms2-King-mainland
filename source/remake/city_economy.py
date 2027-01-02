"""City production and frontier upkeep for authored openings and live turns.

City sizes and production are gameplay settings. Rations settle every ten days
and rear-city frontier maintenance settles at the month rollover.
"""
from contextvars import ContextVar
from .view_transport import copy_json
from copy import deepcopy
from functools import cache, wraps
from heapq import heappop, heappush

from . import agriculture, economy_rules, farmland, grain_units, winter_agriculture, winter_climate, regional_hazards
from . import public_works, irrigation, canals, seismic_belts
from .route_hazards import route_allowed
from .route_network import effective


FIELDS = ('gold', 'grain', 'reserves')
TIER_MULTIPLIERS = {'normal': 1, 'large': 2, 'giant': 3}
TIER_LABELS = {'normal': '普通城', 'large': '大城', 'giant': '巨城'}


def _scaled(value, numerator, denominator, quantum=1):
    """Integer half-up rounding, matching the dated stock quantum contract."""
    if value == 0:
        return 0
    return max(1, ((2 * value * numerator + denominator * quantum) //
                   (2 * denominator * quantum)) * quantum)


def tier_at(data, city_id, year, month):
    """Resolve an authored date without modifying the opening catalog."""
    rule = data.get('city_scale_rules', {}).get('cities', {}).get(city_id)
    if rule is None:
        return data.get('city_profiles', {}).get(city_id, {}).get('tier', 'normal')
    tier = rule['tier']
    for change in rule.get('changes', []):
        if (year, month) >= tuple(change['from_date']):
            tier = change['tier']
    return tier


def frontier_outpost_at(data, city_id, year, month):
    rule = data.get('frontier_outposts', {}).get(city_id)
    if rule is None or (year, month) < tuple(rule['from_date']):
        return None
    end = rule.get('to_date')
    return rule if end is None or (year, month) < tuple(end) else None


def profile_at(data, city_id, year, month):
    """Return an independent current-date profile, keeping dated provenance."""
    profile = copy_json(data.get('city_profiles', {}).get(city_id, {}))
    tier = tier_at(data, city_id, year, month)
    profile.update(tier=tier, label=TIER_LABELS[tier])
    if frontier_outpost_at(data, city_id, year, month) is not None:
        profile.update(kind='frontier_outpost', label='边塞据点')
    return profile


def profiles_at(data, year, month):
    return {city_id: profile_at(data, city_id, year, month)
            for city_id in data.get('city_profiles', {})}


def income_at(data, city_id, year, month):
    """Scale opening production directly, never repeatedly compound rounds."""
    income = data.get('city_income', {}).get(city_id)
    if income is None:
        return None
    opening_tier = data.get('city_profiles', {}).get(city_id, {}).get('tier', 'normal')
    tier = tier_at(data, city_id, year, month)
    if data.get('diannong_seats') and city_id in ('yingchuan', 'wujun'):
        child = 'piling' if city_id == 'wujun' else 'xiangcheng'
        if year >= data['city_foundings'][child]['year']:
            share = data['city_income'][child]
            income = {k: value-share[k] for k, value in income.items()}
    income = grain_units.stocks(income)
    if tier == opening_tier:
        return income
    return {field: _scaled(value, TIER_MULTIPLIERS[tier], TIER_MULTIPLIERS[opening_tier])
            for field, value in income.items()}


def incomes_at(data, year, month):
    return {city_id: income_at(data, city_id, year, month)
            for city_id in data.get('city_income', {})}


def scale_monthly_grain(income):
    """Double the completed grain yield after the existing rounding steps."""
    if income is None or not grain_units.current_rations():
        return income
    return dict(income, grain=2 * income['grain'])


def _monthly_base_income(data, city_id, date):
    income = income_at(data, city_id, *date)
    if income is None:
        rules = data['rules']
        income = dict(gold=rules.get('monthly_gold_income', 0),
                      grain=grain_units.amount(rules.get('monthly_grain_income', 0)), reserves=0)
    return income


def _test_income(game, income):
    tuning = getattr(game.catalog, 'test_rates', None)
    if tuning:
        income = dict(income, grain=income['grain']*tuning['grain']//100,
                      gold=income['gold']*tuning['gold']//100)
    return income


def opening_monthly_income(game, city_id, *, development=None, facility=None):
    from . import city_development, facilities

    data = game.catalog.data
    income = _monthly_base_income(data, city_id, (data['start_year'], data['start_month']))
    if facility is None:
        facility = facilities.opening_view(data, city_id)
    income = city_development.adjust_income(game, None, city_id, income, opening=development, town=facility['town'])
    return _test_income(game, scale_monthly_grain(facilities.income_after_damage(income, facility['damage'])))


_QUOTE = ContextVar('production_quote', default=None)


def production_quote(func):
    """One read-only faction plan. Never share a farm snapshot across orders."""
    @wraps(func)
    def quoted(game, state, *args, **kwargs):
        # report_plans collects every owner's first month, then prices
        # the remaining months together. Keep one read through both steps.
        current = _QUOTE.get()
        if current is not None and game is current[0] and state is current[1]:
            return func(game, state, *args, **kwargs)
        token = _QUOTE.set((game, state, {}, {}))
        try:
            return func(game, state, *args, **kwargs)
        finally:
            _QUOTE.reset(token)
    return quoted


def _farm_rates(game, state, city_id, date=None):
    if agriculture.FIELD not in state.extension:
        return 1000
    quote = _QUOTE.get()
    if quote is None or game is not quote[0] or state is not quote[1]:
        return agriculture.rates(game, state, city_id, date)
    # The dated abolition of civil farms is the only calendar input to
    # rates(). Officers, ownership, projects and labour are fixed here.
    key = city_id, (date or (state.year, state.month)) >= agriculture.REFORM
    rates = quote[2]
    if key not in rates:
        rates[key] = agriculture.rates(game, state, city_id, date)
    return rates[key]


def production_basis(game, state, city_id, row, town=None, *, farming=None):
    base = row['baseline']
    facility = state.extension.get('facilities', {}).get('cities', {}).get(city_id, {})
    town = town_level(game, state, city_id) if town is None else town
    if farming is None:
        farming = _farm_rates(game, state, city_id)
    # This scope ends before any order can alter damage, workers or taxes.
    # A month crossing the farm reform may still supply a different rate.
    quote = _QUOTE.get()
    cache = quote[3] if quote and game is quote[0] and state is quote[1] else None
    if cache is not None:
        key = ('basis', city_id, id(row), town, farming)
        if key in cache:
            return cache[key]
    construction = None
    if state.extension.get('strategy_council', {}).get('public_works'):
        construction = (public_works.crop_bonus(state, city_id), irrigation.bonus(state, city_id, 'area'))
        task = public_works.active(state, city_id)
        if task or public_works.extra_due(state, city_id):
            construction = (construction, task, public_works.workers(state, city_id))
    basis = (town, row.get('cropland'), facility.get('damage', 0), row['land'], row['industry'], row['population'], row['governance'],
            base['land'], base['industry'], base['population'], base['governance'],
            economy_rules.version(state), grain_units.scale(), grain_units.current_rations(),
            farming, construction)
    if cache is not None:
        cache[key] = basis
    return basis


def _normal_income(game, city_id, state, date, town):
    # AI quotes revisit the same city's forecast months after unrelated orders.
    # The authored base changes only at a dated size change. Weather adjustments
    # are applied by the caller for the specific forecast month.
    phase = getattr(game, '_ai_routes', None)
    row = state.extension.get('city_development', {}).get('cities', {}).get(city_id)
    farming = _farm_rates(game, state, city_id, date)
    cache = phase[1] if phase and phase[0] is game.catalog.data and row is not None else None
    if cache is None and row is not None:
        # A report outside the strategic phase may also price several
        # months. Reuse only the same dated physical inputs as the AI.
        quote = _QUOTE.get()
        if quote is not None and game is quote[0] and state is quote[1]:
            cache = quote[3]
    if cache is not None and state.extension.get('strategy_council', {}).get('public_works'):
        if public_works.active(state, city_id) or public_works.extra_due(state, city_id):
            # Population, priority occupations and the remaining shift may
            # change between two orders. Do not reuse a pre-contract yield.
            cache = None
    if cache is not None:
        workers = canals.workers(city_id, date) if seismic_belts.seasonal(state) else 0
        # Only pasture has a seasonal physical yield here. Calendar weather,
        # damage, posted taxes and the current recruitment cap are applied
        # to a private copy after this lookup. The two host cities also lose
        # their subordinate seat's base income at a dated administrative split.
        season = farmland.season(date[1]) if city_id in farmland.GRAZING and 'cropland' in row else None
        year = date[0] if city_id in ('yingchuan', 'wujun') else None
        # The report's private table ends before any action. Only a
        # strategic table can outlive an order and needs the full basis.
        physical = (production_basis(game, state, city_id, row, town, farming=farming)
                    if phase and cache is phase[1] else (town, farming))
        key = ('income', city_id, workers, season, year, tier_at(game.catalog.data, city_id, *date), physical)
        if key in cache:
            return cache[key].copy()
    from . import city_development, facilities

    income = _monthly_base_income(game.catalog.data, city_id, date)
    if city_id in state.cities:
        income = city_development.adjust_income(game, state, city_id, income, town=town, date=date)
    income = _test_income(game, scale_monthly_grain(facilities.adjusted_income(state, city_id, income)))
    if farming != 1000:
        if farming.gross != farming.normal:
            income['_farm'] = ((income['grain'] * farming.normal + 500) // 1000, farming.tenths)
        income['grain'] = (income['grain'] * farming.gross + 500) // 1000
    if cache is not None:
        cache[key] = income.copy()
    return income


def _credit_harvest(income, percent, split):
    """Close the private quote after local losses. No private fields escape the cache."""
    regular = income['grain']
    adjusted = regular * percent // 100
    terms = income.pop('_farm', None)
    if terms is not None:
        ordinary, tenths = terms
        parts = agriculture.divide(ordinary*percent//100, adjusted, tenths)
        if split is not None:
            split.update(parts)
        regular = ordinary + (regular-ordinary)*tenths//10
        adjusted -= parts['retained']
    income['grain'] = adjusted
    return regular


@cache
def _finance():
    # Local finance imports city production during initialization.
    from . import local_finance
    return local_finance


def _levy(state, key, income):
    # Apply after the production cache. Roster, cash crisis and garrison can
    # change independently between orders. Preserve emergency recruitment.
    if not income.get('reserves') or state.extension.get('civic_affairs', {}).get('version') != 4 or key not in state.cities:
        return
    city = state.cities[key]
    if _finance().crowded_arrears(state, city):
        troops = city.reserves + sum(state.officers[k].troops for k in city.roster.officer_ids)
        income['reserves'] = min(income['reserves'], max(0, 3000 - troops))


def monthly_income(game, city_id, state, *, date=None, town=None, split=None, revenue=None):
    if winter_climate.enabled(state):
        return climate_production(game, city_id, state, date=date, town=town, split=split,revenue=revenue)[0]
    date = date or (state.year, state.month)
    income = _normal_income(game, city_id, state, date, town)
    loss, commerce = regional_hazards.production_losses(state, city_id, date)
    if commerce:
        income['gold'] = income['gold'] * (100-commerce) // 100
    _levy(state, city_id, income)
    if 'city_revenue' in state.extension and date == (state.year, state.month):
        from . import city_revenue
        income['gold'] = city_revenue.income(state,city_id,income['gold'],date,revenue)
    if '_farm' in income:
        _credit_harvest(income, 100-loss, split)
    elif loss:
        income['grain'] = income['grain'] * (100-loss) // 100
    return income


def climate_production(game, city_id, state, *, date=None, town=None, split=None, revenue=None):
    """Regular income and its climate breakdown at the same ledger date."""
    date = date or (state.year, state.month)
    income = _normal_income(game, city_id, state, date, town)
    region = winter_agriculture.region_for(game, city_id)
    factor = winter_agriculture.multiplier(state, region, date)
    loss, commerce = regional_hazards.production_losses(state, city_id, date)
    if commerce:
        income['gold'] = income['gold'] * (100-commerce) // 100
    _levy(state, city_id, income)
    if 'city_revenue' in state.extension and date == (state.year, state.month):
        from . import city_revenue
        income['gold'] = city_revenue.income(state,city_id,income['gold'],date,revenue)
    if loss:
        factor = min(factor, 100-loss)
    regular = _credit_harvest(income, factor, split)
    return income, dict(region=region, regular=regular, adjusted=income['grain'], factor=factor)


def _frontier_sponsor(data, city_id, rule, owners, routes, outposts):
    owner = owners[city_id]
    if owner == 'neutral':
        return None
    preferences = [key for key in rule['supply_cities']
                   if owners.get(key) == owner and key not in outposts]
    adjacent = {}
    for route in routes:
        source, target = route['from'], route['to']
        if owners.get(source) != owner or owners.get(target) != owner:
            continue
        adjacent.setdefault(source, []).append((target, route))
        adjacent.setdefault(target, []).append((source, route))

    # Search backward from the outpost to find routes that a rear city can
    # actually use to reach it. The search also supplies a nearest fallback.
    queue, visited = [(0, city_id)], set()
    nearest = None
    while queue:
        days, here = heappop(queue)
        if here in visited:
            continue
        visited.add(here)
        if here not in outposts:
            if not preferences or here == preferences[0]:
                return here
            nearest = nearest or here
        for previous, route in adjacent.get(here, ()):
            if previous not in visited and route_allowed(data, route, previous, here):
                heappush(queue, (days + route['days'], previous))
    return next((key for key in preferences if key in visited), nearest)


def _frontier_upkeep(base, development):
    if development is None:
        return (3 * base + 1) // 2
    numerator = 3 * base * development['population']
    denominator = 2 * development['baseline']['population']
    return (numerator + denominator - 1) // denominator


def frontier_outposts_view(data, state=None):
    """Resolve current or opening maintenance without changing city stocks."""
    ids = data.get('frontier_outposts', {})
    if not ids:
        return {}
    if state is None:
        year, month = data['start_year'], data['start_month']
        owners = {key: data['initial_owners'][key] for key in data['active_cities']}
        development = {}
    else:
        year, month = state.year, state.month
        owners = {key: city.owner for key, city in state.cities.items()}
        development = state.extension.get('city_development', {}).get('cities', {})
    outposts = {key: rule for key in sorted(ids) if key in owners
                if (rule := frontier_outpost_at(data, key, year, month)) is not None}
    if not outposts:
        return {}
    roads = [route for route in effective(data['travel_routes'], owners, year, month)
             if route['mode'] == 'land']
    return {key: dict(monthly_maintenance=_frontier_upkeep(rule['upkeep_gold'], development.get(key)),
                      sponsor_city=_frontier_sponsor(
                          data, key, rule, owners, roads, outposts))
            for key, rule in outposts.items()}


def garrison_grain_cost(data, city_id, year, month, active, reserves):
    """Round once, after combining the active and reserve allocations."""
    days = data['calendar_rules']['month_days']
    rate = 100 * grain_units.denominator()
    if frontier_outpost_at(data, city_id, year, month):
        active_rate = reserve_rate = 50 if grain_units.current_rations() else 100
    else:
        active_rate, reserve_rate = (30, 15) if grain_units.current_rations() else (25, 10)
    return ((active * active_rate + reserves * reserve_rate) * days + rate - 1) // rate


def town_level(game, state, city_id):
    if state is not None:
        cities = state.extension.get('facilities', {}).get('cities', {})
        if city_id in cities:
            return cities[city_id]['town']

    from .facilities import opening_view
    return opening_view(game.catalog.data, city_id)['town']


def civilian_grain(population, town=1, *, state=None):
    if economy_rules.version(state) == economy_rules.CURRENT and grain_units.current_rations():
        percent = economy_rules.TOWN_AGRICULTURE[town].resident_rate_percent
    else:
        percent = 5 if grain_units.current_rations() else 1
    divisor = 100 * grain_units.denominator()
    return (30 * population * percent + divisor - 1) // divisor


def grain_balance(production, upkeep, owner, population=0, *, town=1, state=None):
    civilian = civilian_grain(population, town, state=state)
    if owner == 'neutral':
        production = upkeep = civilian = 0
    return dict(production=production, upkeep=upkeep, civilian=civilian,
                net=production - upkeep - civilian)


def absent_troops(game, state, *, marching=None):
    from .domestic import _marching

    from .diplomacy_envoys import busy as diplomatic_envoys
    absent = (_marching(game, state) if marching is None else marching) - diplomatic_envoys(state)
    if visit := state.extension.get('runan_yuan_audience'):
        absent.discard(visit['officer'])  # Only Liu Bei visits the court; his soldiers remain in garrison.
    if state.battle:
        absent.update(unit['id'] for side in ('attackers', 'defenders') for unit in state.battle[side])
    return absent


def stationed_troops(game, state, absent=None, *, cities=None):
    if absent is None:
        absent = absent_troops(game, state)
    from . import han_autonomy
    return {key: sum(state.officers[i].troops for i in city.roster.officer_ids
                     if i not in absent and state.officers[i].alive)
            for key, city in (state.cities if cities is None else cities).items() if city.owner != 'neutral' or han_autonomy.local(state,key)}


def garrison_grain(game, state, absent=None, *, stationed=None):
    if stationed is None:
        stationed = stationed_troops(game, state, absent)
    return {key: (garrison_grain_cost(game.catalog.data, key, state.year, state.month,
                                    stationed[key], city.reserves) if key in stationed else 0)
            for key, city in state.cities.items()}


def turn_rations(monthly, installment):
    """Cumulative thirds avoid charging three rounded-up monthly fractions."""
    return monthly * installment // 3 - monthly * (installment - 1) // 3


def settle_turn_grain(game, state):
    from . import logistics_strategy, strategic_granary
    strategic = strategic_granary.enabled(state)
    absent = absent_troops(game, state)
    stationed_before = stationed_troops(game, state, absent)
    garrisons = garrison_grain(game, state, stationed=stationed_before)
    observed = logistics_strategy.observed()
    cities = state.extension.get('city_development', {}).get('cities', {})
    names = None
    feeding = 'food' in state.extension
    if feeding:
        from . import food
        batch = food.begin_meals(game,state)
    circulating = state.extension.get('fiscal_balance') in (3, 4)
    if circulating:
        from . import grain_flow
    installment = {11: 1, 21: 2, 1: 3}[state.day]
    from . import han_autonomy
    for key, city in state.cities.items():
        if not han_autonomy.inhabited(state,key):
            continue
        development = cities.get(key)
        population = development['population'] if development else 0
        residents = civilian_grain(population, town_level(game, state, key), state=state)
        required = turn_rations(garrisons[key] + residents, installment)
        due = food.serve(state,city,required,installment,batch) if feeding else required
        paid = min(due, city.grain)
        if strategic and city.owner!='neutral':
            strategic_granary.spending(state,city,paid,'civilian_and_garrison')
        city.grain -= paid
        missing = due - paid
        if missing and city.owner!='neutral' and 'taxation' in state.extension:
            from . import taxation
            aid = taxation.help_residents(state,city,missing,turn_rations(residents,installment),required-missing)
            missing -= aid
            if circulating and missing:
                missing -= grain_flow.cover(game,state,city,missing,turn_rations(residents,installment)-aid)
        if observed:
            resident_due = turn_rations(residents, installment)
            logistics_strategy.observe('city_meal_settled', state, owner=city.owner, city=key,
                settlement_tick=state.turn*10, population=population, active_garrison=stationed_before[key],
                reserve_troops=city.reserves, resident_due=resident_due, garrison_due=required-resident_due,
                required_grain=required, paid_grain=required-missing, missing_grain=missing,
                grain_before_settlement=city.grain+paid, grain_after_settlement=city.grain)
        if not missing:
            continue

        def loss(value):
            return value * missing // (10 * required)

        stationed = [i for i in city.roster.officer_ids if i not in absent and state.officers[i].alive]
        had_garrison = city.reserves > 0 or any(state.officers[i].troops for i in stationed)
        lost = loss(city.reserves)
        city.reserves -= lost
        for ident in stationed:
            officer = state.officers[ident]
            reduction = loss(officer.troops)
            officer.troops -= reduction
            lost += reduction
        state.soldiers['lost'] += lost
        if development:
            if had_garrison:
                spirit = development.get('garrison_spirit', 100)
                development['garrison_spirit'] = spirit - loss(spirit)
            from . import seismic_belts
            step = seismic_belts.population_step(state)
            affected = step * loss(population // step)
            if affected and seismic_belts.refugees(state):
                from . import refugees
                # Split the original shortage debit. Do not debit evacuees twice.
                fleeing = refugees.share(affected, 8000, state)
                refugees.displace(state, key, 'hunger', fleeing)
                affected -= fleeing
            development['population'] -= affected
            for field in ('governance', 'land', 'industry'):
                development[field] -= loss(development[field])
        if city.owner == state.player:
            from .map_presentation import city_names
            if names is None:
                names = city_names(game.catalog, state.year, state.month)
            game._note(state, f'{names[key]}本旬缺粮{missing}/{required}，兵员损失{lost}人。')


def frontier_maintenance(game, state):
    """Settle the monthly gold cost of frontier facilities."""
    outposts = frontier_outposts_view(game.catalog.data, state)
    if not outposts:
        return outposts
    from .map_presentation import city_names

    names = city_names(game.catalog, state.year, state.month)
    for key, row in outposts.items():
        outpost = state.cities[key]
        if outpost.owner == 'neutral':
            continue
        cost = row['monthly_maintenance']
        sponsor = state.cities.get(row['sponsor_city'])
        if sponsor is not None:
            paid = min(cost, sponsor.gold)
            sponsor.gold -= paid
        if outpost.owner != state.player:
            continue
        if sponsor is None:
            note = f'{names[key]}未连通己方郡城，{cost}金维护费未支付。'
        else:
            unpaid = f'，尚缺{cost - paid}金' if paid < cost else ''
            note = f'{names[sponsor.id]}为{names[key]}支付维护费{paid}金{unpaid}。'
        game._note(state, note)
    return outposts


def opening_development(data, city_id, tier):
    """Use the existing dated economy to set remake development baselines."""
    profile = data.get('city_profiles', {}).get(city_id, {})
    if profile.get('economy_numeric_basis') != 'authorial_remake_balance_not_historical_measurement':
        return {}
    income = data.get('city_income', {}).get(city_id)
    if income is None:
        return {}
    size = TIER_MULTIPLIERS[tier]
    gold, grain = income['gold'], income['grain']
    controlled = data['initial_owners'].get(city_id, 'neutral') != 'neutral'
    # Grain and gold already account for regional geography, war and recovery.
    # Use per-tier production for governance so a capital is not automatically
    # more stable than a prosperous small city.
    stability = (gold + grain // 4) // (4 * size)
    return dict(land=min(850, 40 * size + grain),
                industry=min(850, 36 * size + 2 * gold),
                population=min(8500, 200 * size + 2 * grain + 3 * gold) * 100,
                governance=min(92, (58 if controlled else 47) + stability))


def apply_opening_sizes(data, rules):
    """Apply reviewed settings once to an untransformed canonical source.

    Canonical shared/scenario values retain their authored date/region/history
    effects. Only the changed size multiplier is applied, with the existing
    stock quantums. Generated catalogs record their resolved opening tiers,
    allowing the same helpers to calculate later production without inflation.
    """
    if 'city_scale_rules' in data:
        raise ValueError('City-size opening transformation already applied')
    if rules.get('schema') != 'tk2-city-scale-rules-v1':
        raise ValueError('Unknown city-size rules schema')
    if rules.get('tier_multipliers') != TIER_MULTIPLIERS:
        raise ValueError('Unexpected city-size multipliers')
    profiles = data['city_profiles']
    for city_id, rule in rules['cities'].items():
        if city_id not in profiles or rule['tier'] not in TIER_MULTIPLIERS:
            raise ValueError('Invalid city-size opening rule: ' + city_id)
        if profiles[city_id]['tier'] != rule['source_tier']:
            raise ValueError('Canonical source tier changed: ' + city_id)
        previous = (0, 0)
        for change in rule.get('changes', []):
            date = change['from_date']
            if (not isinstance(date, list) or len(date) != 2 or
                    type(date[0]) is not int or type(date[1]) is not int or
                    not 1 <= date[0] <= 9999 or not 1 <= date[1] <= 12 or
                    tuple(date) <= previous or change['tier'] not in TIER_MULTIPLIERS):
                raise ValueError('Invalid city-size change: ' + city_id)
            previous = tuple(date)
    data['city_scale_rules'] = deepcopy(rules)
    year, month = data['start_year'], data['start_month']
    for city_id, rule in rules['cities'].items():
        profile = profiles[city_id]
        source_tier, tier = profile['tier'], tier_at(data, city_id, year, month)
        numerator, denominator = TIER_MULTIPLIERS[tier], TIER_MULTIPLIERS[source_tier]
        if source_tier != tier:
            for section, quantums in (('initial_city_resources', rules['stock_quantum']),
                                      ('city_income', dict.fromkeys(FIELDS, 1))):
                for field, value in data[section][city_id].items():
                    data[section][city_id][field] = _scaled(value, numerator, denominator, quantums[field])
        profile.update(tier=tier, label=TIER_LABELS[tier],
                       basis='user_authored_remake_city_scale_setting',
                       tier_basis='user_authored_remake_city_scale_setting',
                       tier_date_precision='game_year_boundary_not_historical_city_classification')
