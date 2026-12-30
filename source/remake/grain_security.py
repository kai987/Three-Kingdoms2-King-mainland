"""Treasury clearing, construction stores and pre-winter transport for new games."""
from . import grain_rotation
from . import city_economy, facilities, fiscal, grain_market, operations, winter_supply

# Only overridden by independent observer processes in the cumulative comparison.
PHASE = 4
FIELDS = ('debtAid', 'debtSent', 'payGrain', 'payCost', 'payAid', 'paySent',
          'raised', 'freightAid', 'freightSent')


def enabled(state, phase=1):
    return state.extension.get(fiscal.FIELD) == 4 and PHASE >= phase


def clearing(game, state, accounts, groups, payrolls, offers):
    """After family pay allocation, before individual deductions. No intercity grain transfer."""
    secure = winter_supply.enabled(state, 3)
    siege = winter_supply.threatened(state) if secure else set()
    for keys in groups:
        spare, debts, quotes = {}, {}, {}
        for key in keys:
            city = state.cities[key]
            account = accounts[key]
            row = account['flow']
            bill = account['settlement']
            due = payrolls[key]
            # Project the exact debit that pay_city will make. Issued is already
            # included in the stipend. Family-pay donors have already paid.
            debit = min(city.gold, due['gold'] - account['stipend'].get('gold', 0) - bill['covered'])
            after = city.gold - debit
            free = max(0, after - fiscal.floors(state, city, due=due)[0])
            short = due['grain'] - grain_rotation.payable(state, city)
            if short > 0 and enabled(state, 4):
                stock = grain_market.available(state, key, 'buy')
                if stock and grain_rotation.ledger(state):
                    from . import public_granary
                    lots = grain_rotation.ledger(state)['cities'][key]['market']
                    stock = min(public_granary.room(game,state,city), sum(
                        q for d, _, q in lots if grain_rotation.month(state)-d < 24))
                if stock:
                    town = city_economy.town_level(game, state, key)
                    rate = facilities.market_rate(game, town, 'buy', state.month, state=state, city=key)
                    batch = facilities._rule(game, 'trade_batch_grain')
                    qty = min(short, stock)
                    cost = (qty * rate + batch - 1) // batch
                    quotes[key] = (qty, cost, rate, batch, min(after, cost))
                    free = max(0, free - cost)
            if row['due'] > free:
                debts[key] = row['due'] - free
            elif key in offers and not row['due']:
                # A donor retains its own three future payrolls, the transport
                # floor and the city's policy margin after this month's debit.
                excess = offers[key] - bill['paid'] - debit
                if free and excess > 0:
                    spare[key] = min(free, excess)

        # Buy only the missing salary grain. Local and shared cash precede credit. A neighbour
        # may pay the merchant directly, never the receiving city's treasury.
        budget = sum(spare.values())
        paid = 0
        for key, (qty, cost, rate, batch, local) in quotes.items():
            city = state.cities[key]
            row = accounts[key]['flow']
            credit = 0
            if secure and local + budget - paid < cost and operations.allowed(state, city, 'payroll'):
                credit = winter_supply.credit(state, city, grain_market.row(state, key),
                                              rate, batch, row['due'], siege=key in siege)
            amount = min(qty, (local + budget - paid + credit) * batch // rate)
            if not amount:
                continue
            price = (amount * rate + batch - 1) // batch
            aid = min(budget - paid, max(0, price - local))
            borrowed = max(0, price - local - aid)
            paid += aid
            grain_market.transfer(state, key, 'buy', amount, gold=price, rate=rate, channel='payroll')
            city.gold -= price - aid - borrowed
            row['due'] += borrowed
            row['borrowed'] += borrowed
            city.grain += amount
            accounts[key]['flow'].update(payGrain=amount, payCost=price, payAid=aid)
        aid = min(budget - paid, sum(debts.values()))
        if paid or aid:
            # Use disjoint cumulative shares of the same pool for the two bills.
            combined = dict(fiscal._shares(keys, spare, paid + aid))
            for key, value in fiscal._shares(keys, combined, paid):
                state.cities[key].gold -= combined[key]
                accounts[key]['flow'].update(paySent=value, debtSent=combined[key]-value)
        if aid:
            for key, value in fiscal._shares(keys, debts, aid):
                row = accounts[key]['flow']
                row['due'] -= value
                # Acquired towns have already opened their local trading month.
                # Record the payment now even if the local balance step skips them.
                row['debtAid'] = row['repaid'] = value


def target(month, demand, stock):
    """Project the gap through the possible 60-day lead time plus a safety month."""
    months = 4 if month in (7, 8, 9, 10, 11) else 3
    return months * demand - max(0, stock)
