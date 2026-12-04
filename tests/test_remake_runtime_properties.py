"""Generated regressions for battlefield movement, daily clocks and catalog reloads."""
from collections import deque
from copy import deepcopy
from itertools import product
from random import Random
from types import SimpleNamespace
from unittest import TestCase

from remake import battle_conditions as conditions, route_hazards, runan_campaign, siege


def scalar_step(source, goal, walls, occupied, retreat):
    """Independent forward BFS. The first neighbor wins among equally short paths."""
    steps = ((0, -1), (-1, 0), (1, 0), (0, 1))
    def neighbors(cell):
        return [(cell[0] + dx, cell[1] + dy) for dx, dy in steps]
    def legal(cell):
        x, y = cell
        return 0 <= x < 16 and 0 <= y < 10 and cell not in walls and cell not in occupied
    if goal in walls:
        return source
    if retreat:
        targets = {(goal[0], y) for y in range(10) if legal((goal[0], y))}
    elif goal in occupied:
        targets = set(filter(legal, neighbors(goal)))
    else:
        targets = {goal} if legal(goal) else set()
    if source in targets:
        return source
    def preference(cell):
        x, y = source
        dx, dy = goal[0] - x, goal[1] - y
        gap = dx * (cell[0] - x) + dy * (cell[1] - y)
        # Larger positive gaps first. Equal positive gaps prefer horizontal.
        return (-max(0, gap), cell[0] == x if gap > 0 else False)
    visited = {source}
    queue = deque()
    for cell in sorted(filter(legal, neighbors(source)), key=preference):
        visited.add(cell)
        queue.append((cell, cell))
    while queue:
        cell, first = queue.popleft()
        if cell in targets:
            return first
        for other in neighbors(cell):
            if other not in visited and legal(other):
                visited.add(other)
                queue.append((other, first))
    return source


class RuntimeProperties(TestCase):
    def test_shortest_first_step_and_frame(self):
        battle = dict(attackers=[dict(id=1)], defenders=[dict(id=2)])
        board = [(x, y) for y in range(10) for x in range(16)]
        for seed in range(600):
            random = Random(seed)
            row = dict(mode=random.choice(('field', 'siege')), fort=random.choice((1, 2)))
            walls = siege._walls(battle, row)
            cells = [cell for cell in board if cell not in walls]
            random.shuffle(cells)
            source = cells.pop()
            retreat = random.choice((False, True))
            goal = (random.choice((0, 15)), random.randrange(10)) if retreat else random.choice(board)
            piece = dict(kind='general', x=source[0], y=source[1], withdrawn=False, health=80)
            blockers, occupied = [], set()
            for x, y in cells[:random.randrange(len(cells) + 1)]:
                kind = random.choice(('infantry', 'general'))
                hp, soldiers = random.randrange(1, 4), random.randrange(3)
                gone = random.randrange(5) == 0
                blockers.append(dict(kind=kind, x=x, y=y, health=hp, troops=soldiers, withdrawn=gone))
                if not gone and (hp > 1 if kind == 'general' else soldiers > 0):
                    occupied.add((x, y))
            row['units'] = [piece, *blockers]
            expected = scalar_step(source, goal, walls, occupied, retreat)
            before = deepcopy(row)
            moved = siege._move_toward(battle, row, piece, goal, retreat=retreat)
            self.assertEqual(moved, expected != source, seed)
            before['units'][0].update(x=expected[0], y=expected[1])
            self.assertEqual(row, before, seed)

    def test_condition_recast_day_and_reload(self):
        # Regression commits 09479e8e, 08c7db9c and f728274f. No Qimen caster
        # is present, so its high clock must hold while the other clocks advance.
        state = SimpleNamespace(phase='battle', officers={})
        for seed in range(80):
            random = Random(seed)
            battle = dict(attackers=[dict(id=1, troops=200)], defenders=[dict(id=2, troops=200)],
                          extended={}, round=1)
            expected = {}
            for day in range(1, 21):
                for _ in range(random.randrange(5)):
                    side, victim = random.choice((('attackers', 2), ('defenders', 1)))
                    kind = random.choice(('phantom', 'chain', 'qimen'))
                    bonus = int(side == 'attackers')
                    if kind == 'phantom':
                        conditions.apply(battle, victim, side)
                        count = 2 + bonus
                    elif kind == 'chain':
                        roll = random.randrange(2)
                        conditions.apply_chain(battle, victim, side, roll)
                        count = 3 + bonus + roll
                    else:
                        roll = random.randrange(4)
                        conditions.apply_qimen(battle, victim, side, roll)
                        count = 5 + bonus + roll
                    expected[victim] = kind, count
                battle['round'] += 1
                clone = deepcopy(battle)
                self.assertEqual(conditions.advance_daily(state, battle), conditions.advance_daily(state, clone))
                self.assertEqual(conditions.advance_daily(state, battle), [])
                self.assertEqual(battle, clone, (seed, day))
                for victim, (kind, count) in list(expected.items()):
                    count -= int(kind != 'qimen')
                    if count:
                        expected[victim] = kind, count
                    else:
                        del expected[victim]
                for ident in (1, 2):
                    actual = conditions.kind(battle, ident), conditions.remaining(battle, ident)
                    self.assertEqual(actual, expected.get(ident, (None, 0)), (seed, day))

    def test_derived_catalog_idempotent_for_reordered_rosters(self):
        r = runan_campaign
        for size in range(30):
            rng = Random(size)
            people = [dict(person_id=f'other-{i}', runtime_id=i) for i in range(size)]
            people.append(dict(person_id=r.GONG_DU, runtime_id=40))
            rng.shuffle(people)
            data = dict(id=r.SCENARIO, people=people, officer_count=len(people), appearance_locations={},
                        era_assignments={}, equipment_initial={})
            r.configure_catalog(data)
            once = deepcopy(data)
            for _ in range(3):
                r.configure_catalog(data)
            self.assertEqual(data, once)
            self.assertEqual(data['officer_count'], size + 2)
            self.assertEqual(sum(p['person_id'] == r.CAI_YANG for p in people), 1)
            for key in ('runtime_id', 'person_id'):
                conflict = deepcopy(data)
                conflict['people'][-1][key] = conflict['people'][0][key]
                before = deepcopy(conflict)
                with self.assertRaises(ValueError):
                    r.configure_catalog(conflict)
                self.assertEqual(conflict, before)

    def test_survivor_conservation_and_quota(self):
        for troops in product(range(4), repeat=3):
            for den in range(1, 9):
                for num in range(den + 1):
                    survivors = route_hazards.allocate_survivors(troops, num, den)
                    self.assertEqual(sum(survivors), sum(troops) * num // den)
                    for old, new in zip(troops, survivors):
                        self.assertLessEqual(new, old)
                        self.assertIn(new, {old*num//den, -(-old*num//den)})
        # A better whole-army ratio need not help every individual squad.
        self.assertEqual(route_hazards.allocate_survivors([1, 3, 3], 3, 7), [1, 1, 1])
        self.assertEqual(route_hazards.allocate_survivors([1, 3, 3], 4, 7), [0, 2, 2])

    def test_battle_fire_debits_only_grain_actually_destroyed(self):
        from remake import battle_supply
        rng = Random(603)
        for _ in range(100):
            initial, credit = rng.randrange(1000), rng.randrange(50)
            row = dict(remaining=initial, received=0, consumed=0, credit_units=credit, journal=[])
            supply = dict(days=1, settlement=None, sides={'attackers': row})
            battle = dict(extended=dict(supply=supply))
            for _ in range(15):
                amount = rng.randrange(400)
                if rng.randrange(2):
                    before = row['remaining']
                    debited = battle_supply.destroy(None, battle, 'attackers', amount)
                    self.assertEqual(debited, min(before, amount))
                else:
                    battle_supply.receive(None, battle, 'attackers', amount)
                self.assertEqual(initial + row['received'], row['remaining'] + battle_supply.burned(row))
                self.assertEqual((row['consumed'], row['credit_units']), (0, credit))
                supply['days'] += rng.randrange(2)
