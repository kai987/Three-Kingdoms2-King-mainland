"""AI district payroll. Runs under the existing monthly payroll guard only."""
from . import grain_rotation
from . import (city_economy, facilities, fiscal, operations, payroll, strategic_granary,
               winter_agriculture, winter_supply)


def _buffer(game, state, key, row, monthly):
    """Protect two months plus the largest projected deficit through next quarter.

    The latest ordinary tax receipt bounds the amount of each gross harvest
    usable as cereals. Exclude loans. A future receipt can never fund a payment.
    """
    last = row['last']
    ceiling = max(0, last.get('accepted', 0) - last.get('loan', 0) - last.get('paid', 0))
    if not ceiling:
        return (5 * monthly + 1) // 2 if not last else 3 * monthly
    region = winter_agriculture.region_for(game, key) if winter_agriculture.planning_enabled(state) else None
    draw = peak = 0
    for n in range(3):
        year, month = divmod(state.year * 12 + state.month + n, 12)
        date = year, month + 1
        grain = city_economy.monthly_income(game, key, state, date=date)['grain']
        factor = winter_agriculture.planning_multiplier(state, region, date) if region is not None else 100
        draw += monthly - min(ceiling, grain * min(factor, 100) // 100)
        peak = max(peak, draw)
    return 2 * monthly + peak


def settle(game, state, accounts, payrolls, groups, garrison):
    """Try local grain first. Families may collect surplus in kind in their district."""
    counts = state.extension['civic_affairs']['counts']
    from . import granary_safety, public_granary
    vulnerable = granary_safety.enabled(state)
    budgeted = state.extension['civic_affairs']['version'] == 4
    danger = seats = None
    for keys in groups:
        if state.cities[keys[0]].owner in ('neutral', state.player):
            continue
        needs = {}
        for key in keys:
            row, city = accounts[key], state.cities[key]
            gap = payrolls[key]['gold'] - city.gold - row['stipend'].get('gold', 0) - row['settlement']['covered']
            if gap > 0 and not row['settlement']['paid'] and operations.allowed(state, city, 'payroll'):
                needs[key] = gap
        if not needs:
            continue
        if danger is None:
            danger = winter_supply.threatened(state)
        if garrison is None:
            garrison = city_economy.garrison_grain(game, state)
        batch = facilities._rule(game, 'trade_batch_grain')
        offers = {}
        for key in keys:
            city, row, due = state.cities[key], accounts[key], payrolls[key]
            if vulnerable and granary_safety.site(state, key).get('durability', 100) < 100:
                continue
            if (key in danger or row['debt'] or row['hungry'] or row['flow']['due'] or row['unpaid']
                    or row['history'] and row['history'][-1]['hungry']
                    or state.extension['food']['cities'][key]['meal'].get('missing')
                    or not operations.allowed(state, city, 'payroll')):
                continue
            town = city_economy.town_level(game, state, key)
            people = state.extension['city_development']['cities'][key]['population']
            monthly = city_economy.civilian_grain(people, town, state=state) + garrison.get(key, 0) + due['grain']
            old = row['stipend']
            free = (strategic_granary.available(state, city) - fiscal.commitments(state, city)[1]
                    - due['grain'] - old.get('grain', 0))
            if grain_rotation.ledger(state):
                free = min(free, grain_rotation.payable(state,city)-due['grain']-old.get('grain',0))
            if free <= 2 * monthly:
                continue
            rate = facilities.market_rate(game, town, 'sell', state.month, state=state, city=key)
            if key in needs:
                if not budgeted and (not 3 <= state.month <= 8 or (vulnerable and needs[key] > payroll.CLERK_GOLD)):
                    continue
                total = needs[key] + old.get('gold', 0)
                price = old.get('rate', rate)
                unit = old.get('batch', batch)
                grain = (total * unit + price - 1) // price
                extra = grain - old.get('grain', 0)
                if free - extra < (3 if budgeted else 2) * monthly or free - extra < _buffer(game, state, key, row, monthly):
                    continue
                row['stipend'] = dict(gold=total, grain=grain, batch=unit, rate=price)
                counts['in_kind_cities'] += 1
                counts['in_kind_credit'] += needs.pop(key)
                counts['in_kind_grain'] += extra
            elif (not row['settlement']['covered'] and not row['flow']['payGrain']
                  and not state.extension['civic_affairs']['loans'].get(key)
                  and operations.allowed(state, city, 'grain')):
                # A household can collect food at a linked treasury, just
                # like its monetary stipend. Do not sell to a full market.
                # Keep twelve months, and draw at most 1/48 of free stock.
                spare = min(free - 12 * monthly, free // 48)
                if vulnerable and spare > 0:
                    # Keep an annual food buffer plus a physical disaster reserve.
                    # The budget trial can draw on the upper half of intact stores.
                    if seats is None:
                        seats = public_granary.headquarters(game, state)
                    cap = public_granary.capacity(game, state, city, seats)
                    local = city.grain - due['grain'] - old.get('grain', 0)
                    floor = (cap + 1) // 2 if budgeted else (9 * cap + 9) // 10
                    spare = min(spare, local - floor)
                if spare > 0 and spare * rate >= batch:
                    offers[key] = spare * rate // batch, rate

        # Cover whole gaps, smallest first. Each donor still has a 1/48 cap.
        budget = sum(n for n, _ in offers.values())
        remaining = 0
        for key in sorted(needs, key=lambda k: (needs[k], k)):
            amount = needs[key]
            if amount > budget or (not budgeted and amount > payroll.CLERK_GOLD):
                break
            accounts[key]['settlement']['covered'] += amount
            budget -= amount
            remaining += amount
        if not remaining:
            continue
        for key, (limit, rate) in sorted(offers.items(), key=lambda item: (-item[1][1], item[0])):
            amount = min(limit, remaining)
            qty = (amount * batch + rate - 1) // rate
            grain_rotation.take(state, state.cities[key], qty, 'pay')
            state.cities[key].grain -= qty
            accounts[key]['settlement']['paid'] += amount
            counts['district_grants'] += 1
            counts['district_grain'] += qty
            counts['district_gold'] += amount
            remaining -= amount
            if not remaining:
                break


def purchase_budget(state, city, account, wages, surplus):
    """Cap optional purchases, never emergency purchases or payroll, in cash."""
    if (account.get('unpaid') or account.get('flow', {}).get('due')
            or state.extension['civic_affairs']['loans'].get(city.id)):
        return 0
    revenue = state.extension['city_revenue']['cities'][city.id]['previous'].get('gold', 0)
    return min(max(0, surplus - 3 * max(0, wages - revenue)) // 4, revenue // 2)


def can_expand(state, city, wages, fee=0):
    """Budget for a new recurring obligation using actual posted taxes only."""
    row = state.extension['taxation']['cities'][city.id]
    if (row['unpaid'] or row['hungry'] or row['debt'] or row['flow']['due']
            or state.extension['civic_affairs']['loans'].get(city.id)):
        return False
    receipts = state.extension['city_revenue']['cities'][city.id]['previous']
    gap = max(0, wages - receipts.get('gold', 0))
    return city.gold >= fee + fiscal.commitments(state, city)[0] + 3 * wages + 6 * gap


def crowded_arrears(state, city):
    """Previous monthly bills only. A new settlement replaces the entire ledger."""
    if (state.extension.get('civic_affairs', {}).get('version') != 4
            or city.owner in ('neutral', state.player) or len(city.roster.officer_ids) < 30):
        return False
    unpaid = state.extension.get('payroll', {}).get('shortfalls', {})
    return len(unpaid) >= 30 and sum(
        unpaid.get(str(i), {}).get('owner') == city.owner for i in city.roster.officer_ids) >= 30
