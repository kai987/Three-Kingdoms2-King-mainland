"""Calendar and shipping invariants of the inter-estuary chart."""
from itertools import combinations
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))

from remake.campaign import Campaign, Catalog
from remake import canals, route_hazards, route_network
from remake.estuary_data import PASSAGES
from remake.march_core import using_backend


class CanalNavigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/249-01.json')
        cls.data = cls.catalog.data

    def test_calendar(self):
        rows = {r['canal']:r for r in self.data['river_routes'] if r.get('canal')}
        self.assertEqual(len(canals.WORKS),14)
        self.assertEqual(canals.WORKS['pogang'].workers,30000)
        self.assertEqual(canals.WORKS['pogang'].opens,(246,6))
        for key,w in canals.WORKS.items():
            with self.subTest(key=key):
                self.assertEqual(w.gold*100,w.months*w.workers)
                if not w.course:
                    route = next(r for r in self.data['river_routes'] if r['id']==w.route+':river')
                    self.assertTrue(route_network.available(route,*w.start))
                    if key!='sui':
                        self.assertFalse(route_network.available(route,w.start[0]-1,12))
                    continue
                route = rows[key]
                year,m = w.opens
                last = (year,m-1) if m>1 else (year-1,12)
                self.assertFalse(route_network.available(route,*last))
                self.assertTrue(route_network.available(route,year,m))
                self.assertEqual(route['transfer_days'],2)
                self.assertIn(route,self.data['travel_routes'])

    def test_shared_estuaries(self):
        ports = 'xindu liaodong bohai zhangwu jinan xiapi danyang jianan nanhai jiaozhi'.split()
        rows = self.data['sea_routes']+[r for r in self.data['river_routes'] if r.get('canal')=='hai']
        pairs = [frozenset((r['from'],r['to'])) for r in rows]
        for pair in combinations(ports,2):
            self.assertEqual(pairs.count(frozenset(pair)),1,pair)
        self.assertEqual(len(PASSAGES),32)
        self.assertEqual(len({r['id'] for r in self.data['travel_routes']}),len(self.data['travel_routes']))
        for row,refs,via in PASSAGES:
            r = next(r for r in rows if r['id']==row['id'])
            self.assertEqual(len(refs),len(r['draw']))
            for x,y in zip(r['draw'],r['draw'][1:]):
                self.assertEqual(x['points'][-1],y['points'][0],r['id'])
            self.assertEqual(r['transfer_days'],sum(x['mode']!=y['mode'] for x,y in zip(r['draw'],r['draw'][1:])))
            self.assertEqual(via,self.data['transit_control'].get(r['id'],[])[2:])
        self.assertIn('leling', self.data['transit_control']['jinan:xiapi:sea'])
        self.assertNotIn('changli', self.data['transit_control']['jinan:xiapi:sea'])

    def test_dispatch_and_restore(self):
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = Campaign(self.catalog)
                game.command('new',dict(faction='wei',seed=2026),0)
                for a,b,mode,ident in [('jinan','xiapi','sea','jinan:xiapi:sea'),
                                      ('bohai','zhangwu','river','bohai:zhangwu:hai:river'),
                                      ('henan','chenliu','river','henan:chenliu:bian:river')]:
                    quote = game._travel_path(game.state,a,b,'wei',mode)
                    self.assertEqual([r['id'] for r in quote['routes']],[ident])
                officer = game.state.cities['henan'].roster.officer_ids[0]
                game.command('transfer',dict(source='henan',target='chenliu',officers=[officer],
                                             route_mode='river'),game.revision)
                march, = game.state.extension['travel']['marches']
                self.assertEqual(march['quote'],quote)
                restored = Campaign(self.catalog)
                restored.load_save(game.export_save(),0)
                self.assertEqual(restored.state.extension['travel']['marches'],[march])

    def test_directional_quotes(self):
        ids = {r['id'] for r,_,_ in PASSAGES}
        for row in self.data['travel_routes']:
            if row['id'] not in ids and not row.get('canal'):
                continue
            for month in (1,4,7):
                for a,b in ((row['from'],row['to']),(row['to'],row['from'])):
                    with self.subTest(route=row['id'],month=month,origin=a):
                        def quote():
                            return route_hazards.evaluate_leg(self.data,row,a,b,month)
                        with using_backend('python'):
                            expected = quote()
                        self.assertGreater(expected['days'],0)
                        self.assertEqual(quote(),expected)


if __name__=='__main__':
    unittest.main()
