"""Dated seat, court, route registration, and pre-relocation saves."""
import json
from math import ceil
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import march_preview, road_disasters, survey_march, world_campaign as world
from remake.campaign import Campaign
from remake.session import CampaignSession
from test_remake_survey_march import distance, find

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'game/data/campaigns'


class WesternRegions(TestCase):
    def test_tribute_does_not_annex_the_oases_or_preempt_the_cut(self):
        for month, expected in [(1, ('liuzhong','realm_xiyu')), (2, ('haitou','wei'))]:
            self.assertEqual(world.xiyu_opening(dict(start_year=222, start_month=month,
                                                     faction_rulers={'wei':1})), expected)
        self.assertEqual(world.xiyu_opening(dict(start_year=225,start_month=1,faction_rulers={})),
                         ('haitou','realm_xiyu'))
        cases=[('184-02','han','柳中城'),('221-07','realm_xiyu','柳中城'),
               ('225-07','wei','海頭城'),('249-01','wei','海頭城'),('279-11','wei','海頭城')]
        paths=[(DATA if d!='279-11' else DATA.parent/'supplements')/(d+'.json') for d,_,_ in cases]
        with patch.object(world,'station_pack',wraps=world.station_pack) as build:
            s=CampaignSession(paths,record_journal=False)
            for date,court,seat in cases+[cases[1]]:
                key='mainland'+date
                detail=s.preview_city(key,'xiyu')['city']
                self.assertEqual(detail['owner'],court)
                self.assertIn(seat,detail['history']['detail'])
                self.assertIn(seat,detail['history']['detail_ja'])
                if date=='279-11':
                    self.assertEqual(detail['owner_name'],'西晉')
                s.command('new',dict(scenario=key,full_world=True,seed=561,faction=court),s.revision)
                c=s.game.catalog
                self.assertEqual('realm_xiyu' in c.factions, court=='realm_xiyu')
                self.assertEqual(s.game.state.cities['xiyu'].owner,court)
                for k in ('qiuci','shanshan','yutian'):
                    self.assertEqual(s.game.state.cities[k].owner,'realm_'+k)
                self.assertEqual(c.data['initial_governors']['xiyu']['person_id'],'world-xiyu-chief')
                self.assertEqual(c.name(world.ROLES['xiyu']),'西域長史')
                chief=c.data['faction_rulers'][court]
                self.assertEqual(chief==world.ROLES['xiyu'],court=='realm_xiyu')
                save=s.export_save(compact=True)
                s.load_save(save,s.revision)
                self.assertEqual(save,s.export_save(compact=True))
            self.assertEqual(build.call_count,2)

    def test_station_roads_and_closures_match_in_both_directions(self):
        table=json.loads((ROOT/'game/map-xiyu.js').read_text().split('GameXiyu=')[1].strip()[:-1])
        s=CampaignSession([DATA/'208-10.json',DATA/'225-07.json'],record_journal=False)
        for opening,era in [('208-10','liuzhong'),('225-07','haitou')]:
            s.command('new',dict(scenario='mainland'+opening,full_world=True,seed=561,
                                  faction='observer',disaster_rules_version=18),s.revision)
            c=s.game.catalog
            self.assertEqual(table[era]['site'][2],c.map_cities['xiyu']['position'])
            self.assertEqual(c.data['city_coordinates']['xiyu'],table[era]['ll'])
            index=road_disasters.catalog_index(c)
            self.assertIs(index,road_disasters.catalog_index(c))
            self.assertIs(index.sections,road_disasters.road_index(True).sections)
            self.assertEqual(len(table[era]['roads']),4)
            for a,b,pieces,_ in table[era]['roads']:
                key=f'{a}:{b}:land'
                leg=find(c.data,key)
                self.assertEqual(leg['distance_km'],round(sum(distance(line) for _,line in pieces),1))
                speed=c.data['travel_rules']['speeds'][leg['terrain']]
                self.assertEqual(leg['days'],ceil((leg['distance_km']+leg['altitude_km'])/speed)+leg['bridge_days'])
                piece,=index.sections[key]
                parts,forward=march_preview.route_parts(leg,a,b)
                self.assertTrue(forward)
                self.assertEqual(march_preview.route_parts(leg,b,a),(parts,False))
                self.assertEqual(index.curves[piece],parts[0]['d'])
                self.assertIn(' '.join(map(str,table[era]['site'][2])),parts[0]['d'])
                closures=[dict(piece=piece,end=4)]
                with patch.object(road_disasters,'active',return_value=closures):
                    closed=march_preview._interruption(s.game.state,leg)
                self.assertEqual(closed['segments'][0]['d'],parts[0]['d'])

    def test_v8_retains_the_former_station_and_office(self):
        self.assertEqual(world.identity('x',8),'4aa2e82eaa53ae1fc3968a4ce3da930adb49eefcd294b778a4e3fc3cc939091a')
        for date in ['208-10','249-01']:
            s=CampaignSession([DATA/(date+'.json')],record_journal=False)
            base=s.game.catalog
            old=world.expand(base,s._world_pack,legacy=8)
            new=world.expand(base,s._world_pack,legacy=9)
            self.assertEqual([r for r in old.data['cities'] if r['id']!='xiyu'],
                             [r for r in new.data['cities'] if r['id']!='xiyu'])
            self.assertEqual(old.opening_garrisons,new.opening_garrisons)
            for prior,current in zip(old.data['travel_routes'],new.data['travel_routes'],strict=True):
                self.assertEqual(prior['id'],current['id'])
                self.assertEqual(prior!=current,'xiyu' in (prior['from'],prior['to']))
            for cat in (old,survey_march.apply(old)):
                game=Campaign(cat,record_journal=False)
                game.command('new',dict(faction='realm_xiyu',seed=561),0)
                save=game.export_save(compact=True)
                view=s.load_save(save,s.revision)
                self.assertEqual(s.game.catalog.data['city_coordinates']['xiyu'],[89.92,40.48])
                self.assertEqual(view['catalog']['xiyu_station'],'legacy')
                self.assertEqual(s.export_save(compact=True),save)
