"""Treasury, AI policy and small polities on a real 234 campaign."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (city_economy, civil_staff, command_books, diplomacy, fiscal,
                    grain_units, industry, mining, payroll, strategic_ai,
                    strategic_granary, tax_service as service, taxation)
from remake.errors import GameError
from remake.session import CampaignSession


class Fiscal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
        opts = json.loads((ROOT/plan['rules']).read_text()) | plan['options']
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/234-02.json'], record_journal=False)
        cls.ss.command('new',dict(opts,faction='shu',taxation=5,fiscal_balance=1),0)
        cls.opening = cls.ss.export_save(compact=True)

    def setUp(self):
        self.ss.load_save(self.opening,self.ss.revision)
        self.game = self.ss.game
        self.state = self.game.state
        self.city = self.state.cities['shujun']
        self.accounts = self.state.extension['taxation']['cities']
        self.row = self.accounts['shujun']
        self.ind = industry.pool(self.state)

    def test_legacy_and_round_trip(self):
        self.assertEqual(self.opening,self.ss.export_save(compact=True))
        self.assertTrue(fiscal.enabled(self.state))
        for v in (True,0,4,'1',{}):
            with self.assertRaises(GameError):
                fiscal.enable(self.state,v)
        self.state.extension.pop(fiscal.FIELD)
        self.assertEqual(fiscal.floors(self.state,self.city,1,2),(1,2))
        self.state.extension['taxation']['stage'] = 4
        with self.assertRaises(GameError):
            fiscal.enable(self.state,1)

    def test_treasury_fresh_after_work_cancel_and_arrears(self):
        s,c,r = self.state,self.city,self.row
        monthly = payroll.monthly_due(s,c)
        floor = 3*monthly['gold']
        r['unpaid'] = 11
        c.gold = floor + 11 + 35
        books = command_books.remaining(s,c.owner)
        data = dict(action='repair_district',city=c.id,workers=600)
        with self.assertRaises(GameError):
            taxation.order(self.game,s,c,data)
        self.assertEqual(command_books.remaining(s,c.owner),books)
        self.assertFalse(r['project'])
        c.gold += 1
        taxation.order(self.game,s,c,data)
        self.assertEqual(fiscal.floors(s,c)[0],c.gold)
        self.assertEqual(command_books.remaining(s,c.owner),books-1)
        taxation.order(self.game,s,c,dict(action='cancel_repair',city=c.id))
        self.assertEqual(fiscal.floors(s,c)[0],c.gold-36)
        self.assertEqual(command_books.remaining(s,c.owner),books-2)

    def test_stalled_works_never_take_salary(self):
        s,c,r = self.state,self.city,self.row
        r['policy']['service'] = 0
        r['project'] = dict(workers=600,left=3)
        c.gold = 3*payroll.monthly_due(s,c)['gold']
        keep = c.gold
        data = dict(jobs=dict(porters=51,civic=600),population=50000,sites={})
        service.shift(s,c,r,data)
        self.assertEqual((c.gold,r['unpaid'],r['project']['left']),(keep,2,3))
        with self.assertRaises(ValueError):
            service.shift(s,c,r,data)
        s.turn += 1
        c.gold += 14
        service.shift(s,c,r,data)
        self.assertEqual((c.gold,r['unpaid'],r['project']['left']),(keep+10,0,3))
        s.turn += 1
        c.gold += 4
        service.shift(s,c,r,data)
        self.assertEqual((c.gold,r['unpaid'],r['project']['left']),(keep,0,2))

    def test_mine_whole_period_and_resume(self):
        s,c = self.state,self.city
        key,mine = next((k,m) for k,m in self.ind['mining'].items() if m['city']==c.id)
        mine.update(level=0,running=False)
        spec = mining.project(key,0)
        gold,grain = fiscal.floors(s,c,100,500)
        fee = fiscal.wages(spec['workers'],spec['turns'])
        c.gold = gold+spec['gold']+fee
        c.grain = grain+spec['turns']*spec['grain']-1
        left = command_books.remaining(s,c.owner)
        with self.assertRaises(GameError):
            mining.operate(s,self.ind,c,key,'develop_site')
        self.assertEqual(command_books.remaining(s,c.owner),left)
        self.assertNotIn('left',mine)
        c.grain += 1
        mining.operate(s,self.ind,c,key,'develop_site')
        self.assertEqual(fiscal.floors(s,c,100,500),(c.gold,c.grain))
        mining.operate(s,self.ind,c,key,'pause_site')
        self.assertEqual(fiscal.floors(s,c,100,500),(gold,grain))
        c.gold -= 1
        with self.assertRaises(GameError):
            mining.operate(s,self.ind,c,key,'resume_site')
        c.gold += 1
        mining.operate(s,self.ind,c,key,'resume_site')
        self.assertEqual(fiscal.floors(s,c,100,500),(c.gold,c.grain))

    def test_pay_in_kind_exactly_once_no_cash_created(self):
        s,c = self.state,self.city
        c.gold,c.grain = 0,900000
        others = [city for city in s.cities.values() if city.owner=='shu' and city.id!=c.id]
        for other in others:
            other.gold = 0
        due = payroll.monthly_due(s,c)
        self.assertGreater(due['gold'],0)
        s.extension['civil_staff']['last_payroll_month'] = civil_staff.month_index(s)-1
        with grain_units.using(s), patch.object(city_economy,'garrison_grain',wraps=city_economy.garrison_grain) as scan:
            civil_staff.settle_payroll(self.game,s)
            civil_staff.settle_payroll(self.game,s)
            self.assertEqual(scan.call_count,1)
        q = self.row['stipend']
        self.assertEqual(q['gold'],due['gold'])
        self.assertEqual(c.gold,0)
        self.assertEqual(c.grain,900000-due['grain']-q['grain'])
        fiscal.check_stipend(self.row,self.assertTrue)
        q['grain'] += 1
        with self.assertRaises(ValueError):
            taxation.validate(self.game,s)

    def test_unavailable_stock_and_hungry_month_not_used(self):
        s,c = self.state,self.city
        c.gold,c.grain = 0,900000
        with patch.object(strategic_granary,'available',return_value=0):
            fiscal.in_kind(self.game,s)
        self.assertFalse(self.row['stipend'])
        self.row['history'] = [dict(hungry=1)]
        fiscal.in_kind(self.game,s)
        self.assertFalse(self.row['stipend'])
        self.assertEqual(c.grain,900000)

    def prepare_policy(self,remaining):
        s,c = self.state,self.city
        s.phase,s.day,s.player = 'ai',21,'observer'
        self.row['edicts'].clear()
        self.row['last']['level'] = 3
        pool = s.extension['command_books']['factions'][c.owner]
        pool['used'] = pool['total']-remaining
        return pool

    def test_routine_with_no_books_and_no_second_pass(self):
        pool = self.prepare_policy(0)
        s,c = self.state,self.city
        with patch.object(city_economy,'garrison_grain',wraps=city_economy.garrison_grain) as scan:
            service.plan(self.game,s)
            service.plan(self.game,s)
            self.assertEqual(scan.call_count,1)
        self.assertTrue(self.row['policy']['relief'])
        self.assertEqual(pool['orders'],[])
        self.assertFalse(c.action_used)
        request = dict(action='levy',city=c.id,scope='city',policy=dict(self.row['policy'],relief=False))
        with self.assertRaises(GameError):
            taxation.order(self.game,s,c,request,routine=True)
        self.assertTrue(self.row['policy']['relief'])

    def test_ordinary_player_cannot_bypass_book_charge(self):
        s,c = self.state,self.city
        n = command_books.remaining(s,c.owner)
        request = dict(action='levy',city=c.id,scope='city',policy=dict(self.row['policy'],relief=True))
        for claimed in (True,False):
            with self.assertRaises(GameError):
                taxation.order(self.game,s,c,dict(request,routine=claimed))
        with self.assertRaises(GameError):
            taxation.order(self.game,s,c,request,routine=True)
        taxation.order(self.game,s,c,request)
        self.assertEqual(command_books.remaining(s,c.owner),n-1)

    def test_edict_only_uses_surplus_book(self):
        for n in (1,2):
            pool = self.prepare_policy(n)
            self.row['edicts']['salt'] = 'open'
            self.state.extension['taxation']['planned'] = 0
            self.city.gold = self.city.grain = 500000
            service.plan(self.game,self.state)
            self.assertEqual(self.row['edicts']['salt'],'open' if n==1 else 'adopted')
            self.assertEqual(len(pool['orders']),n-1)
            self.assertEqual(command_books.remaining(self.state,'shu'),1)

    def test_small_surrender_and_defence(self):
        s = self.state
        enemy = [self.city]
        own = [c for c in s.cities.values() if c.owner=='wei']
        powerful = {'shu':2000,'wei':50000}
        self.city.gold,self.city.grain = 300,2500
        for n in (36,37):
            s.turn = n
            self.assertFalse(diplomacy._can_surrender(s,45,own,enemy,powerful))
        self.city.gold = 0
        self.assertTrue(diplomacy._can_surrender(s,45,own,enemy,powerful))
        s.turn = 36
        self.assertFalse(diplomacy._can_surrender(s,45,own,enemy,powerful))
        ai = strategic_ai.StrategicAI(self.game,s)
        live = ai.available(self.city)[:3]
        self.assertEqual(len(live),3)
        for ident in live:
            s.officers[ident].troops = 500
        with patch.object(ai,'threat',return_value=0), patch.object(ai,'available',return_value=live):
            ai.small_realms.add('shu')
            self.assertEqual(len(ai.army(self.city)),2)
            ai.small_realms.discard('shu')
            self.assertEqual(len(ai.army(self.city)),3)

    def test_month_rollover_shared_for_observer_and_player(self):
        for human in (True,False):
            # Liaodong stays out of the opening Shu expedition.
            plan = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
            opts = json.loads((ROOT/plan['rules']).read_text()) | plan['options']
            seat = 'gongsun' if human else 'observer'
            self.ss.command('new',dict(opts,faction=seat,taxation=5,fiscal_balance=1),self.ss.revision)
            game = self.ss.game
            with patch.object(fiscal,'in_kind',wraps=fiscal.in_kind) as prepare, \
                    patch.object(service,'plan',wraps=service.plan) as plan:
                for turn in range(3):
                    if human:
                        self.assertEqual(game.state.phase,'city')
                        self.ss.command('end_turn',{},self.ss.revision)
                        self.assertEqual(plan.call_count,turn)
                        self.ss.command('ai',dict(turn=game.state.turn),self.ss.revision)
                        if game.state.phase=='arrivals':
                            self.ss.command('arrivals',{},self.ss.revision)
                    else:
                        self.ss.command('observe_turn',{},self.ss.revision)
                    self.assertEqual(prepare.call_count,int(turn==2))
                    self.assertEqual(plan.call_count,turn+1)
            saved = self.ss.export_save(compact=True)
            self.ss.load_save(saved,self.ss.revision)
            self.assertEqual(saved,self.ss.export_save(compact=True))

    def test_in_kind_rounding_and_exact_remaining_reserve(self):
        s,c = self.state,self.city
        from remake import facilities
        c.gold,c.grain = 0,900000
        due = payroll.monthly_due(s,c)
        self.row['project'] = dict(workers=200,left=3)
        keep = 3*(20+30+due['grain'])
        with patch.object(city_economy,'garrison_grain',return_value={c.id:20}), \
                patch.object(city_economy,'civilian_grain',return_value=30), \
                patch.object(facilities,'market_rate',return_value=7), \
                patch.object(facilities,'_rule',return_value=1000), \
                patch.object(strategic_granary,'available',return_value=keep+286):
            fiscal.in_kind(self.game,s)
        self.assertEqual(self.row['stipend'],dict(gold=2,grain=286,batch=1000,rate=7))
        shortfalls = {}
        payroll.pay_city(s,c,{},shortfalls)
        self.assertEqual(c.grain,900000-due['grain']-286)
        self.assertEqual(sum(row['gold']-row['gold_paid'] for row in shortfalls.values()),due['gold']-2)
