"""Dispatch local reserves on the tactical clock and return unfinished columns."""

from . import grain_rotation
from . import public_granary
from . import command_books, historical_campaigns, logistics_rules, march_supply
from . import winter_travel, winter_weather
from .errors import GameError
from .officers import integer, ref_sort_key
from .route_hazards import evaluate_leg, route_allowed


FIELD = 'reinforcements'
RETURNS = 'battle_reinforcement_returns'
SIDES = ('attackers', 'defenders')
DAYS = 30
ORDER_FIELDS = {'side', 'source', 'owner', 'officers', 'route', 'departed', 'days', 'grain'}


def joined(battle):
    return battle['extended'].get(FIELD, {}).get('joined', {})


def _pending(battle):
    return battle['extended'].get(FIELD, {}).get('pending', [])


def _side_owners(battle):
    attacking = set(battle['extended'].get('coalition', {}).get('provisions', ()))
    return (attacking or {battle['attacker']}), {battle['defender']}


def side_for(state, battle, owner):
    attackers, defenders = _side_owners(battle)
    if owner in attackers:
        return 'attackers'
    if owner in defenders:
        return 'defenders'
    allied_to = [any(historical_campaigns.allied(state, owner, faction) for faction in group)
                 for group in (attackers, defenders)]
    if owner != 'neutral' and allied_to.count(True) == 1:
        opponents = defenders if allied_to[0] else attackers
        if any(historical_campaigns.attack_blocked(state, owner, faction) for faction in opponents):
            return None
        return SIDES[allied_to.index(True)]
    return None


def supporting_side(battle):
    return battle['extended'].get(FIELD, {}).get('supporting')


def offer_support(game, state, battle):
    """Pause an otherwise automatic battle for a player who can send aid."""
    side = side_for(state, battle, state.player)
    if (state.phase != 'battle' or side is None
            or any(state.player in group for group in _side_owners(battle))):
        return False
    routes = {source: legs for source, legs in _sources(game, state, battle).items()
              if state.cities[source].owner == state.player}
    if not any(_roundtrip(game, state, [ident], leg) <= city.grain
               for city, _, legs, officers in _eligible(game, state, battle, routes)
               for leg in legs for ident in officers):
        return False
    battle['extended'][FIELD] = dict(pending=[], joined={}, supporting=side)
    return True


def _can_decline(state, battle):
    return (supporting_side(battle) is not None
            and not any(row['owner'] == state.player for rows in (_pending(battle), joined(battle).values())
                        for row in rows))


def decline_support(game, state, payload):
    battle = state.battle
    if (state.phase != 'battle' or not battle or payload != {'battle_id': battle['id']}
            or not _can_decline(state, battle) or battle['extended']['duel'] or battle['extended'].get('siege')):
        raise GameError('目前無法取消增援。')
    del battle['extended'][FIELD]['supporting']
    game._resolve_ai_battle(state)


def marching_ids(state):
    battle = getattr(state, 'battle', None)
    pending = _pending(battle) if battle else ()
    returning = state.extension.get(RETURNS, ())
    return {ident for rows in (pending, returning) for row in rows for ident in row['officers']
            if state.officers[ident].alive and state.officers[ident].faction_id == row['owner']}


def _remaining(game, battle, side):
    dispatched = sum(len(row['officers']) for row in _pending(battle) if row['side'] == side)
    entered = sum(row['side'] == side for row in joined(battle).values())
    return game.catalog.rules.battle_officers_per_side - dispatched - entered


def _sources(game, state, battle):
    """Resolve each adjacent directional route once for this quote or AI phase."""
    target = battle['target']
    from .route_network import attack_denied
    routes = {}
    for raw in game._known_routes(state):
        if target not in (raw['from'], raw['to']):
            continue
        source = raw['to'] if raw['from'] == target else raw['from']
        if source in state.cities and route_allowed(game.catalog.data, raw, source, target):
            owner = state.cities[source].owner
            if attack_denied(game, state, owner, raw['id']):
                continue
            leg = evaluate_leg(game.catalog.data, raw, source, target, state.month)
            if leg['days'] > 0 and (winter_weather.stage(state)<2
                    or route_allowed(game.catalog.data,raw,target,source)):
                routes.setdefault(source, []).append(leg)
    return routes


def _eligible(game, state, battle, battle_routes):
    unavailable = game._march_ids(state) | {
        unit['id'] for side in SIDES for unit in battle[side]}
    pending = state.extension.get('pending_succession', {})
    for source, legs in sorted(battle_routes.items()):
        city = state.cities[source]
        if (city.owner in pending or not command_books.can_spend(state, city.owner, 'depart')
                or not (side := side_for(state, battle, city.owner))):
            continue
        routes = [leg for leg in legs if battle['round'] + _march_days(game,state,leg) <= DAYS]
        if not routes:
            continue
        officers = [ident for ident in city.roster.officer_ids if ident not in unavailable
                    and state.officers[ident].alive and state.officers[ident].health > 0
                    and state.officers[ident].troops > 0 and state.officers[ident].faction_id == city.owner]
        if officers:
            yield city, side, routes, officers


def _order(game, state, battle, city, side, leg, officers, *, grain):
    command_books.spend(state, city, 'depart')
    grain_rotation.load(state, 'support:'+str(officers[0]), city, grain, 'expedition')
    city.grain -= grain
    state.extension['officer_actions'].update({str(ident): state.turn for ident in officers})
    data = battle['extended'].setdefault(FIELD, dict(pending=[], joined={}))
    row = dict(side=side, source=city.id, owner=city.owner, officers=list(officers),
               route=leg['id'], days=_march_days(game,state,leg), departed=battle['round'], grain=grain)
    if logistics_rules.version(state) == logistics_rules.CURRENT:
        parts = logistics_rules.leg_parts(leg, march_supply.travel_rules(game))
        row['rations'] = dict(parts=[list(part) for part in parts], credit=0,
                              remaining=grain, meals=[])
    if winter_weather.stage(state)>=2:
        row['winter']=_profile(game,state,leg)
    data['pending'].append(row)
    winter_weather.action(game,state,'reinforcement_departed',city.id,owner=city.owner,target=battle['target'],
                          battle_id=battle['id'],days=row['days'],normal_days=leg['days'],grain=grain)


def _cost(state, officers, days):
    return march_supply.cost(sum(state.officers[ident].troops for ident in officers), len(officers), days)


def _roundtrip(game, state, officers, leg):
    quote = _route_provisions(game,state,leg)
    units = march_supply.ration_units(state,officers)
    return logistics_rules.ceil_div(units*(quote['outbound']+quote['returning']),quote['denominator'])


def _march_days(game,state,leg):
    return winter_travel.leg_time(game,state,leg) if winter_weather.movement(state) else leg['days']


def _profile(game,state,leg):
    quote=game._quote([leg['from'],leg['to']],[leg])
    parts=winter_travel.plan(game,quote,state)
    region=game.catalog.climate.cities[leg['to']]['climate_region_id']
    position=0
    meals=[]
    while position<leg['days']*winter_travel.QUANTA:
        today=winter_travel.day(state,parts,position,rest_region=region)
        if not today.moved:
            raise ValueError('Reinforcement route closed')
        position+=today.moved
        meals.append([today.moved,today.ration])
    return dict(meals=meals,rest=winter_travel.wait_rate(state,region))


def _route_provisions(game,state,leg):
    if logistics_rules.version(state)==logistics_rules.LEGACY:
        return dict(outbound=leg['days'],returning=leg['days'],denominator=march_supply.denominator())
    parts = logistics_rules.leg_parts(leg, march_supply.travel_rules(game))
    reverse = logistics_rules.reverse_prefix(parts, leg['days'])
    outgoing,back=logistics_rules.weight(parts),logistics_rules.weight(reverse)
    if winter_weather.stage(state)>=2:
        outgoing=sum(weight for _,weight in _profile(game,state,leg)['meals'])
        quote=game._quote([leg['from'],leg['to']],[leg])
        back=winter_travel.return_weight(state,winter_travel.reverse_parts(winter_travel.plan(game,quote,state)),
            game.catalog.climate.cities[leg['from']]['climate_region_id'])
    return dict(outbound=outgoing,returning=back,
                denominator=march_supply.denominator()*logistics_rules.RATION_SCALE,
                modes=logistics_rules.time_by_mode(parts),
                ticks_per_day=logistics_rules.DAY_TICKS,percent=dict(logistics_rules.MARCH_SUPPLY_PERCENT))


def _meal(rations, units, weight):
    divisor = march_supply.denominator() * logistics_rules.RATION_SCALE
    charge = units * weight
    remaining, credit = rations['remaining'], rations['credit']
    used = min(remaining, logistics_rules.ceil_div(max(0, charge-credit), divisor))
    balance = credit + used*divisor - charge
    rations['remaining'] -= used
    rations['credit'] = max(0, balance)
    rations['meals'].append([units, used, max(0, -balance)])
    return balance < 0


def _feed_pending(state, battle, row):
    book = row['rations']
    while len(book['meals']) < battle['round'] - row['departed']:
        day = len(book['meals'])
        weight = (logistics_rules.weight(book['parts'], day, 1) if day < row['days']
                  else logistics_rules.RATION_SCALE)
        if 'winter' in row:
            weather=row['winter']
            weight=weather['meals'][day][1] if day<row['days'] else weather['rest']
        _meal(book, march_supply.ration_units(state, row['officers']), weight)


def dispatch(game, state, payload):
    from . import battle_grid, battle_placement
    from .officers import parse_officer_ref

    battle = state.battle
    if (set(payload) != {'battle_id', 'source', 'route', 'officers'} or state.phase != 'battle'
            or not battle or payload['battle_id'] != battle['id'] or battle_placement.pending(battle)
            or battle['extended']['duel'] or battle['extended'].get('siege')
            or battle_grid.player_side(state, battle) != battle['extended']['tactical']['side']
            or not isinstance(payload['source'], str) or not isinstance(payload['route'], str)
            or not isinstance(payload['officers'], list)):
        raise GameError('目前無法調派戰場援軍。')
    ids = [parse_officer_ref(ident, game.catalog.rules) for ident in payload['officers']]
    for city, side, routes, officers in _eligible(game, state, battle, _sources(game, state, battle)):
        if city.id != payload['source'] or city.owner != state.player:
            continue
        leg = next((leg for leg in routes if leg['id'] == payload['route']), None)
        if (leg is None or not 1 <= len(ids) <= _remaining(game, battle, side)
                or len(set(ids)) != len(ids) or not set(ids) <= set(officers)):
            break
        grain = _roundtrip(game, state, ids, leg)
        if grain > city.grain:
            raise GameError('本城糧不足，無法備妥援軍往返口糧。')
        _order(game, state, battle, city, side, leg, ids, grain=grain)
        return
    raise GameError('援軍路線、武將或名額已失效。')


def auto_dispatch(game, state, battle, side):
    """Give each computer faction one opportunity to reinforce this battle."""
    if not game.catalog.data['rules'].get('ai_max_attacks_per_turn', 1) or _remaining(game, battle, side) <= 0:
        return
    sent = {row['owner'] for row in _pending(battle)} | {row['owner'] for row in joined(battle).values()}
    choices = {}
    leaders = set(state.extension['leaders'].values())
    for city, eligible_side, legs, officers in _eligible(game, state, battle, _sources(game, state, battle)):
        if eligible_side != side or city.owner == state.player or city.owner in sent:
            continue
        leg = min(legs, key=lambda route: (_march_days(game,state,route), route['distance_km'], route['id']))
        officers = sorted((i for i in officers if i not in leaders),
                          key=lambda i: (-state.officers[i].troops, ref_sort_key(i)))
        if officers:
            options = choices.setdefault(city.owner, [])
            options.append((_march_days(game,state,leg), -state.officers[officers[0]].troops, city.id, city, leg, officers))
    for owner in sorted(choices):
        limit = min(2, _remaining(game, battle, side))
        if limit <= 0:
            break
        for _, _, _, city, leg, officers in sorted(choices[owner]):
            ids = []
            for ident in officers:
                if _roundtrip(game, state, [*ids, ident], leg) <= city.grain:
                    ids.append(ident)
                    if len(ids) == limit:
                        break
            if ids:
                _order(game, state, battle, city, side, leg, ids, grain=_roundtrip(game, state, ids, leg))
                break


def _entry_cells(game, battle, source):
    from . import battle_grid
    field = battle_grid._field(battle)
    sx, sy = game.catalog.map_cities[source]['position']
    tx, ty = game.catalog.map_cities[battle['target']]['position']
    unit_map = {str(unit['id']): unit for side in SIDES for unit in battle[side]}
    occupied = {(p['x'], p['y']) for ident, p in battle['extended']['tactical']['positions'].items()
                if battle_grid._live(battle, unit_map[ident])}
    if abs(sx - tx) >= abs(sy - ty):
        anchor = (0 if sx < tx else battle_grid.COLUMNS - 1, battle_grid.ROWS // 2)
    else:
        anchor = (battle_grid.COLUMNS // 2, 0 if sy < ty else battle_grid.ROWS - 1)
    return sorted(((x, y) for y, tiles in enumerate(field['classes']) for x, tile in enumerate(tiles)
                   if tile in (0, 1, 2, 5) and (x, y) not in occupied and (x, y) != tuple(field['camp'])),
                  key=lambda cell: (abs(cell[0] - anchor[0]) + abs(cell[1] - anchor[1]), cell[1], cell[0]))


def arrive(game, state, battle):
    """Commit arrivals once, after a full battlefield day and only if still fighting."""
    from . import battle_experience, battle_supply, domestic
    pending = _pending(battle)
    entries = joined(battle)
    for row in pending[:]:
        if 'rations' in row:
            _feed_pending(state, battle, row)
        if battle['round'] < row['departed'] + row['days']:
            continue
        side, source, ids = row['side'], row['source'], row['officers']
        cells = _entry_cells(game, battle, source)
        if len(cells) < len(ids):
            continue
        from . import epidemic_effects
        penalty = epidemic_effects.battle_penalty(state, source, battle['target'], row['owner'])
        tactical = battle['extended']['tactical']
        for ident, (x, y) in zip(ids, cells):
            officer = state.officers[ident]
            key = str(ident)
            entries[key] = dict(side=side, home=source, owner=row['owner'])
            battle[side].append(dict(id=ident, troops=officer.troops, start=officer.troops,
                                     martial=officer.profile.martial_strength))
            battle_experience.arrive(battle, side, battle[side][-1])
            tactical['positions'][key] = dict(x=x, y=y)
            battle['extended']['support'][key] = dict(health=officer.health, energy=18, stunned=0, guard=0,
                                                      morale=domestic.unit_morale(game, state, ident))
            if penalty:
                battle['extended']['support'][key]['garrison_spirit'] = max(0,100-penalty)
            order = battle['extended'].get('conditions', {}).get('high_order')
            if order is not None:
                order.append(key)
        book = row.get('rations')
        provisions = book['remaining'] if book else row['grain'] - _cost(state, ids, row['days'])
        grain_rotation.pack(state, 'battle:'+side, grain_rotation.unpack(
            state, grain_rotation.support_id(row), provisions, remaining=provisions, close=True))
        battle_supply.receive_reinforcements(state, battle, side, provisions, row['owner'],
                                            credit=book['credit'] if book else 0)
        pending.remove(row)
        battle['log'].append(f'{game.catalog.map_cities[source]["name"]}援軍{len(ids)}名武將已抵達戰場。')


def _displaced_home(state, row):
    from . import runan_campaign
    if not runan_campaign.displaced(state, row['owner'], row['source']) or state.cities[row['source']].owner == row['owner']:
        return None
    return next((city.id for city in state.cities.values() if city.owner == row['owner']
                 and set(row['officers']) <= set(city.roster.officer_ids)), None)


def _return_from_yiyang(game, state, row, grain, credit):
    """Continue from the old muster point on a real road. Hold the column if cut off."""
    from . import runan_campaign
    owner = row['owner']
    ids = [i for i in row['officers'] if state.officers[i].alive and state.officers[i].faction_id == owner]
    if not ids:
        return
    options = runan_campaign._receivers(game, state, row['source'], owner, {row['source']})
    homes = {i:c for c in state.cities.values() for i in c.roster.officer_ids if i in ids}
    for key in options:
        city = state.cities[key]
        newcomers = [i for i in ids if homes.get(i) is not city]
        if len(homes) < len(ids) or game._city_occupancy(state, city) + len(newcomers) > game.catalog.rules.city_officer_capacity:
            continue
        from .officers import transfer_officers
        for ident in newcomers:
            transfer_officers(homes[ident].roster, city.roster, [ident])
        quote = game._travel_path(state, row['source'], key, owner)
        game._field_return(state, row['source'], key, owner, ids, quote, grain, credit, recall=True)
        grain_rotation.pack(state, 'march:'+str(state.extension['travel']['counter']),
                            grain_rotation.unpack(state, grain_rotation.support_id(row), grain, remaining=grain, close=True))
        return
    state.extension.setdefault(RETURNS, []).append(dict(source=row['source'], target=row['target'],
        owner=owner, officers=ids, remaining=0, grain=grain, runan_home=row['runan_home'], waiting_credit=credit))


def withdraw(state, battle, *, game=None):
    """Reverse the distance actually covered, retaining the original home roster."""
    for row in _pending(battle):
        travelled = min(row['days'], battle['round'] - row['departed'])
        book = row.get('rations')
        if book:
            _feed_pending(state, battle, row)
        grain = book['remaining'] if book else row['grain'] - _cost(state, row['officers'], 2 * travelled)
        winter = row.get('winter')
        work = sum(amount for amount, _ in winter['meals'][:travelled]) if winter else None
        remaining = logistics_rules.ceil_div(work, winter_travel.QUANTA) if winter else travelled
        if remaining:
            returning = dict(
                source=row['source'], target=battle['target'], owner=row['owner'], officers=row['officers'],
                route=row['route'], remaining=remaining, grain=grain)
            if book:
                parts = [] if winter else logistics_rules.reverse_prefix(book['parts'], travelled)
                returning['rations'] = dict(parts=parts,
                    credit=book['credit'], initial_credit=book['credit'], loaded=grain, remaining=grain,
                    month=state.month, meals=[])
            if winter:
                returning['winter'] = dict(limit=work, work=0, weights=[], blocked=None)
            if home := _displaced_home(state, row):
                returning['runan_home'] = home
            state.extension.setdefault(RETURNS, []).append(returning)
        else:
            if home := _displaced_home(state, row):
                _return_from_yiyang(game, state, dict(row, target=battle['target'], runan_home=home), grain, book['credit'] if book else 0)
            else:
                city = state.cities[row['source']]
                grain_rotation.unload(state, grain_rotation.support_id(row), city,
                                      min(grain, public_granary.room(game, state, city)), remaining=grain, close=True)
                city.grain += min(grain, public_granary.room(game, state, city))


def advance_returns(game, state):
    """Returning reinforcements travel on the strategic clock after battle."""
    returning = state.extension.get(RETURNS)
    if not returning:
        return
    for row in returning[:]:
        if 'waiting_credit' in row:
            book = dict(remaining=row['grain'], credit=row['waiting_credit'], meals=[])
            ids = [i for i in row['officers'] if state.officers[i].alive and state.officers[i].faction_id == row['owner']]
            for _ in range(10):
                if _meal(book, march_supply.ration_units(state, ids), logistics_rules.RATION_SCALE):
                    for i in ids:
                        lost = (state.officers[i].troops + 99) // 100
                        state.officers[i].troops -= lost
                        state.soldiers['lost'] += lost
            returning.remove(row)
            _return_from_yiyang(game, state, row, book['remaining'], book['credit'])
            continue
        book = row.get('rations')
        if 'winter' in row:
            if row['winter']['work']<row['winter']['limit']:
                continue
        elif book:
            for _ in range(min(10, row['remaining'])):
                day = len(book['meals'])
                ids = [ident for ident in row['officers'] if state.officers[ident].alive
                       and state.officers[ident].faction_id == row['owner']]
                units = march_supply.ration_units(state, ids)
                if _meal(book, units, logistics_rules.weight(book['parts'], day, 1)):
                    for ident in ids:
                        officer = state.officers[ident]
                        lost = (officer.troops + 99) // 100
                        officer.troops -= lost
                        state.soldiers['lost'] += lost
            row['grain'] = book['remaining']
        row['remaining'] -= 10
        if row['remaining'] > 0:
            continue
        if 'runan_home' in row:
            _return_from_yiyang(game, state, row, row['grain'], book['credit'] if book else 0)
            returning.remove(row)
            continue
        city = state.cities[row['source']]
        if city.owner == row['owner']:
            grain_rotation.unload(state, grain_rotation.support_id(row), city,
                                  min(row['grain'], public_granary.room(game, state, city)), remaining=row['grain'], close=True)
            city.grain += min(row['grain'], public_granary.room(game, state, city))
            if city.owner == state.player:
                game._note(state, f'援軍已沿原路返回{game.catalog.map_cities[city.id]["name"]}。')
        returning.remove(row)
    if not returning:
        del state.extension[RETURNS]


def _return_parts(game,row,state):
    raw=game.catalog.climate.routes[row['route']]
    leg=evaluate_leg(game.catalog.data,raw,row['source'],row['target'],row['rations']['month'])
    quote=game._quote([row['source'],row['target']],[leg])
    return winter_travel.reverse_parts(winter_travel.plan(game,quote,state),row['winter']['limit'])


def advance_returns_day(game,state,tick):
    for row in state.extension.get(RETURNS,()):
        winter=row.get('winter')
        if winter is None or winter['work']>=winter['limit']:
            continue
        region=game.catalog.climate.cities[row['source']]['climate_region_id']
        today=winter_travel.day(state,_return_parts(game,row,state),winter['work'],rest_region=region,on_leg=True)
        winter['work']+=today.moved
        winter['weights'].append([today.moved,today.ration])
        winter['blocked']=today.blocked
        row['remaining']=logistics_rules.ceil_div(winter['limit']-winter['work'],winter_travel.QUANTA)
        ids=[ident for ident in row['officers'] if state.officers[ident].alive
             and state.officers[ident].faction_id==row['owner']]
        book=row['rations']
        if _meal(book,march_supply.ration_units(state,ids),today.ration):
            for ident in ids:
                officer=state.officers[ident]
                losses=(officer.troops+99)//100
                officer.troops-=losses
                state.soldiers['lost']+=losses
        row['grain']=book['remaining']


def view(game, state, battle):
    from . import battle_grid, battle_placement
    if not battle or state.phase != 'battle' or battle_placement.pending(battle):
        return None
    side = battle_grid.player_side(state, battle)
    if side is None:
        return None
    pending = [dict(row, officers=list(row['officers']), arrival=row['departed'] + row['days']) for row in _pending(battle)
               if row['side'] == side]
    remaining = _remaining(game, battle, side)
    options = []
    if (remaining > 0 and battle['extended']['tactical']['side'] == side
            and not battle['extended']['duel'] and not battle['extended'].get('siege')):
        owners_routes = {key: legs for key, legs in _sources(game, state, battle).items()
                         if state.cities[key].owner == state.player}
        for city, _, legs, officers in _eligible(game, state, battle, owners_routes):
            options.append(dict(city=city.id, grain=city.grain, officers=officers,
                routes=[dict(id=leg['id'], mode=leg['mode'], days=_march_days(game,state,leg), distance_km=leg['distance_km'],
                             hazard=leg.get('hazard'),
                             arrival=battle['round']+_march_days(game,state,leg),provisions=_route_provisions(game,state,leg))
                        for leg in sorted(legs,key=lambda leg:(_march_days(game,state,leg),leg['distance_km'],leg['id']))]))
    return dict(pending=pending, remaining=remaining, sources=options, denominator=march_supply.denominator(),
                supporting=supporting_side(battle) is not None, can_decline=_can_decline(state, battle))


def _check_book(book, parts, loaded, initial_credit, used_days, *, units=None, winter=None):
    divisor = march_supply.denominator() * logistics_rules.RATION_SCALE
    if (not isinstance(book, dict) or book.get('parts') != [list(part) for part in parts]
            or not isinstance(book.get('meals'), list) or len(book['meals']) != used_days):
        raise ValueError('Reinforcement ration history')
    integer(initial_credit, 0, divisor-1, 'reinforcement ration credit')
    check = dict(remaining=loaded, credit=initial_credit, meals=[])
    travel_days = sum(ticks for _, ticks in parts)//logistics_rules.DAY_TICKS
    for day, entry in enumerate(book['meals']):
        if not isinstance(entry, list) or len(entry) != 3:
            raise ValueError('Reinforcement meal receipt')
        people = entry[0]
        integer(people, 0, march_supply.MAX_DAILY_UNITS, 'reinforcement ration strength')
        weight = (logistics_rules.weight(parts, day, 1) if day < travel_days
                  else logistics_rules.RATION_SCALE)
        if winter is not None:
            weight=winter['meals'][day][1] if day<len(winter['meals']) else winter['rest']
        if units is not None and people != units:
            raise ValueError('Reinforcement ration strength')
        _meal(check, people, weight)
        if entry != check['meals'][-1]:
            raise ValueError('Reinforcement ration arithmetic')
    if (book['credit'], book['remaining']) != (check['credit'], check['remaining']):
        raise ValueError('Reinforcement ration balance')


def validate(game, state, battle):
    if FIELD not in battle['extended']:
        return
    data = battle['extended'][FIELD]
    if (not isinstance(data, dict) or set(data) - {'supporting'} != {'pending', 'joined'}
            or not isinstance(data['pending'], list) or not isinstance(data['joined'], dict)):
        raise ValueError('Battle reinforcement fields')
    if 'supporting' in data and (data['supporting'] not in SIDES
            or data['supporting'] != side_for(state, battle, state.player)
            or any(state.player in group for group in _side_owners(battle))):
        raise ValueError('Battle reinforcement player side')
    if min(_remaining(game, battle, side) for side in SIDES) < 0:
        raise ValueError('Battle reinforcement capacity')
    deployed = {str(unit['id']): (unit['id'], side) for side in SIDES for unit in battle[side]}
    defections = battle['extended'].get('defections', {})
    for key, row in data['joined'].items():
        if (key not in deployed or set(row) != {'side', 'home', 'owner'} or row['side'] not in SIDES
                or row['home'] not in state.cities or state.cities[row['home']].owner != row['owner']
                or side_for(state, battle, row['owner']) != row['side']
                or defections.get(key, {}).get('original_side', deployed[key][1]) != row['side']):
            raise ValueError('Battle reinforcement identity')
    from .logistics import marching_ids as transport_ids
    occupied = {ident for ident, _ in deployed.values()} | transport_ids(state)
    occupied.update(ident for row in state.extension['travel']['marches'] for ident in row['officers'])
    occupied.update(ident for row in state.extension.get(RETURNS, ()) for ident in row['officers'])
    routes = _sources(game, state, battle) if data['pending'] else {}
    weighted = logistics_rules.version(state) == logistics_rules.CURRENT
    dynamic=winter_weather.stage(state)>=2
    for row in data['pending']:
        ids = row['officers']
        if (set(row) != (ORDER_FIELDS | ({'rations'} if weighted else set()) | ({'winter'} if dynamic else set()))
                or row['side'] not in SIDES or not isinstance(ids, list) or not ids
                or len(set(ids)) != len(ids) or occupied.intersection(ids) or row['source'] not in state.cities):
            raise ValueError('Battle reinforcement participants')
        city = state.cities[row['source']]
        if (city.owner != row['owner'] or side_for(state, battle, city.owner) != row['side']
                or not set(ids) <= set(city.roster.officer_ids)
                or any(not state.officers[i].alive or state.officers[i].faction_id != city.owner
                       or state.officers[i].troops <= 0 for i in ids)
                or not any((leg['id'], _march_days(game,state,leg)) == (row['route'], row['days']) for leg in routes.get(city.id, ()))):
            raise ValueError('Battle reinforcement route or roster')
        integer(row['departed'], 1, battle['round'], 'reinforcement departure day')
        integer(row['days'], 1, DAYS - row['departed'], 'reinforcement route days')
        leg = next(leg for leg in routes[city.id] if (leg['id'], _march_days(game,state,leg)) == (row['route'], row['days']))
        if dynamic and row['winter']!=_profile(game,state,leg):
            raise ValueError('Winter reinforcement travel profile')
        cost = _roundtrip(game, state, ids, leg)
        integer(row['grain'], cost, cost, 'reinforcement carried grain')
        if weighted:
            book = row['rations']
            elapsed = battle['round'] - row['departed']
            if not isinstance(book, dict) or set(book) != {'parts','meals','credit','remaining'}:
                raise ValueError('Reinforcement outbound ration book')
            if state.phase == 'result' and len(book['meals']) == elapsed-1:
                elapsed -= 1  # The final day settles when the pending column is detached.
            _check_book(book, logistics_rules.leg_parts(leg,march_supply.travel_rules(game)),
                        cost, 0, elapsed, units=march_supply.ration_units(state,ids),winter=row.get('winter'))
        occupied.update(ids)


def validate_returns(game, state):
    seen = set()
    returning = state.extension.get(RETURNS, [])
    if not isinstance(returning, list) or len(returning) > len(state.officers):
        raise ValueError('Returning battle reinforcements')
    for row in returning:
        fields = {'source','target','owner','officers','route','remaining','grain'}
        weighted = logistics_rules.version(state) == logistics_rules.CURRENT
        dynamic=winter_weather.stage(state)>=2
        if dynamic:fields.add('winter')
        if 'waiting_credit' in row:
            from . import runan_campaign
            if (set(row) != {'source','target','owner','officers','remaining','grain','runan_home','waiting_credit'}
                    or row['source'] != runan_campaign.REFUGE_CITY or row['owner'] != 'liu_biao'
                    or not runan_campaign.displaced(state, row['owner'], row['source'])
                    or row['target'] not in state.cities or row['runan_home'] not in state.cities
                    or not isinstance(row['officers'], list) or not row['officers']
                    or not set(row['officers']) <= set(state.officers) or len(set(row['officers'])) != len(row['officers'])
                    or seen.intersection(row['officers']) or row['remaining'] != 0):
                raise ValueError('Waiting Yiyang reinforcements')
            integer(row['grain'], 0, march_supply.LIMIT, 'waiting grain')
            integer(row['waiting_credit'], 0, march_supply.denominator()*logistics_rules.RATION_SCALE-1, 'waiting credit')
            seen.update(row['officers'])
            continue
        if 'runan_home' in row:
            from . import runan_campaign
            if (not runan_campaign.displaced(state, row['owner'], row['source'])
                    or row['runan_home'] not in state.cities):
                raise ValueError('Rebased reinforcement return')
            fields.add('runan_home')
        if (set(row) != (fields | {'rations'} if weighted else fields)
                or row['source'] not in state.cities or row['target'] not in game.catalog.map_cities
                or row['source'] == row['target'] or row['owner'] not in game.catalog.factions
                or not isinstance(row['route'], str) or not row['route']
                or not isinstance(row['officers'], list) or not row['officers']
                or not set(row['officers']) <= set(state.officers)
                or len(set(row['officers'])) != len(row['officers']) or seen.intersection(row['officers'])):
            raise ValueError('Returning battle reinforcement identity')
        integer(row['remaining'], 1, DAYS - 1, 'reinforcement return days')
        integer(row['grain'], 0, march_supply.LIMIT, 'reinforcement return grain')
        if weighted:
            book = row['rations']
            if (not isinstance(book, dict) or set(book) != {'parts','meals','credit','remaining','initial_credit','loaded','month'}
                    or not isinstance(book['meals'], list)
                    or not dynamic and len(book['meals']) + row['remaining'] >= DAYS):
                raise ValueError('Reinforcement return ration book')
            integer(book['loaded'], 0, march_supply.LIMIT, 'reinforcement return loading')
            integer(book['month'], 1, 12, 'reinforcement departure month')
            from .route_network import variants
            raw = next((route for route in variants(game.catalog.data['travel_routes']
                        + game.catalog.data.get('exploration_routes', [])) if route['id'] == row['route']), None)
            if raw is None or not route_allowed(game.catalog.data,raw,row['source'],row['target']):
                raise ValueError('Reinforcement return route')
            travelled = len(book['meals']) + row['remaining']
            leg = evaluate_leg(game.catalog.data,raw,row['source'],row['target'],book['month'])
            if (not dynamic and travelled > leg['days']) or row['grain'] != book['remaining']:
                raise ValueError('Reinforcement return progress')
            if dynamic:
                winter=row['winter']
                if (not isinstance(winter,dict) or set(winter)!={'work','limit','weights','blocked'}
                        or type(winter['work']) is not int or type(winter['limit']) is not int
                        or not 0<=winter['work']<winter['limit']<=leg['days']*winter_travel.QUANTA
                        or not isinstance(winter['weights'],list) or any(not isinstance(entry,list) or len(entry)!=2
                            or type(entry[0]) is not int or not 0<=entry[0]<=winter_travel.QUANTA
                            or type(entry[1]) is not int or not logistics_rules.RATION_SCALE<=entry[1]<=winter_travel.MAX_RATION_WEIGHT
                            for entry in winter['weights'])
                        or winter['work']!=sum(entry[0] for entry in winter['weights'])
                        or winter['blocked'] is not None and winter['blocked'] not in game.catalog.climate.winter_waters
                        or row['remaining']!=logistics_rules.ceil_div(winter['limit']-winter['work'],winter_travel.QUANTA)
                        or not route_allowed(game.catalog.data,raw,row['target'],row['source'])):
                    raise ValueError('Winter reinforcement return progress')
                _check_book(book,[],book['loaded'],book['initial_credit'],len(winter['weights']),
                            winter=dict(meals=winter['weights'],rest=logistics_rules.RATION_SCALE))
                seen.update(row['officers'])
                continue
            parts = logistics_rules.reverse_prefix(logistics_rules.leg_parts(leg,march_supply.travel_rules(game)),travelled)
            _check_book(book, parts, book['loaded'], book['initial_credit'], len(book['meals']))
        seen.update(row['officers'])
