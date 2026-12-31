"""Shared, live prices and territorial settlement for diplomacy and political marriages."""

from . import grain_rotation
from collections import defaultdict

from . import diplomacy, grain_units, treasures
from .errors import GameError
from .officers import transfer_officers

GOLD = 20
GRAIN = 100
TREASURE = 5
RESOURCES = ('gold', 'grain', 'treasure')


def strengths(state):
    groups = defaultdict(list)
    for city in state.cities.values():
        groups[city.owner].append(city)
    return {key: diplomacy.faction_power(state, cities) for key, cities in groups.items()}


def political_terms(state, hostile):
    """One power/war snapshot per quote. Each live enemy counts once, in either direction."""
    powers = strengths(state)
    fronts = defaultdict(set)
    for a, b in hostile:
        if a != b and 'neutral' not in (a, b) and a in powers and b in powers:
            fronts[a].add(b)
            fronts[b].add(a)
    player = state.player

    def pressure(owner, partner):
        enemies = sorted(fronts[owner] - {partner})
        total = sum(powers[k] for k in enemies)
        return dict(power=powers[owner], enemies=enemies, enemy_power=total,
                    pressure=30 * total // (powers[owner] + total))

    # Only a direct opponent changes the player's list of third-party fronts.
    shared = pressure(player, None) if player in powers else None
    result = {}
    for owner in powers:
        if not shared or owner in (player, 'neutral'):
            continue
        mine = pressure(player, owner) if owner in fronts[player] else shared
        theirs = pressure(owner, player)
        rank = min(100, diplomacy.effective_relation(state, player, owner))
        trust = rank - 50 + (5 if diplomacy.allied(state, player, owner) else 0)
        # Necessity matters most between hostile courts. At maximum trust the
        # couple can marry without paying a penalty for unequal military power.
        difference = theirs['power'] - mine['power']
        weight = 100 - rank
        magnitude = 60 * abs(difference) * weight // (50 * (mine['power'] + theirs['power']))
        gap = magnitude if difference > 0 else -min(45, magnitude)
        relief = theirs['pressure'] - mine['pressure']
        war = abs(relief) * weight // 50 * (1 if relief >= 0 else -1)
        result[owner] = dict(diplomacy=trust, gap=gap, war=war, own_front=mine, other_front=theirs)
    return result


def land_value(state, city):
    population = state.extension.get('city_development', {}).get('cities', {}).get(city.id, {}).get('population', 0)
    return (60 + population // 1500 + city.reserves // 200 + city.gold // GOLD
            + city.grain // (GRAIN * grain_units.scale()) + TREASURE * treasures.count(state, city.id))


def chance(paid, score):
    """The quoted guarantee is one point above resistance. Below half there is no bid."""
    if score > 0:
        return 100
    return max(0, 200 * paid // (paid - score + 1) - 100)


def accept(state, paid, score, risk):
    rate = chance(paid, score)
    if not rate or (rate < 100 and risk is not True):
        raise GameError(f'交涉評分 {score}，保證成交還差 {1-score} 分。')
    return rate == 100 or state.rng.next() % 100 < rate


def check_land(keys, cities):
    if (type(keys) is not list or len(keys) >= len(cities) or
            any(type(k) is not str or k not in cities for k in keys) or len(set(keys)) != len(keys)):
        raise GameError('只能選本方城池，且需保留至少一座原有城池。')


def remaining(cities, keys, preferred):
    return sorted((k for k in cities if k not in keys), key=lambda k: (k != preferred, k))


def wedding_grain(fee):
    return fee * GRAIN * grain_units.scale() // GOLD


def wedding_cost(stock, fee):
    if stock['gold'] >= fee:
        return 'gold', fee
    return 'grain', wedding_grain(fee)


def wedding_debit(state, city, charge):
    kind, amount = charge
    if amount:
        # The fee is consumed locally, never included in the partner's shipment.
        debit(state, [(city.id, kind, amount)])


def payment(cities, home, offer, fee):
    """Reserve the fee locally. Only an explicit pooled offer can reach other retained towns."""
    currency, amount = wedding_cost(cities[home], fee)
    if cities[home][currency] < amount:
        raise GameError('本城無法支付聯姻費。')
    origins = (remaining(cities, offer['cities'], home) if offer.get('pool') else [home])
    debits = []
    for kind in RESOURCES:
        left = offer.get(kind, 0)
        for key in origins:
            if not left:
                break
            available = cities[key][kind] - (amount if key == home and kind == currency else 0)
            n = min(left, available)
            if n:
                debits.append((key, kind, n))
                left -= n
        if left:
            raise GameError('可交付庫存不足，請重新確認金糧與寶物。')
    return debits


def debit(state, debits):
    items = []
    for key, kind, amount in debits:
        if kind == 'treasure':
            treasures.debit(state, key, amount)
        elif kind == 'gold':
            state.cities[key].gold -= amount
        else:
            items.extend(grain_rotation.take(state, state.cities[key], amount))
            state.cities[key].grain -= amount
    return items


def check_overflow(offer, excess):
    agreed = offer.get('overflow', 0)
    if type(agreed) is not int or agreed != max(0, excess):
        raise GameError('保留城池不足以安置全員，請重新確認轉為在野的人數。')


def cede(game, state, keys, kept, recipient, offer, protected=()):
    """Evacuate into retained cities, including the ruler. Stocks and reserves stay on site."""
    if not keys:
        return
    home = state.cities[kept[0]]
    # A one-town realm must fit the roster limit. Only an explicitly
    # acknowledged overflow can leave service. Never release a ruler,
    # signatory, newly received officer, or someone still on a mission.
    excess = offer.get('overflow', 0)
    if excess:
        fixed = set(protected) | game._march_ids(state) | {state.extension['leaders'][home.owner]}
        candidates = [(state.officers[i].loyalty, str(i), i, city)
                      for k in (*keys, *kept) for city in (state.cities[k],)
                      for i in city.roster.officer_ids if i not in fixed]
        if len(candidates) < excess:
            raise GameError('請先召回在外武將，保留城無法安置所有執勤人員。')
        for _, _, key, city in sorted(candidates)[:excess]:
            officer = state.officers[key]
            city.roster.officer_ids.remove(key)
            home.reserves += officer.troops
            officer.troops = 0
            officer.faction_id = None
            officer.loyalty = 0
            diplomacy.displace(state, str(key), home.id, home.owner)
        game._note(state, f'撤防名額不足，{excess} 名武將在{game.catalog.map_cities[home.id]["name"]}轉為在野，所部歸入預備兵。')
    destinations = iter(state.cities[k] for k in kept)
    dest = next(destinations)
    capacity = game.catalog.rules.city_officer_capacity
    for key in keys:
        city = state.cities[key]
        ids = city.roster.officer_ids
        while ids:
            room = capacity - len(dest.roster.officer_ids)
            if not room:
                dest = next(destinations, None)
                if dest is None:
                    raise GameError('保留城池名額不足以安置撤防武將。')
                continue
            transfer_officers(city.roster, dest.roster, ids[:room])
            ids = city.roster.officer_ids
        city.owner = recipient
    # Unreleased prisoners are evacuated with their captors, never transferred by accident.
    for prisoner in diplomacy._section(state, 'prisoners').values():
        if prisoner['city'] in keys:
            prisoner['city'] = kept[0]
    game._note(state, '移交城池 · ' + '、'.join(game.catalog.map_cities[k]['name'] for k in keys))
