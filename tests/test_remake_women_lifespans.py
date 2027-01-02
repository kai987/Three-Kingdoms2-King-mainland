"""Campaign registration, natural retirement and old-save boundaries for three women."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import observer, women_debut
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
