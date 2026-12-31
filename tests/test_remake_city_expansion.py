"""Playable 266-map additions in historical and hypothetical campaign openings."""
from collections import Counter
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'game')]
from build_campaigns import apply_patch
from remake import diplomacy
from remake.campaign import Campaign, Catalog
from remake.city_economy import apply_opening_sizes
from remake.map_presentation import city_names
from remake.march_core import using_backend


ALWAYS_ACTIVE_ADDITIONS = {
    'hefei', 'guangling', 'chaisang', 'xicheng', 'shangyong', 'yiling',
    'shuofang', 'wuyuan', 'yunzhong', 'donglai', 'langya', 'taishan', 'xuantu',
}
FACTION_CAPITALS = {'liucheng', 'guonei'}
SETTLEMENT_SITES = {'luzon'}
FOUNDINGS = {'changli': (244, 9), 'pingyang': (247, 5), 'hengyang': (257, 2),
             'xiangdong': (257, 2), 'jianping': (260, 1),
             'nanan': (188, 1), 'xinping': (194, 12), 'beidi': (220, 11), 'guangwei': (234, 2)}
ADDITIONS = ALWAYS_ACTIVE_ADDITIONS | FACTION_CAPITALS | FOUNDINGS.keys() | SETTLEMENT_SITES


def read(path):
    return json.loads((ROOT / path).read_bytes())


class Headless(Campaign):
    def view(self):
        return {'revision': self.revision}


class CityExpansionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = read('game/config/campaigns/shared.json')['catalog']
        cls.city_scale = read('game/config/city-scale-rules.json')
        index = read('game/config/campaigns/index.json')
        cls.entries = {row['id']: row for row in index['scenarios']}
        cls.catalogs = {
            scenario: Catalog(ROOT / 'game/data/campaigns' / (scenario.removeprefix('mainland') + '.json'))
            for scenario in cls.entries
        }
        cls.plan = read('game/config/campaigns/city-expansion-openings.json')['scenarios']
        cls.chronology = read('game/config/campaigns/city-chronology-openings.json')
        cls.commanderies = read('game/config/campaigns/commandery-history.json')['new_sites']
        cls.shu_openings = read('game/config/campaigns/early-shu-openings.json')

    def start(self, scenario, faction=None):
        catalog = self.catalogs[scenario]
        game = Headless(catalog)
        game.command('new', {'faction': faction or next(iter(catalog.factions)),
                             'seed': 2026, 'difficulty': 'normal'}, 0)
        return game

    def test_all_29_openings_preserve_legacy_locations_and_use_dated_rosters(self):
        self.assertEqual(len(self.catalogs), 29)
        self.assertEqual(set(self.plan), set(self.catalogs))
        legacy = {row['id']: row['position'] for row in self.shared['cities']}
        for scenario, catalog in self.catalogs.items():
            date = (catalog.data['start_year'], catalog.data['start_month'])
            with self.subTest(scenario=scenario):
                source = read('game/config/campaigns/' + self.entries[scenario]['file'])
                original = apply_patch(self.shared, source.get('overrides', {}))
                apply_opening_sizes(original, self.city_scale)
                expected = ALWAYS_ACTIVE_ADDITIONS | {city for city, opening in FOUNDINGS.items() if opening <= date}
                plan = self.plan[scenario]
                self.assertEqual(set(plan['owners']), expected)
                game = self.start(scenario)
                state = game.state
                reviewed_owners = {key: owner for key, owner in self.chronology['owners'][scenario].items()
                                   if owner is not None}
                active = set(original['active_cities']) | expected | FACTION_CAPITALS | reviewed_owners.keys() | SETTLEMENT_SITES
                if date < (204, 1):
                    active.remove('daifang')
                if (193, 12) <= date < (214, 1) or date >= (220, 11):
                    active.add('guangwei')
                self.assertEqual(set(state.cities) - self.commanderies.keys(), active)
                self.assertEqual(set(state.cities), set(catalog.active_city_ids(*date)))
                self.assertEqual(set(catalog.map_cities), set(legacy) | ADDITIONS | self.commanderies.keys())
                self.assertEqual({key: catalog.map_cities[key]['position'] for key in legacy}, legacy)
                self.assertEqual({key: catalog.data['city_coordinates'][key] for key in legacy},
                                 self.shared['city_coordinates'])
                legacy_owners = original['initial_owners'] | reviewed_owners
                unrelated = legacy_owners.keys() - {'daifang', 'lelang'}
                self.assertEqual({key: state.cities[key].owner for key in unrelated},
                                 {key: legacy_owners[key] for key in unrelated})
                reserve_transfers = Counter()
                if date > tuple(self.shu_openings['after']):
                    for person, posting in self.shu_openings['people'].items():
                        if date <= tuple(posting['last_opening']):
                            city = posting.get('stations', {}).get(scenario, catalog.factions['shu']['city'])
                            row = next(row for row in catalog.data['initial_officers']
                                       if row['person_id'] == person)
                            self.assertEqual((row['city'], row['troops']), (city, 300))
                            reserve_transfers[city] += 300
                for city, troops in reserve_transfers.items():
                    original['initial_city_resources'][city]['reserves'] -= troops
                for field in ('initial_city_resources', 'city_income'):
                    self.assertEqual({key: catalog.data[field][key] for key in legacy}, original[field])
                opening = dict(plan['owners'])
                if scenario == 'mainland200-01':
                    opening['hefei'] = 'wei'
                self.assertEqual({key: state.cities[key].owner for key in expected}, opening)
                for city in ('donglai', 'langya', 'taishan', 'xuantu'):
                    self.assertEqual(catalog.data['initial_city_resources'][city], plan['resources'][city])
                    if note := plan.get('opening_notes', {}).get(city):
                        self.assertEqual(catalog.data['city_history'][city]['opening']['note'], note)
                for city in expected | FACTION_CAPITALS | reviewed_owners.keys() | SETTLEMENT_SITES | {'gaoliang', 'xiping'}:
                    self.assertTrue(set(game._neighbors(city, state)).intersection(state.cities), city)
                    self.assertTrue(game._city_occupancy(state, state.cities[city]) <= 99, city)
                    if state.cities[city].owner == 'neutral':
                        self.assertEqual(state.cities[city].roster.officer_ids, [])
                governor_cities = {post['person_id']: city for city, post in catalog.data['initial_governors'].items()}
                for city, people in plan['garrisons'].items():
                    for person in people:
                        officer = state.officers[catalog.ids[person]]
                        station = state.cities[governor_cities.get(person, city)]
                        self.assertIn(catalog.ids[person], station.roster.officer_ids)
                        self.assertEqual(officer.faction_id, station.owner)
                        self.assertTrue(officer.alive)
                self.assertEqual(state.rng.draws, 0)

    def test_reviewed_old_county_roads_owners_and_historical_garrisons(self):
        for scenario, city, owner, people in [
            ('mainland184-02', 'wuchang', 'neutral', ()),
            ('mainland196-06', 'jianan', 'wang_lang', ()),
            ('mainland208-10', 'wuchang', 'wu', ('0303',)),
            ('mainland234-02', 'wuchang', 'wu', ('0902',)),
            ('mainland238-01', 'wuchang', 'wu', ('0902',)),
            ('mainland249-01', 'wuchang', 'wu', ('0430', '0985')),
        ]:
            with self.subTest(scenario=scenario, city=city):
                game = self.start(scenario)
                state = game.state
                self.assertEqual(state.cities[city].owner, owner)
                people = {'san14-candidate-' + person for person in people}
                self.assertEqual({state.officers[i].person_id for i in state.cities[city].roster.officer_ids}, people)
                self.assertEqual({p['person_id'] for p in game.catalog.data['city_history'][city]['garrisons']}, people)
        for chapter, origin, destination, mode in [
            ('mainland184-02', 'jiangxia', 'wuchang', 'land'),
            ('mainland184-02', 'qichun', 'wuchang', 'river'),
            ('mainland196-06', 'poyang', 'jianan', 'land'),
            ('mainland217-07', 'xindu', 'jianan', 'land'),
            ('mainland263-05', 'linhai', 'jianan', 'land'),
        ]:
            with self.subTest(chapter=chapter, origin=origin, destination=destination):
                game = self.start(chapter)
                quote = game._travel_path(game.state, origin, destination, game.state.cities[origin].owner,
                                          mode, adjacent=True)
                self.assertEqual(quote['path'], [origin, destination])
                self.assertGreater(quote['days'], 0)

    def test_primary_source_garrisons_and_late_ownership(self):
        guandu = self.start('mainland200-01')
        self.assertEqual(guandu.state.cities['hefei'].owner, 'wei')
        self.assertEqual(guandu.catalog.data['city_history']['hefei']['opening']['owner'], 'wei')
        liu_fu = guandu.catalog.ids['san14-candidate-0956']
        self.assertEqual(guandu.state.officers[liu_fu].faction_id, 'wei')
        self.assertNotIn(liu_fu, guandu.state.cities['runan'].roster.officer_ids)
        self.assertEqual(guandu.state.cities['hefei'].roster.officer_ids, [liu_fu])
        self.assertEqual(guandu.catalog.data['initial_governors']['hefei']['person_id'], 'san14-candidate-0956')
        for scenario, city, owner, people in [
            ('mainland202-06', 'hefei', 'wei', ('0956',)),
            ('mainland215-08', 'hefei', 'wei', ('0663', '0913', '0102')),
            ('mainland219-07', 'xicheng', 'shu', ('0455',)),
            ('mainland219-07', 'shangyong', 'shu', ('0463',)),
            ('mainland249-01', 'chaisang', 'wu', ('0900',)),
            ('mainland263-05', 'yiling', 'wu', ('0833',)),
            ('mainland263-05', 'hefei', 'wei', ('0650',)),
        ]:
            with self.subTest(scenario=scenario, city=city):
                game = self.start(scenario, owner)
                roster = game.state.cities[city].roster.officer_ids
                self.assertEqual(game.state.cities[city].owner, owner)
                self.assertLessEqual({'san14-candidate-' + person for person in people},
                                     {game.state.officers[ident].person_id for ident in roster})
        late = self.start('mainland263-05').state
        self.assertEqual({city: late.cities[city].owner for city in FOUNDINGS},
                         dict(changli='wei', pingyang='wei', hengyang='wu', xiangdong='wu', jianping='wu',
                              nanan='wei', xinping='wei', beidi='wei', guangwei='wei'))

    def test_xuantu_is_present_before_and_after_the_238_conquest(self):
        for scenario, catalog in self.catalogs.items():
            date = (catalog.data['start_year'], catalog.data['start_month'])
            if date < (190, 1):
                owner = 'han'
            elif date <= (238, 1):
                owner = 'gongsun'
            else:
                owner = 'wei'
            with self.subTest(scenario=scenario):
                self.assertIn('xuantu', catalog.active_city_ids(*date))
                self.assertEqual(catalog.data['initial_owners']['xuantu'], owner)
                self.assertEqual(city_names(catalog, *date)['xuantu'], '玄菟')
                self.assertEqual(catalog.map_cities['xuantu']['position'], [1232, 29])
                self.assertEqual(catalog.map_cities['liaodong']['position'], [1194, 78])
                for field in ('gold', 'grain', 'reserves'):
                    self.assertGreater(catalog.data['initial_city_resources']['xuantu'][field], 0)

    def test_liucheng_hosts_liaoxi_wuhuan_until_the_207_campaign(self):
        for scenario, catalog in self.catalogs.items():
            date = (catalog.data['start_year'], catalog.data['start_month'])
            prewar = date < (207, 9)
            with self.subTest(scenario=scenario):
                self.assertIn('liucheng', catalog.active_city_ids(*date))
                self.assertEqual(catalog.map_cities['liucheng']['position'], [1074, 50])
                self.assertEqual(catalog.data['initial_owners']['liucheng'], 'wuhuan' if prewar else 'wei')
                self.assertEqual('wuhuan' in catalog.factions, prewar)
                if prewar:
                    ruler = ('0201' if date < (194, 6) else '0740' if date < (202, 6) else '0996')
                    pid = 'san14-candidate-' + ruler
                    self.assertEqual(catalog.factions['wuhuan']['city'], 'liucheng')
                    self.assertEqual(catalog.data['faction_rulers']['wuhuan'], catalog.ids[pid])
                    self.assertIn((pid, 'liucheng', True),
                                  {(row['person_id'], row['city'], row.get('ruler'))
                                   for row in catalog.data['initial_officers']})
        guest = 'san14-candidate-0996'
        self.assertEqual(self.catalogs['mainland184-02'].data['appearance_locations'][guest], 'liucheng')
        postwar = self.catalogs['mainland207-09'].data['initial_free_officers']
        self.assertIn((guest, 'liaodong'), {(row['person_id'], row['city']) for row in postwar})

    def test_wuhuan_opening_treaties_use_runtime_diplomacy_and_save(self):
        for scenario, ally in (('mainland188-06', 'zhang_chun'), ('mainland200-01', 'yuan_shao')):
            with self.subTest(scenario=scenario):
                game = self.start(scenario, 'wuhuan')
                self.assertTrue(diplomacy.allied(game.state, 'wuhuan', ally))
                self.assertTrue(diplomacy.allied(game.state, ally, 'wuhuan'))
                self.assertEqual(diplomacy.expiry(game.state, 'wuhuan', ally), game.state.turn + 36)
                state = game.export_save()
                loaded = Headless(game.catalog)
                loaded.load_save(state, 0)
                self.assertTrue(diplomacy.allied(loaded.state, 'wuhuan', ally))
                self.assertEqual(loaded.export_save(), state)

    def test_named_wuhuan_officers_follow_their_reviewed_opening_windows(self):
        leaders = {'historical-wuhuan-nanlou': 650, 'historical-wuhuan-supuyan': 600,
                   'historical-wuhuan-wuyan': 550}
        late = 'historical-wuhuan-sufuwan'
        people = leaders.keys() | {late}
        for scenario, catalog in self.catalogs.items():
            date = (catalog.data['start_year'], catalog.data['start_month'])
            actual = {row['person_id']: (row['city'], row['troops'])
                      for row in catalog.data['initial_officers'] if row['person_id'] in people}
            expected = dict(leaders) if (188, 6) <= date < (207, 9) else {}
            if (202, 6) <= date < (207, 9):
                expected[late] = 450
            with self.subTest(scenario=scenario):
                self.assertEqual(actual, {pid: ('liucheng', troops) for pid, troops in expected.items()})
                self.assertTrue(all(catalog.data['era_assignments'][pid]['faction'] == 'wuhuan' for pid in expected))
                self.assertFalse(people & {row['person_id'] for row in catalog.data['initial_free_officers']})
                if 'wuhuan' in catalog.factions:
                    self.assertEqual(catalog.factions['wuhuan']['name'], '乌桓')
        game = self.start('mainland202-06', 'wuhuan')
        biographies = read('game/assets/officer-biographies.json')['people']
        for pid in people:
            self.assertEqual(game.state.officers[game.catalog.ids[pid]].faction_id, 'wuhuan')
            self.assertEqual(biographies[pid]['kind'], 'historical')
            self.assertEqual(len(biographies[pid]['sources']), 2)

    def test_both_era_name_cutovers_keep_the_same_city_ids(self):
        catalog = self.catalogs['mainland263-05']
        for city, date, expected in [
            ('yiling', (221, 7), '夷陵'),
            ('yiling', (222, 12), '夷陵'),
            ('yiling', (223, 1), '西陵'),
            ('hepu', (227, 12), '合浦'),
            ('hepu', (228, 1), '珠官'),
            ('hepu', (249, 1), '珠官'),
            ('hepu', (258, 9), '珠官'),
            ('hepu', (258, 10), '合浦'),
            ('hepu', (263, 5), '合浦'),
            ('langya', (184, 2), '琅邪国'),
            ('langya', (194, 6), '琅邪郡'),
            ('langya', (207, 9), '琅邪国'),
            ('langya', (217, 7), '琅邪郡'),
            ('langya', (234, 2), '琅邪国'),
        ]:
            with self.subTest(city=city, date=date):
                self.assertEqual(city_names(catalog, *date)[city], expected)

    def _border_quote(self, game, source, target, mode):
        state = game.state
        owner = state.cities[source].owner
        quote = game._travel_path(state, source, target, owner, mode, adjacent=True)
        if mode == 'land' and {source, target} in ({'liaodong', 'xuantu'}, {'liaodong', 'lelang'}):
            # The physical road remains, but unallied Goguryeo blocks transit.
            self.assertEqual(state.cities['guonei'].owner, 'goguryeo')
            self.assertIsNone(quote)
            with patch.object(state.cities['guonei'], 'owner', owner):
                quote = game._travel_path(state, source, target, owner, mode, adjacent=True)
        self.assertIsNotNone(quote)
        return quote

    def test_active_expansion_routes_have_contiguous_geometry_and_real_quotes(self):
        with using_backend('python'):
            game = self.start('mainland263-05')
            active = set(game.state.cities)
            roads = {city for city in ADDITIONS if any(
                route['mode'] == 'land' and city in (route['from'], route['to'])
                and {route['from'], route['to']} <= active for route in game._known_routes(game.state))}
            self.assertEqual(roads, ADDITIONS - SETTLEMENT_SITES)
            for source, target, mode in [
                ('hefei', 'danyang', 'land'), ('guangling', 'danyang', 'river'),
                ('chaisang', 'qichun', 'river'), ('xicheng', 'hanzhong', 'river'),
                ('shangyong', 'xincheng', 'land'), ('yiling', 'yidu', 'river'),
                ('yingchuan', 'xiangyang', 'land'), ('taiyuan', 'pingyang', 'land'),
                ('pingyang', 'hedong', 'land'),
                ('hengyang', 'changsha', 'river'), ('xiangdong', 'hengyang', 'river'),
                ('jianping', 'badong', 'river'),
                ('beihai', 'donglai', 'land'), ('beihai', 'langya', 'land'),
                ('langya', 'donghai', 'land'), ('jinan', 'taishan', 'land'),
                ('taishan', 'shanyang', 'land'), ('taishan', 'langya', 'land'),
                ('liaodong', 'xuantu', 'land'), ('xuantu', 'liaodong', 'land'),
                ('liaoxi', 'liucheng', 'land'), ('liucheng', 'liaoxi', 'land'),
                ('yizhou', 'luzon', 'sea'), ('luzon', 'yizhou', 'sea'),
            ]:
                with self.subTest(source=source, target=target, mode=mode):
                    route = next(route for route in game._known_routes(game.state)
                                 if {route['from'], route['to']} == {source, target}
                                 and route['mode'] == mode)
                    points = route['draw']
                    positions = game.catalog.map_cities
                    self.assertEqual(points[0]['points'][0], positions[route['from']]['position'])
                    self.assertEqual(points[-1]['points'][-1], positions[route['to']]['position'])
                    for first, second in zip(points, points[1:]):
                        self.assertEqual(first['points'][-1], second['points'][0])
                    quote = self._border_quote(game, source, target, mode)
                    self.assertGreater(quote['days'], 0)
                    self.assertGreater(quote['distance_km'], 0)
                    if mode == 'river':
                        self.assertEqual(quote['path'], [source, target])
                        self.assertEqual(quote['modes'], ['river'])
                        self.assertIsNone(quote['routes'][0]['hazard'])

    def test_lulong_branches_to_liucheng_and_lelang_keeps_its_direct_road(self):
        with using_backend('python'):
            game = self.start('mainland207-09', 'wei')
            state = game.state
            known = game._known_routes(state)
            routes = {r['id']: r for r in known}
            mountain = routes['yuyang:liucheng:land']
            self.assertEqual(mountain['terrain'], 'mountain')
            self.assertEqual(mountain['draw'][0], routes['yuyang:liaoxi:lulong:land']['draw'][0])
            self.assertEqual(mountain['draw'][0]['points'][-1], mountain['draw'][1]['points'][0])
            # Base journey plus one day at each surveyed crossing.
            for a, b, days in (('yuyang', 'liucheng', 36+1), ('liaodong', 'lelang', 15+3)):
                for origin, target in ((a, b), (b, a)):
                    with self.subTest(origin=origin, target=target):
                        quote = self._border_quote(game, origin, target, 'land')
                        self.assertEqual((quote['path'], quote['days']), ([origin, target], days))
            self.assertEqual(sum(r['mode'] == 'land' and {r['from'], r['to']} == {'lelang', 'liaodong'}
                                 for r in known), 1)
            early = self.start('mainland202-06')
            self.assertNotIn(mountain['id'], {r['id'] for r in early._known_routes(early.state)})

    def test_liaoxi_coast_has_one_corridor_and_uses_changli_only_when_active(self):
        trunk = 'liaodong:liaoxi:land'
        for scenario, stops in [('mainland238-01', ['liaoxi']),
                                ('mainland249-01', ['changli', 'liaoxi'])]:
            with self.subTest(scenario=scenario), using_backend('python'):
                game = self.start(scenario)
                state = game.state
                # Find exactly the playable sections of the single painted road.
                coast = [route for route in game._known_routes(state)
                         if route.get('parent_route') == trunk]
                chain = ['liaodong', *stops]
                self.assertEqual([(route['from'], route['to']) for route in coast],
                                 list(zip(chain, chain[1:])))
                self.assertTrue(all('draw' not in route for route in coast))
                self.assertEqual(len([route for route in game.catalog.data['travel_routes']
                                      if route['id'] == trunk]), 1)
                owner = state.cities['liaodong'].owner
                self.assertTrue(game._travel_path(state, 'liaodong', stops[0], owner,
                                                  'land', adjacent=True))
                self.assertEqual(bool(game._travel_path(state, 'liaodong', 'liaoxi', owner,
                                                       'land', adjacent=True)), len(stops) == 1)
                self.assertEqual(bool(game._travel_path(state, 'taiyuan', 'pingyang',
                                                       state.cities['taiyuan'].owner,
                                                       'land', adjacent=True)), len(stops) > 1)


if __name__ == '__main__':
    unittest.main()
