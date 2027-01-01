"""The same version of the transport graph must drive quotes, ice and replays."""
from pathlib import Path
import unittest
from unittest.mock import patch

from remake import (bohai_channel, bohai_survey, route_hazards, survey_march, terrain_march,
                    winter_travel, winter_weather)
from remake.campaign import Catalog
from remake.session import CampaignSession

OPENING = Path(__file__).resolve().parents[1]/'game/data/campaigns/208-10.json'


class BohaiTests(unittest.TestCase):
    def test_directional_timing_and_separate_ice(self):
        s = CampaignSession([OPENING],record_journal=False)
        s.command('new',dict(faction='observer', full_world=True, seed=66, weather_rules_version=23,
                             weather_forecast_version=231, weather_options={'coastal_ice': True}), 0)
        game = s.game
        ice = game.state.extension[winter_weather.POOL]['ice']
        source = game.catalog.climate.routes
        for key in [*bohai_survey.ICE,'bohai:liaoxi:sea','bohai:liaodong:sea']:
            raw = source[key]
            south = key in bohai_survey.ICE
            keys = winter_weather.water_keys(raw)
            self.assertIn('coast:bohai',keys)
            self.assertEqual('canal:hai' in keys,not south)
            self.assertEqual('zhang:10:15' in keys,south)
            for month in (1,4,7):
                for a,b in ((raw['from'],raw['to']),(raw['to'],raw['from'])):
                    leg = route_hazards.evaluate_leg(game.catalog.data,raw,a,b,month)
                    self.assertEqual(winter_weather.water_keys(leg),keys)
                    parts = winter_travel.plan(game,game._quote([a,b],[leg]),game.state)
                    self.assertEqual(sum(p.work for p in parts),leg['days']*winter_travel.QUANTA)
                    self.assertEqual({p.reach for p in parts if p.reach in ice},set(keys))
            for frozen in ('canal:hai','zhang:10:15','coast:bohai',None):
                for k in keys:
                    ice[k]['state'] = 3 if k==frozen else 0
                self.assertEqual(winter_weather.blocked(game.state,raw),frozen in keys)

    def test_prior_and_current_replay(self):
        apply = survey_march.apply
        for full in (False,True):
            s = CampaignSession([OPENING],record_journal=False)
            args = dict(faction='observer',seed=66,full_world=full,terrain_march=True,
                        historic_roads=True,historical_women=True)
            with patch.object(survey_march,'apply',side_effect=lambda base:apply(base,prior_bohai=True)):
                s.command('new',args,0)
                old = s.export_save(compact=True)
            s.command('new',args,s.revision)
            new = s.export_save(compact=True)
            self.assertNotEqual(old['catalog_sha256'],new['catalog_sha256'])
            for save in (old,new):
                s.load_save(save,s.revision)
                self.assertEqual(s.export_save(compact=True),save)
                self.assertEqual(bool(s.view()['catalog'].get('prior_bohai')),save is old)
                r = s.game.catalog.climate.routes['bohai:beihai:sea']
                self.assertEqual(bool(r.get('bohai_south')),save is new)
                self.assertEqual('canal:hai' in winter_weather.water_keys(r),save is old)

    def test_south_priced_once_and_replayed(self):
        apply = survey_march.apply
        for full in (False, True):
            s = CampaignSession([OPENING], record_journal=False)
            base = next(iter(s.catalogs.values()))
            if full:
                base = s.world_catalog(base)
            with patch.object(survey_march, 'price', wraps=survey_march.price) as price:
                current = s.surveyed_catalog(base)
                self.assertIs(current, s.surveyed_catalog(base))
                self.assertCountEqual([c.args[0]['id'] for c in price.call_args_list
                                       if c.args[0].get('south_channel')], bohai_channel.ICE)
            for extra in (False, True):
                s = CampaignSession([OPENING], record_journal=False)
                args = dict(faction='observer', seed=73, full_world=full, terrain_march=True)
                if extra:
                    args.update(historic_roads=True, historical_women=True)
                with patch.object(survey_march, 'apply', side_effect=lambda base:apply(base, prior_south=True)):
                    s.command('new', args, 0)
                    old = s.export_save(compact=True)
                s.command('new', args, s.revision)
                new = s.export_save(compact=True)
                self.assertNotEqual(old['catalog_sha256'], new['catalog_sha256'])
                for save in (old, new):
                    s.load_save(save, s.revision)
                    self.assertEqual(s.export_save(compact=True), save)
                    self.assertEqual(bool(s.view()['catalog'].get('prior_south')), save is old)
                    r = s.game.catalog.climate.routes['bohai:beihai:sea']
                    self.assertEqual(r['river_km'], 79.7 if save is old else 67.1)
                    leg = route_hazards.evaluate_leg(s.game.catalog.data, r, 'bohai', 'beihai', 4)
                    self.assertEqual(bool(leg.get('south_channel')), save is new)
                    self.assertIn('zhang:10:15', winter_weather.water_keys(leg))

    def test_estuary_replay_and_ice_weights(self):
        from remake import outlet_ice
        apply = survey_march.apply
        for full in (False, True):
            s = CampaignSession([OPENING], record_journal=False)
            args = dict(faction='observer', seed=75, full_world=full, terrain_march=True,
                        historic_roads=True, historical_women=True, weather_rules_version=23,
                        weather_forecast_version=231, weather_options={'coastal_ice': True})
            with patch.object(survey_march, 'apply', side_effect=lambda base: apply(base, prior_outlets=True)):
                s.command('new', args, 0)
                old = s.export_save(compact=True)
            s.command('new', args, s.revision)
            new = s.export_save(compact=True)
            self.assertNotEqual(old['catalog_sha256'], new['catalog_sha256'])
            distances = []
            for save in (old, new, old):
                s.load_save(save, s.revision)
                self.assertEqual(s.export_save(compact=True), save)
                self.assertEqual(bool(s.view()['catalog'].get('prior_outlets')), save is old)
                game = s.game
                key = 'xiapi:liaodong:sea'
                raw = game.catalog.climate.routes[key]
                distances.append(raw['distance_km'])
                for a,b in [('xiapi','liaodong'),('liaodong','xiapi')]:
                    leg = route_hazards.evaluate_leg(game.catalog.data, raw, a,b,1)
                    self.assertEqual(bool(leg.get('revised_outlets')), save is new)
                    ice = game.state.extension[winter_weather.POOL]['ice']
                    parts = winter_travel.plan(game,game._quote([a,b],[leg]),game.state)
                    self.assertEqual(sum(p.work for p in parts), leg['days']*winter_travel.QUANTA)
                    self.assertEqual({p.reach for p in parts if p.reach in ice},set(winter_weather.water_keys(raw)))
                    self.assertIn(key, outlet_ice.SEA)
            self.assertEqual(distances[0],distances[2])
            self.assertGreater(distances[0],distances[1])

    def test_road_profiles(self):
        for key,samples in bohai_survey.TERRAIN.items():
            for rev in (False,True):
                self.assertEqual(sum(v[1] for v in terrain_march.physical(key,rev,4)),key[1])
        # Climate indexes from a previously opened selection must be invalidated.
        base = Catalog(OPENING)
        first = base.climate
        updated = survey_march.apply(base)
        self.assertIsNot(first,updated.climate)
        for k,n in [('dai:taiyuan:land',1),('donghai:shanyang:land',2),
                    ('changshan:zhongshan:land',1),('julu:hejian:river',2)]:
            self.assertEqual(updated.climate.routes[k]['bridge_days'],n)
