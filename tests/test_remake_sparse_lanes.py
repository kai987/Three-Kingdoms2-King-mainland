"""Ordering and invalidation of the recovery-local sparse lane index."""
from collections import Counter, defaultdict
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from remake import transport_candidates as candidates
from remake.transport_demands import Demand
from remake.transport_lane_index import LaneIndex
from remake.transport_offer_cache import CityOfferCache


class SparseLaneTests(TestCase):
    def test_ordered_rejections_and_first_contributor_eviction(self):
        index = LaneIndex(('a', 'b', 'c', 'd', 'e'))
        demand = Demand('owner', 'city', 'target', 1, 30, 60, 60)
        gates = True, True
        self.assertEqual(index.read('target', demand, gates)[0], index.sources)
        table = index.targets['target']
        # Equal signatures at nonadjacent sources; a cached positive has rejected alternatives too.
        for source, rows, blocked in (
                ('a', (), {'first': 2, 'shared': 1}),
                ('b', ('b1',), {'middle': 1, 'shared': 2}),
                ('c', (), {}),
                ('d', (), {'first': 2, 'shared': 1}),
                ('e', ('e1', 'e2'), {'tail': 2})):
            table.store(index.bits[source], rows, blocked)
        missing, rows, rejected = index.read('target', replace(demand), gates)
        self.assertEqual((missing,rows), ((), ['b1','e1','e2']))
        self.assertEqual(list(rejected.items()), [('first',4),('shared',4),('middle',1),('tail',2)])
        index.discard_pair('a','target')
        missing, _, rejected = index.read('target', demand, gates)
        self.assertEqual(missing, ('a',))
        self.assertEqual(list(rejected.items()), [('middle',1),('shared',3),('first',2),('tail',2)])
        table.store(index.bits['a'], ('a1',), {'new':1})
        index.discard_cities({'b','d'})
        self.assertEqual(index.read('target', demand, gates)[0], ('b','d'))
        table.store(index.bits['b'], (), {})
        table.store(index.bits['d'], (), {'again':1})
        self.assertEqual(index.read('target', demand, gates)[1], ['a1','e1','e2'])
        self.assertEqual(index.read('target', replace(demand,remaining=1), gates)[0], index.sources)
        table = index.targets['target']
        table.store(index.bits['c'], (), {'no_stock':1})
        self.assertEqual(index.read('target', replace(demand,remaining=1), (True,False))[0], index.sources)

    def test_public_page_matches_flat_with_paid_and_compound_changes(self):
        class FlatCache(CityOfferCache):
            def refresh(self, *args):
                super().refresh(*args)
                self.index = None

        offers = {'b': ('b1',), 'd': ('d1', 'd2')}
        blockers = {'a': {'first':2, 'shared':1}, 'b': {'middle':1, 'shared':2},
                    'c': {}, 'd': {'last':3}, 'e': {'first':2, 'shared':1}}
        books = [3]
        reverse = set()
        holds = []
        def make_op(cache):
            op = candidates.Pass.__new__(candidates.Pass)
            op.state, op.owner, op.city_offers = object(), 'owner', cache
            op.work, op.failures, op.lane_reasons = Counter(), defaultdict(Counter), None
            calls = []
            def quotes(demands, plan, *, sources):
                calls.append(([d.key for d in demands], [s for s in plan.budgets if s in sources]))
                for demand in demands:
                    for s in plan.budgets:
                        if s in sources:
                            op.lane_reasons[s,demand.target].update(blockers.get(s,{}))
                            for name in offers.get(s, ()):
                                yield SimpleNamespace(source=s,target=demand.target,name=name)
            op._city_routes = quotes
            return op,calls
        indexed, flat = make_op(CityOfferCache()), make_op(FlatCache())
        ds = [Demand('owner','city',t,1,40,30,30) for t in ('x','y')]
        def run(sources=('b','a','e','c','d'), demands=None):
            batch = ds if demands is None else demands
            plan = SimpleNamespace(budgets={s:0 for s in sources}, cities=dict.fromkeys(sources,0))
            observed = []
            for op,calls in (indexed,flat):
                op.next_plan()
                for d in batch:op.failures[d.key].update({'preexisting':4,'shared':1})
                calls.clear()
                rows=list(op._city_offer_page(batch,plan))
                observed.append(([r.name for r in rows],[(k,list(v.items())) for k,v in op.failures.items()],
                                 calls.copy(),op.work['reused_city_candidates']))
            self.assertEqual(*observed)
        with (patch.object(candidates.facilities,'_ready',return_value=True),
              patch.object(candidates.command_books,'remaining',side_effect=lambda *_:books[0]),
              patch('remake.grain_dispatch._reverse_shipments',return_value=reverse),
              patch('remake.market_pricing.stage',return_value=0),
              patch('remake.strategic_granary.commitments',return_value=holds)):
            run();run()
            # Reopen an unrelated reverse lane and change the first reason's source.
            reverse.add(('b','x'))
            offers['b']=()
            run()
            reverse.clear()
            offers['b']=('b-new',)
            run()
            for op,_ in (indexed,flat):op.city_offers.dirty.add('a')
            del blockers['a']
            offers['a']=('a-now-positive',)
            run()
            books[0]=1
            run(demands=[replace(d,remaining=9) for d in ds])
            holds.append(dict(id=1,source='c',target='y',load=300,rations=2,owner='owner'))
            run();holds.clear();run()
            for op,_ in (indexed,flat):op.city_offers.clear_lanes()
            offers.clear()
            run();run()
            # Shrinking, reordering and reintroducing a holding cannot reuse a stale ordinal.
            run(('a','d','b'));run(('e','c','d','b','a'))
            self.assertIsNone(indexed[0].city_offers.index)
            for op,_ in (indexed,flat):op.city_offers.clear()
            run()
