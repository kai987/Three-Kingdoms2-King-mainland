"""Real 279 openings, choices, reloading and historical campaign objectives."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import test_remake_historical_campaigns as fixtures
from remake import history_arc as arc, historical_campaigns as campaigns
from remake.errors import GameError
from remake.session import CampaignSession
from remake.world_campaign import RIM

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT/'game/data/supplements/279-11.json'


class JinOpening(unittest.TestCase):
    def setUp(self):
        self.base = fixtures.HistoricalCampaignTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)

    def opening(self, faction='wei'):
        game = fixtures.Headless(fixtures.Catalog(CATALOG))
        game.command('new', dict(faction=faction, seed=2026), 0)
        return game

    def test_opening_flood_receipt_survives_large_recruitment_batch(self):
        from remake.events import LIMIT
        game = fixtures.Headless(fixtures.Catalog(CATALOG))
        game.command('new', dict(faction='wei', seed=2026, disaster_rules_version=19), 0)
        state = game.state
        from remake import clerk_pool
        staff = state.extension['civil_staff']
        self.assertEqual(staff['next_id'] - 1, 122)
        retained = clerk_pool.index(staff)
        self.assertEqual({key: len(entries) for key, entries in retained.items()}, {'wei': 10, 'wu': 10})
        journal = state.extension['events']['items']
        self.assertLessEqual(len(journal), LIMIT)
        self.assertEqual([row['details']['staff_id'] for row in journal if row['kind']=='staff_candidate'],
                         [entry['person']['id'] for entry in retained['wei']])
        self.assertEqual(sum(row['kind'] == 'campaign_start' for row in journal), 1)
        receipt, = [row for row in journal if row['kind'] == 'city_disaster'
                    and row['city_ids'] == ['guangping']]
        loss = receipt['details']
        self.assertEqual((loss['disaster'], loss['gold'], loss['grain']), ('flood', 14, 592))
        city = state.cities['guangping']
        self.assertEqual((city.gold, city.grain), (699, 29028))
        self.assertEqual(self.base.resume(game).state.extension['events']['items'], journal)

    def choose(self, game, key, branch='record'):
        payload = dict(kind=arc.kind(key), branch=branch)
        game.command(arc.COMMAND, payload, game.revision)
        saved = self.base.resume(game)
        self.assertEqual(arc.decisions(saved.state)[arc.kind(key)], branch)
        with self.assertRaises(GameError):
            saved.command(arc.COMMAND, payload, saved.revision)
        return saved

    def test_sources_and_actual_six_columns(self):
        subprocess.run([sys.executable, '-I', '-S', '-B', str(ROOT/'game/jin_opening.py'), '--check'], check=True)
        spec = json.loads((ROOT/'game/config/supplements/279-11.json').read_text())
        game = self.opening()
        state = game.state
        self.assertEqual((state.year, state.month, len(state.cities)), (279, 11, 159))
        self.assertEqual(set(state.extension['leaders']), {'wei', 'wu', 'guo_ma'})
        self.assertEqual(len({row[0] for row in spec['fronts']}), 6)
        total = 0
        for city, direction, troops, names in spec['fronts']:
            officers = [state.officers[i] for i in state.cities[city].roster.officer_ids]
            self.assertEqual(state.cities[city].owner, 'wei')
            self.assertEqual(sum(o.troops for o in officers), troops, direction)
            self.assertEqual({game.catalog.definitions[o.person_id].name for o in officers}, set(names))
            total += troops
        self.assertEqual(total, 210000)
        self.base.resume(game)

    def test_jin_is_established_without_an_invented_265_event(self):
        game = self.opening()
        self.assertEqual([r['kind'] for r in arc.view(game, game.state)], [arc.kind('fleet')])
        game = self.choose(game, 'fleet')
        self.assertNotIn(arc.kind('jin'), arc.decisions(game.state))
        self.assertEqual(campaigns.priority_targets(game.state, 'wei', ['nanjun','danyang','henan']), ({'nanjun'},'nanjun'))
        alternate = self.choose(self.base.resume(game), 'jiahq', 'diverge')
        self.assertEqual(campaigns.priority_factions(alternate.state), ())
        game = self.choose(game, 'jiahq')
        self.assertEqual(campaigns.priority_factions(game.state), ('wei',))
        self.assertEqual(game.state.cities['danyang'].owner, 'wu')
        self.base.advance(game)
        self.base.resume(game)

    def test_wu_can_refuse_surrender_and_change_the_outcome(self):
        for branch in ('record', 'diverge'):
            game = self.opening('wu')
            game.command('end_turn', {}, game.revision)
            state = self.base.resume(game).state
            # Isolate the March window without changing the recorded November choices.
            state.phase = 'city'
            state.year, state.month, state.day, state.turn = 280, 3, 1, 13
            action = next(r for r in arc.view(game,state) if r['kind'] == arc.kind('jianye'))
            self.assertFalse(action['can_record'])
            state.cities['lujiang'].owner = 'wei'
            with fixtures.grain_units.using(state):
                arc.execute(game, state, dict(kind=action['kind'], branch=branch))
                campaigns.validate_event(game.catalog, state, state.extension['events']['items'][-1])
                arc.validate(game.catalog, state, state.extension[arc.RECEIPTS])
            self.assertEqual(state.cities['danyang'].owner, 'wu' if branch == 'diverge' else 'wei')

    def test_hold_or_truce_prevents_offensive(self):
        game = self.choose(self.opening(), 'fleet', 'diverge')
        self.assertFalse(arc.view(game, game.state))
        self.assertFalse(campaigns.priority_factions(game.state))
        game = self.base.opening('219-07','wei',start_month=8,initial_alliance=['wei','shu'])
        self.assertNotIn(arc.kind('floodfan'), [r['kind'] for r in arc.view(game, game.state)])

    def test_other_seats_observer_full_world(self):
        for side in ('wu','guo_ma','observer'):
            with self.subTest(side=side):
                session = CampaignSession([CATALOG],record_journal=False)
                session.command('new', dict(faction=side, full_world=True, seed=2026), 0)
                game = session.game
                deccan = {'ujjain', 'paithan', 'vijayapuri'}
                self.assertTrue(deccan <= game.state.cities.keys())
                self.assertTrue({'piling', 'xiangcheng'} <= game.state.cities.keys())
                self.assertEqual(len(game.state.cities), 238)
                self.assertEqual(len(game.state.cities.keys() - RIM - {'zhouhu', 'piling', 'xiangcheng'} - deccan - {'merv','sogd','khwarazm','dayuan','kangju'}), 213)
                self.assertEqual(game.state.cities['zhouhu'].owner, 'realm_zhouhu')
                self.assertEqual(len(RIM), 14)
                self.assertTrue(RIM <= game.state.cities.keys())
                self.assertFalse(arc.view(game,game.state))
                game.command('observe_turn' if side=='observer' else 'end_turn', {}, game.revision)
                saved = self.base.resume(game)
                self.assertEqual(arc.decisions(saved.state),
                                 {arc.kind('fleet'):'record', arc.kind('jiahq'):'record'})
                # Observer runs combat too. Only a genuine capture may change ownership.
                if saved.state.cities['danyang'].owner != 'wu':
                    self.assertTrue(any(e['kind']=='city_captured' and 'danyang' in e['city_ids']
                                        for e in saved.state.extension['events']['items']))
                self.assertGreater(sum(c.owner=='wu' for c in saved.state.cities.values()), 0)

    def test_flood_after_rain_withdrawal_and_actual_loss(self):
        for branch in ('record', 'diverge'):
            game = self.base.opening('219-07','wei',start_month=8)
            before = game.state.cities['xiangyang'].grain
            game = self.choose(game, 'floodfan', branch)
            loss = before * 30 // 100 if branch == 'record' else 0
            self.assertEqual(game.state.cities['xiangyang'].grain, before-loss)
            # Evacuating the lowlands does not cancel the pre-existing siege.
            self.assertEqual(campaigns.priority_factions(game.state), ('shu',))
            self.assertEqual(campaigns.priority_targets(game.state, 'shu', ['xiangyang'])[0], {'xiangyang'})

    def test_northern_expeditions_unmodified_rosters(self):
        self.assertEqual(len(arc.EXPEDITIONS), 14)
        for key in arc.EXPEDITIONS:
            story = arc.STORIES[arc.kind(key)]
            year, month = divmod(story.start, 12)
            with self.subTest(key=key):
                base = '227-02' if year < 240 else '238-01' if year < 249 else '249-01'
                game = self.base.opening(base, 'shu')
                # Isolate the event date. Keep the scenario roster and ownership unchanged.
                state = game.state
                state.turn = (story.start - (state.year*12 + state.month-1))*3 + 1
                state.year, state.month = year, month+1
                grain = state.cities['hanzhong'].grain
                self.assertIn(story.kind, [r['kind'] for r in arc.view(game, state)])
                with fixtures.grain_units.using(state):
                    arc.execute(game, state, dict(kind=story.kind, branch='record'))
                    campaigns.validate_event(game.catalog, state, state.extension['events']['items'][-1])
                    arc.validate(game.catalog, state, state.extension[arc.RECEIPTS])
                self.assertNotIn(story.kind, [r['kind'] for r in arc.view(game, state)])
                self.assertEqual(game.state.cities['hanzhong'].grain, grain - grain * arc.RAIDS[key] // 100)
                targets, first = campaigns.priority_targets(game.state, 'shu', game.state.cities)
                self.assertEqual(targets, {c for c,_ in story.seats[1:]})
                self.assertIn(first, targets)
