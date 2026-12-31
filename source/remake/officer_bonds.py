"""Sparse, reciprocal relationships for the optional family campaign.

Only accepted orders, births, contact and the once-per-month pass write edges.
No rolls, global cache or replacement for genealogical or historical facts.
"""

from collections import Counter, defaultdict
from itertools import combinations

from . import civil_staff as staff, command_books, diplomacy
from .errors import GameError

KINDS = ('peer', 'parent', 'sibling', 'sworn', 'mentor', 'adopt', 'grandparent', 'relative', 'foster', 'former')
SWORN_TRIO = ('san14-candidate-0952', 'san14-candidate-0147', 'san14-candidate-0656')
REASONS = (
    'kin', 'match', 'rift', 'succession', 'oath', 'former',
    'wedding',
    'separate',
    'dismiss',
    'repudiate',
    'break_treaty',
    'promote',
    'birth',
    'rival',
    'gift',
    'visit',
    'sworn',
    'mentor',
    'adopt',
    'study',
    'care',
    'service',
    'apart',
    'contact',
    'enemy',
    'recruit',
    'betray',
)
COST = dict(visit=20, gift=0, sworn=50, adopt=30)


def graph(state):
    return getattr(state, 'extension', {}).get('households', {}).get('social')


def pair(a, b):
    return '|'.join(sorted((str(a), str(b))))


def score(state, a, b):
    data = graph(state)
    if not data or a is None or b is None or a == b:
        return 50
    return data['edges'].get(pair(a, b), {}).get('value', 50)


def _edge(data, a, b, kind='peer', value=50):
    k = pair(a, b)
    if k not in data['edges']:
        data['edges'][k] = dict(
            a=a, b=b, kind=kind, value=value, away=0, why='kin', delta=0, month=data['month']
        )
    return data['edges'][k]


def _adjust(edge, delta, why, now):
    old = edge['value']
    value = min(100, max(0, old + delta))
    if old != value or why not in ('service', 'apart'):
        edge.update(value=value, why=why, delta=value - old, month=now)


def change(state, a, b, delta, why):
    data = graph(state)
    if data and a is not None and b is not None and a != b:
        _adjust(_edge(data, a, b), delta, why, staff.month_index(state))


def register_kin(state, *, newborns=None):
    """Existing blood/adoption registry plus shared parents, including half siblings."""
    from . import households as h

    pool = state.extension[h.FIELD]
    data = graph(state)
    by_id = {
        o.person_id: i for i, o in state.officers.items() if type(i) is int or not str(i).startswith('clerk-')
    }
    if data['version'] == 2:
        from . import historical_women, opening_bonds as opening
        for x, y, kind in opening.family_links(historical_women.present(state)):
            if x in by_id and y in by_id:
                _edge(data, by_id[x], by_id[y], kind, opening.DEFAULTS[kind])
        arrivals = pool['children'] if newborns is None else newborns
        if arrivals:
            _child_links(pool, data, arrivals)
        _sworn(data, by_id)
        return by_id
    parents, siblings, _ = h.kin_index(state)
    relatives = defaultdict(set)
    for child, ids in parents.items():
        if child in by_id:
            for parent in ids:
                relatives[parent].add(by_id[child])
                if parent in by_id:
                    _edge(data, by_id[parent], by_id[child], 'parent', 80)
    for first, ids in siblings.items():
        if first in by_id:
            for other in ids:
                if other in by_id:
                    _edge(data, by_id[first], by_id[other], 'sibling', 75)
    for child, record in pool['children'].items():
        for parent in pool['couples'][record['pair']]['parents']:
            relatives[h._identity(state, parent)].add(child)
            _edge(data, parent, child, 'parent', 80)
    for children in relatives.values():
        for a, b in combinations(sorted(children, key=str), 2):
            _edge(data, a, b, 'sibling', 75)
    _sworn(data, by_id)
    return by_id


def _child_links(pool, data, arrivals):
    # One shared index for the whole month's births, including multiple births.
    from .opening_bonds import DEFAULTS
    parents, children, siblings = defaultdict(set), defaultdict(set), defaultdict(set)
    for e in data['edges'].values():
        a, b = e['a'], e['b']
        if e['kind'] == 'parent':
            parents[b].add(a)
            children[a].add(b)
        elif e['kind'] == 'sibling':
            siblings[a].add(b)
            siblings[b].add(a)

    # Establish the closest ties first. A cousin on one side may be a sibling on the other.
    for child in arrivals:
        index = pool['children'][child]['pair']
        for parent in pool['couples'][index]['parents']:
            _edge(data, parent, child, 'parent', DEFAULTS['parent'])
            parents[child].add(parent)
            children[parent].add(child)
    for child in arrivals:
        for parent in sorted(parents[child], key=str):
            for ancestor in sorted(parents[parent], key=str):
                _edge(data, ancestor, child, 'grandparent', DEFAULTS['grandparent'])
            for other in sorted(children[parent] - {child}, key=str):
                _edge(data, other, child, 'sibling', DEFAULTS['sibling'])
                siblings[other].add(child)
                siblings[child].add(other)
    for child in arrivals:
        for parent in sorted(parents[child], key=str):
            for relative in sorted(siblings[parent] - {child}, key=str):
                _edge(data, relative, child, 'relative', DEFAULTS['relative'])
                for cousin in sorted(children[relative] - {child}, key=str):
                    _edge(data, cousin, child, 'relative', DEFAULTS['relative'])


def _sworn(data, by_id):
    # A narrative game preset, not additional blood relatives.
    trio = [by_id[k] for k in SWORN_TRIO if k in by_id]
    for a, b in combinations(trio, 2):
        _edge(data, a, b, 'sworn', 90)


def enable(game, state):
    from . import households as h

    pool = state.extension.get(h.FIELD)
    if not pool or 'social' in pool:
        raise GameError('請先啟用家族，且不可重複開啟人際關係。')
    # Only the dated new-game register imports the historical snapshot.
    opening = 'opening_version' in pool and state.turn == 1
    pool['social'] = dict(version=2 if opening else 1, month=staff.month_index(state), edges={})
    slots = register_kin(state)
    if opening:
        from . import opening_bonds
        opening_bonds.seed(game, state, slots)
        return
    # Import existing facts without replaying wedding, treasury, or birth events.
    for row in pool['couples']:
        a, b = row['parents']
        if 'ended' in row:
            if row['ended']['reason'] == 'repudiate':
                change(state, a, b, -20, 'repudiate')
        elif h._active(state, row):
            wedding(game, state, row, importing=True)


def wedding(game, state, row, *, importing=False):
    data = graph(state)
    if not data:
        return
    from . import households as h

    a, b = row['parents']
    edge = _edge(data, a, b)
    edge['away'] = 0
    if importing:
        # Enabling relationships on an existing campaign is not a new wedding.
        if edge['why'] == 'kin' and edge['kind'] == 'peer':
            edge.update(value=80)
        return
    _adjust(edge, 10, 'wedding', staff.month_index(state))
    if row.get('secondary'):
        for wife in state.extension[h.FIELD]['couples']:
            if wife['parents'][0] == a and not wife.get('secondary') and h._active(state, wife):
                change(state, *wife['parents'], -5, 'rival')
                break


def family_delta(state, op):
    if graph(state):
        return dict(separate=-5, repudiate=-30, dismiss=-20, promote=15, break_treaty=-10)[op]
    return 0


def fertility(state, row, base):
    # Scale the game's existing per-mille probability. Do not change eligibility.
    if not graph(state):
        return base
    return min(1000, base * (100 + (score(state, *row['parents']) - 50) // 2) // 100)


def _homes(game, state):
    from . import households as h

    _, loc, _ = h._household_index(state)
    away = game._march_ids(state)
    for k in away:
        loc.pop(k, None)
    return loc


def _colleagues(state, data, loc, now):
    # One rotating pair per city. Passive acquaintances are limited to four per officer.
    degree = Counter()
    for e in data['edges'].values():
        if e['kind'] == 'peer':
            degree.update((e['a'], e['b']))
    for city in state.cities.values():
        ids = sorted(
            (
                k
                for k in city.roster.officer_ids
                if loc.get(k) is city
                and state.officers[k].alive
                and state.officers[k].health > 0
                and degree[k] < 4
            ),
            key=str,
        )
        if len(ids) > 1:
            _edge(data, ids[now % len(ids)], ids[(now + 1) % len(ids)])


def _married(state):
    from . import households as h

    return {pair(*r['parents']) for r in state.extension[h.FIELD]['couples'] if h._active(state, r)}


def settle(game, state):
    data = graph(state)
    if not data:
        return
    now = staff.month_index(state)
    if data['month'] >= now:
        return
    from . import households as h

    data['month'] = now
    loc = _homes(game, state)
    _colleagues(state, data, loc, now)
    marriages = _married(state)
    loyalty, relations = Counter(), Counter()
    leaders = set(state.extension['leaders'].values())
    for k, e in data['edges'].items():
        a, b = e['a'], e['b']
        if not h._alive(state, a) or not h._alive(state, b):
            continue
        x, y = loc.get(a), loc.get(b)
        if x is not None and x is y:
            if e['away'] >= 6 and k in marriages and x.owner == state.player:
                game._note(state, h._name(game, state, a) + ' · ' + h._name(game, state, b) + '　夫妻團聚')
            e['away'] = 0
            cap = 100 if k in marriages else 70 if e['kind'] == 'peer' else 90
            if e['value'] < cap:
                _adjust(e, 1, 'service', now)
        else:
            if e['away'] == 5 and k in marriages and x and y and x.owner == y.owner == state.player:
                game._note(
                    state,
                    h._name(game, state, a) + ' · ' + h._name(game, state, b) + '　久別半年，盼調任團聚',
                )
            e['away'] = min(6, e['away'] + 1)
            floor = 50 if e['kind'] == 'peer' and k not in marriages else 25
            if e['away'] == 6 and e['value'] > floor:
                _adjust(e, -1, 'apart', now)
        if state.month not in (1, 4, 7, 10) or not x or not y or 'neutral' in (x.owner, y.owner):
            continue
        strong = e['value'] >= 75
        hostile = e['value'] < 40
        if not strong and not hostile:
            continue
        if x.owner == y.owner:
            if x is y or a in leaders or b in leaders:
                for member in (a, b):
                    if (
                        member in state.officers
                        and member not in leaders
                        and state.officers[member].faction_id == x.owner
                    ):
                        loyalty[member] += 1 if strong else -1
        elif k in marriages or e['kind'] != 'peer':
            relations[tuple(sorted((x.owner, y.owner)))] += 1 if strong else -1
    for key, total in loyalty.items():
        o = state.officers[key]
        if total:
            o.loyalty = max(0, min(100, o.loyalty + (1 if total > 0 else -1)))
    for (a, b), total in relations.items():
        if total:
            diplomacy._change_relation(state, a, b, 1 if total > 0 else -1)


def persuasion(state, actor, target):
    """Direct contacts and the receiving/serving rulers. Constant work per candidate."""
    if not graph(state):
        return 0
    rulers = state.extension['leaders']
    a, b = actor.runtime_id, target.runtime_id
    welcome = rulers.get(actor.faction_id)
    current = rulers.get(target.faction_id)
    points = score(state, a, b) - 50
    if welcome != a:
        points += (score(state, welcome, b) - 50) // 2
    if current != welcome:
        points -= score(state, current, b) - 50
    return max(-15, min(15, int(points / 4)))


def allegiance(state, actor, target, previous=None):
    if not graph(state):
        return
    change(state, actor, target, 5, 'recruit')
    if previous is not None:
        change(state, state.extension['leaders'].get(previous), target, -20, 'betray')


def synergy(value):
    return 8 if value >= 90 else 5 if value >= 75 else 2 if value >= 60 else 0


def support(state, battle, requested):
    """One positional snapshot per combat calculation. The strongest nearby ally counts."""
    if not graph(state) or not battle:
        return {}
    x = battle.get('extended', {})
    positions = x.get('tactical', {}).get('positions', {})
    if not positions:
        return {}
    from . import battle_grid

    result = {}
    for side in ('attackers', 'defenders'):
        live = [
            u['id']
            for u in battle[side]
            if str(u['id']) in positions
            and battle_grid._live(battle, u)
            and not x['support'].get(str(u['id']), {}).get('stunned')
        ]
        for a in live:
            if a not in requested:
                continue
            p = positions[str(a)]
            for b in live:
                if a == b:
                    continue
                q = positions[str(b)]
                if abs(p['x'] - q['x']) + abs(p['y'] - q['y']) > 2:
                    continue
                value = score(state, a, b)
                bonus = synergy(value)
                # Unfamiliar units can build a tie before they reach the first bonus.
                if a not in result or bonus > result[a][0]:
                    result[a] = (bonus, b)
    return result


def contact(state, battle, actor, target, ally):
    data = graph(state)
    if not data:
        return
    for other, why, amount in ((ally, 'contact', 2), (target, 'enemy', -3)):
        if other is None:
            continue
        edge = _edge(data, actor, other)
        if edge.get('battle') != battle['id']:
            edge['battle'] = battle['id']
            _adjust(edge, amount, why, staff.month_index(state))


def _residents(game, state, city, absent):
    from . import facilities, households as h

    used = state.extension['officer_actions']
    return [
        k
        for k in city.roster.officer_ids
        if used.get(str(k)) != state.turn
        and facilities._resident(game, state, city, k, working=True, healthy=True, absent=absent)
        and (k not in state.extension[h.FIELD]['children'] or h._age(game, state, k) >= h.AGE)
    ]


def adoptions(state):
    data = graph(state)
    if data:
        for edge in data['edges'].values():
            if edge['kind'] == 'adopt':
                yield edge['a'], edge['b']


def adoptive_parents(state):
    return {state.officers[b].person_id: state.officers[a].person_id for a, b in adoptions(state)}


def _historical_adoptees():
    from . import marriage_lineage, officer_relations

    # Court policy dates govern succession, not whether a family-tree link
    # exists. Yuan Shao's adoptive father Yuan Cheng has no campaign slot.
    taken = {'san14-candidate-0035'}
    taken.update(child for _, child in marriage_lineage.ADOPTIONS)
    policy = officer_relations.policy()
    for row in (*policy['records'], *policy['exceptions']):
        if row['kind'] == 'adopted':
            taken.add(row['person_id'])
    return taken


def adoption_rules(state):
    """One read-only snapshot per view, AI selection or order. Never retain across actions."""
    from . import households as h

    edges = graph(state)['edges']
    adopted = adoptive_parents(state)
    taken = _historical_adoptees().union(adopted)
    spouses = defaultdict(set)
    for row in state.extension[h.FIELD]['couples']:
        a, b = row['parents']
        spouses[a].add(b)
        spouses[b].add(a)

    lines = {}

    def line(key):
        if key not in lines:
            lines[key] = h._line(state, key, adopted=adopted)
        return lines[key]

    def allowed(a, b):
        if a == b or state.officers[b].person_id in taken:
            return False
        edge = edges.get(pair(a, b))
        if edge and (edge['kind'] != 'peer' or edge['value'] < 50):
            return False
        parent, child = line(a), line(b)
        if (a in spouses.get(b, ()) or parent['identity'] in child['kin']
                or child['identity'] in parent['kin'] or set(parent['parents']).intersection(child['parents'])):
            return False
        # A new parent must not make partners into siblings or direct relatives.
        for partner in spouses.get(b, ()):
            other = line(partner)
            if parent['identity'] in other['parents'] or other['identity'] in parent['kin']:
                return False
        return True

    return allowed


def order(game, state, city, body):
    from . import strategy, treasures

    strategy.check_keys(body, 'first', 'second', 'op')
    a, b, op = body['first'], body['second'], body['op']
    data = graph(state)
    strategy.check(
        data and type(op) is str and op in COST and type(a) in (int, str) and type(b) in (int, str) and a != b
    )
    ready = _residents(game, state, city, game._march_ids(state))
    strategy.check(a in ready and b in ready and city.gold >= COST[op])
    old = data['edges'].get(pair(a, b))
    value = score(state, a, b)
    if op == 'adopt':
        strategy.check(adoption_rules(state)(a, b))
    elif op == 'sworn':
        strategy.check((not old or old['kind'] == 'peer') and pair(a, b) not in _married(state) and value >= 65)
    if op == 'gift':
        strategy.check(treasures.count(state, city.id) > 0)
        treasures.debit(state, city.id, 1, reason='spent')
    command_books.spend(state, city, 'strategy')
    city.gold -= COST[op]
    for i in (a, b):
        state.extension['officer_actions'][str(i)] = state.turn
    edge = _edge(data, a, b)
    if op in ('adopt', 'sworn'):
        edge.update(a=a, b=b, kind=op)
    _adjust(edge, dict(adopt=10, sworn=15, gift=10, visit=5)[op], op, staff.month_index(state))


def view(game, state, locations, absent, *, previous=None):
    from . import households as h, treasures

    data = graph(state)
    marriages = _married(state)
    people = {}
    cities = {}
    for city in state.cities.values():
        if city.owner == state.player:
            ids = _residents(game, state, city, absent)
            cities[city.id] = dict(ids=ids, gifts=treasures.count(state, city.id))
            people.update(dict.fromkeys(ids))
    allowed = adoption_rules(state)
    details = {}
    for city in cities.values():
        ids = city['ids']
        for i in ids:
            details[i] = dict(intellect=state.officers[i].profile.intellect, age=h._age(game, state, i),
                              adoptable=[other for other in ids if allowed(i, other)])
    rows = []
    for key, e in data['edges'].items():
        a, b = e['a'], e['b']
        if previous is not None and e['kind'] == 'former':
            previous.setdefault(b, 'divorced')
        if not any(locations.get(i) and locations[i].owner == state.player for i in (a, b)):
            continue
        for i in (a, b):
            people.setdefault(i, None)
        rows.append(dict(e, married=key in marriages, synergy=synergy(e['value'])))
    for i in people:
        people[i] = dict(name=h._name(game, state, i), alive=h._alive(state, i),
                         female=h._female(game, state, i),
                         **details.get(i, {}))
    return dict(people=people, rows=rows, cities=cities, costs=dict(COST))


def validate(state):
    from . import households as h

    pool = state.extension[h.FIELD]
    data = pool['social']
    now = staff.month_index(state)
    if not (
        type(data) is dict
        and set(data) == {'version', 'month', 'edges'}
        and type(data['version']) is int
        and data['version'] in (1, 2)
        and type(data['month']) is int
        and data['month'] == now
        and type(data['edges']) is dict
    ):
        raise ValueError('Officer relationships')

    def known(i):
        return type(i) in (int, str) and (
            i in state.officers or i in pool['children'] or i in pool.get('matches', {})
        )

    for k, e in data['edges'].items():
        if not (
            type(e) is dict
            and set(e) - {'battle'} == {'a', 'b', 'value', 'kind', 'away', 'why', 'delta', 'month'}
            and known(e['a'])
            and known(e['b'])
            and e['a'] != e['b']
            and pair(e['a'], e['b']) == k
            and e['kind'] in KINDS
            and e['why'] in REASONS
            and staff._int(e['value'], 0, 100)
            and staff._int(e['away'], 0, 6)
            and staff._int(e['month'], 0, now)
            and staff._int(e['delta'], -100, 100)
            and 0 <= e['value'] - e['delta'] <= 100
            and ('battle' not in e or type(e['battle']) in (str, int))
        ):
            raise ValueError('Officer relationship')

    children = set()
    for a, b in adoptions(state):
        if a not in state.officers or b not in state.officers or b in children:
            raise ValueError('Invalid adoptive family')
        children.add(b)
    if children:
        taken = _historical_adoptees()
        adopted = adoptive_parents(state)
        if taken.intersection(adopted):
            raise ValueError('Existing adoptive family')
        for child in children:
            # A cycle may include biological links, not only social edges.
            line = h._line(state, child, adopted=adopted)
            if line['identity'] in line['kin']:
                raise ValueError('Circular adoption')
        for union in pool['couples']:
            edge = data['edges'].get(pair(*union['parents']))
            if edge and edge['kind'] == 'adopt':
                raise ValueError('Adoption conflicts with marriage')
