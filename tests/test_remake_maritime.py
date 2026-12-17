"""Map 2.11. Transfers, directional quotes and dated navigable water."""
from copy import deepcopy
from math import ceil
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import logistics_rules as supply, route_network
from remake.campaign import Campaign, Catalog
from remake.march_core import using_backend
from remake.route_hazards import evaluate_leg
from remake.restore_routes import departure_quote, pre_passage_leg


class MaritimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/234-02.json')
        cls.data = cls.catalog.data
        cls.routes = {r['id']: r for r in cls.data['travel_routes']}

    def test_new_connections_and_calendar(self):
        routes = [r for r in self.routes.values() if r.get('maritime')]
        self.assertEqual(len(routes), 31)
        self.assertEqual(sum(r['mode'] == 'sea' for r in routes), 22)
        for a, targets in {
            'jianan': ['wujun','danyang','kuaiji','liaodong','nanhai','hepu','jiaozhi'],
            'liaodong': ['lelang','daifang'], 'xiapi': ['liaodong','wujun'],
            'danyang': ['liaodong'], 'jinan': ['liaodong'], 'bohai': ['liaodong','liaoxi'],
        }.items():
            for b in targets:
                self.assertIn(f'{a}:{b}:sea', self.routes)
        for key, year in [('wei:qinghe',204),('hejian:zhangwu',206),('yan:yuyang',206)]:
            route = self.routes[key+':river']
            self.assertFalse(route_network.available(route, year-1, 12))
            self.assertTrue(route_network.available(route, year, 1))
        self.assertIn('langya:xiapi:river',self.routes)
        self.assertIn('xuantu:liaodong:river',self.routes)
        first = self.routes['danyang:liaodong:sea']['draw']
        second = self.routes['xiapi:liaodong:sea']['draw']
        sea = lambda parts: [p['points'] for p in parts if p['mode']=='sea']
        self.assertEqual(sea(first)[-4:],sea(second)[-4:])

    def test_each_transition_once_and_native_parity(self):
        # Keep the original per-trip embark charge separate from each transfer.
        for raw in self.routes.values():
            if not raw.get('maritime') and raw['id'] not in (
                    'qiao:xiapi:river', 'fengyi:hedong:pujin:land', 'liaodong:donglai:sea'):
                continue
            modes = [p['mode'] for p in raw['timing_geometry']['parts']]
            changes = sum(l != r for l,r in zip(modes,modes[1:]))
            self.assertEqual(raw['transfer_days'], changes)
            if raw['id'] == 'danyang:liaodong:sea':
                self.assertEqual(changes, 4)
            without = deepcopy(raw)
            fixed = without.pop('bridge_days') + without.pop('transfer_days')
            without['days'] -= fixed
            for a, b in ((raw['from'],raw['to']), (raw['to'],raw['from'])):
                for month in (1,4,7):
                    with self.subTest(route=raw['id'], origin=a, month=month):
                        with using_backend('python'):
                            q = evaluate_leg(self.data,raw,a,b,month)
                            original = evaluate_leg(self.data,without,a,b,month)
                        with using_backend('rust'):
                            self.assertEqual(evaluate_leg(self.data,raw,a,b,month),q)
                        self.assertEqual(q['days'],original['days']+changes+raw['bridge_days'])
                        parts = supply.leg_parts(q,self.data['travel_rules'])
                        self.assertEqual(sum(t for _, t in parts),q['days']*supply.DAY_TICKS)
                        if raw.get('inland_days'):
                            idx = int(raw['from'] != a)
                            river_ticks = sum(t for mode,t in parts if mode.startswith('river_'))
                            self.assertEqual(river_ticks,raw['inland_days'][idx]*supply.DAY_TICKS)

    def test_departure_and_save(self):
        for backend in ('python', 'rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = Campaign(self.catalog)
                game.command('new', dict(faction='wu', seed=2026), 0)
                a, b = 'danyang', 'jianan'
                quote = game._travel_path(game.state,a,b,'wu','sea')
                self.assertEqual(quote['routes'][0]['id'],'jianan:danyang:sea')
                self.assertEqual(quote['turns'],ceil(quote['days']/10))
                officer = next(i for i in game.state.cities[a].roster.officer_ids
                               if game.state.officers[i].troops > 0)
                game.command('transfer', dict(source=a, target=b, officers=[officer],
                                               route_mode='sea'),game.revision)
                march, = game.state.extension['travel']['marches']
                self.assertEqual(march['quote'],quote)
                saved = game.export_save()
                restored = Campaign(self.catalog)
                restored.load_save(saved,0)
                self.assertEqual(restored.export_save(),saved)

    def test_only_exact_predecessor_quotes_match(self):
        raw = self.routes['qiao:xiapi:river']
        current = evaluate_leg(self.data,raw,'xiapi','qiao',4)
        old = evaluate_leg(self.data,pre_passage_leg(raw),'xiapi','qiao',4)
        self.assertEqual(departure_quote(current, old),old)
        self.assertNotEqual(departure_quote(current, old),dict(old,days=old['days']+1))
        self.assertEqual(departure_quote(current, current),current)
        link = self.routes['danyang:liaodong:sea']
        self.assertEqual(pre_passage_leg(link),link)
