"""Rotation conservation, policy, quality, dates and once-per-month checks."""
from copy import deepcopy
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'source'))
from test_remake_granary_resilience import open_session
from remake import (facilities, fiscal, grain_market, grain_rotation as grain, granary_planning,
                    granary_response, granary_safety, payroll, public_granary, strategic_granary)
from remake.errors import GameError


class GrainRotation(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = open_session(grain_rotation=True)
        cls.game = cls.session.game

    def setUp(self):
        self.s = deepcopy(self.game.state)
        self.a = self.s.cities['shujun']
        self.b = self.s.cities['hanzhong']
        self.data = grain.ledger(self.s)
        self.now = grain.month(self.s)
        self.site = self.data['cities'][self.a.id]

    def stock(self, city, *lots):
        city.grain = sum(q for age, kind, q in lots)
        self.data['cities'][city.id]['lots'] = [[self.now-age,k,q] for age,k,q in lots]

    def test_annual_rates_and_no_expiry(self):
        for kind, rates in enumerate(((20,50,100,200,600,1500),(50,150,400,1000,2500,5000))):
            for age, bp in zip((0,12,24,36,60,84),rates):
                lots = [[0,kind,1_000_000]]
                carry = 0
                for m in range(age,age+12):
                    _, carry = grain.decay(lots,m,100,carry)
                self.assertAlmostEqual(grain.total(lots),1_000_000-100*bp,delta=7)
        lots = [[0,1,1]]
        carry = 0
        for m in range(120,150):
            _, carry = grain.decay(lots,m,100,carry)
        self.assertEqual(lots,[])

    def test_quality_fifo_and_same_turn_crop(self):
        self.stock(self.a, (84,1,300), (24,0,200), (23,1,150), (1,0,40))
        self.assertEqual(grain.payable(self.s,self.a),190)
        self.assertEqual(grain.take(self.s,self.a,30,'expedition'),[[self.now-1,0,30]])
        self.a.grain -= 30
        self.a.grain -= 400
        public_granary.credit_crop(self.game,self.s,self.a,400,None)
        self.assertEqual(self.site['lots'], [[self.now-24,0,100],[self.now-23,1,150],
                                            [self.now-1,0,10],[self.now,1,400]])
        self.assertEqual(grain.payable(self.s,self.a),560)
        grain.validate(self.s)

    def test_transport_conquest_and_repeated_market_sale(self):
        self.stock(self.a,(90,0,4000),(12,1,800))
        self.stock(self.b)
        grain.load(self.s,'march:7',self.a,2000)
        self.a.grain -= 2000
        grain.unload(self.s,'march:7',self.b,1700,remaining=1700)
        self.b.grain += 1700
        self.b.owner = 'wei'
        grain.move(self.s,self.b,self.a,1700)
        self.b.grain -= 1700
        self.a.grain += 1700
        market = grain_market.row(self.s,self.a.id)
        grain_market.transfer(self.s,self.a.id,'buy',market['stock'],channel='household')
        for _ in range(3):
            grain_market.transfer(self.s,self.a.id,'sell',500,channel='city')
            self.a.grain -= 500
            grain_market.transfer(self.s,self.a.id,'buy',500,channel='city')
            self.a.grain += 500
        self.assertEqual(self.site['lots'],[[self.now-90,0,3700],[self.now-12,1,800]])
        self.assertEqual(grain.discount(self.s,self.a,100),50)
        grain_market.validate(self.s)
        grain.validate(self.s)

    def test_salvage_preserves_lots_and_new_month_once(self):
        self.stock(self.a,(70,1,100000))
        granary_safety.charge(self.s,self.a,'snow',600)
        key = f'salvage:{self.s.turn}:shujun'
        self.assertEqual(self.data['loads'][key][0][0], self.now-70)
        self.s.month += 1
        with patch.object(grain,'decay',wraps=grain.decay) as call:
            grain.age(self.game,self.s)
            first = self.a.grain
            grain.age(self.game,self.s)
            self.assertEqual(call.call_count,len(self.s.cities))
            self.assertEqual(self.a.grain,first)
            self.assertGreater(self.site['lost'],0)
        self.site['policy'] = 'manual'
        with patch.object(grain,'monthly_need',wraps=grain.monthly_need) as need:
            grain.stabilize(self.game,self.s)
            calls = need.call_count
            self.assertNotIn('shujun',[c.args[2] for c in need.call_args_list])
            grain.stabilize(self.game,self.s)
            self.assertEqual(need.call_count,calls)
        grain.validate(self.s)

    def test_climate_maintenance_and_processing(self):
        pool = self.s.extension['public_granary']
        def factor(m,stock=50000,weather=None):
            return grain.exposure(self.game,self.s,'shujun',100000,stock,m-1,weather or {})
        self.assertGreater(factor(7),factor(1))
        self.assertGreater(factor(7,99000),factor(7))
        self.assertGreater(factor(7,weather={'flood':2,'typhoon':1}),factor(7))
        normal = factor(7)
        site = granary_safety.record(self.s,'shujun')
        site.update(durability=70,fort=0)
        self.assertGreater(factor(7),normal)
        site.update(durability=100,fort=2)
        self.assertLess(factor(7),normal)
        self.assertGreater(grain.decay([[0,3,100000]],37,100,0)[0],
                           grain.decay([[0,1,100000]],37,100,0)[0])

    def test_city_pay_never_uses_old_grain(self):
        self.stock(self.a,(24,0,99999),(23,0,1))
        receipts = payroll.pay_city(self.s,self.a,{}, {})
        self.assertTrue(receipts)
        self.assertEqual(sum(r['grain_paid'] for r in receipts.values()),1)
        self.assertEqual(self.site['lots'],[[self.now-24,0,99999]])

    def test_dispatch_and_low_cash_donor(self):
        self.s.phase='ai'
        seats=public_granary.headquarters(self.game,self.s)
        self.stock(self.a,(41,1,public_granary.capacity(self.game,self.s,self.a,seats)))
        self.stock(self.b)
        def send():
            return granary_response._transfer(self.game,self.s,[self.a,self.b],dict(shujun=10000,hanzhong=10000),
                                             dict(shujun=2,hanzhong=50),seats,'shu')
        with patch.object(fiscal,'floors',return_value=(self.a.gold+1,20000)):
            self.assertFalse(send())
        self.assertTrue(send())
        convoy, = self.s.extension['logistics']['convoys']
        self.assertEqual(self.data['loads'][grain.unit_id(convoy)][0][0],self.now-41)
        grain.reconcile(self.s)
        grain.validate(self.s)
        self.data['loads'].clear()
        with self.assertRaises(ValueError):
            grain.validate(self.s)

    def test_save_policy_and_views(self):
        ss = open_session(faction='shu',grain_rotation=True)
        state = ss.game.state
        docs = ss.export_save(compact=True)
        with patch.object(grain,'outlook',wraps=grain.outlook) as read:
            cities = granary_planning.view(ss.game,state)['cities']
            self.assertEqual(len(cities),read.call_count)
        self.assertEqual(docs,ss.export_save(compact=True))
        self.assertEqual(sum(cities['shujun']['rotation']['bands']),state.cities['shujun'].grain)
        for key,mode in [('shujun','invalid'),('jingzhao','reserve')]:
            with self.assertRaises(GameError):
                ss.command('grain_policy',dict(city=key,policy=mode),ss.revision)
        ss.command('grain_policy',dict(city='shujun',policy='reserve'),ss.revision)
        saved = ss.export_save(compact=True)
        ss.load_save(saved,ss.revision)
        self.assertEqual(grain.policy(ss.game.state,'shujun'),'reserve')
        self.assertEqual(saved,ss.export_save(compact=True))

    def test_stale_or_malformed_stock_rejected(self):
        for invalid in ([[self.now+1,1,1]],[[self.now,1,True]],[[self.now,9,10]],
                        [[self.now,1,2],[self.now,1,2]],[]):
            self.site['lots'] = invalid
            with self.assertRaises(ValueError):
                public_granary.validate(self.game,self.s)

    def test_merchant_age_and_claim(self):
        from remake import agriculture, grain_units, industry, merchandise
        s = self.s
        b = s.cities['guanghan']
        self.stock(self.a,(80,1,99000))
        self.stock(b,(2,1,30000))
        p = industry.pool(s)
        with grain_units.using(s), agriculture.reading_duty(self.game,s):
            bids = merchandise.quotes(self.game,s,p,b,self.a,'grain',1,industry.incoming(p),barter=False)
            self.assertTrue(bids)
            merchandise.dispatch(s,p,bids[0])
        order = p['orders'][0]
        load = f"trade:{order['id']}:0"
        self.assertEqual(self.data['loads'][load],[[self.now-80,1,100]])
        grain.validate(s)
        merchandise.finish(s,p,order,room=lambda c:0)
        p['orders'].remove(order)
        grain.validate(s)
        self.assertEqual(b.grain,30000)
        name, = p['unclaimed']
        merchandise.put(s,p,b.owner,b.id,'grain',1,room=lambda c:100)
        p['unclaimed'].pop(name)
        self.assertEqual(self.data['cities'][b.id]['lots'][0], [self.now-80,1,100])
        grain.validate(s)

    def test_post_and_captured_stock(self):
        city = self.a
        self.stock(city,(48,1,1000))
        grain.load(self.s,'chain:1',city,900)
        city.grain -= 900
        job = dict(id=1,balances=dict(cargo=300,bank0=200,bank1=100,rations=300))
        grain.warehouse(self.s,job,'pier',200)
        self.assertEqual(self.data['loads']['warehouse:pier'],[[self.now-48,1,200]])
        grain.unload(self.s,'chain:1',self.b,700)
        self.b.grain += 700
        self.assertEqual(self.data['cities'][self.b.id]['lots'][0],[self.now-48,1,700])

    def test_local_floor_and_priority(self):
        self.stock(self.a, (36,1,100000))
        with patch.object(strategic_granary,'available',return_value=100000), \
                patch.object(fiscal,'commitments',return_value=(0,0)):
            for policy,qty in (('auto',87500),('reserve',75500),('sell',93500)):
                self.site['policy'] = policy
                self.assertEqual(grain.advice(self.s,self.a,1000,False),(qty,qty))
                self.assertEqual(grain.advice(self.s,self.a,1000,True),(63500,63500))

    def test_lean_sale_and_fresh_purchase_are_finite(self):
        from remake import operations, regional_hazards
        s = self.s
        c = self.a
        for key,row in self.data['cities'].items():
            if key!=c.id:
                row['policy'] = 'manual'
        c.gold = 10000
        market = grain_market.row(s,c.id)
        self.stock(c,(48,1,200000))
        grain_market.transfer(s,c.id,'buy',market['stock'],channel='household')
        acct = s.extension['taxation']['cities'][c.id]
        acct.update(hungry=0,debt=0)
        s.extension['food']['cities'][c.id]['meal']['missing']=0
        s.month = 4
        with patch.object(regional_hazards,'current',return_value={}), \
                patch.object(operations,'allowed',return_value=True), \
                patch.object(grain,'monthly_need',return_value=2000), \
                patch.object(facilities,'market_rate',return_value=5):
            grain.stabilize(self.game,s)
            self.assertGreater(self.site['sold'],0)
            self.assertEqual(c.grain+market['stock'],200000)
            self.assertGreater(c.gold,10000)
            self.assertEqual(self.site['market'][0][0],self.now-48)
            s.month = 9
            self.stock(c)
            grain_market.restock(self.game,s)
            market = grain_market.row(s,c.id)
            initial = market['stock']
            cash = c.gold
            grain.stabilize(self.game,s)
            self.assertGreater(self.site['bought'],0)
            self.assertEqual(c.grain+market['stock'],initial)
            self.assertLess(c.gold,cash)
            self.assertEqual(self.site['lots'][0][0],grain.month(s))

    def test_twelve_year_closed_store_matches_rolling_forecast(self):
        """Beyond the five-year wars, cross the seventh year without any resets."""
        from remake import regional_hazards
        s, city = self.s, self.a
        self.stock(city, (0,0,50000), (0,1,50000))
        seats = public_granary.headquarters(self.game, s)
        cap = public_granary.capacity(self.game, s, city, seats)
        with patch.object(regional_hazards, 'current', return_value={}):
            for year in range(12):
                start = city.grain
                prediction = grain.outlook(self.game,s,city,cap,{},False,start)
                self.assertEqual(prediction['oldest'],[self.now//12,self.now%12+1])
                for tick in range(12):
                    s.year,s.month = divmod(grain.month(s)+1,12)
                    s.month += 1
                    grain.age(self.game,s)
                self.assertEqual(start-city.grain,prediction['projected'])
                self.assertGreater(city.grain,0)
                self.assertLess(city.grain,start)
                self.assertEqual(grain.total(self.site['lots']),city.grain)
        self.assertEqual(len(self.site['lots']),2)
        self.assertGreater(self.site['lots'][0][2],self.site['lots'][1][2])

    def test_development_protects_new_arrivals_after_planning(self):
        from remake import city_development, command_books
        state, city = self.s, self.a
        state.phase = 'ai'
        budgets = {}
        for key, c in state.cities.items():
            if c.owner == city.owner:
                c.gold = 0
                budgets[key] = dict(wage_gold=7)
        self.assertGreater(command_books.remaining(state, city.owner),0)
        city.gold = 170
        original = payroll.monthly_due
        def posted(s, c):
            return dict(gold=57,grain=116) if c is city else original(s,c)
        with patch.object(payroll, 'monthly_due', side_effect=posted) as calls:
            city_development.auto_turn(self.game, state, city.owner, budgets=budgets, checked_unrest=True)
            self.assertEqual(sum(call.args[1] is city for call in calls.call_args_list),1)
        self.assertEqual(city.gold,170)

    def test_road_suppliers_share_permissions_but_refresh_after_diplomacy(self):
        from test_remake_transport_safety import start, find_offer
        from remake import grain_units, route_network, route_safety
        game, target = start('march')
        offer = find_offer(game,'march',target)
        self.assertIsNotNone(offer)
        before = game.export_save()
        with grain_units.using(game.state), patch.object(route_network,'denied',return_value={offer['road']}) as denied:
            planner = route_safety.Planner(game,game.state)
            kind, row = next((k,r) for k,r in planner.targets if k=='march' and r['id']==target)
            for _ in range(2):
                self.assertEqual(planner.offers(kind,row,automatic=False,source=offer['source']),[])
            self.assertEqual(denied.call_count,1)
            self.assertEqual(planner.blockers['transit'],2)
        self.assertEqual(find_offer(game,'march',target),offer)
        self.assertEqual(before,game.export_save())
