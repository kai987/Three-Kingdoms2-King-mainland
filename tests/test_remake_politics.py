"""Politics in current campaigns. Use seeded commands and the normal save loader."""
from dataclasses import replace
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import city_development, diplomacy, domestic, public_granary
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError
from remake.officers import OfficerProfile
from test_remake_diplomacy import diplomacy_catalog


class PoliticsTests(TestCase):
    def test_all_openings_and_numerical_references(self):
        files = ROOT / 'game/data'
        references = {r['person_id']: r['stats']
                      for name in ('san14-abilities', 'san14-dlc-abilities')
                      for r in json.loads((ROOT / f'game/config/references/{name}.json').read_text())['abilities']}
        seen = {}
        openings = 0
        for group in ('campaigns', 'supplements'):
            for path in json.loads((files / group / 'index.json').read_text())['catalogs']:
                openings += 1
                for person in json.loads((files / path).read_text())['people']:
                    profile = OfficerProfile.from_catalog(person['profile'])
                    key = person['person_id']
                    score = profile.politics
                    self.assertIn(score, range(1, 101), key)
                    if key in references:
                        self.assertEqual(dict(leadership=profile.leadership, martial_strength=profile.martial_strength,
                                              intellect=profile.intellect, politics=score, charisma=profile.charisma),
                                         references[key], key)
                    else:
                        self.assertEqual(score, (2 * profile.intellect + profile.virtue + 1) // 3)
                    self.assertEqual(seen.setdefault(key, score), score, key)
        self.assertEqual((openings, len(references), len(seen)), (30, 1004, 1083))
        self.assertEqual(set(references) - seen.keys(), set())
        print(f'{openings} openings, {len(seen)} profiles, {len(references)} referenced, {len(seen)-len(references)} estimates')

    def test_only_exact_legacy_capped_officers_upgrade_and_then_round_trip(self):
        for date, ident, field in [('190-01', 986, 'martial_strength'), ('208-10', 439, 'intellect')]:
            with self.subTest(date=date):
                catalog = Catalog(ROOT / f'game/data/campaigns/{date}.json')
                game = Campaign(catalog)
                game.command('new', dict(faction=next(iter(catalog.factions)), seed=2026), 0)
                old = game.export_save()
                row = old['state']['officers'][str(ident)]
                self.assertEqual(row['profile'][field], 100)
                row['profile'] = dict(catalog.by_id[ident]['profile'])
                self.assertEqual(row['profile'][field], 99)
                other = Campaign(catalog)
                for value in (98, 99):
                    row['profile'][field] = value
                    old['checksum'] = digest({k:v for k,v in old.items() if k != 'checksum'})
                    if value == 98:
                        with self.assertRaises(GameError):
                            other.load_save(old, 0)
                        self.assertIsNone(other.state)
                    else:
                        other.load_save(old, 0)
                self.assertEqual(other.export_save(), game.export_save())
                self.assertEqual(getattr(other.state.officers[ident].profile, field), 100)
                restored = Campaign(catalog)
                restored.load_save(other.export_save(compact=True), 0)
                self.assertEqual(restored.export_save(), game.export_save())

    def test_high_politics_with_fixed_intellect(self):
        low = OfficerProfile(80, 60, 60, 70, 1, {'politics': 10})
        high = replace(low, source_stats={'politics': 90})
        for field in ('land', 'industry'):
            self.assertGreater(city_development.development_skill(high, field),
                               city_development.development_skill(low, field))
        self.assertEqual(city_development.development_skill(high, 'population'), low.intellect)
        self.assertGreater(diplomacy.alliance_chance(50, 60, 70, 90), diplomacy.alliance_chance(50, 60, 70, 10))
        self.assertEqual(diplomacy.alliance_chance(49, 99, 99, 99), 0)

    def test_actual_view_and_round_trip(self):
        game = Campaign(Catalog(ROOT / 'game/data/campaigns/208-10.json'))
        game.command('new', dict(faction='wei', seed=2026), 0)
        saved = game.export_save()
        view = game.view()
        for row in view['catalog']['library']:
            self.assertIn(row['politics'], range(1, 101))
        for key, row in view['game']['officers'].items():
            self.assertIn(row['profile']['politics'], range(1, 101))
            self.assertNotIn('politics', saved['state']['officers'][key]['profile'])
        self.assertEqual(saved, game.export_save())
        other = Campaign(game.catalog)
        other.load_save(saved, 0)
        self.assertEqual(other.export_save(), saved)
        self.assertEqual(other.view()['game']['officers'], view['game']['officers'])

        # After studying, an estimate must stay synchronized with the live officer.
        key, officer = next((k, o) for k, o in game.state.officers.items()
                            if o.profile.source_stats.get('politics') is None and o.profile.intellect < 80)
        before = officer.profile.politics
        game.state.extension['facilities']['study'][str(key)] = 3
        officer.profile = game.person_profile(game.state, key)
        view = game.view()
        row = next(r for r in view['catalog']['library'] if r['id'] == key)
        self.assertEqual(row['politics_source'], 'estimated')
        self.assertEqual(row['politics'], before + 2)
        self.assertEqual(row['politics'], view['game']['officers'][str(key)]['profile']['politics'])

    def test_agriculture_and_capacity(self):
        game = Campaign(diplomacy_catalog())
        game.command('new', dict(faction='shu', seed=2026), 0)
        state = game.state
        city = state.cities['xiangyang']
        seats = public_granary.headquarters(game, state)
        officer = state.officers[city.roster.officer_ids[0]]
        def work(politics):
            officer.profile = replace(officer.profile, source_stats={'politics': politics})
            return domestic.civil_turn(game, state, city, officer, dict(grain=6000), seats)
        low = high = 0
        for turn in range(1, 301):
            state.turn = turn
            first, second = work(20), work(90)
            self.assertLessEqual(first['land'], second['land'])
            low += first['land']
            high += second['land']
        self.assertEqual((low, high), (20, 90))
        self.assertEqual(work(90)['grain'], 180)
        state.extension['officer_actions'][str(officer.runtime_id)] = state.turn
        self.assertEqual(work(90)['grain'], 90)
        city.grain = public_granary.capacity(game, state, city, seats) - 3
        self.assertEqual(work(90)['grain'], 3)
        self.assertEqual(domestic.civil_turn(game, state, city, None, {}, seats), dict(land=0, industry=0, grain=0))

    def test_negotiation_preview_and_alliance_threshold(self):
        for accepted in (False, True):
            game = Campaign(diplomacy_catalog())
            game.command('new', dict(faction='shu', seed=2026), 0)
            state = game.state
            diplomacy._pool(state)['version'] = diplomacy.CURRENT
            options = diplomacy.view(game, state)
            envoy = next(c for c in options['cities'] if c['id'] == 'xiangyang')['envoys'][0]
            score = next(t['score'] for t in options['targets'] if t['id'] == 'wei')
            chance = envoy['chances'][str(score)]['alliance']
            self.assertTrue(0 < chance < 100)
            self.assertGreater(diplomacy.gift_chance(state, score, 60, 60, 90),
                               diplomacy.gift_chance(state, score, 60, 60, 20))
            with patch.object(type(state.rng), 'next', return_value=chance-int(accepted)):
                game.command('diplomacy', dict(action='alliance', city='xiangyang', envoy=envoy['id'],
                                               target='wei', duration=12), game.revision)
            self.assertEqual(bool(diplomacy.expiry(game.state, 'shu', 'wei')), accepted)
            result = [e for e in game.state.extension['events']['items'] if e['kind']=='diplomacy_result'][-1]
            self.assertEqual(result['details']['success'], accepted)
            self.assertEqual(result['details']['duration'], 12)
            clone = Campaign(game.catalog)
            clone.load_save(game.export_save(), 0)
            self.assertEqual(clone.export_save(), game.export_save())
