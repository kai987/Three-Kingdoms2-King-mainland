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
        for month in range(184 * 12 + 1, 273 * 12):
            s.turn = 1 + 3 * (month - (184 * 12 + 1))
            s.year, offset = divmod(month, 12)
            s.month = offset + 1
            history.process(g, s)
            received = s.extension.get(history.RECEIPTS, {})
            self.assertEqual({k for k in EVENTS if received.get(k) == s.turn},
                             {k for k, w in EVENTS.items() if w.date == (s.year, s.month)})
        history.validate_state(g.catalog, s)

    def test_chronicles_are_one_shot_even_when_loaded_and_cost_nothing(self):
        self.assertEqual((len(EVENTS), len(PLANS), len(canals.WORKS)), (16, 18, 14))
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
        g = self.start()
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

    def test_invalid_saved_contracts(self):
        g = self.start()
        self.order(g)
        pool = g.state.extension[strategy.KEY]
        for update in [dict(start=0),dict(gold=0),dict(left=-1),dict(left=1),dict(left=True),
                       dict(used={'iron':4}),dict(left=0,finish=1,gain=24)]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                with patch.dict(pool[works.FIELD]['dujiang'], update):
                    strategy.validate(g, g.state)
