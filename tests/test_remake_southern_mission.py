"""The historical voyage, construction budgets and saved troop ledger."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import domestic, southern_mission as mission
from remake.campaign import Campaign, Catalog, GameError
from campaign_fixtures import advance_month


class Headless(Campaign):
    def view(self):
        return {}


class SouthernMissionTests(unittest.TestCase):
    def start(self, scenario='249-01', faction='wu'):
        catalog = Catalog(ROOT / 'game/data/campaigns' / f'{scenario}.json')
        game = Headless(catalog)
        game.command('new', {'faction': faction, 'seed': 2026}, 0)
        return game

    def command(self, game, kind, **payload):
        game.command(kind, payload, game.revision)

    def next_turn(self, game):
        def skip_orders(state, _):
            game._complete_turn(state)
            game._reconcile_factions(state)

        self.command(game, 'end_turn')
        with patch.object(game, '_expanded_ai', skip_orders):
            self.command(game, 'ai', turn=game.state.turn)
        if game.state.phase == 'arrivals':
            self.command(game, 'arrivals')

    def begin_mission(self):
        return self.start('227-02')

    def realm_events(self, game):
        stream = game.state.extension['events']
        return [row['kind'] for row in [*stream.get('milestones', []), *stream['items']]
                if row['kind'] in mission.EVENTS]

    def reach_offer(self, game):
        self.assertEqual(self.realm_events(game), [mission.DEPARTED])
        while mission.view(game, game.state)['stage'] == 'survey':
            self.next_turn(game)
        self.assertEqual(self.realm_events(game), [mission.DEPARTED, mission.LANDED])
        self.assertEqual(game.state.cities['luzon'].owner, 'neutral')

    def round_trip(self, game):
        save = game.export_save()
        restored = Headless(game.catalog)
        restored.load_save(save, 0)
        self.assertEqual(restored.export_save(), save)
        return restored

    def test_single_dispatch_and_world_report_do_not_repeat(self):
        for faction in ('wu', 'wei', 'shu', 'observer'):
            with self.subTest(faction=faction):
                game = self.start('227-02', faction)
                state = game.state
                self.assertEqual(self.realm_events(game), [mission.DEPARTED])
                row, = [r for r in state.extension['events']['items'] if r['kind'] == mission.DEPARTED]
                self.assertEqual(row['person_ids'], list(mission.ENVOYS))
                self.assertEqual(row['audience'], 'player' if faction == 'wu' else 'world')
                before = game.export_save()
                with patch.object(game, '_known_routes', wraps=game._known_routes) as routes:
                    mission.process(game, state)
                    mission.process(game, state)
                    routes.assert_not_called()
                self.assertEqual(before, game.export_save())
                restored = self.round_trip(game)
                if faction != 'wu':
                    self.assertIsNone(mission.view(restored, restored.state))
                    self.assertEqual(mission.in_transit_troops(restored.state), 0)
                    with self.assertRaises(GameError):
                        mission.execute(restored, restored.state, {'action': 'decline'})

    def test_shared_sea_leg_quoted_once_and_ownership_is_live(self):
        game = self.start('238-01')
        state = game.state
        state.cities['yizhou'].owner = 'wu'
        with patch.object(mission, 'evaluate_leg', wraps=mission.evaluate_leg) as evaluate:
            routes = game._known_routes(state)
            quotes = mission._voyages(game, state, routes)
            self.assertEqual([q['port'] for q in quotes], ['yizhou', 'kuaiji'])
            self.assertEqual(evaluate.call_count, 2)
            state.cities['yizhou'].owner = 'neutral'
            self.assertEqual([q['port'] for q in mission._voyages(game, state, routes)], ['kuaiji'])
            self.assertEqual(evaluate.call_count, 4)
            state.cities['kuaiji'].owner = 'neutral'
            self.assertFalse(mission._voyages(game, state, routes))
            self.assertEqual(evaluate.call_count, 4)

    def test_later_openings_have_the_returned_envoys_without_replaying_departure(self):
        for scenario in ('234-02','235-01','238-01','249-01','263-05'):
            with self.subTest(scenario=scenario):
                game = self.start(scenario)
                ids = [game.catalog.ids[pid] for pid in mission.ENVOYS]
                self.assertEqual([game.catalog.name(ident) for ident in ids], ['朱應', '康泰'])
                self.assertEqual(self.realm_events(game), [])
                for pid, ident in zip(mission.ENVOYS, ids):
                    plan = game.catalog.data['era_assignments'][pid]['appearance_plan']
                    self.assertEqual((plan['mission_departure_year'], plan['start']), (227, [230, 12]))
                    if scenario == '263-05':
                        self.assertNotIn(ident, game.state.officers)
                    else:
                        self.assertIn(ident, game.state.cities['kuaiji'].roster.officer_ids)
                        self.assertEqual(game.state.officers[ident].faction_id, 'wu')
                self.round_trip(game)

    def test_delayed_dispatch_checks_the_actual_front_and_has_a_deadline(self):
        game = self.start('225-07')
        state = game.state
        while (state.year, state.month) < (227, 2):
            advance_month(game)
            game._reconcile_factions(state)
        dai = state.officers[game.catalog.ids['san14-candidate-0985']]
        for key in ('jiaozhi', 'nanhai'):
            state.cities[key].owner = 'wei'
            mission.process(game, state)
            self.assertNotIn(mission.COMMAND, state.extension)
            state.cities[key].owner = 'wu'
        dai.faction_id = 'wei'
        mission.process(game, state)
        self.assertNotIn(mission.COMMAND, state.extension)
        dai.faction_id = 'wu'
        with patch.dict(game.catalog.data['main_scenario'], group='if'):
            mission.process(game, state)
            self.assertNotIn(mission.COMMAND, state.extension)
        mission.process(game, state)
        self.assertEqual(self.realm_events(game), [mission.DEPARTED])
        late = self.start('238-01')
        late.state.year = 244
        mission.process(late, late.state)
        self.assertNotIn(mission.COMMAND, late.state.extension)

    def test_gulf_itinerary_and_legacy_ordinals(self):
        previous = ['linyi', 'funan', 'dunxun', 'panpan', 'sidiao', 'yediao', 'pyu', 'shan']
        gulf = ['linyi', 'funan', 'jinlin', 'dunxun', 'panpan', 'langyaxiu', 'sidiao', 'yediao', 'pyu', 'shan']
        for stops in (previous, gulf):
            with self.subTest(stops=stops):
                game = self.start('227-02', 'observer')
                record = game.state.extension[mission.COMMAND]
                self.assertEqual(record['itinerary'], 'gulf')
                record['itinerary'] = 'unknown'
                with self.assertRaises(ValueError):
                    mission.validate_state(game.catalog, game.state)
                if stops is previous:
                    del record['itinerary']
                else:
                    record['itinerary'] = 'gulf'
                for _ in range(42):
                    advance_month(game)
                    game._reconcile_factions(game.state)
                    count = game.state.extension[mission.COMMAND]['visited']
                    mission.process(game, game.state)
                    mission.process(game, game.state)
                    reached = game.state.extension[mission.COMMAND]['visited']
                    self.assertEqual(self.realm_events(game)[1:], ['southern_' + k for k in stops[:reached]])
                    if reached != count and reached in (3, 6):
                        game = self.round_trip(game)
                        record = game.state.extension[mission.COMMAND]
                        if stops is previous:
                            record['itinerary'] = 'gulf'
                        else:
                            del record['itinerary']
                        with self.assertRaises(ValueError):
                            mission.validate_state(game.catalog, game.state)
                        if stops is previous:
                            del record['itinerary']
                        else:
                            record['itinerary'] = 'gulf'
                self.assertEqual(reached, len(stops))

    def test_itinerary_survives_decline_and_returns_once_in_230(self):
        for player in ('wu', 'observer'):
            with self.subTest(player=player):
                game = self.start('227-02', player)
                if player == 'wu':
                    self.reach_offer(game)
                    self.command(game, mission.COMMAND, action='decline')
                    game.state.cities['kuaiji'].owner = 'wei'
                ids = [game.catalog.ids[pid] for pid in mission.ENVOYS]
                while (game.state.year, game.state.month) < (230, 11):
                    self.assertTrue(all(n not in game.state.officers for n in ids))
                    advance_month(game)
                    game._reconcile_factions(game.state)
                    before = game.state.rng.draws
                    mission.process(game, game.state)
                    snap = game.state.extension[mission.COMMAND]['visited']
                    mission.process(game, game.state)
                    self.assertEqual(game.state.rng.draws, before)
                    self.assertEqual(game.state.extension[mission.COMMAND]['visited'], snap)
                    if (game.state.year, game.state.month) == (229, 1):
                        game = self.round_trip(game)
                self.assertEqual([k for k in self.realm_events(game) if k in mission.STOPS], list(mission.STOPS))
                self.assertTrue(all(n not in game.state.officers for n in ids))
                for _ in range(3):
                    if player == 'observer':
                        with patch.object(game, '_expanded_ai', lambda state, _: game._complete_turn(state)):
                            self.command(game, 'observe_turn')
                    else:
                        self.next_turn(game)
                state = game.state
                self.assertEqual((state.year, state.month), mission.RETURN_DATE)
                for ident in ids:
                    home, = [c for c in state.cities.values() if ident in c.roster.officer_ids]
                    self.assertEqual(home.owner, 'wu')
                    self.assertEqual(home.id == 'kuaiji', player == 'observer')
                    self.assertEqual(state.officers[ident].troops, 0)
                    self.assertNotIn(str(ident), state.extension['free_locations'])
                    appearance, = [row for row in state.extension['events']['items']
                                   if row['kind'] == 'officer_appeared'
                                   and row['person_ids'] == [state.officers[ident].person_id]]
                    self.assertEqual((appearance['factions'], appearance['city_ids']), (['wu'], [home.id]))
                self.round_trip(game)

    def test_offers_once_in_window_and_decline_leaves_the_island_empty(self):
        self.assertIsNone(mission.view(earlier := self.start('225-07'), earlier.state))
        self.assertIsNone(mission.view(other := self.start(faction='wei'), other.state))
        game = self.begin_mission()
        departure = next(row for row in game.state.extension['events']['items']
                         if row['kind'] == mission.DEPARTED)
        self.assertEqual((departure['year'], departure['person_ids']), (227, list(mission.ENVOYS)))
        self.assertTrue(all(game.catalog.ids[pid] not in game.state.officers for pid in mission.ENVOYS))
        self.reach_offer(game)
        before = game.export_save()
        with self.assertRaises(GameError):
            self.command(game, mission.COMMAND, action='build', port='kuaiji', troops=9999)
        self.assertEqual(game.export_save(), before)
        self.command(game, mission.COMMAND, action='decline')
        game = self.round_trip(game)
        self.next_turn(game)
        self.assertEqual(mission.view(game, game.state)['stage'], 'declined')
        self.assertEqual(game.state.cities['luzon'].owner, 'neutral')
        self.assertEqual(self.realm_events(game), [mission.DEPARTED, mission.LANDED])

    def test_fleet_survives_typhoon_and_building_pauses_until_stocks_return(self):
        game = self.begin_mission()
        self.reach_offer(game)
        winter = mission.view(game, game.state)['routes'][0]['wind_days']
        while game.state.month != 6:
            self.next_turn(game)
        project = mission.view(game, game.state)
        self.assertGreater(project['routes'][0]['wind_days'], winter)
        self.assertEqual(project['routes'][0]['storm_max'], 20)
        city = game.state.cities['kuaiji']
        domestic.add_reserves(game, game.state, city, 40_000, recruited=True)
        city.gold += 100_000
        city.grain += 500_000
        game.validate(game.state)
        # Choose a storm with the real two-stage weather rule while keeping the
        # rest of the campaign deterministic independently of monthly draws.
        with patch.object(type(game.state.rng), 'next', side_effect=(0, 1)):
            self.command(game, mission.COMMAND, action='build', port='kuaiji', troops=40_000)
        travelling = mission.view(game, game.state)
        self.assertEqual(travelling['fleet']['storm_days'], 20)
        self.assertEqual(travelling['fleet']['arrival'] - travelling['fleet']['turn'],
                         (travelling['fleet']['wind_days'] + 29) // 10)
        self.assertEqual(mission.in_transit_troops(game.state), 40_000)
        game = self.round_trip(game)
        while mission.view(game, game.state)['stage'] == 'sailing':
            self.next_turn(game)
            self.assertEqual(mission.in_transit_troops(game.state), 40_000)
        self.assertEqual(game.state.cities['luzon'].owner, 'neutral')
        project = mission.view(game, game.state)
        source_ids = project['sources']
        for ident in source_ids:
            game.state.cities[ident].grain = 0
        # Even monthly income cannot pay the next full work allocation from
        # an empty food pool in this isolated turn.
        with patch.object(game, '_monthly_calendar'):
            self.next_turn(game)
        paused = mission.view(game, game.state)
        self.assertTrue(paused['paused'])
        self.assertEqual(paused['worked'], 0)
        game = self.round_trip(game)
        game.state.cities['kuaiji'].grain = 500_000
        for worked in range(10, 90, 10):
            self.next_turn(game)
            self.assertEqual(mission.view(game, game.state)['worked'], worked)
            self.assertEqual(game.state.cities['luzon'].owner, 'neutral')
        self.next_turn(game)
        self.assertEqual(mission.view(game, game.state)['stage'], 'built')
        self.assertEqual(game.state.cities['luzon'].owner, 'wu')
        self.assertEqual(game.state.cities['luzon'].reserves, 40_000)
        self.assertEqual([k for k in self.realm_events(game) if k not in mission.STOPS],
                         [mission.DEPARTED, mission.LANDED, mission.FOUNDED])
        self.assertEqual(mission.in_transit_troops(game.state), 0)
        self.round_trip(game)

    def test_inverse_work_schedule_is_rounded_to_a_day(self):
        self.assertEqual([mission.work_days(n) for n in (10_000, 20_000, 40_000, 80_000, 160_000)],
                         [360, 180, 90, 45, 23])


if __name__ == '__main__':
    unittest.main()
