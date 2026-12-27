"""Protected rations, actual payments, early carriage and old-game invariants."""
from collections import Counter
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (city_revenue, civil_staff, command_books, fiscal, grain_flow,
                    grain_market, grain_security, grain_units, industry, merchandise,
                    mining, payroll, public_granary, strategic_granary, tax_service, taxation)
from remake.errors import GameError
from remake.session import CampaignSession


class GrainSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
        rules = json.loads((ROOT/plan['rules']).read_text()) | plan['options']
        cls.opts = dict(rules, taxation=5, fiscal_balance=4, faction='shu')
        cls.session = CampaignSession([ROOT/'game/data/campaigns/234-02.json'], record_journal=False)
        cls.session.command('new', cls.opts, 0)
        cls.opening = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.opening, self.session.revision)
        self.game = self.session.game
        self.s = self.game.state
        self.a, self.b = self.s.cities['shujun'], self.s.cities['guanghan']
        self.rows = self.s.extension['taxation']['cities']
        self.pool = industry.pool(self.s)
        self.receipt = self.rows[self.a.id]['flow']
        self.town = self.pool['towns'][self.a.id]
        self.due = payroll.monthly_due(self.s, self.a)
        self.edge = {'from':self.a.id, 'to':self.b.id}

    def begin(self):
        self.a.gold, self.a.grain = 5000, 50000
        key,site = next((k,v) for k,v in self.pool['mining'].items() if v['city']==self.a.id)
        site.update(level=0, running=False)
        spec = mining.project(key, 0)
        mining.operate(self.s,self.pool,self.a,key,'develop_site')
        return key, site, spec

    def test_earmark_pause_resume_and_capture_conserve(self):
        key, site, spec = self.begin()
        total = spec['turns'] * spec['grain']
        self.assertEqual((site['rations'], self.a.grain), (total, 50000-total))
        self.assertEqual(fiscal.works_view(self.s,self.a)['rations'], total)
        self.assertEqual(fiscal.commitments(self.s,self.a)[1], 0)
        mining.operate(self.s,self.pool,self.a,key,'pause_site')
        self.assertEqual(self.a.grain, 50000)
        self.assertNotIn('rations', site)
        with patch.object(strategic_granary,'available',return_value=total+499):
            with self.assertRaises(GameError):
                mining.operate(self.s,self.pool,self.a,key,'resume_site')
        mining.operate(self.s,self.pool,self.a,key,'resume_site')
        self.assertEqual(site['rations'],total)
        self.a.owner='wei'
        mining.reconcile(self.s,self.pool)
        mining.reconcile(self.s,self.pool)
        self.assertEqual(self.a.grain,50000)
        self.assertNotIn('rations',site)
        self.assertNotIn('deposit',site)

    def test_transfer_refund_precedes_single_granary_reconciliation(self):
        self.a = self.b
        key, site, _ = self.begin()
        target = self.a.id
        limit = public_granary.capacity(self.game, self.s, self.a)
        self.a.grain = limit
        unused = site['rations']
        # After a conquest the council still has the previous owner until sync.
        self.pool['towns'][target]['owner'] = 'wei'
        with patch.object(public_granary, 'reconcile', wraps=public_granary.reconcile) as reconcile:
            self.session.command('end_turn', {}, self.session.revision)
            self.assertEqual(reconcile.call_count, 1)
        state = self.game.state
        city = state.cities[target]
        self.assertEqual(city.grain, limit + unused)
        self.assertEqual(state.extension[public_granary.POOL]['carry'][target], city.grain)
        self.assertEqual(public_granary.room(self.game, state, city), 0)
        self.assertNotIn('rations', industry.pool(state)['mining'][key])
        saved = self.session.export_save(compact=True)
        self.session.load_save(saved, self.session.revision)
        self.assertEqual(saved, self.session.export_save(compact=True))

    def test_full_headquarters_accepts_only_the_unused_rations(self):
        key, site, _ = self.begin()
        limit = public_granary.capacity(self.game, self.s, self.a)
        self.a.grain = limit
        unused = site['rations']
        mining.operate(self.s, self.pool, self.a, key, 'pause_site')
        public_granary.reconcile(self.game, self.s)
        public_granary.validate(self.game, self.s)
        self.assertEqual(self.a.grain, limit + unused)
        self.assertEqual(public_granary.room(self.game, self.s, self.a), 0)
        self.a.grain += 1
        public_granary.reconcile(self.game, self.s)
        with self.assertRaises(ValueError):
            public_granary.validate(self.game, self.s)

    def test_only_staffed_shifts_draw_even_when_treasury_is_empty(self):
        key,site,spec=self.begin()
        self.a.grain=self.a.gold=0
        row = self.rows[self.a.id]
        def shift(staffed):
            allocation=dict(population=50000,jobs={},sites={key:staffed})
            tax_service.shift(self.s,self.a,row,allocation)
            with self.assertRaises(ValueError):
                tax_service.shift(self.s,self.a,row,allocation)
            mining.progress(self.s,self.pool,{self.a.id:allocation})
            self.s.turn+=1
        total=site['rations']
        shift(False)
        self.assertEqual(site['rations'],total)
        for i in range(spec['turns']):
            shift(True)
            self.assertEqual(site.get('rations',0),total-(i+1)*spec['grain'])
            self.assertEqual((row['shift']['short'],self.a.grain),(0,0))
        self.assertEqual(site['level'],1)
        self.assertFalse(set(site)&{'deposit','left','rations'})

    def test_saved_rations_and_foreign_amounts(self):
        key,site,spec=self.begin()
        saved=self.session.export_save(compact=True)
        self.session.load_save(saved,self.session.revision)
        self.assertEqual(saved,self.session.export_save(compact=True))
        def check(value):
            if not value:
                raise ValueError
        site['rations']+=1
        with self.assertRaises(ValueError):
            mining.validate(self.s,self.pool,check)
        self.receipt['payAid']=10
        self.assertFalse(grain_flow.valid(self.s,self.receipt))

    def test_salary_then_credit_then_balance_once(self):
        for c in self.s.cities.values():
            if c.owner=='shu':
                c.gold=0
        self.b.gold=20000
        self.a.grain=0
        self.receipt.update(due=19,month=self.receipt['month']-1)
        market=grain_market.row(self.s,self.a.id)
        before=market['stock']
        self.s.extension['civil_staff']['last_payroll_month']-=1
        with patch.object(self.game,'_known_routes',return_value=[self.edge]) as roads, \
             patch.object(grain_security,'clearing',wraps=grain_security.clearing) as jobs, \
             grain_units.using(self.s):
            civil_staff.settle_payroll(self.game,self.s)
            paid=self.b.gold
            civil_staff.settle_payroll(self.game,self.s)
        donor=self.rows[self.b.id]
        self.assertEqual((roads.call_count,jobs.call_count),(1,1))
        self.assertEqual(self.b.gold,paid)
        self.assertEqual((self.receipt['debtAid'],self.receipt['repaid'],self.receipt['due']),(19,19,0))
        self.assertEqual(donor['flow']['debtSent'],19)
        self.assertEqual(self.receipt['payGrain'],self.due['grain'])
        self.assertEqual(before-market['stock'],self.due['grain'])
        self.assertEqual(self.a.grain,0)
        self.assertEqual(donor['flow']['paySent'],self.receipt['payCost'])
        self.assertEqual(self.receipt['payAid'],self.receipt['payCost'])
        self.assertEqual(self.rows[self.a.id]['settlement']['covered'], self.due['gold'])
        other=payroll.monthly_due(self.s,self.b)
        self.assertEqual(20000-paid,19+self.receipt['payCost']+self.due['gold']+other['gold'])

    def test_blocked_market_route_and_local_cash(self):
        self.receipt.update(due=30,month=self.receipt['month']-1)
        self.a.gold=fiscal.floors(self.s,self.a)[0]+self.due['gold']+5
        self.a.grain=self.due['grain']
        self.b.gold=20000
        self.s.extension['civil_staff']['last_payroll_month']-=1
        with patch.object(self.game,'_known_routes',return_value=[dict(self.edge,one_way=True)]):
            civil_staff.settle_payroll(self.game,self.s)
        self.assertEqual((self.receipt['repaid'],self.receipt['due'],self.receipt['debtAid']),(5,25,0))
        self.assertEqual(self.a.gold,fiscal.floors(self.s,self.a)[0])

    def test_automatic_sales_consume_real_stock_and_demand(self):
        r=self.s.extension['city_revenue']['cities'][self.a.id]
        self.town['stock']={'silk':6}
        self.town['exports']['silk']=dict(limit=0,reserve=2,profit=0,partner='')
        r['used']=city_revenue.capacity(self.s,self.a.id)-2
        gold=self.a.gold
        books=command_books.remaining(self.s,'shu')
        self.town['auto']=False
        self.assertEqual(city_revenue.fund_shortfall(self.s,self.a,100),0)
        self.town['auto']=True
        self.assertEqual(city_revenue.fund_shortfall(self.s,self.a,100),2*city_revenue.PRICES['silk'])
        self.assertEqual(city_revenue.fund_shortfall(self.s,self.a,100),0)
        self.assertEqual(self.town['stock']['silk'],4)
        self.assertEqual(self.a.gold-gold,2*city_revenue.PRICES['silk'])
        self.assertEqual(command_books.remaining(self.s,'shu'),books)
        r['used']=0
        city_revenue.fund_shortfall(self.s,self.a,10000)
        self.assertEqual(self.town['stock']['silk'],2)

    def test_forecast_and_funded_domestic_freight(self):
        self.assertEqual(grain_security.target(7,500,1800),200)
        self.assertEqual(grain_security.target(12,500,1800),-300)
        self.a.grain,self.b.grain,self.b.gold=50000,0,0
        self.a.gold=fiscal.floors(self.s,self.a,100)[0]
        counts=Counter(c.owner for c in self.s.cities.values())
        def dispatch():
            grain_flow.dispatch(self.game,self.s,self.pool,counts,{self.a.id:3},{self.b.id:(2000,500,0)})
        dispatch()
        self.assertEqual(self.pool['orders'],[])
        self.a.gold=20000
        dispatch()
        dispatch()
        self.assertEqual(len(self.pool['orders']),1)
        cost=self.pool['orders'][0]['cargo'][0]['fee']+5
        self.assertEqual((self.a.gold,self.b.gold,self.b.grain),(20000-cost,0,0))
        self.assertEqual((self.receipt['freightSent'],self.rows[self.b.id]['flow']['freightAid']),(cost,cost))
        for _ in range(10):
            self.s.turn+=1
            merchandise.advance(self.game,self.s,self.pool)
        self.assertEqual((self.a.grain,self.b.grain),(49700,300))

    def test_monthly_preparation_uses_live_orders_and_season(self):
        self.a.gold,self.a.grain=20000,90000
        self.b.grain,self.b.gold=0,0
        for key in (self.a.id,self.b.id):
            self.pool['towns'][key]['auto']=True
            self.s.extension['food']['cities'][key]['meal'].update(need=300)
        for month in (6,7):
            self.s.month=month
            for k,account in self.rows.items():
                account['flow']['month']=self.s.year*12+month-int(k in (self.a.id,self.b.id))
            grain_flow.balance(self.game,self.s)
            grain_flow.balance(self.game,self.s)
            self.assertEqual(len(self.pool['orders']),int(month==7))

    def test_player_and_observer_same_single_guard(self):
        for seat in ('observer','gongsun'):
            self.session.command('new',dict(self.opts,faction=seat),self.session.revision)
            game=self.session.game
            with patch.object(grain_security,'clearing',wraps=grain_security.clearing) as bills:
                for _ in range(3):
                    if seat=='observer':
                        self.session.command('observe_turn',{},self.session.revision)
                    else:
                        self.session.command('end_turn',{},self.session.revision)
                        self.session.command('ai',dict(turn=game.state.turn),self.session.revision)
                        if game.state.phase=='arrivals':
                            self.session.command('arrivals',{},self.session.revision)
                saved=self.session.export_save(compact=True)
                game.view()
                self.session.load_save(saved,self.session.revision)
                self.assertEqual(saved,self.session.export_save(compact=True))
                self.assertEqual(bills.call_count,1)

    def test_change_of_owner_records_grant_without_reopening_trade(self):
        self.a.gold,self.b.gold=0,20000
        self.receipt.update(due=15)
        self.a.owner='wei'
        taxation.register(self.s,self.a)
        self.a.owner='shu'
        row=taxation.register(self.s,self.a)['flow']
        self.assertEqual(row['due'],15)
        self.s.extension['civil_staff']['last_payroll_month']-=1
        with patch.object(self.game,'_known_routes',return_value=[self.edge]), \
             grain_units.using(self.s):
            civil_staff.settle_payroll(self.game,self.s)
            grain_flow.balance(self.game,self.s)
        self.assertTrue(grain_flow.valid(self.s,row))
        self.assertEqual((row['repaid'],row['debtAid'],row['due'],row['sold']),(15,15,0,0))
        self.assertEqual(self.rows[self.b.id]['flow']['debtSent'],15)
