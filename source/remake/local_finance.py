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


def _raise_aid(state, keys, accounts, payrolls, needs, danger):
    """Sell unreserved local goods for a linked household after ordinary clearing."""
    from . import city_revenue
    left = sum(needs.values())
    raised = 0
    for key in keys:
        city, row = state.cities[key], accounts[key]
        if (key in needs or key in danger or row['settlement']['covered'] or row['unpaid']
                or row['hungry'] or row['debt'] or row['flow']['due']
                or state.extension['civic_affairs']['loans'].get(key)
                or state.extension['food']['cities'][key]['meal'].get('missing')
                or city.gold < payrolls[key]['gold'] or city.grain < 3 * payrolls[key]['grain']):
            continue
        income = city_revenue.fund_shortfall(state, city, left)
        row['flow']['raised'] += income
        aid = min(income, left)
        row['settlement']['paid'] += aid
        city.gold -= aid
        raised += aid
        left -= aid
        if not left:
            break
    if raised:
        for key, amount in fiscal._shares(keys, needs, raised):
            accounts[key]['settlement']['covered'] += amount


def _claims(state, accounts, payrolls, keys):
    needs = {}
    for key in keys:
        row, city = accounts[key], state.cities[key]
        gap = payrolls[key]['gold'] - city.gold - row['stipend'].get('gold', 0) - row['settlement']['covered']
        if gap > 0 and not row['settlement']['paid'] and operations.allowed(state, city, 'payroll'):
            needs[key] = gap
    return needs


def district_sales(state, accounts, payrolls, groups):
    """Close cash claims before quoting grain. Never sell player stock."""
    danger = None
    for keys in groups:
        if len(keys) > 1 and state.cities[keys[0]].owner not in ('neutral', state.player):
            needs = _claims(state, accounts, payrolls, keys)
            if needs:
                if danger is None:
                    danger = winter_supply.threatened(state)
                _raise_aid(state, keys, accounts, payrolls, needs, danger)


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
        needs = _claims(state, accounts, payrolls, keys)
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

        # Close small gaps first. V4 can pay part of the final claim from
        # the same donor limits rather than abandoning the remaining budget.
        budget = sum(n for n, _ in offers.values())
        remaining = 0
        for key in sorted(needs, key=lambda k: (needs[k], k)):
            amount = min(needs[key], budget) if budgeted else needs[key]
            if not amount or amount > budget or (not budgeted and amount > payroll.CLERK_GOLD):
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


def family_rations(game, state, accounts, payrolls, groups, garrison):
    """One final, in-district household draw after local purchases and stipends.

    Only the recipient's pay receipt changes. No field supply, portable cargo,
    sales revenue, credit line or younger lot appears in the short city.
    """
    danger = None
    for keys in groups:
        if not keys or state.cities[keys[0]].owner in ('neutral', state.player):
            continue
        needs = {}
        for key in keys:
            due = payrolls[key]['grain']
            if not due:
                continue
            short = due + accounts[key]['stipend'].get('grain', 0) - grain_rotation.payable(state, state.cities[key])
            if short > 0:
                needs[key] = min(short, due)
        if not needs:
            continue
        if danger is None:
            danger = winter_supply.threatened(state)
        if len(keys) == 1:
            key = keys[0]
            if key not in danger:
                _island_rations(game, state, state.cities[key], accounts[key], payrolls[key], needs[key])
            continue
        # Exclude besieged nodes, including as intermediate collection points.
        safe = set(keys) - danger
        if not safe.intersection(needs):
            continue
        if garrison is None:
            garrison = city_economy.garrison_grain(game, state)
        districts = (keys,) if len(safe) == len(keys) else fiscal.districts(game, state, safe)
        for district in districts:
            left = sum(needs.get(k, 0) for k in district)
            if not left:
                continue
            drawn = 0
            for key in district:
                row, city = accounts[key], state.cities[key]
                if (key in needs or row['hungry'] or row['debt'] or row['unpaid']
                        or row['flow']['due'] or row['flow']['payGrain']
                        or state.extension['food']['cities'][key]['meal'].get('missing')
                        or row['history'] and row['history'][-1]['hungry']):
                    continue
                town = city_economy.town_level(game, state, key)
                people = state.extension['city_development']['cities'][key]['population']
                own = payrolls[key]['grain'] + row['stipend'].get('grain', 0)
                monthly = (city_economy.civilian_grain(people, town, state=state)
                           + garrison.get(key, 0) + payrolls[key]['grain'])
                # Strategic reserves can already include future meals.
                # Protect both floors without earmarking the same grain twice.
                free = (min(strategic_granary.available(state, city), city.grain - 6 * monthly)
                        - fiscal.commitments(state, city)[1] - own)
                amount = min(left, free, grain_rotation.payable(state, city) - own)
                if amount <= 0:
                    continue
                grain_rotation.take(state, city, amount, 'pay')
                city.grain -= amount
                row['settlement']['grain_drawn'] = amount
                drawn += amount
                left -= amount
                if not left:
                    break
            if drawn:
                for key, qty in fiscal._shares(district, needs, drawn):
                    if qty:
                        accounts[key]['settlement']['grain_covered'] = qty
            if left and len(district) > 1:
                _market_rations(game, state, district, accounts, payrolls, needs)

def _island_rations(game, state, city, row, due, gap):
    """A disconnected treasury can only procure from its own remaining market."""
    from . import city_revenue, grain_market, public_granary
    if (gap <= 0 or row['hungry'] or not operations.allowed(state, city, 'payroll')
            or state.extension['food']['cities'][city.id]['meal'].get('missing')):
        return
    key = city.id
    market = grain_market.row(state, key)
    if not market or market['stock'] <= market['monthly_supply']:
        return
    qty = min(gap, market['stock'] - market['monthly_supply'], public_granary.room(game, state, city))
    ledger = grain_rotation.ledger(state)
    if ledger:
        now = grain_rotation.month(state)
        qty = min(qty, sum(n for date, _, n in ledger['cities'][key]['market'] if now-date < 24))
    if qty <= 0:
        return
    town = city_economy.town_level(game, state, key)
    rate = facilities.market_rate(game, town, 'buy', state.month, state=state, city=key)
    batch = facilities._rule(game, 'trade_batch_grain')
    cost = (qty * rate + batch - 1) // batch
    credit = row['stipend'].get('gold', 0) + row['settlement']['covered']
    cash = max(0, city.gold - fiscal.commitments(state, city)[0])
    budget = max(0, cash - due['gold'])
    if budget < cost:
        offers = city_revenue.choices(state, city)
        for good in sorted(offers, key=offers.get, reverse=True):
            if good not in ('tea', 'spice', 'silk', 'brocade'):
                continue
            if credit and city.gold + offers[good] > due['gold'] - credit:
                continue
            income = city_revenue._post_sale(state, city, good, offers[good])
            row['flow']['raised'] += income
            operations.record_sale(state, city, 'payroll', good)
            budget += income
            break
    if (city.gold + credit) * 2 < due['gold']:
        budget += min(cash // 2, due['gold'] // 20)
    qty = min(qty, budget * batch // rate)
    if qty:
        cost = (qty * rate + batch - 1) // batch
        grain_market.transfer(state, key, 'buy', qty, gold=cost, rate=rate, channel='payroll')
        city.gold -= cost
        city.grain += qty
        row['flow']['payGrain'] += qty
        row['flow']['payCost'] += cost


def _market_rations(game, state, district, accounts, payrolls, needs):
    """Pay a local merchant directly from safe district treasuries.

    Only the residual grain claim can be purchased. Do not spend the last
    two payrolls or open a second loan. Keep one market restock for meals.
    """
    from . import grain_market, public_granary
    offers = {}
    for key in district:
        city, row = state.cities[key], accounts[key]
        if (key in needs or row['unpaid'] or row['hungry'] or row['flow']['due'] or row['debt']
                or row['settlement']['covered'] or state.extension['civic_affairs']['loans'].get(key)
                or state.extension['food']['cities'][key]['meal'].get('missing')):
            continue
        keep = fiscal.commitments(state, city)[0] + 2 * payrolls[key]['gold'] + 10
        if city.gold > keep:
            offers[key] = city.gold - keep
    budget = sum(offers.values())
    spent = 0
    for key in district:
        if spent == budget:
            break
        if key not in needs:
            continue
        row, city = accounts[key], state.cities[key]
        gap = needs[key] - row['settlement'].get('grain_covered', 0)
        market = grain_market.row(state, key)
        if gap <= 0 or not market or market['stock'] <= market['monthly_supply']:
            continue
        qty = min(gap, market['stock'] - market['monthly_supply'], public_granary.room(game, state, city))
        if grain_rotation.ledger(state):
            lots = grain_rotation.ledger(state)['cities'][key]['market']
            now = grain_rotation.month(state)
            qty = min(qty, sum(n for date, _, n in lots if now-date < 24))
        town = city_economy.town_level(game, state, key)
        rate = facilities.market_rate(game, town, 'buy', state.month, state=state, city=key)
        batch = facilities._rule(game, 'trade_batch_grain')
        qty = min(qty, (budget - spent) * batch // rate)
        if qty <= 0:
            continue
        cost = (qty * rate + batch - 1) // batch
        grain_market.transfer(state, key, 'buy', qty, gold=cost, rate=rate, channel='payroll')
        city.grain += qty
        row['flow']['payGrain'] += qty
        row['flow']['payCost'] += cost
        row['flow']['payAid'] += cost
        spent += cost
    if spent:
        for key, value in fiscal._shares(district, offers, spent):
            state.cities[key].gold -= value
            accounts[key]['flow']['paySent'] += value
