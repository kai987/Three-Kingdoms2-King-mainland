"""Directed commercial quotes. Durations remain rational until the last day."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from heapq import heappush, heappop
from math import ceil
from typing import NamedTuple

from . import (agriculture as ag, diplomacy, dynamic_diplomacy, market_borders,
               regional_hazards, route_hazards, route_network)

MAX_DAYS = 180
MAX_COST = 240

# Common exact units for surveyed distances, river speeds and seasonal winds.
# An unusual speed can still contribute a fractional tick. Never round a leg.
DAY_UNITS = 63_000 * 11 * 4
FEE_UNITS = 10_000


def _units(value, scale):
    divisor = value.denominator
    if scale % divisor:
        return value * scale
    return value.numerator * (scale // divisor)


class Leg(NamedTuple):
    key: str
    source: str
    target: str
    mode: str
    days: F
    mileage: F
    booking: int


class Network(NamedTuple):
    buyer: str
    inbound: dict
    edges: dict
    transit: set
    conflicts: set
    refusals: dict
    profile: str = "cattle"


@lru_cache(maxsize=8192)
def _metrics(land, river, sea, bridge, transfer, inland, segments):
    land,river,sea = (F(str(x)) for x in (land,river,sea))
    days = land/15 + sea/70 + bridge + transfer + inland
    for km,speed in segments:
        days += F(str(km))/F(str(speed))
    return days,land/100+river/200+sea*3/1000


def leg(game,r,a,b):
    speeds = game.catalog.data['travel_rules']['river_speeds']
    parts = tuple((p['distance_km'],speeds[p['speed_key']][
        'downstream' if p['downstream_from']==a else 'upstream']) for p in r.get('river_segments',()))
    inland = r.get('inland_days',[0,0])[int(a==r['to'])] if r['mode']=='sea' else 0
    days,fee = _metrics(r['land_km'],r.get('river_km',0),r['sea_km'],
                        r['bridge_days'],r['transfer_days'],inland,parts)
    return Leg(r['id'],a,b,r['mode'],days,fee,0 if r['mode']=='land' else 2)


def network(game,state,buyer):
    from .strategy import blocked_ports
    from .historical_campaigns import historical_allied
    memo = ag.batch_cache(game,state)
    if ('graph',buyer) in memo:
        return memo['graph',buyer]
    if 'physical' not in memo:
        active,conflicts = diplomacy.active_conflicts(state)
        unsafe = {k for _,k in active}
        if state.battle:
            unsafe.add(state.battle['target'])
            conflicts.add((state.battle['attacker'],state.battle['defender']))
        ports = {route for _,route in blocked_ports(state)}
        storms = frozenset(k for k, hit in regional_hazards.current(state).items() if hit.get('typhoon'))
        known = game._known_routes(state)
        phase = getattr(game, '_ai_routes', None)
        # Same immutable dated atlas during one AI transaction. A battle,
        # port closure, storm, city change or new route invalidates the map.
        # Never put conflicts, customs privileges or buyer rights here.
        cache = phase[1] if phase and phase[0] is game.catalog.data else {}
        signature = (frozenset(unsafe), frozenset(ports), storms, frozenset(state.cities))
        physical = cache.get('commercial_routes')
        if physical is None or physical[0] is not known or physical[1] != signature:
            routes, closed, data = _physical_routes(game, state, known, unsafe, ports, storms)
            cache['commercial_routes'] = known, signature, routes, closed, data
        else:
            _, _, routes, closed, data = physical
        memo['route_data'] = data
        memo['physical'] = (routes,closed,conflicts)
    routes,closed,conflicts = memo['physical']
    transit = {buyer}
    for other in {c.owner for c in state.cities.values()} - {buyer,'neutral'}:
        if (buyer,other) not in conflicts and (other,buyer) not in conflicts and (
                dynamic_diplomacy.remaining(state,'commerce',buyer,other) or diplomacy.allied(state,buyer,other) or historical_allied(state,buyer,other)):
            transit.add(other)
    denied = route_network.denied(game,state,buyer,permitted=frozenset(transit|{'neutral'}))
    # The physical graph lives only for this read batch. Buyers with the
    # same closures share immutable inbound lists but keep separate rights.
    key = ('cattle_inbound', denied)
    if key in memo:
        incoming, edges, refusals = memo[key]
    else:
        incoming, edges, refusals = _filter_graph(routes, closed, denied)
        memo[key] = incoming, edges, refusals
    result = Network(buyer,incoming,edges,transit,conflicts,refusals)
    memo['graph',buyer] = result
    return result


def _physical_routes(game, state, known, unsafe, ports, storms):
    routes,closed = [],{}
    data = {}
    trial=game.catalog.data.get('historic_roads')
    for r in known:
        if trial and r['id']=='yinping:shujun:land':
            closed[r['id']]='passage'
            continue
        a,b = r['from'],r['to']
        if a not in state.cities or b not in state.cities:
            continue
        reason = ('battle' if a in unsafe or b in unsafe else 'blockade' if r['id'] in ports
                  else 'storm' if r['mode']!='land' and (a in storms or b in storms) else '')
        if reason:
            closed[r['id']] = reason
            continue
        data[r['id']] = r
        for x,y in ((a,b),(b,a)):
            if route_hazards._python_route_allowed(game.catalog.data,r,x,y):
                routes.append(leg(game,r,x,y))
    return routes, closed, data


def _filter_graph(routes, closed, denied):
    incoming,edges,refusals = defaultdict(list),{},dict(closed)
    for edge in routes:
        if edge.key in denied:
            refusals[edge.key]='passage'
        else:
            incoming[edge.target].append(edge)
            edges[edge.source,edge.key] = edge
    return incoming, edges, refusals


def excluded(game,state,city):
    """Explain denied direct approaches, grouped once per buyer for the entire city panel."""
    memo = ag.batch_cache(game,state)
    key = ('refused',city.owner)
    if key not in memo:
        graph = network(game,state,city.owner)
        records = defaultdict(list)
        names = game.catalog.map_cities
        controls = game.catalog.data.get('transit_control',{})
        for r in route_network.variants(game.catalog.data['travel_routes']):
            reason = graph.refusals.get(r['id'])
            if not reason:
                continue
            for a,b in ((r['from'],r['to']),(r['to'],r['from'])):
                if (b not in state.cities or state.cities[b].owner!=city.owner or
                        a not in ag.OX_DISTRICTS or a not in state.cities or
                        state.cities[a].owner in ('neutral',city.owner) or
                        not route_hazards._python_route_allowed(game.catalog.data,r,a,b)):
                    continue
                via = [names[k]['name'] for k in controls.get(r['id'],[])[2:] if k in state.cities
                       and state.cities[k].owner not in graph.transit|{'neutral'}] if reason=='passage' else []
                records[b].append(dict(name=names[a]['name'],mode=r['mode'],reason=reason,via=via))
        memo[key] = records
    return memo[key].get(city.id,[])


def terms(state,buyer,seller,graph):
    if (seller in ('neutral',buyer) or (seller,buyer) in graph.conflicts or
            (buyer,seller) in graph.conflicts):
        return None
    if dynamic_diplomacy.remaining(state,'commerce',buyer,seller):
        return 'commerce',12
    score = diplomacy.effective_relation(state,buyer,seller)
    if diplomacy.allied(state,buyer,seller) or score>=diplomacy.friendly(state):
        return 'friendly',15
    return ('normal',18) if score>=diplomacy.NORMAL else None


def shared(game,edge):
    data = game.catalog.data
    if edge.mode!='land':
        return False
    pair=tuple(sorted((edge.source,edge.target)))
    if data.get('diannong_seats'):
        from .diannong import BORDERS
        if pair in BORDERS:
            return True
    return pair in data.get('additional_market_borders',()) or market_borders.adjacent(
        data['start_year']*100+data['start_month'],*pair)


def privileged(state,edge):
    market = state.extension[ag.FIELD]['freight']['markets'].get(edge.key)
    return bool(market and edge.mode=='land' and all(state.cities[k].owner==v for k,v in market.items()))


def search(game,state,target,graph):
    """Reverse Pareto frontier. Compare day, mileage and bookings independently.

    The first (seller) edge can carry a customs concession. Retain all
    nondominated downstream tails before pricing that first edge.
    """
    memo = ag.batch_cache(game,state)
    key = ('tails',graph.buyer,graph.profile,target)
    if key in memo:
        return memo[key]
    max_days, max_fee = MAX_DAYS * DAY_UNITS, MAX_COST * FEE_UNITS
    pending = [(0,0,0,target,())]
    seen = defaultdict(list)
    result = defaultdict(list)
    while pending:
        days,fee,fixed,node,tail = heappop(pending)
        if any(d<=days and f<=fee and b<=fixed for d,f,b in seen[node]):
            continue
        seen[node].append((days,fee,fixed))
        for edge in graph.inbound.get(node,()):
            origin = edge.source
            if origin==target or any(x.source==origin for x in tail):
                continue
            d = days + _units(edge.days, DAY_UNITS)
            if d > max_days:
                continue
            f = fee + _units(edge.mileage, FEE_UNITS)
            b = fixed + edge.booking
            if f + b * FEE_UNITS > max_fee:
                continue
            path = (edge,)+tail
            result[origin].append(path)
            if state.cities[origin].owner in graph.transit:
                heappush(pending,(d,f,b,origin,path))
    memo[key] = result
    return result


def cost(path,amount,market):
    # Same exact ticks as search(). Only the total may round up, including
    # unusual speeds represented by fractional ticks and half cargo units.
    days = mileage = booking = 0
    for edge in path:
        days += _units(edge.days, DAY_UNITS)
        mileage += _units(edge.mileage, FEE_UNITS)
        booking += edge.booking
    fee = -(-mileage*amount // FEE_UNITS) + booking + int(not market)
    return -(-days // DAY_UNITS) + (1 if market else 2), fee


def schedule(path,market):
    elapsed = F(1 if market else 2)
    steps = []
    for edge in path:
        elapsed += edge.days
        steps.append(dict(route=edge.key,city=edge.target,until=ceil(elapsed),mode=edge.mode))
    return steps


def best(state,paths,amount):
    options = []
    for path in paths:
        market = privileged(state,path[0])
        days,fee = cost(path,amount,market)
        if days<=MAX_DAYS and fee<=MAX_COST:
            options.append((fee,days,path,market))
    if not options:
        return []
    cheap = min(options)
    fast = min(options,key=lambda o:(o[1],o[0],o[2]))
    return [cheap] if cheap==fast else [cheap,fast]


def offers(game,state,city,shortage,automatic):
    from . import cattle_market as cm, industry, workforce
    p = industry.pool(state)
    batch = workforce.index(state, p)
    graph = network(game,state,city.owner)
    bids = []
    for key,paths in search(game,state,city.id,graph).items():
        seller = state.cities[key]
        if (key not in ag.OX_DISTRICTS or not ag.uses_oxen(key) or
                automatic and seller.owner == state.player):
            continue
        price = terms(state,city.owner,seller.owner,graph)
        if not price:
            continue
        label,unit = price
        stock = cm.remaining(state,key)
        limit = min(shortage,stock,diplomacy.gift_space(game,state,seller,'gold')//unit)
        if batch:
            limit = min(limit, max(0, (workforce.free(state, p, key, batch)-4)//2))
        for amount in ([shortage] if automatic and limit>=shortage else
                       [] if automatic else range(1,limit+1)):
            for fee,days,path,market in best(state,paths,amount):
                steps = schedule(path,market)
                bids.append(dict(source=key,seller=seller.owner,unit=unit,terms=label,stock=stock,
                                 limit=limit,amount=amount,fee=fee,total=unit*amount+fee,days=days,
                                 turns=ceil(days/10),market=market,hops=len(path),legs=steps))
    return sorted(bids,key=lambda b:(-b['amount'],b['total'],b['days'],b['source']))


def markets(game,state,city):
    graph = network(game,state,city.owner)
    rows = []
    for edge in graph.inbound.get(city.id,()):
        other = state.cities[edge.source]
        if not shared(game,edge) or not terms(state,city.owner,other.owner,graph):
            continue
        rows.append(dict(source=other.id,seller=other.owner,route=edge.key,open=privileged(state,edge)))
    return rows
