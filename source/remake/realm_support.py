"""Voluntary fiscal and defensive policy. Only isolated trials override LEVEL."""
from . import operations, payroll

LEVEL = 3


def enabled(state, step=1):
    return LEVEL >= step and state.extension.get(operations.FIELD, {}).get('support') is True


def emergency_pay(state, groups, accounts, payrolls):
    """Second clearing only for residual monetary claims, never a treasury grant."""
    from . import domestic, fiscal
    for keys in groups:
        if len(keys) < 2:
            continue
        needs = {}
        for k in keys:
            row = accounts[k]
            gap = (payrolls[k]['gold'] - state.cities[k].gold
                   - row['stipend'].get('gold', 0) - row['settlement']['covered'])
            if gap > 0:
                needs[k] = gap
        if not needs:
            continue
        offers = {}
        for k in keys:
            city, row = state.cities[k], accounts[k]
            if (k in needs or row['settlement']['covered'] or row['hungry'] or row['debt']
                    or row['unpaid'] or row['flow']['due'] or city.grain < 2 * payrolls[k]['grain']
                    or row['history'] and row['history'][-1]['hungry']):
                continue
            policy = domestic.appointments(state, city.owner).get('policy', {})
            floor = max(20, policy.get('gold_floor', 0)) if city.owner == state.player else 20
            keep = floor + fiscal.commitments(state, city)[0] + 2 * payrolls[k]['gold']
            if city.gold > keep:
                offers[k] = city.gold - keep
        amount = min(sum(needs.values()), sum(offers.values()))
        if amount:
            for k, value in fiscal._shares(keys, offers, amount):
                state.cities[k].gold -= value
                accounts[k]['settlement']['paid'] += value
            for k, value in fiscal._shares(keys, needs, amount):
                accounts[k]['settlement']['covered'] += value


def retreat(game, state, target, attacker):
    """Yield one legal neighbouring refuge per defender. The caller moves each immediately."""
    homes = [state.cities[k] for k in dict.fromkeys(game._neighbors(target.id, state))
             if k in state.cities and k not in (target.id, attacker.id)
             and state.cities[k].owner == target.owner]
    limit = game.catalog.rules.city_officer_capacity
    split = enabled(state, 2) and len(homes) > 1
    if split:
        arriving = {c.id: 0 for c in homes}
        for march in state.extension['travel']['marches']:
            if march['kind'] == 'transfer' and march['target'] in arriving:
                arriving[march['target']] += len(march['officers'])
        due = {c.id: payroll.monthly_due(state, c) for c in homes}
        def priority(c):
            count = game._city_occupancy(state, c) + arriving[c.id]
            cost = due[c.id]
            # Keep the incoming seats free if another legal refuge exists.
            return (count >= limit, count >= limit // 2, c.grain < cost['grain'] + grain,
                    c.gold < cost['gold'] + gold, count, c.id)
    for key in list(target.roster.officer_ids):
        available = [c for c in homes if game._city_occupancy(state, c) < limit]
        if not available:
            yield key, None
            continue
        if not split:
            yield key, available[0]
            continue
        gold, grain = payroll.wage_pair(state.officers[key])
        if key == state.extension['leaders'].get(target.owner):
            gold = grain = 0
        city = min(available, key=priority)
        due[city.id]['gold'] += gold
        due[city.id]['grain'] += grain
        yield key, city


def guard(state, city, present, target, danger, transfer):
    """A minor realm keeps a fighting detachment even on its only front."""
    if not present:
        return 0
    forces = [state.officers[i].troops for i in present]
    if len(forces) == 1:
        # A lone commander may still take an undefended settlement with no other threat.
        rival = state.cities.get(target)
        if not transfer and not danger and rival and rival.owner == 'neutral':
            return 0
        return forces[0]
    return (sum(forces) + 1) // 2
