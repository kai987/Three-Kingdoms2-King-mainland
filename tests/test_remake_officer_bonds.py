"""The social opt-in, not the calendar or the previews, owns tie changes."""

from pathlib import Path
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import (
    campaign,
    households as h,
    officer_bonds as rel,
    command_books,
    civil_staff as staff,
    battle_command as bc,
    diplomacy,
    domestic,
    succession,
    tactic_effects as tactics,
    treasures,
)
from remake.errors import GameError


class Bonds(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = campaign.Catalog(ROOT / 'game/data/campaigns/208-10.json')

    def start(self, owner='shu', enabled=True):
        self.g = campaign.Campaign(self.catalog)
        self.city = 'jiangxia' if owner == 'shu' else 'wei'
        extra = dict(officer_bonds=True) if enabled else {}
        self.g.command('new', dict(seed=2026, faction=owner, households=True, **extra), 0)

    @property
    def state(self):
        return self.g.state

    @property
    def pool(self):
        return self.state.extension['households']

    def order(self, action='bond_action', **kw):
        self.g.command('strategy', dict(city=self.city, action=action, **kw), self.g.revision)

    def reject(self, **kw):
        before = self.g.export_save(), self.g.revision
        with self.assertRaises(GameError):
            self.order(**kw)
        self.assertEqual(before, (self.g.export_save(), self.g.revision))

    def edge(self, a, b):
        return rel.graph(self.state)['edges'][rel.pair(a, b)]

    def score(self, a, b):
        self.assertEqual(rel.score(self.state, a, b), rel.score(self.state, b, a))
        return rel.score(self.state, a, b)

    def advance(self, n=1):
        for _ in range(n):
            s = self.state
            s.year, m = divmod(staff.month_index(s) + 1, 12)
            s.month = m + 1
            h.settle(self.g, s)
            h.settle(self.g, s)
            h.validate(self.g, s)

    def reload(self):
        saved = self.g.export_save(compact=True)
        self.g.load_save(saved, self.g.revision)
        self.assertEqual(saved, self.g.export_save(compact=True))

    def test_import_existing_union_once_and_read_only_projection(self):
        self.start(enabled=False)
        self.order('marry', first=439, second=248)
        self.reload()
        self.assertIsNone(rel.graph(self.state))
        before = deepcopy(self.pool)
        books = command_books.remaining(self.state, 'shu')
        rng = self.state.rng.draws
        self.order('bond_enable')
        self.assertEqual(before, {k: v for k, v in self.pool.items() if k != 'social'})
        self.assertEqual(books, command_books.remaining(self.state, 'shu'))
        self.assertEqual(self.state.rng.draws, rng)
        self.reject(action='bond_enable')
        saved = self.g.export_save()
        with patch.object(self.g, '_march_ids', wraps=self.g._march_ids) as scan:
            one = h.view(self.g, self.state)
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(one, h.view(self.g, self.state))
        self.assertEqual(one['families'][0]['affinity'], self.score(439, 248))
        self.assertEqual(saved, self.g.export_save())
        self.reload()

    def test_relationship_orders_costs_and_invalid_arguments(self):
        self.start()
        old = self.state.cities[self.city].gold
        self.reject(first=True, second=98, op='visit')
        self.reject(first=439, second=439, op='visit')
        self.reject(first=439, second=520, op='visit')
        self.reject(first=439, second=98, op='sworn')
        self.reject(first=98, second=439, op='mentor')
        self.order(first=439, second=98, op='mentor')
        self.assertEqual(self.edge(439, 98)['kind'], 'mentor')
        self.assertEqual(self.score(439, 98), 60)
        self.assertEqual(old - self.state.cities[self.city].gold, 30)
        self.reject(first=439, second=98, op='gift')
        self.reload()
        self.advance()
        self.assertEqual(self.score(439, 98), 61)

    def test_gifts_spend_real_treasure_and_sworn_is_not_blood(self):
        self.start()
        gifts = treasures.count(self.state, self.city)
        self.order(first=439, second=98, op='gift')
        self.assertEqual(self.score(439, 98), 60)
        self.assertEqual(treasures.count(self.state, self.city), gifts - 1)
        self.assertEqual(self.edge(951, 146)['kind'], 'sworn')
        self.assertNotIn(146, succession.family_priorities(self.state, 951, [146]))
        rel.change(self.state, 595, 999, 15, 'visit')
        self.order(first=595, second=999, op='sworn')
        self.assertEqual(self.edge(595, 999)['kind'], 'sworn')
        self.assertEqual(self.score(595, 999), 80)
        self.reload()

    def test_month_guard_same_city_separation_reunion_and_no_draws(self):
        self.start()
        self.order(first=439, second=98, op='visit')
        self.assertEqual(self.score(439, 98), 55)
        self.assertEqual(self.score(951, 655), 90)
        draws = self.state.rng.draws
        with (
            patch.object(rel, '_colleagues', wraps=rel._colleagues) as add,
            patch.object(rel, '_homes', wraps=rel._homes) as scan,
        ):
            self.advance(2)
            self.assertEqual((scan.call_count, add.call_count), (2, 2))
        self.assertEqual(self.score(439, 98), 57)
        with patch.object(self.g, '_march_ids', return_value={98, 655}):
            self.advance(5)
            self.assertEqual(self.score(439, 98), 57)
            self.advance()
            self.assertEqual(self.score(439, 98), 56)
            self.assertEqual(self.score(951, 655), 89)
        self.advance()
        self.assertEqual(self.edge(439, 98)['away'], 0)
        self.assertEqual(self.score(439, 98), 57)
        self.assertEqual(self.state.rng.draws, draws)

    def test_parent_and_half_siblings_survive_remarriage_and_change(self):
        self.start('wei')
        self.order('marry', first=520, second=317)
        self.order('marry', first=520, second=321, secondary=True)
        for row in self.pool['couples']:
            row['due'] = self.pool['month'] + 8
        self.order('family_change', op='separate', pair=0)
        self.order('family_change', op='promote', pair=1)
        self.reload()
        self.advance(8)
        a, b = (next(k for k, e in self.pool['children'].items() if e['pair'] == i) for i in (0, 1))
        self.assertEqual(self.edge(a, b)['kind'], 'sibling')
        self.assertEqual(self.edge(a, 520)['kind'], 'parent')
        self.assertEqual(self.edge(a, 317)['a'], 317)
        self.assertEqual(self.score(a, b), 75)
        self.assertEqual(self.score(520, a), 80)
        self.advance()
        self.assertEqual(self.score(a, b), 76)
        self.assertEqual(self.score(520, a), 81)
        self.assertEqual(self.pool['children'][a]['pair'], 0)

    def test_fertility_scales_existing_trial_but_respects_cap(self):
        self.start()
        self.order('marry', first=439, second=248)
        row = self.pool['couples'][0]
        for value, rate in [(0, 150), (50, 200), (100, 250)]:
            self.edge(439, 248)['value'] = value
            self.assertEqual(rel.fertility(self.state, row, 200), rate)
            row.pop('due', None)
            with (
                patch.object(h, 'conception_rate', return_value=200),
                patch.object(staff, '_seed', return_value=205),
            ):
                h._conceive(self.g, self.state, row, self.pool['month'])
            self.assertEqual('due' in row, value == 100)
        row.pop('due', None)
        with patch.object(h, '_age_at', return_value=46), patch.object(staff, '_seed', return_value=0):
            h._conceive(self.g, self.state, row, self.pool['month'])
        self.assertNotIn('due', row)

    def test_same_turn_reconciliation_uses_current_affinity(self):
        self.start('wei')
        self.order('marry', first=520, second=815)
        self.order('family_change', op='repudiate', pair=0)
        rel.change(self.state, 520, 815, 49-self.score(520, 815), 'visit')
        before = self.g.export_save(compact=True)
        with self.assertRaises(GameError):
            self.order('marry', first=520, second=815)
        self.assertEqual(before, self.g.export_save(compact=True))
        rel.change(self.state, 520, 815, 1, 'visit')
        self.order('marry', first=520, second=815)
        self.reload()
        old, new = self.pool['couples']
        self.assertEqual(old['ended']['month'], new['start'])
        self.assertEqual(old['parents'], new['parents'])

    def test_spousal_deltas_keep_legacy_blood_and_clamp(self):
        self.start('wei')
        self.order('marry', first=520, second=815)
        original = self.score(520, 815)
        self.order('marry', first=520, second=321, secondary=True)
        self.assertEqual(self.score(520, 815), original - 5)
        side = self.score(520, 321)
        self.order('family_change', op='repudiate', pair=0)
        self.assertEqual(self.score(520, 815), original - 35)
        self.order('family_change', op='promote', pair=1)
        self.assertEqual(self.score(520, 321), side + 15)
        rel.change(self.state, 520, 815, -100, 'enemy')
        self.assertEqual(self.score(520, 815), 0)
        rel.change(self.state, 520, 321, 100, 'gift')
        self.assertEqual(self.score(520, 321), 100)
        self.reload()

    def test_quarterly_effects_are_bounded_per_person_and_realm(self):
        self.start()
        s = self.state
        for a, b in ((951, 98), (439, 98), (595, 98)):
            rel.change(s, a, b, 45, 'gift')
        s.officers[98].loyalty = 65
        s.officers[999].loyalty = 70
        rel.change(s, 951, 999, -35, 'enemy')
        for a, b in ((439, 520), (999, 815)):
            rel._edge(rel.graph(s), a, b, 'sworn', 90)
        before = diplomacy.relation(s, 'shu', 'wei')
        self.advance(2)
        self.assertEqual(s.officers[98].loyalty, 65)
        self.advance()
        self.assertEqual((s.officers[98].loyalty, s.officers[999].loyalty), (66, 69))
        self.assertEqual(diplomacy.relation(s, 'shu', 'wei'), before + 1)
        for a, b in ((439, 520), (999, 815)):
            rel.change(s, a, b, -80, 'betray')
        self.advance(3)
        self.assertEqual(diplomacy.relation(s, 'shu', 'wei'), before)

    def test_recruitment_and_enemy_conversion_cannot_bypass_immunity(self):
        self.start()
        s = self.state
        a = s.officers[98]
        target = s.officers[321]
        target.loyalty = 60

        def odds():
            return (
                domestic.personnel_chance(a, target, 'recruit_officer', state=s),
                domestic.personnel_chance(a, target, 'persuade_officer', state=s),
                tactics.conversion_chance(a, target, state=s),
            )

        base = odds()
        rel.change(s, 98, 321, 40, 'gift')
        self.assertEqual(odds(), tuple(n + 10 for n in base))
        rel.change(s, 520, 321, 40, 'gift')
        self.assertEqual(odds(), base)
        target.loyalty = 71
        self.assertEqual(tactics.conversion_chance(a, target, state=s), 0)
        rel.allegiance(s, 98, 321, 'wei')
        self.assertEqual(self.score(321, 520), 70)

    def test_tactical_position_uses_one_ally_and_one_update_per_battle(self):
        from test_remake_battle_grid import fixture, position

        self.start()
        s = self.state
        _, _, battle = fixture(3, 1)
        ids = [951, 146, 655, 520]
        x = battle['extended']
        x['support'] = {str(i): dict(stunned=0, health=80) for i in ids}
        for i, (unit, k) in enumerate(zip(battle['attackers'] + battle['defenders'], ids)):
            unit['id'] = k
            position(battle, k, i, 1)
        units = battle['attackers'] + battle['defenders']

        def command():
            return bc.panels(s, battle, units)

        initial = self.g.export_save()
        with patch.object(rel, 'support', wraps=rel.support) as supports:
            p = command()
            self.assertEqual(supports.call_count, 1)
        self.assertEqual(p[951].synergy, 8)
        self.assertEqual(self.g.export_save(), initial)
        baseline = bc.losses(500, (bc.Panel(p[951].leadership), p[520]))
        self.assertGreater(bc.losses(500, (p[951], p[520])), baseline)
        x['support']['146']['stunned'] = 1
        position(battle, 655, 5, 1)
        self.assertEqual(command()[951].synergy, 0)
        position(battle, 655, 1, 2)
        self.assertEqual(command()[951].ally, 655)
        for _ in range(2):
            rel.contact(s, battle, 951, 520, 655)
        self.assertEqual(self.score(951, 655), 92)
        self.assertEqual(self.score(951, 520), 47)
        self.reload()

    def test_invalid_scores_unknown_ids_and_duplicate_month_rejected(self):
        self.start()
        edge = self.edge(146, 655)
        for update in (
            dict(value=101),
            dict(value=-1),
            dict(a=True),
            dict(b='absent'),
            dict(kind='fake'),
            dict(away=7),
        ):
            with patch.dict(edge, update), self.assertRaises(ValueError):
                rel.validate(self.state)
        with (
            patch.dict(rel.graph(self.state), dict(month=self.pool['month'] + 1)),
            self.assertRaises(ValueError),
        ):
            rel.validate(self.state)

    def test_family_rate_and_away_notices_are_read_only_and_monthly(self):
        self.start()
        self.order('marry', first=439, second=248)
        row = self.pool['couples'][0]
        row.pop('due', None)
        entry = h.view(self.g, self.state)['families'][0]
        self.assertEqual(entry['current_rate'], h._current_rate(self.g, self.state, row, self.pool['month']))
        with patch.object(self.g, '_note') as note, patch.object(h, '_conceive'):
            with patch.object(self.g, '_march_ids', return_value={439}):
                self.advance(7)
            self.assertEqual(self.edge(439, 248)['away'], 6)
            self.advance()
            self.assertEqual(self.edge(439, 248)['away'], 0)
            self.assertEqual(sum('夫妻團聚' in str(c) for c in note.call_args_list), 1)

    def test_real_attack_costs_one_roll_and_retains_cooperation(self):
        from test_remake_battle_grid import fixture, position

        self.start()
        s = self.state
        _, _, battle = fixture(2, 1)
        s.battle = battle
        x = battle['extended']
        ids = [951, 146, 520]
        x['support'] = {str(i): dict(stunned=0, health=80) for i in ids}
        for index, (unit, k) in enumerate(zip(battle['attackers'] + battle['defenders'], ids)):
            unit['id'] = k
            position(battle, k, index, 1)
        draws = s.rng.draws
        self.assertGreater(self.g._damage(s, battle['attackers'][0], battle['defenders'][0]), 0)
        self.assertEqual(draws + 1, s.rng.draws)
        self.assertEqual(self.score(951, 146), 92)
        self.assertEqual(self.score(951, 520), 47)
