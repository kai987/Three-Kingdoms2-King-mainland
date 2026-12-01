"""Last-slot arbitration remains an explicit, save-compatible campaign option."""
from dataclasses import replace
from pathlib import Path
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools/economy-balance'))
import v3075_controlled as fixture
from remake import command_books, grain_units, personnel_reservation as rule
from remake.errors import GameError


class PersonnelReservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checkpoint = fixture.checkpoint()

    def test_default_dependencies_and_save_roundtrip(self):
        settings = json.loads((ROOT/'docs/personnel-competition-v3075/opening.json').read_text())
        game = fixture.engine()
        game.command('new', dict(settings, seed=2026), 0)
        self.assertNotIn(rule.FIELD, game.state.extension)
        for overrides in ({'ai_logistics_strategy_version':211}, {'transport_capacity_options':{}},
                          {'transport_coordination_rules_version':30411}):
            with self.subTest(overrides=overrides), self.assertRaises(GameError):
                fixture.engine().command('new', dict(settings, **{rule.FIELD:3075}, seed=2026) | overrides, 0)
        game.command('new', dict(settings, seed=2026, **{rule.FIELD:3075}), game.revision)
        for compact in (True,False):
            saved = game.export_save(compact=compact)
            restored = fixture.engine()
            restored.load_save(saved, 0)
            self.assertEqual(restored.export_save(compact=compact), saved)
            self.assertEqual(restored.state.extension[rule.FIELD], 3075)

    def test_paid_substitute_feeds_city_and_real_transfer_arrives(self):
        control = fixture.replay(self.checkpoint, False)
        result = fixture.replay(self.checkpoint, True)
        self.assertEqual(control['opening'], result['opening'])
        self.assertEqual(control['save_checksum'], result['save_checksum'])
        self.assertEqual([e['channel'] for e in control['events'] if e['kind']=='dispatch'], ['regional'])
        food = result['opening']
        settled = result['after_dispatch']
        dispatch, = [e for e in result['events'] if e['kind']=='dispatch']
        arrival, = [e for e in result['events'] if e['kind']=='road_march_transition' and e['action']=='city_received']
        transfer, = [e for e in result['events'] if e['kind']=='personnel_reservation']
        self.assertEqual(arrival['unit_id'], transfer['march'])
        self.assertTrue(set(transfer['officers']).issubset(result['after_deadline']['front_roster']))
        self.assertTrue(set(transfer['officers']).isdisjoint(control['after_deadline']['front_roster']))
        self.assertEqual(dispatch['channel'], 'local')
        self.assertEqual(settled['food']-food['food'], dispatch['immediate_received'])
        self.assertEqual(food['market']-settled['market'], dispatch['immediate_received'])
        self.assertEqual(food['gold']-settled['gold'], dispatch['gold'])
        self.assertEqual(settled['books'], food['books']-2)
        self.assertEqual(settled['source_present'], food['source_present']-1)
        for arm in (control,result):
            meals = [e for e in arm['events'] if e['kind']=='city_meal_settled']
            self.assertEqual(len(meals), 2)
            self.assertTrue(all(e['paid_grain']==e['required_grain']>0 for e in meals))
        self.assertGreater(sum(e['paid_grain'] for e in meals), food['food'])

    def test_missing_partial_late_or_conflicting_quotes_keep_original(self):
        game = fixture.engine()
        game.load_save(self.checkpoint, 0)
        state = game.state
        with grain_units.using(state):
            plan, operation, (local, regional, peer) = fixture.bids(game)
            books = command_books.remaining(state,'wei')
            def eligible(main, bids, balance=books):
                return rule.compare(game,state,main,bids,plan,operation.now,balance)
            for candidates, balance in (([regional],books), ([replace(local,load=local.load-1)],books),
                                        ([replace(local,arrival=10)],books), ([local],1),
                                        ([local,replace(peer,escorts=local.escorts)],books),
                                        ([local,replace(peer,load=local.load)],books)):
                self.assertIsNone(eligible(regional,candidates,balance))
            late = replace(regional.demand,original=0)
            self.assertIsNone(eligible(replace(regional,demand=late),[replace(local,demand=late)]))
            plan.budgets[regional.source]['threatened']=True
            self.assertIsNone(eligible(regional,[local]))
