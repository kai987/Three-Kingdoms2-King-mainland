"""Campaign actions, treasury conservation, safe retreats and AI-only guard policy."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
import test_remake_civil_staff_campaign as staff_cases
import test_remake_generated_officers as generated_cases
from test_remake_operations import start
from remake import (civil_staff as staff, command_books, diplomacy, fiscal, households,
                    operations, payroll, realm_support, strategic_ai)
from remake.campaign import Campaign
from remake.errors import GameError


class Discharge(unittest.TestCase):
    def setUp(self):
        self.t = staff_cases.CivilStaffCampaignTests()
        self.g = Campaign(staff_cases.staff_catalog())
        self.g.command('new', dict(faction='shu', seed=2026, households=True), 0)
        self.key = self.t.hire(self.g)
        self.action = dict(city='nanjun', staff=self.key)

    def reload(self):
        game = self.g
        saved = game.export_save()
        game.load_save(saved, game.revision)
        self.assertEqual(game.export_save(), saved)

    def test_no_books_appointment_and_rehire_same_person(self):
        g, key = self.g, self.key
        self.t.cmd(g, 'set_domestic', faction='shu', civil=key)
        self.assertEqual(g.state.extension['domestic']['factions']['shu']['civil'], key)
        s = g.state
        city = s.cities['nanjun']
        while command_books.remaining(s, s.player):
            command_books.spend(s, city, 'strategy')
        old = staff.runtime_view(s, self.t.pool(g)['people'][key])
        self.t.cmd(g, 'dismiss_staff', **self.action)
        self.reload()
        s = g.state
        self.assertNotEqual(s.extension['domestic']['factions']['shu']['civil'], key)
        self.assertEqual(command_books.remaining(s, s.player), 0)
        self.assertNotIn(key, g._free_candidates(s, s.cities['nanjun']))
        view = staff.view(g, s)['cities']['nanjun']
        self.assertEqual((view['occupancy'], view['monthly_salary'], view['monthly_salary_grain']), (0,0,0))
        self.assertEqual(view['former'][0]['id'], key)
        for action in ('dismiss_staff','rehire_staff'):
            self.t.fails_atomically(g, action, self.action)
        self.t.step(g)
        before = g.state.cities['nanjun'].gold
        self.t.cmd(g, 'rehire_staff', **self.action)
        self.reload()
        self.assertNotIn('discharges', self.t.pool(g))
        self.assertEqual(before-g.state.cities['nanjun'].gold, staff.RULES['hire_gold'])
        person = staff.runtime_view(g.state, self.t.pool(g)['people'][key])
        for k in ('name','profile','portrait','hired_month'):
            self.assertEqual(old[k], person[k])
        self.assertEqual(payroll.monthly_due(g.state, g.state.cities['nanjun']),
                         dict(gold=payroll.CLERK_GOLD, grain=payroll.CLERK_GRAIN))

    def test_both_parents_off_payroll_can_marry_and_raise_children(self):
        g, key = self.g, self.key
        self.t.cmd(g, 'dismiss_staff', **self.action)
        self.t.cmd(g, 'strategy', action='marry', city='nanjun', first=key, second=None)
        parents = set(g.state.extension['households']['couples'][0]['parents'])
        mate, = parents - {key}
        self.t.cmd(g, 'dismiss_staff', city='nanjun', staff=mate)
        self.reload()
        for _ in range(36):
            self.t.step(g)
            self.assertTrue(parents.isdisjoint(g.state.cities['nanjun'].roster.officer_ids))
            self.assertEqual(payroll.monthly_due(g.state, g.state.cities['nanjun']), dict(gold=0, grain=0))
        self.reload()
        family = households.view(g, g.state)
        self.assertTrue(family['families'][0]['children'])
        for i in parents:
            self.assertTrue(family['members'][i]['discharged'])
            self.assertFalse(family['members'][i]['serving'])
            self.assertNotIn(i, [r['key'] for r in family['candidates']])
        self.t.cmd(g, 'rehire_staff', **self.action)
        self.reload()
        self.assertEqual(set(g.state.extension['households']['couples'][0]['parents']),parents)

    def test_transfer_does_not_lose_soldiers_or_reactivate_pay(self):
        t = generated_cases.GeneratedOfficerTests()
        g, key = t.new()
        t.cmd(g, 'allocate', city='nanjun', officer=key, troops=321)
        t.reset_turn(g)
        t.cmd(g, 'transfer', source='nanjun', target='xiangyang', officers=[key])
        t.cmd(g, 'dismiss_staff', city='nanjun', staff=key)
        self.assertEqual(self.t.pool(g)['discharges'][key], 'returning')
        self.assertEqual(payroll.monthly_due(g.state, g.state.cities['nanjun']), dict(gold=0, grain=0))
        g.load_save(g.export_save(),g.revision)
        arrival = g.state.extension['travel']['marches'][0]['arrival_turn']
        while g.state.turn < arrival:
            t.reset_turn(g)
        t.cmd(g, 'arrivals')
        self.assertEqual(g.state.extension['free_locations'][key], 'xiangyang')
        self.assertEqual(self.t.pool(g)['discharges'][key], 'local')
        self.assertEqual(g.state.officers[key].troops, 0)
        g.validate(g.state)

    def test_invalid_dismissals_and_malformed_register(self):
        g = self.g
        for change in [dict(city='xiangyang'), dict(staff=439), dict(city='yingchuan'), dict(extra=True)]:
            self.t.fails_atomically(g, 'dismiss_staff', self.action | change)
        self.t.cmd(g, 'dismiss_staff', **self.action)
        for bad in [{}, {self.key:'returning'}, {self.key:'elsewhere'}, {'clerk-999999':'local'}]:
            with patch.dict(self.t.pool(g), discharges=bad), self.assertRaises(ValueError):
                staff.validate(g,g.state)


class RealmSupport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = start(23)
        cls.opening = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.opening, self.session.revision)
        self.g = self.session.game
        self.s = self.g.state
        self.rules = self.s.extension[operations.FIELD]
        self.assertFalse(realm_support.enabled(self.s))
        self.rules['support'] = True

    def test_save_and_single_monthly_clearing(self):
        save = self.session.export_save(compact=True)
        self.session.load_save(save, self.session.revision)
        g = self.session.game
        s = g.state
        self.assertTrue(realm_support.enabled(s))
        with patch.dict(s.extension[operations.FIELD], support=1), self.assertRaises(ValueError):
            operations.validate(g, s)
        s.extension['civil_staff']['last_payroll_month'] -= 1
        with patch.object(realm_support, 'emergency_pay', wraps=realm_support.emergency_pay) as settle:
            staff.settle_payroll(g, s)
            first = {k:(c.gold,c.grain) for k,c in s.cities.items()}
            staff.settle_payroll(g, s)
            self.assertEqual(first, {k:(c.gold,c.grain) for k,c in s.cities.items()})
            settle.assert_called_once()

    def test_district_and_reserves_no_credit_creation(self):
        s = self.s
        keys = sorted(c.id for c in s.cities.values() if c.owner == 'wei')[:4]
        a,b,c,d = keys
        due = {k:dict(gold=20,grain=50) for k in keys}
        accounts = s.extension['taxation']['cities']
        for k,gold in zip(keys,(99,0,10,1000)):
            city, row = s.cities[k], accounts[k]
            city.gold, city.grain = gold, 200
            row.update(stipend={}, settlement=dict(covered=0,paid=0), hungry=0, debt=0,
                       unpaid=0, history=[], flow=dict(due=0))
        accounts[b]['stipend']['gold'] = 5
        accounts[c]['settlement']['covered'] = 3
        groups = [(a,b,c),(d,)]
        with patch.object(fiscal, 'commitments', return_value=(20,0)):
            realm_support.emergency_pay(s, groups, accounts, due)
            self.assertEqual(s.cities[a].gold, 80)  # floor, project and two payrolls
            self.assertEqual(accounts[a]['settlement']['paid'], 19)
            self.assertEqual(sum(accounts[k]['settlement']['covered'] for k in keys), 22)
            self.assertEqual(s.cities[d].gold, 1000)
            s.cities[a].gold = 999
            accounts[a]['hungry'] = 1
            realm_support.emergency_pay(s, groups, accounts, due)
            self.assertEqual(s.cities[a].gold, 999)
        self.assertTrue(all(s.cities[k].grain==200 for k in keys))

    def test_refuge_recomputes_after_every_arrival(self):
        g,s = self.g,self.s
        target = s.cities['shujun']
        homes = [c for c in s.cities.values() if c.owner==target.owner and c!=target][:2]
        for c in homes:
            c.roster.officer_ids.clear()
            c.gold, c.grain = 10000, 10000
        with patch.object(g,'_neighbors',return_value=[c.id for c in homes]) as neighbors, \
                patch.object(payroll,'monthly_due',wraps=payroll.monthly_due) as wage:
            for key, home in realm_support.retreat(g,s,target,s.cities['wei']):
                home.roster.officer_ids.append(key)
            neighbors.assert_called_once()
            self.assertEqual(wage.call_count,2)
        sizes = [len(c.roster.officer_ids) for c in homes]
        self.assertLessEqual(abs(sizes[0]-sizes[1]),1)
        self.assertGreater(min(sizes),0)

    def test_fighting_minor_keeps_half_and_cannot_be_bought_out(self):
        g,s = self.g,self.s
        city = s.cities['shujun']
        enemy = [c for c in s.cities.values() if c.owner=='wei']
        s.turn = 37
        city.gold,city.grain = 0, 500
        power = {'shu':1250,'wei':50000}
        self.assertFalse(diplomacy._can_surrender(s,45,enemy,[city],power))
        ai = strategic_ai.StrategicAI(g,s)
        live = ai.available(city)[:3]
        for key in live:
            s.officers[key].troops = 500
        ai.small_realms.add('shu')
        with patch.object(ai,'threat',return_value=0),patch.object(ai,'available',return_value=live):
            self.assertEqual(len(ai.army(city)),1)
            with patch.dict(self.rules, support=False):
                self.assertTrue(diplomacy._can_surrender(s,45,enemy,[city],power))
                self.assertEqual(len(ai.army(city)),2)
            live[:] = live[:1]
            self.assertEqual(ai.army(city,target=enemy[0].id),[])
            ai.small_realms.discard('shu')
            self.assertEqual(ai.army(city,target=enemy[0].id),live)
