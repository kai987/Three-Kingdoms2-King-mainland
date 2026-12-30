"""Map 5.57. Dated geography, stable old saves and the one weather clock."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import cyclones, regional_hazards as hazards, road_disasters, world_campaign as world
from remake.campaign import Campaign, Catalog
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
        mainland = Catalog(base.path, playable=True, previous_seats=True)
        self.assertEqual(len(old.data['travel_routes']),len(mainland.data['travel_routes'])+92)
        self.assertTrue({'piling', 'xiangcheng'}.isdisjoint(old.map_cities))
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

    def test_mahan_coast_legacy_saves_and_new_voyage(self):
        s=CampaignSession([DATA/'208-10.json'],record_journal=False)
        base=s.game.catalog
        key='mokji:zhouhu:sea'
        self.assertEqual(world.identity('a',12),'93f42e6a02a93d7e7d42a4aa184b2a2395e790d665d46abefce8cd1c1c3e383c')
        old=world.expand(base,s._world_pack,legacy=12)
        for catalog in (old,s.surveyed_catalog(old)):
            prior=Campaign(catalog,record_journal=False)
            prior.command('new',dict(faction='realm_mokji',seed=70),0)
            save=prior.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertNotIn(key,[r['id'] for r in s.game.catalog.data['travel_routes']])
            self.assertEqual(save,s.export_save(compact=True))
        s.command('new',dict(faction='realm_mokji',full_world=True,seed=70),s.revision)
        data=s.game.catalog.data
        service=json.loads((ROOT/'game/map-shores.js').read_text().split('GameShores=')[1].strip()[:-1])['service']
        road=service['access'][2][0][1]
        shore,berth,_=service['pier']
        self.assertEqual(road[-1],shore)
        self.assertEqual(service['path'][1][0],berth)
        self.assertEqual(shore[1]-berth[1],-.125)
        leg=find(data,key)
        self.assertEqual([p['mode'] for p in leg['timing_geometry']['parts']],['land','sea','land'])
        self.assertEqual(leg['sea_km'],round(distance(service['path'][1]),1))
        self.assertEqual(leg['distance_km'],407.9)
        self.assertEqual(road_disasters.endpoints(key),('mokji','zhouhu'))
        v13 = world.expand(base, s._world_pack, legacy=13)
        for k in world.SITES:
            self.assertEqual(old.data['initial_city_resources'][k], v13.data['initial_city_resources'][k])
            self.assertEqual(data['initial_city_resources'][k], world.stock(k))
        for k in old.data['initial_city_resources'].keys() - world.SITES.keys():
            self.assertEqual(old.data['initial_city_resources'][k], data['initial_city_resources'][k])
        self.assertIn('mokji',data['travel_hazards']['coastal_cities'])
        self.assertNotIn('mokji',old.data['travel_hazards']['coastal_cities'])
        from remake import cattle_routes
        older=Campaign(old,record_journal=False)
        for city,other in (('mokji','gaya'),('gaya','mokji')):
            r=find(data,'mokji:gaya:land')
            edge=cattle_routes.leg(s.game,r,city,other)
            self.assertTrue(cattle_routes.shared(s.game,edge))
            self.assertFalse(cattle_routes.shared(older,edge))
        for city,other in (('mokji','zhouhu'),('zhouhu','mokji')):
            graph=cattle_routes.network(s.game,s.game.state,'realm_'+city)
            edge=graph.edges[city,key]
            self.assertEqual(edge.target,other)
            self.assertFalse(cattle_routes.shared(s.game,edge))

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
