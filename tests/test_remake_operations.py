"""Seasonal council rules. Commands, exceptional mid-voyage states and reloads."""
from collections import defaultdict
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import (agriculture, city_revenue, civil_staff, command_books, diplomacy, domestic, grain_delivery,
                    grain_flow, grain_units, households, industry, merchandise, operations,
                    public_granary, shipyards, specialists, strategy, strategy_districts)
from remake.errors import GameError
from remake.session import CampaignSession


def start(stage=24, opening='234-02', faction='shu'):
    config = json.loads((ROOT/'docs/verification/tax-long/plan.json').read_text())
    rules = json.loads((ROOT/config['rules']).read_text()) | config['options']
    args = dict(rules, taxation=5, fiscal_balance=4, grain_delivery=2, households=True,
                seed=18402, faction=faction)
    if stage > 21:
        args['operational_rules'] = stage
    session = CampaignSession([ROOT/f'game/data/campaigns/{opening}.json'], record_journal=False)
    session.command('new', args, 0)
    return session


class Council(unittest.TestCase):
    route = 'fuling:badong:river'

    @classmethod
    def setUpClass(cls):
        cls.session = start()
        cls.opening = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.opening,self.session.revision)
        self.refresh()

    def refresh(self):
        self.game = self.session.game
        self.s = self.game.state
        self.a, self.b = self.s.cities['fuling'], self.s.cities['badong']
        self.council = self.s.extension[strategy.KEY]
        self.ships = self.council['fleets']
        self.p = industry.pool(self.s)
        self.rules = self.s.extension[operations.FIELD]

    def reload(self):
        data = self.session.export_save(compact=True)
        self.session.load_save(data, self.session.revision)
        self.assertEqual(data, self.session.export_save(compact=True))
        self.refresh()

    def command(self, action, **data):
        self.session.command('strategy',dict({'city':self.a.id}, action=action, **data),self.session.revision)
        self.refresh()

    def boat(self, actor=9):
        town = self.p['towns'][self.a.id]
        town['yard'] = 2
        industry.change(town, 'barge', 1)
        self.command('industry', op='ship', task='commission', hull='barge', actor=actor)
        return next(key for key,f in self.ships.items() if f['captain']==actor)

    def sail(self, key, mission='escort', **payload):
        self.command('industry', op='ship', task='sail', fleet=key, mission=mission, route=self.route, **payload)

    def advance(self):
        with grain_units.using(self.s):
            shipyards.navy(self.game, self.s, self.council, None)

    def test_paid_patrol_expiry_and_same_turn_recall(self):
        key = self.boat()
        self.sail(key,'patrol')
        f = self.ships[key]
        f['remaining'] = 0
        self.a.grain = 0
        def protected():
            return merchandise.patrolled(self.game,self.s,'shu',self.route)
        with agriculture.reading_duty(self.game,self.s):
            self.advance()
            self.assertFalse(protected())
            self.assertEqual(self.council['reports'][-1]['kind'],'unpaid')
            self.a.grain = 30000
            self.advance()
            self.assertFalse(protected())
            self.assertEqual(self.a.grain,30000)
            self.s.turn += 1
            self.advance()
            self.assertTrue(protected())
            self.assertEqual(self.a.grain,29984)
            self.advance()
            self.assertEqual(self.a.grain,29984)
            shipyards.execute(self.game,self.s,self.council,self.p,self.a,
                              dict(action='industry',city=self.a.id,op='ship',task='return',fleet=key))
            self.assertFalse(protected())

    def test_physical_dispatch_dates_reload_and_no_late_top_up(self):
        key = self.boat()
        self.a.grain = 32
        for n in (0,True,1,2201):
            with self.assertRaises(GameError):
                self.sail(key,amount=n)
        self.assertEqual(self.a.grain,32)
        self.a.grain,self.b.grain = 20000,500
        with self.assertRaises(GameError):
            self.sail(key,amount=400,shipment=dict(target='badong',provisions=16))
        self.sail(key,amount=400,shipment=dict(target='badong',provisions=32))
        self.assertEqual(self.a.grain,19568)
        self.assertEqual(self.ships[key]['provisions'],32)
        self.reload()
        with agriculture.reading_duty(self.game,self.s):
            at = grain_delivery.snapshot(self.game,self.s,self.p)
            self.assertIs(at,grain_delivery.snapshot(self.game,self.s,self.p))
            self.assertEqual(at(self.b)['incoming'],400)
            dates = defaultdict(lambda:defaultdict(int))
            grain_delivery.forecast(self.game,self.s,'shu',dates)
            self.assertEqual(dates[self.b.id],{2:400})
            self.advance()
            self.assertIsNot(at,grain_delivery.snapshot(self.game,self.s,self.p))
        self.assertEqual(self.ships[key]['provisions'],16)
        self.a.grain += 8800
        self.s.turn += 1
        self.advance()
        self.advance()
        self.assertEqual((self.a.grain,self.b.grain),(28368,900))
        self.assertEqual(self.ships[key]['cargo'],0)
        self.assertEqual([r['amount'] for r in self.council['reports'] if r['kind']=='sent'],[400])

    def test_shared_berth_capacity_hold_return_and_quay(self):
        one, two = self.boat(), self.boat(95)
        maximum = public_granary.capacity(self.game,self.s,self.b)
        self.b.grain = maximum-600
        self.sail(one,amount=350)
        with self.assertRaises(GameError):
            self.sail(two,amount=300)
        self.sail(two,amount=250)
        self.b.grain = maximum-400
        self.advance()
        self.s.turn += 1
        self.advance()
        self.assertEqual(self.ships[two]['cargo'],200)
        self.assertEqual(self.b.grain,maximum)
        self.assertEqual(self.ships[one]['mission'],'')
        self.a.grain = public_granary.capacity(self.game,self.s,self.a)-30
        shipyards.recall(self.s,self.council,self.ships[two],self.game)
        self.assertEqual(self.rules['quay'],{self.a.id:170})
        self.a.grain -= 170
        self.s.turn += 1
        self.advance()
        self.assertEqual(self.rules['quay'],{})
        self.assertEqual(public_granary.room(self.game,self.s,self.a),0)

    def test_capture_return_and_loss(self):
        one,two = self.boat(),self.boat(95)
        initial = self.a.grain
        self.sail(one,amount=100)
        self.sail(two,amount=200)
        self.command('industry',op='ship',task='return',fleet=one)
        self.assertEqual(self.a.grain,initial-232)
        self.b.owner = 'wei'
        self.advance()
        self.assertEqual(self.a.grain,initial)
        self.assertFalse(self.ships[two]['mission'])
        self.b.owner = 'shu'
        self.ships[two].update(cargo=50,provisions=16,mission='escort',remaining=1,target=self.b.id,enemy='shu')
        self.a.owner = 'wei'
        shipyards.reconcile(self.s,self.council,self.p)
        self.assertFalse(self.ships)
        self.assertEqual(self.council['reports'][-1]['amount'],66)

    def test_authority_precedence_books_reload_and_sales(self):
        before = command_books.remaining(self.s,'shu')
        self.command('authority',scope='realm',rights=dict(payroll=True,food=True))
        self.command('district',members=[self.a.id,self.b.id],leader=9,policy='industry',
                     objective='',reserve=0,grain=0)
        self.command('authority',scope='district',rights=dict(payroll=False,grain=True,market=False))
        self.command('authority',scope='city',rights=dict(payroll=True,grain=False))
        self.reload()
        self.assertEqual(command_books.remaining(self.s,'shu'),before)
        self.assertTrue(operations.allowed(self.s,self.a,'food'))
        self.assertTrue(grain_flow.automatic(self.s,self.b,self.p))
        self.assertFalse(grain_flow.automatic(self.s,self.a,self.p))
        for c in (self.a,self.b):
            self.p['towns'][c.id]['stock'] = {'silk':4}
        self.assertEqual(city_revenue.fund_shortfall(self.s,self.b,100),0)
        self.assertEqual(city_revenue.surplus(self.s,self.a),0)
        self.assertEqual(city_revenue.fund_shortfall(self.s,self.a,100),60)
        self.assertEqual(self.p['towns'][self.a.id]['stock'],{'silk':1})
        self.assertEqual(self.rules['sales'][self.a.id]['payroll'],{'silk':3})
        self.reload()
        self.command('disband')
        self.assertFalse(self.rules['district'])
        self.assertTrue(operations.allowed(self.s,self.b,'payroll'))
        self.assertFalse(grain_flow.automatic(self.s,self.b,self.p))

    def test_no_escalation_guarded_market_and_last_order(self):
        for r in ({'attack':True},{'payroll':1},{'family':True},{'export':True}):
            with self.assertRaises(GameError):
                self.command('authority',scope='realm',rights=r)
        self.command('district',members=[self.a.id],leader=9,policy='industry',objective='',reserve=0,grain=0)
        town = self.p['towns'][self.a.id]
        town['stock']={'silk':6}
        start_books = command_books.remaining(self.s,'shu')
        for _ in range(2):
            strategy_districts.advance(self.game,self.s,self.council,human=True)
        self.assertEqual(town['stock'],{'silk':5})
        self.assertEqual(command_books.remaining(self.s,'shu'),start_books-1)
        town['exports']['silk']=dict(reserve=5,limit=3,profit=0,partner='')
        operations.set_rights(self.s,self.a,'city',dict(payroll=True))
        self.assertEqual(city_revenue.fund_shortfall(self.s,self.a,100),0)
        self.assertEqual(city_revenue.surplus(self.s,self.a),0)
        town['exports'].clear()
        town['stock']['silk']=4
        self.assertEqual(city_revenue.surplus(self.s,self.a),0)

    def test_patrol_cannot_override_break_in_relations(self):
        a, b = self.s.cities['shan'], self.b
        q = merchandise.quotes(self.game,self.s,self.p,b,a,'grain',1,{},barter=False)[0]
        old = (a.gold,b.grain)
        merchandise.dispatch(self.s,self.p,q)
        diplomacy._pool(self.s)['relations'][diplomacy._pair(b.owner,a.owner)]=0
        with patch.object(merchandise,'patrolled',return_value=True) as protection:
            merchandise.advance(self.game,self.s,self.p)
        self.assertEqual(protection.call_count,0)
        self.assertEqual(self.p['orders'][0]['reason'],'relations')
        self.assertEqual((a.gold,b.grain),old)

    def test_navy_in_shared_strategy_stage_and_no_duplicate(self):
        key = self.boat()
        self.sail(key,amount=100)
        with patch.object(shipyards,'navy',wraps=shipyards.navy) as settle:
            for phase in ('end_turn','ai','arrivals'):
                if phase=='end_turn' or self.s.phase==phase:
                    payload = dict(turn=self.s.turn) if phase=='ai' else {}
                    self.session.command(phase,payload,self.session.revision)
                    self.refresh()
            self.assertEqual(settle.call_count,1)
        self.assertEqual((self.ships[key]['remaining'],self.ships[key]['provisions']),(1,16))
        self.reload()
        self.assertEqual(self.ships[key]['cargo'],100)

    def test_nested_rights_override_global_and_city_shortcut(self):
        self.command('authority',scope='realm',rights={'market':False})
        self.command('authority',scope='city',rights={'training':False,'payroll':False})
        self.command('delegate',automatic=True,military=True,personnel=True,development='balanced',economy=True)
        self.assertFalse(operations.allowed(self.s,self.a,'training'))
        self.assertFalse(operations.allowed(self.s,self.a,'payroll'))
        self.assertFalse(operations.allowed(self.s,self.b,'market'))
        self.assertTrue(operations.allowed(self.s,self.b,'payroll'))
        self.assertNotIn('districts',self.council)
        self.command('industry',op='auto',allow=False)
        self.assertFalse(operations.allowed(self.s,self.a,'food'))
        self.assertFalse(operations.allowed(self.s,self.a,'training'))
        self.command('authority',scope='city',rights={})
        self.assertTrue(operations.allowed(self.s,self.a,'food'))
        self.assertTrue(operations.allowed(self.s,self.a,'training'))
        self.reload()

    def test_disallowed_stage_or_invalid_ship_data(self):
        for n in (True,21,25,'23'):
            with self.assertRaises(GameError):
                operations.configure(self.s,n)
        key=self.boat()
        self.sail(key,amount=30)
        f=self.ships[key]
        for field,value in (('cargo',2201),('provisions',0),('paid_turn',1)):
            with patch.dict(f,{field:value}),self.assertRaises(AssertionError):
                shipyards.validate(self.s,self.council,self.p,self.assertTrue)

    def test_enlisted_child_command_and_office_reload(self):
        session=start(23,'208-10','wei')
        def order(**args):
            session.command('strategy',dict(city='wei',**args),session.revision)
        order(action='marry',first=520,second=815)
        game=session.game
        state=game.state
        family=state.extension[households.FIELD]
        family['month']-=1
        family['couples'][0]['start']-=226
        family['couples'][0]['due']=[family['month']+1, 0]
        with patch.object(households,'_age',return_value=30),patch.object(civil_staff,'_seed',return_value=1):
            households.settle(game,state)
        child, = family['children']
        self.assertFalse(operations.command_id(state,child))
        family['children'][child]['birth']-=180
        family['month']-=1
        households.settle(game,state)
        households.settle(game,state)
        order(action='delegate',automatic=True,military=True,personnel=True,development='balanced')
        order(action='district',members=['wei'],leader=child,policy='guard',grain=0,reserve=0,objective='')
        session.load_save(session.export_save(compact=True),session.revision)
        state=game.state
        city=state.cities['wei']
        council=state.extension[strategy.KEY]
        self.assertEqual(city.roster.officer_ids.count(child),1)
        self.assertEqual(council['districts']['wei']['leader'],child)
        self.assertTrue(operations.command_id(state,520))
        scores = specialists.choices(state,specialists.available(game,state,city.owner))
        self.assertEqual(sum(child in dict(v) for v in scores.values()),5)
        view=industry.view(game,state,council,{})['cities']['wei']
        self.assertIn(child,view['commanders'])
        shipyards.captain(state,city,{},child,set())
        with self.assertRaises(GameError):
            shipyards.captain(state,city,{},child,{child})
        office = next(c for c in state.cities.values()
                      if not civil_staff._blocked_reason(game,state,c,'wei'))
        ordinary = state.extension['civil_staff']['cities'][office.id]['candidate']['id']
        civil_staff.hire(game,state,office.id,ordinary,'wei')
        with self.assertRaises(GameError):
            shipyards.captain(state,office,{},ordinary,set())
        self.assertFalse(operations.command_id(state,ordinary))
        with self.assertRaises(GameError):
            domestic.set_policy(game,state,dict(faction='wei',military=ordinary),'wei')
        self.assertIn(child,domestic.view(game,state)['factions']['wei']['military_candidates'])
        # A synthetic stored hull exercises commissioning and the save validator.
        with patch.dict(industry.pool(state)['towns']['wei']['stock'],barge=1):
            shipyards.commission(state,council,industry.pool(state),city,'barge',child,set())
        self.assertTrue(any(f['captain']==child for f in council['fleets'].values()))
        with self.assertRaises(GameError):
            shipyards.captain(state,city,council['fleets'],child,set())
        shipyards.validate(state,council,industry.pool(state),self.assertTrue)
        with patch.dict(state.extension[operations.FIELD],stage=22):
            self.assertFalse(operations.command_id(state,child))
        with patch.object(state.officers[child],'health',0),self.assertRaises(GameError):
            shipyards.captain(state,city,{},child,set())


if __name__=='__main__':
    unittest.main()
