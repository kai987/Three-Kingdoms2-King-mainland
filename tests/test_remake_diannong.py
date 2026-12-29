"""The two districts split once, preserving the live campaign and its older saves."""
from pathlib import Path
import unittest
from unittest.mock import patch

from remake import agriculture, city_development, disaster_costs, farmland, survey_march, terrain_march
from remake.campaign import Campaign, Catalog
from remake.diannong import SEATS
from remake.diannong_data import HOSTS, SHAPES
from remake.map_presentation import city_names, map_names
from remake.session import CampaignSession

ROOT = Path(__file__).resolve().parents[1]/'game/data'
OPTIONS = dict(seed=2026, agriculture=5, terrain_march=True, farmland=True, cattle_freight=True)


def path(scenario):
    return ROOT/('supplements' if scenario=='279-11' else 'campaigns')/(scenario+'.json')


class Seats(unittest.TestCase):
    def test_current_date_for_titles_and_pins(self):
        catalog = Catalog(path('279-11'), playable=True)
        data = catalog.data
        for y,m,seat,title,short in (
            (196,9,'xiangcheng','襄城','襄城'),
            (196,10,'xiangcheng','襄城典農中郎將','襄城'),
            (263,12,'xiangcheng','襄城典農中郎將','襄城'),
            (264,1,'xiangcheng','襄城郡','襄城'),
            (233,12,'piling','毗陵','毗陵'),
            (234,1,'piling','毗陵典農校尉','毗陵'),
            (280,12,'piling','毗陵典農校尉','毗陵'),
            (281,1,'piling','毗陵郡','毗陵'),
            (310,12,'piling','毗陵郡','毗陵'),
            (311,1,'piling','晉陵郡','晉陵')):
            with self.subTest(y=y,m=m):
                names = city_names(catalog,y,m)
                self.assertEqual(names[seat],title)
                self.assertEqual(map_names(data,y,m,names,data['city_profiles']).get(seat,title),short)
        self.assertIn('武進、雲陽',data['city_history']['piling']['detail'])
        self.assertIn('定陵、昆陽、舞陽、父城、郟、繁昌',data['city_history']['xiangcheng']['detail'])

    def test_no_double_assignment_or_stock_creation(self):
        for opening, key in [('227-02','piling'), ('263-05','xiangcheng')]:
            c = survey_march.apply(Catalog(path(opening), playable=True))
            parent,year,*_ = SEATS[key]
            for player in ('observer','wu'):
                with self.subTest(opening=opening,player=player):
                    game = Campaign(c,record_journal=False)
                    game.command('new',dict(OPTIONS,faction=player),0)
                    s = game.state
                    s.year,s.month=year-1,12
                    game._open_dated_cities(s)
                    self.assertNotIn(key,s.cities)
                    # The historical parent has changed hands and has uneven stocks.
                    city=s.cities[parent]
                    city.owner='shu'
                    city.gold,city.grain,city.reserves=801,10457,381
                    rows=s.extension['city_development']['cities']
                    rows[parent]['population']=35900
                    epoch=c.data['start_year']*100+c.data['start_month']
                    host=HOSTS[SHAPES[epoch][key]]
                    original=farmland.district(game,host,s)
                    cells=disaster_costs.district_cells(c.data,host,s)
                    rows[host]['cropland']=original.capacity
                    rng=s.rng.state,s.rng.draws
                    s.year,s.month=year,1
                    with patch.object(farmland,'transfer',wraps=farmland.transfer) as transfer:
                        game._open_dated_cities(s)
                        game._open_dated_cities(s)
                        city_development.synchronize(game,s)
                        self.assertEqual(transfer.call_count,1)
                    self.assertEqual(s.cities[key].owner,'shu')
                    for field,value in [('gold',801),('grain',10457),('reserves',381)]:
                        self.assertEqual(getattr(s.cities[key],field),value//4)
                        self.assertEqual(getattr(city,field)+getattr(s.cities[key],field),value)
                    self.assertEqual(rows[key]['population'],8900)
                    self.assertEqual(rows[parent]['population']+rows[key]['population'],35900)
                    self.assertEqual(sum(rows[k]['cropland'] for k in (key,host)),original.capacity)
                    self.assertEqual(sum(farmland.district(game,k,s).surface for k in (key,host)),original.surface)
                    self.assertEqual(sum(disaster_costs.district_cells(c.data,k,s) for k in (key,host)),cells)
                    self.assertEqual(rng,(s.rng.state,s.rng.draws))
                    self.assertFalse(s.cities[key].roster.officer_ids)

    def test_reform_does_not_create_an_extra_farm(self):
        game = Campaign(survey_march.apply(Catalog(path('196-06'),playable=True)))
        game.command('new',dict(OPTIONS,faction='wei'),0)
        state=game.state
        city=state.cities['yingchuan']
        state.month=9
        self.assertNotEqual(agriculture.example(game,state,city),'xiangcheng_office')
        state.month=10
        agriculture.promote(game,state)
        self.assertEqual(agriculture.example(game,state,city),'xiangcheng_office')
        self.assertNotIn('xiangcheng',state.cities)
        state.year,state.month=264,1
        agriculture.promote(game,state)
        self.assertNotIn('yingchuan',state.extension['agriculture']['policies'])
        self.assertNotEqual(agriculture.example(game,state,city),'xiangcheng_office')
        self.assertEqual(len(set(game.catalog.active_city_ids(264,1))-set(game.catalog.active_city_ids(263,12))),1)

    def test_road_measurement_and_direction_cache(self):
        terrain_march.physical.cache_clear()
        for opening, crossing in [('184-02',0), ('263-05',1)]:
            catalog=Catalog(path(opening),playable=True)
            r=next(x for x in catalog.data['travel_routes'] if x['to']=='xiangcheng')
            self.assertEqual(r['bridge_days'],crossing)
            ident=r['id'],round(r['distance_km']*1000),r['peak_m']
            for reverse in (True,False):
                parts=terrain_march.physical(ident,reverse,1)
                self.assertIs(parts,terrain_march.physical(ident,reverse,1))
                self.assertEqual(sum(p[1] for p in parts),ident[1])
        self.assertEqual(terrain_march.physical.cache_info().misses,4)

    def test_legacy_and_current_rosters_do_not_leak_when_switching_saves(self):
        for full in (True,False):
            filename = path('279-11')
            session=CampaignSession([filename],record_journal=False)
            base=Catalog(filename,playable=True,previous_seats=True)
            old=Campaign(session.surveyed_catalog(session.world_catalog(base) if full else base),record_journal=False)
            opts=dict(OPTIONS, faction='wu', full_world=full)
            old.command('new',opts,0)
            session.command('new',opts,0)
            current=session.export_save(compact=True)
            for game,active in ((old,False),(None,True)):
                save=game.export_save(compact=True) if game else current
                session.load_save(save,session.revision)
                self.assertEqual(session.export_save(compact=True),save)
                self.assertEqual(set(session.game.state.cities)&SEATS.keys(),set(SEATS) if active else set())
