"""Goodwill journeys advance at the ten-day boundary and carry real gifts."""

from . import grain_rotation
from heapq import heappop, heappush
from itertools import count
from math import ceil

from . import diplomacy, route_hazards, treasures
from .errors import GameError
from .officers import deserialize_officer_ref, integer, ref_sort_key

MISSIONS = 'envoys'
REFUNDS = 'envoy_refunds'


def _missions(state):
    return diplomacy._section(state, MISSIONS)


def busy(state):
    return {row['envoy'] for row in _missions(state).values()}


def treasure_cargo(state):
    return sum(row['amount'] for section in (MISSIONS, REFUNDS)
               for row in diplomacy._section(state, section).values() if row['resource'] == 'treasure')


def _court(state, owner, residences, travelling):
    leader = state.extension['leaders'].get(owner)
    city_id = residences.get(leader)
    officer = state.officers.get(leader)
    if (city_id is not None and leader not in travelling and officer and officer.alive
            and officer.faction_id == owner and state.cities[city_id].owner == owner):
        return city_id
    return None


def _officer_cities(game, state):
    return ({ident: city.id for city in state.cities.values() for ident in city.roster.officer_ids},
            game._march_ids(state) - busy(state))


def _roads(game, state):
    routes = game._known_routes(state)
    phase = getattr(game, '_ai_routes', None)
    # _known_routes retains the dated, discovered and passable list during
    # an AI phase. Any closure, ice or discovery yields a different list.
    cache = phase[1] if phase and phase[0] is game.catalog.data else None
    key = ('envoy_roads', id(routes))
    if cache is not None and key in cache:
        return cache[key]
    incoming = {}
    for edge in routes:
        a, b = edge['from'], edge['to']
        if a not in state.cities or b not in state.cities:
            continue
        distance = round(10 * edge['distance_km'])
        for start, end in ((a, b), (b, a)):
            if route_hazards._python_route_allowed(game.catalog.data, edge, start, end):
                incoming.setdefault(end, []).append((start, distance))
    if cache is not None:
        cache[key] = incoming
    return incoming


def _distances(incoming, target, origins):
    """One reverse search quotes every requested origin to a given court."""
    remaining = set(origins)
    values, seen = {}, set()
    serial = count()
    queue = [(0, next(serial), target)]
    while queue and remaining:
        distance, _, city = heappop(queue)
        if city in seen:
            continue
        seen.add(city)
        if city in remaining:
            values[city] = distance
            remaining.remove(city)
        for origin, length in incoming.get(city, ()):
            if origin not in seen:
                heappush(queue, (distance + length, next(serial), origin))
    return values


def _days(game, distance):
    return max(1, ceil(distance / (10 * game.catalog.data['travel_rules']['speeds']['plain'])))


def quotes(game, state, cities, targets):
    if not cities or not targets:
        return
    residences, travelling = _officer_cities(game, state)
    incoming = _roads(game, state)
    for target in targets:
        if not target['actions']['goodwill']:
            continue
        court = _court(state, target['id'], residences, travelling)
        distances = _distances(incoming, court, cities) if court is not None else {}
        target['goodwill_routes'] = {
            origin: dict(city=court, days=_days(game, distance))
            for origin, distance in distances.items()
        }
    return incoming


def _stock(state, city, resource):
    return treasures.count(state, city.id) if resource == 'treasure' else getattr(city, resource)


def _space(state, city, resource, *, game=None):
    if resource == 'treasure':
        if city.id not in state.extension.get('treasury', {}).get('cities', {}):
            return 0
        return 100 - _stock(state, city, resource)
    if resource == 'grain':
        return diplomacy.gift_space(game, state, city, resource)
    return treasures.LIMIT - _stock(state, city, resource)


def _deposit(state, cities, resource, amount, *, game=None, load=None):
    for city in cities:
        moved = min(amount, _space(state, city, resource, game=game))
        if resource == 'treasure':
            treasures.credit(state, city.id, moved)
        else:
            if resource == 'grain':
                grain_rotation.unload(state, load, city, moved)
            setattr(city, resource, getattr(city, resource) + moved)
        amount -= moved
        if not amount:
            break
    return amount


def _journey(game, state, record, distance, destination):
    days = _days(game, distance)
    record.update(destination=destination, leg_turn=state.turn, days=days,
                  arrival_turn=state.turn + (days + 9) // 10)


def dispatch(game, state, city, envoy, target, score, payload):
    resource, amount = payload['resource'], payload['amount']
    diplomacy.check_gift(resource, amount, state)
    factor = diplomacy.gift_factor(state, city.owner, target, score)
    if amount < diplomacy.gift_minimum(resource, factor, score, state):
        raise GameError('禮品不足以執行目前外交關係下的親善。')
    if amount > _stock(state, city, resource):
        raise GameError('本城沒有足夠的禮品。')
    residences, travelling = _officer_cities(game, state)
    court = _court(state, target, residences, travelling)
    distance = _distances(_roads(game, state), court, (city.id,)).get(city.id) if court else None
    if distance is None:
        raise GameError('目前無法找到前往對方君主所在都市的使節路線。')
    if resource == 'treasure':
        treasures.debit(state, city.id, amount)
    else:
        if resource == 'grain':
            grain_rotation.load(state, 'envoy:'+str(envoy.runtime_id), city, amount)
        setattr(city, resource, getattr(city, resource) - amount)
    record = dict(envoy=envoy.runtime_id, owner=city.owner, target=target, source=city.id,
                  departure_turn=state.turn, resource=resource, amount=amount)
    _journey(game, state, record, distance, court)
    diplomacy._pool(state).setdefault(MISSIONS, {})[str(envoy.runtime_id)] = record
    game._note(state, f'{game.person_name(state, envoy.runtime_id)}已出發親善，'
                      f'預計{record["days"]}日抵達對方君主所在都市。')


def _available(state, row):
    source = state.cities.get(row['source'])
    officer = state.officers.get(row['envoy'])
    return (source and source.owner == row['owner'] and officer and officer.alive
            and officer.faction_id == row['owner'] and row['envoy'] in source.roster.officer_ids)


def _refund(state, row, *, game=None):
    resource, amount = row['resource'], row['amount']
    cities = diplomacy._holdings(state, row['owner'])
    origin = state.cities.get(row['source'])
    if not cities and origin is not None:
        cities = [origin]
    cities.sort(key=lambda city: (city.id != row['source'], city.id))
    return _deposit(state, cities, resource, amount, game=game,
                    load='envoy:'+str(row.get('envoy', row['owner']+'|'+row['source']+'|'+resource)))


def _finish(game, state, key, row, *, success, score):
    if not success:
        amount = _refund(state, row, game=game)
        if amount:
            refunds = diplomacy._pool(state).setdefault(REFUNDS, {})
            refund_key = '|'.join((row['owner'], row['source'], row['resource']))
            if row['resource'] == 'grain':
                grain_rotation.pack(state, 'envoy:'+refund_key, grain_rotation.unpack(
                    state, 'envoy:'+str(row['envoy']), amount))
            existing = refunds.get(refund_key, {}).get('amount', 0)
            refunds[refund_key] = dict(owner=row['owner'], source=row['source'],
                                       resource=row['resource'], amount=existing + amount)
    _missions(state).pop(key)
    envoy = game.person_name(state, row['envoy'])
    target = game.faction_name(state, row['target'])
    result = '達成' if success else '未成'
    game._note(state, f'{envoy}向{target}提出親善，結果：{result}。')
    game._emit_event(state, 'diplomacy_result', person_ids=[
        game.person_definition(state, row['envoy']).person_id],
        city_ids=[row['source']], factions=[row['owner'], row['target']],
        details=dict(action='goodwill', success=success, score=score, duration=0),
        audience='player' if state.player == row['owner'] else 'world')


def settle(game, state, *, advance=False):
    jobs = _missions(state)
    if advance:
        refunds = diplomacy._section(state, REFUNDS)
        for key, row in sorted(refunds.items()):
            amount = _refund(state, row, game=game)
            if amount:
                row['amount'] = amount
            else:
                del refunds[key]
    if not jobs:
        return
    # Ordinary JSON saves can reorder the keys. Arrival order can change a
    # later envoy's gift terms, so use the itinerary and officer identity.
    departures = sorted(jobs.items(), key=lambda item: (
        item[1]['leg_turn'] * 10 + item[1]['days'], item[1]['departure_turn'],
        ref_sort_key(item[1]['envoy'])))
    owners = {city.owner for city in state.cities.values()}
    residences = travelling = incoming = None
    for key, row in departures:
        owner, target = row['owner'], row['target']
        if not _available(state, row) or target not in owners:
            _finish(game, state, key, row, success=False, score=diplomacy.relation(state, owner, target))
            continue
        if not advance or state.turn < row['arrival_turn']:
            continue
        if residences is None:
            residences, travelling = _officer_cities(game, state)
        court = _court(state, target, residences, travelling)
        if court is None:
            continue
        score = diplomacy.effective_relation(state, owner, target)
        if court != row['destination']:
            if incoming is None:
                incoming = _roads(game, state)
            distance = _distances(incoming, court, (row['destination'],)).get(row['destination'])
            if distance is None:
                _finish(game, state, key, row, success=False, score=score)
            else:
                _journey(game, state, row, distance, court)
            continue
        factor = diplomacy.gift_factor(state, owner, target, score)
        resource, amount = row['resource'], row['amount']
        minimum = diplomacy.gift_minimum(resource, factor, score, state)
        cities = sorted(diplomacy._holdings(state, target), key=lambda city: (city.id != court, city.id))
        envoy = state.officers[row['envoy']].profile
        chance = diplomacy.gift_chance(state, score, envoy.intellect, envoy.virtue, envoy.politics)
        success = (amount >= minimum and sum(_space(state, city, resource, game=game) for city in cities) >= amount
                   and (chance == 100 or chance > 0 and state.rng.next() % 200 < 2 * chance))
        if success:
            _deposit(state, cities, resource, amount, game=game,
                    load='envoy:'+str(row.get('envoy', row['owner']+'|'+row['source']+'|'+resource)))
            gain = diplomacy.gift_gain(resource, amount, envoy.intellect, envoy.virtue,
                                        state=state, multiplier=factor, hostile=score == 0, politics=envoy.politics)
            score = diplomacy._change_relation(state, owner, target,
                                               gain + score - diplomacy.relation(state, owner, target))
        _finish(game, state, key, row, success=success, score=score)


def view(game, state, owner):
    return [dict(envoy=row['envoy'], name=game.person_name(state, row['envoy']), target=row['target'],
                 source=row['source'], destination=row['destination'],
                 remaining=max(0, row['arrival_turn'] - state.turn), days=row['days'])
            for row in _missions(state).values() if row['owner'] == owner]


def validate(game, state):
    factions = game.catalog.factions.keys() - {'neutral'}
    cities = game.catalog.map_cities.keys()
    for key, row in _missions(state).items():
        ident = deserialize_officer_ref(key, game.catalog.rules)
        if (set(row) != {'envoy', 'owner', 'target', 'source', 'departure_turn',
                         'resource', 'amount', 'destination', 'leg_turn', 'days', 'arrival_turn'}
                or row['envoy'] != ident or row['owner'] == row['target']
                or not {row['owner'], row['target']} <= factions
                or not {row['source'], row['destination']} <= cities
                or not _available(state, row) or row['resource'] not in diplomacy.LIMITS):
            raise ValueError('Invalid travelling envoy')
        integer(row['amount'], 1, diplomacy.gift_limits(row['resource'], state=state)[0], 'Envoy cargo')
        integer(row['departure_turn'], 1, state.turn, 'Envoy departure')
        integer(row['leg_turn'], row['departure_turn'], state.turn, 'Envoy travel')
        integer(row['days'], 1, 1000000, 'Envoy days')
        if type(row['arrival_turn']) is not int or row['arrival_turn'] != row['leg_turn'] + (row['days'] + 9) // 10:
            raise ValueError('Invalid envoy arrival')
    for key, row in diplomacy._section(state, REFUNDS).items():
        if (set(row) != {'owner', 'source', 'resource', 'amount'} or row['owner'] not in factions
                or row['source'] not in cities or row['resource'] not in diplomacy.LIMITS
                or key != '|'.join((row['owner'], row['source'], row['resource']))):
            raise ValueError('Invalid returned gift')
        integer(row['amount'], 1, treasures.LIMIT, 'Returned gift cargo')
