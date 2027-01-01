"""Real opening, isolated failures and idempotency in the calendar and migration phases."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import (han_autonomy as han, seismic_recovery as recovery, refugees, industry,
                    city_economy, workforce, households, historical_women, women_debut)
from remake.session import CampaignSession
from test_remake_refugees import people

ROOT = Path(__file__).resolve().parents[1]


class LocalCivilianTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = CampaignSession([ROOT/'game/data/campaigns/184-02.json'],record_journal=False)
        cls.session.command('new',dict(seed=2026, faction='observer', full_world=True,
            disaster_rules_version=20, public_granary_version=1, historical_women=True,
            households=True, han_autonomy=True, agriculture=5, cattle_freight=True,
            industry=8, food=3, farmland=True, city_revenue=1),0)
        cls.game=cls.session.game

    def setUp(self):
        self.state=deepcopy(self.game.state)
        self.x=self.state.extension
        self.records=self.x[han.FIELD]['cities']

    def test_no_command_pool_and_same_month_reentry(self):
        t=self.state
        self.assertEqual(len(self.records),89)
        self.assertFalse(han.inhabited(t,'zhuya'))
        self.assertFalse(han.local(t,'xihe'))
        self.assertFalse(han.local(t,'henan'))
        self.assertEqual(han.host_room(self.game,t,'zhuya'),0)
        books=deepcopy(self.x['command_books'])
        t.month+=1
        city=t.cities['shujun']
        old=city.grain,city.gold
        with patch.object(recovery,'_neighbors',wraps=recovery._neighbors) as paths:
            han.settle(self.game,t)
            before=deepcopy(self.records),city.grain,city.gold
            han.settle(self.game,t)
            self.assertEqual(paths.call_count,1)
            self.assertEqual(before,(self.records,city.grain,city.gold))
        r=self.records['shujun']
        self.assertEqual(r['action'],'governance')
        self.assertEqual(old[0]-city.grain,r['ration'])
        self.assertEqual(old[1]-city.gold,r['cost'])
        pool=industry.pool(t)
        self.assertEqual(workforce.allocate(t,pool,city.id,workforce.index(t,pool))['jobs']['civic'],r['labor'])
        self.assertEqual(books,self.x['command_books'])
        self.assertEqual(t.extension['travel']['marches'],[])
        city.owner='han'
        self.assertFalse(han.local(t,city.id))
        t.month+=1
        han.settle(self.game,t)
        self.assertEqual((city.grain,city.gold),before[1:])
        self.assertEqual(self.records[city.id],han.account())

    def test_flood_arrival_and_closed_road_conserve_people(self):
        t=self.state
        before=people(t)
        with patch.object(recovery,'_neighbors',wraps=recovery._neighbors) as paths:
            refugees.advance(self.game,t,{'shujun':{'flood':3}})
            t.turn+=1
            refugees.advance(self.game,t,{})
            self.assertEqual(paths.call_count,1)
        site=recovery.sites(t)['shujun']
        party=site['flight']['transit']
        self.assertEqual(site['displaced'],8489)
        self.assertTrue(han.local(t,party['target']))
        self.assertEqual(people(t),before)
        closed=deepcopy(t)
        closed.turn+=1
        with patch.object(self.game,'_known_routes',return_value=[]):
            refugees.advance(self.game,closed,{})
        self.assertEqual(recovery.sites(closed)['shujun']['waiting'],8489)
        self.assertEqual(people(closed),before)
        t.turn+=1
        refugees.advance(self.game,t,{})
        self.assertEqual(site['moved'][party['target']],party['people'])
        self.assertEqual(people(t),before)

    def test_two_month_reserve_damage_war_and_bidirectional_intake(self):
        t=self.state
        key='guanghan'
        row=recovery._population(t,key)
        row['population']=180000
        city=t.cities[key]
        city.grain=2*han.needs(t,key)
        self.assertEqual(han.host_room(self.game,t,key),0)
        city.grain+=100000
        slots=han.host_room(self.game,t,key)
        self.assertGreater(slots,0)
        self.assertEqual(slots,1260)
        self.x['facilities']['cities'][key]['damage']=10
        self.assertLess(han.host_room(self.game,t,key),slots)
        self.x['facilities']['cities'][key]['damage']=0
        self.x['travel']['marches'].append(dict(kind='attack',target=key))
        self.assertEqual(han.host_room(self.game,t,key),0)
        self.x['travel']['marches'].clear()
        city.owner='han'
        self.assertEqual(han.host_room(self.game,t,key),1800)

    def test_relief_debits_and_hunger(self):
        t=self.state
        keys=['shujun','guanghan']
        src,dst=[t.cities[k] for k in keys]
        dst.grain=0
        totals=src.gold+dst.gold,src.grain
        han._trade(self.game,t,keys,self.records)
        self.assertGreater(dst.grain,0)
        self.assertEqual(totals,(src.gold+dst.gold,src.grain+dst.grain))
        self.assertGreaterEqual(src.grain,2*han.needs(t,src.id))
        dst.grain=0
        t.turn+=1
        t.day=11
        city_economy.settle_turn_grain(self.game,t)
        self.assertGreater(recovery.sites(t)[dst.id]['flight']['hunger'],0)

    def test_fixed_ids_family_and_age_boundaries(self):
        t=self.state
        cat=self.game.catalog
        self.assertEqual(len(cat.women),85)
        for pid in historical_women.IDS:
            i=cat.ids[pid]
            birth=cat.women[i].birth_year
            self.assertEqual(cat.women[i].service_year,birth+15)
            if t.year<birth+13:
                self.assertNotIn(i,t.officers)
            self.assertTrue(women_debut.early(cat,i,birth+13))
            self.assertTrue(women_debut.early(cat,i,birth+14))
            self.assertFalse(women_debut.early(cat,i,birth+15))
        parents,siblings,_=households.kin_index(t)
        self.assertIn('historical-lady-wu',parents['san14-candidate-0553'])
        self.assertIn('historical-lady-zhang',siblings['san14-candidate-0622'])
        self.assertNotIn('historical-lady-wu',households._kin()[0].get('san14-candidate-0553',()))
        self.assertEqual(historical_women.SURNAMES['historical-lady-qinghe'],'曹')
