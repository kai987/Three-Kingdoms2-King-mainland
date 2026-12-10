"""Executed in the separately booted reference and compiled worker interpreters."""
import io
import json
import pickle
import sys
import unittest
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import is_dataclass, replace
from functools import wraps
from unittest.mock import patch

sys.path.insert(0, '/tk2/tests')
from remake import command_books, grain_units, strategic_granary as reserve
from remake import granary_planning as gp, regional_procurement as rp, transport_candidates as tc
from remake.errors import GameError
from test_remake_transport_coordination import Demand, offer
import test_remake_strategic_granary as fixture
from test_remake_regional_market import OWNER, SOURCE, TARGET


class CompiledBoundaries(unittest.TestCase):
    def test_launch_and_cancel(self):
        for fail in (True, False):
            g = fixture.start(proactive=True)
            s = g.state
            with grain_units.using(s):
                q = fixture.preview(g)['quotes'][0]
                d = Demand(OWNER, 'city', TARGET, 1, 70, 2400, 2400)
                c = replace(offer(d, SOURCE, q['escort'], channel='granary'), offer=q)
                assert is_dataclass(c) and tc.Candidate is type(c)
                assert pickle.loads(pickle.dumps(c)).key == deepcopy(c).key == c.key
                before = (s.cities[SOURCE].grain, command_books.remaining(s, OWNER))
                if fail:
                    with patch.object(reserve, 'launch', side_effect=GameError('stale test quote')):
                        with self.assertRaisesRegex(GameError, 'stale test quote'):
                            tc.commit(g, s, c)
                    self.assertEqual(before, (s.cities[SOURCE].grain, command_books.remaining(s, OWNER)))
                    self.assertEqual(reserve.committed(s, SOURCE), 0)
                    self.assertEqual(reserve.pool(s)['history'][-1]['status'], 'cancelled')
                else:
                    convoy, bought, held = tc.commit(g, s, c)
                    self.assertEqual((bought, held), (0, 0))
                    self.assertEqual(reserve.pool(s)['orders']['1']['convoy_id'], convoy)
                    self.assertEqual(before[0]-s.cities[SOURCE].grain, q['load']+q['rations'])
                    self.assertEqual(before[1]-command_books.remaining(s, OWNER), 1)
            g = fixture.start(proactive=True)
            with grain_units.using(g.state):
                plan = gp.refresh_reserves(g, g.state, OWNER)
                self.assertTrue(plan.cities)
                self.assertIsInstance(gp.dispatch(g, g.state, OWNER, plan), list)

    def test_local_purchase_is_charged_once(self):
        from remake import facilities
        g = fixture.start()
        s = g.state
        city = s.cities[SOURCE]
        actor = facilities.view(g, s)['cities'][SOURCE]['eligible_actors'][0]
        with grain_units.using(s):
            q = facilities.emergency_quote(g, s, city, 500)
            self.assertGreater(q['grain'], 0)
            c = replace(offer(Demand(OWNER, 'city', SOURCE, 1, 70, 500, 500),
                              SOURCE, actor, channel='local'), offer=500, load=q['grain'], gold=q['gold'])
            before = city.grain, city.gold, command_books.remaining(s, OWNER)
            self.assertEqual(tc.commit(g, s, c), (None, q['grain'], 0))
            self.assertEqual((city.grain, city.gold, command_books.remaining(s, OWNER)),
                             (before[0]+q['grain'], before[1]-q['gold'], before[2]-1))

    def test_failed_turn_restores_actual_post_commit_mutation(self):
        from remake.session import CampaignSession
        save = json.loads(Path('/tmp/pilot.json').read_bytes())
        session = CampaignSession([Path('/tk2/game/data/campaigns/227-02.json')], record_journal=False)
        session.load_save(save, 0)
        before, revision = session.export_save(), session.revision
        original, paid = tc.commit, []
        def fail_after_payment(*args):
            paid.append(original(*args))
            raise RuntimeError('after successful payment')
        with patch.object(tc, 'commit', fail_after_payment), self.assertRaisesRegex(RuntimeError, 'after successful payment'):
            session.command('observe_turn', {}, revision)
        self.assertEqual(len(paid), 1)
        self.assertEqual(session.revision, revision)
        self.assertEqual(session.export_save(), before)

    def test_generator_cleanup_and_arbitrary_precision(self):
        p = tc.Pass.__new__(tc.Pass)
        p.city_offers = None
        closed = []
        def stream(*args, **kwargs):
            try:
                yield 2**100
            finally:
                closed.append(True)
        p._city_routes = stream
        for operation in ('close', 'throw'):
            gen = p._city_offer_page([], None)
            self.assertEqual(next(gen), 2**100)
            if operation == 'close':
                gen.close()
            else:
                with self.assertRaisesRegex(GameError, 'expiry'):
                    gen.throw(GameError('expiry'))
        self.assertEqual(closed, [True, True])
        huge = 2**100
        self.assertEqual(rp.landed_cents(huge, 7, 17, 3),
                         ((huge * rp.BASE + 7 * 17) * 100 + 1) // 3)


case_ids = [
    'test_remake_transport_coordination.CoordinationTests.test_real_convoy_uses_one_book_actual_escort_and_safe_source_stock',
    'test_remake_transport_coordination.CoordinationTests.test_market_failure_keeps_purchased_stock_and_does_not_debit_dispatch',
    'test_remake_regional_market.RegionalMarketTests.test_normal_emergency_regional_orders_share_live_stock_with_stable_price',
    'test_remake_regional_market.RegionalMarketTests.test_order_arrival_sale_and_save_custody',
    'test_remake_strategic_granary.StrategicGranaryTests.test_booking_cancellation_and_resaving_do_not_debit_or_mint',
    'test_remake_strategic_granary.StrategicGranaryTests.test_one_real_departure_and_one_real_delivery_with_save',
]
calls = {}
def instrument(stack, obj, name):
    fn = getattr(obj,name)
    @wraps(fn)
    def tracked(*args, **kw):
        label = fn.__module__ + '.' + fn.__qualname__
        if obj is tc and name=='commit':
            label += ':' + args[2].channel
        calls[label] = calls.get(label,0)+1
        return fn(*args,**kw)
    stack.enter_context(patch.object(obj,name,tracked))

suite = unittest.defaultTestLoader.loadTestsFromNames(case_ids)
suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(CompiledBoundaries))
log = io.StringIO()
with ExitStack() as stack:
    for obj,name in ((tc,'commit'),(gp,'dispatch'),(gp,'refresh_reserves'),(rp.Planner,'options'),(reserve,'launch')):
        instrument(stack,obj,name)
    result = unittest.TextTestRunner(log,verbosity=2).run(suite)
if not result.wasSuccessful():
    raise RuntimeError(log.getvalue())
json.dumps(dict(tests=result.testsRun,cases=case_ids,additional=unittest.defaultTestLoader.getTestCaseNames(CompiledBoundaries),calls=calls))
