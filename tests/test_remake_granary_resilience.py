"""Real full-economy states with isolated exposures and one seeded coastal quake."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake.session import CampaignSession
from remake.errors import GameError
from remake import (command_books, facilities, food, granary_response as response, granary_safety as safety,
                    industry, market_pricing, public_granary, quake_losses, regional_hazards,
                    road_disasters, workforce)

OPTIONS = json.loads((ROOT/'docs/verification/granary-resilience/options.json').read_text())


def open_session(scenario='234-02', **params):
    ss = CampaignSession([ROOT/'game/data/campaigns'/f'{scenario}.json'], record_journal=False)
    ss.command('new', OPTIONS | dict(public_granary_version=2) | params, 0)
    return ss


class GranaryResilience(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = open_session()

    def setUp(self):
        self.game = self.session.game
        self.s = deepcopy(self.game.state)
        self.key = 'shujun'
        self.c = self.s.cities[self.key]
        self.c.grain = 100000
        self.s.extension['facilities']['cities'][self.key]['preparedness'] = 0
        self.pool = self.s.extension['public_granary']
        self.pool['levels'].pop(self.key, None)
        self.pool['safety'].pop(self.key, None)

    def test_24_bands_and_no_repeat(self):
        expected = dict(flood=[3000,8000,18000], fire=[5000,20000,45000], tsunami=[8000,20000,40000],
                        typhoon=[1000,4000,10000], hail=[0,500,2000], snow=[0,2000,6000],
                        drought=[0,0,0], locust=[0,0,0])
        for kind, rates in expected.items():
            for level, n in enumerate(rates):
                with self.subTest(kind=kind, level=level+1):
                    self.setUp()
                    rate = safety.RATES[kind][level]
                    self.assertEqual(safety.charge(self.s, self.c, kind, rate), n)
                    saved = deepcopy(self.s.extension)
                    self.assertEqual(safety.charge(self.s, self.c, kind, rate), 0)
                    self.assertEqual(saved, self.s.extension)
                    self.assertEqual(self.c.grain, 100000-n)

    def test_drought_changes_purchase_price_and_crop_not_stock(self):
        s, c = self.s, self.c
        old = market_pricing.snapshot(self.game, s, c.id)
        regional_hazards.current(s)[c.id] = {'drought': 3}
        receipt = facilities.apply_water_loss(self.game, s, c, 'drought', severity=3)
        self.assertEqual((c.grain, receipt['grain']), (100000, 0))
        self.assertEqual(safety.site(s, c.id), {})
        self.assertGreater(market_pricing.snapshot(self.game, s, c.id)['buy'], old['buy'])
        self.assertEqual(regional_hazards.crop_loss(s, c.id, 'drought', s.turn, s.month, True, 3), 40)

    def test_shock_secondary_and_water_credit(self):
        for degree, secondary, expected in ((6,'none',500),(7,'none',3000),(8,'none',9000),
                (9,'none',20000),(9,'landslide',21000),(9,'debris_flow',22500),(9,'flood',24000),(9,'fire',26000)):
            self.setUp()
            report = dict(event='test', towns=[[self.key, degree]])
            with patch.object(quake_losses, 'secondary', return_value=secondary):
                quake_losses.apply(self.game, self.s, report)
            self.assertEqual(100000-self.c.grain, expected)
        self.setUp()
        pay = facilities.apply_water_loss(self.game, self.s, self.c, 'flood', severity=3)
        self.assertEqual(pay['grain'], 18000)
        report = dict(event='test', towns=[[self.key, 9]])
        with patch.object(quake_losses, 'secondary', return_value='fire'):
            quake_losses.apply(self.game, self.s, report)
        self.assertEqual(report['losses'][0]['grain_loss'], 8000)
        self.assertEqual(safety.charge(self.s,self.c,'tsunami',4000),14000)
        self.assertEqual(self.c.grain,60000)
        self.assertEqual(safety.site(self.s,self.key)['durability'],60)
        self.s.turn += 1
        self.assertEqual(safety.charge(self.s,self.c,'fire',2000),14400)

    def test_coastal_quake_clock_once_and_load_replay(self):
        ss = open_session('190-01', seed=94730)
        s = ss.game.state
        rows = s.extension['events']['items']
        quake = next(e['details']['losses'][0] for e in rows if e['kind']=='earthquake')
        cascade = next(e['details'] for e in rows if e['kind']=='quake_damage' and e['city_ids']==['yizhou'])
        self.assertEqual((quake['grain_loss'], cascade['loss']['grain']), (99,3897))
        self.assertEqual(safety.site(s,'yizhou')['last']['loss']['grain'],3996)
        save = ss.export_save(compact=True)
        with patch.object(safety,'settle',wraps=safety.settle) as step:
            road_disasters.settle(ss.game,s,())
            self.assertEqual(step.call_count,0)
            ss.load_save(save,ss.revision)
            self.assertEqual(save,ss.export_save(compact=True))
            self.assertEqual(step.call_count,0)
            ss.command('observe_turn',{},ss.revision)
            self.assertEqual(step.call_count,1)

    def test_inventory_fifo_and_protected_animals(self):
        s, key = self.s, self.key
        p = s.extension['food']['cities'][key]
        p.update(herd=140, protected=40, lots=[])
        for kind in food.KINDS:
            for method, n, days in [('fresh',50,1),('brine',60,5),('dry',40,3)]:
                food.add(p, kind, n, method, s.turn+days)
        town = industry.pool(s)['towns'][key]
        town.update(stock=dict(well_salt=12, timber=12, silk=12, iron=12), arms=dict(bow=12))
        safety.charge(s,self.c,'tsunami',4000)
        loss = safety.site(s,key)['last']['loss']
        self.assertEqual((loss['meat'],loss['fish'],loss['livestock']), (34,44,34))
        self.assertEqual(sum(q['n'] for q in p['lots'] if q['method']=='fresh'),100)
        self.assertEqual(sum(q['n'] for q in p['lots'] if q['method']=='dry'),6)
        self.assertEqual((p['herd'],p['protected']), (106,40))
        for g, item in [('salt','well_salt'),('timber','timber'),('iron','iron'),('cloth','silk')]:
            self.assertEqual(town['stock'][item]+loss[g],12)
        self.assertEqual(town['arms']['bow']+loss['weapons'],12)
        self.assertGreater(loss['cloth'],loss['iron'])
        before = deepcopy(s.extension)
        safety.charge(s,self.c,'tsunami',4000)
        self.assertEqual(before,s.extension)

    def test_repair_takes_material_cash_workers_book_salvages_only_once(self):
        s, city = self.s, self.c
        s.player = city.owner
        p = industry.pool(s)
        stock = p['towns'][city.id]['stock']
        stock['timber'] = 3
        base = public_granary.capacity(self.game,s,city)
        safety.charge(s,city,'snow',600)
        self.assertEqual(public_granary.capacity(self.game,s,city),base*94//100)
        choices = facilities.view(self.game,s)['cities'][city.id]['eligible_actors']
        def work(i=0):
            return facilities.expand_granary(self.game,s,dict(city=city.id,actor=choices[i],work='repair'),city.owner)
        free = lambda: workforce.free(s,p,city.id,workforce.index(s,p))
        hands, coins, books = free(), city.gold, command_books.remaining(s,city.owner)
        number = stock.pop('timber')
        stock.pop('tools',None)
        with self.assertRaises(GameError):
            work()
        self.assertEqual(city.gold,coins)
        stock['timber'] = number
        work()
        self.assertEqual((stock['timber'],free(),city.gold), (number-1,hands-25,coins-32))
        self.assertEqual(command_books.remaining(s,city.owner),books-1)
        self.assertEqual((city.grain,public_granary.capacity(self.game,s,city)),(94600,base))
        with self.assertRaises(GameError):
            work(1)
        self.assertEqual(city.grain,94600)
        self.assertTrue(safety.service(s,city.id)['busy'])
        s.turn += 1
        self.assertEqual(free(),hands)

    def test_fire_dryness_siege_arson_and_embers(self):
        s, key = self.s, self.key
        weather = {key:{}}
        base = safety.fire_risks(self.game,s,weather)[0][key]
        weather[key]['drought']=2
        dry = safety.fire_risks(self.game,s,weather)[0][key]
        self.assertGreater(dry,base)
        s.extension['travel']['marches'].append(dict(kind='attack',target=key))
        self.assertGreater(safety.fire_risks(self.game,s,weather)[0][key],dry)
        def force(seed,turn,reason,city,*args,limit=100):
            return 0 if city==key and reason in ('siege-arson','city-embers') else limit-1
        with patch.object(regional_hazards,'roll',side_effect=force):
            safety.settle(self.game,s)
            self.assertEqual(self.c.grain,55000)
            self.assertIn('arson',safety.site(s,key)['last']['causes'])
            s.extension['travel']['marches'].pop()
            s.turn += 1
            safety.settle(self.game,s)
            self.assertIn('spread',safety.site(s,key)['last']['causes'])
            self.assertLess(self.c.grain,55000)

    def test_ai_repair_priority_and_queue_guard(self):
        s = self.s
        s.phase='ai'
        safety.charge(s,self.c,'snow',600)
        with patch.object(response,'_transfer',wraps=response._transfer) as offers:
            response.run_ai(self.game,s)
            count = offers.call_count
            self.assertGreater(count,0)
            self.assertEqual(safety.site(s,self.key)['durability'],100)
            self.assertEqual(safety.site(s,self.key)['last']['rescued'],600)
            response.run_ai(self.game,s)
            self.assertEqual(offers.call_count,count)

    def test_actual_emergency_and_dispersal_convoys(self):
        for emergency in (True,False):
            self.setUp()
            s, city = self.s, self.c
            s.phase = 'ai'
            seats=public_granary.headquarters(self.game,s)
            city.grain=public_granary.capacity(self.game,s,city,seats)
            start=city.grain
            target=s.cities['hanzhong']
            target.grain=0
            risk = {city.id:2,target.id:50} if emergency else {city.id:30,target.id:2}
            self.assertTrue(response._transfer(self.game,s,[city,target],dict(shujun=10000,hanzhong=10000),
                                                risk,seats,'shu'))
            convoy, = s.extension['logistics']['convoys']
            self.assertEqual((convoy['source'],convoy['target'],target.grain), ('shujun','hanzhong',0))
            self.assertTrue(convoy['officers'])
            self.assertGreater(convoy['cargo']['grain'],0)
            self.assertGreaterEqual(start-city.grain,convoy['cargo']['grain'])
            self.assertGreaterEqual(city.grain,20000)

    def test_save_guard_and_bulk_view(self):
        s = self.s
        with patch.object(workforce,'index',wraps=workforce.index) as batch, \
                patch.object(safety,'fire_risks',wraps=safety.fire_risks) as risks:
            facilities.view(self.game,s)
            self.assertEqual((batch.call_count,risks.call_count),(1,1))
        safety.record(s,self.key)['durability'] = 101
        with self.assertRaises(ValueError):
            public_granary.validate(self.game,s)

    def test_repeated_read_and_fortification_affect_later_weather_not_rng(self):
        ss = open_session(faction='shu')
        s = ss.game.state
        k = self.key
        city = s.cities[k]
        actor = facilities.view(ss.game, s)['cities'][k]['eligible_actors'][0]
        eligible = dict(city=k, actor=actor, work='fortify')
        before = city.gold
        ss.command('expand_granary', eligible, ss.revision)
        self.assertEqual(ss.game.state.cities[k].gold, before-100)
        original = ss.export_save(compact=True)
        with self.assertRaises(GameError):
            ss.command('expand_granary', eligible, ss.revision)
        ss.view()
        ss.load_save(original, ss.revision)
        self.assertEqual(original, ss.export_save(compact=True))
        s = ss.game.state
        s.cities[k].grain = 100000
        s.extension['facilities']['cities'][k]['preparedness'] = 0
        self.assertEqual(safety.charge(s,s.cities[k],'typhoon',1000),8500)
        self.assertEqual(safety.site(s,k)['last']['saved'],1500)

    def test_weather_pass_and_fire_without_hostilities(self):
        s = self.s
        key = self.key
        weather = regional_hazards.current(s)
        weather[key] = dict(typhoon=2, snow=3, hail=3)
        old = deepcopy(s.rng)
        calls = set()
        def calm(seed,turn,reason,city,*args,limit=100):
            if city==key and reason=='city-fire':
                if city in calls:
                    return 0
                calls.add(city)
            return limit-1 if reason!='fire-size' else 0
        with patch.object(regional_hazards,'roll',side_effect=calm):
            safety.settle(self.game,s)
            self.assertEqual(self.c.grain,94000)
            self.assertEqual(safety.site(s,key)['last']['wear'],6)
            self.assertEqual(set(safety.site(s,key)['last']['causes']),{'typhoon','snow','hail'})
            weather[key] = {}
            s.turn += 1
            safety.settle(self.game,s)
            self.assertEqual(safety.site(s,key)['last']['causes'],{'fire':500})
        self.assertEqual(s.rng,old)

    def test_v1_receipt_and_save_are_unchanged(self):
        ss = open_session(public_granary_version=1)
        save = ss.export_save(compact=True)
        ss.load_save(save, ss.revision)
        self.assertEqual(save, ss.export_save(compact=True))
        s = ss.game.state
        self.assertNotIn('safety',s.extension['public_granary'])
        c = s.cities[self.key]
        s.extension['facilities']['cities'][c.id]['preparedness']=0
        c.grain = 100000
        self.assertEqual(facilities.apply_water_loss(ss.game,s,c,'drought',severity=3)['grain'],10000)

    def test_sourcing_local_timber_spends_book_and_cash_before_repair(self):
        s, c = self.s, self.c
        s.phase = 'ai'
        p = industry.pool(s)
        location = p['towns'][c.id]
        location['stock'].pop('timber')
        safety.charge(s, c, 'snow', 600)
        cash, books = c.gold, command_books.remaining(s, c.owner)
        response._source_repairs(self.game, s, {c.owner: [(c, 100)]}, workforce.index(s, p))
        self.assertEqual(industry.stock(location, 'timber'), 1)
        self.assertEqual((cash-c.gold, books-command_books.remaining(s, c.owner)), (7, 1))
        self.assertEqual(safety.site(s, c.id)['durability'], 94)
        self.assertFalse(p['orders'])

    def test_in_transit_wood_is_not_spendable_or_ordered_twice(self):
        s = self.s
        s.phase = 'ai'
        c = s.cities['henan']
        p = industry.pool(s)
        for location in p['towns'].values():
            for good in ('timber', 'tools'):
                location['stock'].pop(good, None)
        p['towns']['fengyi']['stock']['timber'] = 3
        safety.charge(s, c, 'snow', 600)
        cash, books = c.gold, command_books.remaining(s, c.owner)
        batch = workforce.index(s, p)
        for _ in range(2):
            response._source_repairs(self.game, s, {c.owner: [(c, 100)]}, batch)
        order, = p['orders']
        leg, = order['cargo']
        self.assertEqual((order['source'], order['target'], leg['good']), ('fengyi', 'henan', 'timber'))
        self.assertEqual(len(leg['legs']), 2)
        self.assertEqual((cash-c.gold, books-command_books.remaining(s, c.owner)), (leg['fee'], 1))
        self.assertEqual(industry.stock(p['towns']['fengyi'], 'timber'), 2)
        self.assertFalse(safety.service(s, c.id)['available'])
        self.assertEqual(batch.field['fengyi'], workforce.index(s, p).field['fengyi'])

    def test_repair_quotes_share_the_live_route_graph_until_the_next_action(self):
        from remake import cattle_routes, diplomacy, merchandise

        s = self.s
        s.phase = 'ai'
        c = s.cities['henan']
        p = industry.pool(s)
        for town in p['towns'].values():
            for good in ('timber', 'tools'):
                town['stock'].pop(good, None)
        stock = p['towns']['fengyi']['stock']
        stock.update(timber=3, tools=3)
        with patch.object(merchandise, 'quotes', wraps=merchandise.quotes) as quote, \
                patch.object(diplomacy, 'active_conflicts', wraps=diplomacy.active_conflicts) as build:
            def order():
                response._source_repairs(self.game, s, {c.owner: [(c, 100)]}, workforce.index(s, p))

            order()
            self.assertGreaterEqual(quote.call_count, 2)
            self.assertEqual(build.call_count, 1)
            self.assertEqual(len(p['orders']), 1)
            order()
            self.assertEqual(build.call_count, 1)  # incoming cargo blocks another order
            self.assertEqual(len(p['orders']), 1)
            self.assertEqual(sum(stock[g] for g in ('timber', 'tools')), 5)
            # Next inquiry must reevaluate closures and ownership in this same turn.
            cattle_routes.network(self.game, s, c.owner)
            self.assertEqual(build.call_count, 2)
