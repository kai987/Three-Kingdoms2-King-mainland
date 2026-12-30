"""Three-turn warning and joint defence against a leading faction's offensive."""
from collections import defaultdict
from itertools import combinations

from . import command_books, diplomacy, historical_campaigns, logistics, military_budget
from . import ai_rally, transport_coordination
from .errors import GameError

START_TURN = {'hard': 80, 'normal': 90, 'easy': 100}
NOTICE = 3
FIELD = 'defensive_coalitions'


def campaigns(state):
    return state.extension.get(diplomacy.KEY, {}).get(FIELD, {})


def partners(state, first, second):
    rows = campaigns(state)
    return bool(rows) and first != second and any(
        first in row['members'] and second in row['members'] for row in rows.values())


def waiting(state, owner, target):
    rows = campaigns(state)
    deadlines = [row['targets'][opponent] for faction, opponent in ((owner, target), (target, owner))
                 if (row := rows.get(faction)) and opponent in row['targets']]
    return bool(deadlines) and min(deadlines) > state.turn


def prune(state):
    ended = state.extension['ended_factions']
    rows = campaigns(state)
    if not rows or not ended:
        return
    for owner, row in list(rows.items()):
        for target in ended:
            row['targets'].pop(target, None)
        row['members'] = [f for f in row['members'] if f not in ended]
        if owner in ended or not row['targets']:
            del rows[owner]


def validate(rows, factions, state):
    if not rows:
        return
    first = START_TURN[state.extension.get('difficulty', 'normal')]
    for owner, row in rows.items():
        if (owner not in factions or not isinstance(row, dict) or row.keys() != {'members', 'targets'}
                or not isinstance(row['members'], list) or not row['members']
                or any(not isinstance(f, str) or f not in factions or f == owner for f in row['members'])
                or row['members'] != sorted(set(row['members']))
                or not isinstance(row['targets'], dict) or not row['targets'] or not row['targets'].keys() <= set(row['members'])
                or any(type(n) is not int or not first <= n <= state.turn + NOTICE for n in row['targets'].values())):
            raise ValueError('Invalid leading offensive warning')


def open_turn(game, state):
    from .strategic_ai import StrategicAI
    if state.turn >= START_TURN[state.extension.get('difficulty', 'normal')] - NOTICE and state.phase != 'finished':
        with game._strategy_routes():
            refresh(StrategicAI(game, state))


def refresh(ai):
    """Open warnings on the new turn, after city, grain and army settlement."""
    from .strategic_ai import LEADING_FACTION_SUPPLY_TURNS, leading_attack_allowed, leading_faction_cities
    state = ai.state
    if not ai.budget:
        return
    previous = campaigns(state)
    live = defaultdict(set)
    for march in state.extension['travel']['marches']:
        if march['kind'] == 'attack' and not march['supply']['retreat_requested']:
            live[march['owner']].add(state.cities[march['target']].owner)
    if state.battle:
        from . import battle_reinforcements
        battle = state.battle
        attackers = set(battle['extended'].get('coalition', {}).get('provisions', ())) | {battle['attacker']}
        defenders = {battle['defender']}
        for row in battle_reinforcements.joined(battle).values():
            (attackers if row['side'] == 'attackers' else defenders).add(row['owner'])
        for owner in attackers:
            live[owner].update(defenders)
    leaders = leading_faction_cities(state)
    next_rows, enemies, friends, newly_allied = {}, set(), set(), set()
    for owner, row in previous.items():
        if live[owner].intersection(row['members']):
            friends.update(diplomacy._pair(a, b) for a, b in combinations(row['members'], 2))
            enemies.update(diplomacy._pair(owner, f) for f in row['members'])
    # Existing campaigns have precedence when tied leaders would make the same
    # two factions both allies and opponents. Never order a war against an ally.
    for owner in sorted(leaders.keys() | previous.keys(), key=lambda f: (f not in previous, f)):
        old = previous.get(owner, {})
        old_members = set(old.get('members', ()))
        rivals = set()
        if owner in leaders and military_budget.stocked_for_turns(ai.game, state, leaders[owner], LEADING_FACTION_SUPPLY_TURNS):
            rivals = {state.cities[key].owner for key in ai.attack_approaches(owner, sources=leaders[owner], include_warnings=True)
                      if leading_attack_allowed(state, owner, state.cities[key].owner)}
        engaged = {f for f in live[owner] & old_members if not historical_campaigns.allied(state, owner, f)}
        if not rivals and not engaged:
            continue
        eligible = rivals | engaged
        members, targets = [], {}
        for defender in sorted(eligible | old_members, key=lambda f: (f not in engaged, f not in old_members, f)):
            pair = diplomacy._pair(owner, defender)
            if defender in state.extension['ended_factions']:
                continue
            incompatible = (pair in friends or historical_campaigns.allied(state, owner, defender)
                            or any(diplomacy._pair(defender, ally) in enemies for ally in members))
            if incompatible and not (engaged and defender in old_members):
                continue
            members.append(defender)
            if defender in eligible and not incompatible:
                targets[defender] = old.get('targets', {}).get(defender, state.turn + NOTICE)
        if not targets:
            continue
        members.sort()
        next_rows[owner] = dict(members=members, targets=targets)
        enemies.update(diplomacy._pair(owner, defender) for defender in targets)
        for a, b in combinations(members, 2):
            friends.add(diplomacy._pair(a, b))
            if a not in old_members or b not in old_members:
                newly_allied.add(diplomacy._pair(a, b))
        new = sorted(targets.keys() - old.get('targets', {}).keys())
        if new:
            names = '、'.join(ai.game.faction_name(state, f) for f in new)
            ai.game._note(state, f'{ai.game.faction_name(state, owner)}最早於第{state.turn + NOTICE}旬對{names}發動攻勢，守方開始備戰。')
    if next_rows or previous:
        pool = diplomacy._pool(state)
        for key in sorted(newly_allied):
            a, b = key.split('|')
            pool['relations'][key] = max(100, diplomacy.relation(state, a, b))
        if next_rows:
            pool[FIELD] = next_rows
        else:
            pool.pop(FIELD, None)


def counterattack(ai, owner, holdings, threats, marching):
    state = ai.state
    if ai.attack_slots(owner) <= 0 or not command_books.can_spend(state, owner, 'depart'):
        return
    attacks = set()
    for march in state.extension['travel']['marches']:
        if march['kind'] == 'attack' and march['owner'] == owner and not march['supply']['retreat_requested']:
            attacks.add(march['target'])
    approaches = ai.attack_approaches(owner, sources=holdings)
    targets = [state.cities[k] for k in approaches if threats.get(state.cities[k].owner, state.turn+1) <= state.turn
               and k not in attacks]
    for target in sorted(targets, key=lambda c: (ai.strength(c, marching=marching), c.id)):
        for city in approaches[target.id]:
            if not command_books.can_depart(state, city.id):
                continue
            option = ai.attack_option(city, target)
            if option and option['survivors'] >= ai.attack_requirement(target):
                budget = ai.war_budget(city, target, option['officers'], option['quote'])
                try:
                    ai.issue_attack(city, target, option['officers'], option['mode'], budget)
                except GameError:
                    continue
                ai.economy_plans.pop(owner, None)
                return


def defend(ai, owner, threats):
    """Move real troops and supplies to exposed cities; counter the weakest affordable front."""
    state = ai.state
    holdings = [c for c in state.cities.values() if c.owner == owner]
    marching = ai.game._march_ids(state)
    if any(turn <= state.turn for turn in threats.values()):
        counterattack(ai, owner, holdings, threats, marching)
        marching = ai.game._march_ids(state)
    fronts = defaultdict(dict)
    for enemy in state.cities.values():
        if enemy.owner in threats and not historical_campaigns.allied(state, owner, enemy.owner):
            for city in ai.neighbors(enemy):
                if city.owner == owner:
                    fronts[city.id][enemy.owner] = max(fronts[city.id].get(enemy.owner, 0),
                                                       ai.strength(enemy, marching=marching))
    incoming = defaultdict(int)
    for march in state.extension['travel']['marches']:
        if (march['kind'] == 'attack' and march['owner'] in threats and not march['supply']['retreat_requested']
                and state.cities[march['target']].owner == owner
                and not historical_campaigns.allied(state, owner, march['owner'])):
            incoming[march['target'], march['owner']] += sum(state.officers[i].troops for i in march['officers'])
    for (city_id, enemy), soldiers in incoming.items():
        fronts[city_id][enemy] = max(fronts[city_id].get(enemy, 0), soldiers)
    priorities = {}
    for key, enemies in sorted(fronts.items(), key=lambda row: (ai.strength(state.cities[row[0]], marching=marching), row[0])):
        city = state.cities[key]
        opponent = max(enemies, key=lambda f: (enemies[f], f))
        defenders = ai.defenders(city, marching=marching)
        garrison = sum(state.officers[i].troops for i in defenders)
        needed = max(ai.settings['min_guard_troops'], enemies[opponent])
        gold, grain = military_budget.frontline_stocks(max(needed, garrison), len(defenders))
        priorities[key] = grain
        can_supply = ai.coordinated_transport or command_books.can_spend(state, owner, 'dispatch_transport')
        if can_supply and any(logistics.supply_shortages(state, city, gold, grain)):
            if ai.coordinated_transport:
                transport_coordination.request(state, owner, key, grain, gold, NOTICE, purpose='front_defence')
            elif logistics.dispatch_ai_supply(ai.game, state, city, gold, grain, require_return=True,
                    protected_officers=(state.extension['leaders'].get(owner),), max_turns=ai.settings['max_route_turns'],
                    economy_plan=ai.economy_plan(owner), reserve_at_arrival=True):
                ai.economy_plans.pop(owner, None)
                marching = ai.game._march_ids(state)
        if needed > garrison and ai_rally.stage(ai, city, opponent, needed-garrison, holdings, marching):
            marching = ai.game._march_ids(state)
    return priorities
