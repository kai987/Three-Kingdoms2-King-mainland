"""Offices, quoted paths and ten-day freight contracts on the full 208 map."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake import (agriculture as ag, battle_command, cattle_freight as cf,
                    cattle_market as cm, cattle_routes as cr, command_books,
                    domestic as d, dynamic_diplomacy, market_borders, specialists as jobs)
from remake.errors import GameError
from remake.session import CampaignSession


class ProductionTrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = json.loads((ROOT/'docs/verification/map-567/rules.json').read_text())
        cls.session = CampaignSession([ROOT/'game/data/campaigns/208-10.json'],record_journal=False)
        cls.session.command('new',dict(cls.rules,seed=2026,faction='shu',agriculture=5,full_world=True),0)
        cls.original = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.original,self.session.revision)
        self.g = self.session.game

    def order(self,action,city='jiangxia',**params):
        self.g.command('strategy',dict(action=action,city=city,**params),self.g.revision)
        return self.g.state

    def test_valley_market_frontiers(self):
        for date in market_borders.EDITIONS:
            self.assertTrue(market_borders.adjacent(date,'donglai','beihai'))
            self.assertEqual(market_borders.adjacent(date,'jiujiang','guangling'),date<22107)
            self.assertFalse(market_borders.adjacent(date,'mokji','gaya'))
        state = self.enable()
        graph = cr.network(self.g, state, state.cities['beihai'].owner)
        self.assertTrue(cr.shared(self.g, graph.edges['beihai','beihai:donglai:land']))

    def enable(self):
        return self.order('enable_freight')

    def bid(self,state,source='lujiang',amount=2):
        return next(b for b in cm.offers(self.g,state,state.cities['jiangxia'])
                    if b['source']==source and b['amount']==amount)

    @staticmethod
    def payload(bid):
        return dict(path=[e['route'] for e in bid['legs']],
                    **{k:bid[k] for k in ('amount','fee','days','unit','source','seller')})

    def buy(self):
        return self.order('buy_oxen',**self.payload(self.bid(self.enable())))

    def test_locked_recommendation_and_absence(self):
        g,s = self.g,self.g.state
        view = jobs.view(g,s)
        post = d.appointments(s,'shu')
        eligible = jobs.available(g,s,'shu')
        busy = {post['civil'],post['military']}
        for j,rows in view['scores'].items():
            self.assertEqual(rows,sorted(rows,key=lambda x:(-x[1],d._ref_key(x[0]))))
            for k,score in rows:
                o = s.officers[k]
                p = o.profile
                expected = dict(farm=75*p.politics+25*p.intellect,
                    trade=60*p.intellect+25*p.politics+15*p.virtue,
                    people=60*p.virtue+25*p.intellect+15*p.politics,
                    recruit=70*p.martial_strength+30*p.virtue,
                    train=60*battle_command.rating(o)+40*p.martial_strength)
                self.assertEqual(expected[j],score)
        priority = list(reversed(jobs.WEIGHTS))
        best = [k for k,_ in view['scores']['train'] if k not in busy]
        fixed = dict.fromkeys(priority,'auto')
        fixed['farm'] = best[0]
        before = command_books.remaining(s,'shu')
        s = self.order('specialists',jobs=fixed,priority=priority)
        self.assertEqual(command_books.remaining(s,'shu'),before)
        post = d.appointments(s,'shu')
        ids = post['specialists']
        self.assertEqual((ids['farm'],ids['train']),(best[0],best[1]))
        self.assertEqual(len(set(ids.values())-busy),5)
        self.assertEqual(jobs.assigned(post,'train',eligible-{ids['train']}),post['military'])
        self.assertIsNone(jobs.assigned(post,'train',eligible-busy-{ids['train']}))
        with self.assertRaises(GameError):
            self.order('specialists',jobs=dict(fixed,trade=best[0]),priority=priority)
        self.assertEqual(jobs.view(g,g.state)['appointments'],ids)
        s = self.order('specialists',jobs=dict.fromkeys(priority),priority=priority)
        self.assertNotIn('specialists',d.appointments(s,'shu'))
        self.assertEqual(jobs.view(g,s),view)

    def test_single_work_and_separate_ledgers(self):
        g = self.g
        s = self.order('specialists',jobs=dict.fromkeys(jobs.WEIGHTS,'auto'),priority=list(jobs.WEIGHTS))
        post = d.appointments(s,'shu')
        farm,trade = (s.officers[post['specialists'][k]] for k in ('farm','trade'))
        city = s.cities['jiangxia']
        base = dict(gold=10000,grain=10000)
        seats = d.public_granary.headquarters(g,s)
        work = d.civil_turn(g,s,city,farm,base,seats)
        self.assertEqual(work,d._civil_work(g,s,city,farm,farm,base,seats))
        work['industry'] = d.civil_turn(g,s,city,trade,base,seats)['industry']
        self.assertEqual(work,d._civil_work(g,s,city,farm,trade,base,seats))
        with patch.object(d,'_civil_work',wraps=d._civil_work) as worker:
            for _ in range(2):
                d.finish_faction_turn(g,s,'shu',automatic=False)
            self.assertEqual(worker.call_count,sum(c.owner=='shu' for c in s.cities.values()))
        row = d._pool(s)['cities'][city.id]
        self.assertEqual((row['income_points'],row['trade_income']['income_points']),
                         (2*farm.profile.intellect,2*trade.profile.intellect))
        bonus = d._income_bonus(base,2*d._civil_income_units(trade.profile.intellect))
        before = city.gold
        s.month += 1
        for _ in range(2):
            d.month_rollover(g,s,regular_incomes={k:base for k in s.cities})
        self.assertEqual(city.gold-before,bonus['gold'])
        self.assertNotIn('trade_income',row)

    def test_legacy_spot_and_switch_are_separate(self):
        s = self.g.state
        b = next(r for r in cm.offers(self.g,s,s.cities['jiangxia']) if r['source']=='lujiang')
        self.assertNotIn('fee',b)
        s = self.order('buy_oxen',amount=2,**{k:b[k] for k in ('unit','source','seller')})
        self.assertIsNone(cf.book(s))
        s = self.enable()
        self.assertEqual(cf.pending(s,'jiangxia'),0)
        self.assertEqual(ag.oxen(self.g,s,s.cities['jiangxia'])['purchased'],2)
        with self.assertRaises(GameError):
            self.enable()

    def test_cache_is_batch_and_buyer_local(self):
        g,s = self.g,self.enable()
        with patch.object(g,'_known_routes',wraps=g._known_routes) as known, \
                patch.object(cr,'heappop',wraps=cr.heappop) as pop:
            with ag.reading_duty(g,s):
                q = self.bid(s)
                n = pop.call_count
                self.assertEqual(q,self.bid(s))
                self.assertTrue(n and n==pop.call_count)
                cr.search(g,s,'jiangxia',cr.network(g,s,'wu'))
                self.assertGreater(pop.call_count,n)
                self.assertEqual(known.call_count,1)
            self.assertEqual(self.bid(s),q)
            self.assertEqual(known.call_count,2)
        self.assertEqual((q['total'],q['days'],q['fee'],q['turns']),(37,23,7,3))
        graph = cr.network(g,s,'shu')
        self.assertEqual(graph.refusals['jiangxia:changsha:river'],'passage')
        self.assertFalse(cr.shared(g,graph.edges['lujiang','jiangxia:lujiang:land']))

    def test_booking_is_atomic_arrival_not_before_day_23(self):
        g,s = self.g,self.enable()
        data = self.payload(self.bid(s))
        before = g.to_dict()
        for wrong in (dict(fee=0),dict(days=1),dict(path=[]),dict(amount=True)):
            with self.assertRaises(GameError):
                self.order('buy_oxen',**(data|wrong))
            self.assertEqual(g.to_dict(),before)
        buyer,seller = s.cities['jiangxia'].gold,s.cities['lujiang'].gold
        s = self.order('buy_oxen',**data)
        self.assertEqual(cm.demand(g,s,s.cities['jiangxia']),0)
        with self.assertRaises(GameError):
            self.order('buy_oxen',**data)
        self.assertEqual(cm.remaining(s,'lujiang'),2)
        self.assertEqual(s.cities['jiangxia'].gold,buyer-37)
        saved = g.export_save()
        g.load_save(saved,g.revision)
        s = g.state
        with patch.object(dynamic_diplomacy,'record_trade',wraps=dynamic_diplomacy.record_trade) as trade, \
                patch.object(cf,'_advance',wraps=cf._advance) as step:
            for i in range(1,5):
                cf.settle(g,s)
                cf.settle(g,s)
                s.turn+=1
                cf.validate(g,s,cf.book(s))
                self.assertEqual(step.call_count,min(i,3))
                self.assertEqual(trade.call_count,int(i>=3))
                self.assertEqual(s.cities['lujiang'].gold,seller+30*int(i>=3))
                self.assertEqual(ag.oxen(g,s,s.cities['jiangxia'])['total'],8+2*int(i>=3))
        self.assertEqual((cf.book(s)['carrier'],len(cf.book(s)['history'])),(7,1))

    def test_automatic_budget_and_private_herds(self):
        g,s = self.g,self.enable()
        home = s.cities['jiangxia']
        cash = home.gold
        s.player = 'wu'
        # With Lujiang reserved for the player, all alternative bids exceed 37.
        self.assertFalse(cm.procure(g,s,home,37))
        self.assertEqual(cf.pending(s,home.id),0)
        s.player = 'gongsun'
        self.assertFalse(cm.procure(g,s,home,36))
        self.assertEqual(home.gold,cash)
        self.assertFalse(cm.procure(g,s,home,37))
        self.assertEqual((cf.pending(s,home.id),home.gold),(2,cash-37))
        self.assertEqual(ag.oxen(g,s,home)['purchased'],0)
        cm.procure(g,s,home,9999)
        self.assertEqual(len(cf.book(s)['contracts']),1)

    def test_blocked_route_explanation_and_closed_sea(self):
        g,s = self.g,self.enable()
        denied = cr.excluded(g,s,s.cities['jiangxia'])
        self.assertTrue(any(x['reason']=='passage' and x['mode']=='river' and '南郡' in x['via']
                            for x in denied))
        city = s.cities['liaodong']
        def sailing():
            return any(b['source']=='liaoxi' and b['legs'][0]['mode']=='sea' for b in cm.offers(g,s,city))
        self.assertTrue(sailing())
        with patch.object(cr.regional_hazards,'current',return_value={'liaoxi':{'typhoon':True}}):
            self.assertFalse(sailing())
        self.assertTrue(sailing())

    def test_full_seller_treasury_never_destroys_escrow(self):
        g,s = self.g,self.buy()
        seller = s.cities['lujiang']
        seller.gold = d.LIMIT-1
        for i in range(3):
            cf.settle(g,s)
            s.turn+=1
        self.assertEqual((seller.gold,cf.book(s)['held']),(d.LIMIT,{'wu':29}))
        before = sum(c.gold for c in s.cities.values() if c.owner=='wu')
        cf.settle(g,s)
        self.assertEqual(sum(c.gold for c in s.cities.values() if c.owner=='wu'),before+29)
        self.assertFalse(cf.book(s)['held'])

    def test_cheap_and_fast_do_not_round_each_leg(self):
        from fractions import Fraction as F
        s = self.enable()
        slow = (cr.Leg('a','lujiang','jiangxia','land',F(12),F(1),0),)
        fast = (cr.Leg('b','lujiang','changsha','river',F(31,10),F(2,5),2),
                cr.Leg('c','changsha','jiangxia','land',F(69,10),F(3,5),0))
        cheap,quick = cr.best(s,[fast,slow],2)
        self.assertEqual((cheap[:2],quick[:2]),((3,14),(5,12)))
        self.assertEqual([x['until'] for x in cr.schedule(fast,False)],[6,12])

    def test_market_first_leg_to_a_different_receiving_town(self):
        g,s = self.g,self.enable()
        city = s.cities['liaodong']
        s.player = city.owner
        frontier = s.cities['xuantu']
        market = next(r for r in cr.markets(g,s,frontier) if r['source']=='buyeo')
        cf.open_market(g,s,frontier,dict(action='open_market',city=frontier.id,
                       **{k:market[k] for k in ('source','seller','route')}))
        bid = next(q for q in cm.offers(g,s,city) if q['source']=='buyeo' and q['amount']==2)
        self.assertEqual((bid['days'],bid['total']),(37,42))
        cf.dispatch(g,s,city,bid)
        for _ in range(3):
            cf.settle(g,s)
            s.turn+=1
        pool = cf.book(s)
        row = pool['contracts'][0]
        self.assertEqual((row['node'],row['elapsed'],row['step']),('xuantu',30,1))
        self.assertEqual(cf.pending(s,city.id),2)
        cf.validate(g,s,pool)
        cf.settle(g,s)
        self.assertEqual(ag.oxen(g,s,city)['purchased'],2)
        self.assertFalse(pool['contracts'])

    def test_new_year_and_ten_day_boundary(self):
        g,s = self.g,self.buy()
        s.year+=1
        ag.promote(g,s)
        self.assertEqual(cm.remaining(s,'lujiang'),cm.YEARLY)
        self.assertEqual(cf.pending(s,'jiangxia'),2)
        for day in (10,11):
            probe = deepcopy(s)
            r = cf.book(probe)['contracts'][0]
            r['legs'][0]['until'] = r['days'] = day
            cf.settle(g,probe)
            self.assertEqual(cf.pending(probe,'jiangxia'),2 if day==11 else 0)
            probe.turn+=1
            cf.settle(g,probe)
            self.assertEqual(len(cf.book(probe)['history']),1)

    def test_capture_wait_cancel_and_partial_carriage(self):
        g,s = self.g,self.buy()
        pool = cf.book(s)
        row = pool['contracts'][0]
        damaged = deepcopy(pool)
        damaged['contracts'][0]['legs'][0]['until'] = damaged['contracts'][0]['days'] = 1
        with self.assertRaises(ValueError):
            cf.validate(g,s,damaged)
        cf.settle(g,s)
        s.turn+=1
        city = s.cities['jiangxia']
        city.owner = 'wei'
        before = city.gold
        for _ in range(2):
            cf.settle(g,s)
            s.turn+=1
        self.assertEqual((row['wait'],row['reason'],row['elapsed']),(2,'ownership',10))
        cf.recall(g,s,row)
        cf.settle(g,s)
        self.assertEqual(pool['returned'],{'wu':2})
        self.assertEqual(city.gold,before)
        self.assertEqual(pool['carrier'],3)
        self.assertEqual(cm.remaining(s,'lujiang'),2)
        self.assertEqual(pool['history'][0]['status'],'returned')

    def test_two_sided_fair_and_budget_guard(self):
        g,s = self.g,self.enable()
        home = s.cities['wuling']
        seller = s.cities['changsha']
        s.player = home.owner
        def offer():
            return next(q for q in cm.offers(g,s,home) if q['source']==seller.id and q['amount']==2)
        q = offer()
        self.assertEqual((q['total'],q['days']),(41,15))
        payload = dict(city=home.id,action='open_market',route=q['legs'][0]['route'],source=seller.id,seller=seller.owner)
        cash = home.gold,seller.gold
        books = [command_books.remaining(s,t.owner) for t in (home,seller)]
        seller.gold = 59
        with self.assertRaises(GameError):
            cf.open_market(g,s,home,payload)
        self.assertEqual(home.gold,cash[0])
        seller.gold = cash[1]
        cf.open_market(g,s,home,payload)
        self.assertEqual((home.gold,seller.gold),(cash[0]-60,cash[1]-60))
        self.assertEqual([command_books.remaining(s,t.owner) for t in (home,seller)],[n-1 for n in books])
        q = offer()
        self.assertEqual((q['total'],q['days']),(40,14))
        with self.assertRaises(GameError):
            cf.open_market(g,s,home,payload)
        seller.owner = 'wei'
        cf.settle(g,s)
        self.assertFalse(cf.book(s)['markets'])


if __name__=='__main__':
    unittest.main()
