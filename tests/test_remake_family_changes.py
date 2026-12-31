"""Family orders must keep biological links, history, and the existing payroll contract."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import civil_staff as staff, command_books, diplomacy, family_ai, households as h, succession
from remake.campaign import Campaign, Catalog
from remake.errors import GameError


class FamilyChanges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT / 'game/data/campaigns/208-10.json')

    def start(self, owner='wei', enabled=True):
        self.g = Campaign(self.catalog)
        self.city = 'wei' if owner == 'wei' else 'jiangxia'
        self.g.command('new', dict(seed=2026, faction=owner, **({'households': True} if enabled else {})), 0)

    @property
    def s(self):
        return self.g.state

    @property
    def pool(self):
        return self.s.extension[h.FIELD]

    @property
    def rows(self):
        return self.pool['couples']

    def marry(self, first=520, second=815, **more):
        self.g.command(
            'strategy',
            dict(city=self.city, action='marry', first=first, second=second, **more),
            self.g.revision,
        )

    def change(self, op, pair=0, **data):
        self.g.command(
            'strategy',
            dict(city=self.city, action='family_change', pair=pair, op=op, **data),
            self.g.revision,
        )

    def paid(self, op, cost, pair=0):
        gold = self.s.cities[self.city].gold
        books = command_books.remaining(self.s, self.s.player)
        self.change(op, pair)
        self.assertEqual(gold - self.s.cities[self.city].gold, cost)
        self.assertEqual(books - command_books.remaining(self.s, self.s.player), 1)

    def reject(self, *args, **kwargs):
        before = self.g.revision, self.g.export_save()
        with self.assertRaises(GameError):
            self.change(*args, **kwargs)
        self.assertEqual(before, (self.g.revision, self.g.export_save()))

    def restore(self):
        saved = self.g.export_save(compact=True)
        self.g.load_save(saved, self.g.revision)
        self.assertEqual(saved, self.g.export_save(compact=True))

    def advance(self, months):
        self.s.year, month = divmod(staff.month_index(self.s) + months, 12)
        self.s.month = month + 1
        h.settle(self.g, self.s)
        h.settle(self.g, self.s)
        h.validate(self.g, self.s)

    def choices(self):
        return {p['key']: p for p in h._candidates(self.g, self.s)}

    def test_promoted_opening_consort_counts_as_primary(self):
        game = Campaign(Catalog(ROOT / 'game/data/campaigns/215-08.json'))
        game.command('new', dict(faction='wu', seed=2026, households=True, opening_marriages=1), 0)
        state = game.state
        pool = state.extension[h.FIELD]
        first = next(row for row in pool['couples'] if row['parents'] == [552, 840])
        self.assertTrue(first['secondary'])
        pool['couples'].append(dict(parents=[552,443], start=pool['month'], kind='internal',
                                    owner='wu', home='danyang', secondary=True,
                                    origin={'jiangdong':512, 'south':512}))
        with self.assertRaises(ValueError):
            h.validate(game,state)
        first.update(secondary=False, promoted=pool['month'])
        h.validate(game,state)

    def test_separate_promote_and_remarry_same_turn(self):
        self.start()
        self.marry()
        self.marry(second=321, secondary=True)
        original = dict(self.rows[1])
        with patch.object(h, '_household_index', wraps=h._household_index) as scan:
            families = h.view(self.g, self.s)['families']
            self.assertEqual(scan.call_count, 1)
        self.assertEqual(set(families[0]['changes']), {'separate', 'repudiate'})
        self.assertEqual(set(families[1]['changes']), {'dismiss'})
        self.reject('promote', 1)
        self.reject('dismiss')
        self.assertIn(815, succession.ruler_relatives(self.s, 520, [815, 321]))
        self.paid('separate', 50)
        self.assertNotIn(815, succession.ruler_relatives(self.s, 520, [815, 321]))
        self.assertIn(815, self.choices())
        self.assertFalse(self.choices()[520]['wife'])
        self.assertEqual(self.choices()[520]['used'], 1)
        self.reject('repudiate')
        self.paid('promote', 50, 1)
        self.assertEqual(self.rows[1], dict(original, secondary=False, promoted=self.pool['month']))
        self.assertEqual(self.choices()[520]['used'], 0)
        self.reject('promote', 1)
        self.reject('dismiss', 1)
        self.restore()
        self.paid('repudiate', 100, 1)
        self.marry()
        self.assertIn(815, succession.ruler_relatives(self.s, 520, [815, 321]))
        self.assertEqual([False, False, True], [h._active(self.s, r) for r in self.rows])
        self.restore()

    def test_dismiss_retains_wife_and_releases_one_slot(self):
        self.start()
        self.marry()
        self.marry(second=321, secondary=True)
        self.reject('separate', 1)
        self.paid('dismiss', 30, 1)
        self.assertEqual(h._busy(self.s), {520, 815})
        self.assertIn(321, self.choices())
        self.assertEqual(self.choices()[520]['used'], 0)
        self.restore()
        self.marry(second=321, secondary=True)
        self.assertEqual(self.choices()[520]['used'], 1)

    def test_repudiation_both_bonds_persist_without_forbidding_new_union(self):
        self.start()
        self.marry()
        self.paid('repudiate', 100)
        self.restore()
        a, b, c = (self.choices()[k] for k in (520, 815, 321))
        self.assertEqual(a['bonds']['815'], -20)
        self.assertEqual(b['bonds']['520'], -20)
        self.assertEqual(
            family_ai._choice(
                [a, dict(b, age=a['age']), dict(c, age=a['age'] + 1)], 50, {a['city']: 500}, 520
            )[1]['key'],
            321,
        )
        self.marry()
        self.assertEqual(self.rows[1]['parents'], [520, 815])
        self.restore()

    def foreign(self):
        self.start('shu')
        diplomacy._change_relation(self.s, 'shu', 'wu', 100)
        options = self.choices()
        husband = next(
            p
            for p in options.values()
            if p['owner'] == 'wu' and not p['female'] and h._compatible(p, options[248])
        )
        # Restore a legacy treaty without a negotiated direction.
        h._couple(self.g, self.s, options[248], husband, 'treaty')
        self.restore()
        return husband['key']

    def test_treaty_pending_birth_belongs_to_fathers_house_not_initiator(self):
        father = self.foreign()
        self.assertEqual(self.rows[0]['partner'], 'wu')
        self.rows[0]['due'] = self.pool['month'] + 8
        self.restore()
        self.reject('repudiate')
        self.reject('separate')
        score = diplomacy.relation(self.s, 'shu', 'wu')
        self.paid('break_treaty', 0)
        self.assertEqual(diplomacy.relation(self.s, 'shu', 'wu'), score - 10)
        self.assertEqual(self.rows[0]['ended']['owner'], 'wu')
        self.assertEqual(self.s.officers[248].faction_id, 'shu')
        self.assertEqual(family_ai._reserves(self.g, self.s, {'wu', 'shu'})[0]['wu'], 1)
        self.restore()
        self.marry(439, 248)
        self.assertNotIn('due', self.rows[1])
        self.advance(9)
        self.s.day = 11
        h.settle(self.g, self.s)
        self.assertEqual(
            len(self.pool['children']), h.birth_count(self.s.seed, father, 248, self.pool['month'])
        )
        key = next(iter(self.pool['children']))
        self.assertEqual(self.pool['children'][key]['pair'], 0)
        self.assertNotIn('due', self.rows[0])
        self.advance(180)
        self.assertEqual(self.s.officers[key].faction_id, 'wu')
        self.assertEqual(
            set(h._line(self.s, key)['parents']), {self.s.officers[k].person_id for k in [father, 248]}
        )
        for parent in [father, 248]:
            self.assertEqual(succession.family_priorities(self.s, parent, [key]), {key: 0})

    def test_legacy_treaty_and_diplomatic_floor(self):
        self.foreign()
        del self.rows[0]['partner']
        self.restore()
        diplomacy._change_relation(self.s, 'shu', 'wu', 3 - diplomacy.relation(self.s, 'shu', 'wu'))
        info = h.view(self.g, self.s)['families'][0]['changes']
        self.assertEqual(info, {'break_treaty': dict(gold=0, loss=3, other='wu')})
        self.paid('break_treaty', 0)
        self.assertEqual(diplomacy.relation(self.s, 'shu', 'wu'), 0)
        self.reject('break_treaty')
        self.restore()

    def test_serving_child_stays_and_malformed_archive_is_rejected(self):
        self.start()
        self.marry()
        self.rows[0].pop('due', None)
        self.rows[0]['start'] -= 190
        self.pool['month'] -= 1
        self.rows[0]['due'] = [self.pool['month'] + 1, 0]
        h.settle(self.g, self.s)
        key = next(iter(self.pool['children']))
        self.pool['children'][key]['birth'] -= 180
        self.pool['month'] -= 1
        h.settle(self.g, self.s)
        self.restore()
        person = self.s.officers[key]
        before = h._child_record(self.g, self.s, key)
        self.paid('separate', 50)
        self.restore()
        self.assertEqual(person, self.s.officers[key])
        self.assertEqual(before, h._child_record(self.g, self.s, key))
        self.assertIn(key, succession.ruler_relatives(self.s, 520, [key]))
        self.assertEqual(succession.family_priorities(self.s, 815, [key]), {key: 0})
        self.assertFalse(h.view(self.g, self.s)['families'][0]['widowed'])
        end = self.rows[0]['ended']
        for update in [
            dict(month=self.pool['month'] + 1),
            dict(reason='dismiss'),
            dict(home='missing'),
            dict(reason='promote'),
        ]:
            with patch.dict(end, update), self.assertRaises(ValueError):
                h.validate(self.g, self.s)

    def test_unauthorized_unfunded_and_disabled_are_atomic(self):
        self.start(enabled=False)
        self.reject('separate')
        self.start()
        self.marry()
        self.reject('break_treaty')
        self.reject('separate', -1)
        self.reject('separate', True)
        self.reject('separate', gold=0)
        self.reject('promote')
        self.reject('erase')
        with patch.object(self.s, 'player', 'shu'):
            self.assertEqual(h._changes(self.s, self.rows[0], h._household_index(self.s)), {})
        with patch.object(command_books, 'remaining', return_value=0):
            self.reject('separate')
        self.s.cities[self.city].gold = 49
        self.reject('separate')
        self.assertNotIn('ended', self.rows[0])

    def test_seek_spouse_is_not_tied_to_an_ended_union(self):
        self.start()
        self.marry(second=None)
        former = self.rows[0]['parents'][1]
        self.paid('separate', 50)
        self.restore()
        self.assertIn(former, self.choices())
        self.marry(second=former)
        self.assertEqual(self.rows[1]['parents'][1], former)
        self.restore()

    def test_historical_transfer_still_costs_original_realms_and_no_spouse_privilege(self):
        self.start('shu')
        self.marry(439, 248)
        # Both officers already serve the initiating side, as after a marriage transfer.
        row = self.rows[0]
        row.update(kind='history', partner='wu')
        self.restore()
        score = diplomacy.relation(self.s, 'shu', 'wu')
        self.reject('separate')
        self.paid('break_treaty', 0)
        self.assertEqual(diplomacy.relation(self.s, 'shu', 'wu'), max(0, score - 10))
        self.assertEqual(self.s.officers[248].faction_id, 'shu')
        self.assertNotIn(248, succession.ruler_relatives(self.s, 439, [248]))
        self.restore()

    def test_existing_children_and_legacy_register_keep_their_links(self):
        self.start()
        self.marry(second=317)
        self.pool['version'] = 1
        del self.rows[0]['secondary']
        self.rows[0].pop('due', None)
        self.rows[0]['start'] -= 10
        self.pool['month'] -= 1
        self.rows[0]['due'] = [self.pool['month'] + 1, 0]
        h.settle(self.g, self.s)
        self.restore()
        key = next(iter(self.pool['children']))
        original = h._child_record(self.g, self.s, key)
        self.paid('separate', 50)
        self.marry(second=321)
        self.restore()
        self.assertEqual(original, h._child_record(self.g, self.s, key))
        book = h.view(self.g, self.s)
        self.assertEqual(book['families'][0]['children'][0]['key'], key)
        self.assertEqual(book['families'][1]['children'], [])
        self.assertEqual(book['families'][0]['changes'], {})
        self.assertEqual(book['families'][0]['custody'], 'wei')
        self.assertEqual(
            set(h._line(self.s, key)['parents']), {self.s.officers[k].person_id for k in [520, 317]}
        )
