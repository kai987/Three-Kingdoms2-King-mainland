"""Relieve an overcrowded AI garrison using paid, ordinary transfer marches."""
from collections import defaultdict

from . import battle_command, city_economy, command_books, fiscal, logistics, operations, payroll, winter_supply
from .errors import GameError
from .officers import ref_sort_key


def relieve(game, state):
    x = state.extension
    from . import realm_support
    if ('households' not in x and not winter_supply.enabled(state, 2)) or 'logistics' not in x or (
            operations.stage(state) < 23 and not realm_support.enabled(state, 2)):
        return
    limit = game.catalog.rules.city_officer_capacity
    short = x.get('payroll', {}).get('shortfalls', {})
    reform = winter_supply.enabled(state, 2)
    danger = winter_supply.threatened(state) if reform else set()
    relief = set()
    crowded = []
    for c in state.cities.values():
        if c.owner in ('neutral', state.player) or c.id in danger:
            continue
        seats = len(c.roster.officer_ids) * 100
        if seats >= 85 * limit or (seats >= 60 * limit and any(str(k) in short for k in c.roster.officer_ids)):
            crowded.append(c)
        elif reform and winter_supply.pressure(state, c, short):
            relief.add(c.id)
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
        if _dispatch(game, state, source, inbound, held, limit, away,
                     relief=source.id in relief, danger=danger):
            done.add(source.owner)


def _dispatch(game, state, source, inbound, held, limit, away, *, relief=False, danger=()):
    owner = source.owner
    eligible = logistics._eligible(game, state, source, absent=away, automatic=True, capacity_checks=True)
    ranked = sorted(eligible, key=lambda k: (state.officers[k].troops, ref_sort_key(k)))
    governor = battle_command.governor(state, source.id)
    spare = [k for k in ranked[:-10] if k not in held and k != governor][:10]
    from . import local_finance
    crisis = local_finance.crowded_arrears(state, source)
    relief = relief or crisis
    if relief:
        # Leave at least six eligible officers and every armed detachment.
        spare = [k for k in ranked[:-6] if k not in held and k != governor
                 and not state.officers[k].troops][:4]
        if state.extension.get('civic_affairs', {}).get('version') == 4:
            crisis = crisis or len(source.roster.officer_ids) >= 20
            # Move unarmed staff before arrears. Always retain the last six,
            # governor, council officers and all troops at their current post.
            spare = [k for k in ranked[:-6] if k not in held and k != governor
                     and not state.officers[k].troops][:(10 if crisis else 6)]
    if not spare:
        return False
    policy = logistics._pool(state)['cities'][source.id]['policy']
    reserve = policy['reserve_grain']
    guarded = relief and winter_supply.enabled(state, 4)
    if guarded:
        meal = state.extension['food']['cities'][source.id]['meal']
        reserve = max(reserve, fiscal.floors(state, source)[1] + 3 * meal.get('need', 0))
    choices = []
    neighbors = game._neighbors(source.id, state)
    if crisis:
        near = [k for k in neighbors if k in state.cities and state.cities[k].owner == owner and k not in danger]
        neighbors = list(dict.fromkeys(near + [k for via in near for k in game._neighbors(via, state)]))
    for key in neighbors:
        city = state.cities.get(key)
        if not city or city.owner != owner or key == source.id or key in danger:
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
        if relief and (city.gold < gold or count + 4 >= len(source.roster.officer_ids)):
            continue
        income = city_economy.monthly_income(game, key, state)
        left = income['gold'] - due['gold'] + max(0, city.gold - gold - 200) // 6
        food = (city.grain - grain - 500) // 3
        if guarded:
            cash, rations = winter_supply.posting_room(state, city, gold, grain)
            left, food = min(left, cash), min(food, rations)
        chosen = []
        room = limit // 2 - count
        if crisis:
            room = min(room, (len(source.roster.officer_ids) - count) // 2)
        for k in spare[:room]:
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
