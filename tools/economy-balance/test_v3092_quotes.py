"""Regression checks for the observer's funded path search and fractional grain credit."""
from types import SimpleNamespace
import unittest
from v3092_quotes import ReturnQuotes


class FundedPaths(unittest.TestCase):
    def make(self, bag, credit, stocks, links, forbidden=()):
        checker=ReturnQuotes.__new__(ReturnQuotes)
        checker.here,checker.home='start','home'
        checker.units,checker.divisor=1,10
        checker.bag,checker.credit=bag,credit
        checker.funds=10*bag+credit
        checker.stock=lambda city:dict(own=city in stocks,available=stocks.get(city,0),transit=city not in forbidden)
        graph={k:[] for edge in links for k in edge[:2]}
        for n,(a,b,days,weight) in enumerate(links):
            graph[a].append({'id':n,'from':a,'to':b,'mode':'land','days':days,'weight':weight})
        checker.graph=lambda:graph
        checker.cost=lambda leg:(leg['days'],leg['weight'],None)
        checker.game=SimpleNamespace(_quote=lambda path,legs:dict(path=path,routes=legs))
        return checker

    def test_shortest_unaffordable_and_parallel_road(self):
        q=self.make(1,0,{'home':8},[('start','home',1,15),('start','home',2,10)])
        chosen,reason,_=q.affordable_route()
        self.assertEqual(reason,'fully_funded_quote')
        self.assertEqual([e['id'] for e in chosen['routes']],[1])

    def test_fractional_credit_and_depot_limit(self):
        links=[('start','depot',1,11),('depot','home',1,14)]
        q=self.make(1,5,{'depot':1,'home':90},links)
        self.assertEqual(q.itinerary(q.affordable_route()[0])['stops'][1]['can_draw'],1)
        short=self.make(1,4,{'depot':1,'home':90},links)
        self.assertIsNone(short.affordable_route()[0])

    def test_final_city_and_blocked_edges_cannot_feed_first_leg(self):
        q=self.make(1,0,{'home':100},[('start','home',2,30),('start','other',1,5),('other','home',1,5)],['other'])
        self.assertFalse(q.potentially_connected())
        self.assertIsNone(q.affordable_route()[0])
        self.assertEqual(q.nearest('weight')['missing'],2)

    def test_limit_is_not_proof_of_failure(self):
        q=self.make(1,0,{'home':0},[('start','junction',1,5),('junction','home',1,5)])
        self.assertTrue(q.potentially_connected())
        self.assertEqual(q.affordable_route(limit=1)[1],'search_limit')
        self.assertEqual(q.affordable_route()[1],'fully_funded_quote')


if __name__=='__main__':
    unittest.main()
