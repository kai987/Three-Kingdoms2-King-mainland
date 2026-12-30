"""Convoys use actual travel, arrival, resource and save transactions."""
from copy import deepcopy
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'tests')]
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError
from remake import command_books, civil_staff, domestic, equipment, logistics, treasures
from remake.battle_supply import BUDGET_DAYS
from remake.march_core import using_backend
from remake.march_supply import required_grain
from remake.officers import YearState, initialize_officer, year_state
from campaign_fixtures import record_garrison_charges
from test_remake_domestic import domestic_catalog


def transport_catalog(*, sea=False, long=False, rear=False):
    data = deepcopy(domestic_catalog().data)
    data['id'] = 'controlled-transport'
    for row in data['travel_routes']:
        if {row['from'], row['to']} == {'xiangyang', 'nanjun'}:
            if sea:
                row.update(mode='sea', terrain='sea', distance_km=300, land_km=0, sea_km=300, days=10)
            elif long:
                row.update(distance_km=900, land_km=900, days=30)
    if rear:
        front_link = {'nanyang', 'xiangyang'}
        data['links'] = [link for link in data['links'] if set(link) != front_link]
        data['travel_routes'] = [row for row in data['travel_routes']
                                 if {row['from'], row['to']} != front_link]
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'transport.json'; p.write_text(json.dumps(data, ensure_ascii=False))
        return Catalog(p)


class LogisticsTests(unittest.TestCase):
    def game(self, **options):
        game = Campaign(transport_catalog(**options))
        game.command('new', dict(faction='shu', seed=2026), 0)
        game.command('set_logistics', dict(city='xiangyang', policy=dict(target_city='nanjun')), game.revision)
        return game

    def dispatch(self, game, *, ids=None, mode='land', cargo=None):
        if ids is None: ids = [999]
        cargo = cargo or dict(gold=100, grain=200, reserves=300)
        return game.command('dispatch_transport', dict(source='xiangyang', target='nanjun', officers=ids,
            cargo=cargo, route_mode=mode), game.revision)

    def advance_due(self, game):
        target = min(row['journeys'][-1]['arrival_turn'] for row in game.state.extension['logistics']['convoys'])
        while game.state.turn < target:
            game._complete_turn(game.state)
        game.state.phase = 'arrivals'
        books = deepcopy(game.state.extension['command_books'])
        game.command('arrivals', {}, game.revision)
        self.assertEqual(game.state.extension['command_books'], books,
                         'Delivery and escort return never debit another strategic order')

    def sync(self, game):
        civil_staff.synchronize(game, game.state, checks=False)
        logistics.synchronize(game, game.state)
        domestic.synchronize(game, game.state)
        treasures.synchronize(game, game.state)
        if 'equipment' in game.state.extension:
            equipment.synchronize(game, game.state)

    def fill(self, game, city_id, count):
        city = game.state.cities[city_id]
        for ident, row in game.catalog.by_id.items():
            if len(city.roster.officer_ids) >= count: break
            if ident in game.state.officers: continue
            definition = game.catalog.definitions[row['person_id']]
            if year_state(definition, game.state.year) != YearState.AVAILABLE: continue
            officer = initialize_officer(definition, ident, game.catalog.profiles[ident], year=game.state.year,
                faction_id=city.owner, loyalty=80, troops=0, rules=game.catalog.rules)
            game.state.officers[ident] = officer
            city.roster.officer_ids.append(ident)
        self.assertEqual(len(city.roster.officer_ids), count)
        self.sync(game); game.validate(game.state)

    def fails(self, game, payload, kind='dispatch_transport'):
        before, cursor = game.export_save(), game.revision
        with self.assertRaises((GameError, ValueError)):
            game.command(kind, payload, cursor)
        self.assertEqual(game.export_save(), before)
        self.assertEqual(game.revision, cursor)

    def test_ai_attack_grain_uses_rear_convoy_and_accounts_for_inbound_cargo(self):
        game = Campaign(transport_catalog(rear=True))
        game.command('new', dict(faction='wei', seed=2026), 0)
        game.command('end_turn', {}, game.revision)
        state = game.state
        domestic.prepare_ai(game, state, 'shu')
        source, target = state.cities['xiangyang'], state.cities['nanjun']
        source.grain, target.grain = 10000, 2000
        offices = domestic.appointments(state, 'shu')
        spare = [ident for ident in source.roster.officer_ids if ident not in (offices['civil'], offices['military'])]
        books = command_books.remaining(state, 'shu')

        self.assertTrue(logistics.dispatch_attack_grain(game, state, target, 5500,
                                                         protected_officers=spare[:1], max_turns=2))
        row, = state.extension['logistics']['convoys']
        self.assertEqual((row['source'], row['target'], row['officers']), (source.id, target.id, spare[1:]))
        self.assertEqual(row['cargo'], dict(gold=0, grain=3522, reserves=0, treasure=0))
        self.assertEqual(source.grain, 10000 - row['cargo']['grain'] - row['journeys'][0]['supply']['loaded'])
        self.assertGreaterEqual(source.grain, 5000)
        self.assertEqual(target.grain, 2000)
        self.assertEqual(command_books.remaining(state, 'shu'), books - 1)
        self.assertEqual(logistics.attack_grain_shortage(state, target, 5500), 0)
        self.assertFalse(logistics.dispatch_attack_grain(game, state, target, 5500))
        game.validate(state)

        with record_garrison_charges() as dues:
            self.advance_due(game)
        self.assertGreaterEqual(game.state.cities['nanjun'].grain + dues['nanjun'], 5500)
        self.assertTrue(game.state.extension['logistics']['convoys'][0]['delivery_done'])

    def test_observer_resupplies_a_stranded_attack_through_to_victory(self):
        from remake import logistics_strategy
        for stage in (0,logistics_strategy.WAR):
            with self.subTest(stage=stage), logistics_strategy.experiment(stage):
                self.assert_resupplied_victory(stage)

    def assert_resupplied_victory(self, stage):
        data = transport_catalog(rear=True).data
        data['rules']['ai_max_attacks_per_turn'] = 3
        data['initial_owners']['nanyang'] = 'shu'
        data['factions'] = [faction for faction in data['factions'] if faction['id'] != 'wei']
        data['faction_rulers'].pop('wei')
        data['initial_officers'][0].update(city='nanjun', ruler=False, troops=6000)
        data['initial_city_resources']['nanjun'].update(grain=0, reserves=0)
        for rear in ('xiangyang', 'nanyang'):
            data['initial_city_resources'][rear]['grain'] *= 2
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'endgame.json'
            path.write_text(json.dumps(data, ensure_ascii=False))
            game = Campaign(Catalog(path))
        game.command('new', dict(faction='observer', seed=2026), 0)

        # The official earns grain in this turn as well as receiving the convoy.
        harvest = domestic.view(game, game.state)['cities']['nanjun']['civil_turn']['grain']
        self.assertEqual(harvest, 91)
        game.command('observe_turn', {}, game.revision)
        reports = game.state.extension['logistics']['reports']
        arrival, = [row for row in reports if row['kind'] == 'transport_arrived']
        self.assertEqual((arrival['source'], arrival['target']), ('xiangyang', 'nanjun'))
        received = game.state.cities['nanjun'].grain
        old_reserve = required_grain(6000, 1, 1 + BUDGET_DAYS)
        if stage:
            self.assertGreater(received, 0)
            self.assertLess(received, old_reserve)
            self.assertEqual(received, arrival['details']['grain'] + harvest)
        else:
            self.assertGreaterEqual(received,old_reserve)
        self.assertFalse(game.state.settled_battles)

        # Recruitment and city dues can change the full reserve requirement
        # between dispatch and arrival. Allow that next income installment.
        for _ in range(3):
            finished = game.command('observe_turn', {}, game.revision)
            if game.state.phase == 'finished':
                break
        self.assertEqual(finished['catalog']['observer_winner'], 'shu')
        self.assertEqual(game.state.phase, 'finished')
        self.assertEqual(len(game.state.settled_battles), 1)

    def front_supply_game(self, *, keep_only_two_in_rear=False):
        data = transport_catalog(rear=True).data
        data['initial_city_resources']['xiangyang'].update(gold=5000, grain=10000, reserves=1000)
        data['initial_city_resources']['nanjun'].update(gold=250, grain=1500, reserves=0)
        data['initial_officers'].extend(dict(row, troops=2000, ruler=False)
                                        for row in data['initial_free_officers'])
        data['initial_free_officers'] = []
        if keep_only_two_in_rear:
            officers = [row for row in data['initial_officers'] if row['city'] == 'xiangyang'
                        and not row['ruler']]
            for row in officers[:2]:
                row['city'] = 'nanjun'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'rear-supply.json'
            path.write_text(json.dumps(data, ensure_ascii=False))
            game = Campaign(Catalog(path))
        game.command('new', dict(faction='observer', seed=2026, difficulty='normal'), 0)
        self.assertEqual([c.id for c in logistics._fronts(game, game.state, 'shu')], ['nanjun'])
        return game

    def test_policy_defaults_only_for_new_rows_and_reset_after_capture(self):
        game = self.front_supply_game()
        state = game.state
        rows = logistics._pool(state)['cities']
        with patch.object(logistics, '_new_city', wraps=logistics._new_city) as create:
            logistics.synchronize(game, state)
            create.assert_not_called()
            del rows['nanjun']
            logistics.synchronize(game, state)
            logistics.synchronize(game, state)
            create.assert_called_once_with(state.cities['nanjun'])
            policy = rows['nanjun']['policy']
            self.assertIsNot(policy, rows['xiangyang']['policy'])
            state.cities['nanjun'].owner = None
            logistics.synchronize(game, state)
            self.assertIsNone(rows['nanjun']['owner'])
            self.assertIsNot(rows['nanjun']['policy'], policy)
            self.assertEqual(rows['nanjun']['policy'], policy)
            self.assertEqual(create.call_count, 1)

    def test_supply_front_only_checks_neighbors_and_rechecks_after_treaty_or_capture(self):
        from remake import diplomacy, historical_campaigns

        game = self.front_supply_game()
        state = game.state
        treaties = diplomacy._pool(state)['treaties']
        # Both cities border the same faction. A distant treaty is irrelevant.
        graph = {'nanjun': ('jiangxia',), 'xiangyang': ('nanjun', 'jiangxia')}
        treaties['shu|wei'] = state.turn + 3
        with game._strategy_routes(), patch.object(game, '_directional_neighbors', return_value=graph), \
                patch.object(historical_campaigns, 'alliances', side_effect=AssertionError('global scan')), \
                patch.object(historical_campaigns, 'allied', wraps=historical_campaigns.allied) as check:
            def fronts():
                check.reset_mock()
                result = [c.id for c in logistics._fronts(game, state, 'shu')]
                self.assertEqual(check.call_count, 1)
                return result

            self.assertEqual(fronts(), ['nanjun', 'xiangyang'])
            treaties['shu|wu'] = state.turn + 1
            self.assertEqual(fronts(), [])
            treaties['shu|wu'] = state.turn
            self.assertEqual(fronts(), ['nanjun', 'xiangyang'])
            state.cities['jiangxia'].owner = 'wei'
            self.assertEqual(fronts(), [])
            check.assert_called_once_with(state, 'shu', 'wei')

    def test_observer_sends_rear_gold_and_grain_before_recruitment(self):
        game = self.front_supply_game()
        front = game.state.cities['nanjun']
        before = front.gold, front.grain
        dispatch = logistics.dispatch
        payments = []

        def record_dispatch(campaign, state, payload, owner, **kwargs):
            source = state.cities[payload['source']]
            gold, grain = source.gold, source.grain
            books = command_books.remaining(state, owner)
            row = dispatch(campaign, state, payload, owner, **kwargs)
            if owner == 'shu':
                payments.append(row['id'])
                orders = state.extension['command_books']['factions'][owner]['orders']
                self.assertNotIn('recruit', [order['kind'] for order in orders])
                self.assertEqual(orders[-1], dict(city=source.id, kind='dispatch_transport', cost=1))
                self.assertEqual(command_books.remaining(state, owner), books - 1)
                self.assertEqual(source.gold, gold - row['cargo']['gold'])
                self.assertEqual(source.grain, grain - row['cargo']['grain']
                                 - row['journeys'][0]['supply']['loaded'])
                self.assertGreaterEqual(source.gold, logistics.DEFAULT_POLICY['reserve_gold'])
                self.assertGreaterEqual(source.grain, logistics.DEFAULT_POLICY['reserve_grain'])
            return row

        with patch.object(logistics, 'dispatch', side_effect=record_dispatch):
            game.command('observe_turn', {}, game.revision)
        reports = [row for row in game.state.extension['logistics']['reports'] if row['owner'] == 'shu']
        self.assertEqual([row['kind'] for row in reports],
                         ['transport_departed', 'transport_arrived', 'transport_returned'])
        departure, arrival, returned = reports
        self.assertEqual(payments, [returned['details']['convoy_id']])
        self.assertEqual(returned['details']['reason'], 'escort_return')
        for row in (departure, arrival):
            self.assertEqual((row['source'], row['target']), ('xiangyang', 'nanjun'))
            self.assertEqual(payments, [row['details']['convoy_id']])
            self.assertGreater(row['details']['gold'], 0)
            self.assertGreater(row['details']['grain'], 0)
        self.assertEqual(departure['details']['gold'], arrival['details']['gold'])
        front = game.state.cities['nanjun']
        self.assertGreater(front.gold, before[0])
        self.assertGreater(front.grain, before[1])
        self.assertFalse(game.state.settled_battles)
        convoy, = game.state.extension['logistics']['convoys']
        self.assertEqual(convoy['status'], 'returning')
        escort, = convoy['officers']
        saved = game.export_save()
        restored = Campaign(game.catalog)
        restored.load_save(saved, 0)
        self.assertEqual(restored.export_save(), saved)
        restored.command('observe_turn', {}, restored.revision)
        self.assertNotIn(escort, logistics.marching_ids(restored.state))
        self.assertIn(escort, restored.state.cities['xiangyang'].roster.officer_ids)
        self.assertTrue(any(row['details']['convoy_id'] == convoy['id']
                            and row['details']['reason'] == 'returned'
                            for row in restored.state.extension['logistics']['reports']))

    def test_observer_keeps_rear_garrison_even_when_front_resources_are_low(self):
        game = self.front_supply_game(keep_only_two_in_rear=True)
        rear = game.state.cities['xiangyang']
        self.assertEqual(len(rear.roster.officer_ids), logistics.DEFAULT_POLICY['reserve_officers'])
        game.command('observe_turn', {}, game.revision)
        self.assertFalse([row for row in game.state.extension['logistics']['reports'] if row['owner'] == 'shu'])

    def test_foreign_territory_convoy_refuses_before_debit_and_reopens_on_alliance(self):
        for backend in ('python', 'rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = self.game()
                data = game.catalog.data
                state = game.state
                key = next(k for k,c in state.cities.items() if c.owner == 'wei')
                data['transit_control'] = {r['id']:[r['from'],r['to'],key]
                                           for r in data['travel_routes']}
                before = game.export_save()
                with self.assertRaises(GameError):
                    self.dispatch(game)
                self.assertEqual(game.export_save(), before)
                from remake import diplomacy
                pool = diplomacy._pool(game.state)
                pool['relations']['shu|wei'] = diplomacy.historic_floor(game.state)
                pool['treaties']['shu|wei'] = game.state.turn + 10
                self.dispatch(game)
                self.assertEqual(len(game.state.extension['logistics']['convoys']),1)

    def test_actual_dispatch_arrival_cargo_and_personnel_are_conserved(self):
        game = self.game()
        source = game.state.cities['xiangyang']; target = game.state.cities['nanjun']
        before = dict(gold=source.gold, grain=source.grain, reserves=source.reserves)
        destination = dict(gold=target.gold, grain=target.grain, reserves=target.reserves)
        available_books = command_books.remaining(game.state, 'shu')
        self.dispatch(game)
        self.assertEqual(command_books.remaining(game.state, 'shu'), available_books - 1)
        self.assertEqual(game.state.extension['command_books']['factions']['shu']['orders'][-1]['kind'],
                         'dispatch_transport')
        row = game.state.extension['logistics']['convoys'][0]
        source, target = game.state.cities['xiangyang'], game.state.cities['nanjun']
        self.assertEqual(source.gold, before['gold'] - 100)
        self.assertEqual(source.reserves, before['reserves'] - 300)
        self.assertEqual(logistics.in_transit_reserves(game.state), 300)
        self.assertEqual(target.gold, destination['gold'])
        self.assertIn(999, source.roster.officer_ids); self.assertNotIn(999, target.roster.officer_ids)
        self.assertIn(999, game._march_ids(game.state))
        self.assertTrue(source.action_used)
        snapshot = game.export_save()
        for _ in range(3): logistics.view(game, game.state)
        self.assertEqual(snapshot, game.export_save())
        loaded = Campaign(game.catalog); loaded.load_save(snapshot, 0)
        self.assertEqual(loaded.export_save(), snapshot)
        with record_garrison_charges() as dues:
            self.advance_due(game)
        target = game.state.cities['nanjun']
        self.assertEqual(target.gold, destination['gold'] + 100)
        row=game.state.extension['logistics']['convoys'][0]
        return_food=sum(r['grain'] for r in row['journeys'][-1]['supply']['refills'] if r['kind']=='city')
        self.assertEqual(target.grain, destination['grain'] + 199 - return_food - dues['nanjun'])
        self.assertEqual(target.reserves, destination['reserves'] + 300)
        self.assertTrue(row['delivery_done']);self.assertEqual(row['status'],'returning')
        self.assertNotIn(999,target.roster.officer_ids)
        self.assertIn(999,game.state.cities['xiangyang'].roster.officer_ids)
        self.assertIn(999,logistics.marching_ids(game.state))
        self.advance_due(game)
        self.assertFalse(game.state.extension['logistics']['convoys'])
        self.assertFalse(logistics.marching_ids(game.state))
        self.assertIn('city:nanjun', game.state.extension['logistics']['receipts'])
        game.validate(game.state)

    def test_returning_escorts_never_count_as_permanent_front_administrators(self):
        game = self.game()
        target = game.state.cities['nanjun']
        before = civil_staff._effective_count(game.state, target)
        self.dispatch(game)
        self.assertEqual(civil_staff._effective_count(game.state, game.state.cities['nanjun']), before)
        game.state.cities['nanjun'].owner = 'wei'
        self.assertEqual(civil_staff._effective_count(game.state, game.state.cities['nanjun']), before)
        # More than three turns away must not suppress a current staff shortage.
        data = deepcopy(transport_catalog(long=True).data)
        data['id'] = 'controlled-inbound-four-turns'
        next(r for r in data['travel_routes'] if r['from'] == 'xiangyang' and r['to'] == 'nanjun').update(distance_km=1500, land_km=1500, days=50)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'long.json'; p.write_text(json.dumps(data))
            game = Campaign(Catalog(p)); game.command('new', dict(faction='shu', seed=2026), 0)
        before = civil_staff._effective_count(game.state, game.state.cities['nanjun'])
        self.dispatch(game)
        self.assertGreater(game.state.extension['logistics']['convoys'][0]['journeys'][0]['arrival_turn'] - game.state.turn, 3)
        self.assertEqual(civil_staff._effective_count(game.state, game.state.cities['nanjun']), before)

    def test_arrival_training_counts_delivered_reserves_without_temporary_escort_troops(self):
        game = self.game()
        game.state.extension['domestic']['cities']['xiangyang']['morale'] = 90
        game.state.extension['domestic']['cities']['nanjun']['morale'] = 50
        target = game.state.cities['nanjun']
        before = domestic._garrison_troops(game, game.state, target)
        self.dispatch(game)
        expected = (before * 50 + 300 * 90) // (before + 300)
        self.advance_due(game)
        self.assertEqual(domestic.morale(game.state, 'nanjun'), expected)
        game.validate(game.state)

    def test_source_capture_does_not_delete_cargo_when_destination_stays_friendly(self):
        game = self.game()
        target = deepcopy(game.state.cities['nanjun'])
        self.dispatch(game)
        # Model surviving residents evacuating; only the convoy remains in the
        # captured source roster until the actual arrival moves its escort.
        source = game.state.cities['xiangyang']
        evacuated = [i for i in source.roster.officer_ids if i != 999]
        game.state.cities['nanjun'].roster.officer_ids.extend(evacuated)
        source.roster.officer_ids[:] = [999]
        game.state.cities['xiangyang'].owner = 'wei'
        self.sync(game)
        self.assertEqual(logistics.in_transit_reserves(game.state), 300)
        self.advance_due(game)
        self.assertEqual(game.state.cities['nanjun'].gold, target.gold + 100)
        self.assertEqual(game.state.cities['nanjun'].reserves, target.reserves + 300)
        self.assertIn(999, game.state.cities['nanjun'].roster.officer_ids)
        # The refuge is the actual unloading node; there is no zero-day queue.
        self.assertFalse(game.state.extension['logistics']['convoys'])

    def test_manual_limits_and_malformed_requests_are_atomic(self):
        game = self.game()
        valid = dict(source='xiangyang', target='nanjun', officers=[999],
                     cargo=dict(gold=100, grain=200, reserves=300), route_mode='land')
        for patch in (dict(source=[]), dict(target={}), dict(officers=[True]), dict(officers=['999']),
                      dict(officers=[999, 999]), dict(route_mode=[]), dict(cargo=dict(gold=-1, grain=0, reserves=0)),
                      dict(cargo=dict(gold=501, grain=0, reserves=0)), dict(officers=[951, 146, 999])):
            self.fails(game, dict(valid, **patch))
        self.fails(game, dict(city='xiangyang', policy=dict(target_city=[])), kind='set_logistics')
        self.dispatch(game)
        self.fails(game, valid)
        self.fails(game, dict(city='xiangyang', civil=999), kind='set_domestic')
        self.fails(game, dict(city='xiangyang', officer=999, troops=100), kind='allocate')

    def test_shared_command_pool_exhaustion_blocks_dispatch_and_preview_atomically(self):
        game = self.game()
        for _ in range(3):
            person = game.state.officers[999]
            # Spend three genuine standalone distributions; unchanged troop
            # counts are a no-op and never consume a command book.
            troops = person.troops - 1 if person.troops else 1
            game.command('allocate', dict(city='xiangyang', officer=999, troops=troops), game.revision)
        self.assertEqual(command_books.remaining(game.state, 'shu'), 0)
        self.assertEqual([r['kind'] for r in game.state.extension['command_books']['factions']['shu']['orders']],
                         ['allocate'] * 3)
        before = game.export_save()
        quote, reason = logistics.preview(game, game.state, 'xiangyang')
        self.assertIsNone(quote)
        self.assertEqual(reason, 'command_books')
        self.fails(game, dict(source='xiangyang', target='nanjun', officers=[999],
            cargo=dict(gold=100, grain=200, reserves=300), route_mode='land'))
        self.assertEqual(game.export_save(), before)

    def test_safe_search_uses_longer_land_detour_without_mutating_catalog(self):
        game = Campaign(Catalog(ROOT / 'game/data/campaigns/217-07.json'))
        game.command('new', dict(faction='shu', seed=2026), 0)
        # Neutral nodes are legal transit points, while the final city is friendly.
        for city in game.state.cities.values(): city.owner = 'shu'
        before = deepcopy(game.catalog.data)
        for backend in ('python', 'rust'):
            with self.subTest(backend=backend), using_backend(backend), patch.object(
                    game, '_ai_routes', (game.catalog.data, {}), create=True):
                direct = game._travel_path(game.state, 'yinping', 'shujun', 'shu', 'special')
                safe = logistics._safe_path(game, game.state, 'yinping', 'shujun', 'shu', 'land',
                                           dict(allow_sea=False, allow_special=False))
                policy = dict(allow_sea=False, allow_special=False)
                with patch.object(logistics, '_permitted_route', wraps=logistics._permitted_route) as tested:
                    first = logistics._safe_engine(game, policy)
                    second = logistics._safe_engine(game, policy)
                    self.assertIs(first.catalog.data, second.catalog.data)
                    self.assertEqual(tested.call_count, 0)
                    water = logistics._safe_engine(game, dict(policy, allow_sea=True))
                    self.assertIsNot(first.catalog.data, water.catalog.data)
                    self.assertGreater(tested.call_count, 0)
                game.state.cities['shujun'].owner = 'wei'
                self.assertIsNone(second._travel_path(game.state, 'yinping', 'shujun', 'shu', 'land'))
                game.state.cities['shujun'].owner = 'shu'
                self.assertIsNotNone(direct)
                self.assertIsNotNone(safe)
                self.assertGreater(len(safe['path']), 2)
                self.assertFalse(any(leg.get('hazard') for leg in safe['routes']))
        self.assertEqual(game.catalog.data, before)

    def test_marching_source_officers_do_not_satisfy_actual_guard_retention(self):
        game = self.game(long=True)
        game.command('transfer', dict(source='xiangyang', target='nanjun', officers=[146, 999], route_mode='land'), game.revision)
        game._complete_turn(game.state)
        self.assertEqual(len(game.state.cities['xiangyang'].roster.officer_ids), 4)
        proposed, reason = logistics.preview(game, game.state, 'xiangyang')
        self.assertIsNone(proposed); self.assertEqual(reason, 'no_spare_officer')
        self.fails(game, dict(source='xiangyang', target='nanjun', officers=[439], route_mode='land',
                             cargo=dict(gold=0, grain=0, reserves=0)))

    def test_personnel_only_automatic_support_uses_permanent_transfer_not_an_empty_convoy(self):
        game=self.game()
        game.command('set_logistics',dict(city='xiangyang',policy=dict(enabled=True,
            target_gold=0,target_grain=0,target_reserves=0,target_officers=1)),game.revision)
        proposed,reason=logistics.preview(game,game.state,'xiangyang')
        self.assertIsNone(proposed);self.assertEqual(reason,'no_surplus')
        post = game.state.extension['treasury']['cities']['xiangyang']
        self.assertEqual(post['governor'],146)
        with patch.object(treasures,'_governor',wraps=treasures._governor) as choose:
            self.assertTrue(logistics.auto_dispatch_city(game,game.state,'xiangyang'))
            self.assertEqual(choose.call_count,1)
            self.assertEqual(post['governor'],439)
            self.assertFalse(logistics.auto_dispatch_city(game,game.state,'xiangyang'))
            self.assertEqual(choose.call_count,1)
        self.assertFalse(game.state.extension['logistics']['convoys'])
        rows=game.state.extension['travel']['marches']
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['kind'],'transfer')
        self.assertEqual(rows[0]['target'],'nanjun')
        self.assertEqual(len(rows[0]['officers']),1)
        self.assertTrue(game.state.cities['xiangyang'].action_used)
        before=game.export_save()
        self.assertFalse(logistics.auto_dispatch_city(game,game.state,'xiangyang'))
        self.assertEqual(game.export_save(),before)
        game.validate(game.state)

    def test_cargo_gate_reports_personnel_at_the_decision_without_a_second_route_or_save_change(self):
        game = self.game()
        game.command('set_logistics', dict(city='xiangyang', policy=dict(enabled=True)), game.revision)
        self.dispatch(game)
        state = game.state
        before = game.export_save()
        with patch.object(logistics, '_safe_quote', side_effect=AssertionError('route quoted again')):
            self.assertFalse(logistics.auto_dispatch_city(game, state, 'xiangyang'))
        report = game.view()['catalog']['logistics']['personnel_decisions']['xiangyang']
        self.assertEqual((report['reason'], report['target'], report['escorts']), ('already_dispatched', 'nanjun', 1))
        self.assertEqual(report['present'], len(state.cities['xiangyang'].roster.officer_ids) - 1)
        self.assertEqual(report['spare'], max(0, report['present'] - report['retained']))
        self.assertFalse(report['route_checked'] or report['rations_checked'])
        self.assertEqual(game.export_save(), before)
        game.load_save(before, game.revision)
        self.assertEqual(game.view()['catalog']['logistics']['personnel_decisions'], {})

    def test_below_reserve_source_cannot_create_a_false_dispatch_preview(self):
        for resource in ('gold', 'grain', 'reserves'):
            game = self.game()
            game.command('set_logistics', dict(city='xiangyang', policy=dict(enabled=True)), game.revision)
            source = game.state.cities['xiangyang']
            reserve = game.state.extension['logistics']['cities'][source.id]['policy']['reserve_' + resource]
            # Move soldiers rather than deleting them when lowering reserves.
            if resource == 'reserves':
                game.state.cities['nanjun'].reserves += source.reserves - reserve + 1
            setattr(source, resource, reserve - 1)
            before = game.export_save()
            proposed, reason = logistics.preview(game, game.state, source.id)
            self.assertIsNone(proposed); self.assertEqual(reason, 'insufficient_resources')
            self.assertFalse(logistics.auto_dispatch_city(game, game.state, source.id))
            self.assertEqual(before, game.export_save())

    def test_convoy_already_at_home_skips_searching_other_friendly_cities(self):
        game = self.game()
        source = game.state.cities['xiangyang']
        stocks = source.gold, source.grain, source.reserves
        self.dispatch(game)
        row, = game.state.extension['logistics']['convoys']
        self.assertEqual(game.state.cities['nanjun'].owner, row['owner'])
        row['journeys'][-1]['supply']['retreat_requested'] = True
        with patch.object(logistics, '_safe_quote', wraps=logistics._safe_quote) as search:
            logistics.resolve_supply_retreats(game, game.state)
            search.assert_not_called()
        self.assertFalse(game.state.extension['logistics']['convoys'])
        source = game.state.cities['xiangyang']
        self.assertEqual((source.gold, source.grain, source.reserves), stocks)
        self.assertIn(999, source.roster.officer_ids)
        game.validate(game.state)

    def test_convoy_can_plan_a_retreat_from_a_captured_stop_during_ai(self):
        game = self.game()
        state = game.state
        home, captured = state.cities['xiangyang'], state.cities['nanjun']
        captured.owner = 'wei'
        state.phase = 'ai'
        returning = deepcopy(captured)
        returning.owner = home.owner
        policy = dict(allow_sea=False, allow_special=False)
        with patch.object(logistics, '_supply_routes', wraps=logistics._supply_routes) as batch:
            mode, quote = logistics._safe_quote(game, state, returning, home, policy)
            batch.assert_not_called()
        self.assertEqual(mode, 'land')
        self.assertEqual(quote['path'], ['nanjun', 'xiangyang'])

    def test_escort_leaving_before_first_return_meal_keeps_one_manifest(self):
        game = self.game(long=True)
        self.dispatch(game)
        self.advance_due(game)
        state = game.state
        row, = state.extension['logistics']['convoys']
        self.assertEqual(row['status'], 'returning')
        journey = row['journeys'][-1]
        departure = journey['departure_troops'].copy()
        self.assertIn('999', departure)

        # Model an escort becoming free after the return journey was
        # scheduled, before its first daily supply update.
        source = state.cities['xiangyang']
        escort = state.officers[999]
        source.roster.officer_ids.remove(999)
        source.reserves += escort.troops
        escort.troops, escort.loyalty, escort.faction_id = 0, 0, None
        state.extension['free_locations']['999'] = source.id
        self.sync(game)
        self.assertEqual(row['officers'], [])
        saved = game.export_save(compact=True)
        restored = Campaign(game.catalog)
        restored.load_save(saved, 0)

        restored._complete_turn(restored.state)
        restored.validate(restored.state)
        row, = restored.state.extension['logistics']['convoys']
        journey = row['journeys'][-1]
        self.assertEqual(journey['departure_troops'], departure)
        supply = journey['supply']
        self.assertEqual(supply['ration_manifests'], [
            {'tick': supply['start_tick'] + 1, 'troops': {}, 'reserves': 0},
        ])
        resumed = restored.export_save(compact=True)
        twin = Campaign(game.catalog)
        twin.load_save(resumed, 0)
        self.assertEqual(twin.export_save(compact=True), resumed)
        if twin.state.phase == 'arrivals':
            twin.command('arrivals', {}, twin.revision)
        home = twin.state.cities['xiangyang']
        actor = home.roster.officer_ids[0]
        twin.command('recruit_officer', dict(city=home.id, actor=actor, officer=999), twin.revision)
        self.assertEqual(twin.state.officers[999].faction_id, 'shu')
        convoy, = twin.state.extension['logistics']['convoys']
        self.assertEqual(convoy['officers'], [])
        self.assertEqual(convoy['journeys'][-1]['supply']['ration_manifests'], supply['ration_manifests'])
        saved = twin.export_save(compact=True)
        restored.load_save(saved, restored.revision)
        self.assertEqual(restored.export_save(compact=True), saved)

    def test_return_validation_checks_both_journeys_without_mutating_them(self):
        game = self.game()
        self.dispatch(game)
        self.advance_due(game)
        convoy, = game.state.extension['logistics']['convoys']
        outbound, returning = convoy['journeys']
        before = deepcopy(convoy)
        logistics.validate(game, game.state)
        self.assertEqual(convoy, before)
        for journey in (returning, outbound):
            quote = journey['quote']
            with patch.dict(quote, distance_km=quote['distance_km'] + 1):
                with self.assertRaisesRegex(ValueError, 'route arithmetic'):
                    logistics.validate(game, game.state)
        self.assertEqual(convoy, before)

    def test_target_capture_returns_over_real_time_and_does_not_reserve_enemy_slots(self):
        game = self.game()
        origin = deepcopy(game.state.cities['xiangyang'])
        self.dispatch(game)
        game.state.cities['nanjun'].owner = 'wei'
        game._reconcile_factions(game.state); self.sync(game)
        self.assertEqual(logistics._inbound(game.state, 'nanjun'), dict(gold=0, grain=0, reserves=0, treasure=0, officers=0))
        self.advance_due(game)
        row = game.state.extension['logistics']['convoys'][0]
        self.assertEqual(row['status'], 'returning')
        self.assertGreater(row['journeys'][-1]['arrival_turn'], game.state.turn)
        self.assertEqual(logistics.in_transit_reserves(game.state), 300)
        game.validate(game.state)
        self.advance_due(game)
        source = game.state.cities['xiangyang']
        self.assertEqual(source.gold, origin.gold)
        self.assertEqual(source.reserves, origin.reserves)
        self.assertLess(source.grain, origin.grain)
        self.assertIn(999, source.roster.officer_ids)
        self.assertFalse(game.state.extension['logistics']['convoys'])
        game.validate(game.state)

    def test_full_destination_accepts_cargo_without_inserting_escorts_or_repeating_delivery(self):
        game = self.game()
        self.dispatch(game)
        self.fill(game, 'nanjun', game.catalog.rules.city_officer_capacity)
        self.advance_due(game)
        row = game.state.extension['logistics']['convoys'][0]
        self.assertEqual(row['status'], 'returning');self.assertTrue(row['delivery_done'])
        self.assertEqual(logistics.in_transit_reserves(game.state), 0)
        before = game.export_save()
        logistics.process_arrivals(game, game.state)
        self.assertEqual(before, game.export_save())
        self.advance_due(game)
        self.assertFalse(game.state.extension['logistics']['convoys'])
        self.assertEqual(game._city_occupancy(game.state, game.state.cities['nanjun']), game.catalog.rules.city_officer_capacity)
        self.assertGreater(game.state.extension['logistics']['receipts'][str(999)], game.state.turn)

    def test_sea_requires_explicit_policy_and_weather_is_applied_once_while_waiting(self):
        game = self.game(sea=True)
        self.fails(game, dict(source='xiangyang', target='nanjun', officers=[999], route_mode='fastest',
                             cargo=dict(gold=100, grain=200, reserves=300)))
        game.command('set_logistics', dict(city='xiangyang', policy=dict(allow_sea=True)), game.revision)
        draws = game.state.rng.draws
        self.dispatch(game, mode='fastest')
        game.state.cities['nanjun'].gold=logistics.LIMIT
        self.assertEqual(game.state.rng.draws, draws + 1)
        self.fill(game, 'nanjun', game.catalog.rules.city_officer_capacity)
        self.advance_due(game)
        row = game.state.extension['logistics']['convoys'][0]
        self.assertEqual(row['status'], 'waiting')
        risk, = row['journeys'][0]['risks']
        self.assertTrue(risk['applied'])
        self.assertGreater(risk['before']['999'], 0)
        self.assertEqual(risk['before']['cargo'], 300)
        self.assertEqual(row['cargo']['reserves'], risk['after']['cargo'])
        self.assertEqual(game.state.officers[999].troops, risk['after']['999'])
        before, after = sum(risk['before'].values()), sum(risk['after'].values())
        self.assertEqual(after, before * risk['survival_numerator'] // risk['survival_denominator'])
        self.assertEqual(risk['lost'], before - after)
        cargo, lost, rng = deepcopy(row['cargo']), game.state.soldiers['lost'], deepcopy(game.state.rng)
        game._complete_turn(game.state); game.command('arrivals', {}, game.revision)
        row = game.state.extension['logistics']['convoys'][0]
        self.assertEqual(row['cargo'], cargo); self.assertEqual(game.state.soldiers['lost'], lost)
        self.assertEqual(game.state.rng, rng)
        game.validate(game.state)

    def test_signed_cargo_quote_and_weather_tampering_reject_atomically(self):
        game = self.game()
        self.dispatch(game)
        saved = game.export_save()
        for field in ('cargo', 'quote', 'eta', 'id', 'ref'):
            modified = deepcopy(saved)
            row = modified['state']['extension']['logistics']['convoys'][0]
            if field == 'cargo': row['cargo']['gold'] += 1
            elif field == 'quote': row['journeys'][0]['quote']['days'] += 1
            elif field == 'eta': row['journeys'][0]['arrival_turn'] += 1
            elif field == 'id': modified['state']['extension']['logistics']['next_id'] = row['id']
            else: row['officers'] = [True]
            modified['checksum'] = digest({k: v for k, v in modified.items() if k != 'checksum'})
            before, revision = game.export_save(), game.revision
            with self.assertRaises(GameError): game.load_save(modified, revision)
            self.assertEqual(game.export_save(), before); self.assertEqual(game.revision, revision)

    def test_extinction_abandons_only_actual_cargo_and_preserves_soldier_balance(self):
        game = self.game()
        self.dispatch(game)
        lost = game.state.soldiers['lost']
        for city in game.state.cities.values():
            if city.owner == 'shu': city.owner = 'wei'
        # This models ownership loss independently of the battle's officer handling.
        logistics.synchronize(game, game.state)
        self.assertFalse(game.state.extension['logistics']['convoys'])
        self.assertEqual(game.state.soldiers['lost'], lost + 300)
        self.assertFalse(logistics.in_transit_reserves(game.state))

    def test_generated_and_historical_escorts_share_one_real_convoy(self):
        game = self.game()
        candidate = game.state.extension['civil_staff']['cities']['nanjun']['candidate']['id']
        game.command('hire_staff', dict(city='nanjun', candidate=candidate), game.revision)
        game._complete_turn(game.state)
        game.command('transfer', dict(source='nanjun', target='xiangyang', officers=[candidate], route_mode='land'), game.revision)
        eta = game.state.extension['travel']['marches'][0]['arrival_turn']
        while game.state.turn < eta: game._complete_turn(game.state)
        game.command('arrivals', {}, game.revision)
        game._complete_turn(game.state)
        self.dispatch(game, ids=[999, candidate])
        self.assertEqual(set(logistics.marching_ids(game.state)), {999, candidate})
        saved = game.export_save()
        restored = Campaign(game.catalog); restored.load_save(saved, 0)
        self.assertEqual(saved, restored.export_save())
        self.advance_due(game)
        self.assertIn(999,game._march_ids(game.state))
        self.advance_due(game)
        self.assertIn(999, game.state.cities['xiangyang'].roster.officer_ids)
        self.assertIn(candidate, game.state.cities['xiangyang'].roster.officer_ids)
        self.assertEqual(game.state.officers[candidate].faction_id, 'shu')
        self.assertEqual(game.state.extension['civil_staff']['people'][candidate]['city'], 'xiangyang')
        game.validate(game.state)

    def test_blocked_intermediate_city_keeps_party_at_real_origin_without_duplicate_cargo(self):
        data = deepcopy(transport_catalog().data)
        data['initial_owners']['nanyang'] = 'neutral'
        data['initial_owners']['jiangxia'] = 'wei'
        data['factions'] = [r for r in data['factions'] if r['id'] != 'wu']
        data['faction_rulers'].pop('wu')
        next(r for r in data['factions'] if r['id'] == 'wei')['city'] = 'jiangxia'
        for row in data['initial_officers']:
            if row['city'] == 'nanyang': row['city'] = 'jiangxia'
            if row['person_id'] == 'san14-candidate-0179': row['ruler'] = False
        routes = data['travel_routes']
        routes[:] = [r for r in routes if {r['from'], r['to']} != {'xiangyang', 'nanjun'}]
        routes.append(dict(id='corridor:nanyang:nanjun', **{'from': 'nanyang', 'to': 'nanjun'},
            mode='land', terrain='plain', distance_km=30, land_km=30, sea_km=0, days=1))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'corridor.json'; p.write_text(json.dumps(data))
            game = Campaign(Catalog(p)); game.command('new', dict(faction='shu', seed=2026), 0)
        game.command('set_logistics', dict(city='xiangyang', policy=dict(target_city='nanjun')), game.revision)
        original=deepcopy(game.state.cities['xiangyang'])
        self.dispatch(game)
        self.assertEqual(game.state.extension['logistics']['convoys'][0]['journeys'][0]['quote']['path'],
                         ['xiangyang', 'nanyang', 'nanjun'])
        game.state.cities['nanyang'].owner = 'wei'; self.sync(game)
        self.advance_due(game)
        self.assertFalse(game.state.extension['logistics']['convoys'])
        self.assertEqual(game.state.cities['xiangyang'].gold,original.gold)
        self.assertEqual(game.state.cities['xiangyang'].reserves,original.reserves)
        loaded=Campaign(game.catalog);loaded.load_save(game.export_save(),0)
        self.assertEqual(loaded.export_save(),game.export_save())


if __name__ == '__main__':
    unittest.main()
