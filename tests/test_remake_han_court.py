"""Han ruler, event eligibility and retirement are confined to new early campaigns."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import dated_events, han_court as court, history_arc, logistics, succession, succession_depositions
from remake.campaign import Campaign, Catalog
from remake.session import CampaignSession

EARLY = [ROOT / 'game/data/campaigns' / (date + '.json') for date in ('184-02', '188-06')]


def launch(path=EARLY[1], player='han', *, world=False, lifespan='historical'):
    session = CampaignSession([path], record_journal=False)
    session.command('new', dict(faction=player, seed=18402, full_world=world, lifespan=lifespan), 0)
    return session


class HanCourt(unittest.TestCase):
    def test_playable_openings_preserve_garrisons_and_the_previous_catalog(self):
        for path in EARLY:
            legacy = Catalog(path, playable=True, previous_han=True)
            session = launch(path)
            game = session.game
            catalog = game.catalog
            self.assertNotEqual(catalog.sha256, legacy.sha256)
            expected = dict(legacy.data['initial_owners'])
            if path == EARLY[0]:
                expected.update(dict.fromkeys(('henei','hedong','hongnong','fengyi','fufeng'), 'han'))
                expected.update(anping='yellow_turban', qinghe='yellow_turban')
            self.assertEqual(catalog.data['initial_owners'], expected)
            self.assertEqual(legacy.data['faction_rulers']['han'], catalog.ids[court.HE_JIN])
            stocks, troops = catalog.opening_garrisons
            old_stocks, old_troops = legacy.opening_garrisons
            self.assertEqual(stocks, old_stocks)
            self.assertEqual(troops, {**old_troops, court.LING: 0})
            row = next(f for f in session._scenario_previews()[0]['factions'] if f['id'] == 'han')
            self.assertEqual((row['captain'], row['ruler_person_id']), ('刘宏', court.LING))
            self.assertEqual(row['name'], '漢')
            self.assertEqual(game.faction_name(game.state, 'han'), '漢')
            self.assertEqual(legacy.factions['han']['name'], '何进')
            home = game.state.cities['henan']
            self.assertIn(catalog.ids[court.HE_JIN], home.roster.officer_ids)
            self.assertNotIn(catalog.ids[court.LING], logistics._eligible(game, game.state, home))
            self.assertIn((court.LING, court.XIAN), succession.parent_child_pairs())
            self.assertNotIn(catalog.ids[court.XIAN], game.state.officers)
            self.assertNotIn(catalog.ids[court.SHAO], game.state.officers)
        late = EARLY[0].with_name('190-01.json')
        # Compare just the Han opening, before the later seats and roads overlays.
        current = Catalog(late, playable=True)
        self.assertEqual(Catalog(late).sha256, current.pre_han_sha256)
        self.assertEqual(current.pre_han_sha256, current.pre_seats_sha256)
        self.assertNotIn('han_court', current.data)

    def test_184_civil_jurisdiction_and_foreign_successors(self):
        game = launch(EARLY[0]).game
        state = game.state
        history = game.catalog.data['city_history']
        self.assertEqual(history['shujun']['neutral_label'], '益州漢官')
        self.assertEqual(history['yan']['authority_184']['kind'], 'official')
        self.assertEqual(history['fanyang']['authority_184']['kind'], 'volunteer')
        self.assertEqual(history['yizhou']['authority_184']['kind'], 'tribe')
        self.assertNotIn('authority_184', history.get('luzon', {}))
        for side in ('goguryeo', 'wuhuan'):
            original = game.catalog.factions[side]
            roster = state.cities[original['city']].roster.officer_ids
            leaders = state.extension['leaders']
            successor = next(i for i in roster if i != leaders[side])
            leaders[side] = successor
            row = next(f for f in dated_events.visible_factions(game.catalog, state) if f['id'] == side)
            self.assertEqual(row['captain'], game.catalog.by_id[successor]['name'])
            self.assertEqual(row['name'], original['name'])
            self.assertEqual(row['display_name'], original['name'])

    def test_previous_opening_restores_without_changing_the_next_new_game(self):
        session = launch(EARLY[0])
        old = Campaign(Catalog(EARLY[0], playable=True, previous_han=True), record_journal=False)
        old.command('new', dict(faction='han', seed=18402), 0)
        saved = old.export_save()
        session.load_save(saved, session.revision)
        self.assertEqual(session.export_save(), saved)
        self.assertEqual(session.game.state.extension['leaders']['han'], 131)
        session.command('new', dict(faction='han', seed=18402), session.revision)
        self.assertEqual(session.game.state.extension['leaders']['han'], 1196)

    def test_late_return_and_no_room_do_not_double_settle(self):
        game = launch().game
        state = game.state
        state.year, state.month = 189, 9
        for _ in range(2):
            court.process(game, state)
        self.assertEqual(state.extension['leaders']['han'], 1198)
        self.assertNotIn(1197, state.officers)
        game = launch().game
        state = game.state
        state.year, state.month = 189, 4
        court.process(game, state)
        state.month = 9
        with patch.object(game, '_city_occupancy', return_value=game.catalog.rules.city_officer_capacity):
            court.process(game, state)
        self.assertNotIn(1198, state.officers)
        self.assertEqual(state.officers[1197].loyalty, 100)
        court.process(game, state)
        self.assertEqual(state.extension['leaders']['han'], 1198)

    def test_both_transfers_once_and_he_jin_remains_eligible(self):
        for player in ('han', 'observer'):
            game = launch(player=player, world=player == 'observer').game
            state = game.state
            ids = game.catalog.ids
            state.year = 189
            leader = state.extension['leaders']
            home = state.cities['henan']
            ling = state.officers[ids[court.LING]]
            ling.troops = 150
            reserves = home.reserves
            with patch.object(court, 'initialize_officer', wraps=court.initialize_officer) as create:
                for month, expected, calls in ((3,court.LING,0), (4,court.SHAO,1), (8,court.SHAO,1),
                                                (9,court.XIAN,2), (10,court.XIAN,2)):
                    state.month = month
                    for _ in range(2):
                        succession_depositions.process(game, state)
                        self.assertEqual(leader['han'], ids[expected])
                        self.assertEqual(state.officers[leader['han']].loyalty, 100)
                        row = next(r for r in dated_events.visible_factions(game.catalog, state) if r['id'] == 'han')
                        self.assertEqual((row['name'], row['display_name'], row['captain'], row['ruler_person_id']),
                                         ('漢', '漢', game.catalog.by_id[ids[expected]]['name'], expected))
                        self.assertEqual(create.call_count, calls)
                        self.assertEqual(home.roster.officer_ids.count(leader['han']), 1)
                    if month == 8:
                        self.assertTrue(history_arc._eligible(game, state, history_arc.STORIES[
                            history_arc.kind('hejin')], history_arc.decisions(state)))
                        if player == 'han':
                            history_arc.execute(game, state, dict(kind=history_arc.kind('hejin'), branch='record'))
                        else:
                            history_arc.finish(game, state)
                        self.assertFalse(state.officers[ids[court.HE_JIN]].alive)
                        self.assertEqual(leader['han'], ids[court.SHAO])
                    if month == 4:
                        self.assertEqual(home.reserves, reserves+150)
                        self.assertFalse(ling.alive)
                self.assertTrue(state.officers[ids[court.SHAO]].alive)
                self.assertEqual(state.officers[ids[court.XIAN]].troops, 0)
                self.assertNotIn('han',state.extension['pending_succession'])

    def test_lifespan_changed_leadership_and_absence(self):
        game = launch(lifespan='none').game
        state = game.state
        state.year, state.month = 189, 4
        ids = game.catalog.ids
        leader = state.extension['leaders']
        game._spawn_eligible(state)
        court.process(game, state)
        self.assertNotIn(ids[court.SHAO], state.officers)
        del state.extension['lifespan']
        leader['han'] = ids[court.HE_JIN]
        court.process(game, state)
        self.assertEqual(leader['han'], ids[court.HE_JIN])
        leader['han'] = ids[court.LING]
        with patch.object(game, '_march_ids', return_value={ids[court.LING]}):
            court.process(game, state)
        self.assertEqual(leader['han'], ids[court.LING])
        court.process(game, state)
        self.assertEqual(leader['han'], ids[court.SHAO])
        state.month = 9
        state.extension['pending_succession']['han'] = {}
        court.process(game, state)
        self.assertNotIn(ids[court.XIAN], state.officers)
        state.extension['pending_succession'].clear()
        leader['han'] = ids[court.HE_JIN]
        self.assertEqual(game.faction_name(state, 'han'), '漢')
        court.process(game, state)
        self.assertNotIn(ids[court.XIAN], state.officers)


if __name__ == '__main__':
    unittest.main()
