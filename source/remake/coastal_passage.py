"""Rules 19. Port calls belong to actual daily movement, never to a quote.

The survey is static for one catalogue. Allegiance, blockade, war, orders,
provisions and troop strength are deliberately read at the crossing.
"""
from . import grain_rotation
from functools import lru_cache
from math import cos, floor, hypot, radians

from . import logistics_rules, seismic_belts, winter_travel

RATE = 2
RADIUS_KM = 115
SCALE = 1_000_000


def _shoreline(route):
    if route.get('geo'):
        return route['geo']
    # Frontier legs store longitudes on the offset EQC chart.
    return [(72+(x-2000)/26, 50-y/30) for part in route.get('draw', ())
            if part['mode'] == 'sea' for x,y in part['points'] if x >= 2000]


def survey(catalog):
    # Sample by distance (at most 25 km between samples). Assign each sample
    # to one nearest port, and keep its closest approach only once per leg.
    coords = catalog.data['city_coordinates']
    ports = {k: coords[k] for k in catalog.seismic_waterways[0] if k in coords}
    # A contact must be strictly within 1.1 degrees of latitude. Build
    # candidate bands once; keep the exact test and distance/key tie break.
    bands = {}
    for key, (a, b) in ports.items():
        for band in range(floor(b-1.1), floor(b+1.1)+1):
            bands.setdefault(band, []).append((key, a, b))
    result = {}
    for route in (*catalog.data.get('sea_routes', ()), *catalog.data.get('exploration_routes', ())):
        if route['mode'] != 'sea':
            continue
        path = _shoreline(route)
        distance = 0
        closest = {}
        for (x,y), (xx,yy) in zip(path,path[1:]):
            length = 111.195*hypot((xx-x)*cos(radians((y+yy)/2)), yy-y)
            count = int(length//25)+1
            for i in range(count+1):
                lon, lat = x+(xx-x)*i/count, y+(yy-y)*i/count
                scale = cos(radians(lat))
                km, key = min(((111.195*hypot((a-lon)*scale,b-lat), k)
                               for k,a,b in bands.get(floor(lat), ()) if abs(b-lat)<1.1 and abs(a-lon)<2),
                              default=(float('inf'), None))
                if km <= RADIUS_KM and (key not in closest or km < closest[key][0]):
                    closest[key] = km, distance+length*i/count
            distance += length
        if distance:
            # A county seat may be far inland. Its authored harbour is still
            # the first or last contact on the surveyed sea course.
            closest.setdefault(route['from'], (0, 0))
            closest.setdefault(route['to'], (0, distance))
            points = tuple(sorted((max(1, min(SCALE-1, round(d*SCALE/distance))), k)
                                  for k,(_,d) in closest.items()))
            result[route['id']] = route['from'], points
    return result


@lru_cache(maxsize=512)
def _crossings(points, reverse, start, length):
    return tuple(sorted((start + max(1, (SCALE-d if reverse else d)*length//SCALE), key)
                        for d,key in points))


def crossing_points(catalog, quote):
    base = 0
    for leg in quote.get('routes', ()):
        if leg['mode'] == 'sea':
            origin, points = catalog.coastal_survey.get(leg['id'], (None, ()))
            if points:
                lead = 0
                for mode, duration in logistics_rules.leg_parts(leg, catalog.data['travel_rules']):
                    if mode == 'sea':
                        scale = winter_travel.SPEED_UNIT
                        for when, key in _crossings(points, leg['from'] != origin, lead*scale, duration*scale):
                            if key != leg['from']:
                                yield base+when, key
                        break
                    lead += duration
        base += leg['days']*winter_travel.QUANTA


def rivals(state, owner):
    from .defensive_coalitions import campaigns
    enemies = set()
    def add(a,b):
        if a == owner:
            enemies.add(b)
        if b == owner:
            enemies.add(a)
    for row in state.extension.get('travel', {}).get('marches', ()):
        if row['kind'] == 'attack' and row['status'] == 'outbound':
            add(row['owner'], state.cities[row['target']].owner)
    if getattr(state, 'battle', None):
        add(state.battle['attacker'], state.battle['defender'])
    for attacker, campaign in campaigns(state).items():
        for target, deadline in campaign['targets'].items():
            if deadline <= state.turn:
                add(attacker, target)
    return enemies - {'neutral', owner}


def resting(book):
    for row in reversed(book['refills']):
        if row['tick'] < book['clock_tick']:
            break
        if row['kind'] == 'coast':
            return True
    return False


def _dock(game, state, unit, journey, city, units, tick):
    from . import march_supply, staging_supply, strategic_granary, transport_capacity
    book = journey['supply']
    # Do not load trade goods. Limit a call to three days of basic rations,
    # with a routine stop after a week or an earlier stop for a shortage.
    days = journey['quote']['days']-book['route_days']
    need = (units*(days+2)+march_supply.denominator()-1)//march_supply.denominator()
    cap = (units*3+march_supply.denominator()-1)//march_supply.denominator()
    last = next((row['tick'] for row in reversed(book['refills']) if row['kind']=='coast'), book['start_tick'])
    target = max(need, book['loaded']) if tick-last>=7 else need
    amount = min(cap, target-book['remaining'], march_supply.LIMIT-book['remaining'])
    if amount <= 0:
        return 0
    free, _, _ = staging_supply.refill_budget(game,state,city,None,-1,
        strategic_granary.available(state,city),{})
    amount = min(amount,free)
    if 'cargo' in unit and transport_capacity.enabled(state,'physical_capacity'):
        amount = min(amount, transport_capacity.refill_room(game,state,unit,city.id,cargo_grain=unit['cargo']['grain']))
    if amount <= 0:
        return 0
    march_supply.receive(book, amount, 'coast', city.id, state.turn)
    grain_rotation.load(state, grain_rotation.unit_id(unit), city, amount, 'expedition')
    city.grain -= amount
    return amount


def arrive(game, state, unit, journey, ids, units, before_work, tick):
    from . import historical_campaigns, seismic_field, war_recovery, epidemics
    book = journey['supply']
    end = winter_travel.work(book)
    enemies = None
    for at, key in crossing_points(game.catalog, journey['quote']):
        if not before_work < at <= end or key not in state.cities:
            continue
        city = state.cities[key]
        owner = unit['owner']
        if city.owner == 'neutral':
            continue
        label = game.catalog.map_cities[key]['name']
        if city.owner == owner or historical_campaigns.allied(state, owner, city.owner):
            if (key == journey['quote']['path'][-1] or resting(book)
                    or end >= journey['quote']['days']*winter_travel.QUANTA
                    or epidemics.isolated(state,key)
                    or state.extension['road_disasters']['aftermath'].get(key,{}).get('timers',{}).get('port')):
                continue
            amount = _dock(game,state,unit,journey,city,units,tick)
            if not amount:
                continue
            message = f'沿岸靠泊 {label}，補給 {amount} 糧，休整一日。'
        else:
            if enemies is None:
                enemies = rivals(state, owner)
            if city.owner not in enemies:
                continue
            before = {str(i): state.officers[i].troops for i in ids}
            after = seismic_field.survivors(before,RATE)
            lost = sum(before.values())-sum(after.values())
            if not lost:
                continue
            for i in ids:
                state.officers[i].troops = after[str(i)]
            state.soldiers['lost'] += lost
            war_recovery.record(state,owner,journey['source'],'march',lost)
            book.setdefault('coastal_raids',[]).append(dict(tick=tick, coast=key, after_risks=0,
                                                            before=before,after=after,lost=lost))
            message = f'途經 {label} 沿岸遭襲，損兵 {lost}。'
        if state.player in (owner, city.owner, 'observer'):
            game._note(state, f'{game.catalog.map_cities[journey["source"]]["name"]} → '
                       f'{game.catalog.map_cities[journey["target"]]["name"]} · {message}')


def validate(catalog, book, quote, positions, dynamic):
    """Verify actual crossing and strength. Port ownership can change later."""
    from . import seismic_field
    factor = 1 if dynamic else winter_travel.QUANTA
    points = tuple(crossing_points(catalog,quote))
    seen = set()
    def crossing(tick, city):
        if (type(city) is not str or (tick,city) in seen or tick-1 not in positions or tick not in positions
                or not any(key==city and positions[tick-1]*factor < at <= positions[tick]*factor
                           for at,key in points)):
            raise ValueError('Invalid coastal crossing')
        seen.add((tick,city))
    raids = book.get('coastal_raids', [])
    if type(raids) is not list or ('coastal_raids' in book and not raids):
        raise ValueError('Invalid coastal ledger')
    last = book['start_tick']
    for hit in raids:
        if (type(hit) is not dict or set(hit)!={'tick','coast','after_risks','before','after','lost'}
                or type(hit['tick']) is not int or hit['tick'] < last
                or type(hit['after_risks']) is not int or hit['after_risks']!=0
                or type(hit['before']) is not dict or type(hit['after']) is not dict
                or any(type(n) is not int or n<0 for n in (*hit['before'].values(),*hit['after'].values()))
                or hit['after'] != seismic_field.survivors(hit['before'],RATE)
                or type(hit['lost']) is not int or hit['lost']<=0
                or hit['lost']!=sum(hit['before'].values())-sum(hit['after'].values())):
            raise ValueError('Invalid coastal loss')
        last = hit['tick']
        crossing(last,hit['coast'])
    calls = set()
    for row in book['refills']:
        if row['kind'] != 'coast':
            continue
        tick = row['tick']
        crossing(tick,row['source'])
        day = tick-book['start_tick']-1
        units = book['periods'][day//10]['days'][day%10][0]
        from .grain_units import denominator
        if (row['grain'] > (units*3+denominator()-1)//denominator()
                or row['turn'] != (tick-1)//10+1 or tick in calls or row['source']==quote['path'][-1] or positions[tick]*factor>=quote['days']*winter_travel.QUANTA
                or positions.get(tick+1,positions[tick])!=positions[tick]):
            raise ValueError('Invalid port call')
        calls.add(tick)
