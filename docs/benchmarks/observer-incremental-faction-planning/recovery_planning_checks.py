"""Run with the archived prototype applied and PYTHONPATH=source:tests."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

from remake import faction_economy, grain_units, logistics, transport_infrastructure as wharf
from remake.recovery_planning import RecoveryPlanning
from test_remake_transshipment import FEEDERS, HUBS, TARGET, Headless, create, dispatch, offer, world


class RecoveryMutationTests(TestCase):
    def setUp(self):
        self.game = world(granary=3021)
        self.state = self.game.state
        self.units = grain_units.using(self.state)
        self.enterContext(self.units)
        self.context = RecoveryPlanning(self.game, self.state, 'wu')

    def check_plan(self):
        plan = self.context.replan()
        reference = faction_economy.plan(self.game, self.state, 'wu', granary=True, coordinated=True)
        self.assertEqual(plan, reference)
        self.assertEqual(list(plan.budgets), list(reference.budgets))
        self.context.refresh(self.state, 'wu', plan)
        return plan

    def test_paid_dispatch_then_changed_arrival_and_failed_compound(self):
        source, target = FEEDERS[0], HUBS[0]
        initial = self.check_plan()
        before = deepcopy(initial.budgets[source])
        crew = min(logistics._eligible(self.game, self.state, self.state.cities[source]))
        sources = self.context.sources()
        args = dict(source=source, target=target, route_mode='land', officers=[crew],
                    cargo=dict(gold=0, grain=500, reserves=0))
        logistics.dispatch(self.game, self.state, args, 'wu')
        self.context.after_order(SimpleNamespace(channel='ordinary', source=source, target=target), True)
        second = self.check_plan()
        self.assertIn(crew, sources.absent_officers)
        self.assertIn(crew, sources.absent_troops)
        self.assertEqual(initial.budgets[source], before)
        self.assertIs(initial.cities[TARGET], second.cities[TARGET])
        self.assertNotEqual(initial.cities[target].receipts, second.cities[target].receipts)
        # Model an interrupted compound payment and a rescheduled existing convoy.
        row = self.state.extension['logistics']['convoys'][-1]
        row['journeys'][-1]['arrival_turn'] += 1
        self.state.cities[TARGET].grain += 13
        self.context.after_order(SimpleNamespace(channel='regional'), False)
        updated = self.check_plan()
        self.assertNotEqual(second.cities[target].receipts, updated.cities[target].receipts)
        # An unclassified operation may invalidate membership and remove an active convoy.
        self.state.cities[TARGET].owner = 'wei'
        self.state.extension['logistics']['convoys'].pop()
        self.context.after_order(SimpleNamespace(channel='unknown'), True)
        self.assertNotIn(TARGET, self.check_plan().cities)

    def test_other_city_wharf_retiming_removal_and_reverse_lane_eviction(self):
        a, b = FEEDERS
        local = HUBS[0]
        self.state.phase = 'ai'
        self.state.extension[wharf.FIELD] = wharf.COORDINATED_VERSION
        reports = self.state.extension['logistics']['reports']
        first = dict(source=a, target=b, owner='wu', turn=self.state.turn,
                     kind='transport_arrived', details={'grain':1200})
        foreign = dict(first, owner='wei')
        reports[:] = [first] + [foreign.copy() for _ in range(99)]
        receipts = {TARGET:{1:70}}
        with patch.object(wharf, 'planned_receipts', side_effect=lambda *args: deepcopy(receipts)):
            initial = self.check_plan()
            self.assertEqual(initial.cities[TARGET].wharf_receipts, {1:70})
            self.context.lanes.update({(a,b):'forward', (b,a):'reverse'})
            reports[:] = reports[1:] + [foreign.copy()]
            for expected in ({2:70}, {}):
                if expected:
                    receipts[TARGET] = expected
                else:
                    receipts.clear()
                self.state.cities[local].grain += 1
                self.context.after_order(SimpleNamespace(channel='local', source=local, target=local), True)
                self.assertEqual(self.check_plan().cities[TARGET].wharf_receipts, expected)
                self.assertEqual(self.context.lanes, {(a,b):'forward'})
            self.assertEqual(initial.cities[TARGET].wharf_receipts, {1:70})

    def test_active_feeder_and_public_record_ownership_after_reload(self):
        create(self.game)
        source = FEEDERS[0]
        dispatch(self.game, 0, source, offer(self.game, 0, source)['max_cargo'])
        saved = self.game.export_save(compact=True)
        restored = Headless(self.game.catalog, record_journal=False)
        restored.load_save(saved, 0)
        for game in (self.game, restored):
            with grain_units.using(game.state):
                ctx = RecoveryPlanning(game, game.state, 'wu')
                internal = ctx.replan()
                fresh = faction_economy.plan(game, game.state, 'wu', granary=True, coordinated=True)
                self.assertEqual(internal, fresh)
                fresh.cities[TARGET].receipts[1] = -999
                fresh.budgets[TARGET]['grain'] = -999
                self.assertNotEqual(internal.cities[TARGET].receipts, fresh.cities[TARGET].receipts)
                self.assertNotEqual(internal.budgets[TARGET], fresh.budgets[TARGET])
                self.assertEqual(saved, game.export_save(compact=True))


if __name__ == '__main__':
    main()
