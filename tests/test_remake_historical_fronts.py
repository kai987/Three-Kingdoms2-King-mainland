"""Opening deployments use existing rosters and never reapply to a save."""
from collections import Counter
import json
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import starting_garrisons as garrisons
from remake.campaign import Catalog
from remake.historical_fronts import FRONTS
from remake.officers import OFFICER_TROOP_CAP
from remake.session import CampaignSession

DATA = ROOT / 'game/data'
CHIBI = DATA / 'campaigns/208-10.json'


class HistoricalFrontTests(TestCase):
    def test_indexed_openings_only_transfer_between_named_posts_of_the_same_owner(self):
        matched = set()
        for path in json.loads((DATA / 'campaigns/index.json').read_bytes())['catalogs']:
            catalog = Catalog(DATA / path)
            data = catalog.data
            key = data['id']
            with self.subTest(scenario=key):
                plans = FRONTS.get(key, {})
                if data['main_scenario'].get('fictional'):
                    self.assertFalse(plans)
                with patch.dict(FRONTS, clear=True):
                    stocks, baseline = garrisons.resolve(catalog)
                actual, troops = catalog.opening_garrisons
                self.assertEqual(actual, stocks)
                if not plans:
                    self.assertEqual(troops, baseline)
                    continue
                matched.add(key)
                self.assertEqual(troops.keys(), baseline.keys())
                totals, delta = Counter(), Counter()
                for row in data['initial_officers']:
                    person, city = row['person_id'], row['city']
                    owner = data['initial_owners'][city]
                    old, new = baseline[person], troops[person]
                    totals[city] += new
                    delta[owner] += new - old
                    self.assertTrue(0 <= new <= OFFICER_TROOP_CAP)
                    if new > old:
                        self.assertIn(city, plans[owner][0])
                    elif new < old:
                        self.assertIn(city, plans[owner][1])
                        self.assertGreaterEqual(new * 3, old)
                self.assertFalse(any(delta.values()))
                for owner, (targets, sources) in plans.items():
                    self.assertTrue(set(sources).isdisjoint(targets))
                    for city in (*sources, *targets):
                        self.assertEqual(data['initial_owners'][city], owner)
                        self.assertGreater(totals[city], 0)
                    for city, target in targets.items():
                        self.assertEqual(totals[city], target)
        self.assertEqual(matched, set(FRONTS))

    def test_chibi_preview_new_game_and_map_share_one_resolution(self):
        with patch('remake.campaign.resolve_opening_garrisons', wraps=garrisons.resolve) as resolve:
            session = CampaignSession([CHIBI])
            key = 'mainland208-10'
            cities = {'nanjun': 90_000, 'xiangyang': 10_000, 'yiling': 6_000, 'yiyang': 20_000,
                      'chaisang': 9_000, 'wuchang': 8_000, 'qichun': 12_000, 'jiangxia': 14_000}
            for city, amount in cities.items():
                preview = session.preview_city(key, city)['city']
                self.assertEqual(sum(p['troops'] for p in preview['officers']), amount)
            view = session.command('new', dict(faction='wei', seed=2026), 0)['catalog']
            # Cao Xian is not yet 15. Her planned soldiers remain in Wei's reserves.
            cat = session.game.catalog
            stocks, plan = cat.opening_garrisons
            held = plan['san14-candidate-0509']
            self.assertEqual(held, 362)
            planned = sum(s['reserves'] for k,s in stocks.items() if cat.data['initial_owners'][k]=='wei')
            self.assertEqual(view['faction_resources']['wei']['reserves'], planned + held)
            self.assertEqual(view['faction_resources']['wei']['troops'] + held, 254_000)
            self.assertEqual(view['faction_resources']['wu']['troops'], 68_000)
            report = session.military_map(str(session.revision))['cities']
            self.assertEqual(max(report, key=lambda c: report[c]['active']), 'nanjun')
            for city, amount in cities.items():
                self.assertEqual(report[city]['active'], amount)
                bill = view['city_agriculture'][city]
                need = sum(bill[k] for k in ('active_grain', 'reserve_grain', 'civilian_grain', 'wage_grain'))
                self.assertGreaterEqual(session.game.state.cities[city].grain, need)
            self.assertEqual(resolve.call_count, 1)

    def test_existing_save_keeps_old_strength_even_with_new_preview_cached(self):
        with patch.dict(FRONTS, clear=True):
            previous = CampaignSession([CHIBI])
            previous.command('new', dict(faction='wei', seed=2026), 0)
            strength = previous.military_map(str(previous.revision))['cities']['nanjun']['active']
            self.assertEqual(strength, 18_542)
            old = previous.export_save()
        session = CampaignSession([CHIBI])
        session.preview_city('mainland208-10', 'nanjun')
        session.load_save(old, 0)
        self.assertEqual(session.export_save(), old)
        self.assertEqual(session.military_map(str(session.revision))['cities']['nanjun']['active'], strength)
        session.command('new', dict(faction='wei', seed=2026), session.revision)
        self.assertEqual(session.military_map(str(session.revision))['cities']['nanjun']['active'], 90_000)

    def test_input_order_and_renaming_as_fictional(self):
        catalog = Catalog(CHIBI)
        normal = garrisons.resolve(catalog)
        with patch.dict(FRONTS, clear=True):
            previous = garrisons.resolve(catalog)
        catalog.data['initial_officers'].reverse()
        self.assertEqual(garrisons.resolve(catalog), normal)
        catalog.data['main_scenario']['fictional'] = True
        self.assertEqual(garrisons.resolve(catalog), previous)

    def test_infeasible_or_overlapping_posts_skip_the_whole_transfer(self):
        posts = {1: 'base', 2: 'front', 3: 'wing'}
        old = {1: 12, 2: 9_999, 3: 1}
        for targets, sources in [
            ({'front': 10_000, 'missing': 2}, ('base',)),
            ({'front': 10_000, 'wing': 10_001}, ('base',)),
            ({'front': 10_000, 'wing': 9}, ('base',)),
            ({'front': 10_000, 'wing': 0}, ('base',)),
            ({'front': 10_000}, ('base', 'missing')),
            ({'front': 10_000}, ('base', 'front')),
        ]:
            troops = old.copy()
            garrisons._deploy_fronts(troops, list(posts), posts, targets, sources)
            self.assertEqual(troops, old)
        troops = old.copy()
        garrisons._deploy_fronts(troops, list(posts), posts, {'front': 10_000, 'wing': 8}, ('base',))
        self.assertEqual(troops, {1: 4, 2: 10_000, 3: 8})
