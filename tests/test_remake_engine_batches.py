"""Pure quotations can be shared. Mutable command results must stay private."""
from fractions import Fraction
from math import ceil
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))

from remake import agriculture, ai_core, cattle_routes as roads, merchandise, terrain_march


class EngineBatches(TestCase):
    def test_monthly_quotes_are_private_and_invalidated(self):
        data = {'travel_rules': {'speed': 12}, 'city_coordinates': {'a': [1, 2]}}
        road = {'from': 'a', 'to': 'b', 'segments': [9]}
        batch = dict(catalog=data, road_book={})

        def quote(month):
            dated = {}
            ai_core.price_roads(batch, [road], month, dated)
            return dated[id(road)]

        def price(operation, *, data, routes, both_directions_month):
            self.assertEqual(operation, 'restore_route_legs')
            return [{'days': routes[0]['segments'][0], 'hazard': {'month': both_directions_month}}, None]

        with patch.object(ai_core, 'invoke', side_effect=price) as native:
            result = quote(5)
            result['a']['hazard']['month'] = 9
            self.assertEqual(quote(5)['a']['hazard']['month'], 5)
            self.assertIsNone(quote(5)['b'])
            self.assertEqual(native.call_count, 1)
            road['segments'][0] += 3
            self.assertEqual(quote(5)['a']['days'], 12)
            data['travel_rules']['speed'] += 1
            quote(5)
            data['city_coordinates']['a'][0] += 1
            quote(5)
            self.assertEqual(quote(6)['a']['hazard']['month'], 6)
            self.assertEqual(native.call_count, 5)

    def test_exact_freight_cost_across_non_integral_ticks(self):
        path = tuple(roads.Leg(str(i), 'a', 'b', 'sea', Fraction(i, 17),
                               Fraction(i, 31), 2) for i in range(1, 12))
        for units in (1, 24, Fraction(3, 2), Fraction(11, 2)):
            for fair in (False, True):
                self.assertEqual(roads.cost(path, units, fair), (
                    ceil(sum(e.days for e in path)) + (1 if fair else 2),
                    ceil(units*sum(e.mileage for e in path)) + 22 + int(not fair)))

    def test_identical_cargo_class_shares_only_one_read(self):
        memo = {}
        p = (roads.Leg('r', 'a', 'b', 'land', Fraction(1), Fraction(1), 0),)
        with (patch.object(agriculture, 'batch_cache', return_value=memo),
              patch.object(merchandise, 'graph', return_value=SimpleNamespace(profile='light')),
              patch.object(roads, 'search', return_value={'a': [p]}),
              patch.object(roads, 'privileged', return_value=True) as privilege,
              patch.object(roads, 'cost', wraps=roads.cost) as cost):
            def order(units):
                return merchandise.paths(None, None, 'shu', 'a', 'b', 'tea', units)
            order(2).clear()
            self.assertEqual(order(2)[0][0], 1)
            self.assertEqual(cost.call_count, 1)
            self.assertEqual(order(4)[0][0], 2)
            memo.clear()
            privilege.return_value = False
            self.assertEqual(order(4)[0][0], 3)
            self.assertEqual(cost.call_count, 3)

    def test_integral_uses_season_and_direction(self):
        from remake import terrain_tables
        key = next(iter(terrain_tables.ROADS))
        terrain_march.physical.cache_clear()
        self.addCleanup(terrain_march.physical.cache_clear)
        for reverse in (False, True):
            for month in range(1, 13):
                self.assertEqual(terrain_march.physical(key, reverse, month),
                                 terrain_march._physical.__wrapped__(key, reverse, month))
        self.assertEqual(terrain_march.physical.cache_info().misses, 6)

    def test_freight_indexes_price_only_visited_inbound_legs(self):
        base = [roads.Leg(str(i), 'a', k, 'sea' if i else 'land',
                          Fraction(3), Fraction(2), 0) for i,k in enumerate('bcd')]
        data = {e.key:dict(land_km=15,sea_km=70,**{'from':'a'}) for e in base}
        raw = {(e.source,e.key):e for e in base}
        incoming = {e.target:[e] for e in base}
        with patch.object(merchandise, 'adjusted', wraps=merchandise.adjusted) as charge:
            edges = merchandise._FreightEdges(raw, data, 'sea', 5)
            by_city = merchandise._Inbound(incoming, edges)
            self.assertIsNone(by_city.get('b'))
            self.assertIsNone(edges.get(('a','0')))
            self.assertEqual(charge.call_count, 0)
            self.assertIs(by_city['c'][0], edges['a','1'])
            self.assertEqual(charge.call_count, 1)
            self.assertEqual(list(by_city), ['c','d'])
            self.assertEqual(list(edges), [('a','1'),('a','2')])
            self.assertEqual(list(edges.values()), [by_city['c'][0], by_city['d'][0]])
            self.assertEqual(charge.call_count, 2)
            winter = merchandise._FreightEdges(raw, data, 'sea', 1)
            self.assertGreater(winter['a','1'].days, edges['a','1'].days)
