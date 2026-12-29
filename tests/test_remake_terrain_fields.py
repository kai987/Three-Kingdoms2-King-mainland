"""Measured routes, district economies and one shared civilian ration bill."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from remake import agriculture, city_development as dev, city_economy as economy
from remake import farmland, grain_units, terrain_march as march, terrain_tables
from remake.campaign import Campaign
from remake.officers import OfficerProfile, GameRules, virtue_score
from remake.session import CampaignSession
from remake.strategic_ai import StrategicAI

ROOT = Path(__file__).resolve().parents[1]


class RoadTests(unittest.TestCase):
    def test_nominal_and_directional(self):
        speeds = dict(plain=30,steppe=30,farm=27,hill=23,gobi=21,desert=18,forest=18,
                      mountain=15,wetland=10,gorge=8)
        self.assertEqual(march.SPEED,speeds)
        key = ('sample',sum(speeds.values())*1000,0)
        parts = [(k,1,km*1000,0,0) for k,km in speeds.items()]
        raw = dict(id='sample',distance_km=key[1]//1000,mode='land',bridge_days=1)
        raw['from']='A'
        march.physical.cache_clear()
        with patch.dict(terrain_tables.ROADS,{key:parts}):
            def quote(col=march.STANDARD,month=4):
                return march.price({},raw,raw,month,col)
            self.assertEqual(quote()['days'],11)
            self.assertTrue(all(t==1000 for _,t in quote()['terrain_time'].values()))
            self.assertGreater(quote(month=7)['days'],11)
            self.assertLess(quote((100,7,0,0,0))['days'],11)
            self.assertGreater(quote((50,0,0,0,25))['days'],11)
            cavalry=quote((50,0,100,0,0))['terrain_time']
            self.assertLess(cavalry['plain'][1],1000)
            self.assertGreater(cavalry['gorge'][1],1000)
            self.assertEqual(march.physical.cache_info().misses,2)
            parts[0]=('plain',0,30000,3500,80)
            march.physical.cache_clear()
            forward=march.physical(key,False,4)[0][2]
            reverse=march.physical(key,True,4)[-1][2]
            self.assertGreater(forward,reverse)
            self.assertGreater(reverse,1)
        march.physical.cache_clear()

    def test_geometry(self):
        self.assertEqual(len(terrain_tables.ROADS),563)
        for (_,metres,_),parts in terrain_tables.ROADS.items():
            self.assertEqual(metres,sum(p[2] for p in parts))
            self.assertTrue(all(k in march.SPEED and 0<=g<=2 and m>0 for k,g,m,*_ in parts))

    def test_caps(self):
        self.assertEqual(GameRules().city_officer_capacity,100)
        self.assertEqual(virtue_score(dict(care=100,fairness=100,integrity=100,trust=100)),100)
        self.assertEqual(OfficerProfile(100,100,100,100,0).health_max,100)
        with self.assertRaises(ValueError):
            OfficerProfile(101,100,100,100,0)


class DistrictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        session=CampaignSession([ROOT/'game/data/campaigns/208-10.json'],record_journal=False)
        rules=json.loads((ROOT/'docs/verification/map-567/rules.json').read_text())
        cls.view=session.command('new',dict(rules,seed=18402,faction='wei',agriculture=5,
            full_world=True,terrain_march=True,farmland=True),0)
        cls.catalog=session.game.catalog
        cls.opening=session.game.state

    def setUp(self):
        self.game=Campaign(self.catalog)
        self.state=self.game.state=self.opening.fork_for_turn()
        self.rows=self.state.extension['city_development']['cities']
        ctx=grain_units.using(self.state)
        ctx.__enter__()
        self.addCleanup(ctx.__exit__,None,None,None)

    def test_dispatch_preview_reload(self):
        g,s=self.game,self.state
        from remake.march_preview import preview_logistics
        answer=preview_logistics(g,s,'wei','zhao',[520],'land','transfer',0,0,0)
        quote=answer['primary']
        self.assertEqual(set(quote['routes'][0]['terrain_time']),{'farm','plain'})
        self.assertTrue(answer['minimum']['routes'][0]['column'])
        g._queue_march(s,s.cities['wei'],s.cities['zhao'],[520],'transfer','land')
        saved=s.extension['travel']['marches'][0]['quote']
        self.assertEqual(saved['routes'],quote['routes'])
        self.assertEqual(saved['days'],quote['days'])
        copy=Campaign(self.catalog)
        copy.load_save(g.export_save(compact=True),0)
        self.assertEqual(copy.to_dict(),g.to_dict())
        saved['routes'][0]['terrain_time']['farm'][0]+=1
        with self.assertRaises(ValueError):
            g.validate(s)

    def test_same_turn_reprices_army(self):
        g,s=self.game,self.state
        ai=StrategicAI(g,s)
        a,b=s.cities['wei'],s.cities['zhao']
        def leg():
            return ai.quote(a,b,'land',adjacent=False,officers=[520])['routes'][0]
        with patch.object(g,'_travel_path',wraps=g._travel_path) as calls:
            old=leg()
            self.assertEqual(leg(),old)
            self.assertEqual(calls.call_count,1)
            s.officers[520].tier=(s.officers[520].tier+1)%8
            revised=leg()
            self.assertNotEqual(revised['terrain_time'],old['terrain_time'])
            self.assertEqual(calls.call_count,2)
        self.assertEqual(march.extra_train(s,[520],0),0)
        heavy=ai.quote(a,b,'land',adjacent=True,officers=[520],stores=50000)['routes'][0]
        self.assertGreater(heavy['column'][-1],revised['column'][-1])

    def test_pasture_and_mixed(self):
        g,s=self.game,self.state
        self.assertEqual(agriculture.options(g,s,s.cities['danhan']),())
        for k in ('danhan','buyeo','wei'):
            f=self.view['catalog']['city_agriculture'][k]['fields']
            self.assertEqual(f['farm']+f['pasture'],f['area'])
            self.assertLessEqual(f['required_workers'],self.rows[k]['population'])
        self.assertEqual([self.view['catalog']['city_agriculture'][k]['fields']['system']
                          for k in ('danhan','buyeo','wei')],['pasture','mixed','farm'])
        g._ai_routes=(g.catalog.data,{})
        def estimate(k,m):
            return economy._normal_income(g,k,s,(208,m),1)['grain']
        with patch.object(farmland,'potential',wraps=farmland.potential) as fn:
            summer=estimate('danhan',7)
            self.assertEqual(summer,estimate('danhan',7))
            self.assertEqual(fn.call_count,1)
            self.assertGreater(summer,estimate('danhan',1))
            self.assertEqual(fn.call_count,2)
            self.rows['danhan']['cropland']//=2
            self.assertLess(estimate('danhan',7),summer)
            self.assertEqual(fn.call_count,3)
        s.cities['danhan'].owner='wei'
        dev.synchronize(g,s)
        self.assertEqual(farmland.district(g,'danhan').share,100)
        self.assertEqual(agriculture.options(g,s,s.cities['danhan']),())

    def test_population_and_storage(self):
        g,s=self.game,self.state
        key='wei'
        row=self.rows[key]
        row['population']=2_200_000
        g.validate(s)
        before=economy.monthly_income(g,key,s)['grain']
        row['population']+=100_000
        self.assertEqual(economy.monthly_income(g,key,s)['grain'],before)
        s.day=11
        city=s.cities[key]
        total=economy.garrison_grain(g,s)[key]+economy.civilian_grain(row['population'],dev.town_level(g,s,key),state=s)
        city.grain=economy.turn_rations(total,1)
        economy.settle_turn_grain(g,s)
        self.assertEqual(city.grain,0)
        self.assertEqual(row['population'],2_300_000)
        s.day=21
        economy.settle_turn_grain(g,s)
        self.assertLess(row['population'],2_300_000)

    def test_expansion_at_local_grade_limit(self):
        g,s=self.game,self.state
        k='wei'
        row=self.rows[k]
        d=farmland.district(g,k)
        row.update(cropland=d.capacity-1,land=farmland.limit(g,k),governance=100)
        offer=dev.quote(g,s,k,520,'develop_land')
        self.assertEqual((offer['gain_max'],offer['area_min'],offer['area_max']),(0,1,1))
        receipt=dev.execute(g,s,dict(city=k,actor=520,kind='develop_land'),'wei')
        self.assertEqual((receipt['area_gain'],row['cropland']),(1,d.capacity))
        g.validate(s)
        row['cropland']+=1
        with self.assertRaises(ValueError):
            g.validate(s)
