"""Faction diplomacy, captives and treaties in the ten-day campaign."""

from . import grain_rotation
from . import public_granary
from . import command_books, grain_relief, logistics, officer_relations, succession, treasures
from . import grain_units
from . import defensive_coalitions, dynamic_diplomacy as dynamic
from .errors import GameError
from .officers import deserialize_officer_ref, parse_officer_ref, ref_sort_key, recruitment_loyalty

KEY = 'diplomacy'
CURRENT = 2
MAX_TURNS = 72
REQUEST_TURNS = 6
NORMAL = 50
FRIENDLY = 65
GRAIN_AID_GUARANTEED = 3
GRAIN_AID_RELATION_CHANGE = 5
STAGES = ((85, 'intimate'), (FRIENDLY, 'friendly'), (NORMAL, 'normal'),
          (35, 'discord'), (20, 'hostile'), (0, 'hateful'))
CURRENT_STAGES = ((100, 'intimate'), (70, 'friendly'), (NORMAL, 'normal'),
                  (30, 'discord'), (1, 'hostile'), (0, 'hateful'))
LIMITS = {'gold': (5000, 100), 'grain': (20000, 400), 'treasure': (9, 1)}
PARAMETERS = {
    'bargain': {'risk', 'partner_city', 'give', 'take', 'pact', 'attack_city', 'spouses', 'secondary'},
    'goodwill': {'resource', 'amount'},
    'alliance': {'duration'},
    'return_captives': {'prisoner'},
    'request_attack': {'attack_city'},
    'request_grain': {'aid_city'},
    'surrender': set(),
    **{action: set() for action in dynamic.ACTIONS},
}


def _pool(state):
    return state.extension.setdefault(KEY, dict(relations={}, treaties={}, prisoners={}, requests={}))


def _section(state, name):
    return state.extension.get(KEY, {}).get(name, {})


def _pair(first, second):
    return f'{first}|{second}' if first <= second else f'{second}|{first}'


def modern(state):
    data = state.extension.get(KEY) if state is not None else None
    return isinstance(data, dict) and type(data.get('version')) is int and data['version'] == CURRENT


def maximum(state):
    return 200 if modern(state) else 100


def friendly(state):
    return 70 if modern(state) else FRIENDLY


def historic_floor(state):
    return NORMAL if modern(state) else FRIENDLY


def initialize(catalog, state, *, legacy=False):
    """Seed reviewed opening alliances using the ordinary, expiring treaty rules."""
    current = not legacy and catalog.data['id'].startswith('mainland') and 'main_scenario' in catalog.data
    if current:
        _pool(state)['version'] = CURRENT
    for row in catalog.data.get('initial_alliances', ()):
        first, second = row['factions']
        duration = row['duration']
        if (first == second or not {first, second} <= catalog.factions.keys()
                or type(duration) is not int or not 1 <= duration <= MAX_TURNS):
            raise ValueError('Invalid opening alliance')
        key = _pair(first, second)
        pool = _pool(state)
        if key in pool['treaties']:
            raise ValueError('Duplicate opening alliance')
        pool['relations'][key] = historic_floor(state)
        pool['treaties'][key] = state.turn + duration
    if current:
        from . import diplomacy_openings
        diplomacy_openings.apply(catalog, state, _pool(state), _pair)


def relation(state, first, second):
    return _section(state, 'relations').get(_pair(first, second), NORMAL)


def effective_relation(state, first, second):
    from .historical_campaigns import historical_allied

    score = relation(state, first, second)
    return max(historic_floor(state), score) if historical_allied(state, first, second) else score


def stage(score, state=None):
    return next(name for lower, name in (CURRENT_STAGES if modern(state) else STAGES) if score >= lower)


def expiry(state, first, second):
    treaties = _section(state, 'treaties')
    if not treaties or not isinstance(first, str) or not isinstance(second, str):
        return None
    end = treaties.get(_pair(first, second), 0)
    if end and end > state.turn and not any(f in state.extension['ended_factions'] for f in (first, second)):
        return end
    return None


def allied(state, first, second):
    return expiry(state, first, second) is not None or defensive_coalitions.partners(state, first, second)


def alliances(state):
    from itertools import combinations
    pairs = {key for key in _section(state, 'treaties') if expiry(state, *key.split('|'))}
    for row in defensive_coalitions.campaigns(state).values():
        pairs.update(_pair(a, b) for a, b in combinations(row['members'], 2))
    return [key.split('|') for key in sorted(pairs)]


def _change_relation(state, first, second, delta):
    key = _pair(first, second)
    score = max(0, min(maximum(state), relation(state, first, second) + delta))
    _pool(state)['relations'][key] = score
    return score


def reconcile_treaty(state, first, second, *, duration):
    key = _pair(first, second)
    pool = _pool(state)
    pool['relations'][key] = max(historic_floor(state), relation(state, first, second))
    pool['treaties'][key] = max(state.turn + duration, pool['treaties'].get(key, 0))


def _rupture_now(state, pair):
    from . import historical_campaigns
    return (pair == _pair(*historical_campaigns.SUN_LIU)
            and state.extension.get(historical_campaigns.RECEIPTS, {}).get(historical_campaigns.ALLIANCE_ENDED) == state.turn)


def active_conflicts(state):
    active = {(march['owner'], march['target']) for march in state.extension['travel']['marches']
              if march['kind'] == 'attack' and march['status'] == 'outbound'}
    hostile_pairs = {(attacker, state.cities[key].owner) for attacker, key in active}
    for attacker, campaign in defensive_coalitions.campaigns(state).items():
        hostile_pairs.update((attacker, target) for target in campaign['targets'])
    return active, hostile_pairs


def battle_relations(game, state, battle):
    attackers = set(battle.get('extended', {}).get('coalition', {}).get('provisions', (battle['attacker'],)))
    defenders = {battle['defender']}
    current = modern(state)
    if current:
        from . import battle_reinforcements
        for row in battle_reinforcements.joined(battle).values():
            (attackers if row['side'] == 'attackers' else defenders).add(row['owner'])
    factions = game.catalog.factions.keys() - {'neutral'}
    for first in sorted(attackers & factions):
        for second in sorted(defenders & factions):
            if first == second or defensive_coalitions.partners(state, first, second):
                continue
            if current:
                dynamic.forget(state, _pair(first, second))
                _section(state, 'treaties').pop(_pair(first, second), None)
            _change_relation(state, first, second, -maximum(state) if current else -12)


def capture(state, officer, *, city, captor, origin):
    if origin == 'neutral' or captor == 'neutral' or captor == origin:
        return False
    _pool(state)['prisoners'][str(officer.runtime_id)] = dict(
        city=city, captor=captor, origin=origin, loyalty=officer.loyalty)
    return True


def displace(state, key, city, origin):
    """Remember the last actual employer, including before family mode is enabled."""
    state.extension['free_locations'][key] = city
    if origin and origin != 'neutral':
        _pool(state).setdefault('displaced', {})[key] = origin


def synchronize(game, state):
    data = state.extension.get(KEY)
    if data is None:
        return
    # Normal recruitment or death also ends the preceding displacement.
    if 'displaced' in data:
        displaced = data['displaced']
        for key in list(displaced):
            if key not in state.extension['free_locations']:
                del displaced[key]
        if not displaced:
            del data['displaced']
    ended = state.extension['ended_factions']
    defensive_coalitions.prune(state)
    dynamic.prune(state)
    for key in list(data['treaties']):
        pair = key.split('|')
        if not expiry(state, *pair) or _rupture_now(state, key):
            del data['treaties'][key]
    for key, row in list(data['prisoners'].items()):
        ident = deserialize_officer_ref(key, game.catalog.rules)
        officer = state.officers[ident]
        if not officer.alive or row['origin'] in ended or row['captor'] in ended or state.cities[row['city']].owner != row['captor']:
            if officer.alive:
                displace(state, key, row['city'], row['origin'])
            del data['prisoners'][key]
    for ally in list(data['requests']):
        if not requested_target(state, ally):
            del data['requests'][ally]
    if modern(state):
        from . import diplomacy_envoys
        diplomacy_envoys.settle(game, state)


def requested_target(state, ally):
    from .historical_campaigns import allied as has_alliance, attack_blocked
    row = _section(state, 'requests').get(ally)
    if row is None or row['until'] <= state.turn or not has_alliance(state, row['requester'], ally):
        return None
    city = state.cities[row['city']]
    if (city.owner != row['enemy'] or attack_blocked(state, ally, city.owner)
            or attack_blocked(state, row['requester'], city.owner)):
        return None
    if any(march['id'] > row['after_march'] and march['owner'] == ally
           and march['kind'] == 'attack' and march['target'] == city.id
           for march in state.extension['travel']['marches']):
        return None
    return city.id


def _holdings(state, owner):
    return sorted((city for city in state.cities.values() if city.owner == owner), key=lambda city: city.id)


def _envoys(state, city, travelling):
    return [state.officers[i] for i in sorted(city.roster.officer_ids, key=ref_sort_key)
            if i not in travelling and state.officers[i].alive and state.officers[i].health > 0
            and state.extension['officer_actions'].get(str(i)) != state.turn]


def _prisoners(game, state, owner, target):
    return [(deserialize_officer_ref(key, game.catalog.rules), row)
            for key, row in _section(state, 'prisoners').items()
            if row['origin'] == owner and row['captor'] == target]


def _return_city(game, state, cities):
    return next((city for city in cities if game._city_occupancy(state, city) < game.catalog.rules.city_officer_capacity), None)


def faction_power(state, cities):
    return sum(1000 + city.reserves + sum(state.officers[i].troops for i in city.roster.officer_ids)
               for city in cities)


def _can_surrender(state, score, cities, enemy, powers=None):
    if score < (1 if modern(state) else 20):
        return False
    ratio = 2 if score >= friendly(state) else 3
    if len(cities) < ratio * len(enemy):
        return False
    from . import fiscal
    if len(enemy)<=2 and fiscal.enabled(state,3):
        # A distant empire's total size alone cannot compel a functioning
        # frontier government. A siege or a direct assault remains possible.
        if state.turn<=36:
            return False
        strength = powers[enemy[0].owner] if powers is not None else faction_power(state,enemy)
        from . import realm_support
        if realm_support.enabled(state, 3) and strength >= 1250 * len(enemy) and any(
                c.grain >= 500 for c in enemy):
            return False
        # faction_power includes 1,000 per city even without a garrison.
        if strength >= 1500 * len(enemy) and any(c.grain >= 500 and c.gold >= 20 for c in enemy):
            return False
    if powers is not None:
        return powers[cities[0].owner] >= ratio * powers[enemy[0].owner]
    return faction_power(state, cities) >= ratio * faction_power(state, enemy)


def _options(game, state, owner, target, own, other, aid_cities=(), *, powers=None, attack_options=None):
    from . import historical_campaigns
    historical = historical_campaigns.historical_allied(state, owner, target)
    end = expiry(state, owner, target)
    pact = dict(historical=historical, turns=end-state.turn if end else None) if historical or end else None
    if defensive_coalitions.partners(state, owner, target):
        pact = dict(historical=historical, turns=None, defensive=True)
    score = max(historic_floor(state), relation(state, owner, target)) if historical else relation(state, owner, target)
    prisoners = _prisoners(game, state, owner, target)
    attacks = set()
    if pact and score >= friendly(state) and attack_options is not None:
        attacks.update(attack_options)
    elif pact and score >= friendly(state):
        for city in other:
            for key in game._neighbors(city.id, state):
                enemy = state.cities.get(key)
                if (enemy and enemy.owner not in {owner, target, 'neutral'}
                        and not historical_campaigns.attack_blocked(state, target, enemy.owner)
                        and not historical_campaigns.attack_blocked(state, owner, enemy.owner)):
                    attacks.add(key)
    aid_number = _section(state, 'grain_aid').get(f'{owner}|{target}', 0) + 1
    return dict(id=target, stage=stage(score, state), score=score, alliance=pact, attack_cities=sorted(attacks),
                grain_request_number=aid_number,
                grain_request_friendly=relation(state, owner, target) >= friendly(state),
                captives=[dict(id=i, name=game.person_name(state, i)) for i, _ in prisoners],
                actions=dict(goodwill=score<maximum(state), alliance=pact is None and score>=NORMAL
                             and not _rupture_now(state, _pair(owner, target)),
                             return_captives=bool(prisoners and _return_city(game, state, own)),
                             request_attack=bool(attacks and not requested_target(state, target)),
                             request_grain=bool(pact and any(city['amount'] for city in aid_cities)),
                             surrender=pact is None and _can_surrender(state, score, own, other, powers)))


def view(game, state):
    if state is None or state.player not in game.catalog.factions or state.phase != 'city':
        result = dict(max_turns=MAX_TURNS, can_command=False, cities=[], targets=[])
        if modern(state):
            result['version'] = CURRENT
        return result
    return command_options(game, state, state.player, exchange=True)


def command_options(game, state, owner, *, hostile=None, council=None, candidates=None, exchange=False):
    result = dict(max_turns=MAX_TURNS, can_command=False, cities=[], targets=[])
    own = _holdings(state, owner) if council is None else council.sorted_cities.get(owner)
    if not own:
        return result
    travelling = council.marching if council is not None else game._march_ids(state)
    for city in own:
        envoys = [dict(id=o.runtime_id, name=game.person_name(state, o.runtime_id),
                       intellect=o.profile.intellect, politics=o.profile.politics, virtue=o.profile.virtue)
                  for o in _envoys(state, city, travelling)]
        if envoys:
            stock = {key: treasures.count(state, city.id) if key == 'treasure' else getattr(city, key)
                     for key in LIMITS}
            limits = {key: min(gift_limits(key, state=state)[0], amount) for key, amount in stock.items()}
            row = dict(id=city.id, envoys=envoys, limits=limits)
            if exchange and owner == state.player:
                row['available'] = stock
            result['cities'].append(row)
    if council is None:
        by_owner = {}
        for city in state.cities.values():
            if city.owner not in {owner, 'neutral'}:
                by_owner.setdefault(city.owner, []).append(city)
        for cities in by_owner.values():
            cities.sort(key=lambda c: c.id)
    else:
        by_owner = council.sorted_cities
        if candidates is not None and owner != state.player:
            by_owner = {key: by_owner[key] for key in candidates if key in by_owner}
    aid = grain_relief.aid_cities(game, state, owner) if owner == state.player else {}
    result['grain_relief'] = aid
    result['targets'] = [_options(game, state, owner, target, own, cities, aid.values(),
                                  powers=council.powers if council is not None else None,
                                  attack_options=council.attacks.get((owner, target))
                                  if council is not None and council.attacks is not None else None)
                         for target, cities in sorted(by_owner.items()) if target != owner]
    if modern(state):
        if hostile is None:
            hostile = active_conflicts(state)[1]
        for row in result['targets']:
            dynamic.options(state, owner, row, hostile)
    result['can_command'] = bool(result['cities'] and result['targets'] and command_books.can_spend(state, owner, 'diplomacy')
                                 and owner not in state.extension['pending_succession'])
    roads = None
    if modern(state) and owner == state.player:
        from . import diplomacy_envoys
        result.update(version=CURRENT, envoys=diplomacy_envoys.view(game, state, owner))
        # Share forecasts across targets with equal relations. Avoid an officer × faction matrix.
        scores = sorted({row['score'] for row in result['targets']})
        for city in result['cities']:
            for envoy in city['envoys']:
                i, v, p = envoy['intellect'], envoy['virtue'], envoy['politics']
                envoy['chances'] = {str(s): dict(goodwill=gift_chance(state, s, i, v, p),
                                                alliance=alliance_chance(s, i, v, p)) for s in scores}
        strength = military_strengths(state) if any(row['score'] == 0 for row in result['targets']) else {}
        for target in result['targets']:
            score = target['score']
            factor = gift_factor(state, owner, target['id'], score, strengths=strength)
            target['gift_minimums'] = {key: gift_minimum(key, factor, score, state) for key in LIMITS}
            target['gift_factor'] = factor
        roads = diplomacy_envoys.quotes(game, state, [city['id'] for city in result['cities']], result['targets'])
    aid_stocks = {} if exchange else None
    if owner == state.player and result['cities']:
        from . import friendly_trade
        trades = friendly_trade.offers(game, state, owner, [row['id'] for row in result['cities']], by_owner, roads=roads, hostile=hostile,
                                       aid_stocks=aid_stocks)
        for target in result['targets']:
            if target['id'] in trades:
                target['trade'] = trades[target['id']]
                target['actions']['trade'] = True
    if exchange and result['cities'] and owner == state.player:
        _forecasts(game, state, owner, result, by_owner, aid_stocks)
    if exchange and result['cities']:
        from . import diplomatic_exchange
        if hostile is None:
            hostile = active_conflicts(state)[1]
        result['exchange'] = diplomatic_exchange.board(game, state, travelling, result['targets'], hostile)
    return result


def gift_limits(resource, *, state=None):
    limit, unit = LIMITS[resource]
    if resource == 'grain':
        return grain_units.amount(limit), grain_units.amount(100 if modern(state) else unit)
    return limit, unit


def check_gift(resource, amount, state):
    if type(resource) is not str or resource not in LIMITS or type(amount) is not int or not 1 <= amount <= gift_limits(resource, state=state)[0]:
        raise GameError('請選擇有效的禮品數量。')


def military_strengths(state):
    totals = {}
    for officer in state.officers.values():
        if officer.alive and officer.faction_id:
            totals[officer.faction_id] = totals.get(officer.faction_id, 0) + officer.troops
    return totals


def gift_factor(state, owner, target, score, *, strengths=None):
    if not modern(state) or score >= 30:
        return 1
    if score:
        return 2
    troops = military_strengths(state) if strengths is None else strengths
    own, rival = troops.get(owner, 0), troops.get(target, 0)
    if own >= rival:
        return 2
    return min(5, (rival + own - 1) // own + 1) if own else 5


def gift_minimum(resource, multiplier, score, state):
    return gift_limits(resource, state=state)[1] * multiplier if modern(state) and score < 30 else 1


def alliance_chance(score, intellect, virtue, politics):
    if score < NORMAL:
        return 0
    return min(100, 14 + (score - NORMAL) // 2 + (intellect + virtue + 2 * politics) // 5)


def gift_chance(state, score, intellect, virtue, politics):
    if not modern(state):
        return 100
    return min(100, 34 + score // 3 + (intellect + virtue + 2 * politics) // 8)


def gift_gain(resource, amount, intellect, virtue, *, state=None, multiplier=1, hostile=False, politics=0):
    current = modern(state)
    blocks = amount // (gift_limits(resource, state=state)[1] * multiplier)
    weight = blocks * (3 if resource == 'treasure' else 1)
    unit = 2 if current and not hostile else 1
    return min(50 if current else 25, unit * max(1, weight) + (intellect + virtue) // 60 + (politics // 40 if current else 0))


def can_recover(score, intellect, virtue, *, state=None):
    return score + (intellect + virtue) // 5 >= friendly(state)


def gift_space(game, state, city, kind):
    if kind == 'grain':
        return public_granary.room(game, state, city)
    return 100000000 - getattr(city, kind)


def _goodwill(state, city, envoy, target, other, score, payload, *, game=None):
    kind, amount = payload['resource'], payload['amount']
    check_gift(kind, amount, state)
    leader = state.extension['leaders'][target]
    destinations = sorted(other, key=lambda c: (leader not in c.roster.officer_ids, c.id))
    if kind == 'treasure':
        dest = next((c for c in destinations if treasures.count(state, c.id) + amount <= 100), None)
        if dest is None or treasures.count(state, city.id) < amount:
            raise GameError('寶物不足，或對方沒有足夠的庫存空間。')
        treasures.debit(state, city.id, amount)
        treasures.credit(state, dest.id, amount)
    else:
        dest = next((c for c in destinations if gift_space(game, state, c, kind) >= amount), None)
        if dest is None or getattr(city, kind) < amount:
            raise GameError('資源不足，或對方沒有足夠的庫存空間。')
        if kind == 'grain':
            grain_rotation.move(state, city, dest, amount)
        setattr(city, kind, getattr(city, kind)-amount)
        setattr(dest, kind, getattr(dest, kind)+amount)
    gain = gift_gain(kind, amount, envoy.profile.intellect, envoy.profile.virtue)
    return _change_relation(state, city.owner, target, gain + score - relation(state, city.owner, target))


def _return_prisoner(game, state, owner, target, envoy, own, score, payload):
    try:
        ident = parse_officer_ref(payload['prisoner'], game.catalog.rules)
    except (TypeError, ValueError):
        raise GameError('請選擇對方扣留的本方武將。') from None
    row = dict(_prisoners(game, state, owner, target)).get(ident)
    home = _return_city(game, state, own)
    if row is None or home is None:
        raise GameError('請選擇對方扣留的本方武將並保留接收空位。')
    officer = state.officers[ident]
    if not can_recover(score, envoy.profile.intellect, envoy.profile.virtue, state=state):
        return False, officer.person_id
    home.roster.officer_ids.append(ident)
    officer.faction_id = owner
    officer.loyalty = min(99, row['loyalty'])
    officer_relations.apply(game, state, ident)
    state.extension['officer_actions'][str(ident)] = state.turn
    del _pool(state)['prisoners'][str(ident)]
    return True, officer.person_id


def _accept_surrender(game, state, owner, target, other):
    leader = state.officers[state.extension['leaders'][owner]]
    from . import route_observation
    marches = state.extension['travel']['marches']
    received = [] if route_observation.observing() else None
    for march in list(marches):
        if march['owner'] != target:
            continue
        grain = march['supply']['remaining']
        candidates = sorted(other, key=lambda city: (city.id != march['source'], city.id))
        dest = next((city for city in candidates if public_granary.room(game, state, city) >= grain), None)
        if dest is None:
            raise GameError('對方城池沒有空間收回隨軍糧，無法完成受降。')
        grain_rotation.unload(state, grain_rotation.unit_id(march), dest, grain, remaining=grain, close=True)
        dest.grain += grain
        marches.remove(march)
        if received is not None:
            received.append((march,dest.id,grain))
    logistics.settle_surrender(game, state, target, other)
    for city in other:
        city.owner = owner
        for ident in city.roster.officer_ids:
            officer = state.officers[ident]
            officer.faction_id = owner
            officer.loyalty = recruitment_loyalty(leader.profile.virtue, officer.loyalty)
            officer_relations.apply(game, state, ident)
            state.extension['officer_actions'][str(ident)] = state.turn
    # A negotiated surrender already transferred the roster. Receive its
    # candidates and, on unification, the former court's living prisoners.
    if other:
        from . import realm_support
        realm_support.settle_last_city(game, state, other[0], target, {})
    if received is not None:
        for march,city,grain in received:
            route_observation.march(state,march,'faction_surrendered',city=city,stored=grain)
    game._prune_marches(state)
    game._reconcile_factions(state)


def _grain_aid_reason(state, owner, target, amount, stocks):
    if sum(surplus for surplus, _ in stocks) < amount:
        return 'insufficient_surplus'
    prior = _section(state, 'grain_aid').get(f'{owner}|{target}', 0)
    if prior >= GRAIN_AID_GUARANTEED and relation(state, owner, target) < friendly(state):
        return 'relations'
    return 'accepted'


def request_available_grain(game, state, owner):
    """Use the normal diplomacy order for allies able and willing to help."""
    from . import historical_campaigns

    allies = sorted({city.owner for city in state.cities.values()
                     if city.owner not in (owner, 'neutral')
                     and historical_campaigns.allied(state, owner, city.owner)},
                    key=lambda target: (-relation(state, owner, target), target))
    if not allies or not command_books.can_spend(state, owner, 'diplomacy'):
        return False
    requests = grain_relief.aid_cities(game, state, owner)
    live_requests = requests
    answered = {event['city_ids'][0] for event in state.extension['events']['items']
                if event['turn'] == state.turn and event['kind'] == 'diplomacy_result'
                and event['factions'][0] == owner and event['details']['action'] == 'request_grain'}
    own = _holdings(state, owner)
    received = False
    surplus = {}
    for key, request in requests.items():
        amount = request['amount']
        if not amount or key in answered:
            continue
        if not command_books.can_spend(state, owner, 'diplomacy'):
            break
        travelling = game._march_ids(state)
        envoy = min(((city.id, officer) for city in own for officer in _envoys(state, city, travelling)),
                    key=lambda pair: (-pair[1].profile.intellect - pair[1].profile.virtue,
                                      pair[0], ref_sort_key(pair[1].runtime_id)), default=None)
        if envoy is None:
            break
        for target in allies:
            if target not in surplus:
                surplus[target] = grain_relief.allied_stocks(game, state, target)
            if _grain_aid_reason(state, owner, target, amount, surplus[target]) != 'accepted':
                continue
            city, officer = envoy
            try:
                execute(game, state, dict(action='request_grain', city=city, envoy=officer.runtime_id,
                                         target=target, aid_city=key), owner,
                        aid_quote=(live_requests, surplus[target]))
            except GameError:
                live_requests = None
                surplus.clear()
                continue
            live_requests = None
            surplus.clear()
            received = True
            break
    return received


def _request_grain(game, state, owner, target, city, amount, stocks=None):
    if amount > public_granary.room(game, state, city):
        raise GameError('受援城市的官倉空間不足。')
    # Track each requesting faction and ally separately, including refusals.
    records = _pool(state).setdefault('grain_aid', {})
    key = f'{owner}|{target}'
    if stocks is None:
        stocks = grain_relief.allied_stocks(game, state, target)
    reason = _grain_aid_reason(state, owner, target, amount, stocks)
    number = records[key] = records.get(key, 0) + 1
    if reason == 'accepted':
        items = []
        remaining = amount
        for surplus, donor in stocks:
            transfer = min(surplus, remaining)
            items.extend(grain_rotation.take(state, donor, transfer))
            donor.grain -= transfer
            remaining -= transfer
            if not remaining:
                break
        grain_rotation.deposit(state, city, items)
        city.grain += amount
    success = reason == 'accepted'
    score = _request_result(state, owner, target, success)
    return success, score, dict(grain=amount, request_number=number, aid_reason=reason)


def _request_result(state, owner, target, success):
    change = GRAIN_AID_RELATION_CHANGE * (2 if modern(state) else 1)
    return _change_relation(state, owner, target, change if success else -change)


def _attack_requests(game, state, ally, targets, score):
    """One immutable tactical read for all eligible objectives of this ally."""
    if score >= 100 or not modern(state):
        return dict.fromkeys(targets, True)
    from .strategic_ai import StrategicAI

    strategy = StrategicAI(game, state)
    if not strategy.budget or not command_books.can_spend(state, ally, 'depart'):
        return dict.fromkeys(targets, False)
    approaches = strategy.attack_approaches(ally)
    accepted = {}
    for target in targets:
        city = state.cities[target]
        required = strategy.attack_requirement(city)
        accepted[target] = any(option and option['survivors'] >= required
                               for option in (strategy.attack_option(s, city) for s in approaches.get(target, ())))
    return accepted


def _attack_request_accepted(game, state, ally, target, score):
    return _attack_requests(game, state, ally, [target], score)[target]


def _forecasts(game, state, owner, result, holdings, aid_stocks):
    """Player view only. Discard on every command, including same-turn changes."""
    from . import diplomacy_envoys

    current = modern(state)
    scores = {r['score'] for r in result['targets'] if r['actions']['return_captives']}
    for city in result['cities']:
        if current:
            city['can_pay_truce'] = state.cities[city['id']].gold >= dynamic.COMPENSATION
        for envoy in city['envoys']:
            for score in scores:
                chances = envoy.setdefault('chances', {}).setdefault(str(score), {})
                chances['return_captives'] = 100 if can_recover(
                    score, envoy['intellect'], envoy['virtue'], state=state) else 0
    aid = {k: r['amount'] for k,r in result['grain_relief'].items() if r['amount']}
    space = {k: public_granary.room(game, state, state.cities[k]) for k in aid}
    for row in result['targets']:
        target, actions = row['id'], row['actions']
        other = holdings[target]
        rates = row['rates'] = {k: 100 for k in ('passage','commerce','renounce','truce','trade') if actions.get(k)}
        if actions.get('truce') and dynamic.truce_receiver(other) is None:
            rates['truce'] = 0
        if not current:
            rates.update(goodwill=100, alliance=100)
        if actions['goodwill']:
            if current:
                row['gift_room'] = {k: sum(diplomacy_envoys._space(state,c,k,game=game) for c in other)
                                    for k in LIMITS}
            else:
                row['gift_room'] = {k: max(100-treasures.count(state,c.id) if k=='treasure'
                                           else gift_space(game,state,c,k) for c in other) for k in LIMITS}
        if actions['surrender']:
            rates['surrender'] = 0 if succession.refuses_diplomatic_surrender(state, target) else 100
        if actions['request_grain']:
            stocks = aid_stocks.get(target)
            if stocks is None:
                stocks = grain_relief.allied_stocks(game, state, target)
            rates['request_grain'] = {k: 100 if space[k] >= n and
                _grain_aid_reason(state, owner, target, n, stocks) == 'accepted' else 0 for k,n in aid.items()}
        if actions['request_attack']:
            accepted = _attack_requests(game, state, target, row['attack_cities'], row['score'])
            rates['request_attack'] = {k: 100 if v else 0 for k,v in accepted.items()}


def execute(game, state, payload, owner, *, qualified_attack=False, aid_quote=None, intercede=False):
    action = payload.get('action')
    from . import friendly_trade
    if type(action) is not str:
        raise GameError('外交指令參數無效。')
    fields = friendly_trade.FIELDS if action == 'trade' else PARAMETERS.get(action)
    if action=='trade' and payload.get('resource')=='grain' and state.extension.get('grain_delivery')==2:
        fields = fields | {'shipping'}
    if fields is None or set(payload) != {'action','city','envoy','target'} | fields:
        raise GameError('外交指令參數無效。')
    city_id, target = payload['city'], payload['target']
    ai_turn = state.phase == 'ai' and owner != state.player
    player_turn = state.phase == 'city' and owner == state.player
    if (not (ai_turn or player_turn) or type(city_id) is not str or city_id not in state.cities
            or state.cities[city_id].owner != owner or owner not in game.catalog.factions
            or owner in state.extension['pending_succession']
            or type(target) is not str or target == owner or target not in game.catalog.factions):
        raise GameError('目前無法派遣外交使者。')
    city = state.cities[city_id]
    try:
        ident = parse_officer_ref(payload['envoy'], game.catalog.rules)
    except (TypeError, ValueError):
        raise GameError('請選擇可行動的本城使者。') from None
    own, other = _holdings(state, owner), _holdings(state, target)
    away = game._march_ids(state)
    available = {o.runtime_id:o for o in _envoys(state, city, away)}
    if ident not in available or not other:
        raise GameError('請選擇可行動的本城使者及仍有城池的勢力。')
    envoy = available[ident]
    if action == 'trade':
        command_books.require(state, owner, 'diplomacy')
        friendly_trade.settle(game, state, city, target, payload)
        command_books.spend(state, city, 'diplomacy')
        state.extension['officer_actions'][str(ident)] = state.turn
        return
    aid = {}
    if action == 'request_grain':
        from . import historical_campaigns
        if not historical_campaigns.allied(state, owner, target):
            raise GameError('只能向同盟勢力請求糧援。')
        key = payload['aid_city']
        if type(key) is not str:
            raise GameError('請選擇本方缺糧的城池。')
        # The AI may carry its immediately preceding read into this execution.
        # Once a wallet changes, only the original iteration order survives.
        aid = aid_quote[0] if aid_quote is not None else None
        if aid is None:
            aid = grain_relief.aid_cities(game, state, owner)
        if not aid.get(key, {}).get('amount'):
            raise GameError('該城未面臨缺糧，或本方有足夠的糧可及時調撥。')
    option = _options(game, state, owner, target, own, other, aid.values())
    if action == 'bargain' or (modern(state) and (action in dynamic.ACTIONS or action == 'surrender')):
        hostile = active_conflicts(state)[1]
        dynamic.options(state, owner, option, hostile)
    if action == 'bargain' and player_turn:
        option['actions']['bargain'] = True
    if not option['actions'].get(action):
        raise GameError('目前外交感情或戰局條件不符合。')
    command_books.require(state, owner, 'diplomacy')
    target_name = game.faction_name(state, target)
    score, success, duration, person, attack_city = option['score'], True, 0, None, None
    current = modern(state)
    if current and action == 'goodwill':
        from . import diplomacy_envoys
        diplomacy_envoys.dispatch(game, state, city, envoy, target, score, payload)
        command_books.spend(state, city, 'diplomacy')
        state.extension['officer_actions'][str(ident)] = state.turn
        return
    details = {}
    event_city = city_id
    if action == 'bargain':
        from . import diplomatic_exchange
        command_books.spend(state, city, 'diplomacy')
        success = diplomatic_exchange.settle(game, state, city, other, ident, payload, option, away, hostile)
        score = relation(state, owner, target)
    elif action in dynamic.ACTIONS:
        score = dynamic.sign(state, city, target, other, action)
    elif action == 'goodwill':
        score = _goodwill(state, city, envoy, target, other, score, payload, game=game)
    elif action == 'alliance':
        duration = payload['duration']
        if type(duration) is not int or not 1 <= duration <= MAX_TURNS:
            raise GameError('同盟期限須介於1與72旬之間。')
        if current:
            profile = envoy.profile
            chance = alliance_chance(score, profile.intellect, profile.virtue, profile.politics)
            success = chance == 100 or state.rng.next() % 100 < chance
        # Keep the proposed duration in the receipt even on refusal.
        if success:
            _pool(state)['treaties'][_pair(owner, target)] = state.turn + duration
    elif action == 'return_captives':
        success, person = _return_prisoner(game, state, owner, target, envoy, own, score + (5 if intercede else 0), payload)
    elif action == 'request_attack':
        attack_city = payload['attack_city']
        if attack_city not in option['attack_cities']:
            raise GameError('請選擇盟軍可出征的第三方城池。')
        success = not current or qualified_attack or _attack_request_accepted(game, state, target, attack_city, score)
        if success:
            _pool(state)['requests'][target] = dict(requester=owner, city=attack_city,
                enemy=state.cities[attack_city].owner, until=state.turn+REQUEST_TURNS,
                after_march=state.extension['travel']['counter'])
            state.extension['ai_strategy'].pop(target, None)
    elif action == 'request_grain':
        event_city = payload['aid_city']
        success, score, details = _request_grain(
            game, state, owner, target, state.cities[event_city], aid[event_city]['amount'],
            stocks=aid_quote[1] if aid_quote is not None else None)
    elif action == 'surrender':
        success = not succession.refuses_diplomatic_surrender(state, target)
        if success and ai_turn:
            # An AI turn can try another order after a rejection. Surrender may
            # return several columns or convoys before finding one that cannot dock.
            staged = state.fork_for_turn()
            _accept_surrender(game, staged, owner, target, _holdings(staged, target))
            vars(state).update(vars(staged))
        elif success:
            _accept_surrender(game, state, owner, target, other)
    if current and action in {'return_captives', 'request_attack', 'surrender'}:
        score = _request_result(state, owner, target, success)
    if action != 'bargain':
        command_books.spend(state, state.cities[city_id], 'diplomacy')
    state.extension['officer_actions'][str(ident)] = state.turn
    result = '達成' if success else '遭拒'
    names = {'bargain':'綜合交涉','truce':'停戰','renounce':'解盟','passage':'借道','commerce':'通商協定',
             'goodwill':'親善','alliance':'同盟','return_captives':'歸還俘虜',
             'request_attack':'請求攻擊','request_grain':'請求糧援','surrender':'勸告投降'}
    game._note(state, f'{game.person_name(state, ident)}向{target_name}提出{names[action]}，結果：{result}。')
    game._emit_event(state, 'diplomacy_result', person_ids=list(dict.fromkeys([envoy.person_id]+([person] if person else []))),
        city_ids=[event_city]+([attack_city] if attack_city else []), factions=[owner,target],
        details=dict(action=action, success=success, score=score, duration=duration, **details),
        audience='world' if ai_turn else 'player')


def validate(game, state):
    if KEY not in state.extension:
        return
    data = state.extension[KEY]
    factions = set(game.catalog.factions) - {'neutral'}
    required = {'relations', 'treaties', 'prisoners', 'requests'}
    sections = {'grain_aid', 'displaced', defensive_coalitions.FIELD}
    if modern(state):
        from . import diplomacy_envoys
        sections.update(dynamic.FIELDS)
        sections.update((diplomacy_envoys.MISSIONS, diplomacy_envoys.REFUNDS, 'version'))
    if (not isinstance(data, dict) or set(data) - sections != required
            or any(not isinstance(section, dict) for name, section in data.items() if name != 'version')):
        raise ValueError('Invalid diplomacy records')
    dynamic.validate(data, factions, state.turn)
    defensive_coalitions.validate(data.get(defensive_coalitions.FIELD, {}), factions, state)
    for key, count in data.get('grain_aid', {}).items():
        pair = key.split('|')
        if len(pair) != 2 or len(set(pair)) != 2 or not set(pair) <= factions or type(count) is not int or count < 1:
            raise ValueError('Invalid grain aid requests')
    for name, cap in (('relations',maximum(state)), ('treaties',state.turn+MAX_TURNS)):
        for key, value in data[name].items():
            pair = key.split('|')
            if (len(pair)!=2 or pair[0]>=pair[1] or not set(pair)<=factions or type(value) is not int
                    or not (state.turn+1 if name=='treaties' else 0)<=value<=cap):
                raise ValueError('Invalid diplomatic relation or treaty')
    for key, origin in data.get('displaced', {}).items():
        if (key not in state.extension['free_locations'] or not isinstance(origin, str)
                or origin not in factions or key in data['prisoners']):
            raise ValueError('Invalid displaced officer')
    for key, row in data['prisoners'].items():
        ident = deserialize_officer_ref(key, game.catalog.rules)
        officer = state.officers.get(ident)
        if (not isinstance(row, dict) or set(row) != {'city','captor','origin','loyalty'}
                or row['city'] not in state.cities or state.cities[row['city']].owner != row['captor']
                or row['captor']==row['origin'] or not {row['captor'],row['origin']}<=factions
                or any(f in state.extension['ended_factions'] for f in (row['captor'],row['origin']))
                or not officer or not officer.alive or officer.faction_id is not None or officer.troops != 0
                or key in state.extension['free_locations']
                or type(row['loyalty']) is not int or not 0<=row['loyalty']<=100):
            raise ValueError('Invalid diplomatic prisoner')
    for key, row in data['requests'].items():
        if (not isinstance(row, dict) or set(row) != {'requester','city','enemy','until','after_march'}
                or row['city'] not in state.cities or len({key,row['requester'],row['enemy']})!=3
                or not {key,row['requester'],row['enemy']}<=factions
                or type(row['until']) is not int or not state.turn<row['until']<=state.turn+REQUEST_TURNS
                or type(row['after_march']) is not int or not 0<=row['after_march']<=state.extension['travel']['counter']
                or requested_target(state,key)!=row['city']):
            raise ValueError('Invalid allied attack request')
    if modern(state):
        diplomacy_envoys.validate(game, state)
