"""Seasonal circulation uses existing finite markets and revenue/transport rules."""
from collections import Counter
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake import (agriculture, cattle_routes, city_economy, civil_staff, command_books,
                    facilities, fiscal, food, grain_flow as flow, grain_market, grain_units,
                    industry, merchandise, public_granary, strategic_granary, taxation, workforce)
from remake.session import CampaignSession


class Circulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
        opts = json.loads((ROOT/base['rules']).read_text()) | base['options']
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/234-02.json'], record_journal=False)
        cls.options = dict(opts, taxation=5, fiscal_balance=3)
        cls.ss.command('new',cls.options,0)
        cls.opening = cls.ss.export_save(compact=True)

    def setUp(self):
        self.ss.load_save(self.opening,self.ss.revision)
        self.game = self.ss.game
        self.state = self.game.state
        self.accounts = self.state.extension['taxation']['cities']
        self.p = industry.pool(self.state)
        self.c = self.state.cities['shujun']
        self.account = self.accounts['shujun']
        self.f = self.account['flow']
        self.market = grain_market.row(self.state,'shujun')
        self.meal = self.state.extension['food']['cities']['shujun']['meal']

    def serve(self,n,residents):
        self.meal.update(need=n,grain=0,meat=0,fish=0,missing=n)
        with patch.object(facilities,'market_rate',return_value=10),grain_units.using(self.state):
            paid = flow.cover(self.game,self.state,self.c,n,residents)
        self.assertEqual((self.meal['missing'],self.meal['grain']),(n-paid,paid))
        return paid

    def test_scarcity_cannot_mint_or_charge_twice(self):
        self.c.gold = 0
        self.state.month = 7
        initial = self.market['stock']
        self.assertEqual(self.serve(900,100),100)
        self.assertEqual(self.market['stock'],initial-100)
        self.assertEqual((self.f['private'], self.f['borrowed']),(100,0))
        self.state.month = 12
        self.assertEqual(self.serve(initial,0),initial-100)
        self.assertEqual(self.market['stock'],0)
        self.assertEqual(self.serve(300,200),0)
        self.assertEqual(self.f['due'],(initial-100+99)//100)
        grain_market.validate(self.state)

    def test_cash_floor_and_winter_credit_cap(self):
        floor = fiscal.floors(self.state,self.c)[0]
        self.c.gold = floor+2
        self.state.month=5
        self.assertEqual(self.serve(400,0),200)
        self.assertEqual((self.c.gold,self.f['cost'],self.f['due']),(floor,2,0))
        self.state.month=2
        self.f['due']=(self.market['monthly_supply']+99)//100-1
        self.assertEqual(self.serve(400,0),100)
        self.assertEqual(self.serve(400,0),0)
        self.assertEqual(self.f['borrowed'],1)
        self.assertEqual(self.c.gold,floor)

    def test_repayment_once_and_change_of_owner(self):
        self.f.update(due=35,month=self.f['month']-1)
        floor=fiscal.floors(self.state,self.c)[0]
        self.c.gold=floor+12
        with patch.object(flow,'retail',side_effect=lambda *a:a[-1]) as sales:
            flow.balance(self.game,self.state)
            flow.balance(self.game,self.state)
            self.assertEqual(sales.call_count,1)
        self.assertEqual((self.f['due'],self.f['repaid'],self.c.gold),(23,12,floor))
        self.c.owner='wei'
        ledger=taxation.register(self.state,self.c)['flow']
        self.assertEqual(ledger['due'],23)
        self.assertEqual(ledger['repaid'],0)

    def test_real_processing_and_market_conservation(self):
        self.account['last']={'mouths':1200}
        grain_market.transfer(self.state,self.c.id,'sell',500)
        old = self.c.grain,self.c.gold,self.market['stock']
        with patch.object(facilities,'market_rate',return_value=7),grain_units.using(self.state):
            self.assertEqual(flow.retail(self.game,self.state,self.c,self.account,True,1000),800)
            self.assertEqual((self.f['processed'],self.f['sold'],self.f['earned'],self.f['fraction']),(200,200,1,400))
            self.assertEqual((self.c.grain,self.c.gold,self.market['stock']),(old[0]-200,old[1]+1,old[2]))
            flow.retail(self.game,self.state,self.c,self.account,False,80)
            self.assertEqual((self.f['processed'],self.f['sold'],self.market['stock']),(120,80,old[2]-40))
        grain_market.validate(self.state)

    def test_food_reservation_and_delegation(self):
        s=self.state
        self.account['last']={'mouths':900}
        self.meal.update(need=400)
        s.player='shu'
        self.p['towns']['shujun']['auto']=False
        grain_market.transfer(s,'shujun','sell',500)
        gross=self.c.grain=90000
        wages=flow.payroll.monthly_due(s,self.c)['grain']
        free=500+12*(1200+wages)
        for delegated,extra,debt,expected in [(False,1000,0,0),(True,1000,100,0),(True,0,0,0),(True,50,0,50)]:
            self.f.update(due=debt,month=self.f['month']-1)
            self.c.gold=0
            self.p['towns']['shujun']['auto']=delegated
            with patch.object(strategic_granary,'available',return_value=free+extra):
                flow.balance(self.game,s)
            self.assertEqual(self.f['sold'],expected)
            self.assertEqual(self.c.grain,gross-expected)
        self.assertEqual(self.market['stock']-self.market['monthly_supply'],190)

    def test_merchant_order_real_route_live_embargo_and_delivery(self):
        s=self.state
        a,b=self.c,s.cities['guanghan']
        self.assertEqual(a.owner,b.owner)
        a.grain,b.grain,b.gold=50000,0,3000
        counts=Counter(c.owner for c in s.cities.values())
        def send():
            flow.dispatch(self.game,s,self.p,counts,{a.id:3},{b.id:(2000,500,2500)})
        books=command_books.remaining(s,a.owner)
        before=workforce.index(s,self.p).field.get(a.id,{}).get('carriers',0)
        with patch.object(self.game,'_known_routes',wraps=self.game._known_routes) as routes, \
             patch.object(workforce,'index',wraps=workforce.index) as scans:
            send()
            self.assertEqual((routes.call_count,scans.call_count),(1,1))
        self.assertEqual(self.f['sent'],300)
        self.assertEqual((a.grain,b.grain),(49700,0))
        self.assertEqual(workforce.index(s,self.p).field[a.id]['carriers']-before,25)
        order=self.p['orders'][-1]
        self.assertTrue(order['escort'])
        self.assertEqual(order['cash'],0)
        self.assertEqual(3000-b.gold,5+order['cargo'][0]['fee'])
        self.assertEqual(command_books.remaining(s,a.owner),books)
        send()
        self.assertEqual(a.grain,49700)
        with patch.object(self.game,'_known_routes',return_value=[]):
            merchandise.advance(self.game,s,self.p)
        self.assertEqual((order['wait'],b.grain),(1,0))
        for _ in range(8):
            s.turn+=1
            merchandise.advance(self.game,s,self.p)
        self.assertEqual(b.grain,300)
        self.assertEqual(self.p['orders'],[])

    def test_integrity_and_legacy(self):
        self.f['sold']=1
        with self.assertRaises(ValueError):
            taxation.validate(self.game,self.state)
        self.ss.command('new',dict(self.options,fiscal_balance=2),self.ss.revision)
        self.assertFalse(flow.enabled(self.ss.game.state))
        self.assertNotIn('flow',self.ss.game.state.extension['taxation']['cities']['shujun'])

    def test_player_and_observer_exactly_once(self):
        for seat in ('observer','gongsun'):
            self.ss.command('new',dict(self.options,faction=seat),self.ss.revision)
            game=self.ss.game
            with patch.object(flow,'balance',wraps=flow.balance) as bills, \
                    patch.object(food,'begin_meals',wraps=food.begin_meals) as meals:
                for i in range(3):
                    if seat=='observer':
                        self.ss.command('observe_turn',{},self.ss.revision)
                    else:
                        self.ss.command('end_turn',{},self.ss.revision)
                        self.ss.command('ai',dict(turn=game.state.turn),self.ss.revision)
                        if game.state.phase=='arrivals':
                            self.ss.command('arrivals',{},self.ss.revision)
                    self.assertEqual((bills.call_count,meals.call_count),(int(i==2),i+1))
                saved=self.ss.export_save(compact=True)
                game.view()
                self.ss.load_save(saved,self.ss.revision)
                self.assertEqual(saved,self.ss.export_save(compact=True))
                self.assertEqual((bills.call_count,meals.call_count),(1,3))

    def foreign(self):
        s=self.state
        a,b=s.cities['qiuci'],s.cities['yanqi']
        a.grain,b.grain,b.gold=50000,0,3000
        counts=Counter(c.owner for c in s.cities.values())
        self.assertNotEqual(a.owner,b.owner)
        self.assertEqual(counts[a.owner],1)
        def send():
            flow.dispatch(self.game,s,self.p,counts,{a.id:3},{b.id:(2000,500,2500)})
        return a,b,send

    def test_foreign_export_limits_and_settlement(self):
        a,b,send=self.foreign()
        town=self.p['towns'][a.id]
        policy=town['exports']['grain']=dict(reserve=0,limit=0,profit=0,partner='')
        before=a.gold
        send()
        self.assertEqual(self.p['orders'],[])
        policy.update(limit=2,partner='shu')
        send()
        self.assertEqual(self.p['orders'],[])
        policy['partner']=b.owner
        send()
        self.assertEqual((town['used']['grain'],a.grain,b.grain),(2,49800,0))
        self.assertEqual(merchandise.quota(self.p,a,b.owner,'grain'),0)
        order=self.p['orders'][0]
        self.assertEqual(a.gold,before)
        self.assertEqual(3000-b.gold,order['cash']+order['cargo'][0]['fee']+5)
        self.assertGreater(order['cash'],0)
        for _ in range(7):
            self.state.turn+=1
            merchandise.advance(self.game,self.state,self.p)
        self.assertEqual((b.grain,a.gold),(200,before+order['cash']))
        self.assertEqual(self.p['orders'],[])

    def test_return_prevents_phantom_trade_revenue(self):
        a,b,send=self.foreign()
        before=a.gold
        send()
        order=self.p['orders'][0]
        self.assertEqual(a.grain,49700)
        with agriculture.reading_duty(self.game,self.state):
            self.assertTrue(merchandise.turn_back(self.game,self.state,order))
        merchandise.advance(self.game,self.state,self.p)
        self.assertEqual((a.grain,a.gold,b.grain,b.gold),(50000,before,0,2995))
        self.assertEqual(self.p['orders'],[])

    def test_multiple_receivers_one_owner_one_order_one_route_scan(self):
        s=self.state
        counts=Counter(c.owner for c in s.cities.values())
        a,b,c=self.c,s.cities['guanghan'],s.cities['zitong']
        self.assertEqual(a.owner,b.owner)
        self.assertEqual(a.owner,c.owner)
        a.grain=50000
        for t in (b,c):
            t.gold,t.grain=3000,0
        with patch.object(self.game,'_known_routes',wraps=self.game._known_routes) as routes, \
                patch.object(workforce,'index',wraps=workforce.index) as scans:
            flow.dispatch(self.game,s,self.p,counts,{a.id:3},{c.id:(400,500,2500),b.id:(1000,500,2500)})
            self.assertEqual((routes.call_count,scans.call_count),(1,1))
        self.assertEqual([r['target'] for r in self.p['orders']],[b.id])
