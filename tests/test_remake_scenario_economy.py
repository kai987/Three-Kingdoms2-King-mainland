"""Current dated stocks, income and live territorial-resource conservation."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake.campaign import Campaign, Catalog, canonical
from remake.dated_events import visible_factions
from remake import grain_units, city_economy, capital_openings, civil_staff, domestic, facilities, logistics, treasures, city_development
from remake.city_economy import (apply_opening_sizes, frontier_outpost_at, income_at, incomes_at,
                                 profile_at, profiles_at, tier_at)
from remake.officers import OFFICER_TROOP_CAP
from remake.san14_opening_forces import OPENING_TROOPS
from remake.starting_garrisons import frontier_cities, mobilize_reserves
from campaign_fixtures import advance_month, record_garrison_charges
from test_remake_economy_v2 import reference_adjusted

FIELDS = ('gold', 'grain', 'reserves')
POST_REVIEW_CITIES = {'shuofang', 'wuyuan', 'yunzhong', 'donglai', 'langya', 'taishan', 'xuantu', 'liucheng', 'guonei', 'luzon',
                      'nanan', 'xinping', 'beidi', 'guangwei'}


def synchronize(game, state, **options):
    """Manual fixtures mirror transaction reconciliation without running work."""
    logistics.synchronize(game, state)
    domestic.synchronize(game, state)
    civil_staff.synchronize(game, state, **options)
    treasures.synchronize(game, state)
    facilities.synchronize(game, state)
    city_development.synchronize(game, state)


def read(path):
    return json.loads((ROOT / path).read_text())


class DatedScenarioEconomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = read('game/data/campaigns/index.json')
        cls.expansion = read('game/config/campaigns/city-expansion-openings.json')['scenarios']
        cls.expansion_cities = read('game/config/campaigns/city-expansion-map.json')['cities']
        cls.commanderies = read('game/config/campaigns/commandery-history.json')['new_sites']
        cls.retainer_review = {row['id']: row for row in read(
            'game/config/references/retainer-affiliation-review.json')['scenarios']}
        shu_openings = read('game/config/campaigns/early-shu-openings.json')
        cls.shu_reserve_debits = {}
        cls.catalogs = {}
        for path in cls.index['catalogs']:
            catalog = Catalog(ROOT / 'game/data' / path)
            date = catalog.data['start_year'], catalog.data['start_month']
            key = date + (catalog.data['scenario_variant'],) if catalog.data.get('scenario_variant') else date
            cls.catalogs[key] = catalog
            scenario = catalog.data['id']
            debits = Counter()
            if date > tuple(shu_openings['after']):
                for posting in shu_openings['people'].values():
                    if date <= tuple(posting['last_opening']):
                        city = posting.get('stations', {}).get(scenario, catalog.factions['shu']['city'])
                        debits[city] += 300
            cls.shu_reserve_debits[scenario] = debits

    def opening_transfers(self, data, city):
        """Explicit reserve transactions, in their two reviewed stage orders."""
        return [row for stage in ('ruler_affiliation_review', 'retainer_affiliation_review')
                for row in data['main_scenario'][stage]['resource_transfers']
                if row['city'] == city]

    def pre_review_stocks(self, data, city):
        """Undo reviewed troop transfers, never reinterpret them as city growth.

        The compiled reserves are after city-size scaling. actual_* keeps
        those same units, while raw_* belongs to the unscaled authoring file.
        Each stage's transactions must form an exact chronological chain.
        """
        stocks = dict(data['initial_city_resources'][city])
        stocks['reserves'] += self.shu_reserve_debits[data['id']][city]
        for transfer in reversed(self.opening_transfers(data, city)):
            for field in ('actual_before', 'actual_after', 'actual_delta', 'raw_before', 'raw_after'):
                self.assertIs(type(transfer[field]), int, (data['id'], city, field))
            self.assertGreaterEqual(transfer['actual_before'], 0)
            self.assertGreaterEqual(transfer['actual_after'], 0)
            self.assertEqual(transfer['actual_after'] - transfer['actual_before'],
                             transfer['actual_delta'], (data['id'], city, transfer['person_id']))
            self.assertEqual(stocks['reserves'], transfer['actual_after'],
                             (data['id'], city, transfer['person_id']))
            stocks['reserves'] = transfer['actual_before']
        return stocks

    def game(self, date=(217, 7), side='wu', *, city_disasters=True):
        catalog = self.catalogs[date]
        if not city_disasters:
            # Exact production/stock assertions exclude separate disaster
            # losses; do not mutate the shared opening-data catalogs.
            data = deepcopy(catalog.data)
            data.setdefault('facility_rules', {})['disasters_enabled'] = False
            with tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary) / 'dated-income.json'
                path.write_text(json.dumps(data, ensure_ascii=False))
                catalog = Catalog(path)
        game = Campaign(catalog)
        game.state = game._new(side, 2026)
        game.validate(game.state)
        return game

    def assert_opening_material(self, game):
        data = game.catalog.data
        mobilized_stocks, mobilized_troops = mobilize_reserves(game.catalog)
        _, opening_troops = game.catalog.opening_garrisons
        from campaign_fixtures import deferred_posts
        deferred = deferred_posts(game.catalog)
        authored = {}
        for row in data['initial_officers']:
            authored.setdefault(row['city'], {})[row['person_id']] = row['troops']
        for city in game.state.cities.values():
            stocks = data['initial_city_resources'][city.id]
            capital = capital_openings.opening(data, city.id) or {}
            self.assertEqual((city.gold, city.grain), tuple((capital or stocks)[field] * (10 if field == 'grain' else 1) for field in ('gold', 'grain')))
            opening = authored.get(city.id, {})
            actual = {game.state.officers[i].person_id: game.state.officers[i].troops
                      for i in city.roster.officer_ids}
            serving = opening.keys() - deferred.keys()
            reserve = sum(opening_troops[k] for k in opening.keys() - serving)
            self.assertEqual(actual.keys(), serving)
            old_troops = {pid: mobilized_troops[pid] for pid in opening}
            mobilized_reserves = mobilized_stocks[city.id]['reserves']
            self.assertEqual(city.reserves, capital.get('reserves', mobilized_reserves) + reserve)
            self.assertEqual(mobilized_reserves + sum(old_troops.values()),
                             stocks['reserves'] + sum(opening.values()))
            self.assertEqual(actual, {pid: opening_troops[pid] for pid in serving})
            self.assertTrue(all(opening[pid] <= old_troops[pid] and 0 <= troops <= OFFICER_TROOP_CAP
                                for pid, troops in actual.items()))
            if (city.owner not in OPENING_TROOPS.get(data['id'], {})
                    and (not capital or capital['troop_percent'] >= 100)):
                self.assertTrue(all(old_troops[pid] <= troops for pid, troops in actual.items()))
            self.assertGreaterEqual(mobilized_reserves, (stocks['reserves'] * 40 + 99) // 100)

    def test_all_current_openings_have_dated_nonuniform_stocks_and_income(self):
        self.assertEqual(len(self.catalogs), 29)
        self.assertEqual(self.index['default'], 'mainland217-07')
        for date, catalog in self.catalogs.items():
            data = catalog.data
            with self.subTest(date=date):
                self.assertEqual(data['schema'], 'tk2-campaign-v1')
                frozen = self.retainer_review[data['id']]
                changes = {row['person_id']: row for row in frozen['changes']}
                expansion = self.expansion[data['id']]
                expansion_garrisons = {person: city for city, people in expansion['garrisons'].items()
                                       for person in people}
                expansion_garrisons.update({post['person_id']: city for city, post in data['initial_governors'].items()})
                if date == (227, 2):
                    from remake.historical_chapters import LONGYOU_JOINERS, LONGYOU_GOVERNOR
                    expansion_garrisons.update(dict.fromkeys((*LONGYOU_JOINERS, LONGYOU_GOVERNOR), 'tianshui'))
                for row in data['initial_officers']:
                    # Reviewed additions draw from existing city reserves.
                    # Exhaustion can give partial or zero troops; unchanged
                    # released officers still retain their exact300 baseline.
                    change = changes.get(row['person_id'])
                    expected = change['after']['troops'] if change else 300
                    if row['person_id'] == 'historical-ma-yong-longxi':
                        expected = 0
                    if row['person_id'] in ('historical-zhu-ying-wu', 'historical-kang-tai-wu'):
                        # Returning diplomats add no troops to the frozen garrisons.
                        self.assertGreaterEqual(date, (230, 12))
                        expected = 0
                    self.assertIs(type(row['troops']), int)
                    self.assertGreaterEqual(row['troops'], 0)
                    if row['city'] not in ('liucheng', 'guonei'):
                        self.assertLessEqual(row['troops'], 300)
                        self.assertEqual(row['troops'], expected, (date, row['person_id']))
                    else:
                        self.assertLessEqual(row['troops'], OFFICER_TROOP_CAP)
                        self.assertEqual(data['era_assignments'][row['person_id']]['placement_basis'],
                                         'reviewed_historical_faction_opening')
                    if change and row['city'] not in ('liucheng', 'guonei'):
                        self.assertEqual(change['after']['status'], 'serving')
                        self.assertEqual(row['city'], expansion_garrisons.get(row['person_id'], change['after']['city']))
                # The frozen retainer review predates the Hetao expansion.
                reviewed_cities = (set(data['active_cities']) - POST_REVIEW_CITIES - self.commanderies.keys()) | {'daifang'}
                reviewed_material = dict(
                    gold=sum(data['initial_city_resources'][city]['gold'] for city in reviewed_cities),
                    grain=sum(data['initial_city_resources'][city]['grain'] for city in reviewed_cities),
                    soldiers=sum(data['initial_city_resources'][city]['reserves'] for city in reviewed_cities)
                             + sum(row['troops'] for row in data['initial_officers'] if row['city'] not in ('liucheng', 'guonei')))
                self.assertEqual(reviewed_material, frozen['material'])
                patterns = {tuple(data['initial_city_resources'][key][field] for field in FIELDS)
                            for key in data['active_cities']}
                self.assertGreaterEqual(len(patterns), 25)
                for city in data['cities']:
                    key = city['id']
                    stocks = data['initial_city_resources'][key]
                    if key in ('liucheng', 'guonei', 'luzon'):
                        # Separately reviewed historical faction/settlement inputs have their own exact-source suites.
                        self.assertTrue(all(type(v) is int and v >= 0 for v in stocks.values()))
                        continue
                    baseline = self.pre_review_stocks(data, key)
                    outpost = frontier_outpost_at(data, key, *date[:2]) is not None
                    if outpost:
                        self.assertEqual(income_at(data, key, *date[:2]), grain_units.stocks(data['city_income'][key]))
                    for values in (stocks, data['city_income'][key]):
                        self.assertEqual(set(values), set(FIELDS))
                        for field, value in values.items():
                            self.assertIs(type(value), int)
                            self.assertLess(value, 100000)
                            if values is stocks and outpost:
                                self.assertEqual(value, 0)
                            elif values is stocks and field == 'reserves':
                                self.assertGreaterEqual(value, 0)
                                if value == 0 and key not in self.expansion_cities:
                                    self.assertGreater(baseline['reserves'], 0)
                                    self.assertTrue(self.shu_reserve_debits[data['id']][key] > 0 or any(transfer['actual_delta'] < 0
                                        and transfer['actual_after'] == 0
                                        for transfer in self.opening_transfers(data, key)),
                                        (date, key, 'zero reserves need a reviewed exhaustion receipt'))
                            else:
                                self.assertGreater(value, 0)
                    profile = data['city_profiles'][key]
                    if key in self.expansion_cities:
                        self.assertEqual(profile['tier'], 'normal')
                        self.assertEqual(profile['basis'], 'historical_city_expansion_regional_balance')
                    self.assertIn(profile['tier'], ('normal', 'large', 'giant'))
                    self.assertIs(profile['is_SAN14_starting_resources'], False)
                    self.assertEqual(profile['economy_reference_date'], list(date[:2]))
                    self.assertEqual(profile['economy_numeric_basis'], 'authorial_remake_balance_not_historical_measurement')
                    self.assertTrue(profile['economy_period_label_tc'])
                    self.assertTrue(profile['economy_period_label_ja'])

    def test_city_history_has_rises_and_falls_instead_of_uniform_late_growth(self):
        def stock(date, city, field='grain'):
            return self.catalogs[date].data['initial_city_resources'][city][field]
        # January190 is still before the configured February destruction boundary.
        self.assertGreater(stock((190, 1), 'henan'), stock((191, 10), 'henan'))
        self.assertGreater(stock((221, 7), 'henan'), stock((191, 10), 'henan'))
        self.assertGreater(stock((197, 7), 'yingchuan'), stock((196, 6), 'yingchuan'))
        self.assertGreater(stock((234, 2), 'danyang'), stock((212, 12), 'danyang'))
        self.assertLess(stock((263, 5), 'danyang'), stock((249, 1), 'danyang'))
        self.assertLess(stock((219, 7), 'hanzhong'), stock((217, 7), 'hanzhong'))
        self.assertGreater(stock((227, 2), 'hanzhong', 'reserves'), stock((219, 7), 'hanzhong', 'reserves'))
        self.assertLess(stock((263, 5), 'shujun'), stock((221, 7), 'shujun'))
        for field in FIELDS:
            self.assertGreater(stock((249, 1), 'wei', field), stock((200, 1), 'wei', field))
        # Every city's opening stock actually differs across playable dates.
        for city in self.catalogs[217, 7].map_cities:
            if city == 'luzon':
                continue
            values = {tuple(c.data['initial_city_resources'][city][field] for field in FIELDS)
                      for c in self.catalogs.values()}
            self.assertGreater(len(values), 1, city)

    def test_city_size_and_dated_precision_are_visible_in_playable_values(self):
        data = self.catalogs[217, 7].data
        self.assertEqual(data['city_profiles']['shujun']['tier'], 'giant')
        self.assertEqual(data['city_profiles']['guanghan']['tier'], 'normal')
        self.assertEqual(data['city_profiles']['shujun']['economy_region'],
                         data['city_profiles']['guanghan']['economy_region'])
        for section in ('initial_city_resources', 'city_income'):
            for field in FIELDS:
                self.assertGreater(data[section]['shujun'][field], data[section]['guanghan'][field])
        self.assertEqual(data['city_profiles']['yingchuan']['economy_date_precision'], 'attested_annal_month')
        self.assertEqual(self.catalogs[234, 2].data['city_profiles']['danyang']['economy_date_precision'],
                         'attested_annal_month')
        for date, catalog in self.catalogs.items():
            game = self.game(date, next(iter(catalog.factions)))
            self.assertEqual(game.state.rng.draws, 0)
            self.assert_opening_material(game)
            serving = [officer.troops for officer in game.state.officers.values() if officer.faction_id]
            self.assertGreater(len(set(serving)), 10)
            frontier = frontier_cities(catalog.data)
            self.assertTrue(any(game.state.officers[i].troops > 700
                                for city in game.state.cities.values() if city.id in frontier
                                for i in city.roster.officer_ids))

    def test_every_selectable_faction_can_start_and_soldier_initial_ledger_matches_new_reserves(self):
        starts = 0
        for date, catalog in self.catalogs.items():
            for faction in visible_factions(catalog):
                side=faction['id']
                with self.subTest(date=date, side=side):
                    game = Campaign(catalog)
                    game.state = game._new(side, 2026)
                    game.validate(game.state)
                    self.assertEqual(game.state.rng.draws, 0)
                    self.assertEqual(game.state.soldiers['initial'],
                        sum(city.reserves for city in game.state.cities.values()) +
                        sum(officer.troops for officer in game.state.officers.values()))
                    self.assert_opening_material(game)
                    self.assertTrue(all(len(city.roster.officer_ids) <= 99
                                        for city in game.state.cities.values()))
                    starts += 1
        self.assertGreaterEqual(starts, 200)

    def test_all_reference_garrisons_match_openings_up_to_officer_capacity(self):
        self.assertEqual(set(OPENING_TROOPS), {catalog.data['id'] for catalog in self.catalogs.values()})
        for date, catalog in self.catalogs.items():
            _, troops = catalog.opening_garrisons
            totals, capacity = Counter(), Counter()
            for row in catalog.data['initial_officers']:
                faction = catalog.data['initial_owners'][row['city']]
                totals[faction] += troops[row['person_id']]
                capacity[faction] += OFFICER_TROOP_CAP
            for faction, source_count in OPENING_TROOPS[catalog.data['id']].items():
                with self.subTest(date=date, faction=faction):
                    self.assertGreater(capacity[faction], 0)
                    self.assertEqual(totals[faction], min(source_count, capacity[faction]))
            if date == (200, 1):
                self.assertEqual((totals['yuan_shao'], totals['wei']), (174_000, 87_000))
                self.assertEqual(totals['ma_teng'] + totals['han_sui'], 32_000)

    def test_monthly_income_and_real_spending_preserve_live_stocks_and_rng(self):
        game = self.game(city_disasters=False)
        city = next(c for c in game.state.cities.values()
                    if c.owner == game.state.player and c.roster.officer_ids and c.gold > 100 and c.grain > 100)
        officer = city.roster.officer_ids[0]
        before = city.gold, city.grain, city.reserves
        game.command('recruit', dict(city=city.id), game.revision)
        city = game.state.cities[city.id]
        self.assertLess(city.gold, before[0])
        self.assertLess(city.grain, before[1])
        self.assertGreater(city.reserves, before[2])
        recruited_reserves = city.reserves
        target = game.state.officers[officer].troops + 10
        game.command('allocate', dict(city=city.id, officer=officer, troops=target), game.revision)
        self.assertEqual(game.state.cities[city.id].reserves, recruited_reserves - 10)
        before = {key: tuple(getattr(c, field) for field in FIELDS) for key, c in game.state.cities.items()}
        rng = deepcopy(game.state.rng)
        recruited = game.state.soldiers['recruited']
        with record_garrison_charges() as dues:
            advance_month(game)
        expected_recruits = 0
        for key, city in game.state.cities.items():
            base = grain_units.stocks(game.catalog.data['city_income'][key]) if city.owner != 'neutral' else dict.fromkeys(FIELDS, 0)
            row = game.state.extension['city_development']['cities'][key]
            facility = game.state.extension['facilities']['cities'][key]
            base['grain'] = reference_adjusted(base['grain'], row['population'], facility['town'],
                row['land'], row['baseline']['land'], city_development.tax_rate(row['governance']),
                city_development.tax_rate(row['baseline']['governance']))
            damage = facility['damage']
            expected = {field: base[field] * (100 - damage) // 100 for field in FIELDS}
            expected['grain'] *= 2
            self.assertEqual(tuple(getattr(city, field) for field in FIELDS),
                             tuple(max(0, before[key][i] + expected[field] - (dues[key] if field == 'grain' else 0)) for i, field in enumerate(FIELDS)))
            expected_recruits += expected['reserves']
        self.assertEqual(game.state.soldiers['recruited'] - recruited, expected_recruits)
        self.assertEqual(game.state.rng, rng)
        game.validate(game.state)
        saved = game.export_save()
        restored = Campaign(game.catalog)
        restored.load_save(saved, 0)
        self.assertEqual(canonical(restored.export_save()), canonical(saved))

    def test_foundation_still_transfers_actual_parent_resources_not_future_static_stocks(self):
        game = self.game((249, 1), city_disasters=False)
        game.catalog.data.setdefault('city_development_rules', {})['unrest_enabled'] = False
        # Direct calendar-service boundary fixture: historical event only opens
        # the node, while actual holdings and current resources are conserved.
        while (game.state.year, game.state.month) < (257, 1):
            advance_month(game)
            game._spawn_eligible(game.state)
            game._reconcile_factions(game.state)
        game.validate(game.state)
        key, rule = 'linhai', game.catalog.data['city_foundings']['linhai']
        parent = game.state.cities[rule['parent']]
        original_owner = parent.owner
        changed_owner = next(side for side in game.catalog.factions if side != original_owner)
        for ident in list(parent.roster.officer_ids):
            recipient = next(city for city in game.state.cities.values()
                             if city.id != parent.id and city.owner == original_owner
                             and len(city.roster.officer_ids) < 99)
            parent.roster.officer_ids.remove(ident)
            recipient.roster.officer_ids.append(ident)
        # This valid ownership fixture deliberately differs from the opening
        # history. The future node must inherit the actual current owner.
        parent.owner = changed_owner
        # Keep this split test independent of pre-rollover starvation losses.
        parent.gold, parent.grain = 1011, 14021
        synchronize(game, game.state, checks=False)
        game.validate(game.state)
        before = {field: getattr(parent, field) for field in FIELDS}
        recruits = game.state.soldiers['recruited']
        rng = deepcopy(game.state.rng)
        # Opening the dated node splits actual stock; the following month also charges its garrison.
        with record_garrison_charges() as due_at_rollover:
            while game.state.day != 21:
                game._complete_turn(game.state)
            before_split = {field: getattr(parent, field) for field in FIELDS}
            parent_income = city_economy.monthly_income(game, parent.id, game.state, date=(257, 2))
            game._complete_turn(game.state)
        child = game.state.cities[key]
        income = grain_units.stocks(game.catalog.data['city_income'][key]) if child.owner != 'neutral' else dict.fromkeys(FIELDS, 0)
        row = game.state.extension['city_development']['cities'][key]
        # A newly founded city starts at town 1.
        income['grain'] = 2 * reference_adjusted(income['grain'], row['population'], 1,
                                                 row['land'], row['baseline']['land'], 60, 60)
        for field in FIELDS:
            self.assertEqual(getattr(child, field), max(0, before_split[field] // rule['resource_divisor'] + income[field] - (due_at_rollover[key] if field == 'grain' else 0)))
        self.assertEqual(child.owner, changed_owner)
        self.assertNotEqual(child.owner, original_owner)
        self.assertEqual(game.state.rng, rng)
        for field in FIELDS:
            self.assertEqual(getattr(parent, field) + getattr(child, field),
                before[field] + parent_income[field] + income[field]
                - (due_at_rollover[key] + due_at_rollover[parent.id] if field == 'grain' else 0))
        current = game.to_dict()
        game._open_dated_cities(game.state)
        self.assertEqual(game.to_dict(), current)
        self.assertLess(child.gold, game.catalog.data['initial_city_resources'][key]['gold'])
        # Calendar death review may move existing troops but never invents them.
        self.assertGreaterEqual(game.state.soldiers['recruited'], recruits)
        game._spawn_eligible(game.state)
        game._reconcile_factions(game.state)
        game.validate(game.state)

    def test_canonical_provenance_preserves_sources_without_claiming_original_numeric_setups(self):
        provenance = read('game/config/campaigns/provenance.json')
        self.assertEqual(provenance['schema'], 'tk2-campaign-promotion-provenance-v1')
        self.assertEqual(len(provenance['promoted_catalogs']), 25)
        self.assertTrue(provenance['source_urls'])
        for row in provenance['source_files']:
            self.assertRegex(row['sha256'], r'^[a-f0-9]{64}$')
        for date, catalog in self.catalogs.items():
            with self.subTest(date=date):
                for profile in catalog.data['city_profiles'].values():
                    self.assertIs(profile['is_SAN14_starting_resources'], False)
                    self.assertEqual(profile['economy_numeric_basis'],
                                     'authorial_remake_balance_not_historical_measurement')
                game = self.game(date, next(iter(catalog.factions)))
                saved = game.export_save()
                restored = Campaign(game.catalog)
                restored.load_save(saved, 0)
                self.assertEqual(canonical(restored.export_save()), canonical(saved))

    def test_reviewed_city_sizes_and_opening_economy_apply_to_all_current_dates(self):
        expected = {'jingzhao': 'large', 'dongjun': 'normal', 'bajun': 'large',
                    'wujun': 'large', 'kuaiji': 'large', 'chenliu': 'normal',
                    'shujun': 'giant'}
        for date, catalog in self.catalogs.items():
            with self.subTest(date=date):
                data = catalog.data
                self.assertEqual(data['city_scale_rules']['basis'],
                                 'user_authored_remake_city_scale_setting')
                qiao_tier = 'large' if date[:2] >= (221, 1) else 'normal'
                for city, tier in dict(expected, qiao=qiao_tier,
                        danyang='giant' if date[:2] >= (240, 1) else 'large').items():
                    self.assertEqual(data['city_profiles'][city]['tier'], tier, city)
                    self.assertEqual(profile_at(data, city, *date[:2])['tier'], tier)
                    self.assertEqual(income_at(data, city, *date[:2]), grain_units.stocks(data['city_income'][city]))
                # These two cities share an authored regional/production profile.
                # Qiao's size difference starts in 221 and appears in every stock.
                # Canonical date values were already quantized before this size
                # edit; changing tiers may differ by at most two stock quanta.
                multiplier = 2 if qiao_tier == 'large' else 1
                qiao_stocks = self.pre_review_stocks(data, 'qiao')
                chenliu_stocks = self.pre_review_stocks(data, 'chenliu')
                if date[:2] == (196, 6):
                    # Liu Dai's reviewed death returns his existing 300 men to
                    # Chenliu; this dated transfer is separate from city size.
                    review = data['main_scenario']['ruler_affiliation_review']
                    transfers = [row for row in review['resource_transfers']
                                 if row['city'] == 'chenliu']
                    self.assertEqual(len(transfers), 1)
                    transfer = transfers[0]
                    self.assertEqual((transfer['person_id'], transfer['actual_before'],
                                      transfer['actual_after'], transfer['actual_delta']),
                                     ('san14-candidate-0947', 1080, 1380, 300))
                    self.assertEqual(data['initial_city_resources']['chenliu']['reserves'],
                                     transfer['actual_after'])
                    self.assertEqual(data['era_assignments']['san14-candidate-0947']['status'],
                                     'chronology_excluded')
                    self.assertNotIn('san14-candidate-0947',
                                     {row['person_id'] for row in data['initial_officers']})
                    self.assertEqual(review['material_before']['soldiers'],
                                     review['material_after']['soldiers'])
                    self.assertEqual(chenliu_stocks['reserves'], transfer['actual_before'])
                for field in FIELDS:
                    self.assertLessEqual(abs(qiao_stocks[field] -
                                             chenliu_stocks[field] * multiplier),
                                         data['city_scale_rules']['stock_quantum'][field] * 2)
                for field in FIELDS:
                    # Chenliu's canonical large income was rounded before
                    # being halved; Qiao's normal baseline was rounded once.
                    self.assertLessEqual(abs(data['city_income']['qiao'][field] -
                                             data['city_income']['chenliu'][field] * multiplier),
                                         multiplier)
                    if multiplier == 2:
                        self.assertGreater(data['city_income']['qiao'][field],
                                           data['city_income']['chenliu'][field])

    def test_jianye_size_240_boundary_uses_opening_income_without_mutating_catalog(self):
        data = self.catalogs[238, 1].data
        before = canonical(data)
        self.assertEqual(tier_at(data, 'danyang', 239, 12), 'large')
        self.assertEqual(tier_at(data, 'danyang', 240, 1), 'giant')
        self.assertEqual(profile_at(data, 'danyang', 240, 1)['tier'], 'giant')
        self.assertEqual(profiles_at(data, 240, 1)['danyang']['tier'], 'giant')
        self.assertEqual(income_at(data, 'danyang', 239, 12), grain_units.stocks(data['city_income']['danyang']))
        for field in FIELDS:
            # Half-up for a 3/2 increase, consistently recomputed from the opening.
            expected = (grain_units.stocks(data['city_income']['danyang'])[field] * 3 + 1) // 2
            self.assertEqual(income_at(data, 'danyang', 240, 1)[field], expected)
            self.assertEqual(income_at(data, 'danyang', 249, 1)[field], expected)
        self.assertEqual(incomes_at(data, 240, 1)['danyang'], income_at(data, 'danyang', 240, 1))
        late = self.catalogs[249, 1].data
        self.assertEqual(income_at(late, 'danyang', 263, 5), grain_units.stocks(late['city_income']['danyang']),
                         'A post-upgrade opening is already scaled and must never scale twice')
        profile_at(data, 'danyang', 240, 1)['tier'] = 'corrupt'
        income_at(data, 'danyang', 240, 1)['gold'] = -1
        self.assertEqual(canonical(data), before)
        self.assertEqual(income_at(data, 'missing-city', 240, 1), None)
        zero = deepcopy(data)
        zero['city_income']['danyang']['gold'] = 0
        self.assertEqual(income_at(zero, 'danyang', 240, 1)['gold'], 0,
                         'A size upgrade must not invent an absent type of production')

    def test_city_scale_builder_rejects_double_application_and_changed_source_tier(self):
        data = read('game/config/campaigns/shared.json')['catalog']
        rules = read('game/config/city-scale-rules.json')
        opening = deepcopy(data)
        apply_opening_sizes(opening, rules)
        with self.assertRaisesRegex(ValueError, 'already applied'):
            apply_opening_sizes(opening, rules)
        data['city_profiles']['jingzhao']['tier'] = 'normal'
        with self.assertRaisesRegex(ValueError, 'Canonical source tier changed'):
            apply_opening_sizes(data, rules)


if __name__ == '__main__':
    unittest.main()
