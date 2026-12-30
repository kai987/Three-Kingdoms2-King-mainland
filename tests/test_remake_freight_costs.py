"""Trade route scaling must preserve all Pareto paths, tie breaks and live barriers."""
from fractions import Fraction
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from remake import agriculture, cattle_routes as freight
from test_remake_granary_resilience import open_session


class ExactFreightTests(TestCase):
    def test_nonstandard_speeds_and_exact_limits(self):
        graph = freight.Network('r', {}, {}, {'r'}, set(), {})
        state = SimpleNamespace(cities={k: SimpleNamespace(owner='r') for k in 'abcd'})
        game = SimpleNamespace()
        unit = Fraction(1, 101)
        def leg(a, b, days, fee, booking=0):
            return freight.Leg(a+b,a,b,'land',days,fee,booking)
        # At each bound the exact quote is legal. One extra fraction is not.
        graph.inbound['b'] = [leg('a','b',unit,unit,2)]
        graph.inbound['a'] = [leg('c','a',180-unit,238-unit),
                              leg('d','a',180,238-unit), leg('d','a',180-unit,238)]
        result = freight.search(game, state, 'b', graph)
        self.assertEqual(result['c'], [(graph.inbound['a'][0],graph.inbound['b'][0])])
        self.assertNotIn('d',result)
        self.assertEqual(freight.cost(result['c'][0],1,True), (181,240))

    def test_rights_filtered_once_and_read_again_after_command(self):
        session = open_session(grain_rotation=True)
        game, state = session.game, session.game.state
        buyers = sorted({city.owner for city in state.cities.values()}-{'neutral'})[:3]
        self.assertEqual(len(buyers), 3)
        with patch.object(freight,'_filter_graph',wraps=freight._filter_graph) as scans, \
                patch.object(freight.route_network,'denied',return_value=frozenset()) as denied:
            with agriculture.reading_duty(game, state):
                a,b = [freight.network(game,state,k) for k in buyers[:2]]
                self.assertEqual(scans.call_count,1)
                self.assertIs(a.edges,b.edges)
                self.assertIsNot(a.transit,b.transit)
                link = next(iter(a.edges))
                denied.return_value = frozenset([link[1]])
                c = freight.network(game,state,buyers[2])
                self.assertNotIn(link,c.edges)
                self.assertIn(link,a.edges)
                self.assertEqual(scans.call_count,2)
            with agriculture.reading_duty(game,state):
                self.assertNotIn(link,freight.network(game,state,buyers[0]).edges)
                self.assertEqual(scans.call_count,3)
