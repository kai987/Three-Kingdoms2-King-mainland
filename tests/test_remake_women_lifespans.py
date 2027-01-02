"""Campaign registration, natural retirement and old-save boundaries for three women."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import households, marriage_register, observer, women_debut
from remake.campaign import Campaign, Catalog
from campaign_fixtures import advance_month

DATES = {
    'san14-candidate-0640': (176, 198, 232),
    'san14-candidate-0584': (177, 210, 237),
    'san14-candidate-0411': (178, 210, 239),
}


def start(scenario, lifespan='historical'):
    game = Campaign(Catalog(ROOT / 'game/data/campaigns' / (scenario + '.json'), playable=True))
    game.state = game._new(observer.SEAT, 2026, lifespan=lifespan)
    return game


def advance_to(game, year):
    while game.state.year < year:
        advance_month(game)
        game._reconcile_factions(game.state)
    game.validate(game.state)


class WomenLifespans(unittest.TestCase):
    def test_wu_widows_keep_read_only_records_after_remarriage_and_reload(self):
        catalog = Catalog(ROOT / 'game/data/campaigns/211-07-tongguan.json', playable=True)
        game = Campaign(catalog)
        view = game.command('new', dict(faction='wu', seed=2026, households=True,
                                         opening_marriages=1, officer_bonds=True), 0)
        state = game.state
        self.assertEqual(state.extension['free_locations'][str(catalog.ids['san14-candidate-0640'])], 'xiapi')
        self.assertEqual(len(view['catalog']['opening_widows']), 2)
        before = game.export_save()
        for _ in range(2):
            book = households.view(game, state)
            candidates = {p['key']: p for p in book['candidates']}
            records = [r for r in book['families'] if 'widowed_date' in r]
            self.assertEqual(len(records), 2)
            for husband, wife, end in ((556, 583, 20004), (378, 410, 21012)):
                self.assertNotIn(husband, state.officers)
                self.assertNotIn(wife, households._busy(state))
                self.assertIn(wife, state.cities['lujiang'].roster.officer_ids)
                self.assertEqual((state.officers[wife].faction_id, state.officers[wife].troops), ('wu', 0))
                self.assertEqual(candidates[wife]['previous'], 'widowed')
                record, = [r for r in records if r['parents'] == [husband, wife]]
                self.assertEqual((record['opening_date'], record['widowed_date']), (19912, end))
                self.assertTrue(record['widowed'])
                self.assertEqual(record['changes'], {})
        self.assertEqual(before, game.export_save())
        game.command('strategy', dict(action='marry', first=175, second=583, city='lujiang'), game.revision)
        loaded = Campaign(catalog)
        loaded.load_save(game.export_save(compact=True), 0)
        rows = households.view(loaded, loaded.state)['families']
        self.assertEqual([(r['parents'], r['widowed']) for r in rows if r['parents'][1] == 583],
                         [([556, 583], True), ([175, 583], False)])
        self.assertEqual(len(marriage_register.opening_widows(catalog, loaded.state)), 2)

    def test_widow_records_depend_on_opening_not_current_year_or_player(self):
        for scenario, expected in [('210-11', 0), ('211-07-tongguan', 2), ('238-01', 1), ('249-01', 0)]:
            game = start(scenario)
            households.configure(game, game.state)
            self.assertEqual(marriage_register.opening_widows(game.catalog, game.state), [])
            households.seed_opening(game, game.state)
            if scenario == '210-11':
                advance_to(game, 211)
            records = game._expanded_catalog_view(game.state).get('opening_widows', [])
            self.assertEqual(len(records), expected)
            if expected == 1:
                self.assertEqual(records[0]['parents'], [378, 410])

    def test_register_at_thirteen_then_become_available_at_fifteen(self):
        game = start('188-06')
        state = game.state
        for year in range(188, 195):
            advance_to(game, year)
            library = {row['person_id']: row for row in game._expanded_catalog_view(state)['library']}
            for pid, (birth, _, end) in DATES.items():
                with self.subTest(year=year, pid=pid):
                    ident = game.catalog.ids[pid]
                    entry = library[pid]
                    self.assertEqual(game.catalog.definitions[pid].birth_year, birth)
                    self.assertEqual((entry['debut'], entry['service'], entry['death']),
                                     (birth + 13, birth + 15, end))
                    self.assertEqual(ident in state.officers, year >= birth + 13)
                    self.assertEqual(str(ident) in state.extension['women_debut'], 13 <= year - birth < 15)
                    self.assertEqual(str(ident) in state.extension['free_locations'], year >= birth + 15)

    def test_retirement_once_only_after_last_year(self):
        for scenario, last in [('227-02', 233), ('235-01', 240)]:
            game = start(scenario)
            state = game.state
            for year in range(state.year, last + 1):
                advance_to(game, year)
                for pid, (_, old, end) in DATES.items():
                    if end < game.catalog.data['start_year']:
                        self.assertNotIn(game.catalog.ids[pid], state.officers)
                        continue
                    with self.subTest(year=year, pid=pid):
                        self.assertEqual(state.officers[game.catalog.ids[pid]].alive, year <= end)
                        self.assertNotIn(f'remove_after_death_year:{pid}:{old + 1}', state.year_events)
                        key = f'remove_after_death_year:{pid}:{end + 1}'
                        self.assertEqual(state.year_events.count(key), int(year > end))
            saved = game.export_save()
            restored = Campaign(game.catalog)
            restored.load_save(saved, 0)
            self.assertEqual(restored.export_save(), saved)

    def test_unlimited_lifespan_has_no_natural_death(self):
        game = start('238-01', lifespan='none')
        advance_to(game, 240)
        pid = 'san14-candidate-0411'
        self.assertTrue(game.state.officers[game.catalog.ids[pid]].alive)
        self.assertNotIn(f'remove_after_death_year:{pid}:240', game.state.year_events)

    def test_old_compact_save_beyond_all_three_boundaries_migrates_once(self):
        with patch.object(women_debut, 'apply_lifespans'):
            old = start('198-03')
            advance_to(old, 240)
            saved = old.export_save(compact=True)
        catalog = Catalog(old.catalog.path, playable=True)
        for _ in range(2):
            game = Campaign(catalog)
            game.load_save(saved, 0)
            for pid, (_, former, end) in DATES.items():
                self.assertFalse(game.state.officers[catalog.ids[pid]].alive)
                self.assertNotIn(f'remove_after_death_year:{pid}:{former + 1}', game.state.year_events)
                self.assertEqual(game.state.year_events.count(f'remove_after_death_year:{pid}:{end + 1}'), 1)
            saved = game.export_save(compact=True)

    def test_old_save_keeps_prior_deaths_and_absences_but_extends_living_officers(self):
        with patch.object(women_debut, 'apply_lifespans'):
            old = start('210-11')
            before = old.export_save()
            advance_to(old, 211)
            after = old.export_save()
        catalog = Catalog(old.catalog.path, playable=True)
        for saved, alive in [(before, True), (after, False)]:
            game = Campaign(catalog)
            game.load_save(saved, 0)
            advance_to(game, 212)
            self.assertNotIn(catalog.ids['san14-candidate-0640'], game.state.officers)
            for pid in ('san14-candidate-0584', 'san14-candidate-0411'):
                self.assertEqual(game.state.officers[catalog.ids[pid]].alive, alive)
                self.assertNotIn(f'remove_after_death_year:{pid}:211', game.state.year_events)
            current = game.export_save()
            restored = Campaign(catalog)
            restored.load_save(current, 0)
            self.assertEqual(restored.export_save(), current)
