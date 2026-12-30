"""Typhoon receipts, effective local crop losses and old gross saves."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from remake import city_economy, linked_weather, regional_hazards, road_disasters
from test_remake_historical_disasters import campaign


class RainRelief(TestCase):
    def ledger(self, *turns, closing=False):
        state = SimpleNamespace(year=208, month=11 if closing else 10,
                                day=1 if closing else 1+10*((len(turns)-1) % 3), extension={})
        current = 3 if closing else (state.day-1)//10+1
        history = [dict(turn=i, hits={'hepu': row}) for i, row in enumerate(turns, 1)]
        carry = linked_weather.carry(history[:-current], 10, state)
        total = carry.get('hepu', 0) + sum(linked_weather.rates(k, 10)[v-1]
                                           for row in turns[-current:] for k, v in row.items())
        data = dict(crop=dict(hepu=min(total, 100)), history=history, carry=carry, month=208*12+10)
        return linked_weather.net_crop(state, data, 'hepu')

    def test_grades_order_remaining_loss_and_cap(self):
        drought = dict(drought=3)
        light = dict(typhoon=1)
        for grade, result in enumerate((36, 39, 48), 1):
            self.assertEqual(self.ledger(drought, dict(typhoon=grade)), (result, 0))
        self.assertEqual(self.ledger(light, drought), (46, 0))
        self.assertEqual(self.ledger(drought, light, light), (34, 0))
        self.assertEqual(self.ledger(drought, light, {}, closing=True), (36, 0))
        self.assertEqual(self.ledger(drought, dict(locust=3), light), (100, 0))
        self.assertEqual(self.ledger(dict(drought=2), dict(flood=2), light), (43, 0))
        self.assertEqual(self.ledger(drought, light, {}, {}, {}, {}), (12, 12))
        self.assertEqual(self.ledger(drought, light, {}, {}, {}, {}, {}), (0, 0))
        state = SimpleNamespace(year=208, month=10, day=11)
        data = dict(month=2506, crop={'hepu': 40}, history=[
            dict(turn=1, hits={'hepu': drought}), dict(turn=2, hits={'nanhai': light})])
        self.assertEqual(linked_weather.net_crop(state, data, 'hepu'), (40, 0))
        data['carry'] = {}
        self.assertEqual(linked_weather.net_crop(state, data, 'hepu'), (40, 0))

    def test_real_hepu_cross_month_and_flood_once_in_both_modes(self):
        for seat in ('wei', 'observer'):
            c = campaign('208-10', seat, 13)
            c.open(10, 13, seat)
            s = c.session
            with patch.object(regional_hazards, 'advance', wraps=regional_hazards.advance) as settle:
                prior = c.at(3)
                self.assertEqual(regional_hazards.current(prior)['hepu'], {'drought': 3})
                state = c.at(4)
                before = deepcopy(s.export_save())
                with patch.object(linked_weather, 'net_crop', wraps=linked_weather.net_crop) as assess:
                    report = regional_hazards.view(state)['cities']
                    self.assertEqual(assess.call_count, len(report))
                city = report['hepu']
                self.assertEqual(city['hits'], {'typhoon': 1})
                self.assertEqual((city['carry'], city['rain_relief'], city['total_crop']), (13, 3, 16))
                base = city_economy._normal_income(s.game, 'hepu', state, (208, 11), None)['grain']
                self.assertGreater(base, 0)
                self.assertEqual(city_economy.monthly_income(s.game, 'hepu', state)['grain'], base*84//100)
                road_disasters.settle(s.game, state)
                for _ in range(2):
                    self.assertEqual(s.view()['catalog']['map_regional']['cities']['hepu'], city)
                self.assertEqual(settle.call_count, 3)
                self.assertEqual(before, s.export_save())
                s.load_save(before, s.revision)
                self.assertEqual(regional_hazards.view(s.game.state)['cities']['hepu'], city)
                flooded = regional_hazards.view(c.at(5))['cities']['hepu']
                self.assertEqual((flooded['hits'], flooded['rain_relief'], flooded['total_crop']),
                                 ({'flood': 2}, 3, 38))
                later = regional_hazards.view(c.at(7))['cities']['hepu']
                self.assertNotIn('rain_relief', later)
                self.assertEqual(later['carry'], 9)
                self.assertEqual(settle.call_count, 6)
