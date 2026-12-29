"""Authoritative original-size tactical positions and shared maneuver points.

The image library supplies the recovered movement classes, never screen pixels.
Path searches, deployments and legal-action views are deterministic and draw no
campaign random numbers. Strategic command books are a separate resource.
"""
from copy import deepcopy
from functools import lru_cache
from heapq import heappop, heappush
import json
from pathlib import Path

from . import battle_command, battle_survey, troop_types, regional_hazards, historical_disasters
from .errors import GameError
from .officers import MAX_BATTLE_PARTICIPANTS, OFFICER_TROOP_CAP

SCHEMA = 'tk2-battle-tactical-v1'
VIEW_SCHEMA = 'tk2-battle-tactical-view-v1'
COLUMNS, ROWS, TILE_SIZE = 31, 19, 16
SIDES = ('attackers', 'defenders')
DEFAULT_MAP = 'original-09'  # Explicit fallback for controlled test city IDs.
ATTACK_COST = 2
# A direct challenge is a remake shortcut for original contact/挑発, not a
# separately recovered original tactical command. Exchanges do not charge AP.
DUEL_COST = ATTACK_COST
ALLY_CONTROL_REASON = '同盟部隊由盟軍指揮。'
TACTIC_COSTS = (6, 5, 4, 6, 7, 8, 8, 8, 10, 9, 9, 10, 10, 8, 12, 10)
DAILY_POINTS = (10, 16, 20, 24, 28, 32, 35, 37, 40, 42)
POINT_CAPS = (20, 26, 32, 36, 42, 46, 51, 53, 58, 60)
# Native class order: forest, sand/special ground, plain, water, mountain, camp.
# Each affinity has the <600 and >=600 soldier rows respectively.
MOVEMENT_COSTS = (
    ((2, 3, 1, 3, 3, 4), (3, 4, 2, 5, 5, 6)),
    ((3, 3, 2, 5, 2, 4), (5, 4, 3, 6, 3, 6)),
    ((3, 3, 2, 2, 4, 4), (5, 4, 3, 3, 6, 6)),
)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


@lru_cache(maxsize=1)
def _library():
    root = Path(__file__).resolve().parents[2]
    library = json.loads((root / 'game/assets/battlefields/index.json').read_text())
    bindings = json.loads((root / 'game/config/battlefield-city-bindings.json').read_text())
    if (library.get('schema') != 'tk2-original-battlefields-v1'
            or library.get('grid') != dict(columns=COLUMNS, rows=ROWS, tile_size=TILE_SIZE,
                                           width=COLUMNS*TILE_SIZE, height=ROWS*TILE_SIZE)
            or bindings.get('schema') != 'tk2-battlefield-city-bindings-v1'):
        raise ValueError('Invalid authoritative battlefield library')
    maps = {}
    for index in range(30):
        key = f'original-{index:02d}'
        row = library['maps'][key]
        classes, camps = row['classes'], row['camps']
        if (row['id'] != key or len(classes) != ROWS
                or any(len(line) != COLUMNS or any(not _int(cell, 0, 5) for cell in line) for line in classes)
                or len(camps) != 1 or any(not _int(camps[0][axis], 0, limit)
                    for axis, limit in (('x', COLUMNS-1), ('y', ROWS-1)))):
            raise ValueError('Invalid authoritative battlefield grid')
        services = tuple(dict(kind={'rice_shop':'market','weapon_shop':'armory','hospital':'hospital'}[service['kind']],
                              x=service['position']['x'], y=service['position']['y'])
                         for service in row['services'] if service['present'])
        maps[key] = dict(classes=tuple(tuple(line) for line in classes),
                         camp=(camps[0]['x'], camps[0]['y']), services=services)
    cities = {key: row['map_id'] for key, row in bindings['cities'].items()}
    if any(value not in maps for value in cities.values()):
        raise ValueError('Invalid authoritative battlefield binding')
    return maps, cities


def field_id(city):
    return _library()[1].get(city, DEFAULT_MAP)


def _field(battle):
    key = battle['extended']['tactical']['map_id']
    return battle_survey.field(key) if key.startswith('gis-') else _library()[0][key]


def _unit(battle, ident):
    ident = ident['id'] if isinstance(ident, dict) else ident
    return next(((side, unit) for side in SIDES for unit in battle[side]
                 if unit['id'] == ident), (None, None))


def player_side(state, battle):
    coalition = battle['extended'].get('coalition')
    if state.player == battle['attacker'] or coalition and state.player in coalition['provisions']:
        return 'attackers'
    if state.player == battle['defender']:
        return 'defenders'
    from .battle_reinforcements import supporting_side
    return supporting_side(battle)


def player_controls(state, battle, unit):
    if unit is None:
        return False
    if 'coalition' in battle['extended'] or 'reinforcements' in battle['extended']:
        return state.officers[unit['id']].faction_id == state.player
    return True


def _live(battle, unit):
    support = battle['extended']['support'].get(str(unit['id']), {})
    return (unit['troops'] > 0 and support.get('health', 1) > 0
            and str(unit['id']) not in battle['extended']['surrenders'])


def record_coalition_capture(battle, actor=None):
    extension = battle['extended']
    if ('coalition' not in extension or 'occupation' in extension
            or 'capture_actor' in extension or battle['outcome'] != 'victory'):
        return
    survivors = [unit['id'] for unit in battle['attackers'] if _live(battle, unit)]
    if survivors:
        extension['capture_actor'] = actor if actor in survivors else survivors[0]


def _troops(battle, side):
    return sum(unit['troops'] for unit in battle[side] if _live(battle, unit))


def daily_points(troops):
    if not _int(troops, 0, MAX_BATTLE_PARTICIPANTS * OFFICER_TROOP_CAP):
        raise ValueError('Invalid tactical soldier total')
    return DAILY_POINTS[min(troops // 1000, 9)]


def point_cap(troops):
    if not _int(troops, 0, MAX_BATTLE_PARTICIPANTS * OFFICER_TROOP_CAP):
        raise ValueError('Invalid tactical soldier total')
    return POINT_CAPS[min(troops // 1000, 9)]


def initialize(game, state, battle, *, directional=False, arrival_city=None):
    """Assign both armies distinct real cells; initialization never draws RNG."""
    if 'tactical' in battle['extended']:
        return battle['extended']['tactical']
    if battle_survey.enabled(state):
        map_id = battle_survey.identity(game.catalog,battle['target'])
        field = battle_survey.field(map_id)
        directional = True
    else:
        map_id = field_id(battle['target'])
        field = _library()[0][map_id]
    camp_x, camp_y = field['camp']
    anchors = dict(defenders=(camp_x, camp_y),
        attackers=(2 if camp_x >= COLUMNS//2 else COLUMNS-3, max(2, min(ROWS-3, camp_y))))
    occupied, positions = set(), {}
    if directional:
        from . import battle_deployment
        planned=battle_deployment.plan(game.catalog,battle,field,arrival_city=arrival_city)
        if planned is not None:
            positions=planned['positions']
            battle['extended']['deployment']=planned['provenance']
    for side in (() if positions else ('defenders', 'attackers')):
        ax, ay = anchors[side]
        candidates = [(x, y) for y in range(ROWS) for x in range(COLUMNS)
                      if field['classes'][y][x] in (0, 1, 2, 5)]
        candidates.sort(key=lambda p: (abs(p[0]-ax)+abs(p[1]-ay)
            + {2: 0, 1: 2, 0: 4, 5: 0}[field['classes'][p[1]][p[0]]], p[1], p[0]))
        chosen = [p for p in candidates if p not in occupied][:len(battle[side])]
        if len(chosen) != len(battle[side]):
            raise ValueError('Battlefield has insufficient deployment cells')
        # The defending commander keeps the recovered camp cell. Remaining
        # deployment is deterministic regional reuse, not claimed ROM placement.
        for unit, (x, y) in zip(battle[side], chosen):
            positions[str(unit['id'])] = dict(x=x, y=y)
            occupied.add((x, y))
    hazards = regional_hazards.current(state).get(battle['target'], {})
    cost = regional_hazards.penalty(hazards,1)
    if cost and battle['defenders']:
        label = '、'.join(name for k,name in regional_hazards.BATTLE_NAMES.items()
                         if k in hazards and regional_hazards.RULES[k][hazards[k]-1][2])
        battle['log'].append(f'戰場天候 · {label}，首日雙方機動力各減 {cost}。')
    military = {side: historical_disasters.military_cost(state,battle,side,1) for side in SIDES}
    if any(military.values()) and battle['defenders']:
        battle['log'].append('赤壁軍疫 · 曹軍前三日機動力每日少得 3 點，同日天候取重。')
    battle['extended']['tactical'] = dict(schema=SCHEMA, map_id=map_id,
        positions=positions, side='attackers',
        points={side: daily_points(_troops(battle, side))-max(cost,military[side]) for side in SIDES},
        passed={side: False for side in SIDES})
    return battle['extended']['tactical']


def validate(game, state, battle):
    from . import battle_placement,battle_auto_deployment
    row = battle['extended'].get('tactical')
    conversions=battle['extended'].get('defections',{})
    if not isinstance(conversions,dict) or any(not isinstance(value,dict) for value in conversions.values()):
        raise ValueError('Invalid battlefield conversion ledger')
    identities = {str(unit['id']) for side in SIDES for unit in battle[side]}
    if (not isinstance(row, dict) or set(row) != {'schema', 'map_id', 'positions', 'side', 'points', 'passed'}
            or row['schema'] != SCHEMA or row['map_id'] != (battle_survey.identity(game.catalog,battle['target'])
                if battle_survey.enabled(state) else field_id(battle['target']))
            or battle_survey.enabled(state) and 'deployment' not in battle['extended']
            or row['side'] not in SIDES or not isinstance(row['positions'], dict)
            or (not battle_placement.pending(battle) and set(row['positions']) != identities)
            or set(row['positions'])-identities
            or not isinstance(row['points'], dict) or set(row['points']) != set(SIDES)
            or any(not _int(value, 0, POINT_CAPS[-1]) for value in row['points'].values())
            or not isinstance(row['passed'], dict) or set(row['passed']) != set(SIDES)
            or any(type(value) is not bool for value in row['passed'].values())
            or row['passed'][row['side']]):
        raise ValueError('Invalid tactical battle state')
    if 'deployment' in battle['extended']:
        from . import battle_deployment
        battle_deployment.validate_provenance(game.catalog,battle,_field(battle),battle['extended']['deployment'])
    battle_placement.validate(game,state,battle)
    battle_auto_deployment.validate(game,state,battle)
    if 'capture_actor' in battle['extended']:
        claimant = battle['extended']['capture_actor']
        if ('coalition' not in battle['extended'] or battle['outcome'] != 'victory'
                or 'occupation' in battle['extended']
                or not any(type(claimant) is type(unit['id']) and claimant == unit['id']
                           and _live(battle, unit) for unit in battle['attackers'])):
            raise ValueError('Invalid coalition capture claimant')
    for side in SIDES:
        starts = [unit.get('start') for unit in battle[side]]
        original_starts = [unit.get('start') for current in SIDES for unit in battle[current]
            if battle['extended'].get('defections', {}).get(str(unit['id']), {}).get('original_side', current)==side]
        if (any(not _int(amount, 1, OFFICER_TROOP_CAP) for amount in starts)
                or any(not _int(amount, 1, OFFICER_TROOP_CAP) for amount in original_starts)
                or row['points'][side] > point_cap(max(sum(starts),sum(original_starts)))):
            # Casualties may lower tomorrow's cap below today's lawful carried
            # balance. The immutable opening army is still an absolute ceiling.
            raise ValueError('Tactical points exceed the opening army cap')
    seen = set()
    units = {str(unit['id']): unit for side in SIDES for unit in battle[side]}
    for key, point in row['positions'].items():
        if (not isinstance(point, dict) or set(point) != {'x', 'y'}
                or not _int(point['x'], 0, COLUMNS-1) or not _int(point['y'], 0, ROWS-1)):
            raise ValueError('Invalid or overlapping tactical position')
        if _live(battle, units[key]):
            if (point['x'], point['y']) in seen:
                raise ValueError('Invalid or overlapping tactical position')
            seen.add((point['x'], point['y']))


def _action_reason(battle, actor, side=None):
    from . import battle_placement
    if battle_placement.pending(battle):
        return battle_placement.REASON
    own, unit = _unit(battle, actor)
    row = battle['extended'].get('tactical')
    if unit is None or not _live(battle, unit):
        return '請選擇仍可作戰的部隊。'
    if row is None:
        return ''
    if side is not None and own != side:
        return '請選擇本方部隊。'
    if battle['outcome'] or battle['extended']['duel']:
        return '請先完成目前的戰鬥操作。'
    if battle['extended'].get('siege'):
        return '請先完成目前的攻城戰。'
    if own != row['side'] or row['passed'][own]:
        return '目前不是本方的戰術行動階段。'
    return ''


def attack_reason(battle, actor, target, side):
    if 'tactical' not in battle['extended']:
        return ''
    reason = _action_reason(battle, actor, side)
    own, acting = _unit(battle, actor)
    other, victim = _unit(battle, target)
    if reason:
        return reason
    if other == own or victim is None or not _live(battle, victim):
        return '請選擇有效的敵方部隊。'
    row = battle['extended']['tactical']
    if row['points'][side] < ATTACK_COST:
        return '本方機動力不足。'
    first, second = row['positions'][str(acting['id'])], row['positions'][str(victim['id'])]
    if abs(first['x']-second['x']) + abs(first['y']-second['y']) != 1:
        return '必須移動至敵軍上下左右相鄰的位置才能攻擊。'
    return ''


def move_reason(battle, actor, side=None):
    reason=_action_reason(battle,actor,side)
    if reason:
        return reason
    from .battle_conditions import movement_blocked, kind
    if movement_blocked(battle,actor['id'] if isinstance(actor,dict) else actor):
        if kind(battle,actor['id'] if isinstance(actor,dict) else actor)=='qimen':
            return '本隊受奇門遁甲影響，不能移動；仍可攻擊或施計。'
        if kind(battle,actor['id'] if isinstance(actor,dict) else actor)=='chain':
            return '本隊受連環影響，不能移動；仍可攻擊或施計。'
        return '本隊受虛兵影響，不能移動；仍可攻擊或施計。'
    return ''


def tactic_range_reason(battle, actor, target, tid):
    if 'tactical' not in battle['extended']:
        return ''
    if not _int(tid, 0, len(TACTIC_COSTS)-1):
        return '計略編號無效。'
    reason = _action_reason(battle, actor)
    if reason:
        return reason
    side, acting = _unit(battle, actor)
    points = battle['extended']['tactical']['points'][side]
    distances = (None if tid == 11 or points < TACTIC_COSTS[tid]
                 else _tactic_distances(battle, side, acting, target))
    return _range_reason(tid, points, distances)


def tactics_in_range(battle, actor, target, learned):
    """Read the live pair once. No result survives a move, cast or change of side."""
    if _action_reason(battle, actor):
        return []
    side, acting = _unit(battle, actor)
    points = battle['extended']['tactical']['points'][side]
    distances = _tactic_distances(battle, side, acting, target)
    return [tid for tid in range(learned) if not _range_reason(tid, points, distances)]


def _tactic_distances(battle, side, acting, target):
    other, victim = _unit(battle, target)
    if other == side or victim is None or not _live(battle, victim):
        return None
    positions = battle['extended']['tactical']['positions']
    first, second = positions[str(acting['id'])], positions[str(victim['id'])]
    return abs(first['x']-second['x']), abs(first['y']-second['y'])


def _range_reason(tid, points, distances):
    if points < TACTIC_COSTS[tid]:
        return '本方機動力不足。'
    if tid == 11:  # Ambush is cast on the actor; the old UI target is ignored.
        return ''
    if distances is None:
        return '請選擇有效的敵方部隊。'
    dx, dy = distances
    if tid in (6, 9, 13) and dx+dy != 1:
        return '此計略必須與敵軍上下左右相鄰。'
    if max(dx, dy) > 5:
        return '目標超出計略的五格範圍。'
    return ''


def tile_class(battle, actor):
    """Native movement class of a unit's actual authoritative visible cell."""
    _, unit = _unit(battle, actor)
    if unit is None:
        raise ValueError('Unknown tactical unit')
    point = battle['extended']['tactical']['positions'][str(unit['id'])]
    return _field(battle)['classes'][point['y']][point['x']]


def siege_context(battle, actor, target):
    """Freeze the actual occupied castle cell for this one contact encounter.

    A commander identity or the target city's strategic terrain does not make
    a siege: a combatant must stand on the recovered native class5 cell. The
    receipt is presentation-only and is captured before any later AI movement.
    Old arithmetic-only battles have no grid and keep their existing payload.
    """
    row = battle['extended'].get('tactical')
    if row is None:
        return None
    for value in (target, actor):
        _, unit = _unit(battle, value)
        if unit is not None and tile_class(battle, unit) == 5:
            return dict(fort=unit['id'], map_id=row['map_id'],
                        cell=deepcopy(row['positions'][str(unit['id'])]))
    return None


def encounter_context(battle, actor, target):
    """Every real contact enters the same soldier service; class5 adds walls."""
    context = siege_context(battle, actor, target)
    if context is not None:
        return dict(context, mode='siege')
    row = battle['extended'].get('tactical')
    if row is None:
        return None
    _, unit = _unit(battle, target)
    return dict(mode='field', fort=None, map_id=row['map_id'],
                cell=deepcopy(row['positions'][str(unit['id'])]))


def tactic_terrain_reason(battle, actor, target, tid):
    """Recovered player target qualifiers; damage and chance stay elsewhere."""
    side, acting = _unit(battle, actor)
    other, victim = _unit(battle, target)
    source_class = tile_class(battle, acting)
    if tid == 11:
        if source_class != 0:
            return '十面埋伏需要本隊位於森林。'
        from . import field_ambush
        if field_ambush.SLOTS in battle['extended']:
            if side in battle['extended'][field_ambush.SLOTS] or acting['troops'] < field_ambush.COST:
                return '本方已有伏兵，或設伏兵力不足100。'
            return ''
        if acting['troops'] < 100 or battle['extended']['ambush']:
            return '設伏需要至少100兵，且目前沒有伏兵。'
        return ''
    if victim is None:
        return '請選擇有效的敵方部隊。'
    target_class = tile_class(battle, victim)
    if tid in (7, 10, 12, 14):
        positions = battle['extended']['tactical']['positions']
        point = positions[str(victim['id'])]
        neighbors = [unit for unit in battle[other] if unit['id'] != victim['id'] and _live(battle, unit)
            and abs(positions[str(unit['id'])]['x']-point['x'])
                + abs(positions[str(unit['id'])]['y']-point['y']) == 1]
    if tid == 0 and target_class not in (0, 2):
        return '火計的目標必須位於森林或平地。'
    if tid in (1, 2, 3) and target_class not in (0, 4):
        return '此計略的目標必須位於森林或山地。'
    if tid == 4 and target_class != 3:
        return '亂水的目標必須位於河流。'
    if tid == 5 and victim['id'] != battle[other][0]['id']:
        return '火箭只能以敵方主將為目標。'
    if tid == 6 and target_class != 5:
        return '偽擊轉殺的目標必須位於城砦。'
    if tid == 7 and (target_class not in (0, 4) or not neighbors):
        return '共殺的目標須位於森林或山地，且四鄰另有敵隊。'
    if tid == 8 and target_class == 5:
        return '籠絡不能以城砦內的部隊為目標。'
    if tid == 9 and (source_class not in (4, 5) or target_class == 5):
        return '落石須由山地或城砦發動，且目標不能位於城砦。'
    if tid in (10, 12) and (target_class != 3 or not any(tile_class(battle, unit) == 3 for unit in neighbors)):
        return '此計略的目標及其四鄰另一敵隊都必須位於河流。'
    if tid == 13 and source_class != 5:
        return '連弩須由城砦發動。'
    if tid == 14 and (target_class == 5 or not any(tile_class(battle, unit) != 5 for unit in neighbors)):
        return '劫火的目標不能位於城砦，且四鄰須另有非城砦敵隊。'
    if tid == 15 and target_class in (3, 5):
        return '奇門遁甲不能以河流或城砦內的部隊為目標。'
    return ''


def affected_units(battle, target, tid, foe):
    """Spatial victim order only; callers retain all actual damage/RNG rules."""
    _, victim = _unit(battle, target)
    if victim is None or victim not in battle[foe] or not _live(battle, victim):
        return []
    if 'tactical' not in battle['extended'] or tid not in (7, 10, 12, 14):
        return [victim]
    positions = battle['extended']['tactical']['positions']
    occupied = {(positions[str(unit['id'])]['x'], positions[str(unit['id'])]['y']): unit
        for unit in battle[foe] if _live(battle, unit)}
    origin = positions[str(victim['id'])]
    source = (origin['x'], origin['y'])

    def neighbors(point):
        x, y = point
        return ((x-1, y), (x+1, y), (x, y-1), (x, y+1))

    if tid == 7:
        return [victim] + [occupied[point] for point in neighbors(source) if point in occupied]
    queue, seen, result = [source], {source}, []
    for point in queue:
        unit = occupied.get(point)
        if unit is None or tile_class(battle, unit) == 5:
            continue
        if tid == 14 or tile_class(battle, unit) == 3:
            result.append(unit)
        # Non-water enemy units can conduct the connected effect. Only camp
        # cells cut propagation; final water filtering is deliberately later.
        x, y = point
        # Recovered connected-area queue order differs from the cross above.
        for next_point in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if next_point in occupied and next_point not in seen:
                seen.add(next_point)
                queue.append(next_point)
    return result


def movement_costs(state, unit):
    officer=state.officers[unit['id']]
    affinity = troop_types.effective_affinity(officer.person_id,officer.profile.terrain_affinity)
    if not _int(affinity, 0, 2):
        raise ValueError('Invalid movement affinity or terrain')
    return MOVEMENT_COSTS[affinity][int(unit['troops'] >= 600)]


def movement_cost(state, unit, terrain):
    if not _int(terrain, 0, 5):
        raise ValueError('Invalid movement affinity or terrain')
    return movement_costs(state, unit)[terrain]


# A row-major heap index breaks ties by y then x, exactly as the move quote.
# Only the board shape is shared. No prices, positions or blockers survive a query.
_CELLS = tuple((x, y) for y in range(ROWS) for x in range(COLUMNS))
_NEIGHBORS = tuple(
    tuple(ny*COLUMNS + nx for nx, ny in ((x, y-1), (x-1, y), (x+1, y), (x, y+1))
          if 0 <= nx < COLUMNS and 0 <= ny < ROWS)
    for x, y in _CELLS
)


def _blockers(battle):
    # A view is read-only. Rebuild after every submitted move, death or conversion.
    cells=bytearray(len(_CELLS))
    positions=battle['extended']['tactical']['positions']
    for side in SIDES:
        for unit in battle[side]:
            p=positions.get(str(unit['id']))
            if p and _live(battle,unit):
                cells[p['y']*COLUMNS+p['x']]=1
    return cells


def _paths(state, battle, actor, budget=None, *, destination=None, blockers=None):
    """Search one move to its first optimal arrival, or the entire reachable field."""
    side, unit = _unit(battle, actor)
    if unit is None:
        raise GameError('請選擇有效的部隊。')
    row = battle['extended']['tactical']
    start = row['positions'][str(unit['id'])]
    source = (start['x'], start['y'])
    seen = _blockers(battle) if blockers is None else blockers.copy()
    field = _field(battle)
    classes = field['classes']  # _library validates all terrain codes on load.
    costs = movement_costs(state, unit)
    enemy_camp = field['camp'] if side == 'attackers' else None
    distances, previous = {source: 0}, {}
    queue = [(0, source[1]*COLUMNS + source[0])]
    while queue:
        cost, index = heappop(queue)
        here = _CELLS[index]
        # The castle is a legal destination, never a corridor.
        if here == enemy_camp and here != source:
            continue
        for neighbor in _NEIGHBORS[index]:
            if seen[neighbor]:
                continue
            # Every arrival pays the same destination cost. The first popped
            # predecessor is cheapest, even when this step exceeds the budget.
            seen[neighbor] = 1
            point = _CELLS[neighbor]
            nx, ny = point
            proposed = cost + costs[classes[ny][nx]]
            if budget is not None and proposed > budget:
                continue
            distances[point] = proposed
            previous[point] = here
            if point == destination:
                return source, distances, previous
            heappush(queue, (proposed, neighbor))
    return source, distances, previous


def move_quote(game, state, battle, actor, x, y):
    if not _int(x, 0, COLUMNS-1) or not _int(y, 0, ROWS-1):
        raise GameError('移動目的地超出戰場邊界。')
    side, unit = _unit(battle, actor)
    reason = move_reason(battle, actor, side)
    if reason:
        raise GameError(reason)
    destination = (x, y)
    source, distances, previous = _paths(state, battle, actor, destination=destination)
    if destination == source:
        raise GameError('請選擇不同的移動目的地。')
    if destination not in distances:
        raise GameError('目的地已被占據或沒有可通行的路徑。')
    cost = distances[destination]
    if cost > battle['extended']['tactical']['points'][side]:
        raise GameError('本方機動力不足。')
    path = [destination]
    while path[-1] != source:
        path.append(previous[path[-1]])
    path.reverse()
    return dict(path=[dict(x=px, y=py) for px, py in path], cost=cost,
                **{'from': dict(x=source[0], y=source[1]), 'to': dict(x=x, y=y)})


def spend(battle, side, cost):
    row = battle['extended']['tactical']
    if (side not in SIDES or row['side'] != side or row['passed'][side]
            or not _int(cost, 1, POINT_CAPS[-1]) or row['points'][side] < cost):
        raise GameError('本方機動力不足，或目前不是本方的行動階段。')
    row['points'][side] -= cost


def move(game, state, battle, actor, x, y):
    quote = move_quote(game, state, battle, actor, x, y)
    side, unit = _unit(battle, actor)
    spend(battle, side, quote['cost'])
    battle['extended']['tactical']['positions'][str(unit['id'])] = dict(x=x, y=y)
    return quote


def end_side(state, battle):
    row = battle['extended']['tactical']
    side = row['side']
    row['passed'][side] = True
    advanced = all(row['passed'].values())
    if advanced:
        battle['round'] += 1
        hazards = regional_hazards.current(state).get(battle['target'], {})
        cost = regional_hazards.penalty(hazards, battle['round'])
        for key in SIDES:
            troops = _troops(battle, key)
            illness = historical_disasters.military_cost(state,battle,key,battle['round'])
            row['points'][key] = min(point_cap(troops), row['points'][key] + daily_points(troops)-max(cost,illness))
            row['passed'][key] = False
        row['side'] = 'attackers'
    else:
        row['side'] = 'defenders' if side == 'attackers' else 'attackers'
    return dict(advanced_day=advanced, side=row['side'], round=battle['round'],
                timed_out=battle['round'] > 30)


def view(game, state, battle):
    if not battle or 'tactical' not in battle['extended']:
        return None
    from .campaign_expansion import TACTICS
    from .tactical_ai import tactic_reasons
    row = battle['extended']['tactical']
    own = player_side(state, battle) or 'defenders'
    foe = 'defenders' if own == 'attackers' else 'attackers'
    terrain = game.catalog.map_cities[battle['target']]['terrain']
    from . import battle_placement
    placement = battle_placement.view(game,state,battle)
    from . import battle_auto_deployment
    automatic = battle_auto_deployment.view(game,state,battle)
    placing = bool(placement and placement['pending'])
    actors = {}
    from . import battle_allegiance
    capacity = battle_allegiance.receivers(state) if not placing else None
    blockers = None
    for actor in battle[own]:
        if placing or not player_controls(state, battle, actor):
            reason = battle_placement.REASON if placing else ALLY_CONTROL_REASON
            actors[str(actor['id'])] = dict(can_act=False,reason=reason,
                move_reason=reason,facility=None,reachable=[],
                attack_targets=[],duel_targets=[],tactic_targets={str(tid):[] for tid in range(len(TACTICS))},
                attack_reasons={},duel_reasons={},tactic_reasons={},tactic_previews={})
            continue
        reason = _action_reason(battle, actor, own)
        can_act = not reason and row['points'][own] > 0 and state.phase == 'battle'
        cells = []
        movement_reason=move_reason(battle,actor,own)
        if can_act and not movement_reason:
            if blockers is None:
                blockers=_blockers(battle)
            source, distances, _ = _paths(state, battle, actor, row['points'][own],blockers=blockers)
            cells = [dict(x=x, y=y, cost=cost) for (x, y), cost in sorted(distances.items(),
                key=lambda item: (item[0][1], item[0][0])) if (x, y) != source]
        attack_reasons = {str(target['id']): attack_reason(battle, actor, target, own) for target in battle[foe]}
        duel_reasons = {key: value or ('受擾亂部隊不能挑戰單挑。'
            if battle['extended']['support'][str(actor['id'])]['stunned'] else '')
            for key, value in attack_reasons.items()}
        reasons_by_tactic = tactic_reasons(state,battle,actor,own,foe,reason,capacity)
        from . import battle_services, tactic_effects
        previews={str(tid): {str(target['id']): tactic_effects.preview(state,battle,actor,target,own,foe,tid)
                   for target in battle[foe] if not reasons_by_tactic[str(tid)][str(target['id'])]}
                  for tid in range(len(TACTICS)) if tid!=11}
        actors[str(actor['id'])] = dict(can_act=bool(can_act), reason=reason,
            move_reason=movement_reason,
            facility=battle_services.quote(game,state,battle,actor,own) if can_act else None,
            reachable=cells,
            attack_targets=[u['id'] for u in battle[foe] if not attack_reasons[str(u['id'])]],
            duel_targets=[u['id'] for u in battle[foe] if not duel_reasons[str(u['id'])]],
            tactic_targets={tid: [u['id'] for u in battle[foe] if not reasons[str(u['id'])]]
                            for tid, reasons in reasons_by_tactic.items()},
            attack_reasons=attack_reasons, duel_reasons=duel_reasons, tactic_reasons=reasons_by_tactic,
            tactic_previews=previews)
    encounter = battle['extended'].get('siege')
    command = {}
    if encounter:
        from .siege import contact_panels
        for ident, panel in contact_panels(state, battle, encounter).items():
            command[str(ident)] = dict(leadership=panel.leadership, power=panel.power, counter=panel.counter,**(dict(synergy=panel.synergy,ally=panel.ally) if panel.synergy else {}))
            if encounter['fort'] == ident and any(u['id'] == ident for u in battle['defenders']):
                command[str(ident)].update(governor=battle_command.governor(state, battle['target']),
                                           resistance=2 * panel.counter - battle_command.BASE)
    else:
        units = battle['attackers'] + battle['defenders']
        command = {str(i): dict(leadership=p.leadership, power=p.power,**(dict(synergy=p.synergy,ally=p.ally) if p.synergy else {}))
                   for i, p in battle_command.panels(state, battle, units).items()}
    return dict(schema=VIEW_SCHEMA, battle_id=battle['id'], round=battle['round'], map_id=row['map_id'],
        command_panels=command,
        grid=dict(columns=COLUMNS, rows=ROWS, tile_size=TILE_SIZE), side=row['side'],
        camp=dict(zip(('x','y'),_field(battle)['camp'])), facilities=[dict(service) for service in _field(battle).get('services',())],
        maximum_troops=OFFICER_TROOP_CAP, deployment=deepcopy(battle['extended'].get('deployment')),placement=placement,
        auto_deployment=automatic,
        **({'survey':deepcopy(_field(battle)['survey'])} if battle_survey.enabled(state) else {}),
        **({'player_side': own} if 'coalition' in battle['extended'] or 'reinforcements' in battle['extended'] else {}),
        points=deepcopy(row['points']), caps={side: point_cap(_troops(battle, side)) for side in SIDES},
        can_end=not placing and state.phase == 'battle' and row['side'] == own and not battle['extended']['duel'],
        attack_cost=ATTACK_COST, duel_cost=DUEL_COST, tactic_costs=list(TACTIC_COSTS), actors=actors)
