"""Relieve an overcrowded AI garrison using paid, ordinary transfer marches."""
from collections import defaultdict

from . import battle_command, city_economy, command_books, fiscal, logistics, operations, payroll
from .errors import GameError
from .officers import ref_sort_key


def relieve(game, state):
    x = state.extension
    from . import realm_support
    if 'households' not in x or 'logistics' not in x or (
            operations.stage(state) < 23 and not realm_support.enabled(state, 2)):
        return
    limit = game.catalog.rules.city_officer_capacity
    short = x.get('payroll', {}).get('shortfalls', {})
    crowded = []
    for c in state.cities.values():
        if c.owner in ('neutral', state.player):
            continue
        seats = len(c.roster.officer_ids) * 100
        if seats >= 85 * limit or (seats >= 60 * limit and any(str(k) in short for k in c.roster.officer_ids)):
            crowded.append(c)
    if not crowded:
        return
    # Officers remain on their home roster until the paid transfer arrives.
    inbound = defaultdict(list)
    outbound = set()
    for m in x['travel']['marches']:
        if m['kind'] == 'transfer':
            inbound[m['target']].extend(m['officers'])
            outbound.add(m['source'])
    council = x.get('strategy_council', {})
    held = {row['captain'] for row in council.get('fleets', {}).values()}
    held.update(row['leader'] for row in council.get('districts', {}).values())
    done = set()
    away = game._march_ids(state)
    for source in sorted(crowded, key=lambda c: (-len(c.roster.officer_ids), c.id)):
        if (source.id in outbound or source.owner in done
                or not command_books.can_spend(state, source.owner, 2)):
            continue
        # At most one success per realm. A friendly destination cannot be
        # a source in another realm, so this snapshot stays valid.
        if _dispatch(game, state, source, inbound, held, limit, away):
            done.add(source.owner)


def _dispatch(game, state, source, inbound, held, limit, away):
    owner = source.owner
    eligible = logistics._eligible(game, state, source, absent=away, automatic=True, capacity_checks=True)
    ranked = sorted(eligible, key=lambda k: (state.officers[k].troops, ref_sort_key(k)))
    governor = battle_command.governor(state, source.id)
    spare = [k for k in ranked[:-10] if k not in held and k != governor][:10]
    if not spare:
        return False
    policy = logistics._pool(state)['cities'][source.id]['policy']
    reserve = policy['reserve_grain']
    choices = []
    for key in game._neighbors(source.id, state):
        city = state.cities.get(key)
        if not city or city.owner != owner or key == source.id:
            continue
        count = len(city.roster.officer_ids) + len(inbound[key])
        if count >= limit // 2:
            continue
        due = payroll.monthly_due(state, city)
        for k in inbound[key]:
            pay, ration = payroll.wage_pair(state.officers[k])
            due['gold'] += pay
            due['grain'] += ration
        gold, grain = fiscal.floors(state, city, due=due)
        income = city_economy.monthly_income(game, key, state)
        left = income['gold'] - due['gold'] + max(0, city.gold - gold - 200) // 6
        food = (city.grain - grain - 500) // 3
        chosen = []
        for k in spare[:limit // 2 - count]:
            pay, ration = payroll.wage_pair(state.officers[k])
            if pay <= left and ration <= food:
                chosen.append(k)
                left -= pay
                food -= ration
        if chosen:
            choices.append((-len(chosen), count, key, chosen))
    for _, _, key, chosen in sorted(choices):
        target = state.cities[key]
        selected = logistics._safe_quote(game, state, source, target, policy)
        if selected is None:
            continue
        while chosen:
            before = command_books.remaining(state, owner)
            try:
                game._queue_march(state, source, target, chosen, 'transfer', selected[0], reserve_floor=reserve)
            except GameError:
                if before != command_books.remaining(state, owner):
                    raise
                chosen = chosen[:len(chosen) // 2]
            else:
                return True
    return False
