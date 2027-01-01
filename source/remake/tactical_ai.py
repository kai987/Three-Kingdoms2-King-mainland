"""Deterministic battle choices over the same legal actions used by the player.

Scores describe expected effects, never sampled future results. No candidate
reads or advances the campaign RNG, and neither side receives hidden bonuses.
"""
from functools import lru_cache
from math import fsum
import json
from pathlib import Path

from .officers import ref_sort_key, experience_tier
from . import ai_core, battle_command


@lru_cache(maxsize=1)
def _learnability():
    path = Path(__file__).resolve().parents[2] / 'game/config/references/original-battle-tactics-v1.json'
    data = json.loads(path.read_text())['confirmed']['learnability']
    bands = data['ordinary_intellect_bands']
    if [(row['minimum_intellect'], row['maximum_tactic_id']) for row in bands] != [(0, 1), (40, 3), (60, 5), (75, 7), (85, 9)]:
        raise ValueError('Invalid original tactic learnability bands')
    special = {}
    for group in data['special_groups']:
        thresholds = tuple((row['minimum_tier'], row['maximum_tactic_id']) for row in group['minimum_tiers'])
        if not thresholds or any(type(tier) is not int or not 0 <= tier <= 7
                or type(maximum) is not int or not 0 <= maximum <= 15 for tier, maximum in thresholds):
            raise ValueError('Invalid original special tactic tiers')
        for person in group['people']:
            ident = person['person_id']
            if not isinstance(ident, str) or ident in special:
                raise ValueError('Invalid original special tactic identity')
            special[ident] = thresholds
    if len(special) != 21:
        raise ValueError('Invalid original special tactic roster')
    return tuple((row['minimum_intellect'], row['maximum_tactic_id']) for row in bands), special


def maximum_tactic(officer):
    bands, special = _learnability()
    maximum = next(maximum for minimum, maximum in reversed(bands) if officer.profile.intellect >= minimum)
    tier = getattr(officer, 'tier', None)
    if tier is None:
        tier = experience_tier(getattr(officer, 'experience', 0))
    for minimum, value in special.get(getattr(officer, 'person_id', None), ()):
        if tier >= minimum:
            maximum = value
    return maximum


def _support(battle, unit):
    return battle['extended']['support'][str(unit['id'])]


def _active(battle, side):
    return [unit for unit in battle[side] if unit['troops'] > 0
            and _support(battle, unit)['health'] > 0
            and str(unit['id']) not in battle['extended']['surrenders']]


def _caster_target_reason(state, battle, actor, target, own, foe):
    if state.phase != 'battle' or battle['outcome']:
        return '当前没有待操作的战斗。'
    if battle['extended']['duel']:
        return '请先完成或退出当前单挑。'
    if actor not in _active(battle, own) or target not in _active(battle, foe):
        return '请选择未行动的本方部队与有效敌军。'
    if _support(battle, actor)['stunned']:
        return '该部队受扰乱，不能施计；可执行普通行动恢复。'
    return ''


def _effect_reason(state, battle, actor, target, own, terrain, tactic, in_range_id=None):
    _, cost, effect, _ = tactic
    if effect=='surrender':
        from .battle_allegiance import reason
        failure=reason(state,battle,target,own,actor=actor)
        if failure:return failure
    if 'tactical' in battle['extended']:
        from . import battle_grid
        from .campaign_expansion import TACTICS
        tid = in_range_id
        if tid is None:
            tid = next((index for index, row in enumerate(TACTICS) if row == tactic), None)
            if tid is None:
                return '計略編號無效。'
            if tid > maximum_tactic(state.officers[actor['id']]):
                return '此武將尚未習得這項計略。'
            reason = battle_grid.tactic_range_reason(battle, actor, target, tid)
            if reason:
                return reason
        return battle_grid.tactic_terrain_reason(battle, actor, target, tid)
    if _support(battle, actor)['energy'] < cost:
        return '计略气力不足。'
    if effect in {'water', 'chain', 'flood'} and terrain != 'water':
        return '此计略需要水地形。'
    if effect == 'rock' and terrain != 'mountain':
        return '落石需要山地形。'
    if effect in {'fire', 'inferno', 'trap'} and terrain == 'water':
        return '该地形不能使用此计略。'
    if effect == 'ambush' and (actor['troops'] < 100 or battle['extended']['ambush']):
        return '设伏需要至少100兵，且当前没有伏兵。'
    return ''


def tactic_reason(state, battle, actor, target, own, foe, terrain, tactic):
    """Player-compatible legality; usefulness (e.g. an empty granary) is scored."""
    return (_caster_target_reason(state, battle, actor, target, own, foe)
            or _effect_reason(state, battle, actor, target, own, terrain, tactic))


def tactic_reasons(state,battle,actor,own,foe,action_reason,capacity):
    # Preserve the precise rejection priority of tactic_reason, including
    # persuasion before learnability. No target or AP quote escapes this view.
    from . import battle_grid as grid
    from .campaign_expansion import TACTICS
    from . import battle_allegiance
    result={str(i):{} for i in range(len(TACTICS))}
    points=battle['extended']['tactical']['points'][own]
    learned=maximum_tactic(state.officers[actor['id']])
    for target in battle[foe]:
        key=str(target['id'])
        common=_caster_target_reason(state,battle,actor,target,own,foe)
        distances=None if common or action_reason else grid._tactic_distances(battle,own,actor,target)
        for i,tactic in enumerate(TACTICS):
            reason=common
            if not reason and tactic[2]=='surrender':
                reason=battle_allegiance.reason(state,battle,target,own,actor=actor,capacity=capacity)
            if not reason:
                if i>learned:
                    reason='此武將尚未習得這項計略。'
                else:
                    reason=(action_reason or grid._range_reason(i,points,distances)
                            or grid.tactic_terrain_reason(battle,actor,target,i))
            result[str(i)][key]=reason
    return result


def legal_tactics(state, battle, actor, target, own, foe, terrain, tactics):
    if _caster_target_reason(state, battle, actor, target, own, foe):
        return []
    if 'tactical' in battle['extended']:
        from .campaign_expansion import TACTICS
        if tactics is TACTICS:
            from .battle_grid import tactics_in_range
            learned = maximum_tactic(state.officers[actor['id']]) + 1
            return [tid for tid in tactics_in_range(battle, actor, target, learned)
                    if not _effect_reason(state, battle, actor, target, own, terrain, tactics[tid], tid)]
    return [index for index, tactic in enumerate(tactics)
            if not _effect_reason(state, battle, actor, target, own, terrain, tactic)]


def expected_attack(battle, actor, target, damage_percent=32, *, command=battle_command.NEUTRAL_PAIR):
    """Average all 21 ordinary damage spreads without consuming a random draw."""
    # Both regular forces use the reference 80 band, (80+40)/(80+80).
    denominator = 40000
    base = actor['troops'] * 3 * damage_percent
    guarded = _support(battle, target)['guard'] > 0
    values = [max(1, base * spread // denominator)
              for spread in range(90, 111)]
    morale = _support(battle, actor).get('morale',70)
    factor = max(80,min(110,100+(morale-70)//3))
    spirit = _support(battle, actor).get('garrison_spirit', 100)
    values = [min(target['troops'], max(1, battle_command.losses(max(1, value*factor*spirit//10000), command)))
              for value in values]
    if guarded:
        values = [max(1, value // 2) for value in values]
    return sum(values) / len(values)


def expected_contact_exchange(battle, actor, target, damage_percent=32, *, command=battle_command.NEUTRAL_PAIR):
    """Score the encounter and its surviving reply, without sampling either.

    AI evaluation uses mean outgoing loss, then conservatively rounds the
    surviving defender upward. Actual damage still draws each real blow in
    order; this estimate never resolves or pre-rolls that command.
    """
    if _support(battle, actor)['stunned']:
        return 0, 0
    outgoing = expected_attack(battle, actor, target, damage_percent, command=command)
    remaining = target['troops'] - int(outgoing)
    if remaining <= 0 or _support(battle, target)['stunned']:
        return outgoing, 0
    replying = dict(target, troops=remaining)
    return outgoing, expected_attack(battle, replying, actor, damage_percent, command=command[::-1])


def _chance(state, actor, target, effect, battle=None):
    opponent = state.officers[target['id']]
    if effect == 'ambush' or effect == 'guard' and not (
            battle is not None and 'tactical' in battle['extended']):
        return 1.0
    if effect == 'surrender':
        from .tactic_effects import conversion_chance
        return conversion_chance(state.officers[actor['id']], opponent,state=state) / 100
    from .tactic_effects import general_chance,success_chance
    return (success_chance(state,battle,actor,target) if battle is not None
            else general_chance(state.officers[actor['id']],opponent)) / 100


def _loss_value(unit, amount):
    # Routing a unit also removes its future actions. No fictitious troops are
    # added to the actual result; this is only a deterministic choice weight.
    return min(unit['troops'], amount) + (24 if amount >= unit['troops'] else 0)


def _ration_nutrition(state,battle,side):
    from . import battle_supply
    ledger=battle['extended'].get('supply')
    credit=ledger['sides'][side]['credit_units']//battle_supply.credit_scale(ledger) if ledger else 0
    return battle_supply.available(state,battle,side)*battle_supply.denominator()+credit


def _wins_by_waiting(state,battle,own,foe):
    """Close a certain modern ration win instead of opening another fight."""
    row=battle['extended'].get('tactical')
    if (state.phase!='battle'or battle['outcome']or battle['extended']['duel']
            or battle['extended'].get('siege')or row is None or row['side']!=own
            or row['passed'][own]or not row['passed'][foe]):return False
    from . import battle_supply
    own_units=battle_supply.daily_units(battle,own)
    foe_units=battle_supply.daily_units(battle,foe)
    if not own_units or not foe_units or _ration_nutrition(state,battle,foe)>=foe_units:return False
    return own=='defenders'or _ration_nutrition(state,battle,own)>=own_units


def _fire_supply_value(state,battle,own,foe,intellect):
    """Remake AI heuristic: useful ration days and incremental next-day rout.

    The recovered fire formula remains elsewhere. This policy neither claims
    to reproduce the original AI nor samples a successful future fire. Eaten
    fractional credit survives destruction; spare food beyond the remaining
    battle period has no artificial day-denial value.
    """
    from . import battle_supply
    from .tactic_effects import fire_arrow_requested
    days_left=max(0,31-battle['round'])
    units=battle_supply.daily_units(battle,foe)
    if not days_left or not units:return 0
    before=_ration_nutrition(state,battle,foe)
    # An opponent already unable to eat needs no further fire to be routed.
    if before<units:return 0
    own_fed=_ration_nutrition(state,battle,own)>=battle_supply.daily_units(battle,own)
    army=sum(_loss_value(unit,unit['troops'])for unit in _active(battle,foe))
    grain=battle_supply.available(state,battle,foe)
    before_days=min(days_left,before/units)
    passed=battle['extended'].get('tactical',{}).get('passed',{}).get(foe,False)
    values=[]
    for roll in range(5):
        loss=min(grain,fire_arrow_requested(grain,intellect,roll))
        after=before-loss*battle_supply.denominator()
        value=army*(before_days-min(days_left,after/units))/days_left
        if after<units:
            if own=='attackers'and not own_fed:
                # Both hungry still means the attacker retreats, not a win.
                value=0
            else:
                # A side still to act can obtain supplies or end the battle;
                # give pressure credit rather than assume a forced withdrawal.
                value+=army*(1 if passed else .35)
        values.append(value)
    return sum(values)/len(values)


def _movement_lock_value(battle,target,own,foe,count):
    """Author-adapted movement denial, not a canceled attack or original AI.

    A geometric approach estimate keeps this bounded without one Dijkstra per
    caster/target. Counts are native day-boundary scans: a defending cast loses
    its first scan before the affected attacker receives its next turn.
    """
    from . import battle_grid as grid,battle_conditions
    if battle_conditions.remaining(battle,target['id']):return 0
    row=battle['extended'].get('tactical')
    if row is None:return 0
    phases=min(max(0,count-int(own=='defenders')),
               max(0,31-battle['round']-int(own=='defenders')))
    if not phases:return 0
    positions=row['positions'];point=positions[str(target['id'])]
    start=point['x'],point['y']
    occupied={(positions[str(unit['id'])]['x'],positions[str(unit['id'])]['y'])
              for side in grid.SIDES for unit in _active(battle,side)if unit['id']!=target['id']}
    neighbors=((start[0]-1,start[1]),(start[0]+1,start[1]),(start[0],start[1]-1),(start[0],start[1]+1))
    if not any(0<=x<grid.COLUMNS and 0<=y<grid.ROWS and(x,y)not in occupied for x,y in neighbors):return 0
    friends=_active(battle,own)
    if not friends:return 0
    distance=min(abs(start[0]-positions[str(unit['id'])]['x'])
                 +abs(start[1]-positions[str(unit['id'])]['y'])for unit in friends)
    camp=grid._field(battle)['camp']
    if foe=='attackers'and camp not in occupied and abs(start[0]-camp[0])+abs(start[1]-camp[1])==1:
        # An empty castle can be occupied in one macro step even while an
        # opposing army is adjacent. This rewards denying entry, not damage.
        return sum(_loss_value(unit,unit['troops'])for unit in friends)
    if distance<=1:return 0  # Adjacent attack/tactics remain usable while locked.
    return _loss_value(target,target['troops'])*min(1,phases/(distance-1))


def _phantom_mobility_value(battle,target,own,foe):
    from .battle_conditions import duration
    return _movement_lock_value(battle,target,own,foe,duration(own))


def _chain_mobility_value(battle,targets,own,foe):
    """Mean independent duration rolls, never guessed draws or lost attacks.

    Only the already-filtered water recipients count. Existing phantom/chain
    locks have no incremental value; other unlocked members of the same
    connected set can still justify a cast. The estimate is order-independent
    and adds no path searches to the existing once-per-actor movement plan.
    """
    from .battle_conditions import chain_duration
    count=(chain_duration(own,0)+chain_duration(own,1))/2
    return fsum(_movement_lock_value(battle,target,own,foe,count)for target in targets)


def _qimen_value(state,battle,target,own,foe):
    """Author-adapted delayed loss plus movement denial, not a self shield.

    Each accepted duration is valued separately before saturation and the
    remaining-day cap.115 is the mean80..150 demand, not a sampled future hit.
    The last usable damage boundary is round30; a round30 cast may still deny
    a defender's current movement but cannot invent damage after timeout.
    """
    from .battle_conditions import kind,qimen_duration,qimen_source
    if qimen_source(state,battle) is None or kind(battle,target['id'])=='qimen':return 0
    days_left=max(0,30-battle['round'])
    values=[]
    for roll in range(4):
        count=qimen_duration(own,roll)
        damage=min(target['troops'],115*min(count,days_left))
        values.append((_loss_value(target,damage)if damage else 0)
                      +_movement_lock_value(battle,target,own,foe,count))
    return fsum(values)/len(values)


def _tactic_value(state, battle, actor, target, own, foe, terrain, tactic, attack):
    _, cost, effect, _ = tactic
    enemies, friends = _active(battle, foe), _active(battle, own)
    profile = state.officers[actor['id']].profile
    chance = _chance(state, actor, target, effect,battle)
    modern = 'tactical' in battle['extended']
    if modern:
        from .battle_grid import TACTIC_COSTS, affected_units
        from .campaign_expansion import TACTICS
        tid = next(index for index, row in enumerate(TACTICS) if row == tactic)
        ordered = affected_units(battle, target, tid, foe)
        cost = TACTIC_COSTS[tid]
    else:
        ordered = [target] + [unit for unit in enemies if unit is not target]
    if modern:
        positions = battle['extended']['tactical']['positions']
        point = positions[str(actor['id'])]
        threat = max((attack(enemy, actor) for enemy in enemies
            if abs(positions[str(enemy['id'])]['x']-point['x'])
                + abs(positions[str(enemy['id'])]['y']-point['y']) == 1), default=0)
    else:
        threat = max((attack(enemy, friend)
                      for enemy in enemies for friend in friends), default=0)
    if effect == 'supply':
        value = _fire_supply_value(state,battle,own,foe,profile.intellect)
    elif effect=='guard'and modern:
        value=_qimen_value(state,battle,target,own,foe)
    elif effect == 'guard':
        value = 0 if _support(battle, actor)['guard'] else min(actor['troops'], threat) * .85
    elif effect == 'ambush':
        value = max((min(enemy['troops'], profile.intellect * 2)
                     for enemy in enemies), default=0) * .85
    elif effect=='confuse'and modern:
        value=_phantom_mobility_value(battle,target,own,foe)
    elif effect=='chain'and modern:
        value=_chain_mobility_value(battle,ordered,own,foe)
    elif effect in {'confuse', 'chain'}:
        victims = ordered if modern else ordered[:1 if effect == 'confuse' else 3]
        value = sum(max((attack(unit, friend)
                         for friend in friends), default=0)
                    for unit in victims if not _support(battle, unit)['stunned'])
    elif effect == 'surrender':
        value = _loss_value(target, target['troops'])
    else:
        victims = ordered if modern else ordered[:3 if effect == 'area' else 2 if effect == 'crossbow'
                          else 20 if effect in {'flood', 'inferno'} else 1]
        value = 0
        burst = battle_command.burst(profile)
        for unit in victims:
            damage = 0 if effect == 'trap' else sum(
                min(unit['troops'], max(1, burst + spread))
                for spread in range(31)) / 31
            if effect in {'trap', 'rock'}:
                health, injury = _support(battle, unit)['health'], max(1, profile.intellect // 4)
                if health - injury <= 1:
                    damage = unit['troops']
                else:
                    # Repeated health damage matters even before the final rout.
                    damage += (unit['troops'] - damage) * injury / max(1, health - 1) * .4
            value += _loss_value(unit, damage)
            if effect == 'feint' and not _support(battle, unit)['stunned']:
                value += max((attack(unit, friend)
                              for friend in friends), default=0) * max(0, 1 - damage / unit['troops'])
    return value * chance - cost * 1.8


def _rust_candidates(state, battle, friends, enemies, own, damage_percent, game, allowed):
    """Send the small live board once; keep unit identities and service rules in the engine."""
    from . import battle_conditions, battle_grid as grid, battle_services

    tactical = battle['extended'].get('tactical')
    board = None
    goals = {}
    if tactical is not None:
        field = grid._field(battle)
        points = tactical['points'][own]
        camp = field['camp']
        board = dict(width=grid.COLUMNS, tiles=[tile for line in field['classes'] for tile in line],
                     camp=camp[1] * grid.COLUMNS + camp[0] if own == 'attackers' else None, points=points,
                     contact=points >= grid.ATTACK_COST and not battle['extended'].get('siege'))

    panels = battle_command.panels(state, battle, friends + enemies, grid=grid if board else None)

    def unit(person, friend):
        ident = person['id']
        support = _support(battle, person)
        value = dict(troops=person['troops'], martial=person['martial'], morale=support.get('morale', 70),
                     leadership=panels[ident].leadership, counter=panels[ident].counter,
                     spirit=support.get('garrison_spirit', 100), guarded=bool(support['guard']),
                     stunned=bool(support['stunned']))
        if board:
            position = tactical['positions'][str(ident)]
            value['cell'] = position['y'] * grid.COLUMNS + position['x']
            if (friend and points and (allowed is None or ident in allowed)
                    and not battle_conditions.movement_blocked(battle, ident)):
                value['costs'] = list(grid.movement_costs(state, person))
                sites = battle_services.seek(game, state, battle, person, own) if game is not None else []
                goals[ident] = sites
                value['sites'] = [dict(cell=site['y'] * grid.COLUMNS + site['x'], score=site['score']) for site in sites]
        return value

    ordered_enemies = sorted(enemies, key=lambda person: ref_sort_key(person['id']))
    ranks = {person['id']: rank for rank, person in enumerate(ordered_enemies)}
    result = ai_core.invoke('tactical_candidates', friends=[unit(p, True) for p in friends],
                            enemies=[unit(p, False) for p in enemies], board=board,
                            enemy_rank=[ranks[p['id']] for p in enemies], damage_percent=damage_percent)
    averages, attacks, moves = {}, {}, {}
    for actor, row in zip(friends, result, strict=True):
        ident = actor['id']
        for i, target in enumerate(enemies):
            pair = ident, target['id']
            averages[pair] = row['out'][i]
            averages[target['id'], ident] = row['incoming'][i]
            if row['attacks'][i] is not None:
                attacks[pair] = row['attacks'][i]
        moves[ident] = row['moves']
        for move in row['moves']:
            move.update(actor=ident, target=enemies[move['target']]['id'])
            if 'site' in move:
                site = goals[ident][move.pop('site')]
                move['service_goal'] = {key: site[key] for key in ('kind', 'x', 'y')}
    return averages, attacks, moves


def candidates(state, battle, own, foe, terrain, tactics, *, damage_percent=32,
               depth=1, responding=False, used=None, game=None, allowed_actors=None):
    """Enumerate real unit/target/tactic choices; ties are stable numeric IDs."""
    from .battle_placement import pending
    if pending(battle):return []
    if state.phase != 'battle' or battle['outcome'] or battle['extended']['duel']:
        return []
    if 'tactical' in battle['extended']:
        return _grid_candidates(state, battle, own, foe, terrain, tactics,
            damage_percent=damage_percent, depth=depth, responding=responding, game=game,
            allowed_actors=allowed_actors)
    spent = set(() if responding else battle['used'] if used is None else used)
    friends, enemies = _active(battle, own), _active(battle, foe)
    # Damage averages are reused by every tactic score; the candidate search
    # stays bounded even when both sides deploy the maximum ten units.
    rust = ai_core.enabled()
    if rust:
        averages, attacks, _ = _rust_candidates(state, battle, friends, enemies, own, damage_percent, None, None)
    else:
        panels = battle_command.panels(state, battle, friends + enemies)
        averages={(a['id'],t['id']):expected_attack(battle,a,t,damage_percent,
                    command=(panels[a['id']], panels[t['id']]))
                  for first,second in ((friends,enemies),(enemies,friends)) for a in first for t in second}
    attack=lambda a,t:averages[(a['id'],t['id'])]
    rows = []
    for actor in friends:
        if actor['id'] in spent:
            continue
        support = _support(battle, actor)
        for target in enemies:
            if rust:
                score = attacks[actor['id'], target['id']]
            else:
                score = 0 if support['stunned'] else _loss_value(target, attack(actor, target))
            rows.append(dict(kind='attack', actor=actor['id'], target=target['id'], tactic=None, score=score))
            if depth <= 0:
                continue
            for tid in legal_tactics(state, battle, actor, target, own, foe, terrain, tactics):
                if tactics[tid][2] == 'surrender' and not _chance(state, actor, target, 'surrender'):
                    continue  # Legally payable, but a guaranteed failed effect.
                value = _tactic_value(state, battle, actor, target, own, foe, terrain,
                                      tactics[tid], attack)
                if depth >= 2:
                    # A primary action receives one real enemy response. Prefer
                    # protection/disruption when a weak unit would otherwise rout.
                    effect = tactics[tid][2]
                    danger = max((attack(enemy, actor)
                                  for enemy in enemies), default=0)
                    useful_status=(effect=='ambush' or effect=='guard' and not support['guard']
                        or effect in {'confuse','chain','feint'} and not _support(battle,target)['stunned'])
                    if not responding and useful_status:
                        value += min(actor['troops'], danger) * (.35 if effect != 'ambush' else .55)
                    if effect in {'trap', 'rock'} and _support(battle, target)['health'] <= max(1, state.officers[actor['id']].profile.intellect // 4) + 1:
                        value += 20
                rows.append(dict(kind='tactic', actor=actor['id'], target=target['id'],
                                 tactic=tid, score=value))
    return sorted(rows, key=lambda row: (-row['score'], ref_sort_key(row['actor']), ref_sort_key(row['target']),
                                        -1 if row['tactic'] is None else row['tactic']))


def choose_action(state, battle, own, foe, terrain, tactics, *, settings=None,
                  damage_percent=32, responding=False, used=None, game=None, allowed_actors=None):
    from .battle_placement import pending
    from . import battle_doctrine
    if pending(battle):return None
    settings = settings or {}
    if _wins_by_waiting(state,battle,own,foe):
        return dict(kind='wait',actor=None,target=None,tactic=None,score=0)
    rows = candidates(state, battle, own, foe, terrain, tactics,
                      damage_percent=damage_percent, depth=settings.get('tactic_depth', 1),
                      responding=responding, used=used, game=game, allowed_actors=allowed_actors)
    if 'tactical' in battle['extended']:
        if not rows:
            return None
        ordinary = next((row for row in rows if row['kind'] == 'attack'), None)
        tactical = next((row for row in rows if row['kind'] == 'tactic'), None)
        movement = next((row for row in rows if row['kind'] == 'move'), None)
        capture = next((row for row in rows if row.get('capture')), None)
        service = next((row for row in rows if row['kind']=='facility'),None)
        if capture:return capture
        if battle['extended']['tactical'].get('map_id','').startswith('gis-'):
            if allowed_actors is None and battle_doctrine.exhausted(state,battle,own):
                return dict(kind='retreat',actor=None,target=None,tactic=None,score=0)
            if movement and movement.get('rescue'):return movement
        if service and service['score']>=max(ordinary['score'] if ordinary else 0,tactical['score'] if tactical else 0):
            return service
        threshold = settings.get('tactic_threshold_percent', 115) / 100
        if tactical and tactical['score'] > 0 and (ordinary is None or tactical['score'] >= ordinary['score'] * threshold):
            if movement is None or tactical['score'] >= movement['score']:
                return tactical
        if ordinary is not None:
            return ordinary
        return movement or rows[0]
    ordinary = next((row for row in rows if row['kind'] == 'attack'), None)
    tactical = next((row for row in rows if row['kind'] == 'tactic'), None)
    threshold = settings.get('tactic_threshold_percent', 115) / 100
    if tactical and tactical['score'] > 0 and (ordinary is None or tactical['score'] >= ordinary['score'] * threshold):
        return tactical
    return ordinary


def _survey_paths(state, battle, picture, movers, enemies, points):
    """One immutable grid per choice, including units not permitted to move."""
    from . import battle_grid as grid
    width = grid.COLUMNS
    field = picture.field
    def cell(p):
        return p[1] * width + p[0]
    goals = {picture.camp}
    for site in field.get('services', ()):
        goals.add((site['x'], site['y']))
    for enemy in enemies:
        for index in grid._NEIGHBORS[cell(picture.xy[str(enemy['id'])])]:
            goals.add(grid._CELLS[index])
    goals = sorted(goals, key=cell)
    blocked = grid._blockers(battle)
    quotes = ai_core.invoke('survey_paths',
        board=dict(width=width, tiles=[v for row in field['classes'] for v in row],
                   camp=None if picture.defending else cell(picture.camp), points=points, contact=False),
        blocked=[i for i, used in enumerate(blocked) if used],
        actors=[(cell(picture.xy[str(a['id'])]), grid.movement_costs(state, a)) for a in movers],
        goals=list(map(cell, goals)))
    paths = {}
    for actor, results in zip(movers, quotes, strict=True):
        source = picture.xy[str(actor['id'])]
        distances, steps = {}, {}
        for goal, quote in zip(goals, results, strict=True):
            if quote is not None:
                distance, stop, cost = quote
                distances[goal] = distance
                if cost:
                    steps[goal] = (*grid._CELLS[stop], cost)
        paths[actor['id']] = source, distances, steps
    return paths


def _step(source, destination, distances, previous, points):
    while distances[destination] > points:
        destination = previous[destination]
    if destination != source:
        return (*destination, distances[destination])


def _grid_candidates(state, battle, own, foe, terrain, tactics, *, damage_percent, depth, responding,
                     game=None, allowed_actors=None):
    """Same legal effects, plus deterministic paths to contact; no RNG lookahead."""
    from . import battle_grid as grid
    row = battle['extended']['tactical']
    if row['side'] != own or row['passed'][own]:
        return []
    friends, enemies = _active(battle, own), _active(battle, foe)
    if not friends or not enemies:
        return []
    from .battle_doctrine import Picture
    picture=Picture(state,battle,own,friends,enemies) if row.get('map_id','').startswith('gis-') else None
    # The native candidate kernel has no survey-specific flank/guard goals.
    rust = not picture and ai_core.enabled()
    if rust:
        averages, attacks, moves = _rust_candidates(state, battle, friends, enemies, own, damage_percent, game, allowed_actors)
    else:
        averages = {}
        panels = battle_command.panels(state, battle, friends + enemies, grid=grid)

    def attack(a, t):
        # Only movement and some tactics need these estimates. Discard them
        # before either unit can move, lose troops or gain a guard.
        pair = a['id'], t['id']
        if not rust and pair not in averages:
            bonus = panels[a['id']], panels[t['id']]
            averages[pair] = expected_attack(battle, a, t, damage_percent, command=bonus)
        return averages[pair]

    from . import battle_conditions
    points = row['points'][own]
    movers = [a for a in friends if points > 0 and (allowed_actors is None or a['id'] in allowed_actors)
              and not battle_conditions.movement_blocked(battle, a['id'])] if picture and ai_core.enabled() else []
    batch = _survey_paths(state, battle, picture, movers, enemies, points) if movers else {}
    rows = []
    for actor in friends:
        if allowed_actors is not None and actor['id'] not in allowed_actors:
            continue
        support = _support(battle, actor)
        from . import battle_services
        service=battle_services.ai_action(game,state,battle,actor,own) if game is not None else None
        if service:rows.append(service)
        for target in enemies:
            if rust:
                pair = actor['id'], target['id']
                if pair in attacks:
                    rows.append(dict(kind='attack', actor=actor['id'], target=target['id'], tactic=None, score=attacks[pair]))
            elif not grid.attack_reason(battle, actor, target, own):
                bonus = panels[actor['id']], panels[target['id']]
                damage, reply = expected_contact_exchange(battle, actor, target, damage_percent, command=bonus)
                if damage:
                    averages[actor['id'],target['id']] = damage
                rows.append(dict(kind='attack', actor=actor['id'], target=target['id'],
                    tactic=None, score=(_loss_value(target, damage)-_loss_value(actor, reply)
                                       if damage else 0)))
            if depth > 0:
                for tid in legal_tactics(state, battle, actor, target, own, foe, terrain, tactics):
                    if tactics[tid][2] == 'surrender' and not _chance(state, actor, target, 'surrender'):
                        continue
                    value = _tactic_value(state, battle, actor, target, own, foe, terrain, tactics[tid], attack)
                    if tactics[tid][2]in{'confuse','chain','guard'}and value<=0:
                        # Player repetition stays legal and paid. AI must not
                        # fall back to a harmful re-cast that first frees it.
                        continue
                    rows.append(dict(kind='tactic', actor=actor['id'], target=target['id'], tactic=tid, score=value))
        if rust:
            rows.extend(moves[actor['id']])
            continue
        steps = None
        if batch:
            if actor['id'] not in batch:
                continue
            source, distances, steps = batch[actor['id']]
        else:
            if points <= 0 or battle_conditions.movement_blocked(battle, actor['id']):
                continue
            source, distances, previous = grid._paths(state, battle, actor)
        camp=grid._field(battle)['camp']
        if own=='attackers' and camp!=source and camp in distances and distances[camp]<=row['points'][own]:
            rows.append(dict(kind='move',actor=actor['id'],target=enemies[0]['id'],tactic=None,
                x=camp[0],y=camp[1],cost=distances[camp],score=100000,capture=True))
        if game is not None:
            for site in battle_services.seek(game,state,battle,actor,own):
                destination=(site['x'],site['y'])
                if destination not in distances or destination==source:
                    continue
                step = steps.get(destination) if steps is not None else _step(source, destination, distances, previous, points)
                if step:
                    x, y, cost = step
                    rows.append(dict(kind='move',actor=actor['id'],target=enemies[0]['id'],tactic=None,
                        x=x,y=y,cost=cost,score=max(1,site['score']-distances[destination]*.25),
                        service_goal=dict(kind=site['kind'],x=site['x'],y=site['y'])))
        if (picture and picture.urgent and camp not in picture.friendly and camp in distances
                and 0<distances[camp]<=row['points'][own]):
            rows.append(dict(kind='move',actor=actor['id'],target=enemies[0]['id'],tactic=None,
                             x=camp[0],y=camp[1],cost=distances[camp],score=90000,rescue=True))
        goals = []
        for target in enemies:
            point = row['positions'][str(target['id'])]
            for destination in ((point['x'], point['y']-1), (point['x']-1, point['y']),
                                (point['x']+1, point['y']), (point['x'], point['y']+1)):
                if destination in distances:
                    goals.append((distances[destination], ref_sort_key(target['id']),
                                  destination[1], destination[0], target, destination))
        if not goals:
            continue
        if picture:
            if any(item[0]==0 for item in goals):continue
            def preference(item):
                return (picture.goal(actor,item[4],item[5],item[0]),*item[:4])
            distance, _, _, _, target, destination = min(goals,key=preference)
        else:
            distance, _, _, _, target, destination = min(goals, key=lambda item: item[:4])
        if distance == 0:
            continue
        step = steps.get(destination) if steps is not None else _step(source, destination, distances, previous, points)
        if not step:
            continue
        x, y, cost = step
        rows.append(dict(kind='move', actor=actor['id'], target=target['id'], tactic=None,
            x=x, y=y, cost=cost, score=attack(actor, target)*.4 + cost*.1))
    if picture:picture.rank(rows)
    if not rows:
        return [dict(kind='wait', actor=None, target=None, tactic=None, score=0)]
    return sorted(rows, key=lambda choice: (-choice['score'], ref_sort_key(choice['actor']),
        ref_sort_key(choice['target']), choice['kind'], -1 if choice['tactic'] is None else choice['tactic']))
