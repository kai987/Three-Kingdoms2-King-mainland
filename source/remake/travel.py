"""Geographic route estimates and ten-day queues for travel-enabled catalogs.

Speeds, detours and the30-day month are authorial game rules. Compiled curves
use geographic endpoint calibration, never a global screen-pixel scale.
An on-road force retains its home roster slot,
but is excluded from defense, recruitment, allocation and subsequent orders.
"""
from . import grain_rotation
from contextlib import contextmanager
from contextvars import ContextVar
from heapq import heappop, heappush
from itertools import count
from math import asin, ceil, cos, radians, sin, sqrt
from . import seismic_field, terrain_march
from .restore_routes import departure_quote
from . import public_granary
from . import ai_core, logistics, road_disasters, route_network, transport_infrastructure
from .errors import GameError
from . import command_books, historical_campaigns, logistics_rules, observer, runan_campaign, southern_mission
from . import route_observation, winter_travel, winter_weather
from .officers import (OFFICER_TROOP_CAP, integer, select_deployment, transfer_officers,
                       ref_sort_key, deserialize_officer_ref)


def kilometers(a, b):
    lon1, lat1, lon2, lat2 = map(radians, (*a, *b))
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 6371.009 * 2 * asin(min(1, sqrt(h)))


def build_routes(data, spec):
    coords = data['city_coordinates']
    terrains = {c['id']: c['terrain'] for c in data['cities']}
    sea = {frozenset((r['from'], r['to'])) for r in spec['existing_sea']}
    extra = {frozenset((r['from'], r['to'])): r for r in spec['connections']}
    result = []
    for a, b in data['links']:
        pair = frozenset((a, b))
        custom = extra.get(pair)
        # Existing over-sea links must never acquire a fictitious land option.
        if pair not in sea and not (custom and custom.get('sea_only')):
            terrain = 'mountain' if 'mountain' in (terrains[a], terrains[b]) else 'plain'
            if custom and custom.get('terrain'): terrain = custom['terrain']
            distance = round(kilometers(coords[a], coords[b]) * spec['rules']['detours'][terrain], 1)
            result.append(dict(id=f'{a}:{b}:land', **{'from': a, 'to': b}, mode='land', terrain=terrain,
                distance_km=distance, land_km=distance, sea_km=0, days=max(1, ceil(distance/spec['rules']['speeds'][terrain]))))
        if pair in sea or custom and custom['mode'] == 'sea':
            coastal = custom if custom and custom['mode']=='sea' else next(r for r in spec['existing_sea'] if {r['from'],r['to']}=={a,b})
            waypoints = coastal['geo']
            if coastal['from'] != a: waypoints = list(reversed(waypoints))
            land = round((kilometers(coords[a],waypoints[0])+kilometers(waypoints[-1],coords[b]))*spec['rules']['detours']['plain'],1)
            water = round(sum(kilometers(x,y) for x,y in zip(waypoints,waypoints[1:])),1)
            distance = round(land+water,1)
            days = max(1, ceil(land/spec['rules']['speeds']['plain'])+ceil(water/spec['rules']['speeds']['sea'])+spec['rules']['embark_days'])
            result.append(dict(id=f'{a}:{b}:sea', **{'from': a, 'to': b}, mode='sea', terrain='sea',
                               distance_km=distance, land_km=land, sea_km=water, days=days))
    return result


_roster_read = ContextVar('marching_personnel_read', default=None)


@contextmanager
def reading_marches(game, state):
    """One synchronous quote or view, ending before any command can alter a roster."""
    previous = _roster_read.get()
    if previous is not None and previous[0] is game and previous[1] is state:
        yield
        return
    token = _roster_read.set([game, state, None])
    try:
        yield
    finally:
        _roster_read.reset(token)


class TravelCampaign:
    def _process_march_supply(self, state, through_turn=None):
        from .march_supply import process_march_supply
        return process_march_supply(self,state, through_turn)

    def _march_ids(self, state):
        scope = _roster_read.get()
        shared = scope is not None and scope[0] is self and scope[1] is state
        if shared and scope[2] is not None:
            return scope[2].copy()
        from . import battle_reinforcements, diplomacy_envoys
        ids = {i for r in state.extension.get('travel', {}).get('marches', []) for i in r['officers']}
        if visit := state.extension.get(runan_campaign.AUDIENCE):
            ids.add(visit['officer'])
        if 'logistics' in state.extension:
            ids.update(logistics.marching_ids(state))
        if 'transport_infrastructure' in state.extension:
            ids.update(transport_infrastructure.marching_ids(state))
        ids.update(battle_reinforcements.marching_ids(state))
        ids.update(diplomacy_envoys.busy(state))
        if shared:
            scope[2] = ids.copy()
        return ids

    def _travel_modes(self):
        from .historic_roads import CHOICES
        extra = tuple(CHOICES) if self.catalog.data.get('historic_roads') else ()
        return extra + ('fastest','land','river','sea','special','explore','minimum_grain')

    def _known_routes(self, state, *, include_interrupted=False):
        routes = self.catalog.data['travel_routes']
        if state is None:
            return route_network.effective(routes)
        blocked = frozenset() if include_interrupted else road_disasters.blocked(state)
        discovered = frozenset(state.extension['travel']['discovered'])
        year = getattr(state, 'year', None)
        phase = getattr(self, '_ai_routes', None)
        # Safe logistics quotes use a copied catalog with a filtered road graph.
        cache = phase[1] if phase is not None and phase[0] is self.catalog.data else None
        ice=state.extension.get(winter_weather.POOL,{}).get('ice',{})
        frozen = () if winter_travel.ice_free_window(self, state) else frozenset(
            key for key, row in ice.items() if row['state'] == 3)
        if cache is not None:
            key = (year, state.month, frozenset(state.cities), discovered)
            if frozen:
                key+= (frozen,)
            if blocked:
                key += ('road_disasters', blocked)
            if key in cache:
                return cache[key]
        active = route_network.effective(
            routes + [row for row in self.catalog.data.get('exploration_routes', []) if row['id'] in discovered],
            state.cities, year, state.month, blocked=blocked)
        if frozen:
            active = [r for r in active if r['mode']=='land' or frozen.isdisjoint(winter_weather.water_keys(r))]
        if cache is not None:
            cache[key] = active
        return active

    def _exploration_route(self, source, target):
        coastal = set(self.catalog.data['travel_hazards']['coastal_cities'])
        if source == target or source not in coastal or target not in coastal:
            return None
        return next((row for row in self.catalog.data.get('exploration_routes', [])
                     if {row['from'],row['to']} == {source,target}), None)

    @staticmethod
    def _quote(path, legs):
        days = sum(row['days'] for row in legs)
        distance = round(sum(row['distance_km'] for row in legs),1)
        # Browser JSON.stringify writes integral numbers without a .0 suffix;
        # Current save checksums must survive browser download/upload roundtrips.
        if type(distance) is float and distance.is_integer():
            distance = int(distance)
        return dict(path=path,routes=legs,days=days,months=max(1,ceil(days/30)),turns=max(1,ceil(days/10)),
                    distance_km=distance,
                    grain_per_officer=5*len(legs),modes=sorted({row['mode'] for row in legs}))

    def _travel_path(self, state, source, target, owner, mode='fastest', *, adjacent=False,
                     officers=(),cargo=0,reserves=0,army=True,stores=None):
        from .transfer_supply import MINIMUM_GRAIN, minimum_grain
        train = terrain_march.extra_train(state, officers, stores) if army and adjacent else 0
        profile = terrain_march.column(state, officers, train, reserves) if army else None
        if mode==MINIMUM_GRAIN:
            return minimum_grain(self,state,source,target,owner,officers,adjacent=adjacent,
                                 cargo=cargo,reserves=reserves,profile=profile)
        from .march_core import enabled, invoke, state_input
        if enabled() and profile is None and not winter_weather.movement(state) and not self.catalog.data.get('historic_roads'):
            if mode not in self._travel_modes():
                raise GameError('请选择有效的行军路线。')
            permitted = historical_campaigns.transit_owners(state, owner)
            denied = route_network.denied(self, state, owner, attacks=adjacent, permitted=permitted)
            return invoke('path', data=self.catalog.data, **state_input(state, owner, denied=denied, permitted=permitted),
                          source=source, target=target, owner=owner, mode=mode,
                          adjacent=adjacent)
        return self._python_travel_path(state, source, target, owner, mode, adjacent=adjacent, profile=profile)

    def _python_route_graph(self, state, *, scoped=None, batch_supply=False, denied=frozenset(), profile=None):
        from .route_hazards import evaluate_leg, route_allowed
        routes = self._known_routes(state)
        winter = winter_weather.movement(state)
        phase = getattr(self, '_ai_routes', None)
        if denied:
            cache = phase[1] if phase is not None and phase[0] is self.catalog.data else {}
            key = 'permitted_routes', id(routes), denied
            if key not in cache:
                cache[key] = [r for r in routes if r['id'] not in denied]
            routes = cache[key]
        if phase is not None and phase[0] is self.catalog.data:
            conditions = None
            if winter:
                pool = state.extension[winter_weather.POOL]
                conditions = (pool['tick'], pool['stage'],
                              tuple((k, r['depth'], r['severity']) for k, r in pool['regions'].items()),
                              tuple((k, r['state']) for k, r in pool['ice'].items()))
            # Permissions select the adjacency list only. All filtered lists in
            # this immutable catalog use the same physical directed legs.
            calendar = (state.month, conditions)
            adjoining = phase[1].setdefault(('physical_graph', id(routes), calendar), {})
            directions = phase[1].setdefault(('physical_costs', calendar), {})
        else:
            directions, adjoining = scoped if scoped is not None else ({}, {})

        # Filtered logistics graphs reference the same immutable catalog roads.
        # Cross the native/WASM boundary once for their directed, dated legs.
        batch = getattr(self, '_supply_search', None)
        def warm_graph():
            dated = batch['legs'].setdefault(state.month, {})
            missing = [r for r in routes if id(r) not in dated]
            if missing:
                ai_core.price_roads(batch, missing, state.month, dated)
            adjoining['dated_legs'] = dated
            return dated

        if batch_supply and batch is not None and 'dated_legs' not in adjoining and ai_core.enabled():
            warm_graph()
        dated = adjoining.get('dated_legs')
        # Filtered transport graphs retain the catalog's raw leg identities.
        # Share only directed base quotes. Weather-adjusted time, eligibility,
        # adjacency and path search still belong to the selected graph.
        shared = batch.setdefault('base_legs', {}) if batch is not None else None
        # The terrain search asks for only a few directions on some graphs.
        # Resolve direction and base cost together, without pricing every road.
        # Fuse access and costing on sparse unprofiled reads, too. The
        # verified browser catalog can address these by index alone.
        native_leg = shared is not None and ai_core.enabled()

        def prepared(raw, origin, destination):
            nonlocal dated
            edge = raw['id'], origin, destination, profile
            if edge not in directions:
                data = self.catalog.data
                # Reuse dated physical costs from a supply graph even
                # across filters. Avoid pricing the whole atlas on sparse reads.
                prices = dated
                if prices is None and native_leg:
                    prices = batch['legs'].get(state.month)
                    # Start sparse. After several distinct directed reads a
                    # single batch amortizes the bridge over subsequent armies.
                    if len(directions) >= 8 and (prices is None or id(raw) not in prices):
                        prices = dated = warm_graph()
                if prices is not None and id(raw) in prices:
                    leg = prices[id(raw)][origin]
                else:
                    key = id(raw), origin, destination, state.month
                    cached = shared.get(key) if shared is not None else None
                    if cached is not None and cached[0] is raw:
                        leg = cached[1]
                    else:
                        if native_leg:
                            leg, = ai_core.invoke('restore_route_legs', data=batch['catalog'], routes=[raw],
                                                  checks=[(0, origin, destination, state.month)])
                        else:
                            leg = (evaluate_leg(data, raw, origin, destination, state.month)
                                   if route_allowed(data, raw, origin, destination) else None)
                        if shared is not None:
                            shared[key] = raw, leg
                if profile is not None:
                    leg = terrain_march.price(data, raw, leg, state.month, profile)
                duration = (winter_travel.time_rank(self, state, leg) if winter else leg['days']) if leg else None
                directions[edge] = leg, duration
            return directions[edge]

        return routes, adjoining, prepared

    @staticmethod
    def _neighbors_by_origin(routes, adjoining, mode):
        """Preserve catalog order, including parallel links and direction checks."""
        if mode not in adjoining:
            neighbors = {}
            for route in routes:
                if mode == 'land' and route['mode'] != 'land':
                    continue
                for endpoint in (route['from'], route['to']):
                    neighbors.setdefault(endpoint, []).append(route)
            adjoining[mode] = neighbors
        return adjoining[mode]

    def _python_travel_path(self, state, source, target, owner, mode='fastest', *, adjacent=False, profile=None):
        if mode not in self._travel_modes():
            raise GameError('请选择有效的行军路线。')
        if source == target or source not in state.cities or target not in state.cities:
            return None
        if not adjacent and state.cities[target].owner != owner:
            return None
        # Direct attacks only test the physical legs joining this pair. Keep
        # permissions out of the shared adjacency and current on every quote.
        direct = adjacent and mode in ('fastest', 'land')
        # River and sea also select one leg, but break ties by route ID.
        direct_water = adjacent and mode in ('river', 'sea')
        denied = (frozenset() if direct or direct_water
                  else route_network.denied(self, state, owner, attacks=adjacent))
        graph = self._python_route_graph(state, denied=denied, profile=profile)
        from .historic_roads import CHOICES
        if mode in CHOICES:
            routes, _, prepared = graph
            raw = next((r for r in routes if r['id']==CHOICES[mode] and
                        {r['from'],r['to']}=={source,target}), None)
            if raw is None:
                return None
            leg,_ = prepared(raw,source,target)
            return self._quote([source,target],[leg]) if leg else None
        if direct or mode in ('river','sea','special','explore'):
            routes, adjoining, prepared = graph
            # A phase's dated adjacency is already shared with fastest-path
            # searches. A one-off player query can simply scan its own graph.
            if getattr(self, '_ai_routes', None) is not None:
                routes = self._neighbors_by_origin(routes, adjoining, 'fastest').get(source, ())
            if direct or direct_water:
                candidates = [row for row in routes if (mode == 'fastest' or row['mode'] == mode)
                              and (row['from'], row['to']) in ((source, target), (target, source))
                              and not route_network.attack_denied(self, state, owner, row['id'])]
            elif mode == 'explore':
                raw = self._exploration_route(source,target)
                if raw is None or raw['id'] in denied or raw['id'] in road_disasters.blocked(state) or any(row['mode']=='sea' and {row['from'],row['to']}=={source,target}
                                      for row in routes):
                    return None
                candidates = [raw]
            else:
                candidates = [row for row in routes if {row['from'],row['to']}=={source,target}
                              and (row['mode']==mode if mode in ('river','sea') else row.get('special') in ('yinping','ziwu'))]
                # The current Yinping route is identified by its endpoint pair.
                if mode == 'special':
                    candidates += [row for row in routes if row not in candidates
                                   and {row['from'],row['to']}=={source,target}
                                   and {source,target}=={'yinping','shujun'} and row['mode']=='land']
            legs=[]
            for raw in candidates:
                leg,days=prepared(raw,source,target)
                if leg is not None:
                    legs.append((leg,days))
            if not legs:
                return None
            # Fastest and land use catalog order for an exact tie, as in _walk_paths.
            leg, _ = min(legs, key=lambda item: (item[1], item[0]['distance_km'],
                                                  '' if direct else item[0]['id']))
            return self._quote([source,target],[leg])
        allowed = None if adjacent else {}
        return self._python_path_search(state, graph, source, {target}, owner, mode, allowed).get(target)

    def _python_supply_paths(self, state, owner, pairs, *, prepared_directions=None):
        """One search per origin and mode over a snapshot scoped to this read."""
        pairs = tuple(pairs)
        targets = {}
        for source, target in pairs:
            if (source != target and source in state.cities and target in state.cities
                    and state.cities[target].owner == owner):
                targets.setdefault(source, set()).add(target)
        # Unfiltered AI batches can share weather-adjusted legs and adjacency
        # within the current route phase. Access and paths are still per query.
        scoped = None if prepared_directions is None else (prepared_directions, {})
        permitted = historical_campaigns.transit_owners(state, owner)
        graph = self._python_route_graph(state, scoped=scoped, batch_supply=len(targets) > 1,
                                         denied=route_network.denied(self, state, owner, permitted=permitted))
        allowed = {}
        if getattr(self, '_supply_search', None) is not None:
            # Only settled physical paths survive successive queries. Territory
            # and alliances are checked again before selecting a search tree.
            access = frozenset(k for k, c in state.cities.items() if c.owner in permitted)
            # Keep suspended searches outside the graph they iterate, so
            # releasing the turn also releases every frontier immediately.
            namespace = graph[1].setdefault('supply_tree_key', object())
            trees = self._supply_search['trees'].setdefault((namespace, access), {})
            if (ai_core.enabled() and len(access) <= 512 and len(graph[0]) <= 4096
                    and targets.keys() <= access
                    and ('forest' in trees or len(targets) > 1)):
                answers = self._native_supply_quotes(trees, graph, access, targets, state, owner)
            else:
                answers = {(source, mode): self._supply_tree_quotes(trees, graph, access, source, cities, mode)
                           for source, cities in targets.items() for mode in ('land', 'fastest')}
        else:
            answers = {(source, mode): self._python_path_search(state, graph, source, cities, owner, mode, allowed)
                       for source, cities in targets.items() for mode in ('land', 'fastest')}
        return {f'{source}:{target}:{mode}': answers.get((source, mode), {}).get(target)
                for source, target in pairs for mode in ('land', 'fastest')}

    def _native_supply_quotes(self, trees, graph, access, targets, state, owner):
        if 'forest' not in trees:
            cities = sorted(access)  # heap ties in the scalar search use the city id
            indices = {city: i for i, city in enumerate(cities)}
            routes, _, prepare = graph
            edges, legs = [], []
            for raw in routes:
                a, b = raw['from'], raw['to']
                if a not in access or b not in access:
                    continue
                for origin, dest in ((a, b), (b, a)):
                    leg, duration = prepare(raw, origin, dest)
                    if leg is not None:
                        edges.append((indices[origin], indices[dest], duration, leg['distance_km'], raw['mode'] == 'land'))
                        legs.append(leg)
            trees['forest'] = indices, edges, legs, {}, {}
        indices, edges, legs, parents, quotes = trees['forest']
        origins = [src for src in targets if src not in parents]
        if origins:
            if not parents:
                origins = sorted(set(origins) | {src for src in access if state.cities[src].owner == owner})
            rows = ai_core.invoke('supply_forest', nodes=len(indices), edges=edges, compact=True,
                                  sources=[indices[src] for src in origins])
            for origin, modes in zip(origins, rows, strict=True):
                trees_by_mode = [{edges[e][1]: e for e in row} for row in modes]
                parents[origin] = trees_by_mode[0], trees_by_mode[-1]
        answers = {}
        for source, cities in targets.items():
            for index, mode in enumerate(('land', 'fastest')):
                pred = parents[source][index]
                selected = answers[source, mode] = {}
                for city in cities:
                    if indices[city] not in pred:
                        continue
                    key = source, city, mode
                    if key not in quotes:
                        # Both modes can select the same physical path.
                        # Share only identical directed edges all the way to
                        # the origin, preserving ties and parallel waterways.
                        land = parents[source][0]
                        same = index == 1 and (source, city, 'land') in quotes
                        here, reverse = city, []
                        while here != source:
                            node = indices[here]
                            edge = pred[node]
                            same = same and land.get(node) == edge
                            leg = legs[edge]
                            reverse.append(leg)
                            here = leg['from']
                        if same:
                            quotes[key] = quotes[source, city, 'land']
                        else:
                            path_legs = reverse[::-1]
                            quotes[key] = self._quote([source] + [leg['to'] for leg in path_legs], path_legs)
                    row = quotes[key]
                    selected[city] = dict(row, path=row['path'].copy(), routes=row['routes'].copy(), modes=row['modes'].copy())
        return answers

    def _supply_tree_quotes(self, trees, graph, access, source, targets, mode):
        key = source, mode
        if key not in trees:
            edges = trees.setdefault(('edges', mode), {})
            trees[key] = {}, self._walk_paths(graph, source, mode, access.__contains__, edges=edges)
        reached, walk = trees[key]
        missing = targets.difference(reached)
        if missing:
            for ident, path, legs in walk:
                reached[ident] = path, legs, None
                missing.discard(ident)
                if not missing:
                    break
        answers = {}
        for ident in targets:
            if ident in reached:
                path, legs, quote = reached[ident]
                if quote is None:
                    quote = self._quote(path, legs)
                    reached[ident] = path, legs, quote
                answers[ident] = dict(quote, path=path.copy(), routes=legs.copy(), modes=quote['modes'].copy())
        return answers

    def _python_path_search(self, state, graph, source, targets, owner, mode, allowed):
        def accessible(key):
            if key not in state.cities:
                return False
            if allowed is None:
                return key in targets
            occupant = state.cities[key].owner
            if occupant not in allowed:
                allowed[occupant] = historical_campaigns.transit_allowed(state, owner, occupant)
            return allowed[occupant]
        answers = {}
        for here, path, legs in self._walk_paths(graph, source, mode, accessible, adjacent=allowed is None):
            if here in targets:
                answers[here] = self._quote(path, legs)
                if len(answers) == len(targets):
                    break
        return answers

    def _walk_paths(self, graph, source, mode, accessible, *, adjacent=False, edges=None):
        """Yield settled shortest paths in the historical heap tie order."""
        routes, adjoining, prepared = graph
        neighbors = self._neighbors_by_origin(routes, adjoining, mode)

        def outgoing(here):
            for raw in neighbors.get(here, ()):
                nxt = raw['to'] if here == raw['from'] else raw['from']
                # An origin-specific search cannot improve a settled vertex.
                # Shared adjacency, however, must retain it for other origins.
                if (edges is not None or nxt not in seen) and accessible(nxt):
                    leg, duration = prepared(raw, here, nxt)
                    if leg is not None:
                        yield nxt, leg, duration

        serial = count()
        queue = [(0,0,source,next(serial),[source],[])]
        seen = set()
        best = {}
        while queue:
            days,distance,here,_,path,legs = heappop(queue)
            if here in seen:
                continue
            seen.add(here)
            if legs:
                yield here, path, legs
                if adjacent:
                    continue
            if edges is not None:
                if here not in edges:
                    edges[here] = tuple(outgoing(here))
                outgoing_edges = edges[here]
            else:
                outgoing_edges = outgoing(here)
            for nxt, leg, duration in outgoing_edges:
                if nxt in seen:
                    continue
                score = days+duration, distance+leg['distance_km']
                previous = best.get(nxt)
                if previous is None or score < previous:
                    best[nxt] = score
                    heappush(queue,(*score,nxt,next(serial),path+[nxt],legs+[leg]))

    def _march_risks(self, quote, rng=None):
        """One storm for the complete voyage, fixed valley hazards per leg."""
        result = []
        storm = None
        for index,leg in enumerate(quote['routes']):
            hazard = leg.get('hazard')
            if not hazard:
                continue
            if hazard['kind']=='monsoon_storm' and storm is not None:
                storm['legs'].append(index)
                continue
            if hazard['kind']=='monsoon_storm':
                low,high = hazard['loss_percent_min'],hazard['loss_percent_max']
                # Read-only previews never supply rng or select a loss roll.
                numerator = None if rng is None else 100-(low+rng.next()%(high-low+1))
                denominator = 100
            else:
                numerator = hazard['survival_numerator']
                denominator = hazard['survival_denominator']
            risk = dict(legs=[index],kind=hazard['kind'],survival_numerator=numerator,
                        survival_denominator=denominator,applied=False,before={},after={},lost=0)
            result.append(risk)
            if hazard['kind']=='monsoon_storm':
                storm = risk
        return result

    def _apply_march_risks(self, state, row):
        from .route_hazards import allocate_survivors
        ids = sorted(row['officers'], key=ref_sort_key)
        for risk in row['risks']:
            if risk['applied']:
                continue
            before = [state.officers[i].troops for i in ids]
            after = allocate_survivors(before,risk['survival_numerator'],risk['survival_denominator'])
            risk.update(applied=True,before={str(i):n for i,n in zip(ids,before)},
                        after={str(i):n for i,n in zip(ids,after)},lost=sum(before)-sum(after))
            for ident,troops in zip(ids,after):
                state.officers[ident].troops = troops
            state.soldiers['lost'] += risk['lost']
            if risk['lost']:
                from . import war_recovery
                war_recovery.record(state,row['owner'],row['source'],'march',risk['lost'])
            label = row['quote']['routes'][risk['legs'][0]]['hazard']['label']
            self._note(state,f'行军{row["id"]}遭遇{label}，全程兵员由{sum(before)}减至{sum(after)}，伤亡{risk["lost"]}；减员只结算一次。')
            if row['owner']==state.player:
                self._emit_event(state,'march_weather',person_ids=[state.officers[i].person_id for i in ids[:1]],
                    city_ids=[row['source'],row['target']],factions=[row['owner']],
                    details=dict(march_id=row['id'],lost=risk['lost'],risks=[dict(kind=risk['kind'],
                    loss_percent=100*(risk['survival_denominator']-risk['survival_numerator'])//risk['survival_denominator'])]))
        return sum(state.officers[i].troops for i in ids)>0

    def _discover_march_route(self, state, row):
        if row['mode']!='explore':
            return
        route_id = row['quote']['routes'][0]['id']
        discovered = state.extension['travel']['discovered']
        if route_id not in discovered:
            discovered.append(route_id)
            source,target = (self.catalog.map_cities[row[k]]['name'] for k in ('source','target'))
            self._note(state,f'探索航行成功抵达{target}，发现{source}—{target}海路，现已显示在地图上。')
            self._emit_event(state,'route_discovered',city_ids=[row['source'],row['target']],
                factions=[row['owner']],details={'from':row['source'],'to':row['target']},audience='world')

    @staticmethod
    def _attack_members(state, row):
        return [ident for ident in row['officers']
                if state.officers[ident].troops > 0 and state.officers[ident].health > 0]

    def _allied_attack_rows(self, state, target, owner):
        if target.owner in ('neutral', owner) or historical_campaigns.attack_blocked(state, owner, target.owner):
            return []
        columns = [row for row in state.extension['travel']['marches']
                   if row['kind'] == 'attack' and row['target'] == target.id
                   and not row['supply']['retreat_requested']
                   and state.cities[row['source']].owner == row['owner']
                   and self._attack_members(state, row)]
        allies = [row for row in columns if row['owner'] not in (owner, target.owner)
                  and historical_campaigns.allied(state, owner, row['owner'])
                  and not historical_campaigns.attack_blocked(state, row['owner'], target.owner)]
        if not allies:
            return []
        partner = min(allies, key=lambda row: row['id'])['owner']
        return [row for row in columns if row['owner'] in (owner, partner)]

    def _allied_attack_info(self, state, target, owner):
        rows = self._allied_attack_rows(state, target, owner)
        if not rows:
            return None
        partner = next(row['owner'] for row in rows if row['owner'] != owner)
        committed = sum(len(self._attack_members(state, row)) for row in rows)
        troops = sum(state.officers[ident].troops for row in rows if row['owner'] == partner
                     for ident in self._attack_members(state, row))
        return dict(faction=partner, committed=committed, troops=troops,
                    remaining=max(0, self.catalog.rules.battle_officers_per_side - committed))

    def _queue_march(self, state, source, target, ids, kind, mode='fastest', *, battle_grain=None,
                     supply_detour=False, staging_budgets=None, march_stock=None, leading_offensive=False, reserve_floor=0):
        from .world_campaign import protected
        if kind == 'attack' and source.owner != state.player and protected(source.owner,target.id):
            raise GameError('域外勢力不得主動進攻本土城池。')
        if kind == 'attack' and southern_mission.blocks_settlement(state, source.owner, target.id):
            raise GameError('呂宋正在進行宣化南行劇情，請從呂宋的築城計畫派遣船隊。')
        if kind == 'attack' and historical_campaigns.attack_blocked(state, source.owner, target.owner):
            raise GameError('同盟或停戰期間，不能向此城出征。')
        order = 'depart' if kind == 'attack' else 'transfer'
        command_books.require(state, source.owner, order)
        if (kind == 'attack' and not (leading_offensive and state.phase == 'ai' and source.owner != state.player)
                and not command_books.can_depart(state, source.id)):
            raise GameError('本城本旬的9支出陣名額已用完。')
        absent = self._march_ids(state)
        if not ids or len(ids) != len(set(ids)) or any(i in absent for i in ids):
            raise GameError('请选择尚未出发且不重复的武将。')
        if kind == 'attack':
            ids = list(select_deployment(source.roster, ids, state.officers))
            coalition = self._allied_attack_info(state, target, source.owner)
            if coalition and len(ids) > coalition['remaining']:
                raise GameError(f'聯軍共用出戰名額，目前只可再派{coalition["remaining"]}名武將。')
        elif self._city_occupancy(state,target)+len(ids)>self.catalog.rules.city_officer_capacity:
            raise GameError('目的城武将容量不足。')
        quote = self._travel_path(state,source.id,target.id,source.owner,mode,
                                  adjacent=kind=='attack',officers=ids,stores=battle_grain)
        if not quote:
            if mode=='minimum_grain':
                raise GameError('找不到可由沿途兵糧支應的節糧路線。')
            raise GameError('没有满足海陆选择及本方连通条件的路线。')
        if mode=='explore' and not sum(state.officers[i].troops for i in ids):
            raise GameError('探索航行至少需要一名带兵武将。')
        if supply_detour:
            from .transfer_supply import detour
            quote = detour(self, state, source.id, target.id, ids, mode, quote)
            if not quote:
                raise GameError('目前沒有可補給的迂迴路線。')
        from . import army_ration_budget, staging_supply
        from .march_supply import create, estimate

        experimental = army_ration_budget.supported(state)
        available = (staging_supply.available(state, source) if staging_budgets is not None or experimental
                     else source.grain)
        if kind == 'attack':
            from .battle_supply import departure_quote
            grain = departure_quote(state, ids, quote, game=self, battle_grain=battle_grain,
                                    stock=(available if march_stock is None else min(available, march_stock))
                                    if experimental else None)['total_grain']
        else:
            grain = estimate(state, ids, quote, game=self, ordinary=True, stock=available)
        if available < grain or source.grain - grain < reserve_floor:
            raise GameError('行军粮食不足。')
        stops = []
        if staging_budgets is not None:
            _, stops = staging_supply.assess(self,state,source,ids,quote,staging_budgets)
            if any(stop['reserved'] != stop['required'] for stop in stops):
                raise GameError('沿途城池的預留糧不足。')
        command_books.spend(state, source, order)
        grain_rotation.load(state, 'march:'+str(state.extension['travel']['counter']+1), source, grain, 'expedition')
        source.grain -= grain
        state.extension['officer_actions'].update({str(i): state.turn for i in ids})
        travel = state.extension['travel']
        travel['counter'] += 1
        row = dict(id=travel['counter'], source=source.id, target=target.id, owner=source.owner,
                   officers=ids, kind=kind, mode=mode, departure_turn=state.turn,
                   arrival_turn=state.turn+quote['turns'], checked_turn=0, quote=quote)
        row.update(departure_year=state.year,departure_month=state.month,departure_day=state.day,
                   departure_troops={str(i):state.officers[i].troops for i in ids},
                   risks=self._march_risks(quote,state.rng), supply=create(state,ids,quote,game=self,initial_grain=grain))
        winter_travel.set_eta(self,state,row)
        row.update(status='outbound',reason='outbound',history=[],journey_source=source.id,
            mission={key:row[key] for key in ('source','target','kind','mode','departure_turn','arrival_turn')})
        travel['marches'].append(row)
        route_observation.march(state,row,'departed')
        winter_weather.action(self,state,f'{kind}_departed',source.id,owner=source.owner,
            target=target.id,unit_id=row['id'],rations=grain,mode=mode,days=winter_travel.quote_days(self,state,quote),
            normal_days=quote['days'])
        staging_supply.reserve(state,row,stops)
        if 'domestic' in state.extension:
            from .domestic import on_departure
            on_departure(self,state,ids,source.id,absent=absent)
        self._note(state, f'{len(ids)}将从{self.catalog.map_cities[source.id]["name"]}出发，'
                   f'至{self.catalog.map_cities[target.id]["name"]}约{quote["distance_km"]}公里、'
                   f'{winter_travel.quote_days(self,state,quote)}日，'
                   f'{row["arrival_turn"]-state.turn}旬后到达（每旬10天），预装随军粮{grain}，按实际行军日数持续消耗。')

    def _supply_retreat_quote(self,state,row,here,destination,*,land_engine=None):
        from .logistics import _safe_path

        if here==destination:
            return self._quote([here],[])
        owner=row['owner']
        if land_engine is None:
            quote=_safe_path(self,state,here,destination,owner,'land',
                             dict(allow_sea=False,allow_special=False),army=True,officers=row.get('officers',()))
        else:
            quote=land_engine._travel_path(state,here,destination,owner,'land',officers=row.get('officers',()))
        if quote is not None:
            return quote
        quote=self._travel_path(state,here,destination,owner,'fastest',officers=row.get('officers',()))
        if quote is not None:
            return quote
        # A failed exploration still knows the water physically sailed.
        from .route_hazards import evaluate_leg,route_allowed
        if len(row['quote']['routes'])==1 and destination==row['journey_source']:
            ident=row['quote']['routes'][0]['id']
            raw=next((r for r in self.catalog.data.get('exploration_routes',[]) if r['id']==ident),None)
            if raw is not None and route_allowed(self.catalog.data,raw,here,destination):
                return self._quote([here,destination],[evaluate_leg(self.catalog.data,raw,here,destination,state.month)])
        return None

    def _resolve_supply_retreats(self,state):
        """Change a hungry column's real route at a reached node, never teleport."""
        from .march_supply import current_city

        for row in list(state.extension['travel']['marches']):
            if not row['supply']['retreat_requested'] or (row['status']=='returning'
                    and state.cities[row['target']].owner==row['owner'] and row['reason']!='route_blocked'):
                continue
            here=current_city(row)
            if here is None:
                continue
            ids=row['officers']
            choices=[]
            # A reachable home outranks every other retreat destination.
            for city in sorted(state.cities.values(), key=lambda city: city.id != row['source']):
                if city.owner!=row['owner'] or (city.id!=row['source'] and
                        self._city_occupancy(state,city)+len(ids)>self.catalog.rules.city_officer_capacity):
                    continue
                quote=self._supply_retreat_quote(state,row,here,city.id)
                if quote is not None:
                    choices.append((city.id!=row['source'],winter_travel.quote_days(self,state,quote),city.id,quote))
                    if city.id == row['source']:
                        break
            if not choices:
                if row['reason']!='no_return_route':
                    self._supply_event(state,'march_retreat',unit_kind='march',unit_id=row['id'],
                        city=here,owner=row['owner'],shortage_days=row['supply']['shortage_streak'],reason='no_friendly_city')
                row['status']='waiting';row['reason']='no_return_route';row['supply']['waiting']=True
                continue
            _,_,destination,quote=min(choices,key=lambda item:item[:3])
            reason=row['reason'] if row['reason'] in {'route_blocked','target_changed'} else 'shortage'
            self._execute_supply_retreat(state,row,here,destination,quote,reason)

    def _execute_supply_retreat(self,state,row,here,destination,quote,reason):
        """Apply the selected quote to the real march. Selection is caller-owned."""
        ids=row['officers']
        immediate=not quote['days']
        self._supply_event(state,'march_retreat',unit_kind='march',unit_id=row['id'],
            city=destination,owner=row['owner'],shortage_days=row['supply']['shortage_streak'],
            reason='node_wait_received' if immediate and reason=='node_wait_return' else reason)
        if immediate:
            source=state.cities[row['source']];target=state.cities[destination]
            if row['supply']['remaining']>public_granary.room(self,state,target):
                row['status']='waiting';row['reason']='resource_full';row['supply']['waiting']=True
                return 'resource_full'
            if source.id!=target.id:transfer_officers(source.roster,target.roster,ids)
            grain_rotation.unload(state, grain_rotation.unit_id(row), target, row['supply']['remaining'],
                                  remaining=row['supply']['remaining'], close=True)
            target.grain+=row['supply']['remaining']
            state.extension['travel']['marches'].remove(row)
            state.extension['officer_actions'].update({str(i):state.turn for i in ids})
            route_observation.march(state,row,'retreat_received',city=destination,stored=row['supply']['remaining'])
            return 'received_here'
        self._redirect_march(state,row,here,destination,quote,reason,'returning')
        remaining=row['supply']['loaded']
        if route_observation.observing():
            old=row['history'][-1]
            route_observation.march(state,row,'return_successor',city=here,predecessor=dict(
                unit_id=row['id'],journey_index=len(row['history'])-1,kind=old['kind'],target=old['target'],
                bag=remaining,hunger_losses=old['supply']['lost'],departure_turn=old['departure_turn']))
        return 'return_started'

    def _redirect_march(self,state,row,here,destination,quote,reason,status):
        from copy import deepcopy
        from .march_supply import create,close
        ids=row['officers']
        close(row['supply'],state.turn)
        fields=('source','journey_source','target','officers','kind','mode','departure_turn','arrival_turn',
                'checked_turn','departure_year','departure_month','departure_day','departure_troops','quote','risks','supply')
        row['history'].append({key:deepcopy(row[key]) for key in fields})
        remaining=row['supply']['remaining']
        row['supply']['remaining']=0
        row['supply']['returned_to_cargo']+=remaining
        # Archive the settled old bag, then retain only its physical spare grain.
        row['history'][-1]['supply']=deepcopy(row['supply'])
        row.update(journey_source=here,target=destination,kind='transfer',mode='fastest',status=status,
            reason=reason,departure_turn=state.turn,departure_year=state.year,departure_month=state.month,
            departure_day=state.day,arrival_turn=state.turn+quote['turns'],checked_turn=0,quote=quote,
            departure_troops={str(i):state.officers[i].troops for i in ids},risks=self._march_risks(quote,state.rng),
            supply=create(state,ids,quote,game=self,initial_grain=remaining,previous=row['supply']))
        winter_travel.set_eta(self,state,row)

    def _queue_runan_refuge(self, state, battle, members, grain, credit):
        origin, home = runan_campaign.RUNAN, runan_campaign.REFUGE_CITY
        quote = runan_campaign.refuge_route(self, state, 'shu', members)
        if quote is None:
            raise GameError('汝南撤離路線已中斷。')
        self._field_return(state, origin, home, 'shu', members, quote, grain, credit, battle_id=battle['id'])
        grain_rotation.field_return(state, 'defenders', grain)

    def _field_return(self, state, origin, home, owner, members, quote, grain, credit, *, battle_id=None, recall=False):
        from .march_supply import create
        travel = state.extension['travel']
        travel['counter'] += 1
        row = dict(id=travel['counter'], source=home, target=quote['path'][-1], owner=owner, officers=members,
                   kind='transfer', mode='fastest', status='returning', reason='battle_retreat',
                   departure_turn=state.turn, arrival_turn=state.turn + quote['turns'], checked_turn=0,
                   quote=quote, journey_source=origin, history=[],
                   departure_year=state.year, departure_month=state.month, departure_day=state.day,
                   departure_troops={str(ident):state.officers[ident].troops for ident in members},
                   risks=self._march_risks(quote, state.rng),
                   supply=create(state, members, quote, game=self, initial_grain=grain, credit=credit))
        if battle_id is not None:
            row['battle_return'] = battle_id
        if recall:
            row['runan_recall'] = True
        winter_travel.set_eta(self,state,row)
        row['mission'] = {key:row[key] for key in ('source','target','kind','mode','departure_turn','arrival_turn')}
        travel['marches'].append(row)
        route_observation.march(state,row,'battle_return_departed',battle=battle_id)

    def _battle_withdrawal(self,state,battle,side,grain,credit,*,owner=None,detachment=None):
        """Keep roster slots, then move surviving field troops on legal roads."""
        from .logistics import _safe_path
        from .march_supply import ration_units
        origin=battle['target']
        owner=owner or (battle['attacker'] if side=='attackers' else battle['defender'])
        homes={}
        officers={unit['id'] for unit in battle[side] if state.officers[unit['id']].alive
                  and state.officers[unit['id']].faction_id==owner}
        if detachment is not None and (state.cities[origin].owner == owner
                                       or logistics_rules.version(state) != logistics_rules.CURRENT):
            officers.intersection_update(detachment)
        for city in state.cities.values():
            ids=[ident for ident in city.roster.officer_ids if ident in officers]
            if ids and city.owner==owner and city.id!=origin:
                homes[city.id]=ids
        if not homes:
            return None
        plans=[]
        all_homes=[city for city in state.cities.values() if city.owner==owner and city.id!=origin]
        for key,ids in sorted(homes.items()):
            def route(destination):
                return _safe_path(self,state,origin,destination,owner,'fastest',
                                  dict(allow_sea=True,allow_special=False),army=True,officers=ids)
            recalled = detachment is not None and any(i in detachment for i in ids)
            quote = None if recalled else route(key)
            if recalled:
                choices = [(winter_travel.quote_days(self,state,candidate), city.id, candidate)
                           for city in all_homes
                           if (city.id == key or self._city_occupancy(state,city)+len(ids)<=self.catalog.rules.city_officer_capacity)
                           and (candidate := route(city.id))]
                quote = min(choices)[2] if choices else None
            elif quote is None:
                options=[(winter_travel.quote_days(self,state,candidate),city.id,candidate) for city in all_homes if city.id!=key
                         and self._city_occupancy(state,city)+len(ids)<=self.catalog.rules.city_officer_capacity
                         and (candidate:=route(city.id))]
                if options:
                    quote=min(options)[2]
            if quote is None:
                return None  # The result's existing refuge assignment still applies.
            plans.append((key,ids,quote,recalled))
        total=sum(ration_units(state,ids) for _,ids,_,_ in plans)
        left=grain
        for index,(home,ids,quote,recalled) in enumerate(plans):
            carried=left if index==len(plans)-1 else grain*ration_units(state,ids)//total
            self._field_return(state, origin, home, owner, ids, quote, carried,
                               credit if index==len(plans)-1 else 0, battle_id=battle['id'], recall=recalled)
            grain_rotation.field_return(state, side, carried)
            left-=carried
        return dict(side=side,city=None,grain=grain,stored=0,lost=0,credit_units=credit,in_transit=grain)

    def _prune_marches(self, state):
        travel = state.extension['travel']
        for row in list(travel['marches']):
            source = state.cities[row['source']]
            previous=row['officers']
            row['officers'] = [i for i in row['officers'] if i in source.roster.officer_ids
                               and state.officers[i].alive and state.officers[i].faction_id == row['owner']]
            if not row['officers'] or source.owner != row['owner']:
                refund = row['supply']['remaining'] if source.owner == row['owner'] else 0
                if source.owner == row['owner']:
                    refund = min(refund, public_granary.room(self, state, source))
                    grain_rotation.unload(state, grain_rotation.unit_id(row), source, refund,
                                          remaining=row['supply']['remaining'], close=True)
                    source.grain += refund
                travel['marches'].remove(row)
                route_observation.march(state,row,'origin_lost' if source.owner!=row['owner'] else 'crew_left',
                    city=source.id,people=previous,stored=refund,lost=row['supply']['remaining']-refund)
                self._note(state, f'行军{row["id"]}因出发城失陷或人员退场取消。')
                if refund:
                    self._note(state,f'行军{row["id"]}退回未耗随军粮{refund}。')
                elif row['supply']['remaining']:
                    self._note(state,f'行军{row["id"]}未耗随军粮{row["supply"]["remaining"]}随原城失陷。')
                if row['owner']==state.player:
                    self._emit_event(state,'march_returned',city_ids=[row['source'],row['target']],
                        factions=[row['owner']],details=dict(march_id=row['id'],reason='origin_changed'))

    def _arrival_weather(self, state, row):
        if not row['risks'] or self._apply_march_risks(state, row):
            return True
        state.extension['travel']['marches'].remove(row)
        route_observation.march(state,row,'weather_army_lost',city=row['source'],lost=row['supply']['remaining'])
        self._note(state,f'行军{row["id"]}遭遇灾害后带兵全损，航行或进军失败；武将返回出发城编制，未发现新航路。')
        if row['owner'] == state.player:
            self._emit_event(state,'march_returned',city_ids=[row['source'],row['target']],
                factions=[row['owner']],details=dict(march_id=row['id'],reason='army_lost'))
        return False

    def _can_offer_allied_support(self, state, row, target):
        player = state.player
        if (row['owner'] == player or row['reason'] != 'outbound'
                or player in state.extension['pending_succession']
                or not command_books.can_spend(state, player, 'depart')):
            return False
        offer = self._allied_attack_info(state, target, player)
        if not offer or offer['faction'] != row['owner'] or not offer['remaining']:
            return False

        from .march_supply import estimate

        marching = self._march_ids(state)
        nearby = {route['from'] if route['to'] == target.id else route['to']
                  for route in self._known_routes(state) if target.id in (route['from'], route['to'])}
        for source_id in sorted(nearby):
            source = state.cities.get(source_id)
            if source is None or source.owner != player:
                continue
            quote = self._travel_path(state, source_id, target.id, player, adjacent=True)
            if quote and any(ident not in marching and state.officers[ident].troops > 0
                             and state.officers[ident].health > 0
                             and estimate(state, [ident], quote, game=self) <= source.grain
                             for ident in source.roster.officer_ids):
                return True
        return False

    def _wait_for_allied_attack(self, state, row, target, *, invite=False):
        reason = 'allied_support_window' if invite else 'allied_rendezvous'
        if row['reason'] != reason:
            city = self.catalog.map_cities[target.id]['name']
            action = '可從相鄰城池派將支援' if invite else '在城外等待盟友'
            self._note(state, f'聯軍{row["id"]}已抵達{city}，{action}。')
        row.update(status='waiting', reason=reason)
        row['supply']['waiting'] = True

    def _start_arrived_attack(self, state, row, target):
        from .march_supply import book_denominator, _completion_tick

        marches = state.extension['travel']['marches']
        ids = self._attack_members(state, row)
        if not ids:
            marches.remove(row)
            route_observation.march(state,row,'no_attack_members',lost=row['supply']['remaining'])
            return False

        # Select whole columns, prioritizing a real allied participant. An old
        # save may contain more columns than fit after a new treaty is signed.
        columns = [row]
        open_slots = self.catalog.rules.battle_officers_per_side - len(ids)
        peers = self._allied_attack_rows(state, target, row['owner'])
        for ally in sorted(peers, key=lambda peer: peer['id']):
            size = len(self._attack_members(state, ally))
            if ally['owner'] != row['owner'] and size <= open_slots:
                columns.append(ally)
                open_slots -= size
                break
        if len(columns) > 1:
            for peer in sorted(peers, key=lambda candidate: candidate['id']):
                size = len(self._attack_members(state, peer))
                if peer not in columns and size <= open_slots:
                    columns.append(peer)
                    open_slots -= size

        if any(column['supply']['route_days'] < column['quote']['days'] for column in columns):
            self._wait_for_allied_attack(state, row, target)
            return False
        if len(columns) == 1 and self._can_offer_allied_support(state, row, target):
            self._wait_for_allied_attack(state, row, target, invite=True)
            return False

        for peer in columns[1:]:
            peer['checked_turn'] = state.turn
        columns = [row, *(peer for peer in columns[1:]
                          if self._arrival_weather(state, peer) and self._attack_members(state, peer))]
        if len({column['owner'] for column in columns}) < 2:
            columns = [row]

        for column in columns:
            self._discover_march_route(state, column)
            marches.remove(column)

        primary = row
        supply = row['supply']
        coalition = None
        empty_capture_actor = None
        if len(columns) > 1:
            columns.sort(key=lambda col: (_completion_tick(col['supply'], col['quote']['days']), col['id']))
            empty_capture_actor = self._attack_members(state, columns[0])[0]
            primary = next((col for col in columns if col['owner'] == state.player), columns[0])
            sources, provisions = {}, {}
            divisor = book_denominator(supply)
            for column in columns:
                for ident in self._attack_members(state, column):
                    sources[str(ident)] = column['source']
                grain, credit = (column['supply'][key] for key in ('remaining', 'credit_units'))
                owner = column['owner']
                provisions[owner] = provisions.get(owner, 0) + grain * divisor + credit
            grain, credit = divmod(sum(provisions.values()), divisor)
            supply = dict(remaining=grain, credit_units=credit, schema=supply['schema'])
            coalition = dict(sources=sources, provisions=provisions)
            ids = self._attack_members(state, primary)
            ids.extend(ident for column in columns if column is not primary
                       for ident in self._attack_members(state, column))

        local = runan_campaign.join_on_arrival(
            self, state, target, columns, battle_slots=self.catalog.rules.battle_officers_per_side - len(ids))
        if local is not None:
            recruit, muster = local
            ids.append(recruit)
            if coalition is not None:
                coalition['sources'][str(recruit)] = muster
        grain_rotation.enlist(state, columns, supply['remaining'])
        self._start_expanded_battle(state, state.cities[primary['source']], target, ids, paid=True,
            march_supply=supply, arrival_city=primary['quote']['path'][-2], manual_deployment=True,
            arrival_road=primary['quote']['routes'][-1]['id'],
            coalition=coalition, empty_capture_actor=empty_capture_actor)
        displaced = {str(i): col['mission']['source'] for col in columns
                     if col['source'] != col['mission']['source'] and runan_campaign.displaced(state, col['owner'], col['mission']['source'])
                     for i in self._attack_members(state, col)}
        if displaced:
            state.battle['extended']['runan_columns'] = displaced
        if route_observation.observing():
            for column in columns:
                route_observation.march(state,column,'entered_battle',city=target.id,
                                        battle=state.battle['id'],people=self._attack_members(state,column))
        return True

    def _found_arrived_settlement(self, state, row, source, target):
        ids = self._attack_members(state, row)
        marches = state.extension['travel']['marches']
        if not ids:
            marches.remove(row)
            route_observation.march(state,row,'no_settlement_members',lost=row['supply']['remaining'])
            return
        provision = row['supply']['remaining']
        if provision > public_granary.room(self, state, target):
            row['supply']['waiting'] = True
            return
        transfer_officers(source.roster, target.roster, ids)
        from .domestic import on_arrival
        on_arrival(self, state, ids, target.id)
        target.owner = row['owner']
        grain_rotation.unload(state, grain_rotation.unit_id(row), target, provision,
                              remaining=row['supply']['remaining'], close=True)
        target.grain += provision
        target.action_used = True
        self._discover_march_route(state, row)
        marches.remove(row)
        route_observation.march(state,row,'settlement_founded',city=target.id,people=ids,stored=provision)
        state.extension['officer_actions'].update({str(ident): state.turn for ident in ids})
        self._note(state, f'{self.faction_name(state, target.owner)}渡海抵达{self.catalog.map_cities[target.id]["name"]}并设城。')
        self._emit_event(state, 'city_founded', person_ids=[state.officers[ids[0]].person_id],
            city_ids=[target.id, source.id], factions=[target.owner],
            details=dict(parent=source.id, settlement=True), audience='world')
        self._reconcile_factions(state)

    def _arrivals(self, state, payload):
        from . import battle_experience, battle_grid, battle_reinforcements

        if state.phase != 'arrivals': raise GameError('当前没有待处理的到达事件。')
        historical_campaigns.process(self,state)
        self._process_march_supply(state)
        if 'logistics' in state.extension:
            from .logistics import process_arrivals
            process_arrivals(self,state)
        travel = state.extension['travel']
        self._prune_marches(state)
        for row in sorted(list(travel['marches']), key=lambda r: (r['arrival_turn'], r['id'])):
            if row['supply']['route_days'] < row['quote']['days'] or row['checked_turn'] == state.turn: continue
            if row not in travel['marches']: continue  # Check due columns against earlier conquests.
            row['checked_turn'] = state.turn
            source, target = (state.cities[row[k]] for k in ('source', 'target'))
            ids = row['officers']
            # Once the route has been travelled, its weather applies even if
            # the destination or an intermediate city changed allegiance.
            if not self._arrival_weather(state, row): continue
            if row['status']!='returning' and row['kind']=='transfer' and any(
                    not historical_campaigns.transit_allowed(state, row['owner'], state.cities[k].owner)
                    for k in row['quote']['path'][1:-1]):
                row['supply']['retreat_requested']=True;row['supply']['waiting']=True;row['reason']='route_blocked'
                self._resolve_supply_retreats(state)
                continue
            if row['kind']=='transfer' and target.owner!=row['owner']:
                row['supply']['retreat_requested']=True;row['supply']['waiting']=True;row['reason']='target_changed'
                self._resolve_supply_retreats(state)
                continue
            if historical_campaigns.attack_blocked(state, row['owner'], target.owner):
                row['supply']['retreat_requested']=True;row['supply']['waiting']=True;row['reason']='target_changed'
                self._resolve_supply_retreats(state)
                continue
            if target.owner == row['owner']:
                if row['supply']['remaining']>public_granary.room(self,state,target):
                    row['supply']['waiting']=True
                    continue
                if self._city_occupancy(state,target)+len(ids)>self.catalog.rules.city_officer_capacity:
                    if source.id==target.id:
                        pass
                    else:
                        row['supply']['waiting']=True
                        self._note(state, f'{self.catalog.map_cities[target.id]["name"]}已满员，行军{row["id"]}等待下一旬入城。')
                        continue
                if 'domestic' in state.extension:
                    from .domestic import on_arrival
                    on_arrival(self,state,ids,target.id)
                if source.id!=target.id:transfer_officers(source.roster, target.roster, ids)
                grain_rotation.unload(state, grain_rotation.unit_id(row), target, row['supply']['remaining'],
                                      remaining=row['supply']['remaining'], close=True)
                target.grain += row['supply']['remaining']
                self._discover_march_route(state,row)
                travel['marches'].remove(row)
                route_observation.march(state,row,'city_received',city=target.id,stored=row['supply']['remaining'])
                state.extension['officer_actions'].update({str(i): state.turn for i in ids})
                runan_campaign.join_on_arrival(self, state, target, [row])
                self._note(state, f'行军{row["id"]}到达{self.catalog.map_cities[target.id]["name"]}，{len(ids)}将入城。')
                if row['owner']==state.player:
                    self._emit_event(state,'march_arrived',person_ids=[state.officers[i].person_id for i in ids[:1]],
                        city_ids=list(dict.fromkeys((source.id,target.id))),factions=[row['owner']],
                        details=dict(march_id=row['id'],officers=len(ids)))
            elif (target.owner == 'neutral' and not target.roster.officer_ids
                  and self.catalog.map_cities[target.id].get('settlement_site')):
                if southern_mission.blocks_settlement(state, row['owner'], target.id):
                    row['supply']['retreat_requested']=True;row['supply']['waiting']=True;row['reason']='target_changed'
                    self._resolve_supply_retreats(state)
                    continue
                self._found_arrived_settlement(state, row, source, target)
                if state.phase == 'finished': return
            else:
                if not self._start_arrived_attack(state, row, target): continue
                historical_campaigns.process_battle(self, state)
                travel['battle_arrival'] = True
                if state.player != state.battle['defender'] and not state.battle['extended'].get('coalition'):
                    refuge = runan_campaign.refuge_plan(self, state, state.battle)
                    if refuge is not None:
                        battle = state.battle
                        battle['extended']['withdrawn'] = 'defenders'
                        battle_experience.voluntary_withdrawal(battle)
                        battle['outcome'] = 'victory'
                        state.phase = 'result'
                        self._expanded_settle(state, {'battle_id': battle['id']}, runan_refuge=refuge)
                        if state.phase == 'finished': return
                        continue
                if battle_grid.player_side(state, state.battle):
                    return
                if state.player != observer.SEAT and battle_reinforcements.offer_support(self, state, state.battle):
                    self._run_tactical_ai_turn(state)
                    return
                self._resolve_ai_battle(state)
                if state.phase == 'finished': return
                state.phase = 'arrivals'
        state.phase = 'city'

    def _resolve_ai_battle(self, state, *, settle=True):
        """Both sides use real actions/effects, with a bounded number of turns."""
        from .campaign_expansion import TACTICS
        from .difficulty import get_settings
        from .tactical_ai import choose_action
        battle = state.battle
        from .battle_placement import pending, REASON
        if pending(battle):
            raise GameError(REASON)
        from . import battle_grid
        terrain=self.catalog.map_cities[battle['target']]['terrain']
        settings=get_settings(state)
        # 30 days * 2 sides * 128 bounded movement/service choices.
        for _ in range(8000):
            self._battle_result(state)
            if state.phase=='result':break
            side=battle['extended']['tactical']['side']
            foe='defenders' if side=='attackers' else 'attackers'
            if battle['extended']['tactical']['points'][side]<=0:
                self._end_tactical_side(state);continue
            choice=choose_action(state,battle,side,foe,terrain,TACTICS,game=self,settings=settings,
                damage_percent=self.catalog.data['rules']['battle_damage_percent'])
            if choice is None or choice['kind']=='wait':self._end_tactical_side(state)
            elif not self._perform_battle_action(state,choice,side,foe,finish=False):
                raise GameError('戰術AI沒有可執行的行動。')
        if state.phase=='battle':
            raise GameError('戰術AI超出三十日的合法行動上限。')
        if settle:self._expanded_settle(state,{'battle_id':battle['id']})

    def _travel_view(self, state):
        from .march_core import enabled, invoke, state_input
        permitted = denied = frozenset()
        if state is not None and state.player != observer.SEAT:
            permitted = historical_campaigns.transit_owners(state, state.player)
            denied = route_network.denied(self, state, state.player, attacks=True, permitted=permitted)
        rust_enabled = enabled() and not self.catalog.data.get('historic_roads') and not winter_weather.movement(state) and not (state and state.extension.get(terrain_march.FIELD))
        if rust_enabled:
            # Reuse metadata construction without a second route search.
            result = self._python_travel_view(None)
        else:
            result = self._python_travel_view(state, denied=denied)
        if rust_enabled and state is not None:
            discovered = set(state.extension['travel']['discovered'])
            result['discovered_routes'] = [row for row in self.catalog.data.get('exploration_routes', [])
                                           if row['id'] in discovered]
            if state.player != observer.SEAT:
                result['travel_quotes'] = invoke('batch', data=self.catalog.data,
                                                **state_input(state, state.player, denied=denied, permitted=permitted),
                                                player=state.player)
        if state is not None and state.player != observer.SEAT:
            if denied:
                result['denied_transit'] = sorted(denied)
            if closed := road_disasters.blocked(state):
                result['interrupted_routes'] = sorted(closed)
            marches = state.extension['travel'].get('marches', ())
            targets = {row['target'] for row in marches if row['kind'] == 'attack'}
            result['allied_attacks'] = {key: offer for key in sorted(targets)
                if (offer := self._allied_attack_info(state, state.cities[key], state.player)) is not None}
        return result

    def _python_travel_view(self, state, *, denied=None, army=True):
        """Quote each friendly route tree once, without advancing saved RNG."""
        from .route_hazards import evaluate_leg
        quotes={}
        discovered=set(state.extension['travel']['discovered']) if state else set()
        result=dict(travel_rules=self.catalog.data['travel_rules'],travel_quotes=quotes,
                    travel_hazards=self.catalog.data['travel_hazards'],
                    discovered_routes=[r for r in self.catalog.data.get('exploration_routes',[]) if r['id'] in discovered],
                    coastal_city_ids=list(self.catalog.data['travel_hazards'].get('coastal_cities',[])))
        if state is None or state.player == observer.SEAT:
            return result
        if denied is None:
            denied = route_network.denied(self, state, state.player, attacks=True)
        profile = terrain_march.column(state, ()) if army else None
        graph = self._python_route_graph(state, denied=denied, profile=profile)
        routes, _, prepared = graph
        adjacency = {key: [] for key in state.cities}
        duration = {}
        def score(leg):
            return duration[leg['id'], leg['from']]
        for raw in routes:
            for a, b in ((raw['from'], raw['to']), (raw['to'], raw['from'])):
                if a in adjacency and b in adjacency:
                    leg, days = prepared(raw, a, b)
                    if leg is not None:
                        duration[leg['id'], a] = days
                        adjacency[a].append(leg)
        known_sea={frozenset((r['from'],r['to'])) for r in routes if r['mode']=='sea'}
        explorations={key:[] for key in state.cities}
        interrupted = road_disasters.blocked(state).union(denied)
        for raw in self.catalog.data.get('exploration_routes',[]):
            if raw['id'] in interrupted or frozenset((raw['from'],raw['to'])) in known_sea:
                continue
            for a,b in ((raw['from'],raw['to']),(raw['to'],raw['from'])):
                if a in explorations and b in explorations and raw==self._exploration_route(a,b):
                    explorations[a].append(evaluate_leg(self.catalog.data,raw,a,b,state.month))
        owned = {key for key, city in state.cities.items() if city.owner == state.player}
        access = {}
        for source in state.cities:
            if source not in owned:
                continue
            for mode in ('fastest','land'):
                if len(owned) > 1:
                    paths = self._python_path_search(state, graph, source, owned - {source}, state.player, mode, access)
                    quotes.update((f'{source}:{target}:{mode}', quote) for target, quote in paths.items())
                # Attacks remain direct city-to-city legs; friendly paths above
                # cannot tunnel through an enemy and emerge at another city.
                targets={leg['to'] for leg in adjacency[source] if state.cities[leg['to']].owner!=state.player}
                for target in targets:
                    options=[leg for leg in adjacency[source] if leg['to']==target and (mode!='land' or leg['mode']=='land')]
                    if options:
                        leg=min(options,key=lambda r:(score(r),r['distance_km']))
                        quotes[f'{source}:{target}:{mode}']=self._quote([source,target],[leg])
            if self.catalog.data.get('historic_roads'):
                from .historic_roads import CHOICES
                for leg in adjacency[source]:
                    for mode,key in CHOICES.items():
                        if leg['id']==key:
                            quotes[f'{source}:{leg["to"]}:{mode}']=self._quote([source,leg['to']],[leg])
            for mode in ('river','sea','special'):
                targets=({leg['to'] for leg in adjacency[source] if leg['mode']==mode} if mode in ('river','sea')
                         else {leg['to'] for leg in adjacency[source] if leg.get('hazard') and
                               leg['hazard']['kind'] in ('yinping','ziwu_rain','ziwu_dry')})
                for target in targets:
                    options=[leg for leg in adjacency[source] if leg['to']==target and
                             (leg['mode']==mode if mode in ('river','sea') else leg.get('hazard') and
                              leg['hazard']['kind'] in ('yinping','ziwu_rain','ziwu_dry'))]
                    leg=min(options,key=lambda r:(score(r),r['distance_km']))
                    quotes[f'{source}:{target}:{mode}']=self._quote([source,target],[leg])
            for leg in explorations[source]:
                quotes[f'{source}:{leg["to"]}:explore']=self._quote([source,leg['to']],[leg])
        return result

    def _validate_march_history(self,state,row):
        """Retreats retain the settled route/food/loss receipts of every leg."""
        from .march_supply import validate,current_city,validate_departures,validate_strength_manifests
        from .route_hazards import allocate_survivors
        from .restore_routes import validators
        route_allowed, evaluate_leg = validators(self.catalog.data)
        fields={'source','journey_source','target','officers','kind','mode','departure_turn','arrival_turn',
            'checked_turn','departure_year','departure_month','departure_day','departure_troops','quote','risks','supply'}
        from .route_network import variants, valid_departure
        known={r['id']:r for r in variants(self.catalog.data['travel_routes']+self.catalog.data.get('exploration_routes',[]))}
        chain=[*row['history'],row]
        for index,old in enumerate(row['history']):
            if (not isinstance(old,dict) or set(old)!=fields or (old['source']!=row['source']
                    and not (old['source'] == row['mission']['source'] and runan_campaign.displaced(state, row['owner'], old['source'])))):
                raise ValueError('March journey history fields')
            following=chain[index+1];quote=old['quote'];path=quote['path']
            if (not isinstance(path,list) or len(path)<2 or len(path)!=len(set(path))
                    or any(c not in state.cities for c in path) or path[0]!=old['journey_source']
                    or path[-1]!=old['target'] or len(quote['routes'])!=len(path)-1):
                raise ValueError('March history path')
            if old['mode'] not in self._travel_modes():
                raise ValueError('March history mode')
            legs=[]
            for a,b,leg in zip(path,path[1:],quote['routes']):
                raw=known.get(leg['id'])
                if raw is None or {raw['from'],raw['to']}!={a,b} or not route_allowed(self.catalog.data,raw,a,b) or not valid_departure(raw,self.catalog,old['departure_year'],old['departure_month']):
                    raise ValueError('March history route')
                if old['mode']=='land' and raw['mode']!='land':
                    raise ValueError('March history land route uses water')
                expected=evaluate_leg(self.catalog.data,raw,a,b,old['departure_month'])
                expected=terrain_march.restored(state,self.catalog.data,raw,expected,leg,old['departure_month'])
                if departure_quote(expected, leg)!=leg:raise ValueError('March history weather')
                legs.append(leg)
            if old['mode'] in ('river','sea') and (len(legs)!=1 or legs[0]['mode']!=old['mode']):
                raise ValueError('March history direct water mode')
            if quote!=self._quote(path,legs):raise ValueError('March history quote')
            if 'road_start' in old['supply']:
                raise ValueError('March cannot start inside a road')
            validate(old['supply'],quote,old['departure_turn'],state.turn,game=self,version=logistics_rules.version(state),
                     allow_road=state.extension.get('route_safety_mode')=='full',allow_quakes=seismic_field.enabled(state),
                     army_state=state,army_owner=row['owner'])
            validate_departures(old['supply'],quote,returning=index>0 or 'battle_return' in row or row.get('runan_recall') is True,game=self)
            if (old['supply']['closed_tick']!=(following['departure_turn']-1)*10
                    or current_city(old)!=following['journey_source']
                    or old['supply']['remaining'] or old['supply']['returned_to_cargo']!=following['supply']['loaded']
                    or 'initial_credit' in old['supply'] and (
                        index==0 and 'battle_return' not in row and 'runan_recall' not in row and old['supply']['initial_credit']
                        or following['supply'].get('initial_credit')!=old['supply']['credit_units'])):
                raise ValueError('March history transition')
            manifest=old['departure_troops']
            if (not isinstance(manifest,dict) or old['supply']['troops']!=sum(manifest.values())
                    or old['supply']['officers']!=len(manifest) or old['supply']['reserves']):
                raise ValueError('March history departure manifest')
            prior=dict(manifest)
            expected_risks=self._march_risks(quote)
            if len(old['risks'])!=len(expected_risks):raise ValueError('March history risk count')
            for count in range(len(old['risks'])+1):
                for receipt in seismic_field.losses(old['supply']):
                    if receipt['after_risks']==count:
                        if any(prior.get(k)!=n for k,n in receipt['before'].items()):
                            raise ValueError('March history starvation strength')
                        prior.update(receipt['after'])
                if count==len(old['risks']):break
                actual=old['risks'][count];template=expected_risks[count]
                if (set(actual)!=set(template) or any(actual[k]!=template[k] for k in ('legs','kind','survival_denominator'))
                        or type(actual['applied'])is not bool):
                    raise ValueError('March history risk identity')
                numerator=actual['survival_numerator'];denominator=actual['survival_denominator']
                if type(numerator)is not int or not 0<=numerator<=denominator:
                    raise ValueError('March history risk ratio')
                if template['kind']=='monsoon_storm':
                    hazard=legs[template['legs'][0]]['hazard']
                    if not 100-hazard['loss_percent_max']<=numerator<=100-hazard['loss_percent_min']:
                        raise ValueError('March history storm ratio')
                elif numerator!=template['survival_numerator']:
                    raise ValueError('March history valley ratio')
                if actual['applied']:
                    if old['supply']['route_days']<quote['days'] or any(prior.get(k)!=n for k,n in actual['before'].items()):
                        raise ValueError('March history weather strength')
                    keys=sorted(actual['before'],key=lambda k:ref_sort_key(deserialize_officer_ref(k,self.catalog.rules)))
                    expected_after=dict(zip(keys,allocate_survivors([actual['before'][k] for k in keys],numerator,denominator)))
                    if actual['after']!=expected_after or actual['lost']!=sum(actual['before'].values())-sum(expected_after.values()):
                        raise ValueError('March history weather loss')
                    prior.update(actual['after'])
                elif actual['before'] or actual['after'] or actual['lost']:
                    raise ValueError('March history uncommitted weather')
            if any(prior.get(k)!=n for k,n in following['departure_troops'].items()):
                raise ValueError('March history carried strength')
            validate_strength_manifests(old['supply'],manifest,old['risks'],
                dead_keys=[str(i) for i,p in state.officers.items() if not p.alive])

    def _validate_travel(self, state):
        from .route_hazards import allocate_survivors
        from .restore_routes import validators
        route_allowed, evaluate_leg = validators(self.catalog.data)
        x=state.extension['travel']
        fields={'counter','marches','battle_arrival','discovered'}
        if isinstance(x,dict) and 'altitude' in x and self.catalog.data.get('plateau_march'):
            from .plateau_march import validate_status
            validate_status(state)
            fields.add('altitude')
        if not isinstance(x,dict) or set(x)!=fields:
            raise ValueError('hazard travel fields')
        integer(x['counter'],0,1000000,'march counter')
        if type(x['battle_arrival']) is not bool or x['battle_arrival'] and state.phase not in {'battle','result'}:
            raise ValueError('arrival continuation')
        exploration={row['id']:row for row in self.catalog.data.get('exploration_routes',[])}
        from .route_network import variants, valid_departure
        raw_routes={row['id']:row for row in variants(self.catalog.data['travel_routes'])}
        if raw_routes.keys() & exploration.keys():
            raise ValueError('ambiguous discovery route identity')
        discovered=x['discovered']
        if not isinstance(discovered,list) or len(discovered)!=len(set(discovered)):
            raise ValueError('discovered route list')
        for ident in discovered:
            if not isinstance(ident,str) or ident not in exploration:
                raise ValueError('unknown discovered route')
            raw=exploration[ident]
            if raw!=self._exploration_route(raw['from'],raw['to']) or any(raw[k] not in state.cities for k in ('from','to')):
                raise ValueError('unopened discovered coastline')
        all_routes={**raw_routes,**exploration}
        if not isinstance(x['marches'],list) or len(x['marches'])>1000:
            raise ValueError('march queue')
        seen,serials=set(),set()
        fields={'id','source','target','owner','officers','kind','mode','departure_turn','arrival_turn','checked_turn','quote',
                'departure_year','departure_month','departure_day','departure_troops','risks','supply',
                'status','reason','mission','history','journey_source'}
        for row in x['marches']:
            if not isinstance(row,dict) or set(row)-{'battle_return','runan_recall'}!=fields:
                raise ValueError('hazard march fields')
            battle_return='battle_return' in row
            if battle_return and (type(row['battle_return']) is not str or row['battle_return'] not in state.settled_battles
                    or row['kind']!='transfer' or row['status'] not in {'returning','waiting'}):
                raise ValueError('Battle retreat identity')
            integer(row['id'],1,x['counter'],'march id')
            if row['id'] in serials:
                raise ValueError('duplicate march id')
            serials.add(row['id'])
            returning_trip=(battle_return or row.get('runan_recall') is True or row['kind']=='transfer' and isinstance(row['history'],list)
                            and bool(row['history']) and row['status'] in {'returning','waiting'})
            if (any(row[k] not in state.cities for k in ('source','target'))
                    or row['source']==row['target'] and not returning_trip
                    and not (row['kind'] == 'transfer' and row['journey_source'] != row['target']
                             and runan_campaign.displaced(state, row['owner'], row['journey_source']))):
                raise ValueError('march city')
            if (row['journey_source'] not in state.cities or row['status'] not in {'outbound','waiting','returning'}
                    or row['reason'] not in {'outbound','shortage','route_blocked','target_changed','no_return_route',
                                             'resource_full','allied_rendezvous','allied_support_window','battle_retreat','node_wait_return'}
                    or not isinstance(row['mission'],dict)
                    or set(row['mission'])!={'source','target','kind','mode','departure_turn','arrival_turn'}
                    or not isinstance(row['history'],list) or len(row['history'])>16):
                raise ValueError('march mission fields')
            original=row['history'][0] if row['history'] else row
            recall = 'runan_recall' in row
            if recall and (row['runan_recall'] is not True or row['owner'] not in ('liu_biao','shu')
                           or original['kind'] != 'transfer' or row['status'] not in ('returning','waiting')
                           or (not battle_return and (row['owner'] != 'liu_biao' or original['journey_source'] != runan_campaign.REFUGE_CITY))
                           or runan_campaign.REFUGE not in state.extension.get(historical_campaigns.RECEIPTS, {})):
                raise ValueError('Runan field return')
            if battle_return and not recall and logistics_rules.version(state)!=logistics_rules.CURRENT:
                refuge_turn = state.extension.get(historical_campaigns.RECEIPTS, {}).get(runan_campaign.REFUGE)
                if (not returning_trip or row['battle_return'] not in state.settled_battles or row['owner'] != 'shu'
                        or original['journey_source'] != runan_campaign.RUNAN
                        or original['target'] != runan_campaign.REFUGE_CITY or row['source'] != runan_campaign.REFUGE_CITY
                        or refuge_turn != original['departure_turn']):
                    raise ValueError('Runan withdrawal receipt')
            if not (battle_return or recall) and row['reason'] == 'battle_retreat':
                raise ValueError('The battle retreat requires a settlement receipt')
            mission=row['mission']
            normal=original['departure_turn']+original['quote']['turns']
            latest=normal+original['quote']['turns']+len(original['quote']['routes']) if 'winter' in original['supply'] else normal
            rebased = mission['source'] != row['source'] and runan_campaign.displaced(state, row['owner'], mission['source'])
            if ((rebased and mission['departure_turn'] > state.extension[historical_campaigns.RECEIPTS][runan_campaign.REFUGE])
                    or (mission['source'] != row['source'] and not rebased)
                    or (mission['source'] != original['source'] and not (rebased and mission['source'] == original['journey_source']))
                    or any(mission[k]!=original[k] for k in ('target','kind','mode','departure_turn'))
                    or type(mission['arrival_turn']) is not int or not normal<=mission['arrival_turn']<=latest):
                raise ValueError('altered original march mission')
            source=state.cities[row['source']]
            if source.owner!=row['owner'] or row['owner'] not in self.catalog.factions or row['kind'] not in {'attack','transfer'}:
                raise ValueError('march ownership')
            ids=row['officers']
            if not isinstance(ids,list) or not ids or len(ids)!=len(set(ids)) or seen.intersection(ids) or not set(ids)<=set(source.roster.officer_ids):
                raise ValueError('march officers')
            for ident in ids:
                self.catalog.rules.officer_id(ident)
                if not state.officers[ident].alive or state.officers[ident].faction_id!=row['owner']:
                    raise ValueError('march officer membership')
            if row['kind']=='attack' and len(ids)>self.catalog.rules.battle_officers_per_side:
                raise ValueError('march deployment')
            seen.update(ids)
            integer(row['departure_turn'],1,state.turn,'march departure')
            integer(row['arrival_turn'],row['departure_turn']+1,1000000,'march arrival')
            integer(row['checked_turn'],0,state.turn,'march arrival cursor')
            integer(row['departure_year'],self.catalog.data['start_year'],state.year,'march departure year')
            integer(row['departure_month'],1,12,'march departure month')
            integer(row['departure_day'],1,21,'march departure day')
            if row['departure_day'] not in (1,11,21):
                raise ValueError('march departure ten-day period')
            departure=(((row['departure_year']-self.catalog.data['start_year'])*12
                       +row['departure_month']-self.catalog.data['start_month'])*3
                       +(row['departure_day']-1)//10+1)
            if departure!=row['departure_turn']:
                raise ValueError('march departure calendar')
            if row['mode'] not in self._travel_modes():
                raise ValueError('march mode')
            quote=row['quote']
            if not isinstance(quote,dict) or set(quote)!={'path','routes','days','months','turns','distance_km','grain_per_officer','modes'}:
                raise ValueError('march quote')
            for key in ('days','months','turns','grain_per_officer'):
                integer(quote[key],1,1000000,'march '+key)
            path,legs=quote['path'],quote['routes']
            if not isinstance(path,list) or len(path)<2 or len(path)!=len(set(path)) or any(k not in state.cities for k in path) or path[0]!=row['journey_source'] or path[-1]!=row['target'] or not isinstance(legs,list) or len(legs)!=len(path)-1:
                raise ValueError('march path')
            for a,b,leg in zip(path,path[1:],legs):
                if not isinstance(leg,dict) or leg.get('id') not in all_routes:
                    raise ValueError('unknown march leg')
                raw=all_routes[leg['id']]
                if {raw['from'],raw['to']}!={a,b} or not route_allowed(self.catalog.data,raw,a,b) or not valid_departure(raw,self.catalog,row['departure_year'],row['departure_month']):
                    raise ValueError('march direction')
                if row['mode']=='land' and raw['mode']!='land':
                    raise ValueError('land march uses water')
                expected = evaluate_leg(self.catalog.data,raw,a,b,row['departure_month'])
                expected=terrain_march.restored(state,self.catalog.data,raw,expected,leg,row['departure_month'])
                if leg != departure_quote(expected, leg):
                    raise ValueError('altered departure weather or route')
                sailed={r['id'] for h in row['history'] for r in h['quote']['routes']}
                if (leg['id'] in exploration and row['mode']!='explore' and leg['id'] not in discovered
                        and not (returning_trip and leg['id'] in sailed)):
                    raise ValueError('undiscovered route used as known')
            from .historic_roads import CHOICES
            if row['mode'] in CHOICES and [l['id'] for l in legs]!=[CHOICES[row['mode']]]:
                raise ValueError('named pass does not match march')
            if row['mode'] in ('river','sea','special','explore') or row['kind']=='attack':
                if len(legs)!=1:
                    raise ValueError('direct route mode needs one leg')
            if row['mode']=='sea' and legs[0]['mode']!='sea':
                raise ValueError('sea mode needs sea leg')
            if row['mode']=='river' and legs[0]['mode']!='river':
                raise ValueError('river mode needs river leg')
            if row['mode']=='special' and not legs[0].get('hazard',{}):
                raise ValueError('special mode needs valley hazard')
            if row['mode']=='special' and legs[0]['hazard']['kind'] not in ('yinping','ziwu_rain','ziwu_dry'):
                raise ValueError('special mode is not a valley')
            if row['mode']=='explore' and legs[0]['id'] not in exploration:
                raise ValueError('exploration needs coastal candidate')
            if quote!=self._quote(path,legs):
                raise ValueError('march ETA')
            remaining=quote['days']-row['supply']['route_days']
            if row['reason'] in {'allied_rendezvous','allied_support_window'} and (row['status']!='waiting' or row['kind']!='attack'
                    or remaining or not row['supply']['waiting']):
                raise ValueError('Invalid allied attack rendezvous')
            expected_eta=state.turn+max(1,(remaining+9)//10) if remaining else state.turn
            eta=winter_travel.eta_turn(self,state,row,state.turn)
            if eta is not None:
                expected_eta=max(row['departure_turn']+1,eta)
            if row['arrival_turn']!=expected_eta:
                raise ValueError('march progress ETA')
            manifest=row['departure_troops']
            if not isinstance(manifest,dict) or not manifest or not {str(i) for i in ids}<=manifest.keys():
                raise ValueError('march departure manifest')
            for text,amount in manifest.items():
                ident=deserialize_officer_ref(text,self.catalog.rules)
                if ident not in state.officers:
                    raise ValueError('unknown manifest officer')
                integer(amount,0,OFFICER_TROOP_CAP,'departure troops')
                if ident not in ids and state.officers[ident].alive:
                    raise ValueError('live manifest officer omitted')
            from .march_supply import validate as validate_supply,validate_departures
            if 'road_start' in row['supply']:
                raise ValueError('March cannot start inside a road')
            validate_supply(row['supply'],quote,row['departure_turn'],state.turn,game=self,version=logistics_rules.version(state),
                            allow_road=state.extension.get('route_safety_mode')=='full',allow_quakes=seismic_field.enabled(state),
                            army_state=state,army_owner=row['owner'])
            validate_departures(row['supply'],quote,returning=bool(row['history']) or row['status']=='returning',game=self)
            if (row['supply']['troops'] != sum(manifest.values())
                    or row['supply']['officers'] != len(manifest) or row['supply']['reserves']
                    or row['supply']['from_cargo'] or row['supply']['returned_to_cargo']
                    or row['supply']['closed_tick'] is not None
                    or not (battle_return or recall) and not row['history'] and row['supply'].get('initial_credit',0)):
                raise ValueError('March supply departure manifest')
            for receipt in row['supply']['refills']:
                if receipt['kind']=='cargo' or receipt['kind']=='city' and receipt['source'] not in path:
                    raise ValueError('March supply refill location')
            expected=self._march_risks(quote)
            risks=row['risks']
            if not isinstance(risks,list) or len(risks)!=len(expected):
                raise ValueError('march risk count')
            applied=[]
            prior=dict(manifest)
            hunger=seismic_field.losses(row['supply'])
            def apply_hunger(count):
                for receipt in hunger:
                    if receipt['after_risks']!=count:continue
                    if receipt.get('reserves_before') or receipt.get('reserves_after') or receipt.get('cargo'):
                        raise ValueError('Army carries no convoy reserves')
                    if any(k not in prior or prior[k]!=n for k,n in receipt['before'].items()):
                        raise ValueError('Army starvation troop manifest')
                    prior.update(receipt['after'])
            for risk_index,(actual,template) in enumerate(zip(risks,expected)):
                apply_hunger(risk_index)
                if not isinstance(actual,dict) or set(actual)!=set(template):
                    raise ValueError('march risk fields')
                for key in ('legs','kind','survival_denominator'):
                    if actual[key]!=template[key]:
                        raise ValueError('march risk identity')
                numerator=actual['survival_numerator']
                integer(actual['survival_denominator'],1,1000000,'survival denominator')
                integer(numerator,0,actual['survival_denominator'],'survival numerator')
                if template['kind']=='monsoon_storm':
                    hazard=legs[template['legs'][0]]['hazard']
                    integer(numerator,100-hazard['loss_percent_max'],100-hazard['loss_percent_min'],'storm survival')
                elif numerator!=template['survival_numerator']:
                    raise ValueError('valley survival ratio')
                if type(actual['applied']) is not bool:
                    raise ValueError('march risk receipt')
                applied.append(actual['applied'])
                if not actual['applied']:
                    if actual['before']!={} or actual['after']!={} or actual['lost']!=0:
                        raise ValueError('unapplied march loss')
                    continue
                if row['supply']['route_days']<quote['days'] or not row['checked_turn']:
                    raise ValueError('march loss before arrival')
                before,after=actual['before'],actual['after']
                if not isinstance(before,dict) or not isinstance(after,dict) or set(before)!=set(after) or not {str(i) for i in ids}<=before.keys() or not before.keys()<=manifest.keys():
                    raise ValueError('march loss manifest')
                for text,amount in before.items():
                    integer(amount,0,OFFICER_TROOP_CAP,'before attrition')
                    if amount!=prior[text]:
                        raise ValueError('march before troop receipt')
                ordered=sorted(before,key=lambda key:ref_sort_key(deserialize_officer_ref(key,self.catalog.rules)))
                expected_after=allocate_survivors([before[k] for k in ordered],numerator,actual['survival_denominator'])
                if after!={key:n for key,n in zip(ordered,expected_after)}:
                    raise ValueError('march casualty receipt')
                for amount in after.values():
                    integer(amount,0,OFFICER_TROOP_CAP,'after attrition')
                integer(actual['lost'],0,1000000,'march lost troops')
                if actual['lost']!=sum(before.values())-sum(after.values()):
                    raise ValueError('march lost troop receipt')
                prior.update(after)
            apply_hunger(len(risks))
            if any(r['after_risks']>sum(applied) for r in hunger):
                raise ValueError('Starvation refers to unapplied weather')
            self._validate_march_history(state,row)
            if applied and any(applied)!=all(applied):
                raise ValueError('partially committed march hazards')
            from .march_supply import validate_strength_manifests
            validate_strength_manifests(row['supply'],manifest,risks,
                dead_keys=[str(i) for i,p in state.officers.items() if not p.alive])
            for ident in ids:
                if state.officers[ident].troops!=prior[str(ident)]:
                    raise ValueError('inconsistent marching troop strength')
        if state.battle and seen.intersection(u['id'] for key in ('attackers','defenders') for u in state.battle[key]):
            raise ValueError('marching unit deployed twice')
