"""Version 20 uses site normals without changing existing replays or turn clocks."""
from collections import Counter
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import civil_staff, linked_weather, regional_hazards, rim_sites, road_disasters
from remake import world_climate, world_sites, winter_weather
from remake.session import CampaignSession

ROOT = Path(__file__).resolve().parents[1]


def open_game(seat='observer', version=20, full=True):
    session = CampaignSession([ROOT/'game/data/campaigns/208-10.json'], record_journal=False)
    session.command('new', dict(faction=seat, seed=2026, full_world=full, weather_rules_version=23,
                                disaster_rules_version=version), 0)
    return session


class WorldWeather(TestCase):
    def test_observations(self):
        profiles = world_climate.MONTHS
        self.assertEqual(set(profiles), world_sites.SITES.keys() | rim_sites.SITES.keys() |
                         {'zhuya','yizhou','luzon','zhouhu','ujjain','paithan','vijayapuri','sogd','kangju','dayuan','merv','khwarazm'})
        self.assertEqual(set(profiles), set(world_climate.BASIN))
        for city, year in profiles.items():
            self.assertEqual(len(year),12)
            for p in year:
                self.assertTrue(-50 < p.low <= p.mean < 50 and 0 <= p.rain < 3000, city)
                self.assertLessEqual(p.wet+p.deficit,1000)
                if p.low >= 3 or p.rain == 0:
                    self.assertFalse(p.snow)
        self.assertEqual(profiles['balkh'][6].rain,0)
        self.assertEqual(profiles['kabul'][2].phase,'wet')
        self.assertEqual(profiles['orkhon'][0].phase,'freeze')
        self.assertGreater(profiles['orkhon'][6].wet,profiles['orkhon'][0].wet)
        for city in ('pataliputra','baekje','funan'):
            self.assertGreater(profiles[city][6].flood, profiles[city][0].flood)
        for city in ('anuradhapura','madurai','linyi','yediao'):
            self.assertGreater(profiles[city][10].rain, profiles[city][6].rain)
        for city in ('oceo','funan','luzon','yediao','sidiao','zhuya','anuradhapura'):
            self.assertFalse(any(p.snow for p in profiles[city]))

    def test_turn_once_save_and_view(self):
        for seat in ('observer','wei'):
            with self.subTest(seat=seat), patch.object(regional_hazards,'advance',wraps=regional_hazards.advance) as advance:
                s = open_game(seat)
                game, state = s.game, s.game.state
                for index in range(4):
                    if index:
                        game._complete_turn(state)
                        game._spawn_eligible(state)
                        game._reconcile_factions(state)
                        civil_staff.synchronize(game, state, monthly=state.day==1)
                        game.validate(state)
                    road_disasters.settle(game,state)
                    self.assertEqual(advance.call_count, index+1)
                    self.assertEqual(regional_hazards.pool(state)['history'][-1]['turn'],state.turn)
                self.assertEqual(state.month,11)
                before = s.export_save(compact=True)
                with patch.object(regional_hazards,'roll',side_effect=AssertionError('forecast drew RNG')):
                    for _ in range(2):
                        local = s.view()['catalog']['weather']['local_climate']
                        self.assertEqual(local['balkh']['rain'],11)
                        self.assertEqual(local['orkhon']['phase'],'freeze')
                        self.assertEqual(set(local),state.cities.keys() & world_climate.MONTHS.keys())
                self.assertEqual(advance.call_count,4)
                self.assertEqual(before,s.export_save(compact=True))
                s.load_save(before,s.revision)
                self.assertEqual(before,s.export_save(compact=True))
                self.assertEqual(local, winter_weather.view(s.game,s.game.state)['local_climate'])

    def test_fronts_once_and_exposure(self):
        s = open_game()
        state = s.game.state
        calls = Counter()
        def draw(seed,turn,*keys,limit=100):
            calls[keys] += 1
            return 0
        def january():
            data = regional_hazards.empty()
            keys = set(world_climate.MONTHS)
            regional_hazards.step(s.game.catalog,state,data,(209,1,1),10,keys,{})
            return data
        with patch.object(regional_hazards,'roll',draw):
            data = january()
        for basin in set(world_climate.BASIN.values()):
            for kind in ('front','snow-front','dust-front'):
                self.assertEqual(calls[kind,basin],1)
            self.assertEqual(calls['rain-band','basin-'+basin],1)
        hits = data['history'][0]['hits']
        self.assertIn('snow',hits['selenga'])
        self.assertNotIn('flood',hits['selenga'])
        for city in ('oceo','funan','luzon','sidiao'):
            self.assertFalse({'cold','frost','snow','dust'} & hits.get(city,{}).keys())
        self.assertIn('selenga',data['habitat']['10']['snowing'])

    def test_cyclone_corridors(self):
        s = open_game()
        for month, coast in ((8,'gaya'),(11,'funan')):
            data = regional_hazards.empty()
            with patch.object(regional_hazards,'roll',return_value=0):
                regional_hazards.step(s.game.catalog,s.game.state,data,(209,month,1),10,{coast,'orkhon'},{})
            hits = data['history'][0]['hits']
            self.assertIn('typhoon',hits[coast])
            self.assertNotIn('typhoon',hits.get('orkhon',{}))

    def test_old_versions_and_domestic(self):
        for version,full in [(19,True),(19,False),(20,False)]:
            with self.subTest(version=version,full=full):
                s = open_game(version=version,full=full)
                self.assertNotIn('local_climate',s.view()['catalog']['weather'])
                old = s.export_save(compact=True)
                s.load_save(old,s.revision)
                self.assertEqual(old,s.export_save(compact=True))
                if version==19 and not full:
                    regional = regional_hazards.pool(s.game.state)
                if version==20:
                    self.assertEqual(regional,regional_hazards.pool(s.game.state))

    def test_wet_deficit_and_thaw(self):
        s = open_game()
        def sample(month, rain):
            data = regional_hazards.empty()
            hits = {}
            def draw(*keys,limit):
                return 2 if keys[0]=='rain-band' else rain
            for i in range(3):
                linked_weather.water(s.game.catalog,data,(209,month,1+i*10),i+1,
                                     {'pataliputra','kabul','selenga'},hits,draw,regional=True,local=True)
            return hits
        self.assertIn('flood',sample(7,25)['pataliputra'])
        self.assertNotIn('pataliputra',sample(1,25))
        self.assertIn('drought',sample(7,955)['kabul'])
        self.assertNotIn('selenga',sample(1,955))
        for month in (3,4):
            data = regional_hazards.empty()
            data['history'].append({'hits':{'selenga':{'snow':2}}})
            hits = {}
            causes = linked_weather.water(s.game.catalog,data,(209,month,1),2,{'selenga'},hits,
                lambda *keys,limit: 2 if keys[0]=='rain-band' else 15,regional=True,local=True)
            self.assertEqual(causes,{} if month==3 else {'selenga':'thaw'})
