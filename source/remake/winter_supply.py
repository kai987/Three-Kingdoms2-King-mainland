"""Optional winter transport, paid transfers and local siege provisions."""
from . import operations, payroll

# Overridden only by separate observation processes for cumulative pilot runs.
LEVEL = 4


def enabled(state, step=1):
    return LEVEL >= step and state.extension.get(operations.FIELD, {}).get('winter_supply') is True


def demand(month, monthly, free, warehouse, gap):
    """Plan against uncommitted stock, without treating a reserve tag as starvation."""
    # Two months in transit, a dispatch cycle, then winter insurance. Outside
    # the normal shipping season reopen only for cities with <2 months on hand.
    months = 5 if month in (7, 8, 9, 10, 11) else 4 if month in (12, 1, 2) else 3
    if warehouse < (months if month not in (3, 4, 5, 6) else 2) * monthly:
        gap = max(gap, months * monthly - max(0, free))
    return gap


def threatened(state):
    """One batch of hostile arrivals. Rebuild on a new march, recall or conquest."""
    return {m['target'] for m in state.extension['travel']['marches']
            if m['kind'] == 'attack' and m.get('status') == 'outbound'
            and m['owner'] != state.cities[m['target']].owner}


def pressure(state, city, short):
    """Review once at month opening. Small rosters are not a source of reinforcements."""
    if state.day == 1 and state.extension.get('civic_affairs', {}).get('version') == 4:
        months = 6 if len(city.roster.officer_ids) >= 20 else 3
        if len(city.roster.officer_ids) >= 9 and city.gold < months * payroll.monthly_due(state, city)['gold']:
            return True
    if state.day != 1 or len(city.roster.officer_ids) < 12:
        return False
    arrears = any(r and r['owner'] == city.owner and r['gold_paid'] < r['gold']
                  for r in (short.get(str(k)) for k in city.roster.officer_ids))
    return arrears and city.gold < payroll.monthly_due(state, city)['gold']


def credit(state, city, market, rate, batch, debt, *, siege=False):
    """One local merchant line across meals and salary, never renewed by capture."""
    months = 3 if siege or state.month in (11, 12, 1, 2) else 1
    limit = (months * market['monthly_supply'] * rate + batch - 1) // batch
    return max(0, limit - debt)


def defend(state, city, load, daily, divisor):
    # Defence retains first call on ten days. Earmark at most one payroll from
    # the balance. This is a smaller load, never a second inventory.
    keep = payroll.monthly_due(state, city)['grain']
    minimum = (10 * daily + divisor - 1) // divisor
    return min(load, max(minimum, city.grain - keep))


def posting_room(state, city, gold_floor, grain_floor):
    """Further limit arrivals by free resources after current and inbound staff."""
    from . import fiscal, strategic_granary
    account = state.extension['taxation']['cities'][city.id]
    meal = state.extension['food']['cities'][city.id]['meal']
    if account['flow']['due'] or account['debt'] or meal.get('missing'):
        return 0, 0
    # Work commitments and three payrolls are in the floors already. Do not
    # count harvests, convoys or next month's receipts as existing supplies.
    cash = (city.gold - gold_floor) // fiscal.MONTHS
    food = (strategic_granary.available(state, city) - grain_floor - 500) // fiscal.MONTHS
    return cash, food - 3 * meal.get('need', 0)
