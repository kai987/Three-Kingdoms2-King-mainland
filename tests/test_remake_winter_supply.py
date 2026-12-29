"""Economic policy guardrails, material accounting and read-only planning batches."""
from collections import Counter
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'source'))
from test_remake_operations import start
from remake import (ai_garrison, battle_supply, civil_staff, command_books, diplomacy,
                    diplomacy_ai, grain_flow, grain_market, grain_security, industry,
                    merchandise, operations, payroll, public_granary, strategic_ai, winter_supply)


class WinterSupply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = start(23, '234-02', 'observer')
        cls.snapshot = cls.session.export_save(compact=True)

    def setUp(self):
        self.session.load_save(self.snapshot, self.session.revision)
        self.g = self.session.game
        self.s = s = self.g.state
        self.rules = s.extension[operations.FIELD]
        self.assertFalse(winter_supply.enabled(s))
        self.rules.update(support=True,winter_supply=True)
        self.a, self.b = s.cities['shujun'], s.cities['guanghan']
        self.pool = industry.pool(s)
        self.rows = s.extension['taxation']['cities']

    def test_opt_in_validates_and_round_trips(self):
        save = self.session.export_save(compact=True)
        self.session.load_save(save, self.session.revision)
        self.assertTrue(winter_supply.enabled(self.session.game.state, 3))
        self.assertEqual(save,self.session.export_save(compact=True))
        with patch.dict(self.rules, winter_supply=1), self.assertRaises(ValueError):
            operations.validate(self.g,self.s)
        del self.rules['support']
        with self.assertRaises(ValueError):
            operations.validate(self.g,self.s)

    def test_spring_order_committed_once_no_teleport_or_duplicate(self):
        a,b,s = self.a,self.b,self.s
        s.month = 6
        a.gold,a.grain,b.gold,b.grain = 20000,90000,0,0
        for key,row in self.rows.items():
            row['flow']['month'] = s.year*12+s.month-int(key in (a.id,b.id))
            if key in (a.id,b.id):
                s.extension['food']['cities'][key]['meal'].update(need=300)
        with patch.object(merchandise,'dispatch',wraps=merchandise.dispatch) as commit:
            grain_flow.balance(self.g,s)
            grain_flow.balance(self.g,s)
            commit.assert_called_once()
            self.assertEqual((a.grain,b.grain),(89700,0))
            self.assertEqual(20000-a.gold,self.rows[b.id]['flow']['freight'])
            self.assertEqual(self.rows[a.id]['flow']['freightSent'],20000-a.gold)
            counts = Counter(c.owner for c in s.cities.values())
            grain_flow.dispatch(self.g,s,self.pool,counts,{a.id:3},{b.id:(301,500,0)})
            commit.assert_called_once()
        for _ in range(10):
            s.turn += 1
            merchandise.advance(self.g,s,self.pool)
        self.assertEqual(b.grain,300)

    def test_cashless_salary_local_market_credit_cap_and_repayment(self):
        s, a = self.s,self.a
        a.gold = a.grain = 0
        due = payroll.monthly_due(s,a)
        self.assertGreater(due['grain'],0)
        market = grain_market.row(s,a.id)
        before = market['stock']
        row = self.rows[a.id]['flow']
        row['month'] -= 1
        s.extension['civil_staff']['last_payroll_month'] -= 1
        with patch.object(self.g,'_known_routes',return_value=[]), \
                patch('remake.city_revenue.fund_shortfall',return_value=0), \
                patch.object(grain_security,'clearing',wraps=grain_security.clearing) as calls:
            civil_staff.settle_payroll(self.g,s)
            civil_staff.settle_payroll(self.g,s)
            calls.assert_called_once()
        self.assertEqual((a.grain,a.gold),(0,0))
        self.assertEqual(before-market['stock']-row['processed'],due['grain'])
        self.assertEqual(row['payGrain'],due['grain'])
        self.assertEqual(row['payCost'],row['due'])
        self.assertGreater(row['due'],0)
        self.assertEqual(winter_supply.credit(s,a,market,10,100,10**6),0)
        a.gold = 20000
        debt = row['due']
        row['month'] -= 1
        grain_flow.balance(self.g,s)
        self.assertEqual((row['repaid'],row['due'],a.gold),(debt,0,20000-debt))
        self.assertTrue(grain_flow.valid(s,row))

    def test_recipient_current_food_commitments_and_debt_rechecked(self):
        s,a = self.s,self.a
        a.gold, a.grain = 1400,6000
        meal=s.extension['food']['cities'][a.id]['meal']
        meal.update(need=500,missing=0)
        with patch('remake.strategic_granary.available',return_value=5400) as stores:
            room=lambda: winter_supply.posting_room(s,a,500,400)
            self.assertEqual(room(),(300,0))
            meal['need']=480
            self.assertEqual(room(),(300,60))
            self.rows[a.id]['flow']['due']=1
            self.assertEqual(room(),(0,0))
            self.assertEqual(stores.call_count,2)

    def test_unfunded_credit_exhaustion_player_authority_and_season(self):
        s,a = self.s,self.a
        s.month = 6
        market=grain_market.row(s,a.id)
        monthly=market['monthly_supply']
        self.assertEqual(winter_supply.credit(s,a,market,1,1,monthly),0)
        self.assertEqual(winter_supply.credit(s,a,market,1,1,monthly,siege=True),2*monthly)
        s.extension['travel']['marches'].append(dict(owner='wei',target=a.id,kind='attack',status='outbound'))
        self.assertEqual(winter_supply.threatened(s),{a.id})
        s.extension['travel']['marches'][-1]['status']='returning'
        self.assertFalse(winter_supply.threatened(s))
        s.extension['travel']['marches'].pop()
        s.player = a.owner
        self.pool['towns'][a.id]['auto']=False
        a.gold=a.grain=0
        account=self.rows[a.id]
        account.update(stipend={},settlement=dict(paid=0,covered=0,issued=0))
        due={a.id:payroll.monthly_due(s,a)}
        def buy():
            grain_security.clearing(self.g,s,self.rows,[[a.id]],due,{})
        buy()
        self.assertEqual((a.grain,account['flow']['due']),(0,0))
        self.pool['towns'][a.id]['auto']=True
        account['flow']['due']=100000
        buy()
        self.assertEqual((a.grain,account['flow']['due']),(0,100000))
        account['flow']['due']=0
        market['stock']=0
        buy()
        self.assertEqual((a.grain,account['flow']['due']),(0,0))

    def test_winter_private_supply_and_demand_horizons(self):
        s,a=self.s,self.a
        self.assertEqual(winter_supply.demand(6,100,180,180,0),120)
        self.assertEqual(winter_supply.demand(6,100,180,200,0),0)
        self.assertEqual(winter_supply.demand(7,100,190,200,210),310)
        self.assertEqual(winter_supply.demand(12,100,190,200,110),210)
        account=self.rows[a.id]
        market=grain_market.row(s,a.id)
        account['last']['mouths']=900
        a.grain=0
        market['stock']=2*market['monthly_supply']
        before=market['stock']
        grain_flow.retail(self.g,s,a,account,False,0)
        self.assertEqual(before,market['stock'])
        s.month=6
        grain_flow.retail(self.g,s,a,account,False,0)
        self.assertEqual(before-market['stock'],90)

    def test_under_attack_load_has_defence_floor_and_one_payroll_limit(self):
        s, a = self.s,self.a
        battle = dict(source=self.b.id,target=a.id,attacker='wei',defender=a.owner,
                      defenders=[dict(troops=5000)])
        due = payroll.monthly_due(s,a)['grain']
        amount = battle_supply.daily_units(battle,'defenders')
        divisor = battle_supply.denominator()
        minimum = (10*amount+divisor-1)//divisor
        for stock,keep in ((minimum-1,0),(minimum+1,1),(minimum+due,due)):
            a.grain=stock
            result=battle_supply._new_side(s,battle,'defenders')
            self.assertEqual(a.grain+result['loaded'],stock)
            self.assertEqual(a.grain,keep)
        self.rules.pop('winter_supply')
        a.grain=minimum+1
        battle_supply._new_side(s,battle,'defenders')
        self.assertEqual(a.grain,0)

    def test_same_turn_diplomacy_targets_and_live_seats(self):
        s,g=self.s,self.g
        ai=strategic_ai.StrategicAI(g,s)
        with patch.object(diplomacy_ai.historical_campaigns,'alliances',
                          wraps=diplomacy_ai.historical_campaigns.alliances) as alliances:
            board=diplomacy_ai.Council(ai)
            alliances.assert_called_once()
        self.assertEqual(public_granary.owner_seat(g,s,'shu')['shu'],
                         public_granary.headquarters(g,s)['shu'])
        for owner in sorted(board.holdings):
            full=diplomacy.command_options(g,s,owner,council=board)
            selected={r['id'] for r in full['targets'] if r['actions']['request_attack']
                      or r['actions']['return_captives']} | board.border_owners[owner]
            self.assertLessEqual(selected,board.candidates[owner])
            with patch.object(diplomacy,'_options',wraps=diplomacy._options) as options:
                reduced=diplomacy.command_options(g,s,owner,council=board,candidates=board.candidates[owner])
                self.assertEqual(options.call_count,len(reduced['targets']))
                self.assertEqual(reduced['targets'],[r for r in full['targets'] if r['id'] in board.candidates[owner]])
        self.a.owner='wei'
        self.assertEqual(public_granary.owner_seat(g,s,'shu').get('shu'),
                         public_granary.headquarters(g,s).get('shu'))

    def test_cash_pressure_guards_and_real_transfer(self):
        s,g,a = self.s,self.g,self.a
        s.phase='ai'
        s.day=1
        a.gold=0
        a.grain=30000
        for c in s.cities.values():
            if c.owner==a.owner and c!=a:
                c.gold,c.grain=20000,30000
                while c.roster.officer_ids and len(a.roster.officer_ids)<35:
                    a.roster.officer_ids.append(c.roster.officer_ids.pop())
        for k in a.roster.officer_ids:
            s.officers[k].troops=0
        short = {str(a.roster.officer_ids[-1]):dict(owner=a.owner,gold=5,gold_paid=0)}
        s.extension['payroll']=dict(shortfalls=short)
        self.assertTrue(winter_supply.pressure(s,a,short))
        with patch.object(winter_supply,'threatened',return_value={a.id}):
            ai_garrison.relieve(g,s)
        self.assertFalse(s.extension['travel']['marches'])
        before=command_books.remaining(s,a.owner)
        ai_garrison.relieve(g,s)
        ai_garrison.relieve(g,s)
        self.assertEqual(len(s.extension['travel']['marches']),1)
        march=s.extension['travel']['marches'][0]
        self.assertEqual((march['source'],march['kind']),(a.id,'transfer'))
        self.assertTrue(1<=len(march['officers'])<=4)
        self.assertEqual(before-command_books.remaining(s,a.owner),command_books.cost('transfer'))
        self.assertNotIn(s.extension['leaders'][a.owner],march['officers'])
        self.assertLess(a.grain,30000)


if __name__=='__main__':
    unittest.main()
