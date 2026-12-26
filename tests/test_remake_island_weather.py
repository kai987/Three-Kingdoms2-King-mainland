"""Map 5.57. Dated geography, stable old saves and the one weather clock."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import cyclones, regional_hazards as hazards, road_disasters, world_campaign as world
from remake.campaign import Campaign
from remake.session import CampaignSession
from test_remake_survey_march import distance, find
import json

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'game/data/campaigns'


class IslandTests(TestCase):
    def test_v7_catalog_seats_and_surveyed_save(self):
        s=CampaignSession([DATA/'208-10.json'],record_journal=False)
        base=s.game.catalog
        self.assertNotIn('zhouhu',base.map_cities)
        self.assertEqual(world.identity('x',7),'b686746f4224df2fc6764e2ce8193a20bd040a55050a1a21dcc3b9863cd0240c')
        old=world.expand(base,s._world_pack,legacy=7)
        new=world.expand(base,s._world_pack,legacy=8)
        self.assertEqual(old.data['cities'],new.data['cities'][:-1])
        self.assertEqual(old.data['travel_routes'],new.data['travel_routes'][:-1])
        self.assertEqual(old.rules.runtime_capacity,1228)
        self.assertEqual(len(old.by_id),len(base.by_id)+136)
        self.assertEqual(len(old.data['travel_routes']),len(base.data['travel_routes'])+92)
        for catalog in (old,s.surveyed_catalog(old)):
            prior=Campaign(catalog,record_journal=False)
            prior.command('new',dict(faction='realm_gaya',seed=156,disaster_rules_version=20,weather_rules_version=23),0)
            save=prior.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertNotIn('zhouhu',s.game.state.cities)
            self.assertEqual(save,s.export_save(compact=True))

    def test_navigation_and_save(self):
        s=CampaignSession([DATA/'208-10.json'],record_journal=False)
        s.command('new',dict(faction='realm_zhouhu',full_world=True,seed=2026,disaster_rules_version=20,weather_rules_version=23),0)
        t=s.game.state
        self.assertEqual(t.cities['zhouhu'].owner,'realm_zhouhu')
        self.assertEqual(len(t.cities['zhouhu'].roster.officer_ids),2)
        island=json.loads((ROOT/'game/map-zhouhu.js').read_text().split('GameZhouhu=')[1].strip()[:-1])
        leg=find(s.game.catalog.data,island['trip']['id'])
        self.assertEqual([k['mode'] for k in leg['timing_geometry']['parts']],['land','sea','land'])
        self.assertEqual(leg['sea_km'],round(distance(island['path'][1]),1))
        self.assertEqual(leg['distance_km'],338.5)
        self.assertEqual(road_disasters.endpoints(leg['id']),('gaya','zhouhu'))
        save=s.export_save(compact=True)
        s.load_save(save,s.revision)
        self.assertEqual(save,s.export_save(compact=True))

    def test_storm_clock_and_reload(self):
        s=CampaignSession([DATA/'188-06.json'],record_journal=False)
        with patch.object(hazards,'advance',wraps=hazards.advance) as paid:
            s.command('new',dict(faction='observer',full_world=True,seed=156,disaster_rules_version=20,weather_rules_version=23),0)
            for stage,diameter in enumerate((327,608,760,570,365,None)):
                if stage:
                    s.command('observe_turn',{},s.revision)
                t=s.game.state
                before=s.export_save(compact=True)
                with patch.object(hazards,'roll',side_effect=AssertionError('map rolled weather')):
                    road_disasters.settle(s.game,t)
                    storms=s.view()['catalog']['map_regional']['storms']
                    self.assertEqual(storms,s.view()['catalog']['map_regional']['storms'])
                self.assertEqual(paid.call_count,stage+1)
                self.assertEqual(before,s.export_save(compact=True))
                self.assertEqual(any('typhoon' in r for r in hazards.current(t).values()),stage==2)
                if diameter is None:
                    self.assertEqual(storms,[])
                    continue
                self.assertEqual(len(storms),1)
                self.assertEqual(storms[0]['center'],cyclones.PATH['pearl'][stage])
                self.assertEqual(storms[0]['diameter_km'],diameter)
                self.assertEqual(storms[0]['affected'],6)
                if stage in (1,3):
                    loaded=s.load_save(before,s.revision)
                    self.assertEqual(loaded['catalog']['map_regional']['storms'],storms)
                    self.assertEqual(before,s.export_save(compact=True))
        # Same scheduled passage with no active targets must produce no clouds.
        self.assertFalse(list(cyclones.passages(t,hazards.roll,3,6,{'orkhon'})))
        self.assertEqual(len(cyclones.PATH),13)
