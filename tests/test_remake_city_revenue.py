"""City market receipts on a real campaign. Check amounts AND settlement counts."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (cattle_freight, cattle_market, city_development, city_economy,
                    city_revenue as market, command_books,
                    food, food_trade, industry, merchandise, mining, strategy_districts)
from remake.errors import GameError
from remake.session import CampaignSession


class CityRevenue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plan = json.loads((ROOT/'docs/verification/city-revenue/plan.json').read_text())
        cls.opts = json.loads((ROOT/plan['rules']).read_text()) | plan['options'] | {'faction':'wu'}
        cls.ss = CampaignSession([ROOT/'game/data/campaigns/208-10.json'], record_journal=False)
        cls.ss.command('new', dict(cls.opts, city_revenue=1), 0)
        cls.opening = cls.ss.export_save(compact=True)

    def refresh(self):
        self.g = self.ss.game
        self.s = self.g.state
        self.c = self.s.cities['wujun']
        self.council = self.s.extension['strategy_council']
        self.p = industry.pool(self.s)
        self.r = self.p['towns']['wujun']
        self.rows = self.s.extension['city_revenue']['cities']
        self.log = self.rows['wujun']['current']

    def setUp(self):
        self.ss.load_save(self.opening, self.ss.revision)
        self.refresh()

    def order(self, op, home='wujun', **kw):
        data = dict(action='industry', city=home, op=op, **kw)
        v = self.ss.command('strategy', data, self.ss.revision)
        self.refresh()
        return v['catalog']['city_development']['cities'][home]

    def tick(self):
        industry.tick(self.g, self.s, self.council, None)

    def monthly(self, **kw):
        return city_economy.monthly_income(self.g, 'wujun', self.s, **kw)['gold']

    def test_legacy_and_version_gate(self):
        with self.assertRaises(GameError):
            self.ss.command('new', dict(self.opts, city_revenue=True), self.ss.revision)
        self.assertEqual(self.ss.export_save(compact=True), self.opening)
        v = self.ss.command('new', self.opts, self.ss.revision)
        self.assertNotIn('city_revenue', v['game']['extension'])
        self.assertIn('industry', v['catalog']['city_development']['limits'])
        s = self.ss.game.state
        base = city_economy.monthly_income(self.ss.game, 'wujun', s)['gold']
        s.extension['city_development']['cities']['wujun']['industry'] = 999
        self.assertGreater(city_economy.monthly_income(self.ss.game,'wujun',s)['gold'], base)
        with self.assertRaises(GameError):
            self.order('city_market', good='silk', price=20)

    def test_independent_of_both_coefficients_but_not_households(self):
        row = self.s.extension['city_development']['cities']['wujun']
        self.assertEqual(self.monthly(), 84)
        self.assertNotIn('industry', self.ss.view()['catalog']['city_development']['limits'])
        with self.assertRaises(GameError):
            city_development.quote(self.g,self.s,'wujun',self.c.roster.officer_ids[0],'develop_industry')
        row['industry'], row['baseline']['industry'] = 999, 1
        self.assertEqual(self.monthly(), 84)
        row['population'] //= 2
        self.assertLessEqual(self.monthly(), 42)

    def test_same_turn_new_output_no_tax_on_repeated_reads_or_opening_goods(self):
        with self.g._strategy_routes(), patch.object(market,'produced',wraps=market.produced) as write:
            self.assertEqual(self.monthly(), 84)
            industry.gather(self.s,self.c,self.p,self.r,'silk')
            saved = self.ss.export_save(compact=True)
            for _ in range(2):
                self.assertEqual(self.monthly(), 87)
                self.assertEqual(self.ss.view()['catalog']['city_development']['cities']['wujun']['revenue']['tax'],3)
            self.assertEqual(write.call_count, 1)
            self.assertEqual(self.ss.export_save(compact=True), saved)
            future = self.monthly(date=(208,11))
            market.produced(self.s,'wujun','silk',12)
            self.assertEqual(self.monthly(),105)
            self.assertEqual(self.monthly(date=(208,11)), future)

    def test_sale_once_then_reserve_demand_ownership_and_reload(self):
        books = command_books.remaining(self.s,'wu')
        for good, price in [('silk',21), ('horses',60), ('brocade',market.PRICES['brocade'])]:
            with self.assertRaises(GameError):
                self.order('city_market',good=good,price=price)
            self.assertEqual(self.ss.export_save(compact=True), self.opening)
        v = self.order('city_market',good='silk',price=20)
        self.assertEqual((self.c.gold, self.r['stock']['silk'], self.log['local'], v['income']['gold']),
                         (2920, 2, 20, 84))
        self.assertEqual(command_books.remaining(self.s,'wu'), books-1)
        saved = self.ss.export_save(compact=True)
        self.ss.load_save(saved,self.ss.revision)
        self.refresh()
        self.assertEqual(self.ss.export_save(compact=True), saved)
        self.r['exports']['silk'] = dict(industry.policy(self.r,'silk'), reserve=2)
        self.assertNotIn('silk',market.choices(self.s,self.c))
        self.c.owner = 'shu'
        with patch.object(market,'register',wraps=market.register) as register:
            for _ in range(2):
                city_development.synchronize(self.g,self.s)
            self.assertEqual(register.call_count,1)
        row = self.rows['wujun']
        self.assertEqual((row['used'],row['current']['local']), (1,0))
        self.s.extension['city_development']['cities']['wujun']['population'] = 9000
        self.assertFalse(market.choices(self.s,self.c))
        with self.assertRaises(GameError):
            market.sell(self.s,self.c,'timber')

    def test_delegation_keeps_surplus_and_runs_once(self):
        self.assertFalse(market.surplus(self.s,self.c))
        industry.change(self.r,'silk',3)
        self.council['development'] = {'wu':dict(mode='industry',last=0)}
        with patch.object(strategy_districts.specialists,'assigned',return_value=1):
            for _ in range(2):
                strategy_districts.develop(self.g,self.s,self.council,True)
        self.assertEqual((self.r['stock']['silk'],self.log['batches']), (5,1))
        self.assertEqual(market.surplus(self.s,self.c),20)
        self.assertFalse(market.surplus(self.s,self.c))
        self.assertEqual(self.r['stock']['silk'],4)

    def test_salt_and_workshop_credit_only_completed_batches(self):
        mine = self.p['mining']['haiyan']
        self.assertEqual(mine['city'],'wujun')
        mine.update(level=1, running=True)
        self.r.update(level=1,master=self.c.roster.officer_ids[0])
        industry.change(self.r,'iron',1)
        industry.crafting(self.g,self.s,self.p,self.c,self.r,'craft','tools',set())
        self.s.day = 21
        with patch.object(mining,'extract',wraps=mining.extract) as extract:
            self.tick()
            self.tick()
            self.assertEqual(extract.call_count,1)
        self.assertEqual(mine['extracted'],1)
        self.assertEqual(self.log['salt'],min(3,(industry.PRICE['sea_salt']+9)//10))
        self.assertEqual(self.log['craft'],0)
        mine['running'] = False
        self.s.turn += 1
        self.tick()
        self.tick()
        self.assertEqual((self.r['stock']['tools'],mine['extracted'],self.log['craft']),(1,1,2))

    def test_foreign_food_delivery_not_escrow(self):
        food.add(self.s.extension['food']['cities']['jiangxia'],'fish',50,'brine',10)
        q = food_trade.offers(self.g,self.s,'wuchang','dried_fish',1,'buy')[0]
        self.assertEqual((q['source'], q['days'], q['cash']), ('jiangxia',6,12))
        before = self.s.cities['jiangxia'].gold
        self.order('food_trade','wuchang',bid=q,direction='buy')
        seller = self.rows['jiangxia']['current']
        self.assertEqual(seller['exports'],0)
        with patch.object(market,'delivered',wraps=market.delivered) as delivered:
            for _ in range(2):
                food_trade.advance(self.g,self.s)
            self.assertEqual(delivered.call_count,1)
        self.assertEqual(self.s.cities['jiangxia'].gold,before+12)
        self.assertEqual((seller['exports'],seller['contracts'],seller['transport']),(12,1,(q['fee']+2)//3))
        self.assertEqual(self.rows['wuchang']['current']['transport'],0)

    def test_blocked_expired_food_no_credit(self):
        food.add(self.s.extension['food']['cities']['jiangxia'],'fish',50,'brine',4)
        q = food_trade.offers(self.g,self.s,'wuchang','dried_fish',1,'buy')[0]
        self.order('food_trade','wuchang',bid=q,direction='buy')
        with patch.object(food_trade,'rights',return_value=False):
            for _ in range(4):
                food_trade.advance(self.g,self.s)
                self.s.turn += 1
        self.assertEqual(self.s.extension['food']['history'][-1]['result'],'expired')
        self.assertEqual(self.rows['jiangxia']['current']['contracts'],0)

    def test_foreign_merchandise_paid_freight_and_domestic_exclusion(self):
        self.ss.command('new',dict(self.opts,city_revenue=1,faction='shu'),self.ss.revision)
        self.refresh()
        q = next(q for q in merchandise.inquiry(self.g,self.s,'jiangxia','timber',1,'buy')
                 if q['source']=='wuchang' and not q['payment'])
        self.order('buy','jiangxia',bid=q,aid='',escort=False)
        seller = self.rows['wuchang']['current']
        before = self.s.cities['wuchang'].gold
        self.assertEqual(seller['contracts'],0)
        for _ in range((q['days']+9)//10):
            self.tick()
            self.tick()
            self.s.turn += 1
        self.assertEqual(self.s.cities['wuchang'].gold,before+q['cash'])
        self.assertEqual((seller['contracts'],seller['exports'],seller['transport']),(1,q['cash'],(q['fee']+2)//3))
        market.delivered(self.s,dict(source='wuchang',seller='wu',buyer='wu'),100,10)
        self.assertEqual(seller['contracts'],1)

    def test_cattle_takes_three_turns_credit_once(self):
        self.ss.command('new',dict(self.opts,city_revenue=1,faction='shu'),self.ss.revision)
        self.refresh()
        buyer = self.s.cities['jiangxia']
        bid = next(b for b in cattle_market.offers(self.g,self.s,buyer)
                   if b['source']=='lujiang' and b['amount']==2)
        seller = self.rows['lujiang']['current']
        before = self.s.cities['lujiang'].gold
        cattle_freight.dispatch(self.g,self.s,buyer,bid)
        with patch.object(market,'delivered',wraps=market.delivered) as delivered:
            for n in (0,0,1,1):
                cattle_freight.settle(self.g,self.s)
                cattle_freight.settle(self.g,self.s)
                self.assertEqual(delivered.call_count,n)
                self.assertEqual(self.s.cities['lujiang'].gold,before+30*n)
                self.assertEqual((seller['contracts'],seller['exports'],seller['transport']),(n,30*n,3*n))
                self.s.turn += 1

    def test_mine_no_output_no_tax(self):
        key = self.p['mining']['tie']['city']
        site = self.p['mining']['tie']
        site.update(level=1,running=True)
        c = self.s.cities[key]
        log = self.rows[key]['current']
        c.gold = 0
        mining.extract(self.s,self.p)
        self.assertEqual((site['extracted'],log['mine']),(0,0))
        c.gold = 500
        mining.extract(self.s,self.p)
        self.assertEqual((site['extracted'],log['mine']),(1,(industry.PRICE['iron_ore']+9)//10))
        for _ in range(2):
            city_economy.monthly_income(self.g,key,self.s)
        self.assertEqual(site['extracted'],1)

    def test_close_only_at_month_change_and_reject_bad_ledger(self):
        self.ss.command('new',dict(self.opts,city_revenue=1,faction='observer'),self.ss.revision)
        self.refresh()
        market.produced(self.s,'wujun','silk',12)
        with patch.object(market,'close',wraps=market.close) as close:
            for n in (0,0,1):
                self.ss.command('observe_turn',{},self.ss.revision)
                self.assertEqual(close.call_count,n)
        self.refresh()
        self.assertEqual(sum(self.log.values()),0)
        self.assertGreaterEqual(self.rows['wujun']['previous']['rural'],36)
        self.assertGreater(self.rows['wujun']['previous']['gold'],84)
        with self.assertRaises(ValueError):
            market.close(self.s,{})
        self.log['mine'] = -1
        with self.assertRaises(ValueError):
            market.validate(self.s)


if __name__ == '__main__':
    unittest.main()
