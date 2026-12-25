"""Keep historical tuning independent of source transcriptions and earned gains."""
import csv
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import facilities, tactical_ai, treasures
from remake.ability_review import ADJUSTMENTS
from remake.campaign import Campaign, Catalog, digest, resolve_opening_garrisons
from remake.errors import GameError
from remake.officers import OfficerProfile

ROOT = Path(__file__).resolve().parents[1]


def scores(profile):
    return (profile.leadership, profile.martial_strength, profile.intellect,
            profile.politics, profile.charisma)


class AbilityReviewTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROOT/'game/data/campaigns/208-10.json'
        cls.catalog = Catalog(cls.path)

    def test_exact_votes_and_same_name(self):
        with (ROOT/'docs/verification/map-547/review.tsv').open() as f:
            rows = list(csv.DictReader(f, delimiter='\t'))
        self.assertEqual(len(rows), 72)
        self.assertEqual(set(ADJUSTMENTS), {r['id'] for r in rows if r['group'][0]=='A'})
        self.assertEqual(sum(map(len, ADJUSTMENTS.values())), 43)
        for row in rows:
            i = self.catalog.ids[row['id']]
            source = OfficerProfile.from_catalog(self.catalog.by_id[i]['profile'])
            current = self.catalog.profiles[i]
            self.assertEqual(scores(source), tuple(map(int, row['original'].split())))
            field = 'reviewed' if row['group'][0]=='A' else 'original'
            self.assertEqual(scores(current), tuple(map(int, row[field].split())), row['id'])
            self.assertEqual(source.source_stats, current.source_stats)
        for key, value in [('0767', False), ('0768', True)]:
            i = self.catalog.ids['san14-candidate-'+key]
            self.assertEqual(bool(self.catalog.profiles[i].reviewed), value)

    def test_no_reapply_or_name_based_matches(self):
        raw = deepcopy(self.catalog.by_id[617]['profile'])
        raw['basis']['intellect'] = 'explicit_scenario_override'
        raw['intellect'] = 66
        self.assertEqual(OfficerProfile.from_catalog(raw, person_id='san14-candidate-0618').intellect, 66)
        self.assertEqual(OfficerProfile.from_catalog(raw, person_id='other').reviewed, {})
        self.assertEqual(self.catalog.by_id[617]['profile']['intellect'], 69)
        self.assertEqual(self.catalog.profiles[617].intellect, 80)

    def test_unchanged_opening_allocation(self):
        with patch.dict(ADJUSTMENTS, {}, clear=True):
            original = Catalog(self.path).opening_garrisons
        catalog = Catalog(self.path)
        with patch('remake.campaign.resolve_opening_garrisons', wraps=resolve_opening_garrisons) as resolve:
            self.assertEqual(catalog.opening_garrisons, original)
            self.assertIs(catalog.opening_garrisons, catalog.opening_garrisons)
            resolve.assert_called_once_with(catalog)

    def test_legacy_battle_reconciles_only_the_matching_martial_score(self):
        with patch.dict(ADJUSTMENTS, {}, clear=True):
            game = Campaign(Catalog(self.path), record_journal=False)
            game.state = state = game._new('wei', 2026)
            game._start_expanded_battle(state, state.cities['runan'], state.cities['lujiang'], [101])
            game.validate(state)
            old = game.export_save()
        self.assertEqual(state.battle['attackers'][0]['martial'], 84)
        target = Campaign(self.catalog, record_journal=False)
        target.load_save(old, 0)
        expected = deepcopy(state.battle)
        expected['attackers'][0]['martial'] = 88
        self.assertEqual(target.state.battle, expected)
        self.assertEqual(target.state.rng, state.rng)
        old['state']['battle']['attackers'][0]['martial'] = 87
        old['checksum'] = digest({k:v for k,v in old.items() if k != 'checksum'})
        with self.assertRaises(GameError):
            target.load_save(old, target.revision)
        self.assertEqual(target.state.battle, expected)

    def test_old_study_cap_public_load_and_no_repeat_on_read(self):
        with patch.dict(ADJUSTMENTS, {}, clear=True):
            game = Campaign(Catalog(self.path), record_journal=False)
            game.command('new', dict(faction='wei', seed=2026), 0)
            for ident, bonus in ((617, 17), (655, 9)):
                game.state.extension['facilities']['study'][str(ident)] = bonus
                game.state.officers[ident].profile = game.person_profile(game.state, ident)
            treasures.synchronize(game, game.state)
            game.validate(game.state)
            old = game.export_save()
            compact = game.export_save(compact=True)
        for payload in [old, compact]:
            target = Campaign(self.catalog, record_journal=False)
            target.load_save(payload, 0)
            state = target.state
            self.assertEqual(state.rng, game.state.rng)
            self.assertEqual(state.extension['facilities']['study'], {'617':9, '655':9})
            self.assertEqual(state.officers[617].profile.intellect, 89)
            self.assertEqual(state.officers[655].profile.intellect, 64)
            self.assertIsNone(facilities._study_quote(target, state, state.officers[617]))
            self.assertEqual(tactical_ai.maximum_tactic(state.officers[617]), 9)
            self.assertEqual(tactical_ai.maximum_tactic(state.officers[655]), 5)
            saved = target.export_save()
            with patch.object(OfficerProfile,'from_catalog',side_effect=AssertionError('re-read')):
                target.view()
                target.view()
                target.load_save(saved, target.revision)
            self.assertEqual(target.export_save(), saved)
        for bad in ('intellect', 'bonus'):
            data = deepcopy(old)
            person = data['state']['officers']['617']
            if bad=='bonus':
                data['state']['extension']['facilities']['study']['617'] = 21
                person['profile']['intellect'] = 90
            else:
                person['profile']['intellect'] += 1
            data['checksum'] = digest({k:v for k,v in data.items() if k!='checksum'})
            target = Campaign(self.catalog)
            with self.assertRaises(GameError):
                target.load_save(data, 0)
            self.assertIsNone(target.state)
