"""Disaster 1.2 uses the paired 1.1 calendar and records actual city debits."""
from contextlib import nullcontext
from copy import deepcopy
from unittest.mock import patch

from test_remake_road_disasters import DisasterFixture, ROOT
from remake import facilities, public_granary as pg, quake_losses as q, road_disasters as rd, starting_garrisons
from remake.campaign import digest
from remake.session import CampaignSession
from remake.errors import GameError


class QuakeLosses(DisasterFixture):
    @staticmethod
    def reports(state):
        return [e['details'] for e in state.extension['events']['items'] if e['kind'] == 'earthquake']

    def test_real_shocks_match_v2_no_road_no_troop_or_rng_changes(self):
        for seed, key, loss in ((28106, 'jiuzhen', (882, 100, 3)),
                                (4848, 'yizhou', (599, 0, 3)),
                                (5791, 'luzon', (0, 0, 1)),
                                (179857, 'lelang', (107, 0, 1))):
            with self.subTest(seed=seed):
                old = self.open(seed, 2, public_granary_version=1)
                prior = self.session.game.state
                new = self.open(seed, 3, public_granary_version=1)
                state = self.session.game.state
                self.assertEqual(new['catalog']['map_earthquakes'], old['catalog']['map_earthquakes'])
                self.assertEqual(rd.active(state), rd.active(prior))
                self.assertEqual(state.rng, prior.rng)
                self.assertEqual(state.soldiers, prior.soldiers)
                report, = self.reports(state)
                marker, = new['catalog']['map_earthquakes']
                self.assertEqual((marker['lon'], marker['lat']),
                                 (report['origin']['lon']/100, report['origin']['lat']/100))
                base, = self.reports(prior)
                self.assertEqual({k:v for k,v in report.items() if k != 'losses'}, base)
                receipt, = report['losses']
                self.assertEqual(receipt['city'], key)
                self.assertEqual(tuple(receipt[k] for k in ('grain_loss','population_loss','damage_added')), loss)
                self.assertEqual(state.cities[key].grain, prior.cities[key].grain-loss[0])
                self.assertEqual(state.extension['city_development']['cities'][key]['population'],
                                 prior.extension['city_development']['cities'][key]['population']-loss[1])
                self.assertEqual(state.extension['facilities']['cities'][key]['damage'], loss[2])
                self.assertEqual([c for c in state.cities if state.cities[c].grain != prior.cities[c].grain],
                                 [key] if loss[0] else [])
                self.assertEqual(state.extension[pg.POOL], prior.extension[pg.POOL])
                self.reload(True)

    def test_two_epicentres_one_settlement_each_and_no_side_effects_on_view_or_load(self):
        with patch.object(q, 'apply', wraps=q.apply) as debit:
            self.open(10933, 3)
            game = self.session.game
            self.assertEqual(len(self.reports(game.state)), 2)
            original = self.session.export_save()
            rd.settle(game, game.state)
            self.session.view()
            self.reload()
            self.reload(True)
            self.assertEqual(debit.call_count, 2)
            self.assertEqual(self.session.export_save(), original)

    def test_observer_and_player_cross_reopening_without_double_debits(self):
        first = None
        for seat in ('liu_yan', 'observer'):
            self.open(161504, 3, faction=seat)
            game = self.session.game
            result = self.reports(game.state)[0]
            if first is None:
                first = result
            self.assertEqual(result, first)
            for expected in (3, 1, 0):
                state = self.session.game.state
                self.assertEqual(len(rd.active(state)), expected)
                self.assertEqual(sum(r['event'] == first['event'] for r in self.reports(state)), 1)
                self.assertEqual(state.extension['city_development']['cities']['jiaozhi']['population'], 42400)
                with patch.object(q, 'apply', side_effect=AssertionError('already settled')):
                    rd.settle(self.session.game, state)
                    self.reload(True)
                if expected:
                    self.advance()

    def test_defences_and_warehouse_mitigate_and_do_not_mint_grain(self):
        self.open(28106, 0, public_granary_version=1)
        game = self.session.game
        state = game.state
        city = state.cities['jiuzhen']
        stock = city.grain
        state.extension[pg.POOL]['levels'][city.id] = 3
        with patch.object(q, 'apply', wraps=q.apply) as apply:
            rd.configure(game, state, q.VERSION)
            rd.settle(game, state)
            self.assertEqual(apply.call_count, 1)
        result = self.reports(state)[0]['losses'][0]
        self.assertEqual(result['grain_loss'], 617)
        self.assertEqual(city.grain, stock-617)
        self.assertEqual(state.extension['facilities']['harvest']['disasters'][city.id], state.year)
        self.assertEqual(pg.quote(game, state, city)['level'], 3)
        self.reload(True)
        control = dict(stock=100000, residents=100000, prior_damage=49, level=0)
        def estimate(p):
            return q.estimate(game.catalog, 28106, 'belt-190-songma', 1, 1, city.id, 9, preparedness=p, **control)
        self.assertLess(estimate(99)['grain_loss'], estimate(0)['grain_loss'])
        self.assertLess(estimate(99)['population_loss'], estimate(0)['population_loss'])
        self.assertEqual(estimate(0)['damage_added'], 1)

    def test_terrain_rain_fire_and_flood_exclusions(self):
        self.open(28106, 0)
        c = self.session.game.catalog
        mountain = next(k for k,v in c.map_cities.items() if v['terrain'] == 'mountain')
        river = next(k for k in sorted(c.disaster_river_cities) if c.map_cities[k]['terrain'] == 'plain')
        def hazard(key, month=7, day=11, degree=8, residents=100000):
            return q.secondary(c, 1, 'belt-190-test', month, day, key, degree, residents, 40)
        with patch.object(q, '_roll', return_value=0):
            self.assertEqual(hazard(mountain), 'debris_flow')
            self.assertEqual(hazard(mountain, month=1), 'landslide')
            self.assertEqual(hazard(river), 'flood')
            self.assertNotEqual(hazard(river, day=1), 'flood')
            self.assertEqual(hazard(river, month=1), 'fire')
            self.assertEqual(hazard(river, month=1, residents=0), 'none')
            self.assertEqual(hazard(mountain, degree=6), 'none')
        with patch.object(q, '_roll', return_value=9999):
            self.assertEqual(hazard(mountain), 'none')
            self.assertEqual(hazard(river), 'none')

        with patch.object(q, '_roll', side_effect=lambda *args: 2000 if args[-1] == 'bank' else 0):
            self.assertEqual(hazard(river), 'none')

    def test_natural_hazards_with_monthly_income_and_round_trips(self):
        # The 190 front redistributes garrisons. Keep the original August
        # drought + debris flow case as well as the new undamaged opening.
        for seed, elapsed, key, hazard, stock, grain, people, legacy in (
                (342, 16, 'dangqu', 'landslide', 44872, 3320, 300, False),
                (724, 13, 'youbeiping', 'fire', 15775, 1751, 100, False),
                (11478, 24, 'hongnong', 'flood', 25776, 1425, 200, False),
                (13831, 21, 'yuexi', 'debris_flow', 32316, 2824, 400, True),
                (13831, 21, 'yuexi', 'debris_flow', 34378, 2925, 400, False)):
            with self.subTest(seed=seed, legacy=legacy):
                # Catalog caches its deployment. Give each side of the
                # paired comparison a fresh catalog before resolving it.
                with patch.object(starting_garrisons, 'FRONTS', {}) if legacy else nullcontext():
                    if seed == 13831:
                        self.session = CampaignSession([ROOT / 'game/data/campaigns/190-01.json'],
                                                       record_journal=False)
                    self.open(seed, 3, faction='observer', public_granary_version=1)
                for _ in range(elapsed):
                    self.advance()
                state = self.session.game.state
                current = [e['details'] for e in state.extension['events']['items']
                           if e['turn'] == state.turn and e['kind'] == 'earthquake']
                losses = [item for d in current for item in d['losses'] if item['city'] == key]
                result, = losses
                self.assertEqual((result['secondary'], result['stock'], result['grain_loss'],
                                  result['population_loss']), (hazard, stock, grain, people))
                if seed == 13831:
                    self.assertEqual(result['prior_damage'], 6 if legacy else 0)
                self.assertEqual(state.cities[key].grain, stock-grain)
                self.assertEqual(state.extension['city_development']['cities'][key]['population'],
                                 result['residents']-people)
                if seed == 724:
                    self.assertEqual(len(current[0]['losses']), 6)
                self.reload(True)

    def test_different_cities_and_stacked_shocks_read_current_stock(self):
        self.open(28106, 0)
        game = self.session.game
        state = game.state
        state.cities['jiuzhen'].grain = 100
        state.extension['facilities']['cities']['jiuzhen']['damage'] = 48
        data = dict(event='belt-190-songma', towns=[['jiuzhen',9],['shujun',6]])
        with patch.object(q, 'estimate', wraps=q.estimate) as quotes:
            q.apply(game, state, data)
            self.assertEqual(quotes.call_count, 2)
        one, two = data['losses']
        self.assertEqual(one['damage_added'], 2)
        self.assertEqual(two['city'], 'shujun')
        self.assertNotIn('shujun', state.extension['facilities']['harvest']['disasters'])
        grain = state.cities['jiuzhen'].grain
        q.apply(game, state, data)
        self.assertEqual(data['losses'][0]['stock'], grain)
        self.assertEqual(data['losses'][0]['damage_added'], 0)
        self.assertGreaterEqual(state.cities['jiuzhen'].grain, 0)

    def test_city_repair_uses_existing_prevention_service(self):
        self.open(28106, 3, faction='shi_xie')
        game = self.session.game
        state = game.state
        city = state.cities['jiuzhen']
        site = state.extension['facilities']['cities'][city.id]
        before = site['damage']
        actors = facilities.view(game, state)['cities'][city.id]['eligible_actors']
        self.assertTrue(actors)
        facilities.prevent(game, state, dict(city=city.id, actor=actors[0]), city.owner)
        self.assertLess(site['damage'], before)
        self.assertEqual(self.reports(state)[0]['losses'][0]['damage_added'], 3)
        self.reload()

    def test_tampered_receipts_and_version_swaps_refuse_atomically(self):
        s = self.session
        self.open(28106, 3)
        original = s.export_save()
        for key, value in [('city','shujun'), ('secondary','fire'), ('damage_added',4), ('grain_loss',1),
                           ('population_loss',0), ('level',True), ('level',1), ('version',2), ('missing',0)]:
            with self.subTest(field=key):
                bad = deepcopy(original)
                x = bad['state']['extension']
                details = next(e['details'] for e in x['events']['items'] if e['kind'] == 'earthquake')
                if key == 'version':
                    x[rd.POOL]['version'] = value
                elif key == 'missing':
                    del details['losses']
                else:
                    details['losses'][0][key] = value
                del bad['checksum']
                bad['checksum'] = digest(bad)
                with self.assertRaises(GameError):
                    s.load_save(bad, s.revision)
                self.assertEqual(s.export_save(), original)
