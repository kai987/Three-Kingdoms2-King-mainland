"""Disaster 1.12. Use real clock, settlements, invalid saves and exposure."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from test_remake_historical_disasters import campaign
from remake import (city_economy, disaster_response, facilities, historical_disasters as history,
                    linked_weather as linked, regional_hazards as regional,
                    road_disasters as roads, seismic_cascades as cascades)
from remake.campaign import digest
from remake.errors import GameError


class LinkedWeatherTests(TestCase):
    def test_dry_then_storm_flood_cross_year_and_once_per_turn(self):
        samples = []
        for seat in ('wei', 'observer'):
            c = campaign('208-10', seat, 13)
            c.open(2, 13, seat)
            s = c.session
            with patch.object(linked, 'water', wraps=linked.water) as draw, \
                 patch.object(facilities, 'apply_water_loss', wraps=facilities.apply_water_loss) as charge:
                state = c.at(3)
                self.assertEqual(regional.current(state)['bohai']['drought'], 2)
                self.assertEqual(regional.current(state)['yizhou']['typhoon'], 2)
                self.assertTrue(disaster_response.enabled(state))
                base = city_economy._normal_income(s.game, 'bohai', state, (208, 10), None)['grain']
                loss = regional.crop_percent(state, 'bohai', (208, 10))
                self.assertGreater(base, 0)
                self.assertGreaterEqual(loss, 20)
                self.assertEqual(city_economy.monthly_income(s.game, 'bohai', state)['grain'],
                                 base * (100-loss) // 100)
                paid = [(call.args[2].id, call.args[3]) for call in charge.call_args_list]
                self.assertEqual(paid.count(('bohai', 'drought')), 1)
                state = c.at(4)
                city = regional.view(state)['cities']['yizhou']
                self.assertEqual((city['links'], city['carry'], city['total_crop']), (['typhoon'], 5, 13))
                self.assertEqual((city['hits'], city['delay']), ({'flood': 1}, 1))
                before = s.export_save()
                for _ in range(2):
                    roads.settle(s.game, state)
                    self.assertEqual(s.view()['catalog']['map_regional']['cities']['yizhou'], city)
                self.assertEqual(before, s.export_save())
                self.assertEqual(draw.call_count, 3)
                self.assertEqual(charge.call_count, len(paid))  # neutral island, no owner stock debit
                state = c.at(10)
                self.assertEqual(draw.call_count, 9)
                self.assertEqual((state.year, state.month), (209, 1))
                row = regional.view(state)['cities']['fufeng']
                self.assertEqual((row['links'], row['carry']), (['saturation'], 2))
                self.assertEqual(regional.current(state)['jinan']['drought'], 1)
                samples.append(deepcopy(regional.pool(state)))
            c.reload(True)
            c.at(48)
            c.reload()
        self.assertEqual(*samples)

    def test_hydrology_and_carry_reject_rehashed_mutations(self):
        c = campaign('208-10', version=13)
        c.open(2, 13, 'wei')
        c.at(4)
        session = c.session
        original = session.export_save()
        for field in ('links', 'carry', 'habitat', 'history'):
            forged = deepcopy(original)
            pool = forged['state']['extension']['road_disasters']['regional']
            if field == 'history':
                pool['history'][-1]['hits']['yizhou']['flood'] = 3
            else:
                self.assertTrue(pool[field])
                pool[field].clear()
            del forged['checksum']
            forged['checksum'] = digest(forged)
            with self.assertRaises(GameError):
                session.load_save(forged, session.revision)
            self.assertEqual(session.export_save(), original)

    def test_three_dry_slots_rain_break_thaw_and_seasonal_river(self):
        c = campaign('208-10', version=13)
        catalog = c.session.game.catalog
        city = 'jingzhao'
        def tick(data, turn, rain, prior=None):
            data['history'].append(dict(turn=turn-1, hits={city:prior or {}}))
            def draw(label, *args, limit):
                return 2 if label == 'rain-band' else rain
            hits = {}
            links = linked.water(catalog, data, (209, 3, 1+10*((turn-1)%3)),
                                 turn, {city}, hits, draw)
            return hits.get(city, {}), links.get(city)
        dry = regional.empty()
        self.assertEqual(tick(dry, 1, 995), ({}, None))
        self.assertEqual(tick(dry, 2, 995), ({}, None))
        interrupted = deepcopy(dry)
        self.assertEqual(tick(dry, 3, 995), ({'drought': 3}, 'deficit'))
        tick(interrupted, 3, 100)
        self.assertEqual(tick(interrupted, 4, 995), ({}, None))
        self.assertEqual(tick(regional.empty(), 2, 45), ({}, None))
        self.assertEqual(tick(regional.empty(), 2, 45, {'snow': 3})[1], 'thaw')
        with patch.object(cascades, 'chance', return_value=True):
            for month, water, triggers in ((1, 'flood', True), (7, 'drought', False)):
                impacts, _ = cascades.collect(catalog, {city}, 1, 2, month, [],
                                               {city:{'slope': 2}}, weather={city:water})
                self.assertEqual('debris' in impacts[city].causes, triggers)

    def test_cold_front_frost_dry_dust_and_receding_swarm(self):
        c = campaign('208-10', version=13)
        catalog, state = c.session.game.catalog, c.session.game.state
        key = 'jingzhao'
        def draw(seed, turn, name, *args, limit=100):
            return {'front': 99, 'frost': 15, 'dust': 0, 'dust-path': 1, 'dust-level': 0,
                    'dust-cell': 90, 'precipitation': 500, 'rain-band': 2, 'habitat': 1}.get(name, 0)
        with patch.object(regional, 'roll', side_effect=draw), \
             patch.object(regional, 'winter_signal', return_value=(0, False)):
            for cause, expected in [('drought', 'dryLocust'), ('flood', 'receding')]:
                data = regional.empty()
                data.update(month=209*12+4, history=[dict(turn=1, hits={key:{'cold': 2}})],
                            density={key:5}, habitat={'1':{cause:[key]}})
                regional.step(catalog, state, data, (209, 4, 11), 2, {key}, {})
                self.assertIn(expected, data['links'][key])
                self.assertIn('coldFrost', data['links'][key])
                self.assertEqual('dryDust' in data['links'][key], cause == 'drought')
                self.assertEqual('dust' in data['history'][-1]['hits'][key], cause == 'drought')

    def test_yield_does_not_compound_carry_or_charge_the_warehouse(self):
        case = campaign('208-10', version=13)
        game = case.session.game
        state = game.state
        for kind in ('dust', 'snow', 'cold', 'locust', 'hail', 'typhoon', 'frost'):
            self.assertGreater(linked.rates(kind, 3)[2], regional.crop_rates(kind, 3)[2])
        self.assertGreater(linked.rates('frost', 4)[2], linked.rates('frost', 10)[2])
        start, rng = state.cities['nanjun'].grain, deepcopy(state.rng)
        data = regional.empty()
        for turn, day in enumerate((1, 11, 21), 1):
            regional.step(game.catalog, state, data, (208, 10, day), turn, set(state.cities), {})
        self.assertEqual(state.rng, rng)
        data = regional.empty()
        with patch.object(regional, 'events', side_effect=[{'nanjun':{'locust':3,'frost':3}}, {}, {}, {}, {}]):
            for turn, (month, day, pct) in enumerate([(10,21,100),(11,1,33),(11,11,33),(11,21,33),(12,1,0)],1):
                regional.step(game.catalog,state,data,(208,month,day),turn,{'nanjun'}, {})
                self.assertEqual(data['crop'].get('nanjun',0), pct)
        self.assertEqual((state.cities['nanjun'].grain, state.rng), (start, rng))

    def test_chibi_dispatch_vs_garrison_old_and_new(self):
        for version, departed, total, sent_loss in [(12,False,9_605,0), (13,False,24_004,0),
                                                  (13,True,24_001,1_458)]:
            with self.subTest(version=version, departed=departed):
                c = campaign('208-10',version=version)
                state = c.at(5 if departed else 6)  # Two travel turns on the 11-day road.
                strength = state.officers[100].troops
                if departed:
                    c.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
                    c.advance()
                    self.assertNotEqual(c.session.game.state.phase, 'arrivals')
                c.advance()
                session = c.session
                state = session.game.state
                receipt, = history.ledger(state)
                self.assertEqual(history.details(receipt)['troops'],total)
                view, = history.view(state)
                self.assertEqual(sum(row['troops'] for row in view['cities'].values()), total)
                self.assertEqual(view['cities']['jiangxia']['troops'],sent_loss)
                if departed:
                    self.assertEqual(state.phase,'arrivals')
                    self.assertEqual(state.officers[100].troops, strength - sent_loss)
                saved = session.export_save()
                roads.settle(session.game,state)
                self.assertEqual(session.export_save(), saved)
                c.reload(True)
                if departed:
                    c.order('arrivals')
                    self.assertEqual(session.game.state.battle['target'], 'jiangxia')
                    c.reload()
        self.assertEqual(history.sick(1,25), 0)
