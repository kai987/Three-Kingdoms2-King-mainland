"""The historical chronicle is free. Only a funded order can create shifts."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import (canals, city_development, command_books, historical_campaigns as history,
                    industry, military_map, public_granary, public_works as works, strategy,
                    transport_capacity, workforce)
from remake.works_catalog import EVENTS, PLANS
from remake import city_economy, farmland, linked_weather, regional_hazards, events
from remake.campaign import Campaign, Catalog
from remake.errors import GameError
from remake.march_core import using_backend
sys.path.insert(0, str(ROOT / "tests"))
import test_remake_historical_campaigns as campaigns


class Headless(Campaign):
    def view(self):
        return dict(revision=self.revision)


class PublicWorks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/234-02.json')

    def setUp(self):
        self.enterContext(using_backend('python'))

    def start(self, player='shu', *, modern=False):
        g = Headless(self.catalog)
        opts = dict(agriculture=5, cattle_freight=True) if modern else {}
        g.command('new', dict(faction=player, seed=2026, **opts), 0)
        if modern:
            industry.enable(g, g.state, 8)
        return g

    def row(self, g, key):
        return next(r for r in works.view(g, g.state) if r['key'] == key)

    def order(self, g, key='dujiang', **kwargs):
        payload = dict(action='public_work', city=PLANS[key].city, project=key)
        g.command('strategy', payload | kwargs, g.revision)

    def reload(self, g):
        other = Headless(g.catalog)
        other.load_save(g.export_save(compact=True), 0)
        self.assertEqual(g.export_save(), other.export_save())
        return other

    def test_calendar_from_184_announces_only_in_the_proposal_month(self):
        g = Headless(Catalog(ROOT/'game/data/campaigns/184-02.json'))
        g.command('new', dict(faction='observer', seed=2026), 0)
        s = g.state
        self.assertEqual(PLANS['xiling'].city, 'yiling')
        # Isolate the chronology from warfare and population changes.
        for month in range(184 * 12 + 1, 305 * 12):
            s.turn = 1 + 3 * (month - (184 * 12 + 1))
            s.year, offset = divmod(month, 12)
            s.month = offset + 1
            history.process(g, s)
            received = s.extension.get(history.RECEIPTS, {})
            self.assertEqual({k for k in EVENTS if received.get(k) == s.turn},
                             {k for k, w in EVENTS.items() if w.date == (s.year, s.month)})
        history.validate_state(g.catalog, s)

    def test_chronicles_are_one_shot_even_when_loaded_and_cost_nothing(self):
        self.assertEqual((len(EVENTS), len(PLANS), len(canals.WORKS)), (28, 40, 14))
        self.assertFalse(set(EVENTS).intersection(canals.kind(k) for k in canals.WORKS))
        g = self.start()
        s = g.state
        before = [(c.gold, c.grain) for c in s.cities.values()], s.rng.draws
        date = (234, 2)
        for kind, w in EVENTS.items():
            self.assertEqual(history.RULES[kind], (w.date, w.date, (), ()))
            self.assertIn(w.city, s.cities)
        with patch.dict(history.RULES, {k: (date, date, (), ()) for k in EVENTS}):
            history.process(g, s)
            history.process(g, s)
            self.assertEqual(before, ([(c.gold, c.grain) for c in s.cities.values()], s.rng.draws))
            self.assertFalse(works.records(s))
            other = self.reload(g)
            history.process(other, other.state)
            for k, w in EVENTS.items():
                event, = [e for e in other.state.extension['events']['items'] if e['kind'] == k]
                self.assertEqual((event['city_ids'], event['audience']), ([w.city], 'world'))

    def test_reject_future_foreign_wrong_city_replayed_and_tampered_orders(self):
        g = self.start()
        for key, extra in [('hefei', {}), ('dujiang', dict(city='hanzhong')), ('dujiang', dict(gold=0))]:
            before = g.export_save()
            with self.assertRaises(GameError):
                self.order(g, key, **extra)
            self.assertEqual(g.export_save(), before)
        self.order(g, 'baoxie')
        for key in ('baoxie', 'ziwu', 'tangluo'):
            with self.assertRaises(GameError):
                self.order(g, key)
        w = self.start('wei')
        self.assertEqual(self.row(w, 'luoyang')['phase'], 'future')
        with self.assertRaises(GameError):
            self.order(w, 'luoyang')
        with patch.dict(g.catalog.data['main_scenario'], group='if'):
            self.assertEqual(works.view(g, g.state), [])
            with self.assertRaises(GameError):
                self.order(g)

    def test_reserves_block_orders_without_consuming_a_book(self):
        g = self.start()
        s = g.state
        c = s.cities['shujun']
        before = command_books.remaining(s, s.player)
        proposal = self.row(g, 'dujiang')
        c.gold = proposal['keepGold'] + proposal['gold'] - 1
        with self.assertRaises(GameError):
            self.order(g)
        c.gold += 1
        with patch.object(transport_capacity, 'current_grain', return_value=proposal['grain']+proposal['keepGrain']-1):
            self.assertEqual(self.row(g, 'dujiang')['blocks'], ['grain'])
            with self.assertRaises(GameError):
                self.order(g)
        self.assertEqual(command_books.remaining(g.state, s.player), before)

    def test_warehouse_count_reread_and_release_once(self):
        g = self.start(modern=True)
        s = g.state
        original = g.export_save()
        with patch.object(workforce, 'index', wraps=workforce.index) as ix:
            quote = self.row(g, 'dujiang')
            self.assertEqual(ix.call_count, 1)
        self.assertEqual(g.export_save(), original)
        self.assertEqual((quote['gold'], quote['used']['timber']), (98, 3))
        self.assertEqual(quote['gold'] + 17*3, 149)
        gold, grain = s.cities['shujun'].gold, s.cities['shujun'].grain
        books = command_books.remaining(s, s.player)
        self.order(g)
        s = g.state
        town = industry.pool(s)['towns']['shujun']
        self.assertEqual((town['consumed']['timber'], industry.stock(town, 'timber')), (3, 0))
        self.assertEqual((gold-s.cities['shujun'].gold, grain-s.cities['shujun'].grain), (98, 540))
        self.assertEqual(books-command_books.remaining(s, s.player), 1)
        row = workforce.view(s)['shujun']
        self.assertEqual(row['jobs']['construction'], 1200)
        self.assertEqual(row['other']+row['free']+sum(row['jobs'].values()), row['population'])
        self.reload(g)
        initial = s.extension['city_development']['cities']['shujun']['land']
        for turn in range(1, 11):
            s.turn = turn
            strategy.settle(g, s)
            strategy.settle(g, s)
            self.assertEqual(works.records(s)['dujiang']['left'], max(0, 9-turn)*1200)
            self.assertEqual(s.extension['city_development']['cities']['shujun']['land'],
                             initial + (24 if turn >= 9 else 0))
        self.assertNotIn('construction', workforce.view(s)['shujun']['jobs'])
        self.assertEqual(sum(r['kind']=='public_complete' for r in s.extension[strategy.KEY]['reports']), 1)

    def test_real_turn_roundtrip_occupation_and_finishing(self):
        g = Headless(self.catalog)
        g.command('new', dict(faction='shu', seed=2026, disaster_rules_version=13), 0)
        before = g.export_save()
        council = military_map.snapshot(g, g.state, g.revision)['council']
        self.assertEqual(council['construction'], works.view(g, g.state))
        self.assertEqual(g.export_save(), before)
        self.assertEqual((self.row(g, 'dujiang')['gold'], self.row(g, 'dujiang')['turns']), (149, 9))
        self.order(g)
        s = g.state
        pop = s.extension['city_development']['cities']['shujun']['population']
        self.assertEqual(city_development.field_workers(g, s, 'shujun', pop, 1)[0],
                         city_development.economy_rules.effective_population(pop, 1)-1200)
        for i in range(9):
            for kind in ('end_turn', 'ai', 'arrivals'):
                if kind == 'end_turn' or g.state.phase == kind:
                    g.command(kind, {'turn':g.state.turn} if kind == 'ai' else {}, g.revision)
            campaigns.HistoricalCampaignTests().finish_pending_battles(g)
            if i == 3:
                g = self.reload(g)
            self.assertEqual(works.records(g.state)['dujiang']['left'], (8-i)*1200)
        self.assertEqual(self.row(self.reload(g), 'dujiang')['phase'], 'complete')
        event, = [e for e in g.state.extension['events']['items'] if e['kind']=='work_completed']
        self.assertEqual(event['details'], dict(project='dujiang', gain=24))
        with patch.dict(event['details'], project='jiuli'):
            with self.assertRaises(ValueError):
                events.validate(g, g.state)
        with self.assertRaises(GameError):
            self.order(g)

    def test_depopulation_neutrality_and_transfer_preserve_progress(self):
        g = self.start()
        self.order(g)
        s = g.state
        c = s.cities['shujun']
        s.extension['city_development']['cities'][c.id]['population'] = 5000
        cost = (c.gold, c.grain)
        for turn, owner, done in [(1,'shu',500), (2,'neutral',500), (3,'wei',1000)]:
            s.turn, c.owner = turn, owner
            strategy.settle(g, s)
            self.assertEqual(works.records(s)['dujiang']['left'], 10800-done)
            self.assertEqual((c.gold, c.grain), cost)

    def test_roads_apply_to_departures_not_older_convoys(self):
        g = self.start()
        self.order(g, 'baoxie')
        s = g.state
        def capacity(a, b, turn):
            route = {'mode':'land','id':a+':'+b+':land','from':a,'to':b,'terrain':'mountain',
                     'distance_km':360,'days':12}
            return transport_capacity.physical(g, s, dict(routes=[route]), departure=turn)['bottleneck']['percent']
        for s.turn in range(1, 13):
            strategy.settle(g, s)
        self.assertEqual(capacity('hanzhong','fufeng',12), 80)
        self.assertEqual(capacity('hanzhong','fufeng',13), 90)
        self.assertEqual(capacity('fufeng','hanzhong',13), 90)
        self.assertEqual(capacity('hanzhong','jingzhao',13), 80)
        self.assertEqual(capacity('hanzhong','wudu',13), 80)

    def test_gate_bonus_and_store_capacity(self):
        g = self.start('wei')
        public_granary.configure(g, g.state, 1)
        self.order(g, 'bingjing')
        self.order(g, 'hefei')
        s = g.state
        home = s.cities['wei']
        old = public_granary.capacity(g, s, home)
        for s.turn in range(1, 37):
            strategy.settle(g, s)
        self.assertEqual(public_granary.capacity(g, s, home), old*105//100)
        self.assertEqual(public_granary.quote(g, s, home)['capacity'], old*105//100)
        self.assertEqual(works.benefit(s, 'hefei', 'fort'), 8)

    def test_ai_uses_existing_budget_and_observer_rules(self):
        g = self.start('observer', modern=True)
        s = g.state
        home = s.cities['hanzhong']
        batch = workforce.index(s, industry.pool(s))
        self.assertFalse(works.commission(g, s, home, batch, home.gold, home.grain))
        home.gold = 10000
        self.assertTrue(works.commission(g, s, home, batch, 500, 2500))
        self.assertFalse(works.commission(g, s, home, batch, 500, 2500))
        strategy.settle(g, s)
        self.assertEqual(works.records(s)['baoxie']['left'], 11*2600)

    def test_every_contract_charges_and_finishes_once_at_full_staff(self):
        g = self.start('wei')
        for key, plan in PLANS.items():
            with self.subTest(project=key):
                s = deepcopy(g.state)
                s.year, s.month = plan.date
                city = s.cities[plan.city]
                city.owner, city.gold, city.grain = 'wei', 10000, 80000
                metrics = s.extension['city_development']['cities'][plan.city]
                metrics.update(population=200000, governance=50, land=280)
                works.order(g, s, city, dict(action='public_work', city=plan.city, project=key))
                duration = 3 * plan.months
                for s.turn in range(1, duration + 2):
                    strategy.settle(g, s)
                    strategy.settle(g, s)
                    job = works.records(s)[key]
                    self.assertEqual(job['left'], max(0, duration-s.turn) * plan.crew)
                self.assertEqual((job['finish'], job['gain']), (duration, plan.gain))
                supplies = 17*plan.timber + 21*plan.iron + 12*plan.tools
                self.assertEqual(10000-city.gold, supplies + (plan.crew*plan.months+99)//100)
                self.assertEqual(80000-city.grain, (plan.crew*duration+19)//20)
                reports = s.extension[strategy.KEY]['reports']
                self.assertEqual(sum(r['kind']=='public_complete' for r in reports), 1)
                done, = [e for e in s.extension['events']['items'] if e['kind']=='work_completed']
                self.assertEqual(done['details'], dict(project=key, gain=plan.gain))

    def test_capped_farms_and_dated_protection(self):
        for seat, project, boost, flood, drought in (
                ('shu', 'dujiang', 8, 25, 30), ('wei', 'chengguo', 10, 0, 20)):
            g = Headless(self.catalog)
            g.command('new', dict(faction=seat, seed=2026, farmland=True, disaster_rules_version=13), 0)
            s, plan = g.state, PLANS[project]
            key = plan.city
            row = s.extension['city_development']['cities'][key]
            row['land'] = farmland.limit(g, key)
            def output():
                return (city_development.adjust_income(g, s, key, dict(grain=1000), town=1)['grain'],
                        farmland.details(g, s, key, row, 1, 9999999))
            old, before = output()
            basis = city_economy.production_basis(g, s, key, row, 1)
            self.assertEqual(self.row(g, project)['gain'], 0)
            self.order(g, project)
            s = g.state
            row = s.extension['city_development']['cities'][key]
            duration = plan.months * 3
            for s.turn in range(1, duration+1):
                self.assertFalse(works.crop_bonus(s, key))
                strategy.settle(g, s)
                strategy.settle(g, s)
            self.assertFalse(works.protections(s, duration))
            protection = works.protections(s, duration+1)
            self.assertEqual(protection, {key:dict(flood=flood, drought=drought)})
            self.assertEqual(works.crop_bonus(s, key), boost)
            self.assertNotEqual(basis, city_economy.production_basis(g, s, key, row, 1))
            new, after = output()
            self.assertAlmostEqual(new, old*(1+boost/100), delta=3)
            self.assertAlmostEqual(after['yield_per_km2'], before['yield_per_km2']*(1+boost/100), delta=.002)
            self.assertGreater(after['peak'], before['peak'])
            self.assertEqual(after['pastoral_yield'], before['pastoral_yield'])
            self.assertEqual(row['land'], farmland.limit(g, key))
            self.assertEqual(works.crop_bonus(s, 'hefei'), 0)
            # Sweep all possible protection draws at the same extreme rainfall.
            start = s.rng.draws
            for rain, kind in ((0, 'flood'), (999, 'drought')):
                affected = 0
                for sample in range(100):
                    data = regional_hazards.empty()
                    def draw(label, *args, limit=100):
                        return {'rain-band':2, 'irrigation':sample}.get(label, rain)
                    for turn in range(1, 4):
                        hits = {}
                        linked_weather.water(g.catalog, data, (234,7,1), turn, {key,'hefei'},
                                             hits, draw, protection=protection)
                    self.assertEqual(hits['hefei'][kind], 3)
                    affected += kind in hits.get(key, {})
                self.assertEqual(affected, 100-protection[key][kind])
            self.assertEqual(s.rng.draws, start)
            job = works.records(s)[project]
            del job['water_since']
            self.assertFalse(works.protections(s, duration))
            s.turn += 1
            strategy.settle(g, s)
            self.assertFalse(works.protections(s, duration+1))
            self.assertEqual(works.protections(s, duration+2), protection)

    def test_legacy_water_defense_preserves_rng_and_monthly_gate(self):
        from remake import facilities
        g = self.start()
        self.order(g)
        s = g.state
        for s.turn in range(1, 10):
            strategy.settle(g, s)
        s.turn = 10
        for month, kind, cutoff in ((6, 'flood', 25), (9, 'drought', 30)):
            s.month = month
            for draw, expected in ((cutoff-1, 0), (cutoff, 1)):
                trial = deepcopy(s)
                with patch.dict(g.catalog.data, facility_disaster_cities={kind:['shujun']}), \
                     patch.object(type(trial.rng), 'next', return_value=0) as random, \
                     patch.object(regional_hazards, 'roll', return_value=draw) as resist, \
                     patch.object(facilities, 'apply_water_loss') as charge:
                    facilities.month_rollover(g, trial)
                    facilities.month_rollover(g, trial)
                    self.assertEqual((random.call_count, resist.call_count, charge.call_count), (1,1,expected))

    def test_observer_sees_completion_once(self):
        g = self.start('observer')
        s = g.state
        home = s.cities['shujun']
        plan = PLANS['dujiang']
        offer = works.quote(g, s, home, 'dujiang', plan.crew, works.supplies(s, home))
        works.start(s, home, 'dujiang', offer, None)
        for s.turn in range(1, 11):
            strategy.settle(g, s)
            strategy.settle(g, s)
        done, = [e for e in s.extension['events']['items'] if e['kind']=='work_completed']
        self.assertEqual((done['factions'],done['city_ids'],done['turn']), (['shu'],['shujun'],9))

    def test_taichu_checks_the_actual_shipping_corridor(self):
        g = self.start('wu')
        s = g.state
        s.year, s.month = 247, 3
        city = s.cities['danyang']
        full = self.row(g, 'taichu')
        self.assertEqual(full['reused'], 0)
        for key in ('hefei', 'xindu'):
            s.cities[key].owner = 'wu'
        offer = self.row(g, 'taichu')
        self.assertEqual(offer['reused'], 10)
        self.assertEqual(full['gold']-offer['gold'], 170)
        with patch('remake.route_network.denied', return_value={'qichun:lujiang:river'}):
            self.assertEqual(self.row(g, 'taichu')['gold'], full['gold'])
        with patch.object(s.cities['wuchang'], 'owner', 'wei'):
            self.assertEqual(self.row(g, 'taichu')['reused'], 0)
        old = city.gold
        works.order(g, s, city, dict(action='public_work',city=city.id,project='taichu'))
        self.assertEqual(old-city.gold, offer['gold'])
        self.assertEqual(works.records(s)['taichu']['reused'], 10)

    def test_real_river_capacity_includes_landings_but_not_parallel_roads(self):
        for seat, key, a, b, gain in (('shu','jiangroute','bajun','fuling',15),
                                       ('wu','chishan','danyang','wujun',5)):
            g = self.start(seat)
            s = g.state
            s.year, s.month = 247, 3
            for city in ('guangling', 'hefei', 'xindu'):
                s.cities[city].owner = 'wu'
            plan = PLANS[key]
            works.order(g, s, s.cities[plan.city], dict(action='public_work',city=plan.city,project=key))
            for s.turn in range(1, 3*plan.months+1):
                strategy.settle(g, s)
            for source, target in ((a,b),(b,a)):
                quote = g._python_travel_path(s,source,target,seat,'river')
                def percent(turn):
                    return transport_capacity.physical(g,s,quote,departure=turn)['bottleneck']['percent']
                self.assertEqual(percent(s.turn), 100)
                self.assertEqual(percent(s.turn+1), 100+gain)
                self.assertEqual(works.road_bonus(s,source,target,s.turn+1),0)
                self.assertEqual(works.river_bonus(s,'danyang:wujun:river',s.turn+1),0)

    def test_invalid_saved_contracts(self):
        g = self.start()
        self.order(g)
        pool = g.state.extension[strategy.KEY]
        for update in [dict(start=0),dict(gold=0),dict(left=-1),dict(left=1),dict(left=True),
                       dict(used={'iron':4}),dict(left=0,finish=1,gain=24)]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                with patch.dict(pool[works.FIELD]['dujiang'], update):
                    strategy.validate(g, g.state)
