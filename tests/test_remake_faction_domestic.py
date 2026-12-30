"""Two faction officials govern remote cities through the real shared services."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'source'), str(ROOT / 'tests')]
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError
from remake import city_economy, civil_staff, diplomacy, domestic, logistics, treasures
from remake.officers import YearState, year_state
from campaign_fixtures import record_garrison_charges, controlled_catalog


def faction_catalog(*, isolated_targets=False, empty_city=False, neutral_city=False):
    data = deepcopy(controlled_catalog().data)
    data['id'] = 'controlled-faction-offices'
    data['initial_owners']['nanjun'] = 'shu'
    data['city_income']['xiangyang'] = dict(gold=35, grain=90, reserves=0)
    data['city_income']['nanjun'] = dict(gold=100, grain=300, reserves=0)
    if empty_city:
        data['initial_officers'] = [r for r in data['initial_officers'] if r['city'] != 'nanjun']
        data['city_income']['nanjun'] = dict(gold=0, grain=0, reserves=0)
    if neutral_city:
        data['initial_owners']['nanjun'] = 'neutral'
    if isolated_targets:
        # The first city by ID cannot reach the best candidate. A city-by-city
        # loop that spends the one shared civil action too early must fail.
        data['links'] = [r for r in data['links'] if set(r) != {'xiangyang', 'nanjun'}]
        data['travel_routes'] = [r for r in data['travel_routes']
            if {r['from'], r['to']} != {'xiangyang', 'nanjun'}]
        original = controlled_catalog()
        used = {r['person_id'] for r in data['initial_officers']}
        candidates = [r for r in data['people'] if r['person_id'] not in used
            and year_state(original.definitions[r['person_id']], data['start_year']) == YearState.AVAILABLE]
        low = min(candidates, key=lambda r: r['profile']['martial_strength'])
        high = max(candidates, key=lambda r: r['profile']['martial_strength'])
        data['initial_free_officers'] = [dict(person_id=low['person_id'], city='nanjun'),
                                         dict(person_id=high['person_id'], city='xiangyang')]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'faction.json'
        path.write_text(json.dumps(data, ensure_ascii=False))
        return Catalog(path)


class FactionDomesticTests(unittest.TestCase):
    def test_shared_officer_ties_and_later_unavailability_are_resolved_again(self):
        from types import SimpleNamespace as NS
        clerk = 'clerk-000001'
        ids = [clerk, 10, 2]
        profile = NS(intellect=80, virtue=70, martial_strength=74)
        people = {i: NS(alive=True, faction_id='shu', health=90, profile=profile) for i in ids}
        staff = {clerk: dict(working=True)}
        state = NS(officers=people, extension=dict(civil_staff=dict(people=staff), leaders=dict(shu=10)))
        city = NS(owner='shu', roster=NS(officer_ids=ids))
        post = domestic._new_faction()

        def read(away):
            domestic._appoint(state, 'shu', post, ids, away)
            return post['civil'], post['military'], treasures._governor(None, state, city, away=away)

        self.assertEqual(read(set()), (2, 10, 2))
        self.assertEqual(treasures._governor(None, state, city, away=set(), legacy=True), 10)
        self.assertEqual(read({2}), (10, clerk, 10))
        post['manual_offices'] = ['civil']
        staff[clerk]['working'] = False
        self.assertEqual(read({10}), (10, 2, 2))
        people[2].health = 0
        self.assertEqual(read({10}), (10, None, None))
        staff[clerk]['working'] = True
        self.assertEqual(read(set()), (10, clerk, 10))

    def game(self, *, player='shu', **options):
        game = Campaign(faction_catalog(**options))
        game.command('new', dict(faction=player, seed=2026), 0)
        return game

    def appoint(self, game, *, remote_military=False, policy=None):
        state = game.state
        ids = state.cities['xiangyang'].roster.officer_ids
        civil = max(ids, key=lambda i: state.officers[i].profile.intellect)
        military = (state.cities['nanjun'].roster.officer_ids[0] if remote_military else
                    max((i for i in ids if i != civil), key=lambda i: state.officers[i].profile.martial_strength))
        game.command('set_domestic', dict(faction='shu', civil=civil, military=military,
                                         policy=policy or {}), game.revision)
        return civil, military

    def test_scoped_closing_pass_rereads_officer_eligibility_and_facilities(self):
        from remake import facilities
        game = self.game()
        state = game.state
        before = domestic.appointments(state, 'shu')['civil']
        self.assertIsNotNone(before)
        with patch.object(domestic, '_appoint', wraps=domestic._appoint) as appoint, \
                patch.object(treasures, '_governor', wraps=treasures._governor) as govern:
            for step in (1, 2):
                domestic.synchronize(game, state, owners=('shu',))
                treasures.synchronize(game, state, owners=('shu',))
                self.assertEqual(appoint.call_count, step)
                self.assertEqual(govern.call_count, step * sum(c.owner == 'shu' for c in state.cities.values()))
                if step == 1:
                    state.officers[before].health = 0
            self.assertNotEqual(domestic.appointments(state, 'shu')['civil'], before)
        scoped = deepcopy(state.extension)
        domestic.synchronize(game, state)
        treasures.synchronize(game, state)
        self.assertEqual(state.extension, scoped)
        with patch.object(facilities, '_new_city', wraps=facilities._new_city) as create:
            facilities.synchronize(game, state)
            self.assertEqual(create.call_count, 0)
            del facilities._pool(state)['cities']['xiangyang']
            facilities.synchronize(game, state)
            self.assertEqual(create.call_count, 1)

    def test_staging_only_checks_matching_routes_and_rechecks_same_turn(self):
        from types import SimpleNamespace as NS
        from remake import staging_supply as staging
        march = dict(id='a', owner='shu', status='outbound', departure_turn=1, quote=dict(path=['road']),
                     supply=dict(retreat_requested=False, route_days=1, clock_tick=2))
        rows = [dict(city=city, army='a', owner='shu', turn=1, path=['road'], route_day=3,
                     expires=5, reserved=amount) for city, amount in [('x', 10), ('y', 20)]]
        state = NS(cities={key: NS(owner='shu') for key in 'xy'},
                   extension={staging.FIELD: rows, 'travel': dict(marches=[march])})
        with patch.object(staging, 'route_key', wraps=staging.route_key) as check:
            self.assertEqual(staging.held(state, 'x'), 10)
            self.assertEqual(check.call_count, 1)
            march['supply']['retreat_requested'] = True
            self.assertEqual(staging.held(state, 'x'), 0)
            march['supply']['retreat_requested'] = False
            state.cities['x'].owner = 'wei'
            self.assertEqual(staging.held(state, 'x'), 0)
            self.assertEqual(staging.held(state, 'y'), 20)
            self.assertEqual(check.call_count, 2)

    def test_one_pair_from_two_rosters_controls_both_cities_and_view_is_pure(self):
        game = self.game()
        civil, military = self.appoint(game, remote_military=True,
            policy=dict(training_enabled=True, gold_floor=0, grain_floor=0))
        state = game.state
        pool = state.extension['domestic']
        self.assertEqual(pool['schema'], 'tk2-domestic-v2')
        self.assertEqual(pool['factions']['shu']['civil'], civil)
        self.assertEqual(pool['factions']['shu']['military'], military)
        for city in pool['cities'].values():
            self.assertTrue({'civil', 'military', 'policy'}.isdisjoint(city),
                            'City ledgers cannot retain independent appointments')
        saved = game.export_save()
        for _ in range(3):
            view = domestic.view(game, state)
            self.assertTrue(view['factions']['shu']['civil_active'])
            self.assertTrue(view['factions']['shu']['military_active'])
            for key in ('xiangyang', 'nanjun'):
                self.assertEqual((view['cities'][key]['civil'], view['cities'][key]['military']),
                                 (civil, military))
                self.assertEqual(view['cities'][key]['training_preview']['gain'],
                                 2 + state.officers[military].profile.martial_strength // 25)
            self.assertEqual(view['factions']['wei']['civil'], state.cities['nanyang'].roster.officer_ids[0])
            logistics.view(game, state)
        self.assertEqual(game.export_save(), saved)
        self.assertEqual(state.rng.draws, 0)
        for payload in (dict(faction='shu', military=civil),
                        dict(faction='shu', civil=True),
                        dict(faction='wei', civil=civil),
                        dict(faction='shu', civil=state.cities['nanyang'].roster.officer_ids[0]),
                        dict(city='nanjun', civil=civil)):
            before, revision = game.export_save(), game.revision
            with self.assertRaises(GameError):
                game.command('set_domestic', payload, revision)
            self.assertEqual(game.export_save(), before)
            self.assertEqual(game.revision, revision)

    def test_signed_save_cannot_assign_foreign_official_or_restore_city_offices(self):
        game = self.game()
        civil, _ = self.appoint(game)
        saved = game.export_save()
        for kind in ('foreign_office', 'city_office', 'unknown_faction'):
            altered = deepcopy(saved)
            pool = altered['state']['extension']['domestic']
            if kind == 'foreign_office':
                pool['factions']['wei']['civil'] = civil
            elif kind == 'city_office':
                pool['cities']['xiangyang']['civil'] = civil
            else:
                pool['factions']['neutral'] = deepcopy(pool['factions']['shu'])
            altered['checksum'] = digest({k: v for k, v in altered.items() if k != 'checksum'})
            before, revision = game.export_save(), game.revision
            with self.assertRaises(GameError):
                game.load_save(altered, revision)
            self.assertEqual(game.export_save(), before)
            self.assertEqual(game.revision, revision)

    def test_all_owned_cities_receive_same_civil_service_and_local_training_costs_once(self):
        game = self.game()
        civil, military = self.appoint(game, remote_military=True,
            policy=dict(training_enabled=True, gold_floor=0, grain_floor=0))
        state = game.state
        initial = {key: (c.gold, c.grain) for key, c in state.cities.items()}
        paid = self.enterContext(record_garrison_charges())
        costs = {key: dict(gold=0, grain=0) for key in ('xiangyang', 'nanjun')}
        harvest = dict.fromkeys(costs, 0)
        for _ in range(3):
            preview = domestic.view(game, state)['cities']
            quotes = {key: domestic.training_preview(game, state, key) for key in costs}
            for key, quote in quotes.items():
                costs[key]['gold'] += quote['gold']
                costs[key]['grain'] += quote['grain']
                harvest[key] += preview[key]['civil_turn']['grain']
            domestic.finish_faction_turn(game, state, 'shu', automatic=False)
            saved = game.export_save()
            domestic.finish_faction_turn(game, state, 'shu', automatic=False)
            self.assertEqual(game.export_save(), saved, 'One faction cannot train or earn twice in a旬')
            game._complete_turn(state)
        intellect = state.officers[civil].profile.intellect
        self.assertEqual(intellect, 100)
        for key in costs:
            base = city_economy.monthly_income(game, key, state)
            for index, field in enumerate(('gold', 'grain')):
                bonus = base[field] * 525 // 1000
                self.assertEqual(getattr(state.cities[key], field),
                                 initial[key][index] - costs[key][field] + base[field] + bonus
                                 + (harvest[key] - paid[key] if field == 'grain' else 0))
            self.assertGreater(pool_row := state.extension['domestic']['cities'][key]['morale'], 70)
            self.assertLessEqual(pool_row, 100)
        for key in ('nanyang', 'jiangxia'):
            self.assertEqual(state.extension['domestic']['cities'][key]['morale'], 70)
            base = city_economy.monthly_income(game, key, state)
            self.assertEqual((state.cities[key].gold, state.cities[key].grain),
                             (initial[key][0] + base['gold'], initial[key][1] + base['grain'] - paid[key]))
        self.assertEqual(state.rng.draws, 0)
        saved = game.export_save()
        restored = Campaign(game.catalog)
        restored.load_save(json.loads(json.dumps(saved)), 0)
        self.assertEqual(restored.export_save(), saved)
        game.validate(state)

    def test_friendly_transfer_pauses_then_resumes_the_same_faction_appointment(self):
        game = self.game()
        civil, military = self.appoint(game)
        game.command('transfer', dict(source='xiangyang', target='nanjun', officers=[civil],
                                     route_mode='land'), game.revision)
        state = game.state
        self.assertEqual(state.extension['domestic']['factions']['shu']['civil'], civil)
        self.assertFalse(domestic.view(game, state)['factions']['shu']['civil_active'])
        self.assertTrue(domestic.view(game, state)['factions']['shu']['military_active'])
        while state.extension['travel']['marches']:
            game._complete_turn(state)
            game.command('arrivals', {}, game.revision)
            state = game.state
        self.assertIn(civil, state.cities['nanjun'].roster.officer_ids)
        self.assertNotIn(civil, state.cities['xiangyang'].roster.officer_ids)
        self.assertEqual(state.extension['domestic']['factions']['shu']['civil'], civil)
        self.assertTrue(domestic.view(game, state)['factions']['shu']['civil_active'])
        game.validate(state)

    def test_automatic_offices_and_governors_follow_a_real_transfer_and_arrival(self):
        game = self.game()
        state = game.state
        civil = domestic.appointments(state, 'shu')['civil']
        military = domestic.appointments(state, 'shu')['military']
        self.assertEqual((civil, military), (439, 146))
        self.assertEqual(state.extension['treasury']['cities']['xiangyang']['governor'], military)
        game.command('transfer', dict(source='xiangyang', target='nanjun', officers=[civil, military],
                                     route_mode='land'), game.revision)
        state = game.state
        self.assertEqual(domestic.appointments(state, 'shu')['civil'], 999)
        self.assertEqual(domestic.appointments(state, 'shu')['military'], 255)
        self.assertEqual(state.extension['treasury']['cities']['xiangyang']['governor'], 951)
        game._complete_turn(state)
        game.command('arrivals', {}, game.revision)
        state = game.state
        self.assertEqual(domestic.appointments(state, 'shu')['civil'], civil)
        self.assertEqual(domestic.appointments(state, 'shu')['military'], military)
        self.assertEqual(state.extension['treasury']['cities']['nanjun']['governor'], military)
        self.assertEqual(state.rng.draws, 0)

    def test_restore_former_rules_preserves_player_choices_and_recalculates_automatic_posts(self):
        game = self.game()
        game.command('set_domestic', dict(faction='shu', civil=999), game.revision)
        old = game.export_save()
        state = old['state']
        for post in state['extension']['domestic']['factions'].values():
            post.pop('manual_offices')
        state['extension']['domestic']['factions']['shu']['military'] = None
        state['extension']['treasury']['cities']['xiangyang']['governor'] = state['extension']['leaders']['shu']
        old['checksum'] = digest({key: value for key, value in old.items() if key != 'checksum'})
        restored = Campaign(game.catalog)
        restored.load_save(old, 0)
        post = domestic.appointments(restored.state, 'shu')
        self.assertEqual((post['civil'], post['military'], post['manual_offices']), (999, 146, ['civil']))
        self.assertEqual(restored.state.extension['treasury']['cities']['xiangyang']['governor'], 146)
        saved = restored.export_save()
        for key in ('rng', 'soldiers', 'cities', 'officers'):
            self.assertEqual(saved['state'][key], state[key], key)
        restored.command('set_domestic', dict(faction='shu', civil='auto'), restored.revision)
        self.assertEqual(domestic.appointments(restored.state, 'shu')['civil'], 439)

    def test_transfer_reassigns_both_garrisons_without_changing_marching_troops(self):
        game = self.game()
        state = game.state
        source, target = state.cities['xiangyang'], state.cities['nanjun']
        source_officers = sorted((state.officers[i] for i in source.roster.officer_ids),
                                 key=domestic._allocation_priority)
        traveller, strongest, weakest = (source_officers[index].runtime_id for index in (0, 1, -1))
        source_total = source.reserves + sum(officer.troops for officer in source_officers)
        game.command('allocate', dict(city=source.id, allocations=[
            dict(officer=officer.runtime_id, troops={
                traveller: 300, weakest: source_total - 300,
            }.get(officer.runtime_id, 0)) for officer in source_officers
        ]), game.revision)
        resident, = target.roster.officer_ids
        target_total = target.reserves + state.officers[resident].troops
        game.command('allocate', dict(city=target.id, officer=resident, troops=target_total), game.revision)
        self.assertEqual(game.state.officers[weakest].troops, source_total - 300)
        self.assertEqual(game.state.officers[strongest].troops, 0)

        game.command('transfer', dict(source=source.id, target=target.id, officers=[traveller],
                                     route_mode='land'), game.revision)
        state = game.state
        march, = state.extension['travel']['marches']
        self.assertEqual(march['departure_troops'], {str(traveller): 300})
        self.assertEqual(state.officers[traveller].troops, 300)
        self.assertEqual(state.officers[strongest].troops, source_total - 300)
        self.assertEqual(state.officers[weakest].troops, 0)
        self.assertEqual(state.officers[resident].troops, target_total)

        game._complete_turn(state)
        books = deepcopy(state.extension['command_books'])
        game.command('arrivals', {}, game.revision)
        state = game.state
        best, other = sorted((state.officers[i] for i in (traveller, resident)),
                             key=domestic._allocation_priority)
        self.assertEqual(best.troops, target_total + 300)
        self.assertEqual(other.troops, 0)
        self.assertEqual(state.cities[target.id].reserves, 0)
        self.assertEqual(state.extension['command_books'], books)
        game.validate(state)

    def test_battle_pauses_global_office_instead_of_serving_other_cities(self):
        game = self.game()
        civil, _ = self.appoint(game)
        state = game.state
        game._start_expanded_battle(state, state.cities['xiangyang'], state.cities['nanyang'], [civil])
        saved = game.export_save()
        view = domestic.view(game, state)
        self.assertFalse(view['factions']['shu']['civil_active'])
        self.assertTrue(all(not view['cities'][key]['civil_active'] for key in ('xiangyang', 'nanjun')))
        self.assertEqual(game.export_save(), saved)

    def test_zero_health_pauses_without_erasing_the_faction_appointment(self):
        game = self.game()
        civil, military = self.appoint(game)
        state = game.state
        state.officers[civil].health = 0
        domestic.synchronize(game, state)
        view = domestic.view(game, state)
        self.assertEqual(view['factions']['shu']['civil'], civil)
        self.assertFalse(view['factions']['shu']['civil_active'])
        self.assertTrue(view['factions']['shu']['military_active'])
        for key in ('xiangyang', 'nanjun'):
            self.assertEqual(view['cities'][key]['monthly_bonus_preview'], dict(gold=0, grain=0))
        state.officers[civil].health = state.officers[civil].profile.health_max
        self.assertTrue(domestic.view(game, state)['factions']['shu']['civil_active'])
        self.assertEqual(state.extension['domestic']['factions']['shu']['military'], military)
        game.validate(state)

    def test_actual_unpaid_clerk_pauses_all_cities_then_returns_after_payroll(self):
        game = self.game(empty_city=True)
        candidate = game.state.extension['civil_staff']['cities']['nanjun']['candidate']
        self.assertIsNotNone(candidate)
        ident = candidate['id']
        game.command('hire_staff', dict(city='nanjun', candidate=ident), game.revision)
        military = max(game.state.cities['xiangyang'].roster.officer_ids,
                       key=lambda i: game.state.officers[i].profile.martial_strength)
        game.command('set_domestic', dict(faction='shu', civil=ident, military=military), game.revision)
        state = game.state
        state.cities['nanjun'].gold = 0
        for _ in range(3):
            game._complete_turn(state)
        civil_staff.synchronize(game, state, monthly=True)
        treasures.synchronize(game, state)
        employee = state.extension['civil_staff']['people'][ident]
        self.assertFalse(employee['working'])
        self.assertEqual(employee['unpaid_months'], 1)
        domestic.synchronize(game, state)
        self.assertEqual(state.extension['domestic']['factions']['shu']['civil'], ident)
        self.assertFalse(domestic.view(game, state)['factions']['shu']['civil_active'])
        for key in ('xiangyang', 'nanjun'):
            self.assertEqual(domestic.view(game, state)['cities'][key]['monthly_bonus_preview'],
                             dict(gold=0, grain=0))
        state.cities['nanjun'].gold = civil_staff.RULES['monthly_salary']
        for _ in range(3):
            game._complete_turn(state)
        civil_staff.synchronize(game, state, monthly=True)
        treasures.synchronize(game, state)
        self.assertTrue(employee['working'])
        self.assertTrue(domestic.view(game, state)['factions']['shu']['civil_active'])
        game.validate(state)

    def test_death_refills_only_the_affected_post_and_conserves_released_troops(self):
        game = self.game()
        civil, military = self.appoint(game)
        state = game.state
        person = state.officers[civil]
        home = state.cities['xiangyang']
        released = person.troops
        person.alive, person.faction_id, person.loyalty, person.troops = False, None, 0, 0
        home.roster.officer_ids.remove(civil)
        domestic.add_reserves(game, state, home, released, morale_value=domestic.morale(state, home.id))
        domestic.synchronize(game, state)
        treasures.synchronize(game, state)
        self.assertEqual(domestic.appointments(state, 'shu')['civil'], 999)
        self.assertEqual(state.extension['domestic']['factions']['shu']['military'], military)
        game.validate(state)

    def test_unrelated_city_capture_keeps_global_officials_but_holder_capture_revokes(self):
        game = self.game()
        civil, military = self.appoint(game)
        state = game.state
        for ident in state.cities['nanjun'].roster.officer_ids:
            state.officers[ident].faction_id = 'wei'
        state.cities['nanjun'].owner = 'wei'
        game._reconcile_factions(state)
        posts = state.extension['domestic']['factions']['shu']
        self.assertEqual((posts['civil'], posts['military']), (civil, military))
        lost_view = domestic.view(game, state)['cities']['nanjun']
        self.assertEqual(lost_view['civil'], domestic.appointments(state, 'wei')['civil'])
        self.assertEqual(lost_view['income_points'], 0)
        game.validate(state)
        # A separate controlled transition captures the civil official while
        # the ruler and military official remain in the other owned city.
        game = self.game()
        civil, military = self.appoint(game)
        state = game.state
        home, safe = state.cities['xiangyang'], state.cities['nanjun']
        for ident in list(home.roster.officer_ids):
            if ident != civil:
                home.roster.officer_ids.remove(ident)
                safe.roster.officer_ids.append(ident)
        home.owner = 'wei'
        state.officers[civil].faction_id = 'wei'
        game._reconcile_factions(state)
        self.assertEqual(domestic.appointments(state, 'shu')['civil'], 999)
        self.assertEqual(state.extension['domestic']['factions']['shu']['military'], military)
        game.validate(state)

    def test_neutral_city_claim_inherits_faction_offices_without_past_income(self):
        game = self.game(empty_city=True, neutral_city=True)
        civil, military = self.appoint(game,
            policy=dict(training_enabled=True, gold_floor=0, grain_floor=0))
        view = domestic.view(game, game.state)['cities']['nanjun']
        self.assertIsNone(view['civil'])
        self.assertEqual(view['monthly_bonus_preview'], dict(gold=0, grain=0))
        soldier = next(i for i in game.state.cities['xiangyang'].roster.officer_ids
                       if i not in (civil, military))
        game.command('depart', dict(source='xiangyang', target='nanjun', officers=[soldier],
                                   route_mode='land'), game.revision)
        while game.state.extension['travel']['marches']:
            game._complete_turn(game.state)
            game.command('arrivals', {}, game.revision)
        self.assertEqual(game.state.phase, 'result')
        game.command('settle', dict(battle_id=game.state.battle['id']), game.revision)
        if game.state.phase == 'arrivals':
            game.command('arrivals', {}, game.revision)
        state = game.state
        self.assertEqual(state.cities['nanjun'].owner, 'shu')
        ledger = state.extension['domestic']['cities']['nanjun']
        self.assertEqual(ledger['income_points'], 0, 'Neutral time cannot retroactively earn faction income')
        view = domestic.view(game, state)['cities']['nanjun']
        self.assertEqual((view['civil'], view['military']), (civil, military))
        self.assertGreater(view['training_preview']['gain'], 0)
        domestic.finish_faction_turn(game, state, 'shu', automatic=False)
        self.assertEqual(ledger['income_points'], state.officers[civil].profile.intellect * 2)
        saved = game.export_save()
        domestic.finish_faction_turn(game, state, 'shu', automatic=False)
        self.assertEqual(game.export_save(), saved)
        game.validate(state)

    def test_defection_revokes_one_faction_office_without_moving_the_other(self):
        game = self.game(player='wei')
        civil, military = 439, 146
        domestic.set_policy(game, game.state, dict(faction='shu', civil=civil, military=military), 'shu')
        game.command('persuade_officer', dict(city='nanyang', actor=123, officer=civil), game.revision)
        state = game.state
        self.assertEqual(state.officers[civil].faction_id, 'wei')
        self.assertEqual(domestic.appointments(state, 'shu')['civil'], 999)
        self.assertEqual(state.extension['domestic']['factions']['shu']['military'], military)
        self.assertEqual(domestic.appointments(state, 'wei')['civil'], civil)
        for key in ('xiangyang', 'nanjun'):
            self.assertGreater(domestic.view(game, state)['cities'][key]['monthly_bonus_preview']['gold'], 0)
        game.validate(state)

    def test_automatic_recruitment_uses_best_target_across_disconnected_owned_cities(self):
        game = self.game(isolated_targets=True)
        civil, _ = self.appoint(game, policy=dict(auto_recruit=True, auto_persuade=False,
            priority='martial', min_chance=0, budget=100, gold_floor=0))
        state = game.state
        targets = game.catalog.data['initial_free_officers']
        expected = next(game.catalog.ids[r['person_id']] for r in targets if r['city'] == 'xiangyang')
        lower = next(game.catalog.ids[r['person_id']] for r in targets if r['city'] == 'nanjun')
        self.assertGreater(state.officers[expected].profile.martial_strength,
                           state.officers[lower].profile.martial_strength)
        self.assertNotIn(expected, game._free_candidates(state, state.cities['nanjun']))
        before = state.rng.draws
        game.command('end_turn', {}, game.revision)
        state = game.state
        personnel = [r for r in state.extension['domestic']['reports'] if r['kind'] == 'personnel']
        self.assertEqual(len(personnel), 2)
        self.assertEqual((personnel[0]['city'], personnel[0]['details']['id']), ('xiangyang', expected))
        self.assertEqual({r['details']['id'] for r in personnel}, {expected, lower})
        self.assertEqual(state.extension['officer_actions'][str(civil)], state.turn)
        self.assertEqual(state.rng.draws, before + 2)
        self.assertEqual(state.extension['command_books']['factions']['shu']['used'], 2)
        saved = game.export_save()
        domestic.run_automatic(game, state, 'shu')
        self.assertEqual(game.export_save(), saved)
        game.validate(state)

    def test_ai_can_persuade_a_neighbouring_officer_until_their_faction_becomes_an_ally(self):
        game = self.game(player='wei')
        state = game.state
        state.phase = 'ai'
        domestic.auto_assign(game, state, 'shu')
        post = domestic.appointments(state, 'shu')
        source = state.cities['xiangyang']
        target = next(ident for ident in source.roster.officer_ids
                      if ident not in (post['civil'], post['military'], state.extension['leaders']['shu']))
        source.roster.officer_ids.remove(target)
        state.cities['jiangxia'].roster.officer_ids.append(target)
        state.officers[target].faction_id = 'wu'
        state.officers[target].loyalty = 20

        def targets():
            return {choice['id'] for choice in domestic.personnel_targets(game, state, 'nanjun')
                    if choice['method'] == 'persuade_officer'}

        self.assertIn(target, targets())
        diplomacy._pool(state)['treaties']['shu|wu'] = state.turn + 12
        self.assertNotIn(target, targets())

    def test_ai_selects_exactly_one_pair_globally_and_uses_same_city_services(self):
        game = self.game(player='wei')
        state = game.state
        ids = [i for c in state.cities.values() if c.owner == 'shu' for i in c.roster.officer_ids]
        expected_civil = min(ids, key=lambda i: (-state.officers[i].profile.intellect,
            -state.officers[i].profile.virtue, domestic._ref_key(i)))
        expected_military = min((i for i in ids if i != expected_civil),
            key=lambda i: (-state.officers[i].profile.martial_strength,
                           -state.officers[i].profile.intellect, domestic._ref_key(i)))
        domestic.auto_assign(game, state, 'shu')
        row = state.extension['domestic']['factions']['shu']
        self.assertEqual((row['civil'], row['military']), (expected_civil, expected_military))
        self.assertNotEqual(row['civil'], row['military'])
        before = {key: c.reserves + sum(state.officers[i].troops for i in c.roster.officer_ids)
                  for key, c in state.cities.items()}
        domestic.finish_faction_turn(game, state, 'shu')
        for key in ('xiangyang', 'nanjun'):
            city = state.cities[key]
            self.assertGreater(city.reserves + sum(state.officers[i].troops for i in city.roster.officer_ids), before[key])
            self.assertGreater(state.extension['domestic']['cities'][key]['morale'], 60)
        self.assertEqual(row['civil'], expected_civil)
        self.assertEqual(state.rng.draws, 0)
        game.validate(state)


if __name__ == '__main__':
    unittest.main()
