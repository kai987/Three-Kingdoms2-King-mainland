"""Optional one-turn repricing of distant follow-up city supplies."""
from .errors import GameError

FIELD = 'grain_timing_rules_version'
POOL = 'grain_timing_reviews'
VERSION = 3083


def configure(state, version):
    if type(version) is not int or version not in (0, VERSION) or (
            version and state.extension.get('transport_coordination_rules_version') != 30412):
        raise GameError('調糧複核需要 V3.0.4.1.2 輸送統籌。')
    if version:
        state.extension.update({FIELD: version, POOL: {}})


def validate(state):
    if FIELD not in state.extension and POOL not in state.extension:
        return
    reviews = state.extension.get(POOL)
    if (type(state.extension.get(FIELD)) is not int or state.extension[FIELD] != VERSION
            or state.extension.get('transport_coordination_rules_version') != 30412 or not isinstance(reviews, dict)):
        raise ValueError('Invalid grain timing rules')
    for city, row in reviews.items():
        if (city not in state.cities or not isinstance(row, list) or len(row) != 3
                or not isinstance(row[0], str) or row[0] not in state.extension['command_books']['factions']
                or any(type(n) is not int for n in row[1:])
                or not 1 <= row[1] <= row[2] <= state.turn):
            raise ValueError('Invalid grain timing review')


def due(reviews, demand, turn):
    record = reviews.get(demand.target)
    return (demand.kind == 'city' and record is not None
            and record[:2] == [demand.owner, demand.created] and record[2] + 1 == turn)


def fallback(state, row, choices, plan, now, books, reserve):
    """Use a real same-city funded quote as the conservative next-turn option.

    Do not allocate a buyer, grain or a book in advance. Recheck every pass;
    actual next-turn purchases use normal current-price and personnel checks.
    """
    d = row.demand
    if d.kind != 'city' or not d.installments or d.priority < 4 or row.days >= 20 or state.day >= 21:
        return None
    deadline, gap = d.installments[0]
    if deadline < now + 40 or row.conservative_arrival + 10 >= deadline:
        return None
    forecast = plan.cities[d.target]
    if not forecast.convoy_receipts or any(f['status'] != 'reliable' for f in forecast.convoy_receipts):
        return None
    if not any(f['net'] > 0 and now + 10 * f['eta'] < deadline for f in forecast.convoy_receipts):
        return None
    city = state.cities[d.target]
    budget = plan.budgets[d.target]
    if (budget['threatened'] or plan.budgets[row.source]['threatened'] or
            city.grain - budget['reserved_grain'] < sum(cost for _, cost, _ in forecast.timeline[:2])):
        return None
    minimum_gold = budget['wage_gold'] + plan.commitments.amount(city.id, 'gold')
    return next((local for local in choices if local.channel == 'local' and local.demand == d
                 and local.source == local.target == city.id and local.escorts
                 and local.net >= max(gap, min(d.remaining, row.net))
                 and local.gold <= city.gold - minimum_gold
                 and local.command_books <= books - reserve), None)


def defer(state, row, choices, plan, now, books, reserve):
    d = row.demand
    reviews = state.extension[POOL]
    previous = reviews.get(d.target)
    if previous and previous[:2] == [d.owner, d.created] and previous[2] != state.turn:
        return False
    alternative = fallback(state, row, choices, plan, now, books, reserve)
    if alternative is None:
        return False
    first = previous != [d.owner, d.created, state.turn]
    if first:
        reviews[d.target] = [d.owner, d.created, state.turn]
        from . import transport_coordination
        transport_coordination.observe('grain_deferred', state, owner=d.owner, target=d.target,
            opened=d.created, first_bill=d.deadline, balance=d.remaining, source=row.source,
            channel=row.channel, original_arrival=row.conservative_arrival, fallback_grain=alternative.net,
            fallback_gold=alternative.gold, available_books=books, buyer=alternative.escorts[0])
    return True
