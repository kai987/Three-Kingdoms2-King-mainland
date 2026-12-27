"""V2 works deposits, payroll clearing and surplus rotation in the 234 campaign."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (city_economy, civil_staff, command_books, facilities, fiscal, grain_units,
                    industry, mining, payroll, strategic_granary, tax_service, taxation)
from remake.errors import GameError
from remake.session import CampaignSession


class Reserves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
        opts = json.loads((ROOT/plan['rules']).read_text()) | plan['options']
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/234-02.json'], record_journal=False)
        cls.opts = dict(opts, faction='shu', taxation=5, fiscal_balance=2)
        cls.ss.command('new', cls.opts, 0)
        cls.opening = cls.ss.export_save(compact=True)

    def setUp(self):
        self.ss.load_save(self.opening,self.ss.revision)
        self.game = self.ss.game
        self.s = s = self.game.state
        self.c = s.cities['shujun']
        self.rows = s.extension['taxation']['cities']
        self.r = self.rows[self.c.id]
        self.pool = industry.pool(s)
        self.due = payroll.monthly_due(s,self.c)
        self.assertTrue(fiscal.revised(s,3))
        self.assertGreaterEqual(self.due['gold'],7)

    def repair(self, size=600):
        taxation.order(self.game,self.s,self.c,dict(action='repair_district',city=self.c.id,workers=size))

    def cancel(self):
        taxation.order(self.game,self.s,self.c,dict(action='cancel_repair',city=self.c.id))

    def mine(self):
        k,site = next((k,m) for k,m in self.pool['mining'].items() if m['city']==self.c.id)
        site.update(level=0,running=False)
        return k,site,mining.project(k,0)

    def test_same_turn_price_reserves_transport_and_never_double_bills(self):
        self.r['shift'] = dict(transport=51)
        self.r['unpaid'] = 9
        floor = 3*self.due['gold']+6+9
        self.c.gold = floor+35
        books = command_books.remaining(self.s,'shu')
        with self.assertRaises(GameError):
            self.repair()
        self.assertEqual(command_books.remaining(self.s,'shu'),books)
        self.assertEqual(self.c.gold,floor+35)
        self.c.gold += 1
        self.repair()
        self.assertEqual(self.c.gold,floor)
        self.assertEqual(fiscal.floors(self.s,self.c)[0],floor)
        self.assertEqual(fiscal.works_view(self.s,self.c)['deposit'],36)
        self.cancel()
        self.assertEqual(self.c.gold,floor+36)
        self.assertEqual(fiscal.works_view(self.s,self.c)['deposit'],0)
        with self.assertRaises(GameError):
            self.cancel()
        self.assertEqual(self.c.gold,floor+36)

    def test_two_crews_survive_cash_shock_and_transport_debt(self):
        k,m,spec = self.mine()
        self.c.gold,self.c.grain = 5000,50000
        self.r['policy']['service'] = 0
        self.repair()
        mining.operate(self.s,self.pool,self.c,k,'develop_site')
        self.assertEqual(self.c.gold,5000-36-spec['gold']-m['deposit'])
        start = fiscal.works_view(self.s,self.c)['deposit']
        self.c.gold = 0
        before = self.c.grain
        workers = 600+spec['workers']
        data = dict(jobs=dict(porters=51,civic=600),population=50000,sites={k:True})
        tax_service.shift(self.s,self.c,self.r,data)
        mining.progress(self.s,self.pool,{self.c.id:data})
        self.assertEqual(self.c.gold,0)
        self.assertEqual(self.c.grain,before-spec['grain'])
        self.assertEqual(self.r['shift']['works'],workers)
        self.assertEqual(self.r['shift']['short'],0)
        self.assertEqual(self.r['unpaid'],2)
        self.assertEqual(self.r['project']['left'],2)
        self.assertEqual(m['left'],spec['turns']-1)
        self.assertEqual(start-fiscal.works_view(self.s,self.c)['deposit'],self.r['shift']['wages'])
        with self.assertRaises(ValueError):
            tax_service.shift(self.s,self.c,self.r,data)

    def test_understaffed_hold_free_labor_and_last_shift_release(self):
        self.c.gold = 5000
        self.repair()
        self.r['policy']['service'] = 2
        data = dict(jobs={},population=50000,sites={})
        tax_service.shift(self.s,self.c,self.r,data)
        self.assertEqual(self.r['project']['deposit'],36)
        self.assertEqual(self.r['shift']['short'],600)
        for n in range(1,4):
            self.s.turn += 1
            data['jobs']['civic'] = 600
            tax_service.shift(self.s,self.c,self.r,data)
            self.assertEqual(self.c.gold,4964+12*n)
            self.assertEqual(self.r['shift']['wages'],0)
        self.assertEqual(self.r['project'],{})

    def test_pause_resume_funding_and_capture(self):
        key,m,plan = self.mine()
        self.c.gold,self.c.grain = 5000,50000
        def act(action):
            mining.operate(self.s,self.pool,self.c,key,action)
        act('develop_site')
        full = m['deposit']
        data = dict(jobs={},population=50000,sites={key:True})
        self.c.grain = 500
        tax_service.shift(self.s,self.c,self.r,data)
        mining.progress(self.s,self.pool,{self.c.id:data})
        self.assertEqual((m['deposit'],m['left']),(full,plan['turns']))
        self.c.grain = 50000
        act('pause_site')
        self.assertNotIn('deposit',m)
        self.assertEqual(self.c.gold,5000-plan['gold'])
        self.c.gold = fiscal.floors(self.s,self.c,100)[0]+full-1
        with self.assertRaises(GameError):
            act('resume_site')
        self.c.gold += 1
        act('resume_site')
        self.assertEqual(m['deposit'],full)
        self.c.gold = 5000
        self.repair()
        self.c.owner = 'wei'
        for _ in range(2):
            taxation.register(self.s,self.c)
            mining.reconcile(self.s,self.pool)
        self.assertEqual(self.c.gold,5000+full)
        self.assertFalse(m['running'])
        self.assertNotIn('deposit',m)
        self.assertFalse(self.rows[self.c.id]['project'])

    def test_saved_deposit_receipt_and_forged_amounts(self):
        self.repair()
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved,self.ss.revision)
        self.assertEqual(self.ss.export_save(compact=True),saved)
        s = self.ss.game.state
        row = s.extension['taxation']['cities'][self.c.id]
        self.assertEqual(row['project']['deposit'],36)
        row['project']['deposit'] = 37
        with self.assertRaises(ValueError):
            taxation.validate(self.ss.game,s)
        row['project']['deposit'] = 36
        row['settlement']['issued'] = 1
        with self.assertRaises(ValueError):
            taxation.validate(self.ss.game,s)
        row['settlement']['issued'] = 0
        key = next(k for k,m in industry.pool(s)['mining'].items() if m['city']==self.c.id)
        industry.pool(s)['mining'][key]['deposit'] = 1
        with self.assertRaises(AssertionError):
            mining.validate(s,industry.pool(s),self.assertTrue)

    def test_monthly_clearing_once_and_only_connected(self):
        donor = next(c for c in self.s.cities.values() if c.owner=='shu' and c!=self.c)
        for c in self.s.cities.values():
            if c.owner=='shu':
                c.gold = 0
        donor.gold = 10000
        self.r['hungry'] = 1
        self.c.grain = 50000
        edge = dict(mode='land',**{'from':self.c.id,'to':donor.id})
        with patch.object(self.game,'_known_routes',return_value=[edge]) as roads, \
                patch.object(city_economy,'garrison_grain',wraps=city_economy.garrison_grain) as scan, \
                grain_units.using(self.s):
            self.s.extension['civil_staff']['last_payroll_month'] -= 1
            civil_staff.settle_payroll(self.game,self.s)
            after = donor.gold,self.c.gold,self.c.grain
            civil_staff.settle_payroll(self.game,self.s)
            self.assertEqual(after,(donor.gold,self.c.gold,self.c.grain))
            self.assertEqual((roads.call_count,scan.call_count),(1,1))
        self.assertEqual(self.r['settlement']['covered'],self.due['gold'])
        self.assertEqual(self.rows[donor.id]['settlement']['paid'],self.due['gold'])
        self.assertEqual(self.c.gold,0)
        self.assertEqual(self.c.grain,50000-self.due['grain'])
        self.assertEqual(self.r['stipend'],{})
        self.assertTrue(all(str(k) not in self.s.extension.get('payroll',{}).get('shortfalls',{})
                            for k in self.c.roster.officer_ids))

    def test_route_changes_ownership_and_direction(self):
        a,b,c = [k for k,v in self.s.cities.items() if v.owner=='shu'][:3]
        edges = [{'from':a,'to':b},{'from':b,'to':c,'one_way':True}]
        def groups():
            return list(fiscal.districts(self.game,self.s,{a,b,c}))
        with patch.object(self.game,'_known_routes',return_value=edges):
            self.assertEqual(len(groups()),2)
            edges[1]['one_way'] = False
            self.assertEqual(groups(),[sorted([a,b,c])])
            self.s.cities[b].owner = 'wei'
            self.assertEqual(len(groups()),3)
            self.s.cities[b].owner = 'shu'
            edges.clear()
            self.assertEqual(len(groups()),3)

    def test_clearing_uses_exact_proportions_and_respects_floor(self):
        keys = ['a','b','c','d']
        self.assertEqual(dict(fiscal._shares(keys,dict(a=3,b=2,d=3),5)),dict(a=1,b=2,d=2))
        donor = next(c for c in self.s.cities.values() if c.owner=='shu' and c!=self.c)
        self.r['hungry'] = 1
        self.c.gold = 0
        floor = fiscal.floors(self.s,donor,100)[0]
        donor.gold = floor+2
        edge = {'from':self.c.id,'to':donor.id}
        with patch.object(self.game,'_known_routes',return_value=[edge]):
            fiscal.in_kind(self.game,self.s)
            self.assertEqual(donor.gold,floor)
            self.assertEqual(self.r['settlement']['covered'],2)
            self.assertEqual(self.rows[donor.id]['settlement']['paid'],2)

    def test_surplus_rotation_and_emergency_overlap(self):
        self.c.grain = 50000
        monthly = 50+self.due['grain']
        def quote(free):
            with patch.object(city_economy,'garrison_grain',return_value={self.c.id:20}), \
                    patch.object(city_economy,'civilian_grain',return_value=30), \
                    patch.object(facilities,'market_rate',return_value=7), \
                    patch.object(facilities,'_rule',return_value=1000), \
                    patch.object(strategic_granary,'available',return_value=free), \
                    patch.object(self.game,'_known_routes',return_value=[]):
                fiscal.in_kind(self.game,self.s)
        self.c.gold = 5000
        quote(12*monthly+142)
        self.assertFalse(self.r['stipend'])
        quote(12*monthly+143)
        self.assertEqual(self.r['stipend']['grain'],143)
        self.assertEqual(self.r['settlement']['issued'],1)
        self.r['hungry'] = 1
        quote(50000)
        self.assertFalse(self.r['stipend'])
        self.r['hungry'] = 0
        self.c.gold = self.due['gold']-1
        quote(50000)
        cap = self.due['gold']*15//100
        self.assertEqual(self.r['stipend']['gold'],cap)
        self.assertEqual(self.r['settlement']['issued'],cap-1)
        self.assertFalse(payroll_missing(self.s,self.c))
        self.assertEqual(self.c.gold,cap-1)
        self.assertEqual(self.c.grain,50000-self.due['grain']-(cap*1000+6)//7)

    def test_three_turns_both_seats_roundtrip(self):
        for human in (True,False):
            self.ss.command('new',dict(self.opts,faction='gongsun' if human else 'observer'),self.ss.revision)
            game = self.ss.game
            with patch.object(fiscal,'family_pay',wraps=fiscal.family_pay) as pay:
                for n in range(3):
                    if human:
                        self.ss.command('end_turn',{},self.ss.revision)
                        self.ss.command('ai',dict(turn=game.state.turn),self.ss.revision)
                        if game.state.phase=='arrivals':
                            self.ss.command('arrivals',{},self.ss.revision)
                    else:
                        self.ss.command('observe_turn',{},self.ss.revision)
                    self.assertEqual(pay.call_count,int(n==2))
            saved = self.ss.export_save(compact=True)
            self.ss.load_save(saved,self.ss.revision)
            self.assertEqual(saved,self.ss.export_save(compact=True))


def payroll_missing(state, city):
    unpaid = {}
    payroll.pay_city(state,city,{},unpaid)
    return unpaid
