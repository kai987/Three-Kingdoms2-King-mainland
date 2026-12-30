"""Boundaries for family-only residents, commands and reproducible ages."""
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import civil_staff as staff, households as h, operations, domestic
from remake.campaign import Campaign, Catalog
from remake.errors import GameError


class FamilyAges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def setUp(self):
        self.game = Campaign(self.catalog)
        self.game.command('new', dict(seed=2026, faction='wei', households=True), 0)
        self.refresh()

    def refresh(self):
        self.s = self.game.state
        self.pool = self.s.extension[h.FIELD]
        self.people = self.s.extension['civil_staff']
        self.city = self.s.cities['wei']

    def marry(self, first=520, second=815, **fields):
        self.game.command('strategy', dict(action='marry', city='wei', first=first, second=second,
                                           **fields), self.game.revision)
        self.refresh()

    def restore(self):
        saved = self.game.export_save()
        self.game.load_save(saved, self.game.revision)
        self.assertEqual(self.game.export_save(), saved)
        self.refresh()

    def child(self, months, girl=True):
        self.marry()
        now = staff.month_index(self.s)
        pair = self.pool['couples'][0]
        pair['start'] = now - months - 8
        n = self.people['next_id']
        while True:
            key = f'clerk-{n:06d}'
            if staff._seed(h._child_seed(self.s,key,520,815,now-months)) % 2 == girl:
                break
            n += 1
        self.people['next_id'] = n + 1
        self.pool['children'][key] = dict(pair=0, birth=now-months, art_version=h.art.EDITION,
            sibling=0, origin=pair['origin'].copy(), stats=[h._stats(self.s.officers[k]) for k in pair['parents']])
        self.restore()
        return key

    def advance(self, months):
        for _ in range(months):
            self.s.year, month = divmod(staff.month_index(self.s)+1,12)
            self.s.month = month + 1
            h.settle(self.game,self.s)
            h.settle(self.game,self.s)

    def choices(self):
        return {p['key']:p for p in h._candidates(self.game,self.s)}

    def test_clerks_old_dates_and_linear_weights(self):
        ages = Counter(staff.lifespan(n) for n in range(1081))
        self.assertEqual(ages, Counter({i:106-i for i in range(60,106)}))
        for city in self.people['cities'].values():
            person = city['candidate']
            if not person:
                continue
            self.assertIn(staff.age_at(person,person['offered_month']),range(15,21))
            old = dict(person)
            del old['life_version']
            before = staff.definition(old)
            self.assertIn(self.s.year-before.birth_year, range(20,36))
            self.assertIn(before.death_year-before.birth_year, range(60,76))
            city['candidate'] = old
            break
        self.restore()
        self.assertEqual(staff.definition(old),before)

    def test_pre_service_marriage_and_child_of_uncommissioned_mother(self):
        daughter = self.child(156)
        self.assertEqual(self.choices()[daughter]['age'],13)
        self.assertNotIn(daughter,self.city.roster.officer_ids)
        self.assertNotIn(daughter,self.people['people'])
        self.assertFalse(operations.fit(self.s,self.city,daughter))
        self.assertFalse(domestic._working(self.s,'wei',daughter))
        with self.assertRaises(GameError):
            self.game.command('strategy',dict(action='district',city='wei',members=['wei'],leader=daughter,
                               policy='guard',grain=0,reserve=0,objective=''),self.game.revision)
        seed = staff._seed
        with patch.object(staff,'_seed',side_effect=lambda k: 99 if k.startswith('family:') else seed(k)):
            self.marry(first=daughter,second=None)
        self.restore()
        pair = self.pool['couples'][1]
        husband = pair['parents'][0]
        self.assertEqual(pair['due'],staff.month_index(self.s)+8)
        self.assertGreaterEqual(h._age(self.game,self.s,husband),15)
        self.assertNotIn(daughter,self.s.officers)
        self.advance(7)
        self.assertEqual(len(self.pool['children']),1)
        self.advance(1)
        grandchild = list(self.pool['children'])[-1]
        self.assertEqual(h._age(self.game,self.s,grandchild),0)
        before = h._child_record(self.game,self.s,grandchild)
        self.advance(15)
        self.assertNotIn(daughter,self.s.officers)
        with patch.object(self.game,'_city_occupancy',wraps=self.game._city_occupancy) as occupancy:
            self.advance(1)
            self.assertLessEqual(occupancy.call_count,len(self.s.cities))
        self.assertEqual(self.city.roster.officer_ids.count(daughter),1)
        self.assertEqual(h._child_record(self.game,self.s,grandchild),before)
        self.assertEqual(staff.age_at(self.people['people'][daughter],staff.month_index(self.s)),15)
        h.validate(self.game,self.s)

    def test_service_month_and_male_minimum(self):
        son = self.child(179,False)
        self.assertNotIn(son,self.choices())
        self.advance(1)
        self.assertEqual(self.choices()[son]['age'],15)
        self.assertIn(son,self.s.officers)
        self.assertEqual(staff.definition(self.people['people'][son]).service_year,self.s.year)

    def test_female_minimum_and_rejected_attempt_is_atomic(self):
        key = self.child(155)
        self.assertNotIn(key,self.choices())
        before = self.game.export_save()
        with self.assertRaises(GameError):
            self.marry(first=key,second=None)
        self.assertEqual(self.game.export_save(),before)
        self.advance(1)
        self.assertIn(key,self.choices())

    def test_match_before_service_waits_for_15_and_stays_a_clerk(self):
        with patch.object(h,'_match_age',return_value=13):
            self.marry(second=None)
        self.restore()
        key = self.pool['couples'][0]['parents'][1]
        self.assertNotIn(key,self.s.officers)
        self.assertNotIn(key,self.choices())
        self.assertIn(key,h._busy(self.s))
        self.advance(23)
        self.assertNotIn(key,self.s.officers)
        self.advance(1)
        self.assertIn(key,self.s.officers)
        self.assertNotIn('birth_month',self.people['people'][key])
        self.assertNotIn(key,self.pool['children'])
        self.assertEqual(h._age(self.game,self.s,key),15)
        h.validate(self.game,self.s)
        staff.synchronize(self.game,self.s,checks=False)
        staff.validate(self.game,self.s)

    def test_role_limits_downgrade_and_no_implicit_secondary(self):
        self.marry()
        self.assertEqual(self.choices()[520]['limit'],8)
        with self.assertRaises(GameError):
            self.marry(second=None)
        with self.assertRaises(GameError):
            self.marry(second=508,secondary=True)  # Cao Xian
        self.marry(second=321,secondary=True)
        self.restore()
        self.assertEqual(self.choices()[520]['used'],1)
        self.assertNotIn(321,self.choices())
        self.assertNotIn(815,self.choices())
        with patch.dict(self.s.extension['leaders'],wei=321), patch.object(h.battle_command,'governor',return_value=None):
            self.assertNotIn(520,self.choices())
            h.validate(self.game,self.s)
        self.assertEqual(h._capacity(self.s,1,set(),{1}),2)
        self.assertEqual(h._capacity(self.s,1,set(),set()),1)
        self.assertEqual(h._capacity(self.s,'clerk-000001',set(),set()),0)

    def test_same_surname_and_direct_lines_only(self):
        def candidate(i, surname, woman, ancestors, parents):
            return dict(identity=i, surname=h._surname(surname).translate(h._VARIANTS),
                        female=woman,kin=ancestors,parents=parents)
        man = candidate('a','诸葛亮',False,['x','y'],['x'])
        self.assertFalse(h._compatible(man,candidate('b','諸葛',True,[],[])))
        self.assertFalse(h._compatible(man,candidate('y','張',True,[],[])))
        self.assertFalse(h._compatible(man,candidate('b','張',True,['x'],['x'])))
        self.assertTrue(h._compatible(man,candidate('b','張',True,['z','y'],['z'])))
        self.assertTrue(h._compatible(man,candidate('b','張',True,['z','x'],['z'])))

    def test_conception_month_boundaries_and_no_reroll(self):
        self.assertEqual([h.conception_rate(n) for n in (12,13,15,16,18,19,20,29,30,34,35,39,40,44,45,46)],
                         [0,100,100,225,225,250,275,275,175,175,115,115,30,30,20,0])
        calls, seed = [], staff._seed
        def draw(key):
            if key.startswith('family:'):
                calls.append(key)
                return 275 if len(calls)==1 else 274
            return seed(key)
        with patch.object(staff,'_seed',side_effect=draw):
            self.marry(second=321)
            self.assertNotIn('due',self.pool['couples'][0])
            self.advance(1)
            self.assertEqual(self.pool['couples'][0]['due'],self.pool['month']+8)
            self.advance(7)
            self.assertEqual(len(calls),2)
            self.assertFalse(self.pool['children'])
            self.advance(41)
            self.assertEqual(len(self.pool['children']),6)
            self.assertEqual(len(calls),8)
            self.assertEqual(len(set(calls)),8)
            h.validate(self.game,self.s)
        self.s.officers[321].alive = False
        self.advance(8)
        self.assertEqual(len(self.pool['children']),6)
        self.assertNotIn('due',self.pool['couples'][0])

    def test_save_rejects_bad_due_and_underage_service(self):
        key = self.child(180)
        self.pool['month']-=1
        h.settle(self.game,self.s)
        self.game.command('strategy',dict(city='wei',action='delegate',automatic=True,
                          personnel=True,military=True,development='balanced'),self.game.revision)
        self.restore()
        with patch.dict(self.pool['couples'][0],due=self.pool['month']+9),self.assertRaises(ValueError):
            h.validate(self.game,self.s)
        with patch.dict(self.people['people'][key],hired_month=self.pool['month']-1),self.assertRaises(ValueError):
            h.validate(self.game,self.s)


    def test_large_sibship_recycles_after_exhaustion(self):
        for region in h.art.REGIONS:
            for gender in ('male', 'female'):
                def face(i):
                    return h.art.descendant({region:1024},gender,123,set(),i)
                first = [face(i) for i in range(6)]
                self.assertEqual(len(set(first)),6)
                self.assertTrue(face(86))
                if region == 'plain':
                    self.assertIn(face(86), {face(i) for i in range(12)})

    def test_multiple_delivery_identity_spacing_and_save(self):
        seed = staff._seed
        def always(key):
            return 8 if key.startswith('family:') else seed(key)
        with patch.object(staff,'_seed',side_effect=always):
            self.marry(second=321)
        for size in [2,3,4,5]:
            with self.subTest(size=size), patch.object(h,'birth_count',return_value=size):
                self.pool['month'] -= 1
                row = self.pool['couples'][0]
                row['start'] = self.pool['month'] - 7
                row['due'] = self.pool['month'] + 1
                h.settle(self.game,self.s)
                h.settle(self.game,self.s)
                self.restore()
                twins = h.view(self.game,self.s)['families'][0]['children']
                self.assertEqual(len(twins),size)
                self.assertEqual(len(set(t['name'] for t in twins)),size)
                self.assertEqual(len(set(t['key'] for t in twins)),size)
                self.assertEqual(sorted(t['order'] for t in twins),list(range(1,size+1)))
                self.assertTrue(all(t['multiple']==size and t['age']==0 and not t['serving'] for t in twins))
                self.assertEqual(len({tuple(t['stats']) for t in twins}),size)
                with patch.dict(self.pool['children'][twins[1]['key']],order=1), self.assertRaises(ValueError):
                    h.validate(self.game,self.s)
                self.pool['children'].pop(twins[-1]['key'])
                with self.assertRaises(ValueError):
                    h.validate(self.game,self.s)
                self.pool['children'].clear()

    def test_widow_waits_for_existing_pregnancy(self):
        self.marry(second=321)
        row = self.pool['couples'][0]
        row['due'] = self.pool['month']+8
        self.s.officers[520].alive = False
        second = self.choices()[321]
        before = self.pool['month']
        husband = next(c for c in self.choices().values() if c['owner']=='wei' and h._compatible(c,second))
        h._couple(self.game,self.s,husband,second,'internal')
        self.assertNotIn('due', self.pool['couples'][-1])
        self.advance(8)
        self.assertEqual([k['pair'] for k in self.pool['children'].values()],[0])
        if 'due' in self.pool['couples'][1]:
            self.assertGreaterEqual(self.pool['couples'][1]['due'],before+16)
        h.validate(self.game,self.s)

    def test_legacy_register_keeps_dates(self):
        self.marry()
        self.pool['version'] = 1
        del self.pool['couples'][0]['secondary']
        self.restore()
        self.assertEqual(self.pool['version'],1)
        self.marry(second=321,secondary=True)
        self.restore()
        self.assertEqual(len(self.pool['couples']),2)


class CalendarDelivery(unittest.TestCase):
    def test_real_turn_twins_over_new_year(self):
        from test_remake_civil_staff_campaign import CivilStaffCampaignTests, staff_catalog
        game = Campaign(staff_catalog())
        game.command('new',dict(faction='shu',households=True,seed=88),0)
        game.command('strategy',dict(action='marry',city='xiangyang',first=439,second=None),game.revision)
        pool = lambda: game.state.extension[h.FIELD]
        self.assertEqual(pool()['couples'][0]['due'],pool()['month']+8)
        step = CivilStaffCampaignTests().step
        for turn in range(1,25):
            step(game)
            if turn in (7,23,24):
                before = game.export_save()
                game.load_save(before,game.revision)
                self.assertEqual(game.export_save(),before)
            self.assertEqual(len(pool()['children']),0 if turn<24 else 2)
        self.assertEqual([c['order'] for c in pool()['children'].values()],[1,2])
        self.assertTrue(all(k not in game.state.officers for k in pool()['children']))


if __name__ == '__main__':
    unittest.main()
