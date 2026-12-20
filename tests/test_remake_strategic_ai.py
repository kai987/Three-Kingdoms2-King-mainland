"""Persistent objectives and real, resource-conserving campaign orders."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake.campaign import Campaign, Catalog, canonical, digest
from remake import (city_economy, command_books, diplomacy, facilities, grain_units, logistics,
                    logistics_rules, military_budget, treasures)
from remake.ai_rally import reinforce as reinforce_attack_front
from remake.errors import GameError
from remake.march_core import using_backend
from remake.march_supply import estimate as march_grain
from remake.session import faction_resources
from remake import defensive_coalitions, historical_campaigns
from remake.strategic_ai import StrategicAI, _open_ai_queue, leading_faction_cities, validate_strategies
from campaign_fixtures import legacy_grain_campaign, record_garrison_charges, controlled_catalog, confirm_default_placement


def catalog_from_data(data):
    with tempfile.TemporaryDirectory() as temporary:
        path=Path(temporary)/'strategic.json';path.write_text(json.dumps(data,ensure_ascii=False))
        return Catalog(path)


def strategy_routes(data, pairs):
    data['links'] = [[a, b] for a, b, _ in pairs]
    data['travel_routes'] = [dict(id=f'strategy:{a}:{b}', **{'from':a, 'to':b}, mode='land',
        terrain='plain', days=days, distance_km=days*30, land_km=days*30, sea_km=0) for a, b, days in pairs]


def strategic_catalog(*, defenders=1, troops=900, second=700, budget=3, unsafe=False, flank=False):
    data = deepcopy(controlled_catalog().data)
    data['rules']['ai_max_attacks_per_turn'] = budget
    active = ['nanyang','yingchuan','runan','xiangyang','nanjun','jiangxia']
    data.update(id='controlled-strategic-ai',active_cities=active,
                initial_owners=dict(zip(active,['wei','wei','wei','shu','shu','wu'])))
    rows = data['initial_officers']
    rows[0].update(city='nanyang',troops=700)
    rows[1].update(city='xiangyang',troops=troops)
    rows[2].update(city='yingchuan',troops=second)
    rows[3].update(city='runan',troops=600)
    rows[4].update(city='nanyang' if flank else 'runan',troops=300)
    data['initial_city_resources'] = {key:dict(gold=20 if flank and key=='nanyang' else 0,
        grain=3800,reserves=250 if flank and key=='nanyang' else 0) for key in active}
    data['city_income'] = {key:dict(gold=0,grain=0,reserves=0) for key in active}
    pairs = [('nanyang','xiangyang',20),('yingchuan','xiangyang',10),
             ('runan','nanyang',1),('runan','yingchuan',1),('xiangyang','nanjun',1)]
    if flank:
        pairs.append(('nanyang','jiangxia',1))
    strategy_routes(data, pairs)
    if unsafe:
        for row in data['travel_routes'][:2]:
            row.update(mode='sea',terrain='sea',land_km=0,sea_km=1200)
        data['start_month'] = 7
    if defenders>1:
        current=json.loads((ROOT/'game/data/campaigns/217-07.json').read_text())
        used={r['person_id'] for r in rows}
        for source in current['initial_officers']:
            if source['person_id'] in used:
                continue
            row=deepcopy(source);row.update(city='xiangyang',troops=troops,ruler=False)
            rows.append(row);used.add(row['person_id'])
            if sum(r['city']=='xiangyang' for r in rows)>=defenders:
                break
    return catalog_from_data(data)


def independent_fronts_catalog():
    data = deepcopy(strategic_catalog(troops=100, budget=1).data)
    data['travel_routes'][1].update(days=20, distance_km=600, land_km=600)
    data['links'].append(['jiangxia', 'nanjun'])
    data['travel_routes'].append(dict(id='strategy:jiangxia:nanjun', **{'from':'jiangxia', 'to':'nanjun'},
                                     mode='land', terrain='plain', days=20, distance_km=600, land_km=600, sea_km=0))
    return catalog_from_data(data)


class PreLogisticsCampaign(Campaign):
    """Preserve the exact pre-V2 strategic fixtures and their ration boundaries."""

    def _new(self, *args, **kwargs):
        state=super()._new(*args,**kwargs)
        from remake import logistics_strategy
        state.extension.pop(logistics_rules.FIELD,None)
        state.extension.pop(logistics_strategy.FIELD,None)
        return state


class StrategicAITests(unittest.TestCase):
    def new(self, **options):
        game=PreLogisticsCampaign(strategic_catalog(**options))
        game.command('new',dict(faction='shu',seed=2026,difficulty='normal'),0)
        return game

    def test_diplomatic_frontiers_scan_routes_once_per_proposal_and_recheck_control(self):
        from remake import diplomacy_ai
        game = self.new()
        state = game.state
        ai = StrategicAI(game, state)
        with game._strategy_routes():
            for owner in ('wu', 'shu', 'neutral'):
                state.cities['jiangxia'].owner = owner
                expected = {}
                for city in state.cities.values():
                    if city.owner != 'neutral':
                        expected.setdefault(city.owner, set()).update(
                            other.id for other in ai.neighbors(city)
                            if other.owner not in (city.owner, 'neutral'))
                with patch.object(game, '_known_routes', wraps=game._known_routes) as scan:
                    holdings, borders = diplomacy_ai._frontiers(ai)
                self.assertEqual(scan.call_count, 1)
                self.assertEqual(borders, expected)
                self.assertEqual(set(holdings), set(expected))

    def ai_turn(self,game):
        self.assertEqual(game.state.phase,'city')
        turn=game.state.turn
        game.command('end_turn',{},game.revision)
        game.command('ai',dict(turn=turn),game.revision)

    def resume(self,game):
        saved=game.export_save();other=PreLogisticsCampaign(game.catalog);other.load_save(saved,0)
        self.assertEqual(other.export_save(),saved)
        return other

    def after_warning(self, game):
        """Isolate the original assault/finance fixtures at their first eligible turn."""
        override = patch.dict(defensive_coalitions.START_TURN, normal=1)
        override.start()
        self.addCleanup(override.stop)
        state = game.state
        ai = StrategicAI(game, state)
        warnings = {}
        for owner, cities in leading_faction_cities(state).items():
            targets = {state.cities[key].owner for key in ai.attack_approaches(owner, sources=cities)} - {'neutral'}
            if targets:
                warnings[owner] = dict(members=sorted(targets), targets=dict.fromkeys(sorted(targets), state.turn))
        diplomacy._pool(state)[defensive_coalitions.FIELD] = warnings

    def give_ordinary_campaign_stock(self, game):
        # Fund the local orders used by the coordination tests below, with
        # less than 20 turns of upkeep in the faction's warehouses overall.
        state = game.state
        with grain_units.using(state):
            absent = city_economy.absent_troops(game, state)
            for city in state.cities.values():
                if city.owner == 'wei':
                    active = military_budget.active_garrison(state, city, absent)
                    bill = military_budget.fixed_expenses(game, state, city, active)
                    monthly = bill['residents'] + bill['garrison'] + bill['wage_grain']
                    city.grain = min(city.grain, 6 * monthly)

    def test_coalition_warning_thresholds_new_targets_and_active_invasion(self):
        for difficulty, start in [('hard', 80), ('normal', 90), ('easy', 100)]:
            with self.subTest(difficulty=difficulty):
                game = self.new(flank=True)
                state = game.state
                state.extension['difficulty'] = difficulty
                targets = ('shu', 'wu')
                state.turn = start - 4
                defensive_coalitions.open_turn(game, state)
                self.assertFalse(defensive_coalitions.campaigns(state))
                state.turn += 1
                defensive_coalitions.open_turn(game, state)
                self.assertEqual(defensive_coalitions.campaigns(state)['wei']['targets'], dict.fromkeys(targets, start))
                self.assertEqual(diplomacy.relation(state, *targets), 100)
                self.assertTrue(historical_campaigns.allied(state, *targets))
                self.assertFalse(historical_campaigns.allied(state, 'wei', 'shu'))
                for state.turn in range(start-3, start+1):
                    self.assertEqual(defensive_coalitions.waiting(state, 'wei', 'wu'), state.turn < start)
                # Losing eligibility ends the alert; a later qualification needs its own notice.
                grain = {c.id: c.grain for c in state.cities.values() if c.owner == 'wei'}
                for key in grain:
                    state.cities[key].grain = 0
                defensive_coalitions.open_turn(game, state)
                self.assertFalse(diplomacy.allied(state, *targets))
                for key, amount in grain.items():
                    state.cities[key].grain = amount
                state.turn += 1
                defensive_coalitions.open_turn(game, state)
                self.assertEqual(defensive_coalitions.campaigns(state)['wei']['targets']['wu'], state.turn+3)
                state.turn += 3
                command_books.initialize(game, state)
                state.phase = 'ai'
                front = state.cities['nanyang']
                game._queue_march(state, front, state.cities['jiangxia'], front.roster.officer_ids[:1], 'attack')
                diplomacy.reconcile_treaty(state, *targets, duration=1)
                # A separate treaty with Shu cannot dissolve Shu's protection
                # of Wu while Wei's real column is still marching on Jiangxia.
                diplomacy.reconcile_treaty(state, 'wei', 'shu', duration=3)
                for key in grain:
                    state.cities[key].grain = 0
                state.turn += 1
                defensive_coalitions.open_turn(game, state)
                diplomacy.synchronize(game, state)
                self.assertIsNone(diplomacy.expiry(state, *targets))
                self.assertTrue(diplomacy.allied(state, *targets))
                self.assertIn(list(targets), diplomacy.alliances(state))
                self.assertEqual(diplomacy._options(game, state, 'shu', 'wu', [state.cities['xiangyang']],
                    [state.cities['jiangxia']])['alliance']['defensive'], True)
                state.extension['travel']['marches'][0]['supply']['retreat_requested'] = True
                defensive_coalitions.open_turn(game, state)
                self.assertFalse(diplomacy.allied(state, *targets))

    def test_defensive_fronts_use_paid_reinforcements_cargo_and_weak_counter_target(self):
        from remake import domestic
        data = deepcopy(strategic_catalog(troops=1400, second=700, budget=3).data)
        escort = data['initial_officers'][6]
        escort['city'] = 'runan'
        data['appearance_locations'][escort['person_id']] = 'runan'
        data['initial_city_resources']['runan'].update(reserves=1000, gold=300, grain=50000)
        data['initial_city_resources']['nanyang']['grain'] = 73
        game = PreLogisticsCampaign(catalog_from_data(data))
        game.command('new', dict(faction='shu', seed=2026), 0)
        game.command('end_turn', {}, game.revision)
        state = game.state
        domestic.prepare_ai(game, state, 'wei')
        fronts = defensive_coalitions.defend(StrategicAI(game, state), 'wei', {'shu': 4})
        self.assertIn('nanyang', fronts)
        convoy, = state.extension['logistics']['convoys']
        self.assertEqual((convoy['source'], convoy['target']), ('runan', 'nanyang'))
        self.assertGreater(convoy['cargo']['grain'], 0)
        self.assertIn('dispatch_transport', [r['kind'] for r in state.extension['command_books']['factions']['wei']['orders']])
        self.assertFalse(any(r['kind'] == 'attack' for r in state.extension['travel']['marches']))

        data = deepcopy(strategic_catalog(troops=1400, second=700, budget=3).data)
        strategy_routes(data, [('nanyang','xiangyang',3), ('yingchuan','nanjun',3), ('runan','nanyang',1)])
        game = PreLogisticsCampaign(catalog_from_data(data))
        game.command('new', dict(faction='shu', seed=2026), 0)
        game.command('end_turn', {}, game.revision)
        state = game.state
        defensive_coalitions.defend(StrategicAI(game, state), 'wei', {'shu': 1})
        self.assertCountEqual([(r['kind'], r['source'], r['target']) for r in state.extension['travel']['marches']],
                              [('attack','yingchuan','nanjun'), ('transfer','runan','nanyang')])
        self.assertCountEqual([r['kind'] for r in state.extension['command_books']['factions']['wei']['orders']],
                              ['depart', 'transfer'])

    def test_newly_exposed_rival_gets_three_turns_and_existing_warning_survives_load(self):
        game = self.new(flank=True, troops=875, second=100)
        # Move the timetable forward for a short real-command replay. The
        # three production difficulty thresholds are exercised separately.
        with patch.dict(defensive_coalitions.START_TURN, normal=5):
            diplomacy._pool(game.state)['relations']['wei|wu'] = 100
            self.ai_turn(game)
            targets = defensive_coalitions.campaigns(game.state)['wei']['targets']
            self.assertEqual(targets, {'shu': 5})
            game = self.resume(game)
            if game.state.phase == 'arrivals':
                game.command('arrivals', {}, game.revision)
            diplomacy._pool(game.state)['relations']['wei|wu'] = diplomacy.NORMAL
            self.ai_turn(game)
            targets = defensive_coalitions.campaigns(game.state)['wei']['targets']
            self.assertEqual(targets, {'shu': 5, 'wu': 6})
            self.assertTrue(diplomacy.allied(game.state, 'shu', 'wu'))
            self.assertEqual(diplomacy.relation(game.state, 'shu', 'wu'), 100)
            self.assertFalse(any(row['kind'] == 'attack' and row['owner'] == 'wei'
                                 and row['departure_turn'] == 2 and row['target'] == 'xiangyang'
                                 for row in game.state.extension['travel']['marches']))
            saved = game.export_save(compact=True)
            restored = PreLogisticsCampaign(game.catalog)
            restored.load_save(saved, 0)
            self.assertEqual(restored.export_save(), game.export_save())

    def test_leading_faction_attacks_at_twenty_turns_and_respects_allies(self):
        for variation in ('exact', 'one_grain_short', 'one_soldier_short', 'allied'):
            with self.subTest(variation=variation):
                game = self.new(troops=875, second=100, budget=1)
                self.after_warning(game)
                state = game.state
                if variation == 'one_soldier_short':
                    city = state.cities['nanyang']
                    state.officers[city.roster.officer_ids[0]].troops -= 1
                    city.reserves += 1
                holdings = leading_faction_cities(state)['wei']
                self.assertEqual(StrategicAI(game, state).objective('wei')[1], [])
                with grain_units.using(state):
                    absentee = city_economy.absent_troops(game, state)
                    for city in holdings:
                        active = military_budget.active_garrison(state, city, absentee)
                        bill = military_budget.fixed_expenses(game, state, city, active)
                        meals = bill['residents'] + bill['garrison']
                        city.grain = sum(city_economy.turn_rations(meals, day % 3 + 1)
                                         + (bill['wage_grain'] if day % 3 == 2 else 0)
                                         for day in range(20))
                if variation == 'one_grain_short':
                    state.cities['nanyang'].grain -= 1
                if variation == 'allied':
                    diplomacy._pool(state)['version'] = diplomacy.CURRENT
                    diplomacy.reconcile_treaty(state, 'wei', 'shu', duration=5)
                    self.assertEqual(diplomacy.relation(state, 'wei', 'shu'), diplomacy.NORMAL)
                game = self.resume(game)
                with patch.object(military_budget, 'stocked_for_turns', wraps=military_budget.stocked_for_turns) as stock:
                    self.ai_turn(game)
                self.assertEqual(stock.call_count, 2)  # actual launch plus the following turn’s warnings
                attacks = [row for row in game.state.extension['travel']['marches'] if row['kind'] == 'attack']
                if variation == 'exact':
                    attack, = attacks
                    self.assertEqual((attack['owner'], attack['source'], attack['target'], attack['departure_turn']),
                                     ('wei', 'nanyang', 'xiangyang', 1))
                    self.assertEqual(sum(attack['departure_troops'].values()), 700)
                    self.assertEqual(sum(row['action'] == 'attack' for row in game.state.extension['ai_reports']), 1)
                else:
                    self.assertEqual(attacks, [])

    def test_leading_faction_reassesses_after_real_troop_transfer_and_save(self):
        game = self.new(troops=1400, second=100, budget=1)
        self.after_warning(game)
        state = game.state
        front = state.cities['nanyang']
        donor = state.cities['runan']
        reinforcements = max(donor.roster.officer_ids, key=lambda ident: state.officers[ident].troops)
        self.assertEqual(sum(state.officers[i].troops for i in front.roster.officer_ids), 700)
        self.ai_turn(game)
        march, = [row for row in game.state.extension['travel']['marches'] if row['owner'] == 'wei']
        self.assertEqual((march['kind'], march['source'], march['target'], march['officers']),
                         ('transfer', 'runan', 'nanyang', [reinforcements]))

        game = self.resume(game)
        game.command('arrivals', {}, game.revision)
        roster = game.state.cities['nanyang'].roster.officer_ids
        self.assertIn(reinforcements, roster)
        self.assertEqual(sum(game.state.officers[i].troops for i in roster), 1300)
        self.ai_turn(game)
        attack, = [row for row in game.state.extension['travel']['marches'] if row['owner'] == 'wei']
        self.assertEqual((attack['kind'], attack['target'], attack['departure_turn']), ('attack', 'xiangyang', 2))
        self.assertEqual(sum(attack['departure_troops'].values()), 1300)

    def test_leading_faction_waits_for_paid_grain_and_accounts_for_meals_in_transit(self):
        data = deepcopy(strategic_catalog(troops=875, second=100, budget=1).data)
        data['initial_owners']['nanjun'] = 'wei'
        escort = data['initial_officers'][6]
        escort['city'] = 'runan'
        data['appearance_locations'][escort['person_id']] = 'runan'
        data['initial_city_resources']['runan'].update(reserves=1000, gold=300)
        data['initial_city_resources']['nanyang']['grain'] = 73
        strategy_routes(data, [('nanyang', 'xiangyang', 20), ('runan', 'nanyang', 11),
                               ('nanyang', 'yingchuan', 1), ('runan', 'nanjun', 1)])
        for campaign in (Campaign, PreLogisticsCampaign):
            with self.subTest(campaign=campaign.__name__):
                game = campaign(catalog_from_data(data))
                game.command('new', dict(faction='shu', seed=2026, difficulty='normal'), 0)
                self.after_warning(game)
                self.ai_turn(game)
                journey, = logistics._pool(game.state)['convoys']
                self.assertEqual((journey['source'], journey['target'], journey['status']),
                                 ('runan', 'nanyang', 'outbound'))
                self.assertGreater(journey['cargo']['grain'], 700)
                self.assertFalse(any(row['kind'] == 'attack' for row in game.state.extension['travel']['marches']))

                self.ai_turn(game)
                self.assertEqual(game.state.phase, 'arrivals')
                self.assertFalse(any(row['kind'] == 'attack' for row in game.state.extension['travel']['marches']))
                before = game.state.cities['nanyang'].grain
                game.command('arrivals', {}, game.revision)
                self.assertGreater(game.state.cities['nanyang'].grain - before, 700)
                self.ai_turn(game)
                attack, = [row for row in game.state.extension['travel']['marches'] if row['owner'] == 'wei']
                self.assertEqual((attack['kind'], attack['source'], attack['target'], attack['departure_turn']),
                                 ('attack', 'nanyang', 'xiangyang', 3))

    def test_leading_faction_rechecks_defenders_after_paid_persuasion(self):
        data = deepcopy(strategic_catalog(troops=300, second=100, budget=1).data)
        rows = data['initial_officers']
        rows[3]['troops'] = rows[4]['troops'] = 0
        rows[6].update(city='xiangyang', troops=1000)
        data['appearance_locations'][rows[6]['person_id']] = 'xiangyang'
        data['initial_city_resources']['nanyang']['gold'] = 200
        game = PreLogisticsCampaign(catalog_from_data(data))
        game.command('new', dict(faction='shu', seed=2026, difficulty='normal'), 0)
        self.after_warning(game)
        state = game.state
        officer = next(state.officers[i] for i in state.cities['xiangyang'].roster.officer_ids
                       if state.officers[i].troops == 1000)
        officer.loyalty = 15
        self.assertEqual(StrategicAI(game, state).strength(state.cities['xiangyang']), 1300)
        receipts = []
        original = game._complete_turn

        def settle(state):
            receipts.extend(state.extension['command_books']['factions']['wei']['orders'])
            original(state)

        with patch.object(game, '_complete_turn', side_effect=settle):
            self.ai_turn(game)
        self.assertEqual(game.state.officers[officer.runtime_id].faction_id, 'wei')
        self.assertEqual([row['kind'] for row in receipts[:2]], ['persuade_officer', 'depart'])
        attack, = [row for row in game.state.extension['travel']['marches'] if row['owner'] == 'wei']
        self.assertEqual((attack['kind'], attack['target'], attack['departure_turn']), ('attack', 'xiangyang', 1))
        self.assertIn(officer.runtime_id, attack['officers'])
        alert, = [row for row in game.state.extension['events']['items'] if row['kind'] == 'ai_campaign']
        self.assertEqual(alert['details']['arrival_turn'], attack['arrival_turn'])

    def test_leading_faction_uses_the_ten_defenders_who_can_fight(self):
        game = self.new(defenders=12, troops=80, second=100, budget=1)
        self.after_warning(game)
        state = game.state
        defenders = [state.officers[i].troops for i in state.cities['xiangyang'].roster.officer_ids]
        self.assertGreater(sum(defenders) * 4, 700 * 5)
        self.assertLessEqual(sum(sorted(defenders, reverse=True)[:10]) * 4, 700 * 5)
        self.ai_turn(game)
        attack, = [row for row in game.state.extension['travel']['marches'] if row['owner'] == 'wei']
        self.assertEqual((attack['kind'], attack['source'], attack['target']), ('attack', 'nanyang', 'xiangyang'))
        self.assertEqual(sum(attack['departure_troops'].values()), 700)

    def test_leading_faction_targets_normal_or_worse_relations(self):
        for modern, friendly in ((False, 65), (True, 70)):
            for score in (0, friendly - 1, friendly, 100):
                with self.subTest(modern=modern, score=score):
                    game = self.new(troops=875, second=100, budget=1)
                    self.after_warning(game)
                    pool = diplomacy._pool(game.state)
                    if modern:
                        pool['version'] = diplomacy.CURRENT
                    pool['relations']['shu|wei'] = score
                    self.assertEqual(StrategicAI(game, game.state).objective('wei')[1], [])
                    game = self.resume(game)
                    self.ai_turn(game)
                    attacks = [row['target'] for row in game.state.extension['travel']['marches']
                               if row['kind'] == 'attack']
                    self.assertEqual(attacks, ['xiangyang'] if score < friendly else [])

    def test_coverage_uses_independent_origins_and_can_send_more_than_one_column_from_a_city(self):
        for single_origin in (False, True):
            with self.subTest(single_origin=single_origin):
                data = deepcopy(strategic_catalog(troops=1000, second=800, budget=1, flank=True).data)
                data['initial_owners']['nanjun'] = 'third'
                data['factions'].append(dict(id='third', name='第三勢力', captain='阿會喃',
                                             city='nanjun', color='#008000'))
                rows = data['initial_officers']
                rows[0]['troops'] = rows[4]['troops'] = 800
                rows[3]['troops'] = 800
                rows[5]['troops'] = 1000
                rows[6].update(troops=1000, ruler=True)
                person = next(p for p in data['people'] if p['person_id'] == rows[6]['person_id'])
                data['faction_rulers']['third'] = person['runtime_id']
                if single_origin:
                    for index in (2, 3):
                        rows[index]['city'] = 'nanyang'
                    pairs = [('nanyang', key, 20) for key in ('xiangyang', 'nanjun', 'jiangxia')]
                else:
                    pairs = [('nanyang', 'xiangyang',20),('yingchuan','xiangyang',20),
                             ('nanyang','nanjun',20),('runan','jiangxia',20)]
                strategy_routes(data, pairs)
                data['appearance_locations'].update({row['person_id']:row['city'] for row in rows})
                game = PreLogisticsCampaign(catalog_from_data(data))
                game.command('new', dict(faction='observer', seed=2026), 0)
                self.after_warning(game)
                self.assertEqual(StrategicAI(game, game.state).attack_slots('wei'), 1)
                receipts = []
                original = game._complete_turn

                def settle(state):
                    receipts.extend(order for order in state.extension['command_books']['factions']['wei']['orders']
                                    if order['kind'] == 'depart')
                    original(state)

                with patch.object(game, '_complete_turn', side_effect=settle):
                    game.command('observe_turn', {}, game.revision)
                attacks = [row for row in game.state.extension['travel']['marches']
                           if row['kind'] == 'attack' and row['owner'] == 'wei']
                self.assertCountEqual([row['target'] for row in attacks], ['xiangyang', 'nanjun', 'jiangxia'])
                if single_origin:
                    self.assertEqual({row['source'] for row in attacks}, {'nanyang'})
                else:
                    self.assertEqual({row['target']:row['source'] for row in attacks},
                                     {'xiangyang':'yingchuan', 'nanjun':'nanyang', 'jiangxia':'runan'})
                self.assertEqual(len({ident for row in attacks for ident in row['officers']}), 3)
                self.assertEqual(len(receipts), 3)
                self.resume(game)

    def test_city_and_soldier_leaders_each_launch_in_the_same_observer_turn(self):
        data = deepcopy(strategic_catalog(troops=2800, second=100, budget=1, flank=True).data)
        data['initial_alliances'] = [dict(factions=['wei', 'shu'], duration=12)]
        data['links'].append(['nanjun', 'jiangxia'])
        data['travel_routes'].append(dict(id='strategy:nanjun:jiangxia', **{'from':'nanjun', 'to':'jiangxia'},
            mode='land', terrain='plain', days=20, distance_km=600, land_km=600, sea_km=0))
        for route in data['travel_routes']:
            if route['to'] == 'jiangxia':
                route.update(days=20, distance_km=600, land_km=600)
        for officer in data['initial_officers']:
            if officer['city'] == 'nanjun':
                officer['troops'] = max(officer['troops'], 800)
        game = PreLogisticsCampaign(catalog_from_data(data))
        game.command('new', dict(faction='observer', seed=2026), 0)
        self.after_warning(game)
        totals = faction_resources(game.catalog, game.state)
        self.assertEqual(max(totals, key=lambda key: totals[key]['cities']), 'wei')
        self.assertEqual(max(totals, key=lambda key: totals[key]['troops']), 'shu')
        self.assertEqual(set(leading_faction_cities(game.state)), {'wei', 'shu'})
        with patch.object(military_budget, 'stocked_for_turns', wraps=military_budget.stocked_for_turns) as stock:
            game.command('observe_turn', {}, game.revision)
        attacks = [row for row in game.state.extension['travel']['marches'] if row['kind'] == 'attack']
        self.assertCountEqual([(r['owner'], r['target'], r['departure_turn']) for r in attacks],
                              [('wei', 'jiangxia', 1), ('shu', 'jiangxia', 1)])
        self.assertEqual(stock.call_count, 4)
        self.assertEqual(self.resume(game).state.completed_ai_turns, [1])

    def test_neighbor_rally_turns_an_understrength_front_into_a_legal_attack(self):
        game = self.new(troops=1000, second=100)
        self.give_ordinary_campaign_stock(game)
        state = game.state
        ai = StrategicAI(game, state)
        donor, front, enemy = (state.cities[key] for key in ('runan', 'nanyang', 'xiangyang'))
        grain_before = donor.grain
        self.assertEqual(ai.objective('wei'), (enemy.id, []))

        self.assertTrue(reinforce_attack_front(ai, donor, enemy))
        march, = state.extension['travel']['marches']
        self.assertEqual((march['source'], march['target'], march['kind']), (donor.id, front.id, 'transfer'))
        self.assertEqual(sum(state.officers[ident].troops for ident in march['officers']), 600)
        self.assertEqual(donor.grain, grain_before - march_grain(state, march['officers'], march['quote']))
        self.assertEqual(len(ai.available(donor)), 1)
        self.assertFalse(reinforce_attack_front(ai, donor, enemy))
        game.validate(state)

        self.ai_turn(game)
        game.command('arrivals', {}, game.revision)
        self.assertTrue(set(march['officers']).issubset(game.state.cities[front.id].roster.officer_ids))
        target, orders = StrategicAI(game, game.state).objective('wei')
        self.assertEqual(target, enemy.id)
        self.assertTrue(any(order['source'] == front.id for order in orders))

    def test_planning_is_read_only_and_uses_actual_top_ten_defenders(self):
        game=self.new(defenders=13,troops=100)
        before=game.export_save();ai=StrategicAI(game,game.state)
        target=game.state.cities['xiangyang']
        self.assertEqual(len(target.roster.officer_ids),13)
        self.assertEqual(len(ai.defenders(target)),10)
        self.assertEqual(ai.strength(target),1000)
        objective,orders=ai.objective('wei')
        self.assertEqual(objective,'xiangyang')
        self.assertEqual(len(orders),2,'1400 can overcome the actual1000 defenders, even though the full roster totals1300')
        self.assertEqual(game.export_save(),before)
        self.assertEqual(game.state.rng.draws,0)

    def test_preparation_does_not_charge_or_preempt_shared_domestic_allocation(self):
        game=self.new(flank=True)
        city=game.state.cities['nanyang']
        self.assertGreater(city.reserves,0)
        # The old AI-only branch could spend money/grain and give troops to a
        # weaker general before the military official's shared turn-end work.
        for military in (None, city.roster.officer_ids[0]):
            game.state.extension['domestic']['factions']['wei']['military']=military
            before=game.export_save()
            StrategicAI(game,game.state).prepare(city)
            self.assertEqual(game.export_save(),before)

    def test_two_cities_depart_on_different_turns_for_one_real_arrival_and_resume_battle(self):
        game=self.new()
        self.give_ordinary_campaign_stock(game)
        original=deepcopy(game.state.soldiers)
        self.ai_turn(game)
        plan=game.state.extension['ai_strategy']['wei']
        self.assertEqual((plan['target'],plan['created_turn'],plan['arrival_turn']),('xiangyang',1,3))
        orders={o['source']:o for o in plan['orders']}
        self.assertEqual(orders['nanyang']['departure_turn'],1)
        self.assertIsNotNone(orders['nanyang']['march_id'])
        self.assertEqual(orders['yingchuan']['departure_turn'],2)
        self.assertIsNone(orders['yingchuan']['march_id'])
        self.assertEqual(game.state.rng.draws,0)
        game=self.resume(game)
        if game.state.phase=='arrivals':game.command('arrivals',{},game.revision)
        self.ai_turn(game)
        plan=game.state.extension['ai_strategy']['wei']
        self.assertEqual(plan['created_turn'],1)
        columns=[m for m in game.state.extension['travel']['marches'] if m['kind']=='attack' and m['owner']=='wei']
        self.assertEqual(len(columns),2)
        self.assertEqual({m['arrival_turn'] for m in columns},{3})
        self.assertEqual({m['departure_turn'] for m in columns},{1,2})
        self.assertTrue(all(len(m['officers'])<=10 for m in columns))
        self.assertEqual(game.state.soldiers,original)
        game.command('arrivals',{},game.revision)
        self.assertEqual(game.state.phase,'battle')
        game=self.resume(game)
        confirm_default_placement(game)
        battle=game.state.battle['id']
        game.command('retreat',dict(battle_id=battle),game.revision)
        game.command('settle',dict(battle_id=battle),game.revision)
        game.command('arrivals',{},game.revision)
        self.assertEqual(game.state.phase,'city')
        self.assertEqual(game.state.cities['xiangyang'].owner,'wei')
        self.assertFalse(game.state.extension['travel']['marches'])
        self.assertEqual(game.state.turn,3,'Defending, save/resume and processing the second column do not tick the calendar')
        game.validate(game.state)

    def test_long_term_objective_survives_preparation_and_a_new_weaker_target(self):
        game=self.new(second=100,troops=999)
        self.give_ordinary_campaign_stock(game)
        self.ai_turn(game)
        plan=deepcopy(game.state.extension['ai_strategy']['wei'])
        self.assertEqual(plan['target'],'xiangyang');self.assertFalse(plan['orders'])
        # A newly adjacent neutral city is tempting, but the stored objective
        # persists until its review date while rear reinforcements gather.
        game.catalog.data['travel_routes'].append(dict(id='new-opportunity',**{'from':'nanyang','to':'nanjun'},
            mode='land',terrain='plain',days=1,distance_km=30,land_km=30,sea_km=0))
        # Use the explicit Python reference for this controlled mutable graph.
        with using_backend('python'):
            if game.state.phase=='arrivals':game.command('arrivals',{},game.revision)
            self.ai_turn(game)
        current=game.state.extension['ai_strategy']['wei']
        self.assertEqual(current['target'],'xiangyang')
        self.assertEqual(current['created_turn'],plan['created_turn'])
        self.assertEqual(current['review_turn'],plan['review_turn'])

    def test_rear_reinforcement_loads_normal_queue_rations_and_keeps_a_home_officer(self):
        # Faction appointees present at this source stay home; spare real
        # officers may reinforce under the ordinary guard and ration rules.
        data=deepcopy(strategic_catalog(second=100,troops=999).data)
        used={r['person_id'] for r in data['initial_officers']}
        actual=json.loads((ROOT/'game/data/campaigns/217-07.json').read_text())
        extra=next(r for r in actual['initial_officers'] if r['person_id'] not in used)
        data['initial_officers'].append(dict(extra,city='runan',troops=600,ruler=False))
        game=PreLogisticsCampaign(catalog_from_data(data))
        game.command('new',dict(faction='shu',seed=2026,difficulty='normal'),0)
        source=game.state.cities['runan'];ids=set(source.roster.officer_ids);grain=source.grain
        before=deepcopy(game.state.soldiers)
        with record_garrison_charges() as dues:
            self.ai_turn(game)
        moving=[m for m in game.state.extension['travel']['marches'] if m['source']=='runan']
        self.assertEqual(len(moving),1)
        self.assertEqual(moving[0]['kind'],'transfer')
        self.assertGreaterEqual(len(moving[0]['officers']),1)
        self.assertLess(len(moving[0]['officers']),len(ids))
        self.assertTrue(ids-set(moving[0]['officers']))
        posts=game.state.extension['domestic']['factions']['wei']
        self.assertTrue({posts['civil'],posts['military']}.isdisjoint(moving[0]['officers']))
        self.assertEqual(source.grain,grain,'The command commits a copy; the old source object is untouched')
        live=game.state.cities['runan']
        loaded = march_grain(game.state, moving[0]['officers'], moving[0]['quote'])
        self.assertEqual(live.grain,grain-loaded-dues[source.id])
        self.assertEqual(moving[0]['supply']['loaded'], loaded)
        self.assertEqual(moving[0]['supply']['consumed'], loaded,
            'This one-day transfer has completed its actual route day at the next strategic phase')
        self.assertEqual(game.state.soldiers,before)
        game.validate(game.state)

    def test_attack_budget_uses_troops_officers_and_actual_route_days(self):
        for days, required in ((1, 16), (20, 320), (100, 1600)):
            data=deepcopy(strategic_catalog(troops=100).data)
            route=next(r for r in data['travel_routes'] if r['from']=='nanyang' and r['to']=='xiangyang')
            route.update(days=days,distance_km=days*30,land_km=days*30)
            for backend in ('python','rust'):
                with self.subTest(days=days,backend=backend), using_backend(backend):
                    game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
                    source,target=(game.state.cities[k] for k in ('nanyang','xiangyang'))
                    source.grain=required
                    before=game.export_save()
                    option=StrategicAI(game,game.state).attack_option(source,target)
                    self.assertIsNotNone(option,'Exactly enough daily rations permits the route')
                    self.assertEqual(option['quote']['days'],days)
                    self.assertEqual(march_grain(game.state,option['officers'],option['quote']),required)
                    self.assertEqual(game.export_save(),before,'Planning never loads or consumes grain')
                    source.grain=required-1
                    self.assertIsNone(StrategicAI(game,game.state).attack_option(source,target))

    def test_coordinated_departure_budget_rechecks_future_month_route_days(self):
        data=deepcopy(strategic_catalog(troops=100).data)
        data['start_month']=6
        data['travel_hazards']['ziwu'].update(**{'from':'nanyang','to':'xiangyang'},
            dry_loss_percent=0,rain_loss_percent=0)
        route=data['travel_routes'][0]
        route.update(days=10,distance_km=300,land_km=300,special='ziwu')
        second=data['travel_routes'][1]
        second.update(days=40,distance_km=1200,land_km=1200)
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
                game._complete_turn(game.state);game._complete_turn(game.state)
                self.assertEqual((game.state.month,game.state.day),(6,21))
                source,target=(game.state.cities[k] for k in ('nanyang','xiangyang'))
                source.grain=320
                ai=StrategicAI(game,game.state)
                members=[ai.attack_option(game.state.cities[key],target) for key in ('nanyang','yingchuan')]
                self.assertTrue(all(members))
                self.assertEqual(members[0]['quote']['days'],20)
                self.assertEqual(ai.schedule(members),[],
                    'Holding the June column into July needs 40 days of grain, not its old 20-day loading budget')
                source.grain=640
                before=game.export_save()
                orders=ai.schedule(members)
                self.assertEqual(len(orders),2)
                order=next(o for o in orders if o['source']=='nanyang')
                quote=ai.quote(source,target,order['mode'],adjacent=True,departure=order['departure_turn'])
                self.assertEqual((ai.month_at(order['departure_turn']),quote['days']),(7,40))
                self.assertEqual(march_grain(game.state,order['officers'],quote),640)
                self.assertEqual(game.export_save(),before)
                source.grain=100_000
                while game.state.turn < order['departure_turn']:
                    game._complete_turn(game.state)
                self.assertEqual((game.state.month,game.state.day),(7,1))
                source.grain=620
                declined=dict(orders=[deepcopy(order)])
                before=game.export_save()
                self.assertFalse(ai.depart(source,declined),
                    'Departure rechecks the actual rainy-month loading budget after earlier city spending')
                self.assertFalse(declined['orders'])
                self.assertEqual(game.export_save(),before)
                source.grain=640
                self.assertTrue(ai.depart(source,dict(orders=[deepcopy(order)])))
                march=game.state.extension['travel']['marches'][0]
                self.assertEqual((march['departure_month'],march['quote']['days']),(7,40))
                self.assertEqual(march['supply']['loaded'],640)
                self.assertEqual(march['supply']['consumed'],0)
                self.assertEqual(source.grain,0)
                # This fixture calls the shared departure service directly,
                # outside command()'s governor synchronization boundary.
                treasures.synchronize(game,game.state)
                game.validate(game.state)

    def test_due_column_with_insufficient_current_grain_is_cancelled_without_side_effects(self):
        game=self.new(troops=100)
        source,target=(game.state.cities[k] for k in ('nanyang','xiangyang'))
        ai=StrategicAI(game,game.state)
        option=ai.attack_option(source,target)
        order=dict(source=source.id,target=target.id,mode=option['mode'],officers=option['officers'],
            departure_turn=game.state.turn,arrival_turn=game.state.turn+option['quote']['turns'],march_id=None)
        source.grain=150
        plan=dict(orders=[order])
        before=game.export_save()
        self.assertFalse(ai.depart(source,plan))
        self.assertFalse(plan['orders'])
        self.assertEqual(game.export_save(),before)

    def test_reinforcement_checks_each_selected_officers_actual_troops(self):
        data=deepcopy(strategic_catalog(second=100,troops=999).data)
        used={r['person_id'] for r in data['initial_officers']}
        actual=json.loads((ROOT/'game/data/campaigns/217-07.json').read_text())
        extra=next(r for r in actual['initial_officers'] if r['person_id'] not in used)
        data['initial_officers'].append(dict(extra,city='runan',troops=600,ruler=False))
        # Twenty days for each rear approach: the remaining 600-troop general
        # needs 280 grain at the current daily rate.
        for route in data['travel_routes'][2:4]:
            route.update(days=20,distance_km=600,land_km=600)
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
                source=game.state.cities['runan'];source.grain=260
                before=game.export_save()
                self.assertFalse(StrategicAI(game,game.state).reinforce(source,dict(target=None)))
                self.assertEqual(game.export_save(),before)
                source.grain=280
                ai=StrategicAI(game,game.state)
                self.assertTrue(ai.reinforce(source,dict(target=None)))
                march=game.state.extension['travel']['marches'][0]
                self.assertEqual(len(march['officers']),1)
                self.assertEqual(game.state.officers[march['officers'][0]].troops,600)
                self.assertEqual(march['quote']['days'],20)
                self.assertEqual(march['supply']['loaded'],280)
                self.assertEqual(march['supply']['consumed'],0)
                self.assertEqual(source.grain,0)
                self.assertEqual(game.state.rng.draws,0)
                game.validate(game.state)

    def test_segment_rations_forecast_friendly_stops_neutral_transit_and_rounding_credit(self):
        for backend in ('python','rust'):
            for neutral in (False,True):
                with self.subTest(backend=backend,neutral=neutral), using_backend(backend):
                    data=deepcopy(strategic_catalog().data)
                    pairs=[('runan','nanyang',20),('nanyang','yingchuan',20),('yingchuan','xiangyang',10)]
                    data['links']=[[a,b] for a,b,_ in pairs]
                    data['travel_routes']=[dict(id=f'segments:{a}:{b}',**{'from':a,'to':b},mode='land',
                        terrain='plain',days=days,distance_km=days*30,land_km=days*30,sea_km=0) for a,b,days in pairs]
                    if neutral:
                        data['initial_owners']['nanyang']='neutral'
                        for row in data['initial_officers']:
                            if row['city']=='nanyang':row['city']='runan'
                        next(f for f in data['factions'] if f['id']=='wei')['city']='runan'
                    game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
                    source,middle,target=(game.state.cities[k] for k in ('runan','nanyang','yingchuan'))
                    ident=next(i for i in source.roster.officer_ids if game.state.officers[i].troops==600)
                    quote=game._travel_path(game.state,source.id,target.id,'wei','land')
                    self.assertEqual(quote['path'],['runan','nanyang','yingchuan'])
                    source.grain=280;middle.grain=0
                    ai=StrategicAI(game,game.state)
                    self.assertEqual(march_grain(game.state,[ident],quote),560 if neutral else 280)
                    self.assertFalse(ai.provisioned(source,[ident],quote))
                    if neutral:
                        source.grain=560
                        self.assertTrue(ai.provisioned(source,[ident],quote),'Neutral transit cannot refill but fully carried grain can pass')
                    else:
                        middle.grain=260
                        self.assertFalse(ai.provisioned(source,[ident],quote),'A known shortage at the next friendly stop prevents an intentional AI starvation march')
                        middle.grain=280
                        before=game.export_save()
                        self.assertTrue(ai.provisioned(source,[ident],quote))
                        self.assertEqual(game.export_save(),before,'Route budgeting never reserves supplies or changes RNG during planning')
            # A 300-soldier officer uses 400 ration units per day. One grain
            # loaded for the first one-day leg also covers the next one-day
            # leg, so the intermediate city can legitimately have no grain.
            with self.subTest(backend=backend,rounding=True), using_backend(backend), legacy_grain_campaign():
                data=deepcopy(strategic_catalog().data)
                pairs=[('runan','nanyang',1),('nanyang','yingchuan',1)]
                data['links']=[[a,b] for a,b,_ in pairs]
                data['travel_routes']=[dict(id=f'credit:{a}:{b}',**{'from':a,'to':b},mode='land',terrain='plain',
                    days=days,distance_km=30,land_km=30,sea_km=0) for a,b,days in pairs]
                game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
                source=game.state.cities['runan'];source.grain=1;game.state.cities['nanyang'].grain=0
                ident=next(i for i in source.roster.officer_ids if game.state.officers[i].troops==300)
                quote=game._travel_path(game.state,'runan','yingchuan','wei','land')
                self.assertEqual(march_grain(game.state,[ident],quote),1)
                self.assertTrue(StrategicAI(game,game.state).provisioned(source,[ident],quote))

    def test_real_ai_reinforcement_waits_for_segment_food_then_refills_without_starvation(self):
        # The only withdrawals in this exact-depot fixture are march refills.
        self.enterContext(patch.object(city_economy, 'settle_turn_grain'))
        data=deepcopy(strategic_catalog(second=100,troops=999).data)
        used={r['person_id'] for r in data['initial_officers']}
        actual=json.loads((ROOT/'game/data/campaigns/217-07.json').read_text())
        extra=next(r for r in actual['initial_officers'] if r['person_id'] not in used)
        data['initial_officers'].append(dict(extra,city='runan',troops=600,ruler=False))
        pairs=[('runan','nanyang',20),('nanyang','yingchuan',20),('yingchuan','xiangyang',10)]
        data['links']=[[a,b] for a,b,_ in pairs]
        data['travel_routes']=[dict(id=f'ai-refill:{a}:{b}',**{'from':a,'to':b},mode='land',terrain='plain',
            days=days,distance_km=days*30,land_km=days*30,sea_km=0) for a,b,days in pairs]
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
                source,middle,target=(game.state.cities[k] for k in ('runan','nanyang','yingchuan'))
                source.grain=280;middle.grain=260
                plan=dict(target='xiangyang')
                self.assertFalse(StrategicAI(game,game.state).reinforce(source,plan))
                self.assertFalse(game.state.extension['travel']['marches'])
                middle.grain=280
                self.assertTrue(StrategicAI(game,game.state).reinforce(source,plan))
                march=game.state.extension['travel']['marches'][0];ident=march['officers'][0]
                self.assertEqual((march['target'],march['quote']['days'],march['supply']['loaded']),('yingchuan',40,280))
                self.assertEqual(source.grain,0);self.assertEqual(middle.grain,280)
                initial=deepcopy(game.state.soldiers)
                for _ in range(4):
                    game._complete_turn(game.state)
                    game.validate(game.state)
                self.assertEqual(march['supply']['route_days'],40)
                self.assertEqual(march['supply']['received'],280)
                self.assertEqual(march['supply']['shortage_days'],0)
                self.assertEqual(march['supply']['lost'],0)
                self.assertEqual(middle.grain,0)
                self.assertEqual(game.state.soldiers,initial)
                self.assertEqual(game.state.rng.draws,0)
                game.command('arrivals',{},game.revision)
                self.assertIn(ident,game.state.cities[target.id].roster.officer_ids)
                self.assertFalse(game.state.extension['travel']['marches'])
                game.validate(game.state)

    def test_dangerous_shortcuts_are_rejected_without_random_weather_rolls(self):
        game=self.new(unsafe=True)
        ai=StrategicAI(game,game.state);before=game.export_save()
        self.assertIsNone(ai.attack_option(game.state.cities['nanyang'],game.state.cities['xiangyang']))
        self.assertEqual(game.export_save(),before)
        self.ai_turn(game)
        self.assertFalse([m for m in game.state.extension['travel']['marches'] if m['kind']=='attack'])
        self.assertEqual(game.state.rng.draws,0)

    def test_safe_longer_land_option_is_queued_instead_of_monsoon_shortcut(self):
        data=deepcopy(strategic_catalog(unsafe=True,troops=100).data)
        # A controlled northeast heading makes the storm-prone sea route
        # faster than the safe road, so choosing land is a real risk decision.
        data['city_coordinates']['nanyang']=[110,30]
        data['city_coordinates']['xiangyang']=[112,32]
        data['travel_routes'].append(dict(id='safe-longer-road',**{'from':'nanyang','to':'xiangyang'},
            mode='land',terrain='plain',days=50,distance_km=1500,land_km=1500,sea_km=0))
        game=PreLogisticsCampaign(catalog_from_data(data));game.command('new',dict(faction='shu',seed=2026),0)
        ai=StrategicAI(game,game.state)
        option=ai.attack_option(game.state.cities['nanyang'],game.state.cities['xiangyang'])
        self.assertEqual(option['mode'],'land')
        self.assertEqual(option['quote']['routes'][0]['id'],'safe-longer-road')
        self.ai_turn(game)
        column=next(m for m in game.state.extension['travel']['marches'] if m['kind']=='attack')
        self.assertEqual(column['quote']['routes'][0]['id'],'safe-longer-road')
        self.assertEqual(column['risks'],[])
        self.assertEqual(game.state.rng.draws,0)

    def test_reinforcement_does_not_overbook_a_99_officer_city(self):
        game=self.new(defenders=99,troops=1)
        origin,target=game.state.cities['xiangyang'],game.state.cities['yingchuan']
        leader=game.state.extension['leaders']['shu']
        for ident in list(origin.roster.officer_ids):
            if ident==leader:
                continue
            origin.roster.officer_ids.remove(ident);target.roster.officer_ids.append(ident)
            game.state.officers[ident].faction_id='wei'
        self.assertEqual(len(target.roster.officer_ids),99)
        game._reconcile_factions(game.state)
        game.validate(game.state)
        self.ai_turn(game)
        self.assertFalse([m for m in game.state.extension['travel']['marches'] if m['kind']=='transfer' and m['target']=='yingchuan'])
        self.assertTrue(all(len(c.roster.officer_ids)<=99 for c in game.state.cities.values()))
        game.validate(game.state)

    def test_an_exposed_flank_retains_real_guards_after_shared_allocation(self):
        game=self.new(flank=True)
        self.ai_turn(game)
        city=game.state.cities['nanyang'];marching=game._march_ids(game.state)
        self.assertGreaterEqual(sum(game.state.officers[i].troops for i in city.roster.officer_ids if i not in marching),200)
        receipts=[r for r in game.state.extension['domestic']['reports']
                  if r['city']==city.id and r['kind']=='allocation']
        self.assertTrue(receipts)
        self.assertEqual(receipts[-1]['details']['soldiers'],250)
        self.assertEqual(city.reserves,0,'The military official puts all leftover reserves into actual local troops')
        game.validate(game.state)

    def test_later_faction_can_depart_after_another_uses_its_last_slot(self):
        for player in ('shu', 'observer'):
            with self.subTest(player=player):
                game = PreLogisticsCampaign(independent_fronts_catalog())
                game.command('new', dict(faction=player, seed=2026), 0)
                if player == 'observer':
                    game.command('observe_turn', {}, game.revision)
                else:
                    self.ai_turn(game)
                launches = [(r['owner'], r['target'], r['departure_turn'])
                            for r in game.state.extension['travel']['marches'] if r['kind']=='attack']
                self.assertEqual(launches, [('wei','xiangyang',1), ('wu','nanjun',1)])
                self.assertEqual(game.state.completed_ai_turns, [1])
                self.assertEqual(game.state.extension['ai_attacks'], 0)

    def test_save_resume_keeps_spent_slots_and_finishes_a_legacy_queue(self):
        game = PreLogisticsCampaign(independent_fronts_catalog())
        game.command('new', dict(faction='shu', seed=2026), 0)
        game.command('end_turn', {}, game.revision)
        state = game.state
        _open_ai_queue(game, state)
        ai = StrategicAI(game, state)
        plan = ai.plan('wei')
        source = state.cities[plan['orders'][0]['source']]
        self.assertTrue(ai.depart(source, plan))
        self.assertEqual(state.extension['ai_attacks'], {'wei':1})
        self.assertEqual((ai.attack_slots('wei'), ai.attack_slots('wu')), (0,1))
        queue = state.extension['ai_queue']
        state.extension['ai_cursor'] = queue.index(source.id) + 1
        treasures.synchronize(game, state)
        game.validate(state)

        for compact in (False, True):
            with self.subTest(compact=compact):
                saved = game.export_save(compact=compact)
                resumed = PreLogisticsCampaign(game.catalog)
                resumed.load_save(saved,0)
                resumed.command('ai', dict(turn=1), resumed.revision)
                launches = [r['owner'] for r in resumed.state.extension['travel']['marches'] if r['kind']=='attack']
                self.assertEqual(launches, ['wei','wu'])
                self.assertEqual(StrategicAI(resumed, resumed.state).attack_slots('wei'),1)

        legacy = game.export_save()
        legacy['state']['extension']['ai_attacks'] = 1
        legacy['checksum'] = digest({key:value for key,value in legacy.items() if key!='checksum'})
        resumed = PreLogisticsCampaign(game.catalog)
        resumed.load_save(legacy,0)
        self.assertEqual(resumed.export_save(),legacy)
        resumed.command('ai', dict(turn=1), resumed.revision)
        launches = [r['owner'] for r in resumed.state.extension['travel']['marches'] if r['kind']=='attack']
        self.assertEqual(launches, ['wei'])
        if resumed.state.phase=='arrivals':
            resumed.command('arrivals',{},resumed.revision)
        self.ai_turn(resumed)
        wu = [r['departure_turn'] for r in resumed.state.extension['travel']['marches']
              if r['owner']=='wu' and r['kind']=='attack']
        self.assertEqual(wu, [2])

    def test_combined_attack_counts_departure_slots_per_turn(self):
        game = self.new(budget=1)
        ai = StrategicAI(game,game.state)
        target, orders = ai.objective('wei')
        self.assertEqual(target, 'xiangyang')
        self.assertEqual({r['departure_turn'] for r in orders}, {1,2})
        self.assertEqual({r['arrival_turn'] for r in orders}, {3})

        data = deepcopy(game.catalog.data)
        route = data['travel_routes'][1]
        route.update(days=20, distance_km=600, land_km=600)
        equal = PreLogisticsCampaign(catalog_from_data(data))
        equal.command('new',dict(faction='shu',seed=2026),0)
        self.assertEqual(StrategicAI(equal,equal.state).objective('wei'), ('xiangyang', []),
                         'Identical routes would use two slots on the same turn')


        data['start_month'] = 9
        data['travel_hazards']['ziwu'].update(**{'from':'nanyang','to':'xiangyang'},
            dry_loss_percent=0, rain_loss_percent=0)
        data['travel_routes'][0].update(days=10, distance_km=300, land_km=300, special='ziwu')
        seasonal = PreLogisticsCampaign(catalog_from_data(data))
        seasonal.command('new',dict(faction='shu',seed=2026),0)
        seasonal._complete_turn(seasonal.state)
        seasonal._complete_turn(seasonal.state)
        ai = StrategicAI(seasonal,seasonal.state)
        target = seasonal.state.cities['xiangyang']
        members = [ai.attack_option(seasonal.state.cities[key],target) for key in ('nanyang','yingchuan')]
        orders = ai.schedule(members)
        self.assertEqual([(o['source'],o['departure_turn'],o['arrival_turn']) for o in orders],
                         [('nanyang',3,7),('yingchuan',5,7)])

    def test_impossible_attacks_and_zero_budget_do_not_create_an_army(self):
        for options in (dict(defenders=13,troops=999),dict(budget=0)):
            with self.subTest(options=options):
                game=self.new(**options)
                self.give_ordinary_campaign_stock(game)
                self.ai_turn(game)
                self.assertFalse([m for m in game.state.extension['travel']['marches'] if m['kind']=='attack'])
                self.assertFalse(game.state.extension['ai_strategy']['wei']['orders'])
                game.validate(game.state)

    def test_supply_and_difficulty_budgets_bound_actual_orders_without_bonus_resources(self):
        for level,expected in (('easy',0),('normal',1),('hard',1)):
            with self.subTest(difficulty=level):
                catalog=strategic_catalog()
                game=PreLogisticsCampaign(catalog);game.command('new',dict(faction='shu',seed=2026,difficulty=level),0)
                self.give_ordinary_campaign_stock(game)
                before=deepcopy(game.state.soldiers)
                self.ai_turn(game)
                attacks=[m for m in game.state.extension['travel']['marches'] if m['kind']=='attack']
                self.assertEqual(len(attacks),expected,'Easy cannot assemble the two columns this defended objective needs')
                self.assertEqual(game.state.soldiers,before)
                # An idle AI may sell actual opening treasure. This is an
                # explicit asset conversion, never a difficulty gold bonus.
                sales=[event for event in game.state.extension['events']['items']
                       if event['kind']=='treasure_sold']
                sold={key:sum(event['details']['amount'] for event in sales if event['city_ids']==[key])
                      for key in game.state.cities}
                self.assertEqual(sum(sold.values()),game.state.extension['treasury']['ledger']['sold'])
                for key,city in game.state.cities.items():
                    self.assertEqual(city.gold,sold[key]*100)
                treasures.validate(game,game.state)
        game=self.new()
        for city in game.state.cities.values():city.grain=0
        self.ai_turn(game)
        self.assertFalse(game.state.extension['travel']['marches'])
        self.assertTrue(all(c.grain==0 for c in game.state.cities.values()))

    def test_strategy_receipts_reject_duplicate_officers_and_altered_arrival(self):
        game=self.new()
        self.give_ordinary_campaign_stock(game)
        self.ai_turn(game)
        for kind in ('duplicate','arrival','march'):
            state=deepcopy(game.state);plan=state.extension['ai_strategy']['wei']
            if kind=='duplicate':plan['orders'][1]['officers']=list(plan['orders'][0]['officers'])
            elif kind=='arrival':plan['orders'][1]['arrival_turn']+=1
            else:plan['orders'][0]['departure_turn']+=1
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_strategies(game,state)

    def test_supply_delays_and_returning_columns_keep_immutable_strategy_receipts(self):
        game=self.new()
        self.give_ordinary_campaign_stock(game)
        self.ai_turn(game)
        state=deepcopy(game.state)
        march=next(m for m in state.extension['travel']['marches'] if m['owner']=='wei' and m['kind']=='attack')
        original=deepcopy(march['mission'])
        march['arrival_turn']+=2
        march['status']='waiting'
        validate_strategies(game,state)
        march['target']='runan';march['status']='returning'
        march['supply']['retreat_requested']=True
        validate_strategies(game,state)
        self.assertEqual(march['mission'],original,'Supply delays and actual return routes do not rewrite the attack order')
        for field,value in [('source','runan'),('target','nanjun'),('kind','transfer'),('mode','sea'),
                            ('departure_turn',original['departure_turn']+1),('arrival_turn',original['arrival_turn']+1)]:
            with self.subTest(field=field):
                bad=deepcopy(state)
                altered=next(m for m in bad.extension['travel']['marches'] if m['id']==march['id'])
                altered['mission'][field]=value
                with self.assertRaisesRegex(ValueError,'AI march does not match'):
                    validate_strategies(game,bad)

    def test_changed_city_ownership_cancels_an_unlaunched_column_legally(self):
        game=self.new()
        self.give_ordinary_campaign_stock(game)
        self.ai_turn(game)
        if game.state.phase=='arrivals':game.command('arrivals',{},game.revision)
        city=game.state.cities['yingchuan']
        for ident in list(city.roster.officer_ids):
            game.state.cities['runan'].roster.officer_ids.append(ident)
        city.roster.officer_ids.clear();city.owner='neutral'
        from remake.civil_staff import synchronize
        synchronize(game, game.state, checks=False)
        from remake import logistics, domestic
        logistics.synchronize(game,game.state)
        domestic.synchronize(game,game.state)
        treasures.synchronize(game,game.state)
        facilities.synchronize(game,game.state)
        from remake import city_development
        city_development.synchronize(game,game.state)
        game.validate(game.state);game=self.resume(game)
        self.ai_turn(game)
        plan=game.state.extension['ai_strategy']['wei']
        self.assertFalse([o for o in plan['orders'] if o['source']=='yingchuan' and o['march_id'] is None])
        validate_strategies(game,game.state)

    def test_sixteen_turn_campaign_is_deterministic_across_backends_and_conserves_troops(self):
        data=deepcopy(strategic_catalog(unsafe=True,budget=0).data)
        for stock in data['initial_city_resources'].values():
            stock['grain'] *= 2
        catalog=catalog_from_data(data)
        games=[]
        for backend in ('python','rust'):
            with using_backend(backend):
                game=PreLogisticsCampaign(catalog);game.command('new',dict(faction='shu',seed=2026,difficulty='normal'),0)
                for turn in range(16):
                    if game.state.phase=='arrivals':game.command('arrivals',{},game.revision)
                    self.ai_turn(game)
                    game.validate(game.state)
                    self.assertTrue(all(c.gold>=0 and c.grain>=0 and c.reserves>=0 for c in game.state.cities.values()))
                    game=self.resume(game)
                games.append(game)
        self.assertEqual(canonical(games[0].to_dict()),canonical(games[1].to_dict()))
        self.assertEqual(games[0].state.soldiers['lost'],0)

    def test_sustained_actual_ai_war_economy_and_arrivals_survive_repeated_saves(self):
        data=deepcopy(strategic_catalog().data)
        data['initial_owners']['xiangyang']='wu'
        for row in data['initial_officers']:
            if row['person_id']=='san14-candidate-0952':row.update(city='nanjun',troops=180)
            if row['person_id']=='san14-candidate-0001':row.update(city='xiangyang',troops=900)
        data['links']=[p for p in data['links'] if set(p)!={'xiangyang','nanjun'}]
        data['travel_routes']=[r for r in data['travel_routes'] if {r['from'],r['to']}!={'xiangyang','nanjun'}]
        data['initial_city_resources']={key:dict(gold=1200,grain=3800,reserves=250) for key in data['active_cities']}
        catalog=catalog_from_data(data)
        results=[]
        for backend in ('python','rust'):
            with using_backend(backend):
                # With the faction-wide officials, seed3 produces actual
                # casualties. A surrender-only outcome would not exercise the
                # casualty/save ledger that this long replay must cover.
                game=PreLogisticsCampaign(catalog);game.command('new',dict(faction='shu',seed=3),0)
                for _ in range(18):
                    if game.state.phase=='arrivals':game.command('arrivals',{},game.revision)
                    self.assertEqual(game.state.phase,'city')
                    self.ai_turn(game)
                    game.validate(game.state)
                    game=self.resume(game)
                if game.state.phase=='arrivals':game.command('arrivals',{},game.revision)
                self.assertTrue(game.state.settled_battles,'This long fixture executes real battles, not just an idle clock')
                self.assertGreater(game.state.soldiers['lost'],0)
                self.assertGreater(game.state.soldiers['recruited'],0)
                self.assertTrue(all(c.gold>=0 and c.grain>=0 and c.reserves>=0 for c in game.state.cities.values()))
                results.append(game.export_save())
        self.assertEqual(canonical(results[0]),canonical(results[1]))


class ObserverCampaignTests(unittest.TestCase):
    def start(self, faction='observer', catalog=None):
        game = PreLogisticsCampaign(catalog or strategic_catalog())
        game.command('new', dict(faction=faction, seed=2026), 0)
        return game

    def advance(self, game):
        turn = game.state.turn
        view = game.command('observe_turn', {}, game.revision)
        self.assertEqual(game.state.turn, turn + 1)
        self.assertEqual(game.state.completed_ai_turns, list(range(1, turn + 1)))
        self.assertIn(game.state.phase, ('city', 'finished'))
        self.assertIsNone(game.state.battle)
        return view

    def test_failed_observer_transaction_isolates_nested_state_and_rng(self):
        game = self.start()
        initial = game.export_save()
        revision = game.revision
        original = game.state

        def fail(candidate, _payload):
            candidate.rng.next()
            next(iter(candidate.cities.values())).roster.officer_ids.clear()
            candidate.extension['events']['items'].clear()
            raise GameError('test rollback')

        with patch.object(game, '_ai', side_effect=fail), self.assertRaises(GameError):
            game.command('observe_turn', {}, revision)
        self.assertIs(game.state, original)
        self.assertEqual(game.revision, revision)
        self.assertEqual(game.export_save(), initial)

    def test_all_factions_plan_and_real_battles_resolve_without_player_input(self):
        game = self.start(catalog=strategic_catalog(troops=875, second=100))
        opening = game.view()
        self.assertEqual(opening['game']['player'], 'observer')
        factions = {city.owner for city in game.state.cities.values()} - {'neutral'}
        self.assertEqual({row['id'] for row in opening['catalog']['factions']}, factions)
        self.advance(game)
        self.assertEqual(set(game.state.extension['ai_strategy']), factions)
        self.assertFalse(any(order['kind'] == 'attack' and order['owner'] == 'wei'
                            for order in game.state.extension['travel']['marches']))

        saved = game.export_save()
        restored = PreLogisticsCampaign(game.catalog)
        restored.load_save(saved, 0)
        self.assertEqual(restored.export_save(), saved)
        self.advance(game)
        self.advance(restored)
        self.assertTrue(any(row['kind'] == 'attack' and row['owner'] == 'wei'
                            for row in game.state.extension['travel']['marches']))
        self.advance(game)
        self.advance(restored)
        self.assertEqual(restored.export_save(), game.export_save())
        self.assertTrue(game.state.settled_battles)
        events = game.state.extension['events']['items']
        for battle in game.state.settled_battles:
            for kind in ('battle_started', 'battle_result'):
                self.assertTrue(any(event['kind'] == kind and event['audience'] == 'world'
                                    and event['details']['battle_id'] == battle for event in events))
        game.validate(game.state)

    def test_observer_rejects_player_orders_and_player_save_restores_control(self):
        game = self.start()
        saved, revision = game.export_save(), game.revision
        officer = game.state.cities['xiangyang'].roster.officer_ids[0]
        for kind, payload in (
            ('allocate', dict(city='xiangyang', officer=officer, troops=1)),
            ('end_turn', {}),
            ('ai', {'turn': game.state.turn}),
        ):
            with self.subTest(kind=kind), self.assertRaises(GameError):
                game.command(kind, payload, revision)
            self.assertEqual(game.revision, revision)
            self.assertEqual(game.export_save(), saved)

        player = self.start(faction='shu', catalog=game.catalog)
        player_save = player.export_save()
        game.load_save(player_save, game.revision)
        self.assertEqual(game.export_save(), player_save)
        with self.assertRaises(GameError):
            game.command('observe_turn', {}, game.revision)
        self.assertEqual(game.export_save(), player_save)
        game.command('end_turn', {}, game.revision)
        self.assertEqual(game.state.phase, 'ai')

    def test_final_ai_capture_reports_winner_and_stops_observation(self):
        data = deepcopy(strategic_catalog().data)
        data['active_cities'] = ['nanyang', 'xiangyang']
        data['initial_owners'] = {'nanyang': 'wei', 'xiangyang': 'neutral'}
        data['factions'] = [row for row in data['factions'] if row['id'] == 'wei']
        data['faction_rulers'] = {'wei': data['faction_rulers']['wei']}
        data['initial_officers'] = [row for row in data['initial_officers'] if row['city'] == 'nanyang']
        data['links'] = [['nanyang', 'xiangyang']]
        data['travel_routes'] = [route for route in data['travel_routes']
                                 if (route['from'], route['to']) == ('nanyang', 'xiangyang')]
        game = self.start(catalog=catalog_from_data(data))
        self.advance(game)
        finished = self.advance(game)
        self.assertEqual(game.state.phase, 'finished')
        self.assertEqual(game.state.extension['outcome'], 'victory')
        self.assertEqual(finished['catalog']['observer_winner'], 'wei')
        self.assertTrue(all(city.owner == 'wei' for city in game.state.cities.values()))

        final_save, revision = game.export_save(), game.revision
        with self.assertRaises(GameError):
            game.command('observe_turn', {}, revision)
        self.assertEqual(game.revision, revision)
        self.assertEqual(game.export_save(), final_save)
        restored = PreLogisticsCampaign(game.catalog)
        view = restored.load_save(final_save, 0)
        self.assertEqual(view['catalog']['observer_winner'], 'wei')
        self.assertEqual(restored.export_save(), final_save)


if __name__=='__main__':unittest.main()
