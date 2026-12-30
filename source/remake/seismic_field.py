"""Disaster 1.6. Field exposure at the strategic boundary and tactical day.
All rates are game design. No extra campaign tick, RNG draw or terrain survey.
"""
from functools import lru_cache
from math import hypot

from . import seismic_belts as belts, seismic, winter_travel
from .errors import GameError


def enabled(state):
    return getattr(state, 'extension', {}).get('road_disasters', {}).get('version') in belts.FIELD_VERSIONS


def empty():
    return dict(repairs={}, impacts=[], orders=[], battles=[], moves=[])


def open_period(pool):
    repairs = pool['field']['repairs']
    field = pool['field'] = empty()
    for row in pool['closures']:
        if row['start'] <= repairs.get(row['piece'], 0):
            field['repairs'][row['piece']] = repairs[row['piece']]


def columns(state):
    for row in state.extension.get('travel', {}).get('marches', ()):
        yield 'march', row, row
    for row in state.extension.get('logistics', {}).get('convoys', ()):
        yield 'convoy', row, row['journeys'][-1]


def position(journey, work=None):
    """Progress in ten-thousandths along the active directed leg. Exact nodes
    belong to the next leg. Completed arrivals belong to the arrival handler.
    """
    if work is None:
        work = winter_travel.work(journey['supply'])
    quote = journey['quote']
    for i, leg in enumerate(quote['routes']):
        length = leg['days'] * winter_travel.QUANTA
        if work < length:
            return quote['path'][i], quote['path'][i+1], leg, work * 10000 // length
        work -= length


@lru_cache(maxsize=2048)
def breaks(route, origin):
    """A collapsed stroke is represented by the middle of its weighted span."""
    from . import road_disasters as rd
    index = rd.road_index(True,historic=True)
    pieces = index.sections.get(route, ())
    if not pieces:
        return {}
    if rd.endpoints(route)[0] != origin:
        pieces = pieces[::-1]
    total = sum(index.weights[k] for k in pieces)
    left, spans = 0, {}
    for key in pieces:
        length = index.weights[key]
        spans[key] = (round((left+length/2)*10000/total), max(1, round(length*1000/total)))
        left += length
    return spans


@lru_cache(maxsize=32)
def _barriers(closures):
    from . import road_disasters as rd
    by_route = {}
    for piece, end in closures:
        for route in rd.road_index(True,historic=True).routes[piece]:
            by_route.setdefault(route, []).append((piece,end))
    return by_route


def barriers(state):
    from . import road_disasters as rd
    # Repair, expiry or a second impact changes the key. Water has its own clock.
    # Administrative closures hold the whole leg, unlike a collapsed
    # stretch. Never mutate the disaster ledger or charge a seismic repair.
    locks = rd.waterways(state)
    posts = state.extension.get('strategy_council',{}).get('road_posts')
    if posts:
        locks = dict(locks)
        for row in posts.values():
            if row['until']>state.turn:
                for edge in row['edges']:
                    locks[edge] = max(locks.get(edge,0),row['until']-state.turn)
    return _barriers(tuple((c['piece'],c['end']) for c in rd.active(state))), locks


def obstruction(state, journey, index=None):
    spot = position(journey)
    if not spot:
        return
    return barrier_at(state, spot, index if index is not None else barriers(state))


def barrier_at(state, spot, index):
    origin, target, leg, progress = spot
    land, water = index
    key = leg['id']
    if key in water:
        return dict(piece=None, turns=water[key], at=10000)
    if key not in land:
        return
    spans = breaks(key, origin)
    ahead = []
    for piece, end in land[key]:
        middle, margin = spans[piece]
        if progress <= middle + margin:
            ahead.append((middle, piece, state.turn-end))
    if ahead:
        middle, piece, turns = min(ahead)
        return dict(piece=piece, turns=-turns, at=middle)


def sources(state, turn):
    from .road_disasters import date_at
    year, month, day = date_at(state, turn)
    shocks = belts.shocks_at(state.seed, year, (month-1)*3+(day-1)//10, turn, belts.FIELD_VERSION, belts.world_enabled(state))
    return [(shock.event_id(year), *belts.projection(shock), bool(shock.parent)) for shock in shocks]


def local_degree(point, projections):
    return max(((classify(hypot(*xy(point))), event, after) for event, xy, classify, after in projections),
               default=(0, '', False))


def collapse_index(closures):
    struck = {}
    for row in closures:
        if row['piece'] not in struck or row['intensity'] > struck[row['piece']][0]:
            struck[row['piece']] = row['intensity'], row['id']
    return struck


def exposure(coords, spot, projections, struck):
    origin, target, leg, progress = spot
    if not progress or leg['mode'] != 'land':
        return
    point = seismic.interpolate(coords[origin], coords[target], progress/10000)
    degree, event, after = local_degree(point, projections)
    mountain = leg['terrain'] in ('mountain', 'pass', 'valley')
    # Only a freshly damaged stroke adds debris losses. An older closure
    # can hold up traffic but cannot charge the same slide again.
    slide = False
    if mountain and struck:
        for piece, (mid, margin) in breaks(leg['id'], origin).items():
            if piece in struck and abs(progress-mid) <= margin:
                slide = True
                if struck[piece][0] > degree:
                    degree, event = struck[piece]
                    after = next(flag for name, _, _, flag in projections if name == event)
    if degree < 6:
        return
    rate = (1, 3, 6, 10)[degree-6] + (2 if mountain else 0) + (5 if slide else 0)
    return dict(route=leg['id'], origin=origin, target=target, progress=progress, degree=degree,
                event=event, aftershock=after, slide=slide, rate=rate)


def survivors(before, rate):
    # Leave the last member of each occupied command slot to the existing
    # starvation, retreat and disbanding machinery.
    return {k: max(int(n > 0), n - (n*rate+99)//100) for k, n in before.items()}


def cargo_after(cargo, rate):
    return {k: n if k == 'treasure' else n * (100-rate)//100 for k, n in cargo.items()}


def settle(game, state, reports, fresh):
    if not reports:
        return
    from . import logistics, war_recovery
    projections = sources(state, state.turn)
    struck = collapse_index(fresh)
    field = state.extension['road_disasters']['field']
    tick = (state.turn-1)*10
    for kind, row, journey in columns(state):
        book = journey['supply']
        if book['closed_tick'] is not None or book['clock_tick'] != tick:
            continue
        spot = position(journey)
        hit = spot and exposure(game.catalog.data['city_coordinates'], spot, projections, struck)
        if not hit:
            continue
        officers = [i for i in row['officers'] if state.officers[i].alive
                    and state.officers[i].faction_id == row['owner']]
        before = {str(i): state.officers[i].troops for i in officers}
        after = survivors(before, hit['rate'])
        for i in officers:
            state.officers[i].troops = after[str(i)]
        cargo = row.get('cargo', {})
        remaining = cargo_after(cargo, hit['rate'])
        lost = sum(before.values())-sum(after.values())
        receipt = dict(tick=tick, after_risks=0, before=before, after=after, lost=lost,
                       work=winter_travel.work(book), hit=hit, cargo=cargo, remaining=remaining)
        book.setdefault('quakes', []).append(receipt)
        if cargo != remaining:
            logistics._cargo_change(row, 'quake', remaining, tick,
                                    dict(journey=len(row['journeys'])-1, tick=tick))
        loss = {k: cargo[k]-remaining[k] for k in cargo}
        total = lost + loss.get('reserves', 0)
        state.soldiers['lost'] += total
        if total:
            war_recovery.record(state, row['owner'], row['source'], kind, total)
        field['impacts'].append(dict(kind=kind, unit=row['id'], owner=row['owner'], **hit,
                                     lost=lost, cargo=loss))
        if state.player in (row['owner'], 'observer'):
            game._note(state, f'震災 · {row["id"]} 途經烈度 {hit["degree"]}，減員 {total}，'
                              f'損金 {loss.get("gold", 0)}、糧 {loss.get("grain", 0)}。')


def losses(book):
    if not book.get('quakes') and not book.get('altitude') and not book.get('coastal_raids') and 'chibi' not in book:
        return book['starvation']
    # Same tick order is meal, coast, altitude, earthquake, then historical illness.
    entries = [*book['starvation'], *book.get('coastal_raids',()), *book.get('altitude',()), *book.get('quakes',())]
    if 'chibi' in book:
        entries.append(book['chibi'])
    return sorted(entries, key=lambda r: r['tick'])


def validate_book(book):
    events = book.get('quakes')
    if not isinstance(events, list) or not events:
        raise ValueError('Field shock receipts')
    last = book['start_tick']
    for entry in events:
        if (not isinstance(entry, dict) or set(entry) != {'tick','after_risks','before','after','lost',
                'work','hit','cargo','remaining'} or type(entry['tick']) is not int
                or not last < entry['tick'] <= book['clock_tick'] or entry['tick'] % 10
                or entry['after_risks'] != 0 or not isinstance(entry['hit'], dict)
                or type(entry['hit'].get('rate')) is not int or not 1 <= entry['hit']['rate'] <= 17
                or not isinstance(entry['before'], dict) or not isinstance(entry['cargo'], dict)
                or any(type(n) is not int or n < 0 for n in (*entry['before'].values(), *entry['cargo'].values()))
                or entry['after'] != survivors(entry['before'], entry['hit']['rate'])
                or entry['lost'] != sum(entry['before'].values())-sum(entry['after'].values())
                or entry['remaining'] != cargo_after(entry['cargo'], entry['hit']['rate'])):
            raise ValueError('Invalid field shock loss')
        last = entry['tick']


def validate_loaded(game, state, replay):
    projections = {}
    receipts = {}
    for kind, row, journey in columns(state):
        chain = row['journeys'] if kind == 'convoy' else [*row['history'], journey]
        for step in chain:
            book = step['supply']
            if not book.get('quakes'):
                continue
            work = book.get('road_start', 0)
            scale = 1 if 'winter' in book else winter_travel.QUANTA
            positions = {}
            for i, period in enumerate(book['periods']):
                work += sum(day[2]*scale for day in period['days'] if day is not None)
                positions[book['start_tick']+(i+1)*10] = work
            for entry in book['quakes']:
                turn = entry['tick']//10+1
                if turn not in projections:
                    projections[turn] = (sources(state, turn), collapse_index(replay(turn)[0]))
                spot = position(step, entry['work'])
                if (positions.get(entry['tick']) != entry['work'] or not spot
                        or exposure(game.catalog.data['city_coordinates'], spot, *projections[turn]) != entry['hit']
                        or bool(entry['cargo']) != (kind == 'convoy')):
                    raise ValueError('Field shock location or intensity mismatch')
                if turn == state.turn:
                    losses = {k:n-entry['remaining'][k] for k,n in entry['cargo'].items()}
                    receipts[kind,row['id']] = dict(kind=kind,unit=row['id'],owner=row['owner'],
                                                    **entry['hit'],lost=entry['lost'],cargo=losses)
    for impact in state.extension['road_disasters']['field']['impacts']:
        key = impact['kind'], impact['unit']
        if key in receipts and receipts.pop(key) != impact:
            raise ValueError('Field impact mismatch')
    if receipts:
        raise ValueError('Missing field impact')


def validate(state, pool):
    field = pool['field']
    if (not isinstance(field, dict) or set(field) != set(empty())
            or not isinstance(field['repairs'], dict)
            or any(not isinstance(field[k], list) for k in ('impacts', 'orders', 'battles', 'moves'))):
        raise ValueError('Field report schema')
    live = {r['piece'] for r in pool['closures'] if isinstance(r,dict) and type(r.get('piece')) is str
            and type(r.get('start')) is int and type(field['repairs'].get(r['piece'])) is int
            and r['start'] <= field['repairs'][r['piece']]}
    if (not field['repairs'].keys() <= live or any(type(n) is not int or not 1 <= n <= state.turn
                                                   for n in field['repairs'].values())):
        raise ValueError('Field repair receipt')

    for move in field['moves']:
        if (not isinstance(move, dict) or set(move) != {'origin','target','people'}
                or move['origin'] not in state.cities or move['target'] not in state.cities
                or type(move['people']) is not int or not 0 < move['people'] <= pool['recovery'].get(
                    move['origin'], {}).get('moved', {}).get(move['target'], 0)):
            raise ValueError('Invalid migration')
    for key in ('impacts', 'orders'):
        seen = set()
        for entry in field[key]:
            if (not isinstance(entry, dict) or entry.get('kind') not in ('march','convoy')
                    or type(entry.get('unit')) is not int or entry['unit'] < 1
                    or entry.get('owner') not in state.extension['command_books']['factions']
                    or (entry['kind'], entry['unit']) in seen):
                raise ValueError('Invalid field unit')
            seen.add((entry['kind'], entry['unit']))
            if key == 'orders':
                if (set(entry) != {'kind','unit','owner','action','city','piece'}
                        or entry['city'] not in state.cities or entry['action'] not in ACTIONS
                        or (entry['action'] == 'repair' and field['repairs'].get(entry['piece']) != state.turn)
                        or (entry['action'] != 'repair' and entry['piece'] is not None)):
                    raise ValueError('Invalid field order')
            elif (set(entry) != {'kind','unit','owner','route','origin','target','progress','degree','event',
                                  'aftershock','slide','rate','lost','cargo'}
                    or entry['origin'] not in state.cities or entry['target'] not in state.cities
                    or type(entry['lost']) is not int or entry['lost'] < 0
                    or not isinstance(entry['cargo'], dict)
                    or any(type(n) is not int or n < 0 for n in entry['cargo'].values())
                    or type(entry['degree']) is not int or not 6 <= entry['degree'] <= 9
                    or type(entry['progress']) is not int or not 0 < entry['progress'] < 10000
                    or type(entry['aftershock']) is not bool or type(entry['slide']) is not bool):
                raise ValueError('Invalid field impact')
    paid = set()
    for order in field['orders']:
        if order['action'] != 'repair':
            continue
        orders = state.extension['command_books']['factions'][order['owner']]['orders']
        if order['piece'] in paid or not any(r['kind'] == 'rebuild_city' and r['city'] == order['city']
                                               for r in orders):
            raise ValueError('Invalid repair payment')
        paid.add(order['piece'])
    if paid != {key for key, turn in field['repairs'].items() if turn == state.turn}:
        raise ValueError('Missing field repair payment')
    days = set()
    for entry in field['battles']:
        if (not isinstance(entry, dict) or set(entry) != {'battle','city','day','degree','aftershock',
                'fire','collapse','attackers','defenders'} or entry['city'] not in state.cities
                or type(entry['battle']) is not str or (entry['battle'],entry['day']) in days
                or entry['day'] not in (1, 2)
                or any(type(entry[k]) is not bool for k in ('fire','collapse','aftershock'))
                or any(type(entry[k]) is not int or entry[k] < 0 for k in ('degree','attackers','defenders'))):
            raise ValueError('Invalid field battle')
        days.add((entry['battle'],entry['day']))


ACTIONS = {'repair':'搶修', 'wait':'待援', 'retreat':'撤回', 'detour':'繞行'}
PRICE = 120


def warning(state, journey, spot, index):
    path = journey['quote']['path']
    start = path.index(spot[0])
    for i, leg in enumerate(journey['quote']['routes'][start:], start):
        current = i == start
        block = barrier_at(state, spot if current else (path[i],path[i+1],leg,0), index)
        if block:
            return dict(**block, origin=path[i], target=path[i+1], current=current)


def depot(state, owner, block):
    from . import command_books
    if not block['piece'] or not command_books.can_spend(state, owner, 'rebuild_city'):
        return
    # Only a friendly endpoint of the actual damaged leg may send a crew.
    ends = (block['origin'], block['target'])
    for key in ends if block['at'] <= 5000 else ends[::-1]:
        city = state.cities[key]
        if city.owner == owner and city.gold >= PRICE:
            return key


def alternatives(game, state, kind, row, here):
    from . import logistics, route_safety, transport_capacity
    from copy import copy
    owner = row['owner']
    if row['status'] == 'returning' or route_safety.managed(state, row):
        return {}
    if kind == 'march':
        if (len(row['history']) >= 16 or 'battle_return' in row or 'runan_recall' in row
                or row['kind'] != 'transfer' or row['supply']['retreat_requested']):
            return {}
    elif (row['delivery_done'] or 'return_leg' in row or row['target_march'] is not None
            or len(row['journeys']) >= logistics.RULES['max_journeys']
            or set(row).intersection(('regional','strategic','emergency','convoy_relief','road_relief','relief'))):
        return {}
    plans = {}
    for action, key in [('retreat',row['source']), ('detour',row['target'])]:
        target = state.cities[key]
        if key == here or target.owner != owner:
            continue
        if kind == 'march':
            quote = game._travel_path(state, here, key, owner, 'fastest', officers=row['officers'])
            if quote:
                plans[action] = ('fastest', quote)
        else:
            origin = copy(state.cities[here])
            origin.owner = owner
            choice = logistics._safe_quote(game, state, origin, target, row['route_policy'])
            if not choice:
                continue
            grain = row['cargo']['grain'] + row['journeys'][-1]['supply']['remaining']
            if grain > logistics.LIMIT:
                continue
            if transport_capacity.enforced(state, row):
                cap = transport_capacity.physical(game, state, choice[1])['physical_capacity']
                if cap is not None and grain > cap:
                    continue
            plans[action] = choice
    return plans


def ordered(field, kind, row):
    return any(o['kind'] == kind and o['unit'] == row['id'] for o in field['orders'])


def respond(game, state, kind, row, action, city, piece=None):
    from . import command_books
    field = state.extension['road_disasters']['field']
    if action == 'repair':
        command_books.spend(state, state.cities[city], 'rebuild_city')
        state.cities[city].gold -= PRICE
        field['repairs'][piece] = state.turn
    field['orders'].append(dict(kind=kind, unit=row['id'], owner=row['owner'], action=action,
                                city=city, piece=piece))
    if state.player in (row['owner'], 'observer'):
        game._note(state, f'{game.catalog.map_cities[city]["name"]} · {ACTIONS[action]} · '
                          f'{"運輸隊" if kind=="convoy" else "行軍"} {row["id"]}。')


def assist(game, state):
    """Once after command refresh, one multi-turn repair per AI faction.
    A repair invalidates the shared index immediately, even in the same tick.
    """
    from . import road_disasters as rd
    if not rd.active(state):
        return
    field = state.extension['road_disasters']['field']
    acted = {state.player, *(o['owner'] for o in field['orders'])}
    index = barriers(state)
    for kind, row, journey in columns(state):
        owner = row['owner']
        if owner in acted or journey['supply']['closed_tick'] is not None:
            continue
        spot = position(journey)
        block = spot and warning(state, journey, spot, index)
        if block and block['current'] and block['turns'] >= 2:
            city = depot(state, owner, block)
            if city and state.cities[city].gold >= PRICE*2:
                respond(game, state, kind, row, 'repair', city, block['piece'])
                index = barriers(state)
                acted.add(owner)


def execute(game, state, payload):
    from . import logistics
    if (not enabled(state) or state.phase != 'city' or state.player == 'observer'
            or set(payload) != {'kind','unit','action'} or type(payload['unit']) is not int
            or type(payload['action']) is not str or payload['action'] not in ACTIONS):
        raise GameError('無法執行此救災命令。')
    field = state.extension['road_disasters']['field']
    for kind, row, journey in columns(state):
        if (row['owner'] != state.player or row['id'] != payload['unit'] or kind != payload['kind']
                or ordered(field, kind, row) or journey['supply']['closed_tick'] is not None):
            continue
        spot = position(journey)
        block = spot and warning(state, journey, spot, barriers(state))
        if not block:
            break
        here, action = spot[0], payload['action']
        if action == 'repair':
            city = depot(state, state.player, block)
            if not city:
                break
            return respond(game, state, kind, row, action, city, block['piece'])
        if action == 'wait':
            # Confirm automatic waiting at the obstruction. Meals still run.
            return respond(game, state, kind, row, action, here)
        plan = not spot[3] and alternatives(game, state, kind, row, here).get(action)
        if not plan:
            break
        mode, quote = plan
        target = quote['path'][-1]
        status = 'returning' if action == 'retreat' else 'outbound'
        if kind == 'convoy':
            if not logistics._begin_journey(game,state,row,here,target,mode,quote,
                                           status=status,reason='route_blocked'):
                raise GameError('改道超出運輸容量。')
        elif action == 'retreat':
            game._execute_supply_retreat(state,row,here,target,quote,'route_blocked')
        else:
            game._redirect_march(state,row,here,target,quote,'outbound','outbound')
        return respond(game, state, kind, row, action, here)
    raise GameError('道路、隊伍或命令書已變動，請重新查看災情。')


def view(game, state):
    from . import regional_hazards
    weather = regional_hazards.current(state)
    field = state.extension['road_disasters']['field']
    index = barriers(state)
    result = dict(units=[], moves=field['moves'], battles=field['battles'], price=PRICE)
    for name in ('impacts','orders'):
        result[name] = [r for r in field[name] if state.player in ('observer',r['owner'])]
    affected = {(r['kind'],r['unit']) for r in result['impacts']}
    for kind, row, journey in columns(state):
        if state.player not in (row['owner'],'observer') or journey['supply']['closed_tick'] is not None:
            continue
        spot = position(journey)
        if not spot:
            continue
        block = warning(state, journey, spot, index)
        delay = regional_hazards.travel_delay(weather,spot[0],spot[1],spot[2]['mode'],
                                               'winter' in journey['supply']) if weather else 0
        if not delay and not block and (kind,row['id']) not in affected:
            continue
        item = dict(kind=kind, unit=row['id'], owner=row['owner'], origin=spot[0], target=spot[1],
                    progress=spot[3], block=block, plans={}, depot=None, can_order=False)
        if delay:
            item['delay'] = delay
        if block and state.phase == 'city' and row['owner'] == state.player and not ordered(field,kind,row):
            item['can_order'] = True
            item['depot'] = depot(state, row['owner'], block)
            if not spot[3]:
                item['plans'] = {key: q['path'] for key, (_,q) in
                                 alternatives(game,state,kind,row,spot[0]).items()}
        result['units'].append(item)
    return result


def battle_day(game, state, battle):
    """Once at deployment, then a local echo on day two for strong main shocks.
    Do not change the campaign clock or debit the strategic roster here.
    """
    if (not enabled(state) or state.phase != 'battle' or not battle['defenders']
            or battle['round'] not in (1,2) or battle['extended'].get('siege')):
        return
    from . import seismic_damage
    from . import battle_experience_v1
    records = state.extension['road_disasters']['field']['battles']
    day, key = battle['round'], battle['target']
    if any(r['battle'] == battle['id'] and r['day'] == day for r in records):
        return
    if day == 1:
        degree, _, after = local_degree(game.catalog.data['city_coordinates'][key], sources(state, state.turn))
        fire = any(e['turn'] == state.turn and e['kind'] == 'quake_damage'
                   and e['city_ids'] == [key] and {'fire','spread'}.intersection(e['details']['causes'])
                   for e in reversed(state.extension['events']['items']))
        if degree < 6 and not fire:
            return
    else:
        first = next((r for r in records if r['battle'] == battle['id']), None)
        if not first or first['degree'] < 7 or first['aftershock']:
            return
        degree, after, fire = first['degree']-1, True, False
    collapse = day == 1 and degree >= 7 and seismic_damage.wall_loss(state, key) >= 5
    report = dict(battle=battle['id'], city=key, day=day, degree=degree,
                  aftershock=after, fire=fire, collapse=collapse)
    for side in ('attackers','defenders'):
        rate = max(0, degree-5) + int(fire)*2 + int(collapse and side == 'defenders')*2
        lost = 0
        for unit in battle[side]:
            loss = min(max(0,unit['troops']-1), (unit['troops']*rate+99)//100)
            lost += loss
            unit['troops'] -= loss
            # Keep the replay strength in sync without crediting an enemy kill.
            if loss:
                battle_experience_v1.record(battle, 'loss', target=unit['id'],
                                            amount=loss, cause='seismic')
        report[side] = lost
    records.append(report)
    label = ('餘震' if after else '地震') + f'烈度 {degree}' if degree >= 6 else ''
    label += (' 城牆坍塌' if collapse else '') + (' 火災' if fire else '')
    message = f'第{day}日 {label} · 攻方損 {report["attackers"]}、守方損 {report["defenders"]}。'
    battle['log'].append(message)
    if state.player in ('observer',battle['attacker'],battle['defender']):
        game._note(state, message)
