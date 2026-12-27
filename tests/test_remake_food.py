"""Real 208 sessions plus isolated constraints on receipts, visits and expiry."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake import (agriculture, cattle_routes, city_economy, food, food_regions,
                    food_trade, industry, merchandise, shipyards, workforce)
from remake.session import CampaignSession
from remake.errors import GameError


class Food(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ss=CampaignSession([ROOT/'game/data/campaigns/208-10.json'],record_journal=False)
        plan=json.loads((ROOT/'docs/verification/food-stages/plan.json').read_text())
        rules=json.loads((ROOT/plan['rules']).read_text())
        cls.opts=dict(rules,**plan['options']) | {'faction':'wu'}
        cls.ss.command('new',dict(cls.opts,food=3),0)
        cls.opening=cls.ss.export_save(compact=True)

    def refresh(self):
        self.game=self.ss.game
        self.s=self.game.state
        self.f=self.s.extension['food']
        self.t=self.f['cities']
        self.r=self.t['wujun']
        self.p=industry.pool(self.s)
        self.shop=self.p['towns']['wujun']

    def setUp(self):
        self.ss.load_save(self.opening,self.ss.revision)
        self.refresh()

    def order(self,op,home='wujun',**kw):
        v=self.ss.command('strategy',dict(action='industry',city=home,op=op,**kw),self.ss.revision)
        self.refresh()
        return v['catalog']

    def test_old_disabled_no_state_and_checkout(self):
        v=self.ss.command('new',self.opts,self.ss.revision)
        self.assertNotIn('food',v['game']['extension'])
        self.assertNotIn('city_food',v['catalog'])
        prior=self.ss.export_save(compact=True)
        with self.assertRaises(GameError):
            self.ss.command('new',dict(self.opts,food=True),self.ss.revision)
        self.assertEqual(prior,self.ss.export_save(compact=True))

    def test_hazard_is_local_and_not_charged_twice(self):
        r=food_regions.hazards
        def sample(hits,grain):
            with patch.object(food_regions.regional_hazards,'pool',return_value=dict(
                    history=[dict(hits={'wujun':hits})],month=self.s.year*12+self.s.month)):
                return food.budget(self.game,self.s,'wujun',grain,r(self.s),{})
        plain=sample({},8569)
        self.assertEqual(plain['output'],[6856,0,257,1028,428])
        storm=sample({'typhoon':3},5998)
        self.assertEqual(storm['output'][-1],0)
        self.assertEqual(storm['output'][3],823)
        drought=sample({'drought':3},5141)
        self.assertEqual(drought['output'][3:], [514,428])
        locust=sample({'locust':3},2999)
        self.assertEqual(locust['output'][2:],plain['output'][2:])
        self.assertEqual(locust['output'][0],2999*6856//8569)
        self.assertEqual(food_regions.geography(self.game)['wujun'][3],'waterfowl')
        self.assertEqual(food_regions.geography(self.game)['yingchuan'][3],'chicken')
        self.assertEqual(food_regions.geography(self.game)['jianning'][3],'hill_chicken')
        self.assertEqual(food_regions.geography(self.game)['shujun'][3],'mixed_fowl')

    def test_staff_reassigned_same_turn(self):
        home=self.s.cities['wujun']
        n=home.reserves
        self.shop['yard']=1
        industry.change(self.shop,'scout',1)
        actor=home.roster.officer_ids[0]
        v=self.order('ship',task='commission',hull='scout',actor=actor)
        crew=v['city_labor']['wujun']
        self.assertEqual(crew['jobs']['fishers'],20)
        self.assertEqual(crew['jobs']['sailors'],20)
        self.assertEqual(v['city_food']['wujun']['fish'],728)
        fleet=next(iter(self.s.extension['strategy_council']['fleets']))
        v=self.order('ship',task='store',fleet=fleet)
        self.assertEqual(self.s.cities['wujun'].reserves,n)
        self.assertEqual(v['city_labor']['wujun']['jobs']['fishers'],40)
        self.assertEqual(v['city_food']['wujun']['fish'],1456)
        v=self.order('food_landing')
        self.assertEqual(v['city_food']['wujun']['fish'],2184)
        self.assertEqual(v['city_labor']['wujun']['jobs']['fishers'],60)
        with self.assertRaises(GameError):
            self.order('food_landing','yingchuan')

    def test_public_distribution_without_producing_neutral_income(self):
        c=self.ss.view()['catalog']
        places=c['food_origins']
        self.assertEqual(places['danhan'],['meat'])
        self.assertIn('waterfowl',places['wujun'])
        self.assertIn('sea_fish',places['hepu'])
        self.assertNotIn('sea_fish',places['shujun'])
        self.assertEqual(set(food_regions.HAZARDS),set(food_regions.regional_hazards.RULES)|{'herd'})
        self.assertNotIn('yingchuan',c['city_labor'])
        for k,city in self.s.cities.items():
            self.assertIn(k,places)
            self.assertEqual(k in c['city_food'],city.owner!='neutral')

    def test_march_only_receives_todays_meal_at_friendly_stop(self):
        food.add(self.r,'fish',100,'brine',10)
        officer=self.s.cities['wujun'].roster.officer_ids[0]
        self.ss.command('transfer',dict(source='wujun',target='kuaiji',officers=[officer],
                                         route_mode='land'),self.ss.revision)
        self.ss.command('end_turn',{},self.ss.revision)
        self.ss.command('ai',dict(turn=1),self.ss.revision)
        self.refresh()
        supply=self.s.extension['travel']['marches'][0]['supply']
        self.assertEqual(self.r['field'],12)
        self.assertEqual(sum(q['n'] for q in self.r['lots']),88)
        self.assertEqual(supply['received'],12)
        self.assertEqual(supply['remaining'],supply['loaded']+12-supply['consumed'])
        self.assertEqual([(q['source'],q['grain']) for q in supply['refills']],[('wujun',12)])
        save=self.ss.export_save(compact=True)
        self.ss.load_save(save,self.ss.revision)
        self.assertEqual(self.ss.export_save(compact=True),save)

    def test_no_curing_without_salt_or_people(self):
        row=self.r
        row['method']='brine'
        food.add(row,'fish',200,'fresh',3)
        food.process(row,self.shop,2,True)
        self.assertEqual(row['salt'],0)
        industry.change(self.shop,'sea_salt',1)
        industry.change(self.shop,'well_salt',1)
        food.process(row,self.shop,2,False)
        self.assertEqual(row['salt'],0)
        food.process(row,self.shop,2,True)
        self.assertEqual(row['lots'],[dict(kind='fish',n=160,method='brine',expires=11)])
        self.assertEqual(row['waste'],40)
        self.assertEqual(row['salt'],2)
        self.assertEqual(industry.stock(self.shop,'sea_salt'),0)
        food.expire(row,11)
        self.assertEqual(row['waste'],200)
        self.assertFalse(row['lots'])

    def test_breeding_protected_and_slaughter_debits_once(self):
        with self.assertRaises(GameError):
            self.order('food_slaughter')
        self.r['herd']+=1
        self.order('food_slaughter')
        self.assertEqual(self.r['herd'],self.r['protected'])
        self.assertEqual(sum(q['n'] for q in self.r['lots']),10)
        with self.assertRaises(GameError):
            self.order('food_slaughter')
        self.assertEqual(food.field_meal(self.s,'wujun',20),0)

    def test_same_turn_purchases_wait_and_preserve_age(self):
        food.add(self.r,'fish',50,'brine',10)
        with patch.object(cattle_routes,'network',wraps=cattle_routes.network) as net:
            bids=self.ss.industry_quote('kuaiji','dried_fish','1',str(self.ss.revision))['offers']
            self.assertTrue(bids)
            self.assertLessEqual(net.call_count,2)
        b=bids[0]
        self.assertEqual(b['days'],12)
        self.order('food_trade','kuaiji',bid=b,direction='buy')
        self.assertFalse(self.r['lots'])
        self.assertFalse(self.t['kuaiji']['lots'])
        with self.assertRaises(GameError):
            self.order('food_trade','kuaiji',bid=b,direction='buy')
        saved=self.ss.export_save(compact=True)
        self.ss.load_save(saved,self.ss.revision)
        self.refresh()
        self.assertEqual(self.ss.export_save(compact=True),saved)
        food_trade.advance(self.game,self.s)
        self.assertEqual(self.f['orders'][0]['elapsed'],10)
        self.assertFalse(self.t['kuaiji']['lots'])
        self.s.turn+=1
        food_trade.advance(self.game,self.s)
        self.assertEqual(self.t['kuaiji']['lots'],[dict(n=50,expires=10,kind='fish',method='brine')])
        self.assertFalse(self.f['orders'])
        self.assertEqual(food.field_meal(self.s,'kuaiji',30),30)
        self.assertEqual(food.field_meal(self.s,'kuaiji',30),20)

    def test_expiry_blocked_trade_and_live_animals(self):
        food.add(self.r,'fish',50,'dry',3)
        quote=lambda kind:food_trade.offers(self.game,self.s,'kuaiji',kind,1,'buy')
        self.assertFalse(quote('dried_fish'))
        self.r['lots'][0]['expires']=4
        self.order('food_trade','kuaiji',bid=quote('dried_fish')[0],direction='buy')
        with patch.object(food_trade,'rights',return_value=False):
            for _ in range(3):
                food_trade.advance(self.game,self.s)
                self.s.turn+=1
        self.assertFalse(self.t['kuaiji']['lots'])
        self.assertEqual(self.f['history'][-1]['result'],'expired')
        self.r['herd']+=5
        self.assertTrue(quote('livestock'))
        q=quote('livestock')[0]
        food_trade.dispatch(self.s,q,self.s.cities['kuaiji'])
        self.assertEqual(self.r['herd'],self.r['protected'])
        self.assertFalse(quote('livestock'))

    def test_once_and_conservation(self):
        self.r['pending']=[83,179]
        self.r['method']='dry'
        self.r['harvest']={'normal':[500,0,83,179,0]}
        c=self.s.cities['wujun']
        batch=workforce.index(self.s,self.p)
        consumed=0
        for part in (3,1,2):
            food.expire(self.r,self.s.turn+1)
            remain=food.serve(self.s,c,100,part,batch)
            consumed+=100-remain
            self.s.turn+=1
        self.assertEqual(262,consumed+self.r['waste']+sum(q['n'] for q in self.r['lots']))
        self.assertEqual(self.r['pending'],[0,0])
        with patch.object(workforce,'index',wraps=workforce.index) as build:
            city_economy.settle_turn_grain(self.game,self.s)
            self.assertEqual(build.call_count,1)
            with self.assertRaises(ValueError):
                city_economy.settle_turn_grain(self.game,self.s)
            self.assertEqual(build.call_count,1)
        self.s.month+=1
        food.start_month(self.game,self.s)
        with self.assertRaises(ValueError):
            food.start_month(self.game,self.s)

    def test_foreign_sale_escrow_and_ai(self):
        r=self.t['jiangxia']
        food.add(r,'fish',50,'brine',10)
        buyer,seller=self.s.cities['wuchang'],self.s.cities['jiangxia']
        initial=(buyer.gold,seller.gold)
        q=food_trade.offers(self.game,self.s,'wuchang','dried_fish',1,'buy')[0]
        self.assertEqual((q['source'],q['days'],q['cash']),('jiangxia',6,12))
        self.order('food_trade','wuchang',bid=q,direction='buy')
        buyer,seller=self.s.cities['wuchang'],self.s.cities['jiangxia']
        self.assertEqual((buyer.gold,seller.gold),(initial[0]-q['fee']-12,initial[1]))
        food_trade.advance(self.game,self.s)
        food_trade.advance(self.game,self.s)
        self.assertEqual(seller.gold,initial[1]+12)
        self.assertEqual(len(self.f['history']),1)
        self.assertEqual(self.t['wuchang']['lots'][0]['expires'],10)
        self.assertEqual(self.f['history'][0]['result'],'delivered')

    def test_automatic_shortage_delivery_once(self):
        b=self.s.cities['kuaiji']
        b.grain=0
        self.s.day=21
        self.t['kuaiji']['meal']={'need':500}
        self.p['towns']['kuaiji']['auto']=True
        food.add(self.r,'fish',50,'brine',10)
        food_trade.manage(self.game,self.s)
        food_trade.manage(self.game,self.s)
        self.assertEqual([q['target'] for q in self.f['orders']],['kuaiji'])
        food_trade.advance(self.game,self.s)
        food_trade.advance(self.game,self.s)
        self.assertEqual(self.f['orders'][0]['elapsed'],10)

    def test_ai_invests_only_in_shortfall_with_books_to_spare(self):
        from remake import command_books, strategy
        self.s.day=21
        self.shop['auto']=True
        self.r['meal']={'need':3000}
        self.r['harvest']={'output':[1000,0,0,0,0]}
        city=self.s.cities['wujun']
        gold=city.gold
        with patch.object(command_books,'remaining',return_value=2):
            strategy.plan(self.game,self.s)
        self.assertEqual(self.r['level'],0)
        self.f['ai']=0
        strategy.plan(self.game,self.s)
        strategy.plan(self.game,self.s)
        self.assertEqual((self.r['level'],gold-city.gold),(1,120))

    def test_invalid_lots_and_no_recovered_meat_from_outbreak(self):
        self.r['herd']+=10
        self.assertEqual(food.herd_change(self.r,{'output':[100,300,100,0,0],'outbreak':3},0),(5,0))
        self.assertFalse(self.r['lots'])
        food.add(self.r,'meat',-1,'dry',3)
        with self.assertRaises(ValueError):
            food.validate(self.game,self.s)
