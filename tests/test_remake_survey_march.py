"""Regression points for the live GIS layer, timing and the catalog migration."""
import json
from math import ceil
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import survey_march, route_hazards
from remake.campaign import Catalog
from remake.session import CampaignSession
from remake.travel import kilometers

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'game/data/campaigns/227-02.json'


def find(data, key):
    return next(r for r in data['travel_routes'] if r['id'] == key)


def distance(ps):
    points = [(x/26+72, 50-y/30) for x,y in ps]
    return sum(kilometers(a,b) for a,b in zip(points, points[1:]))


class SurveyMarchTests(TestCase):
    @classmethod
    def setUpClass(cls):
        text = (ROOT / 'game/map-gis-data.js').read_text()
        cls.gis = json.loads(text.split('GameGISData=')[1].strip()[:-1])
        cls.catalog = Catalog(CATALOG)
        cls.data = survey_march.apply(cls.catalog).data

    def test_shared_quays_keep_each_road_continuous_and_charge_one_passage(self):
        roads = self.gis['roads']
        self.assertEqual(roads[280][2][:2], roads[281][2][:2])
        self.assertEqual(roads[337][2][1][1], roads[227][2][-2][1][::-1])
        for i, j in [(27,3), (43,1), (46,1)]:
            self.assertEqual(roads[i][2][j][1], self.gis['ferries'][{27:0,43:1,46:2}[i]][1])
        for i in (27,43,46,157,178,263,281,319,337,340,480):
            pieces = roads[i][2]
            for (_,a),(_,b) in zip(pieces,pieces[1:]):
                self.assertEqual(a[-1], b[0])
        leg = find(self.data, 'runan:yiyang_runan:land')
        km = sum(distance(ps) for _,ps in roads[281][2])
        self.assertEqual((leg['distance_km'],leg['bridge_days'],leg['days']), (round(km,1),1,3))
        self.assertEqual(leg['days'],ceil(km/30)+1)

    def test_river_distance_includes_access_and_preserves_flow(self):
        key = 'qiao:xiapi:river'
        voyage = next(v for v in self.gis['voyages'] if v['id']==key)
        leg = find(self.data,key)
        reaches = [round(distance(self.gis['paths'][k][1]),1) for k,reverse in voyage['parts']]
        self.assertEqual(reaches,[s['distance_km'] for s in leg['river_segments']])
        self.assertAlmostEqual(leg['distance_km'],sum(reaches)+leg['land_km'])
        quotes = [route_hazards.evaluate_leg(self.data,leg,a,b,3) for a,b in
                  [('qiao','xiapi'),('xiapi','qiao')]]
        self.assertEqual([q['days'] for q in quotes], [17,30])
        self.assertEqual(quotes[0]['distance_km'],quotes[1]['distance_km'])

    def test_guangxin_channel_and_pre_correction_saves(self):
        key = survey_march.PEARL
        points = self.gis['paths']['611,793:737,796'][1]
        self.assertEqual(round(distance(points), 1), 235.6)
        apply = survey_march.apply
        for full in [False, True]:
            session = CampaignSession([CATALOG], record_journal=False)
            args = dict(faction='wei', full_world=full, seed=564)
            with patch.object(survey_march, 'apply', side_effect=lambda c: apply(c, previous=True)):
                session.command('new', args, 0)
                old = session.export_save(compact=True)
            session = CampaignSession([CATALOG], record_journal=False)
            with patch.object(survey_march, 'price', wraps=survey_march.price) as price:
                session.command('new', args, 0)
                new = session.export_save(compact=True)
                self.assertNotEqual(new['catalog_sha256'], old['catalog_sha256'])
                for count, save, km in [(1,new,270.3), (2,old,425.1), (2,old,425.1), (3,new,270.3)]:
                    session.load_save(save, session.revision)
                    self.assertEqual(save, session.export_save(compact=True))
                    self.assertEqual(find(session.game.catalog.data, key)['distance_km'], km)
                    self.assertEqual(bool(session.view()['catalog'].get('prior_guangxin')), save is old)
                    self.assertEqual(sum(c.args[0]['id']==key for c in price.call_args_list), count)

    def test_height_changes_time_not_map_distance(self):
        leg=find(self.data,'anding:shuofang:land')
        shorter=find(self.data,'xiping:wuwei:land')
        speed=self.data['travel_rules']['speeds'][leg['terrain']]
        self.assertEqual(leg['distance_km'],leg['land_km'])
        self.assertGreater(leg['days'],ceil(leg['distance_km']/speed)+leg['bridge_days'])
        self.assertEqual(leg['days'],ceil((leg['land_km']+leg['altitude_km'])/speed)+leg['bridge_days'])
        self.assertEqual((leg['peak_m'],shorter['peak_m']), (2052,2948))
        self.assertEqual((leg['days'],leg['bridge_days']), (39,2))
        self.assertGreater(leg['altitude_km'],shorter['altitude_km'])
        self.assertEqual(find(self.data,'runan:yiyang_runan:land')['altitude_km'],0)

    def test_punjab_five_ferries_and_catalog_replay(self):
        key = survey_march.PUNJAB
        pieces = self.gis['roads'][520][2]
        self.assertEqual(sum(w for w,_ in pieces), 5)
        km = round(sum(distance(ps) for _,ps in pieces), 1)
        self.assertEqual(km,902.3)
        args = dict(faction='wei', full_world=True, seed=18402)
        session = CampaignSession([CATALOG], record_journal=False)
        apply = survey_march.apply
        with patch.object(survey_march,'apply',side_effect=lambda c:apply(c,prior_punjab=True)):
            session.command('new',args,0)
            old=session.export_save(compact=True)
        session.command('new',args,session.revision)
        new=session.export_save(compact=True)
        self.assertNotEqual(new['catalog_sha256'],old['catalog_sha256'])
        with patch.object(survey_march,'price',wraps=survey_march.price) as price:
            for save,span,n in [(new,5,0),(old,2,1),(old,2,1),(new,5,2)]:
                session.load_save(save,session.revision)
                data=session.game.catalog.data
                route=find(data,key)
                self.assertEqual((route['bridge_days'],route['days'],route['distance_km']),(span,31+span,km))
                self.assertEqual(find(data,survey_march.PEARL)['distance_km'],270.3)
                self.assertEqual(sum(c.args[0]['id']==key for c in price.call_args_list),n)
                self.assertEqual(session.export_save(compact=True),save)

    def test_one_join_per_opening_no_reprice_on_preview_and_legacy_save(self):
        session = CampaignSession([CATALOG],record_journal=False)
        with patch.object(survey_march, 'apply', side_effect=lambda base:base):
            session.command('new',dict(faction='wei',seed=401),0)
            old = session.export_save(compact=True)
        with patch.object(survey_march,'apply',wraps=survey_march.apply) as join:
            session.command('new',dict(faction='wei',seed=401),session.revision)
            new = session.export_save(compact=True)
            self.assertNotEqual(old['catalog_sha256'],new['catalog_sha256'])
            for _ in range(2):
                s = session.preview_march('runan','yiyang_runan',str(session.revision))
                self.assertIn(3, [r['days'] for r in s['options']])
            self.assertEqual(join.call_count,1)
            session.load_save(old,session.revision)
            self.assertEqual(old, session.export_save(compact=True))
            self.assertEqual(join.call_count,1)
            session.load_save(new,session.revision)
            self.assertEqual(join.call_count,1)
            self.assertEqual(new,session.export_save(compact=True))

    def test_survey_cache_is_bounded_and_invalidated_by_scenario_or_revision(self):
        other = CATALOG.with_name('208-10.json')
        session = CampaignSession([CATALOG, other],record_journal=False)
        first,second = session.catalogs.values()
        with patch.object(survey_march,'apply',wraps=survey_march.apply) as join:
            original = session.surveyed_catalog(first)
            self.assertIs(session.surveyed_catalog(first), original)
            self.assertEqual(join.call_count,1)
            world = session.surveyed_catalog(session.world_catalog(first))
            self.assertNotEqual(world.sha256, original.sha256)
            session.surveyed_catalog(second)
            self.assertEqual(join.call_count,3)
            rebuilt = session.surveyed_catalog(first)
            self.assertIsNot(rebuilt,original)
            self.assertEqual(rebuilt.sha256,original.sha256)
            with patch.object(survey_march,'VERSION',survey_march.VERSION+'-probe'):
                self.assertNotEqual(session.surveyed_catalog(first).sha256,original.sha256)
            self.assertEqual(join.call_count,5)
            self.assertIs(session.surveyed_catalog(session.world_catalog(first)),world)
            self.assertEqual(len(session._surveyed),2)
