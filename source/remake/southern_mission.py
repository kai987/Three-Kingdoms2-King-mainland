"""Sun Quan's maritime mission and the optional Luzon building project."""
from math import ceil

from . import city_development, command_books, domestic, grain_units
from .errors import GameError
from .historical_chapters import CHAPTERS, WU_FUNAN
from .route_hazards import evaluate_leg, route_allowed

COMMAND = 'southern_mission'
DEPARTED = 'historical_wu_southern_mission'
LANDED = 'luzon_landing'
FOUNDED = 'luzon_settlement_completed'
# Calendar shares of the time between the first landfall and the return.
# These reports describe the embassy, independent of any construction fleet.
STOPS = {f'southern_{site}': share for site, share in (
    ('linyi', 1), ('funan', 3), ('jinlin', 4), ('dunxun', 5), ('panpan', 7), ('langyaxiu', 8),
    ('sidiao', 9), ('yediao', 11), ('pyu', 15), ('shan', 17))}
# A saved ordinal is meaningful only against the itinerary that issued it.
GULF = 'gulf'
_GULF_STOPS = tuple(STOPS)
_ORIGINAL_STOPS = tuple(k for k in STOPS if k not in ('southern_jinlin', 'southern_langyaxiu'))


def _itinerary(record):
    return _GULF_STOPS if record.get('itinerary') == GULF else _ORIGINAL_STOPS


EVENTS = (DEPARTED, LANDED, FOUNDED, *STOPS)
OWNER, SITE = 'wu', 'luzon'
ENVOYS = ('historical-zhu-ying-wu', 'historical-kang-tai-wu')
DEPARTURE_DATE, RETURN_DATE = CHAPTERS[WU_FUNAN].start, CHAPTERS[WU_FUNAN].end
DEPARTURE_YEAR = DEPARTURE_DATE[0]
LEGACY_DEPARTURE_YEAR = 244
PORTS = {'yizhou': ('yizhou', SITE), 'kuaiji': ('kuaiji', 'yizhou', SITE)}
MIN_TROOPS = 10_000
LIMIT = 100_000_000
TURN_DAYS = 10


def _voyages(game, state, routes):
    # Both sailings use the same last leg. Keep this index local to one quote:
    # ports, known passages and wind can change between commands.
    ports = [key for key in PORTS if key in state.cities and state.cities[key].owner == OWNER]
    required = {(a, b) for port in ports for a, b in zip(PORTS[port], PORTS[port][1:])}
    legs = {}
    for row in routes:
        if not required:
            break
        if row['mode'] != 'sea':
            continue
        a, b = row['from'], row['to']
        if (b, a) in required:
            a, b = b, a
        if (a, b) in required and route_allowed(game.catalog.data, row, a, b):
            legs[a, b] = evaluate_leg(game.catalog.data, row, a, b, state.month)
            required.remove((a, b))
    voyages = []
    for port in ports:
        path = PORTS[port]
        if any(pair in required for pair in zip(path, path[1:])):
            continue
        steps = [legs[pair] for pair in zip(path, path[1:])]
        voyages.append(dict(port=port, path=list(path), wind_days=sum(leg['days'] for leg in steps),
                            storm_max=20 if 6 <= state.month <= 10 else 0,
                            winds=[leg['hazard']['wind'] if leg['hazard'] else 'calm' for leg in steps]))
    return sorted(voyages, key=lambda quote: (quote['wind_days'], quote['port']))


def _connections(game, state):
    routes = game._known_routes(state)
    voyages = _voyages(game, state, routes)
    ports = [quote['port'] for quote in voyages]
    # Draw supplies from the embarkation ports and the Wu towns that can send
    # stock to those ports over one open road or inland waterway.
    neighbors = sorted({city for port in ports for row in routes
        if row['mode'] in ('land', 'river') and port in (row['from'], row['to'])
        for city in (row['to'] if row['from'] == port else row['from'],)
        if city in state.cities and city not in ports and state.cities[city].owner == OWNER
        and route_allowed(game.catalog.data, row, city, port)})
    return voyages, [state.cities[key] for key in ports + neighbors]


def _embark(state, quote):
    storm = 0
    if state.player == OWNER and quote['storm_max'] and state.rng.next() % 3 == 0:
        storm = 10 * (1 + state.rng.next() % 2)
    days = quote['wind_days'] + storm
    return dict(port=quote['port'], turn=state.turn, wind_days=quote['wind_days'],
                storm_days=storm, arrival=state.turn + ceil(days / TURN_DAYS))


def _garrisons(game, state, sources):
    absent = game._march_ids(state)
    used = state.extension['officer_actions']
    return [state.officers[ident] for city in sources for ident in city.roster.officer_ids
            if ident not in absent and used.get(str(ident)) != state.turn
            and state.officers[ident].alive]


def _stocks(sources):
    return {field: sum(getattr(city, field) for city in sources) for field in ('gold', 'grain', 'reserves')}


def _withdraw(sources, field, amount):
    for city in sources:
        taken = min(amount, getattr(city, field))
        setattr(city, field, getattr(city, field) - taken)
        amount -= taken
        if not amount:
            break
    if amount:
        raise ValueError('Incomplete maritime stock transfer')


def _pay(sources, gold, grain):
    stocks = _stocks(sources)
    if stocks['gold'] < gold or stocks['grain'] < grain:
        return False
    _withdraw(sources, 'gold', gold)
    _withdraw(sources, 'grain', grain)
    return True


def _cost(troops, days):
    denominator = grain_units.denominator()
    return ceil(troops / 1_000) * days, ((2 * troops + denominator - 1) // denominator) * days


def work_days(troops):
    return ceil(360 * MIN_TROOPS / troops)


def _available(game, state, voyages, sources):
    active = sum(officer.troops for officer in _garrisons(game, state, sources))
    maximum = min(LIMIT - state.cities[SITE].reserves, active + sum(city.reserves for city in sources))
    return dict(available_troops=maximum, active_troops=active, stocks=_stocks(sources),
                sources=[city.id for city in sources], routes=voyages,
                can_order=(state.phase == 'city' and OWNER not in state.extension['pending_succession']
                           and command_books.can_spend(state, OWNER, 'depart')))


def view(game, state):
    record = state.extension.get(COMMAND) if state and state.player == OWNER else None
    if record is None:
        return None
    result = dict(record, site=SITE, minimum=MIN_TROOPS)
    if record['stage'] in ('offer', 'sailing', 'building'):
        voyages, sources = _connections(game, state)
        result.update(_available(game, state, voyages, sources))
        result['can_order'] &= state.cities[SITE].owner == 'neutral'
    return result


def _take_troops(game, state, sources, troops):
    # Mobilize reserves first. Any remaining men come from idle garrisons.
    from_reserves = min(troops, sum(city.reserves for city in sources))
    _withdraw(sources, 'reserves', from_reserves)
    remaining = troops - from_reserves
    for officer in _garrisons(game, state, sources):
        taken = min(remaining, officer.troops)
        officer.troops -= taken
        remaining -= taken
        if not remaining:
            break
    if remaining:
        raise ValueError('Incomplete maritime mobilization')


def execute(game, state, payload):
    record = state.extension.get(COMMAND)
    if state.player != OWNER or state.phase != 'city' or not record or record['stage'] != 'offer':
        raise GameError('現在無法決定呂宋築城。')
    if state.cities[SITE].owner != 'neutral':
        raise GameError('呂宋已經設城。')
    if payload == {'action': 'decline'}:
        record['stage'] = 'declined'
        game._note(state, '呂宋暫不築城，朱應與康泰繼續南行。')
        return
    if set(payload) != {'action', 'port', 'troops'} or payload['action'] != 'build':
        raise GameError('築城指令參數無效。')
    troops = payload['troops']
    voyages, sources = _connections(game, state)
    available = _available(game, state, voyages, sources)
    maximum = available['available_troops']
    if type(troops) is not int or not MIN_TROOPS <= troops <= maximum:
        raise GameError('築城須出動至少10,000名士兵，且不可超過附近城市可動員的人數。')
    quote = next((row for row in voyages if row['port'] == payload['port']), None)
    if quote is None:
        raise GameError('所選港口無法出航。')
    if not available['can_order']:
        raise GameError('目前無法下達出航命令，請確認命令書與繼承狀態。')
    fleet = _embark(state, quote)
    gold, grain = _cost(troops, fleet['wind_days'] + fleet['storm_days'])
    if not _pay(sources, gold, grain):
        raise GameError('附近城池的金或兵糧不足，無法備妥航程物資。')
    _take_troops(game, state, sources, troops)
    command_books.spend(state, state.cities[quote['port']], 'depart')
    record.update(stage='sailing', fleet=fleet, troops=troops, worked=0, last_turn=None, paused=False)
    game._note(state, f'呂宋築城船隊啟航，載兵{troops}人。航海遇風延誤{fleet["storm_days"]}日，船隊兵力全數保留。')


def blocks_settlement(state, owner, target):
    return (owner == state.player == OWNER and target == SITE and state.cities[SITE].owner == 'neutral'
            and state.extension.get(COMMAND, {}).get('stage') in ('survey', 'offer', 'sailing', 'building'))


def in_transit_troops(state):
    record = state.extension.get(COMMAND, {})
    return record['troops'] if record.get('stage') in ('sailing', 'building') else 0


def _emit(game, state, kind, port, details):
    game._emit_event(state, kind, city_ids=[port, SITE], factions=[OWNER], details=details,
                     audience='player' if state.player == OWNER else 'world',
                     person_ids=ENVOYS if kind == DEPARTED else ())


def _return_troops(game, state, record, sources):
    remaining = record['troops']
    known = {city.id for city in sources}
    destinations = sources + [city for city in state.cities.values() if city.owner == OWNER and city.id not in known]
    for city in destinations:
        before = remaining
        remaining = max(0, remaining - (LIMIT - city.reserves))
        domestic.add_reserves(game, state, city, before - remaining)
        if not remaining:
            break
    # A conquered expedition has no friendly city to receive any remaining men.
    state.soldiers['lost'] += remaining
    record.update(stage='closed', paused=False)
    game._note(state, f'呂宋已被佔領，築城中止，{record["troops"] - remaining}人轉回本方預備兵。')


def _previous_announcement(state):
    from .historical_campaigns import RECEIPTS
    return WU_FUNAN in state.extension.get(RECEIPTS, {})


def _return_turn(catalog):
    year, month = RETURN_DATE
    return 1 + 3 * ((year - catalog.data['start_year']) * 12 + month - catalog.data['start_month'])


def _stop_turn(catalog, survey, kind):
    arrival = survey['arrival']
    return arrival + (_return_turn(catalog) - arrival) * STOPS[kind] // 20


def _advance_embassy(game, state, record):
    if 'visited' not in record:  # An original 244 voyage has no itinerary.
        return
    for kind in _itinerary(record)[record['visited']:]:
        if state.turn < _stop_turn(game.catalog, record['survey'], kind):
            break
        game._emit_event(state, kind, person_ids=ENVOYS, factions=[OWNER], audience='world')
        record['visited'] += 1


def process(game, state):
    if state.phase != 'city' or SITE not in state.cities:
        return
    island = state.cities[SITE]
    record = state.extension.get(COMMAND)
    if record is None:
        if not DEPARTURE_DATE <= (state.year, state.month) < RETURN_DATE:
            return
        from .historical_campaigns import southern_mission_ready
        if not southern_mission_ready(game, state):
            return
        if not all(pid in game.catalog.ids for pid in ENVOYS):
            return
        announced = _previous_announcement(state)
        if announced and state.player != OWNER:
            return
        voyages = _voyages(game, state, game._known_routes(state))
        if not voyages:
            return
        # Check before drawing weather, including the worst allowed seasonal delay.
        latest = state.turn + ceil((voyages[0]['wind_days'] + voyages[0]['storm_max']) / TURN_DAYS)
        # Leave at least 20 ten-day turns for the overseas circuit and return.
        if latest + 20 > _return_turn(game.catalog):
            return
        survey = _embark(state, voyages[0])
        # Other factions only receive news. They cannot order construction,
        # reserve a site, or spend a weather draw on the player's behalf.
        state.extension[COMMAND] = dict(stage='survey' if state.player == OWNER else 'reported', survey=survey, visited=0, itinerary=GULF)
        if not announced:
            _emit(game, state, DEPARTED, survey['port'],
                  dict(days=survey['wind_days'] + survey['storm_days'], storm_days=survey['storm_days']))
        return
    _advance_embassy(game, state, record)
    if state.player != OWNER:
        return
    stage = record['stage']
    survey = record['survey']
    if stage == 'survey' and state.turn >= survey['arrival']:
        offered = island.owner == 'neutral'
        record.update(landed=state.turn, offered=offered, stage='offer' if offered else 'closed')
        _emit(game, state, LANDED, survey['port'], dict(can_build=offered))
        return
    if stage == 'offer' and island.owner != 'neutral':
        record['stage'] = 'closed'
        return
    if stage not in ('sailing', 'building'):
        return
    fleet = record['fleet']
    if island.owner != 'neutral':
        _, sources = _connections(game, state)
        _return_troops(game, state, record, sources)
        return
    if stage == 'sailing':
        if state.turn >= fleet['arrival']:
            record.update(stage='building', last_turn=state.turn)
        return
    if state.turn <= record['last_turn']:
        return
    troops = record['troops']
    required = work_days(troops)
    step = min(TURN_DAYS, required - record['worked'])
    _, sources = _connections(game, state)
    paid = _pay(sources, *_cost(troops, step))
    record.update(last_turn=state.turn, paused=not paid)
    if not paid:
        return
    record['worked'] += step
    if record['worked'] == required:
        island.owner = OWNER
        domestic.add_reserves(game, state, island, troops)
        city_development.synchronize(game, state)
        record['stage'] = 'built'
        _emit(game, state, FOUNDED, fleet['port'], dict(troops=troops, work_days=required))
        game._note(state, f'呂宋築城完成，{troops}人轉入新城預備兵。')


def _valid_voyage(voyage, turn):
    return (isinstance(voyage, dict)
            and set(voyage) == {'port', 'turn', 'wind_days', 'storm_days', 'arrival'}
            and isinstance(voyage['port'], str) and voyage['port'] in PORTS
            and all(type(voyage[key]) is int for key in ('turn', 'wind_days', 'storm_days', 'arrival'))
            and 1 <= voyage['turn'] <= turn and 1 <= voyage['wind_days'] <= 10_000
            and voyage['storm_days'] in (0, 10, 20)
            and voyage['arrival'] == voyage['turn'] + ceil((voyage['wind_days'] + voyage['storm_days']) / TURN_DAYS))


def _valid_date(date, player):
    # Read a previously issued 244 order without re-dating or replaying it.
    return DEPARTURE_DATE <= date < RETURN_DATE or (player == OWNER and date[0] == LEGACY_DEPARTURE_YEAR)


def validate_state(catalog, state):
    if COMMAND not in state.extension:
        return
    from .historical_campaigns import _turn_date

    record = state.extension[COMMAND]
    stages = ('survey', 'offer', 'declined', 'closed', 'sailing', 'building', 'built') if state.player == OWNER else ('reported',)
    if (SITE not in state.cities or not isinstance(record, dict)
            or record.get('stage') not in stages
            or not _valid_voyage(record.get('survey'), state.turn)
            or not _valid_date(_turn_date(catalog, record['survey']['turn']), state.player)):
        raise ValueError('Southern mission receipt')
    stage = record['stage']
    fields = {'stage', 'survey'}
    if _turn_date(catalog, record['survey']['turn'])[0] != LEGACY_DEPARTURE_YEAR:
        fields.add('visited')
        if 'itinerary' in record:
            fields.add('itinerary')
            if record['itinerary'] != GULF:
                raise ValueError('Unknown southern itinerary')
        count = record.get('visited')
        if (type(count) is not int or not 0 <= count <= len(_itinerary(record))
                or record['survey']['arrival'] + 20 > _return_turn(catalog)):
            raise ValueError('Southern itinerary')
    if stage == 'reported' and (record['survey']['storm_days'] or _previous_announcement(state)):
        raise ValueError('Unexpected world mission report')
    if stage not in ('survey', 'reported'):
        fields.update(('landed', 'offered'))
        if (type(record.get('landed')) is not int or not record['survey']['arrival'] <= record['landed'] <= state.turn
                or type(record.get('offered')) is not bool or (stage != 'closed' and not record['offered'])):
            raise ValueError('Luzon survey arrival')
    if stage in ('sailing', 'building', 'built') or 'fleet' in record:
        fields.update(('fleet', 'troops', 'worked', 'last_turn', 'paused'))
        troops, worked, last = (record.get(key) for key in ('troops', 'worked', 'last_turn'))
        if (stage not in ('sailing', 'building', 'built', 'closed') or not record['offered']
                or not _valid_voyage(record.get('fleet'), state.turn)
                or record['fleet']['turn'] < record['landed']
                or type(troops) is not int or not MIN_TROOPS <= troops <= LIMIT
                or type(worked) is not int or not 0 <= worked <= work_days(troops)
                or type(record.get('paused')) is not bool):
            raise ValueError('Luzon project manifest')
        if (last is None and (worked or record['paused'] or stage in ('building', 'built'))
                or last is not None and (type(last) is not int or stage == 'sailing'
                                         or not record['fleet']['arrival'] <= last <= state.turn
                                         or worked > (last - record['fleet']['arrival']) * TURN_DAYS)
                or (stage == 'built') != (worked == work_days(troops))):
            raise ValueError('Luzon project progress')
    if set(record) != fields:
        raise ValueError('Southern mission fields')
    events = state.extension['events']
    rows = events['items'] + events.get('milestones', [])
    kinds = [row['kind'] for row in rows if row['kind'] in EVENTS]
    # A Map 2.18–2.21 save can already contain one or both announcements.
    # A real prior chronicle replaces only the announcement, never the landing.
    previous = _previous_announcement(state) and any(row['kind'] == WU_FUNAN for row in rows)
    expected = [] if previous and DEPARTED not in kinds else [DEPARTED]
    if stage not in ('survey', 'reported'):
        expected.append(LANDED)
    if stage == 'built':
        expected.append(FOUNDED)
    stops = [r for r in events.get('milestones', []) + events['items'] if r['kind'] in STOPS]
    reached = _itinerary(record)[:record.get('visited', 0)]
    expected.extend(reached)
    if tuple(r['kind'] for r in stops) != reached:
        raise ValueError('Southern itinerary order')
    for row in stops:
        if (row['turn'] < _stop_turn(catalog, record['survey'], row['kind'])
                or _turn_date(catalog, row['turn']) != (row['year'], row['month'])):
            raise ValueError('Southern itinerary date')
    if sorted(kinds) != sorted(expected):
        raise ValueError('Southern mission event history')


def validate_event(state, row):
    record = state.extension.get(COMMAND)
    if not isinstance(record, dict):
        raise ValueError('Southern mission event without receipt')
    kind = row['kind']
    if kind in STOPS:
        if (row['audience'] != 'world' or row['person_ids'] != list(ENVOYS)
                or row['city_ids'] or row['factions'] != [OWNER] or row['details']):
            raise ValueError('Southern embassy stop')
        return
    voyage = record.get('fleet' if kind == FOUNDED else 'survey')
    if not _valid_voyage(voyage, state.turn):
        raise ValueError('Southern mission event voyage')
    if kind == FOUNDED:
        troops = record.get('troops')
        if type(troops) is not int or troops < MIN_TROOPS:
            raise ValueError('Luzon founding event troops')
        turn, details = record.get('last_turn'), dict(troops=troops, work_days=work_days(troops))
    elif kind == LANDED:
        turn, details = record.get('landed'), dict(can_build=record.get('offered'))
    else:
        turn = voyage['turn']
        details = dict(days=voyage['wind_days'] + voyage['storm_days'], storm_days=voyage['storm_days'])
    people = row['person_ids']
    audience = 'player' if state.player == OWNER else 'world'
    if (row['turn'] != turn or row['audience'] != audience
            or (kind == DEPARTED and not _valid_date((row['year'], row['month']), state.player))
            or (audience == 'world' and (kind != DEPARTED or tuple(people) != ENVOYS))
            or (people and (kind != DEPARTED or tuple(people) != ENVOYS))
            or row['city_ids'] != [voyage['port'], SITE] or row['factions'] != [OWNER]
            or row['details'] != details):
        raise ValueError('Southern mission event receipt')
