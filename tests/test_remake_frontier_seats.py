"""Named frontier settlements, preserved save graphs and the two Shu corridors."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from remake import grain_units, public_works, shu_roads, terrain_march, world_campaign as world
from remake.campaign import Campaign, Catalog
from remake.frontier_openings import OPENINGS
from remake.session import CampaignSession

FILE = Path(__file__).resolve().parents[1]/'game/data/campaigns/234-02.json'


class FrontierSeats(TestCase):
    def test_legacy_catalogues_and_unchanged_save(self):
        session = CampaignSession([FILE], record_journal=False)
        base = session.game.catalog
        former = world.expand(base, session._world_pack, legacy=13)
        self.assertEqual(former.sha256, '27bdb4bb24674aed75218bdc8d8336924b9e7d115b1b970e493bf5c729a3d2fc')
        self.assertEqual(world.expand(base, session._world_pack, legacy=12).sha256,
                         'ff32c9dc2aee86e1fe669ec17de23364318505c4c65342e42642593b2cb792e7')
        early = world.expand(Catalog(FILE, playable=True, previous_seats=True), session._world_pack, legacy=13)
        for catalog in (former, early, Catalog(FILE, playable=True, previous_roads=True)):
            game = Campaign(session.surveyed_catalog(catalog), record_journal=False)
            game.command('new', dict(seed=2026, faction='wu'), 0)
            save = game.export_save(compact=True)
            session.load_save(save, session.revision)
            self.assertEqual(session.export_save(compact=True), save)
            self.assertFalse(session.game.catalog.data.get('chencang_road'))
        self.assertTrue(base.data['chencang_road'])
        self.assertNotEqual(former.data['initial_city_development']['wusun'], OPENINGS['wusun'].development())

    def test_new_world_travel_and_reload(self):
        session = CampaignSession([FILE], record_journal=False)
        session.command('new', dict(faction='realm_wusun', seed=2026, full_world=True,
                                    terrain_march=True, disaster_rules_version=20), 0)
        game = session.game
        self.assertEqual(game.catalog.map_cities['wusun']['name'], '赤谷城')
        self.assertEqual(game.state.cities['wusun'].owner, 'realm_wusun')
        with grain_units.using(game.state), game._strategy_routes():
            for a, b in [('fufeng','wudu'), ('wudu','hanzhong'), ('hanzhong','jiameng'), ('jiameng','zitong')]:
                for start, end in [(a,b),(b,a)]:
                    path = game._travel_path(game.state, start, end, 'shu', 'land', adjacent=True)
                    self.assertEqual(path['path'], [start, end])
                    if a=='fufeng':
                        self.assertEqual(path['routes'][0]['id'], shu_roads.ROAD)
                        self.assertGreater(path['days'], 0)
        save = session.export_save(compact=True)
        session.load_save(save, session.revision)
        self.assertEqual(save, session.export_save(compact=True))

    def test_terrain_and_both_legs_share_the_completed_work(self):
        for reverse in (True,False):
            rows = terrain_march.physical(shu_roads.PHYSICAL, reverse, 2)
            self.assertEqual(sum(x[1] for x in rows), round(shu_roads.KM*1000))
            self.assertGreater(len(rows), 1)
        job = dict(left=0, finish=3)
        state = SimpleNamespace(turn=4, extension={'strategy_council': {'public_works': {'chencangroad': job}}})
        for city in ('fufeng', 'hanzhong'):
            self.assertEqual(public_works.road_bonus(state, city, 'wudu', 3), 0)
            self.assertEqual(public_works.road_bonus(state, 'wudu', city), public_works.PLANS['chencangroad'].gain)
        self.assertEqual(public_works.road_bonus(state, 'hanzhong', 'fufeng'), 0)
