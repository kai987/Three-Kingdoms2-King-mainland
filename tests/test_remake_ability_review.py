"""Keep historical tuning independent of source transcriptions and earned gains."""
import csv
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch

from remake import facilities, tactical_ai, treasures
from remake.ability_review import ADJUSTMENTS, GROUP_B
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
        with (ROOT/'docs/verification/map-547-b/values.tsv').open() as f:
            final = {r['人物ID']: tuple(int(r[k]) for k in '统武智政魅')
                     for r in csv.DictReader(f, delimiter='\t')}
        # The approved follow-up for Liu Shan supersedes the frozen B01 vote.
        final['san14-candidate-0945'] = (3, 5, 38, 50, 68)
        self.assertEqual(set(final), {r['id'] for r in rows if r['group'].startswith('B')})
        self.assertEqual(set(GROUP_B), set(final) - {'san14-candidate-0457', 'san14-candidate-0126'})
        self.assertEqual(set(ADJUSTMENTS), {r['id'] for r in rows if r['group'] not in ('B11', 'B27')})
        self.assertEqual(sum(map(len, ADJUSTMENTS.values())), 43 + 35)
        for row in rows:
            i = self.catalog.ids[row['id']]
            source = OfficerProfile.from_catalog(self.catalog.by_id[i]['profile'])
            current = self.catalog.profiles[i]
            self.assertEqual(scores(source), tuple(map(int, row['original'].split())))
            expected = final.get(row['id'], tuple(map(int, row['reviewed'].split())))
            self.assertEqual(scores(current), expected, row['id'])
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

    def test_b01_study_updates_current_tactics_without_reapplying_base(self):
        pid = 'san14-candidate-0945'
        i = self.catalog.ids[pid]
        base = self.catalog.profiles[i]
        self.assertEqual(scores(base), (3, 5, 38, 50, 68))
        state = NS(extension={'facilities': {'study': {}}})
        person = NS(person_id=pid, runtime_id=i, profile=base, experience=0)
        self.assertEqual(tactical_ai.maximum_tactic(person), 1)
        q = facilities._study_quote(NS(catalog=self.catalog), state, person)
        self.assertEqual((q['gold'], q['after_min'], q['after_max']), (60, 41, 42))
        state.extension['facilities']['study'][str(i)] = 8
        person.profile = facilities.learned_profile(state, i, base)
        self.assertEqual(tactical_ai.maximum_tactic(person), 3)
        self.assertEqual(scores(person.profile), (3, 5, 46, 50, 68))
        self.assertIs(self.catalog.profiles[i], base)
        self.assertEqual(base.intellect, 38)

    def test_group_b_previous_study_and_capped_v1_martial(self):
        for case, number, bonus, result in (
                ('campaigns/194-06', '0987', 0, (90, 100, 26, 13, 36)),
                ('supplements/279-11', '0773', 10, (84, 68, 89, 64, 66))):
            path = ROOT / 'game/data' / (case + '.json')
            pid = 'san14-candidate-' + number
            with patch.dict(ADJUSTMENTS):
                del ADJUSTMENTS[pid]
                catalog = Catalog(path)
            i = catalog.ids[pid]
            if not bonus:
                catalog.profiles[i] = OfficerProfile(**catalog.by_id[i]['profile'])
                self.assertEqual(catalog.profiles[i].martial_strength, 99)
            game = Campaign(catalog, record_journal=False)
            game.command('new', dict(faction='observer', seed=2026), 0)
            if bonus:
                game.state.extension['facilities']['schema'] = 'tk2-facilities-v1'
                game.state.extension['facilities']['study'][str(i)] = bonus
                game.state.officers[i].profile = game.person_profile(game.state, i)
                treasures.synchronize(game, game.state)
            saved = game.export_save()
            target = Campaign(Catalog(path), record_journal=False)
            target.load_save(saved, 0)
            self.assertEqual(scores(target.state.officers[i].profile), result)
            self.assertEqual(target.state.rng, game.state.rng)
            if bonus:
                self.assertEqual(target.state.extension['facilities']['study'][str(i)], 8)
            migrated = target.export_save()
            target.load_save(migrated, target.revision)
            self.assertEqual(target.export_save(), migrated)

    def test_unchanged_opening_allocation(self):
        with patch.dict(ADJUSTMENTS, {}, clear=True):
            original = Catalog(self.path).opening_garrisons
        catalog = Catalog(self.path)
        with patch('remake.campaign.resolve_opening_garrisons', wraps=resolve_opening_garrisons) as resolve:
            self.assertEqual(catalog.opening_garrisons, original)
            self.assertIs(catalog.opening_garrisons, catalog.opening_garrisons)
            resolve.assert_called_once_with(catalog)

    def test_legacy_battle_reconciles_only_the_matching_martial_score(self):
        with patch.dict(ADJUSTMENTS, {}, clear=True), patch.object(facilities, 'SCHEMA', 'tk2-facilities-v1'):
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
        with patch.dict(ADJUSTMENTS, {}, clear=True), patch.object(facilities, 'SCHEMA', 'tk2-facilities-v1'):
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


class HistoricalLearningTests(TestCase):
    def test_career_and_school_have_separate_saved_bases(self):
        from remake import scholarship
        catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')
        game = Campaign(catalog, record_journal=False)
        game.state = state = game._new('wei', 2026)
        pids = tuple(scholarship.PATHS)
        ids = [catalog.ids[p] for p in pids]
        values = lambda s: [s.officers[i].profile.intellect for i in ids]
        self.assertEqual(values(state), [46, 76, 48])
        unaged = game._new('wei', 2026, lifespan='none')
        self.assertEqual(values(unaged), [55, 89, 53])
        self.assertEqual(state.rng, unaged.rng)
        ident = ids[1]
        state.extension['facilities']['study'][str(ident)] = 3
        state.officers[ident].profile = game.person_profile(state, ident)
        treasures.synchronize(game, state)
        saved = game.export_save()
        restored = Campaign(catalog, record_journal=False)
        restored.load_save(saved, 0)
        self.assertEqual(restored.export_save(), saved)
        entry = next(row for row in restored.view()['catalog']['library'] if row['id'] == ident)
        self.assertEqual((entry['study_gain'], entry['career']['base'], entry['intellect']), (3, 76, 79))
        before = deepcopy(state.rng)
        state.year = 210
        scholarship.refresh(game, state)
        self.assertEqual(values(state), [46, 87, 53])
        self.assertIsNone(facilities._study_quote(game, state, state.officers[ident]))
        scholarship.refresh(game, state)
        self.assertEqual(values(state), [46, 87, 53])
        state.year = 219
        scholarship.refresh(game, state)
        self.assertEqual(values(state), [55, 92, 53])
        self.assertEqual(state.rng, before)
        self.assertEqual(catalog.profiles[ident].intellect, 89)

    def test_annual_cursor_updates_once_and_skips_fantasy(self):
        from remake import scholarship
        c = Catalog(ROOT/'game/data/campaigns/208-10.json')
        game = Campaign(c, record_journal=False)
        s = game._new('observer', 2026)
        ident = c.ids['san14-candidate-0988']
        self.assertEqual(s.officers[ident].profile.intellect, 76)
        with patch.object(scholarship, 'refresh', wraps=scholarship.refresh) as update:
            s.year, s.month = 210, 1
            game._monthly_calendar(s)
            self.assertEqual(s.officers[ident].profile.intellect, 84)
            s.month = 2
            game._monthly_calendar(s)
            self.assertEqual(update.call_count, 1)
        with patch.dict(c.data['main_scenario'], group='if'):
            self.assertFalse(scholarship.enabled(c, s))
