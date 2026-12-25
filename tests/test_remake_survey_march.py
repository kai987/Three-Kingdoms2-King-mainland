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
            self.assertEqual(join.call_count,2)
            self.assertEqual(new,session.export_save(compact=True))
