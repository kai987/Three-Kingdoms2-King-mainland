"""Explain a selected city pair with the campaign's current route rules."""
from functools import lru_cache
import json
from pathlib import Path

from . import historical_campaigns, road_disasters, winter_travel, winter_weather
from .route_hazards import _python_route_allowed as route_allowed
from .route_network import available


@lru_cache(maxsize=1)
def _route_geometry():
    path = Path(__file__).resolve().parents[2] / 'game/config/route-geometry.json'
    from .diannong import register_roads
    geometry = json.loads(path.read_text(encoding='utf-8'))['routes']
    register_roads(geometry)
    from . import shu_roads
    shu_roads.register(geometry)
    from . import historic_roads
    historic_roads.register(geometry)
    return geometry


@lru_cache(maxsize=1)
def _world_positions():
    """Gateway registration is shared by every opening and save edition."""
    from . import world_campaign as world
    base = _route_geometry()
    positions = {key: world.position(row[3:5]) for key, row in world.SITES.items()}
    # Mainland gateways use the original registration grid, not the EQC grid.
    for row in base.values():
        if row['mode'] != 'land':
            continue
        for key, point in ((row['from'], row['parts'][0]['start']),
                           (row['to'], row['parts'][-1]['end'])):
            if key in world.GATEWAYS:
                if positions.setdefault(key, point) != point:
                    raise ValueError('Conflicting world gateway positions')

    return positions


@lru_cache(maxsize=3)
def _world_geometry(station=None):
    """Compile once per station. Reuse the rest of the original road graph."""
    from . import world_campaign as world
    positions = _world_positions()
    if station:
        positions = dict(positions, xiyu=world.position(world.xiyu.STATIONS[station][1:]))
    result = dict(_world_geometry(None) if station else _route_geometry())
    for a, b, kind, via in (world.XIYU_ROUTES if station else world.ALL_ROUTES):
        mode = 'sea' if kind == 'sea' else 'land'
        key = f'{a}:{b}:{mode}'
        if key in result and not station:
            raise ValueError('Duplicate world route')
        parts = []
        for row in world.route_draw(a, b, kind, via, positions):
            # Match the browser's coordinate keys (no trailing .0).
            path = 'M' + 'L'.join(f'{x:.12g} {y:.12g}' for x, y in row['points'])
            parts.append(dict(mode=row['mode'], d=path, pieces=[dict(d=path)]))
        result[key] = {'from': a, 'to': b, 'mode': mode, 'parts': parts}
    return result


def _shape(key, station=None):
    return _route_geometry().get(key) or _world_geometry(station).get(key)


def _closure_at(route, date):
    return next((p for p in route.get('closures', ())
                 if tuple(p['from']) <= date < tuple(p['to'])), None)


def _disaster_status(catalog, state, game, quotes):
    from .route_hazards import evaluate_leg

    if not road_disasters.active(state):
        return
    index = road_disasters.catalog_index(catalog)
    # One marker per physical interruption. A second incident can extend it.
    by_piece = {}
    for row in road_disasters.active(state):
        if row['piece'] not in by_piece or by_piece[row['piece']]['end'] < row['end']:
            by_piece[row['piece']] = row
    for piece, event in by_piece.items():
        affected = index.routes[piece]
        # A new city can split a road after the quake. Only expose the
        # effective section, never an old bypass or an undiscovered sea route.
        candidates = [catalog.disaster_land_routes[key] for key in sorted(affected)
                      if key in catalog.disaster_land_routes]
        leg = next((r for r in candidates if r['from'] in state.cities and r['to'] in state.cities
                    and not any(v in state.cities for v in r.get('via', ()))
                    and available(r, state.year, state.month)), None)
        if not leg:
            continue
        a, b = leg['from'], leg['to']
        if (state.cities[a].owner != state.player and state.cities[b].owner == state.player
                and route_allowed(catalog.data, leg, b, a)):
            a, b = b, a
        row = dict(id='quake-' + piece, source=a, target=b, kind='closed', reason='earthquake',
                   paths=[index.curves[piece]], turns=event['end']-state.turn,
                   magnitude=event['magnitude'], intensity=event['intensity'],
                   reopens=road_disasters.date_at(state, event['end']))
        if catalog.data.get('historic_roads'):
            from .historic_roads import ROADS
            if leg['id'] in ROADS:
                row['survey_route'] = leg['id']
        if '-after-' in event['id']:
            row['aftershock'] = True
        # Reuse the current player's already filtered quotes. Never label a
        # transfer through friendly cities as a direct attack.
        if (game and state.cities[a].owner == state.player and route_allowed(catalog.data, leg, a, b)
                and not historical_campaigns.attack_blocked(state, state.player, state.cities[b].owner)):
            route = quotes.get(f'{a}:{b}:fastest')
            row['alternative'] = None
            if route:
                original = evaluate_leg(catalog.data, leg, a, b, state.month)
                if state.extension.get('terrain_march'):
                    from . import terrain_march
                    original = terrain_march.price(catalog.data,leg,original,state.month,terrain_march.STANDARD)
                direct_days, days = original['days'], route['days']
                if winter_weather.stage(state) >= 2:
                    direct_days = winter_travel.leg_time(game, state, original)
                    days = winter_travel.quote_days(game, state, route)
                row['alternative'] = dict(path=route['path'], days=days, extra=days-direct_days,
                                          modes=route['modes'])
        yield row


def _interruption(state, route):
    for post in state.extension.get('strategy_council',{}).get('road_posts',{}).values():
        if route['id'] in post['edges'] and post['until']>state.turn:
            return dict(reason='garrison',turns=post['until']-state.turn,
                        date=road_disasters.date_at(state,post['until']),
                        segments=[dict(mode=route['mode'], d=p['d'],route_id=route['id'],one_way=False,
                                       **{'from':route['from'],'to':route['to']})
                                  for p in route_parts(route,route['from'],route['to'])[0]])
    turns = road_disasters.waterways(state).get(route['id'])
    if turns:
        reason = 'tsunami' if route['mode'] == 'sea' else 'lake'
        return dict(reason=reason, turns=turns, date=road_disasters.date_at(state, state.turn+turns),
                    segments=[dict(mode=route['mode'], d=part['d'], route_id=route['id'], one_way=False,
                                   **{'from': route['from'], 'to': route['to']})
                              for part in _shape(route['id'])['parts'] if part['mode'] == route['mode']])
    if not road_disasters.active(state):
        return None
    station = route.get('xiyu_station')
    index = road_disasters.road_index(True, station, historic=True)
    rows = [r for r in road_disasters.active(state) if route['id'] in index.routes[r['piece']]]
    if not rows:
        return None
    end = max(r['end'] for r in rows)
    return dict(reason='earthquake', date=road_disasters.date_at(state, end), turns=end-state.turn,
                segments=[dict(mode='land', d=index.curves[piece], route_id=route['id'], one_way=False,
                               **{'from': route['from'], 'to': route['to']})
                          for piece in sorted({row['piece'] for row in rows})])


def map_road_status(catalog, state, *, game=None, quotes=None):
    """Read visible roads from the same dated rules and curves as march previews."""
    date = (state.year, state.month)
    rows = list(_disaster_status(catalog, state, game, quotes or {}))
    interrupted = road_disasters.blocked(state)
    if catalog.data.get('historic_roads'):
        from .road_stations import closures
        rows.extend(closures(catalog,state))
    locks = road_disasters.waterways(state)
    if locks:
        discovered = set(state.extension['travel']['discovered'])
        for key, turns in sorted(locks.items()):
            if key.startswith('explore:') and key not in discovered:
                continue
            shape = _shape(key)
            a, b = shape['from'], shape['to']
            if a not in state.cities or b not in state.cities:
                continue
            mode = 'sea' if key.endswith(':sea') else 'river'
            paths = [p['d'] for p in shape['parts'] if p['mode'] == mode]
            if paths:
                rows.append(dict(id='water-'+key, source=a, target=b, kind='closed', paths=paths,
                                 reason='tsunami' if mode == 'sea' else 'lake', turns=turns,
                                 reopens=road_disasters.date_at(state, state.turn+turns)))
    for route in catalog.marked_land_routes:
        a, b = route['from'], route['to']
        if a not in state.cities or b not in state.cities:
            continue
        period = _closure_at(route, date)
        if period:
            kind = 'closed'
        elif route['id'] in interrupted:
            # The normal mountain-pass icon would obscure the closure marker.
            continue
        elif available(route, *date) and route.get('special') in ('yinping', 'ziwu'):
            kind = route['special']
        else:
            continue
        # Pair lookup would also flag an open, parallel road such as Lulong.
        shapes = (_shape(route['id']) or {}).get('parts', ())
        paths = [part['d'] for part in shapes if part['mode'] == 'land']
        if not paths:
            continue
        row = dict(id=route['id'], source=a, target=b, kind=kind, paths=paths)
        if period:
            row['reopens'] = list(period['to'])
            row['reason'] = route.get('history', {}).get('review', {}).get('classification')
        elif kind == 'ziwu':
            policy = catalog.data.get('travel_hazards', {}).get('ziwu', {})
            row['rain'] = state.month in policy.get('rain_months', (7, 8, 9))
        rows.append(row)
    return rows


def route_parts(route, source, target):
    """Return original SVG curves and the direction along the compiled road."""
    parent = route.get('parent_route')
    geometry = _shape(parent or route['id'], route.get('xiyu_station'))
    if geometry is None:
        return [], True
    if parent:
        sections = geometry['city_sections']
        chain = [geometry['from'], *(section['to'] for section in sections)]
        start, end = chain.index(source), chain.index(target)
        first, last = sorted((start, end))
        parts = [part for section in sections[first:last] for part in section['parts']]
        forward = start < end
    else:
        parts = geometry['parts']
        forward = geometry['from'] == source

    return parts, forward


def _route_segments(data, route, source, target):
    """Project a quoted leg onto its exact compiled map curves."""
    parts, forward = route_parts(route, source, target)
    if not parts:
        return []
    # A water link's access roads have no directional marker. The audited
    # curves of one-way corridors already follow their permitted direction.
    one_way = not route_allowed(data, route, target, source)
    if one_way and not forward:
        raise ValueError('One-way route geometry runs against the permitted direction')
    return [dict(mode=part['mode'], d=part['d'], route_id=route['id'],
                 one_way=one_way and part['mode'] == route['mode'],
                 **{'from': source, 'to': target})
            for part in (parts if forward else reversed(parts))]


def _quote_segments(data, legs):
    return [segment for leg in legs
            for segment in _route_segments(data, leg, leg['from'], leg['to'])]


def _route_restrictions(data, routes, state, source, target, denied=()):
    """Find known direct corridors rejected before the path search."""
    pair = {source, target}
    date = (state.year, state.month)
    restrictions = []
    for route in routes:
        candidates = route.get('transit_variants') or (route,)
        for candidate in candidates:
            if {candidate['from'], candidate['to']} != pair:
                continue
            info = {'mode': candidate['mode'], 'from': source, 'to': target,
                    'route_id': candidate['id']}
            if not available(route, *date):
                opens = route.get('availability', {}).get('from')
                if opens and date < tuple(opens):
                    restrictions.append(dict(info, reason='not_yet_open', date=list(opens)))
                else:
                    closure = _closure_at(route, date)
                    closed = dict(info, reason='closed')
                    if closure:
                        closed['date'] = list(closure['to'])
                    restrictions.append(closed)
                continue
            via = [city for city in candidate.get('via', ()) if city in state.cities]
            if interruption := _interruption(state, candidate):
                # Equivalent IDs for the same stroke share one notice.
                if not any(r['reason'] == interruption['reason'] and
                           [s['d'] for s in r['segments']] == [s['d'] for s in interruption['segments']]
                           for r in restrictions):
                    restrictions.append(dict(info, **interruption))
            elif via:
                if candidate['from'] != source:
                    via.reverse()
                restrictions.append(dict(info, reason='requires_stop', via=via))
            elif not route_allowed(data, candidate, source, target):
                restrictions.append({**info, 'reason': 'one_way', 'from': target, 'to': source,
                                     'segments': _route_segments(data, candidate, target, source)})
            elif candidate['id'] in denied:
                via = [k for k in data['transit_control'][candidate['id']][2:]
                       if k in state.cities and state.cities[k].owner != state.cities[target].owner
                       and not historical_campaigns.transit_allowed(state, state.player, state.cities[k].owner)]
                restrictions.append(dict(info, reason='foreign_territory', via=via))
            elif winter_weather.blocked(state,candidate):
                restrictions.append(dict(info,reason='river_frozen',
                                          segments=_route_segments(data,candidate,source,target)))
    return restrictions


def _compact_quote(data, quote, **details):
    passes=[dict(leg['plateau'],origin=leg['from']) for leg in quote['routes'] if leg.get('plateau')]
    if passes:
        details['plateau']=passes
    return dict(path=quote['path'], days=quote['days'], modes=quote['modes'],
                route_ids=[route['id'] for route in quote['routes']],
                segments=_quote_segments(data, quote['routes']), **details)


def _pair_quotes(game, state, source, target, direct_routes, *, own_destination):
    # Keep the command's quoted durations and modes, including seasonal effects.
    modes = {'fastest', 'land'} if own_destination else set()
    if direct_routes:
        modes.update({'fastest', *(route['mode'] for route in direct_routes)})
        if any(route.get('special') in ('yinping', 'ziwu') for route in direct_routes):
            modes.add('special')
        if game.catalog.data.get('historic_roads'):
            from .historic_roads import CHOICES
            ids={r['id'] for r in direct_routes}
            modes.update(k for k,v in CHOICES.items() if v in ids)
    if game._exploration_route(source, target):
        modes.add('explore')
    for mode in game._travel_modes():
        if mode not in modes:
            continue
        quote = game._travel_path(state, source, target, state.player, mode,
                                  adjacent=not own_destination)
        if quote:
            option=_compact_quote(game.catalog.data, quote, mode=mode)
            if winter_weather.stage(state)>=2:
                option.update(days=winter_travel.quote_days(game,state,quote),
                              weather=winter_travel.preview(game,state,quote))
            yield option


def _direct_options(quotes):
    """Collapse mode aliases while keeping a selectable route command."""
    direct = {}
    for quote in quotes:
        if len(quote['path']) != 2:
            continue
        identity = (tuple(quote['route_ids']), quote['days'])
        earlier = direct.get(identity)
        if earlier is None or earlier['mode'] == 'fastest' or quote['mode'] == 'special':
            direct[identity] = quote
    return sorted(direct.values(), key=lambda quote: (quote['days'], quote['route_ids']))


def _staged_attack(game, state, source, target, known):
    """Suggest a friendly transfer followed by a known direct attack, if possible."""
    data = game.catalog.data
    candidates = set()
    for route in known:
        if target not in (route['from'], route['to']):
            continue
        via = route['to'] if route['from'] == target else route['from']
        city = state.cities.get(via)
        if (via != source and city and city.owner == state.player
                and route_allowed(data, route, via, target)):
            candidates.add(via)
    best = None
    for via in sorted(candidates):
        if game._city_occupancy(state, state.cities[via]) >= game.catalog.rules.city_officer_capacity:
            continue
        transfer = game._travel_path(state, source, via, state.player)
        if not transfer:
            continue
        attack = game._travel_path(state, via, target, state.player, adjacent=True)
        if not attack:
            continue
        days = winter_travel.quote_days(game,state,transfer)+winter_travel.quote_days(game,state,attack)
        if best is None or days < best['days']:
            best = dict(kind='staged_attack', via=via,
                        path=transfer['path'] + attack['path'][1:], days=days,
                        modes=sorted(set(transfer['modes'] + attack['modes'])),
                        segments=_quote_segments(data, transfer['routes'] + attack['routes']))
    return best


def preview(game, state, source, target, revision):
    result = dict(source=source, target=target, revision=revision,
                  status='same_city', options=[], restrictions=[], detour=None)
    if source == target:
        return result

    data = game.catalog.data
    owner = state.cities[target].owner
    if historical_campaigns.attack_blocked(state, state.player, owner):
        result['status'] = 'non_aggression'
        return result

    discovered = set(state.extension['travel']['discovered'])
    routes = data['travel_routes'] + [route for route in data.get('exploration_routes', ())
                                      if route['id'] in discovered]
    known = game._known_routes(state)
    direct_routes = [route for route in known if {route['from'], route['to']} == {source, target}
                     and route_allowed(data, route, source, target)]
    from .route_network import denied
    closed = denied(game, state, state.player, attacks=True)
    result['restrictions'] = _route_restrictions(data, routes, state, source, target, closed)
    own_destination = owner == state.player
    quotes = list(_pair_quotes(game, state, source, target, direct_routes,
                               own_destination=own_destination))
    result['options'] = _direct_options(quotes)
    if own_destination:
        result['status'] = 'own_city'
        detour = min((quote for quote in quotes if len(quote['path']) > 2),
                     key=lambda quote: quote['days'], default=None)
        if detour:
            result['detour'] = dict(detour, kind='transfer')
    elif result['options']:
        result['status'] = 'available'
    else:
        result['status'] = 'no_direct_route'
        result['detour'] = _staged_attack(game, state, source, target, known)
    return result


def preview_transfer(game, state, source, target, ids, mode, revision):
    """Add map geometry to the same deterministic detour used at confirmation."""
    from .transfer_supply import detour

    primary = game._travel_path(state,source,target,state.player,mode,officers=ids)
    alternative = detour(game, state, source, target, ids, mode, primary)
    data = game.catalog.data

    def with_geometry(quote):
        if not quote:
            return None
        return dict(quote, segments=_quote_segments(data, quote['routes']),
                    logistics=logistics_cost(game,state,ids,quote,ordinary=True))

    return dict(source=source, target=target, revision=revision, route_mode=mode,
                primary=with_geometry(primary), detour=with_geometry(alternative))


def logistics_cost(game, state, ids, quote, *, cargo=0, reserves=0, back=None, ordinary=False, attack=False, node_meals=None):
    from . import army_ration_budget, battle_supply, logistics_rules as rules, logistics, march_supply, node_refill, staging_supply

    parts = rules.plan(quote, march_supply.travel_rules(game))
    weighted = rules.version(state)==rules.CURRENT
    units = march_supply.ration_units(state,ids,reserves)
    divisor = march_supply.denominator() * (rules.RATION_SCALE if weighted else 1)
    dynamic=winter_weather.stage(state)>=2
    total = rules.ceil_div(units*march_supply.quoted_weight(game,state,quote,quote['days'],version=rules.version(state)),divisor)
    basic = march_supply.cost(units,0,quote['days'])
    stops = []
    progress = last = nutrition = 0
    source = quote['path'][0]
    owner = state.cities[source].owner
    if node_meals is None and ordinary and len(quote['routes']) > 1 and node_refill.supported(state):
        node_meals = node_refill.Protection(game, state)

    def available(key):
        city = state.cities[key]
        return (node_meals.allowance(city).free if node_meals is not None and key != source and city.owner == owner
                else staging_supply.available(state, city))

    for index,leg in enumerate(quote['routes']):
        progress += leg['days']
        reaching = state.cities[leg['to']]
        if reaching.owner != owner and index+1 != len(quote['routes']):
            continue
        weight = (march_supply.quoted_weight(game,state,quote,progress-last,offset=last) if dynamic else
                  rules.weight(parts,last,progress-last) if weighted else progress-last)
        charge = units*weight
        needed = max(0,rules.ceil_div(charge-nutrition,divisor))
        if last:
            city=quote['path'][last_index]
            stock=available(city) if node_meals is not None else state.cities[city].grain
            days=winter_travel.forecast(game,state,quote,position=last*winter_travel.QUANTA,
                                       stop=progress*winter_travel.QUANTA)[0] if dynamic else progress-last
            stops.append(dict(city=city,next=reaching.id,days=days,stock=stock,
                              required=needed,shortfall=max(0,needed-stock),
                              conditional=any(stop['shortfall'] for stop in stops)))
        nutrition += needed*divisor-charge
        last = progress
        last_index = index+1
    estimated_cargo = logistics.projected_grain(game,quote,cargo,state=state) if weighted and cargo else cargo
    result=dict(initial_grain=march_supply.estimate(state,ids,quote,reserves,game=game),
                base_grain=basic,extra_grain=total-basic,total_grain=total,cargo_loss=cargo-estimated_cargo,
                delivered_grain=estimated_cargo,refills=stops,time_ticks=rules.time_by_mode(parts),
                ticks_per_day=rules.DAY_TICKS,percent=dict(rules.MARCH_SUPPLY_PERCENT) if weighted else {},
                hazards=[leg['hazard'] for leg in quote['routes'] if leg.get('hazard')])
    if cargo:
        from .monsoon_cargo import arrival_range
        interval = arrival_range(quote, estimated_cargo)
        if interval:
            result['monsoon_range'] = interval
    if ordinary and army_ration_budget.supported(state):
        segments = army_ration_budget.plan(game, state, quote, owner, units, divisor, available)
        if segments:
            initial = (battle_supply.departure_quote(state, ids, quote, game=game)['march_grain']
                       if attack else segments[0][3])
            refills = []
            for key, _, budget, load, paid in segments[1:]:
                refills.append(dict(city=key, next=budget.city, days=budget.days, stock=available(key),
                                    required=load, shortfall=load-paid,
                                    conditional=any(stop['shortfall'] for stop in refills)))
            total = initial + sum(stop['required'] for stop in refills)
            result.update(initial_grain=initial, total_grain=total, extra_grain=total-basic, refills=refills)
    if node_meals is not None:
        for stop in result['refills']:
            stop['protected'] = True
    if dynamic:
        result['weather']=winter_travel.preview(game,state,quote,units=units,cargo=cargo,back=back)
    return result


def _return_grain(game, state, ids, back, owner, purpose):
    """Current-state return reference for the original army, with an empty bag."""
    from . import army_ration_budget, logistics_rules, march_supply, staging_supply

    if back is None:
        return None
    if purpose not in ('attack', 'transfer') or not army_ration_budget.supported(state):
        return logistics_cost(game, state, ids, back)['total_grain']
    if state.cities[back['path'][0]].owner != owner:
        return None

    def available(key):
        city = state.cities[key]
        return staging_supply.available(state, city) if city.owner == owner else 0

    units = march_supply.ration_units(state, ids)
    divisor = march_supply.denominator() * logistics_rules.RATION_SCALE
    segments = army_ration_budget.plan(game, state, back, owner, units, divisor, available)
    if not segments or any(load > paid for _, _, _, load, paid in segments):
        return None
    return sum(load for _, _, _, load, _ in segments)


def preview_logistics(game,state,source,target,ids,mode,purpose,cargo,reserves,revision):
    from . import historical_campaigns, logistics, node_refill, transport_capacity
    from .transfer_supply import MINIMUM_GRAIN

    owner = state.cities[source].owner
    target_owner = state.cities[target].owner
    if purpose == 'attack' and (owner == target_owner or historical_campaigns.attack_blocked(state,owner,target_owner)):
        return dict(revision=revision,primary=None,fastest=None,minimum=None,blocked_reason='allied_destination')
    if purpose == 'convoy':
        policy = state.extension['logistics']['cities'][source]['policy']
        engine = logistics._safe_engine(game,policy)
    else:
        engine = game

    stores = cargo if purpose=='attack' else None
    if purpose=='attack':
        cargo = 0

    def find(which):
        return engine._travel_path(state,source,target,owner,which,adjacent=purpose=='attack',stores=stores,
                                   officers=ids,cargo=cargo,reserves=reserves,army=purpose!='convoy')

    fastest = find('fastest')
    minimum = find(MINIMUM_GRAIN)
    primary = fastest if mode=='fastest' else minimum if mode==MINIMUM_GRAIN else find(mode)
    back = engine._travel_path(state,target,source,owner,'fastest',officers=ids if purpose!='convoy' else (),army=purpose!='convoy')
    expected_return = _return_grain(game, state, ids, back, owner, purpose)
    node_meals = (node_refill.Protection(game, state) if purpose != 'convoy' and node_refill.supported(state)
                  and any(q and len(q['routes']) > 1 for q in (primary, fastest, minimum)) else None)
    data = game.catalog.data
    capacity=purpose=='convoy' and transport_capacity.enabled(state)
    if capacity:
        returning=logistics.convoy_return(game,state,state.cities[source],state.cities[target],policy)
        capacity_back=returning[1] if returning else None

    def decorate(quote):
        if quote is None:
            return None
        result=dict(quote,segments=_quote_segments(data,quote['routes']),
                    logistics=dict(logistics_cost(game,state,ids,quote,cargo=cargo,reserves=reserves,back=back,
                                                  ordinary=purpose!='convoy',attack=purpose=='attack',node_meals=node_meals),
                                   return_grain=expected_return))
        if capacity:
            result['capacity']=logistics.capacity_quote(game,state,state.cities[source],state.cities[target],
                                                        ids,quote,cargo,reserves,capacity_back)
        return result

    return dict(revision=revision,primary=decorate(primary),fastest=decorate(fastest),
                minimum=decorate(minimum),blocked_reason=None if primary else
                'no_provisionable_route' if mode==MINIMUM_GRAIN else 'no_route')
