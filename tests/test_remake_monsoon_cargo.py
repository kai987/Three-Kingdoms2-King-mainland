"""Public sea quotes, independent rule selection and pure previews."""
import json
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/economy-balance'))
from v3081_observe import engine
from remake import grain_units, granary_planning, monsoon_cargo
from remake.errors import GameError


class MonsoonCargoTests(TestCase):
    def test_many_sea_legs_share_one_storm_and_floor_each_fixed_hazard(self):
        sea = {'hazard': dict(kind='monsoon_storm', loss_percent_min=80, loss_percent_max=90)}
        valley = {'hazard': dict(kind='yinping', survival_numerator=1, survival_denominator=3)}
        voyage = dict(routes=[sea, valley, sea])
        self.assertEqual(monsoon_cargo.arrival_range(voyage, 4876), {'low': 162, 'high': 325})
        g = engine('227-02')
        rng = Mock()
        rng.next.return_value = 9
        risks = g._march_risks(voyage, rng)
        self.assertEqual([(r['kind'], r['legs']) for r in risks], [('monsoon_storm', [0, 2]), ('yinping', [1])])
        rng.next.assert_called_once_with()
        self.assertIsNone(monsoon_cargo.arrival_range(dict(routes=[{'hazard': None}, valley]), 4876))

    def test_pending_estimate_ignores_hidden_draw_and_stops_after_arrival(self):
        from remake import logistics

        class Journey(dict):
            def __getitem__(self, key):
                if key == 'risks':
                    raise AssertionError('Quote accessed the private roll')
                return super().__getitem__(key)

        hazard = dict(kind='monsoon_storm', loss_percent_min=80, loss_percent_max=90)
        book = dict(elapsed_days=3, route_days=3)
        voyage = Journey(quote=dict(days=4, routes=[dict(hazard=hazard)]), supply=book)
        row = dict(status='outbound', delivery_done=False, cargo=dict(grain=4876), journeys=[voyage])
        self.assertEqual(logistics.pending_monsoon(row, 4876), dict(low=487, high=975))
        book['route_days'] = 4
        self.assertIsNone(logistics.pending_monsoon(row, 536))
        row['delivery_done'] = True
        self.assertIsNone(logistics.pending_monsoon(row, 536))

    def test_readonly_preview_and_opt_in_save(self):
        g = engine('263-05')
        rules = json.loads((ROOT / 'docs/personnel-competition-v3075/opening.json').read_text())
        rules.update(faction='wei', seed=289)
        g.command('new', rules, 0)
        self.assertNotIn(monsoon_cargo.FIELD, g.state.extension)
        with self.assertRaises(GameError):
            g.command('new', dict(rules, transport_coordination_rules_version=30411,
                                  monsoon_cargo_rules_version=3089), g.revision)
        for version in (0, 3089):
            g.command('new', dict(rules, monsoon_cargo_rules_version=version), g.revision)
            g.command('set_logistics', dict(city='liaodong', policy={'allow_sea': True}), g.revision)
            original = g.export_save()
            with grain_units.using(g.state):
                for _ in range(2):
                    quotes = granary_planning.preview(g, g.state, 'wei', 'donglai', 1000, 'liaodong')['quotes']
                    sea, = [q for q in quotes if q['path'] == ['liaodong', 'donglai']]
                    self.assertEqual(sea['monsoon_range'], {'low': 100, 'high': 200})
                    self.assertTrue(any('monsoon_range' not in q for q in quotes))
            self.assertEqual(g.export_save(), original)
            for compact in (True, False):
                saved = g.export_save(compact=compact)
                other = engine('263-05')
                other.load_save(saved, 0)
                self.assertEqual(other.export_save(compact=compact), saved)
                self.assertEqual(other.state.extension.get(monsoon_cargo.FIELD, 0), version)

    def test_followup_requires_monsoon_and_survives_both_save_formats(self):
        from remake import monsoon_followup

        g = engine('227-02')
        rules = json.loads((ROOT / 'docs/personnel-competition-v3075/opening.json').read_text())
        rules['seed'] = 30810
        g.command('new', rules, 0)
        self.assertNotIn(monsoon_followup.FIELD, g.state.extension)
        with self.assertRaises(GameError):
            g.command('new', dict(rules, monsoon_followup_rules_version=30810), g.revision)
        g.command('new', dict(rules, monsoon_cargo_rules_version=3089,
                              monsoon_followup_rules_version=30810), g.revision)
        for compact in (True, False):
            other = engine('227-02')
            other.load_save(g.export_save(compact=compact), 0)
            self.assertEqual(other.state.extension[monsoon_followup.FIELD], 30810)
            self.assertEqual(g.to_dict(), other.to_dict())

    def test_followup_requires_strict_coverage_and_payable_on_time_alternative(self):
        from dataclasses import replace
        from remake import monsoon_followup
        from remake.transport_allocation import Candidate
        from remake.transport_demands import Demand

        demand = Demand('wei', 'city', 'fufeng', 4, 1210, 1119, 1119, installments=((1210, 1119),))
        sea = Candidate(demand, 'granary', 'liaodong', 'fufeng', (1,), 'fastest', 1200, 1200,
                        1089, 1089, 1551, 468, 80, 100, 1, {}, followup_bounds=(True,108,217))
        land = replace(sea, source='liaoxi', escorts=(2,), load=1528, rations=416, return_days=80,
                       net=1085, conservative_net=1085, followup_bounds=(False,1085,1085))
        def pick(first, other):
            return monsoon_followup.alternative(first, [first,other], efficient=True)
        self.assertIs(pick(sea,land), land)
        for adjustments in (dict(conservative_arrival=1210), dict(followup_bounds=(False,217,217)),
                            dict(gold=1), dict(command_books=2), dict(load=1552), dict(rations=469),
                            dict(escorts=(2,3)), dict(return_days=120), dict(demand=replace(demand,target='qi'))):
            with self.subTest(adjustments=adjustments):
                self.assertIs(pick(sea,replace(land,**adjustments)), sea)
        for first in (replace(sea,conservative_arrival=1210), replace(sea,followup_bounds=None), land):
            self.assertIs(pick(first,land),first)
