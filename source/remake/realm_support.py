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
    # A retreating household carries at most three months of its own pay.
    # No transfers on surrender, without a neighbouring refuge or after capture.
    portable = 0
    if (homes and target.owner not in ('neutral', state.player)
            and state.extension.get('civic_affairs', {}).get('relief')
            and len(target.roster.officer_ids) + max(len(c.roster.officer_ids) for c in homes) >= 30
            and sum(c.owner == target.owner for c in state.cities.values()) <= 3):
        from . import fiscal, route_network
        restricted = route_network.denied(game, state, target.owner)
        safe = {k for r in game._known_routes(state) if r['id'] not in restricted
                for k in ([r['to']] if r['from'] == target.id else
                          [r['from']] if r['to'] == target.id and not r.get('one_way') else [])}
        portable = min(target.gold // 2, max(0, target.gold - fiscal.commitments(state, target)[0]))
    limit = game.catalog.rules.city_officer_capacity
    split = enabled(state, 2) and len(homes) > 1
    room = None
    if split:
        arriving = {c.id: 0 for c in homes}
        for march in state.extension['travel']['marches']:
            if march['kind'] == 'transfer' and march['target'] in arriving:
                arriving[march['target']] += len(march['officers'])
        due = {c.id: payroll.monthly_due(state, c) for c in homes}
        if 'civic_affairs' in state.extension:
            from . import civic_affairs
            room = civic_affairs.refuge_costs(state, homes, due)
        def priority(c):
            count = game._city_occupancy(state, c) + arriving[c.id]
            cost = due[c.id]
            if room:
                exposed, money, stores = room[c.id]
                gap = max(0, 3*(cost['gold']+gold)-money) + max(0, 3*(cost['grain']+grain)-stores)
                if state.extension['civic_affairs']['version'] == 4 and c.owner != state.player:
                    return (count >= limit, exposed, count >= limit // 2, gap, count, c.id)
                return (count >= limit, exposed, gap, count, c.id)
            # Keep the incoming seats free if another legal refuge exists.
            return (count >= limit, count >= limit // 2, c.grain < cost['grain'] + grain,
                    c.gold < cost['gold'] + gold, count, c.id)
    for key in list(target.roster.officer_ids):
        available = [c for c in homes if game._city_occupancy(state, c) < limit]
        if not available:
            yield key, None
            continue
        if not split and not portable:
            yield key, available[0]
            continue
        gold, grain = payroll.wage_pair(state.officers[key])
        if key == state.extension['leaders'].get(target.owner):
            gold = grain = 0
        city = min(available, key=priority) if split else available[0]
        if portable and city.id in safe:
            amount = min(portable, gold * 3, 100_000_000 - city.gold)
            city.gold += amount
            target.gold -= amount
            portable -= amount
            if room:
                exposed, cash, stores = room[city.id]
                room[city.id] = exposed, cash + amount, stores
        if not split:
            yield key, city
            continue
        if room:
            state.extension['civic_affairs']['counts']['refugees'] += 1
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


def last_city(state, target):
    """Snapshot before surrender removes anyone. Allegiance is decided after capture."""
    if target.owner == 'neutral' or any(
        c.id != target.id and c.owner == target.owner for c in state.cities.values()
    ):
        return None
    return {
        i: state.officers[i].loyalty
        for i in target.roster.officer_ids
        if state.officers[i].alive and state.officers[i].faction_id == target.owner
    }


def _refuges(game, state, target, winner):
    """One directed search per fallen realm. Cross at most one neutral town."""
    graph = game._directional_neighbors(game._known_routes(state), {})
    seen = {target.id}
    front = [target.id]
    result = []
    for distance in (1, 2):
        more = []
        for source in front:
            for key in graph.get(source, ()):
                if key not in state.cities or key in seen:
                    continue
                seen.add(key)
                city = state.cities[key]
                if city.owner == 'neutral':
                    more.append(key)
                elif city.owner != winner:
                    result.append((distance, city))
        front = more
    return result


def settle_last_city(game, state, target, former, members):
    """Victory only, after the occupation roster has replaced the defenders."""
    from . import civil_staff, clerk_pool, diplomacy, officer_relations
    from .officers import captured_loyalty, deserialize_officer_ref, ref_sort_key

    winner = target.owner
    clerk_pool.transfer(game, state, former, winner)
    alone = all(city.owner in (winner, 'neutral') for city in state.cities.values())
    prisons = diplomacy._section(state, 'prisoners')
    if alone:
        for key, entry in list(prisons.items()):
            if entry['origin'] == former:
                ident = deserialize_officer_ref(key, game.catalog.rules)
                if state.officers[ident].alive:
                    members.setdefault(ident, entry['loyalty'])
                del prisons[key]
    if not members:
        return
    capacity = game.catalog.rules.city_officer_capacity
    homes = sorted(
        (c for c in state.cities.values() if c.owner == winner),
        key=lambda c: (c.id != target.id, len(c.roster.officer_ids), c.id),
    )
    nearby = [] if alone else _refuges(game, state, target, winner)
    free = state.extension['free_locations']
    # Only adjoining safe destinations can disperse a newly occupied court.
    # Preserve the single surviving realm's guarantee even if they fill up.
    dispersal = 'civic_affairs' in state.extension
    if dispersal:
        from . import civic_affairs
        adjacent = set(game._neighbors(target.id, state))
        local = [c for c in homes if c.id == target.id or c.id in adjacent]
        options = local + [c for _,c in nearby]
        due = {c.id: payroll.monthly_due(state,c) for c in options}
        room = civic_affairs.refuge_costs(state,options,due)
        def price(c):
            danger, gold, grain = room[c.id]
            bill = due[c.id]
            gap = max(0,3*(bill['gold']+pay)-gold) + max(0,3*(bill['grain']+ration)-grain)
            return (danger,gap,len(c.roster.officer_ids),c.id)
    joined = fled = released = 0
    for ident in sorted(members, key=ref_sort_key):
        officer = state.officers[ident]
        loyalty = members[ident]
        draw = civil_staff._seed(f'last-city:{state.seed}:{state.turn}:{former}:{winner}:{target.id}:{ident}')
        home = None
        if dispersal:
            pay,ration = payroll.wage_pair(officer)
        if alone or draw % 100 < 95 - 80 * loyalty // 100:
            if dispersal:
                home = min((c for c in local if len(c.roster.officer_ids)<capacity), key=price, default=None)
            if not dispersal or (alone and home is None):
                home = next((c for c in homes if len(c.roster.officer_ids) < capacity), None)
        elif draw // 100 % 100 < 55:
            options = [
                (distance, len(c.roster.officer_ids), c.id, c)
                for distance, c in nearby
                if len(c.roster.officer_ids) < capacity
            ]
            if options:
                home = (min((v[-1] for v in options),key=price) if dispersal else min(options)[-1])
        # Units have disbanded into the captured city's reserves exactly once.
        target.reserves += officer.troops
        officer.troops = 0
        if home is None:
            officer.faction_id = None
            officer.loyalty = 0
            diplomacy.displace(state, str(ident), target.id, former)
            released += 1
            continue
        free.pop(str(ident), None)
        officer.faction_id = home.owner
        officer.loyalty = captured_loyalty(loyalty)
        home.roster.officer_ids.append(ident)
        if dispersal and home.id in due:
            due[home.id]['gold'] += pay
            due[home.id]['grain'] += ration
            state.extension['civic_affairs']['counts']['refugees'] += 1
        state.extension['officer_actions'][str(ident)] = state.turn
        officer_relations.apply(game, state, ident)
        if home.owner == winner:
            joined += 1
        else:
            fled += 1
    game._note(
        state,
        f'{game.faction_name(state, former)}末城失守，歸降 {joined} 人，在野 {released} 人，投奔鄰境 {fled} 人。',
    )
