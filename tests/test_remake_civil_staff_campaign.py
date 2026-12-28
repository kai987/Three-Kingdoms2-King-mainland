"""Civil employees exercised through real campaign transactions and saves.

The controlled geography keeps historical identities/profiles from the current
catalog. Direct setup is confined to otherwise impractical capacity/defeat
boundaries; the operations under test are the same atomic game commands.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError
from remake import city_economy, civil_staff, diplomacy, domestic, equipment, facilities, payroll, runan_campaign, treasures
from remake.officers import OFFICER_TROOP_CAP, YearState, initialize_officer, year_state
from campaign_fixtures import record_garrison_charges, controlled_catalog, arrange_contact, finish_soldier_encounter, confirm_default_placement, stage_battle_troops


FREE_PERSON = 'san14-candidate-0001'


def staff_catalog(*, free=True, extra=False, enemy=False):
    data = deepcopy(controlled_catalog().data)
    data.update(id='controlled-civil-staff', title='地方文吏集成測試')
    active = data['active_cities']
    active.append('yingchuan')
    data['initial_owners'].update(nanjun='wei' if enemy else 'shu', yingchuan='wei')
    if extra:
        active.append('runan')
        data['initial_owners']['runan'] = 'shu'
    if not enemy:
        data['initial_officers'] = [r for r in data['initial_officers'] if r['person_id'] != FREE_PERSON]
    data['initial_free_officers'] = ([dict(person_id=FREE_PERSON, city='nanjun')]
                                     if free and not enemy else [])
    data['initial_city_resources'] = {key: dict(gold=1200, grain=3800, reserves=1200) for key in active}
    data['city_income'] = {key: dict(gold=35, grain=90, reserves=0) for key in active}
    # Prevent unrelated persuasion rolls from masking the staff/global RNG split.
    data['rules']['persuade_officer_gold'] = 100000000
    # This suite isolates the staff stream, salaries and personnel fees from
    # autonomous development costs/draws. Real AI development and its identical
    # paid player service have separate command-backed campaign coverage.
    data.setdefault('city_development_rules', {})['ai_enabled'] = False
    pairs = [('yingchuan', 'nanjun' if enemy else 'nanyang')]
    if extra:
        pairs.append(('runan', 'xiangyang'))
    for a, b in pairs:
        data['links'].append([a, b])
        data['travel_routes'].append(dict(id=f'civil-staff:{a}:{b}', **{'from': a, 'to': b},
            mode='land', terrain='plain', distance_km=30, land_km=30, sea_km=0, days=1))
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'civil-staff.json'
        path.write_text(json.dumps(data, ensure_ascii=False))
        return Catalog(path)


class CivilStaffCampaignTests(unittest.TestCase):
    def new(self, *, player='shu', **options):
        game = Campaign(staff_catalog(**options))
        game.command('new', dict(faction=player, seed=2026), 0)
        return game

    def cmd(self, game, kind, **payload):
        return game.command(kind, payload, game.revision)

    def step(self, game):
        """Run one real player/AI旬, including due noncombat arrivals."""
        if game.state.phase == 'arrivals':
            self.cmd(game, 'arrivals')
        self.assertEqual(game.state.phase, 'city')
        turn = game.state.turn
        self.cmd(game, 'end_turn')
        for _ in range(30):
            if game.state.phase != 'ai':
                break
            self.cmd(game, 'ai', turn=turn)
        self.assertEqual(game.state.turn, turn + 1)
        if game.state.phase == 'arrivals':
            self.cmd(game, 'arrivals')
        game.validate(game.state)

    def pool(self, game):
        return game.state.extension['civil_staff']

    def hire(self, game, city='nanjun'):
        candidate = self.pool(game)['cities'][city]['candidate']
        self.assertIsNotNone(candidate)
        ident = candidate['id']
        self.cmd(game, 'hire_staff', city=city, candidate=ident)
        return ident

    def fails_atomically(self, game, kind, payload, *, revision=None):
        before, cursor, journal = game.export_save(), game.revision, deepcopy(game.journal)
        with self.assertRaises((GameError, ValueError)):
            game.command(kind, payload, cursor if revision is None else revision)
        self.assertEqual(game.export_save(), before)
        self.assertEqual(game.revision, cursor)
        self.assertEqual(game.journal, journal)

    def fill(self, game, city, historical_count):
        """Populate with eligible real IDs and zero troops, preserving the ledger."""
        target = game.state.cities[city]
        for ident, row in game.catalog.by_id.items():
            if sum(type(i) is int for i in target.roster.officer_ids) >= historical_count:
                break
            person = game.catalog.definitions[row['person_id']]
            if ident in game.state.officers or year_state(person, game.state.year) not in {
                    YearState.AVAILABLE, YearState.DEATH_YEAR_REVIEW}:
                continue
            game.state.officers[ident] = initialize_officer(person, ident,
                game.catalog.profiles[ident], year=game.state.year,
                faction_id=target.owner, loyalty=80, troops=0,
                resolve_death_year=True, rules=game.catalog.rules)
            target.roster.officer_ids.append(ident)
        self.assertEqual(sum(type(i) is int for i in target.roster.officer_ids), historical_count)
        treasures.synchronize(game,game.state)
        if 'equipment' in game.state.extension:
            equipment.synchronize(game, game.state)
        game.validate(game.state)

    def test_all_current_actual_openings_keep_historical_ids_and_offer_only_owned_empty_cities(self):
        index = json.loads((ROOT / 'game/data/campaigns/index.json').read_text())
        self.assertEqual(len(index['catalogs']), 29)
        for filename in index['catalogs']:
            with self.subTest(scenario=filename):
                game = Campaign(Catalog(ROOT / 'game/data' / filename))
                faction = next(iter(game.catalog.factions))
                skeleton = game._new(faction, 2026)
                self.cmd(game, 'new', faction=faction, seed=2026)
                expected = {key for key, city in skeleton.cities.items()
                            if city.owner != 'neutral' and not city.roster.officer_ids}
                actual = {key for key, row in self.pool(game)['cities'].items() if row['candidate']}
                # All vacancies still draw people. Keep the latest ten for each court.
                self.assertEqual(self.pool(game)['next_id'],len(expected)+1)
                self.assertLessEqual(actual,expected)
                for owner in game.catalog.factions:
                    eligible = {k for k in expected if skeleton.cities[k].owner==owner}
                    self.assertEqual(len(eligible & actual),min(10,len(eligible)))
                self.assertEqual(game.state.officers, skeleton.officers)
                self.assertEqual(game.state.rng, skeleton.rng)
                guandu = game.catalog.data['id'] == runan_campaign.SCENARIO
                self.assertEqual(len(game.catalog.definitions), 1084 if guandu else 1083)
                self.assertEqual(runan_campaign.CAI_YANG in game.catalog.definitions, guandu)
                self.assertNotIn(runan_campaign.CAI_YANG_ID, game.state.officers)
                self.assertTrue(all(type(ident) is int for ident in game.state.officers))
                self.assertEqual(game.state.extension['events']['items'][0]['kind'], 'campaign_start')
                game.validate(game.state)

    def test_zero_officer_city_hires_once_without_actor_and_rejects_stale_nonce_or_revision(self):
        game = self.new()
        self.assertEqual(game.state.cities['nanjun'].roster.officer_ids, [])
        candidate = self.pool(game)['cities']['nanjun']['candidate']['id']
        self.fails_atomically(game, 'hire_staff', dict(city='nanjun', candidate='clerk-999999'))
        game.state.cities['nanjun'].gold = 59
        self.fails_atomically(game, 'hire_staff', dict(city='nanjun', candidate=candidate))
        game.state.cities['nanjun'].gold = 1200
        historical, combat_rng = deepcopy(game.state.officers), deepcopy(game.state.rng)
        ledger, revision = deepcopy(game.state.soldiers), game.revision
        ident = self.hire(game)
        self.assertEqual(game.state.cities['nanjun'].gold, 1140)
        self.assertTrue(game.state.cities['nanjun'].action_used)
        self.assertEqual({i:o for i,o in game.state.officers.items() if type(i) is int}, historical)
        self.assertIn(ident, game.state.officers)
        self.assertEqual(game.state.rng, combat_rng)
        self.assertEqual(game.state.soldiers, ledger)
        self.assertEqual(self.pool(game)['people'][ident]['troops'], 0)
        self.fails_atomically(game, 'hire_staff', dict(city='nanjun', candidate=candidate), revision=revision)
        self.fails_atomically(game, 'hire_staff', dict(city='nanjun', candidate=candidate))

    def test_clerk_uses_original_recruitment_formula_and_only_actual_attempt_draws_combat_rng(self):
        game = self.new()
        ident = self.hire(game)
        target = game.catalog.ids[FREE_PERSON]
        payload = dict(city='nanjun', actor=ident, officer=target)
        self.assertEqual(game.state.extension['command_books']['factions']['shu']['used'], 1)
        person = self.pool(game)['people'][ident]
        candidate = game.state.officers[target]
        chance = max(15, min(95, 35 + person['profile']['virtue']//2 +
            person['profile']['intellect']//5 - candidate.profile.virtue//5))
        expected_rng = deepcopy(game.state.rng)
        expected_success = expected_rng.next() % 100 < chance
        own_rng, gold = deepcopy(self.pool(game)['rng']), game.state.cities['nanjun'].gold
        self.cmd(game, 'staff_recruit', **payload)
        self.assertEqual(game.state.rng, expected_rng)
        self.assertEqual(self.pool(game)['rng'], own_rng)
        self.assertEqual(game.state.cities['nanjun'].gold, gold - 60)
        self.assertEqual(game.state.officers[target].faction_id, 'shu' if expected_success else None)
        self.assertEqual(self.pool(game)['people'][ident]['action_turn'], game.state.turn)
        event = game.state.extension['events']['items'][-1]
        self.assertEqual(event['kind'], 'recruit_success' if expected_success else 'recruit_failure')
        self.assertEqual(event['details']['actor'], ident, 'Generated actors retain their independent person reference')
        self.fails_atomically(game, 'staff_recruit', payload)

    def test_save_restore_keeps_next_staff_rng_candidate_and_real_turn_results(self):
        game = self.new(free=False)
        self.hire(game)
        save = game.export_save()
        twin = Campaign(game.catalog)
        twin.load_save(save, 0)
        self.assertEqual(twin.export_save(), save)
        for _ in range(9):
            self.step(game)
            self.step(twin)
            self.assertEqual(game.export_save(), twin.export_save())
        self.assertGreater(self.pool(game)['rng']['draws'], 0, 'Monthly shortage generation actually exercised its independent stream')
        self.assertEqual(game.state.rng.draws, 0)

    def test_portraits_survive_hiring_and_reload_for_both_genders_and_prior_saves(self):
        catalog = staff_catalog(free=False)
        seen = set()
        for seed in range(1, 25):
            game = Campaign(catalog)
            self.cmd(game, 'new', faction='shu', seed=seed)
            original = deepcopy(self.pool(game)['cities']['nanjun']['candidate'])
            gender, portrait = original['gender'], original['portrait']
            if gender in seen:
                continue
            seen.add(gender)
            self.assertIn(portrait, civil_staff.PORTRAIT_POOLS[gender])
            restored = Campaign(catalog)
            restored.load_save(game.export_save(), 0)
            self.assertEqual(self.pool(restored)['cities']['nanjun']['candidate'], original)
            ident = self.hire(restored)
            hired = Campaign(catalog)
            hired.load_save(restored.export_save(), 0)
            person = self.pool(hired)['people'][ident]
            self.assertEqual((person['gender'], person['portrait']), (gender, portrait))
            history = hired.state.extension['events']['items']
            self.assertEqual([e['details']['portrait'] for e in history if e['details'].get('staff_id') == ident],
                             [portrait, portrait])
            if len(seen) == 2:
                break
        self.assertEqual(seen, {'male', 'female'})

        generate = civil_staff._immutable_record
        def with_old_portrait(campaign, state, number):
            return generate(campaign, state, number, legacy_portrait=True)

        with patch.object(civil_staff, '_immutable_record', side_effect=with_old_portrait):
            old = self.new(free=False, extra=True)
            ident = self.hire(old)
            saved = old.export_save()
        restored = Campaign(old.catalog)
        restored.load_save(saved, 0)
        self.assertEqual(restored.export_save(), saved)
        self.assertIn(self.pool(restored)['people'][ident]['portrait'], civil_staff.LEGACY_PORTRAITS)
        self.assertIn(self.pool(restored)['cities']['runan']['candidate']['portrait'], civil_staff.LEGACY_PORTRAITS)

    def test_previous_gendered_staff_and_candidate_migrate_once_with_study(self):
        generate = civil_staff._immutable_record
        with patch.object(civil_staff, '_immutable_record',
                          side_effect=lambda *args: generate(*args, previous=True)):
            game = Campaign(staff_catalog(free=False, extra=True))
            game.command('new', dict(faction='shu', seed=2027), 0)
            ident = self.hire(game)
            base = game.state.officers[ident].profile
            bonus = min(4, facilities.RULES['study_cap'] - base.intellect)
            self.assertGreater(bonus, 0)
            game.state.extension['facilities']['study'][ident] = bonus
            game.state.officers[ident].profile = facilities.learned_profile(game.state, ident, base)
            before = game.export_save()
        other = Campaign(game.catalog)
        other.load_save(before, 0)
        after = other.export_save()
        self.assertEqual(before['state']['rng'], after['state']['rng'])
        self.assertEqual(self.pool(game)['rng'], self.pool(other)['rng'])
        for person in (self.pool(other)['people'][ident], self.pool(other)['cities']['runan']['candidate']):
            n = int(person['id'].split('-')[1])
            self.assertEqual(person['profile'], generate(game, game.state, n)['profile'])
            self.assertIn('gender', person)
        base = self.pool(other)['people'][ident]['profile']
        live = other.state.officers[ident].profile
        self.assertEqual(live.intellect, base['intellect'] + bonus)
        self.assertEqual(live.politics, base['politics'])
        reloaded = Campaign(game.catalog)
        reloaded.load_save(after, 0)
        self.assertEqual(reloaded.export_save(), after)

    def test_load_upgrades_legacy_candidates_and_employees_without_replaying_rng(self):
        generate = civil_staff._immutable_record
        empty = civil_staff.empty
        cap = facilities.RULES['study_cap']

        def legacy(campaign, state, number):
            return generate(campaign, state, number, legacy=True)

        for number in (3, 7, 11):
            with patch.object(civil_staff, '_immutable_record', side_effect=legacy), patch.object(
                    civil_staff, 'empty', side_effect=lambda campaign, state: dict(empty(campaign, state), next_id=number)):
                game = self.new(free=False, extra=True)
                ident = self.hire(game)
                game.state.extension['facilities']['schema'] = 'tk2-facilities-v1'
                employee = self.pool(game)['people'][ident]
                candidate = self.pool(game)['cities']['runan']['candidate']
                base = civil_staff.officer_profile(employee)
                saves = []
                for bonus in (8, cap - base.intellect):
                    game.state.extension['facilities']['study'][ident] = bonus
                    game.state.officers[ident].profile = facilities.learned_profile(game.state, ident, base)
                    game.validate(game.state)
                    saves.append((bonus, game.export_save()))

            new_base = generate(game, game.state, number)['profile']['intellect']
            for bonus, save in saves:
                with self.subTest(number=number, bonus=bonus):
                    restored = Campaign(game.catalog)
                    restored.load_save(save, 0)
                    pool = self.pool(restored)
                    for old, new in ((employee, pool['people'][ident]),
                                     (candidate, pool['cities']['runan']['candidate'])):
                        self.assertEqual({k: v for k, v in old.items() if k != 'profile'},
                                         {k: v for k, v in new.items() if k != 'profile'})
                        self.assertTrue(60 <= new['profile']['intellect'] <= 85)
                        self.assertTrue(60 <= new['profile']['virtue'] <= 70)
                        self.assertIn(new['profile']['politics'], range(60, 86))
                    upgraded = restored.export_save()
                    self.assertEqual(upgraded['state']['rng'], save['state']['rng'])
                    self.assertEqual(pool['rng'], save['state']['extension']['civil_staff']['rng'])
                    self.assertEqual(pool['people'][ident]['profile']['intellect'], new_base)
                    retained_bonus = max(0, min(bonus, cap - new_base))
                    self.assertEqual(restored.state.extension['facilities']['study'].get(ident, 0), retained_bonus)
                    self.assertEqual(restored.state.officers[ident].profile.intellect, new_base + retained_bonus)
                    round_trip = Campaign(game.catalog)
                    round_trip.load_save(upgraded, 0)
                    self.assertEqual(round_trip.export_save(), upgraded)

    def test_rejection_expiry_and_signed_but_tampered_saves_are_atomic(self):
        game = self.new(free=False, extra=True)
        candidate = self.pool(game)['cities']['nanjun']['candidate']['id']
        self.cmd(game, 'reject_staff', city='nanjun', candidate=candidate)
        self.assertEqual(game.state.cities['nanjun'].gold, 1200)
        self.assertFalse(game.state.cities['nanjun'].action_used)
        self.fails_atomically(game, 'hire_staff', dict(city='nanjun', candidate=candidate))
        held = self.pool(game)['cities']['runan']['candidate']['id']
        for _ in range(9):
            self.step(game)
        self.assertIsNone(self.pool(game)['cities']['runan']['candidate'])
        self.fails_atomically(game, 'hire_staff', dict(city='runan', candidate=held))
        self.assertTrue(any(e['kind'] == 'staff_expired' and e['details']['staff_id'] == held
                            for e in game.state.extension['events']['items']))
        other = self.new()
        self.hire(other)
        for mutation in ('virtue', 'politics', 'historical_id', 'troops', 'rng', 'payroll', 'gender', 'portrait'):
            with self.subTest(mutation=mutation):
                save = other.export_save()
                pool = save['state']['extension']['civil_staff']
                employee = next(iter(pool['people'].values()))
                if mutation == 'virtue': employee['profile']['virtue'] = 99
                elif mutation == 'politics':
                    employee['profile']['politics'] = 61 if employee['profile']['politics'] == 60 else 60
                elif mutation == 'historical_id': employee['id'] = str(next(iter(other.state.officers)))
                elif mutation == 'troops': employee['troops'] = 1
                elif mutation == 'rng': pool['rng']['draws'] = -1
                elif mutation == 'gender': employee['gender'] = 'female' if employee['gender'] == 'male' else 'male'
                elif mutation == 'portrait': employee['portrait'] = 'clerk-08' if employee['gender'] == 'male' else 'clerk-01'
                else: pool['last_payroll_month'] += 1
                save['checksum'] = digest({k: v for k, v in save.items() if k != 'checksum'})
                before, revision = other.export_save(), other.revision
                with self.assertRaises(GameError): other.load_save(save, revision)
                self.assertEqual(other.export_save(), before)
                self.assertEqual(other.revision, revision)

    def test_monthly_salary_is_one_player_summary_and_income_and_soldiers_reconcile(self):
        game = self.new(free=False, extra=True)
        game.command('set_domestic', dict(faction='shu', civil=None, military=None), game.revision)
        self.hire(game, 'nanjun')
        self.hire(game, 'runan')
        owned = [c for c in game.state.cities.values() if c.owner == 'shu']
        before = {field: sum(getattr(c, field) for c in owned) for field in ('gold', 'grain', 'reserves')}
        incomes = [city_economy.monthly_income(game, city.id, game.state) for city in owned]
        wages = [payroll.monthly_due(game.state, city) for city in owned]
        paid = self.enterContext(record_garrison_charges())
        for _ in range(3): self.step(game)
        salaries = [e for e in game.state.extension['events']['items'] if e['kind'] == 'staff_salary']
        self.assertEqual(len(salaries), 1)
        event = salaries[0]
        self.assertEqual(event['factions'], ['shu'])
        self.assertEqual(len(event['city_ids']), 1)
        details = event['details']
        self.assertEqual(details['counts'], dict(staff=2, total_unpaid=0, cities=2))
        self.assertEqual((details['amount'], details['paid']), (10, 10))
        self.assertEqual((details['grain_amount'], details['grain_paid']), (20, 20))
        for field in before:
            current = sum(getattr(game.state.cities[c.id], field) for c in owned)
            base = sum(income[field] for income in incomes)
            wages_paid = sum(wage.get(field, 0) for wage in wages)
            rations = sum(paid[c.id] for c in owned) if field == 'grain' else 0
            self.assertEqual(current, before[field] + base + details['bonus'][field] - wages_paid - rations)
        frozen = game.export_save()
        for _ in range(3): game.view(); game.export_save()
        self.assertEqual(game.export_save(), frozen)
        game.validate(game.state)

    def test_payroll_shortfall_round_trips_and_the_same_turn_never_counts_twice(self):
        game = self.new(free=False)
        game.command('set_domestic', dict(faction='shu', civil=None, military=None), game.revision)
        ident = self.hire(game)
        city = game.state.cities['nanjun']
        city.gold, city.grain = 2, 0
        veteran_city = game.state.cities['xiangyang']
        veteran_id = next(i for i in veteran_city.roster.officer_ids
                          if i != game.state.extension['leaders']['shu'])
        veteran = game.state.officers[veteran_id]
        veteran.experience, veteran.tier = 49_999, 7
        veteran_city.gold = 0
        self.assertEqual(game.view()['catalog']['payroll']['officer_wages'][-1], dict(gold=188, grain=413))
        with patch.object(city_economy, 'monthly_income', return_value=dict(gold=0, grain=0, reserves=0)):
            for _ in range(3):
                self.step(game)
        ledger = game.state.extension[payroll.FIELD]
        self.assertEqual((ledger['shortfalls'][ident]['gold_paid'], ledger['shortfalls'][ident]['grain_paid']), (2, 0))
        self.assertEqual(ledger['shortfalls'][ident]['turns'], 1)
        veteran_receipt = ledger['shortfalls'][str(veteran_id)]
        self.assertEqual((veteran_receipt['gold'], veteran_receipt['grain'], veteran_receipt['gold_paid']),
                         (188, 413, 0))
        saved = game.export_save(compact=True)
        restored = Campaign(game.catalog)
        restored.load_save(saved, 0)
        payroll.finish_turn(restored, restored.state)
        civil_staff.settle_payroll(restored, restored.state)
        self.assertEqual(restored.export_save(compact=True), saved)
        self.step(restored)
        self.assertEqual(restored.state.extension[payroll.FIELD]['shortfalls'][ident]['turns'], 2)

    def test_actual_ai_hires_and_clerk_recruits_with_the_same_cost_and_rng(self):
        from remake import logistics_strategy
        # This oracle expects the pre-V2.1 full-cap garrison assignment.
        with logistics_strategy.experiment(0):
            game = self.new(player='wu', free=False)
        # The faction military official can now recruit even in an empty city.
        # A satisfied reserve target isolates the actual AI hiring/personnel
        # commands from that independent city-action competitor.
        domestic.appointments(game.state, 'shu')['policy']['reserve_target'] = 0
        # Automatic rewards may now legitimately use a second order in the
        # hiring city; isolate personnel fees from that independently tested policy.
        game.state.extension['treasury']['factions']['shu']['enabled'] = False
        game.state.cities['nanjun'].reserves += 9000
        game.state.soldiers['initial'] += 9000
        local_soldiers = game.state.cities['nanjun'].reserves
        self.step(game)
        people = self.pool(game)['people']
        clerk = next(p for p in people.values() if p['city'] == 'nanjun')
        training = sum(r['details']['gold'] for r in game.state.extension['domestic']['reports']
            if r['city'] == 'nanjun' and r['turn'] == game.state.turn - 1 and r['kind'] == 'training')
        self.assertEqual(game.state.cities['nanjun'].gold, 1200 - 60 - training)
        self.assertTrue(any(r['action'] == 'hire_staff' and r['city'] == 'nanjun'
                            for r in game.state.extension['ai_reports']))
        self.assertEqual(game.state.officers[clerk['id']].troops, OFFICER_TROOP_CAP,
                         'The shared military official fills a hired defender to the normal troop cap')
        self.assertEqual(game.state.cities['nanjun'].reserves, local_soldiers - OFFICER_TROOP_CAP)
        self.assertEqual(game.state.rng.draws, 0)
        # Explicitly give the generated officer the one faction civil post.
        # Leaving the best historical appointee in that post would correctly
        # have that person perform the remote recruitment instead of the clerk.
        domestic.set_policy(game, game.state, dict(faction='shu', civil=clerk['id']), 'shu')
        target = game.catalog.ids[FREE_PERSON]
        game.state.officers[target] = initialize_officer(game.catalog.definitions[FREE_PERSON], target,
            game.catalog.profiles[target], year=game.state.year, rules=game.catalog.rules)
        game.state.extension['free_locations'][str(target)] = 'nanjun'
        if 'equipment' in game.state.extension:
            equipment.synchronize(game, game.state)
        game.validate(game.state)
        gold = game.state.cities['nanjun'].gold
        self.step(game)
        training = sum(r['details']['gold'] for r in game.state.extension['domestic']['reports']
            if r['city'] == 'nanjun' and r['turn'] == game.state.turn - 1 and r['kind'] == 'training')
        self.assertEqual(game.state.cities['nanjun'].gold, gold - 60 - training,
                         'Shared reserve assignment does not charge the former AI-only top-up fee')
        self.assertEqual(game.state.rng.draws, 1)
        self.assertEqual(game.state.officers[target].faction_id, 'shu')
        self.assertEqual(game.state.officers[target].troops, OFFICER_TROOP_CAP,
                         'Local redistribution prioritizes the stronger newly recruited officer')
        self.assertEqual(game.state.officers[clerk['id']].troops, local_soldiers - OFFICER_TROOP_CAP)
        self.assertEqual(game.state.cities['nanjun'].reserves, 0)
        self.assertEqual(sum(game.state.officers[i].troops
                            for i in game.state.cities['nanjun'].roster.officer_ids), local_soldiers,
                         'Hiring, personnel work and reserve assignment preserve local soldiers')
        self.assertEqual(self.pool(game)['people'][clerk['id']]['action_turn'], game.state.turn - 1)
        self.assertTrue(any(r['action'] in {'staff_recruit','recruit_officer'} and r['city'] == 'nanjun'
                            for r in game.state.extension['ai_reports']))
        self.assertFalse(any(e['kind'].startswith('staff_') for e in game.state.extension['events']['items']),
                         'Remote AI paperwork must not flood the player event window')

    def test_combined_city_capacity_blocks_historical_and_clerk_recruitment_and_transfers(self):
        game = self.new()
        clerk = self.hire(game)
        self.fill(game, 'nanjun', game.catalog.rules.city_officer_capacity - 1)
        game.state.cities['nanjun'].action_used = False
        target = game.catalog.ids[FREE_PERSON]
        actor = game.state.cities['nanjun'].roster.officer_ids[0]
        for kind, payload in [
                ('recruit_officer', dict(city='nanjun', actor=actor, officer=target)),
                ('staff_recruit', dict(city='nanjun', actor=clerk, officer=target)),
                ('transfer', dict(source='xiangyang', target='nanjun', officers=[146]))]:
            with self.subTest(command=kind): self.fails_atomically(game, kind, payload)
        self.assertEqual(game._city_occupancy(game.state, game.state.cities['nanjun']),
                         game.catalog.rules.city_officer_capacity)

    def test_previously_queued_transfer_waits_when_recruitment_fills_the_last_combined_slot(self):
        game = self.new()
        self.hire(game)
        self.fill(game, 'nanjun', game.catalog.rules.city_officer_capacity - 2)
        game.state.cities['nanjun'].action_used = False
        self.cmd(game, 'transfer', source='xiangyang', target='nanjun', officers=[146])
        actor = game.state.cities['nanjun'].roster.officer_ids[0]
        target = game.catalog.ids[FREE_PERSON]
        self.cmd(game, 'recruit_officer', city='nanjun', actor=actor, officer=target)
        self.assertEqual(game.state.officers[target].faction_id, 'shu')
        self.assertEqual(game._city_occupancy(game.state, game.state.cities['nanjun']),
                         game.catalog.rules.city_officer_capacity)
        soldiers = deepcopy(game.state.soldiers)
        self.step(game)
        waiting = [m for m in game.state.extension['travel']['marches'] if 146 in m['officers']]
        self.assertEqual(len(waiting), 1)
        self.assertLessEqual(waiting[0]['arrival_turn'], game.state.turn)
        self.assertEqual(waiting[0]['checked_turn'], game.state.turn)
        self.assertIn(146, game.state.cities['xiangyang'].roster.officer_ids)
        self.assertNotIn(146, game.state.cities['nanjun'].roster.officer_ids)
        self.assertEqual(game.state.soldiers, soldiers)
        game.validate(game.state)

    def test_defeated_historical_officer_cannot_escape_into_a_full_city_with_one_clerk(self):
        game = self.new(enemy=True, free=False)
        # Keep the capacity fixture focused on a real hired clerk. Otherwise
        # global military recruitment legally consumes this empty city's action
        # before the central civil official can hire the candidate.
        domestic.appointments(game.state, 'wei')['policy']['reserve_target'] = 0
        self.step(game)
        self.assertEqual(sum(p['city'] == 'yingchuan' for p in self.pool(game)['people'].values()), 1)
        self.cmd(game, 'allocate', city='xiangyang', officer=146, troops=999)
        self.cmd(game, 'depart', source='xiangyang', target='nanjun', officers=[146])
        self.step(game)
        self.assertEqual(game.state.phase, 'battle')
        confirm_default_placement(game)
        self.fill(game, 'yingchuan', game.catalog.rules.city_officer_capacity - 1)
        # Wound the actual defending battle unit so one real attack/settlement
        # reaches the escape boundary, without altering its reserved start ledger.
        battle = game.state.battle
        stage_battle_troops(battle, battle['defenders'][0], 1)
        arrange_contact(game)
        game.validate(game.state)
        defender = battle['defenders'][0]['id']
        self.cmd(game, 'attack', battle_id=battle['id'], actor=146, target=defender)
        finish_soldier_encounter(game)
        self.assertEqual(game.state.phase, 'result')
        self.cmd(game, 'settle', battle_id=battle['id'])
        self.assertEqual(game.state.cities['nanjun'].owner, 'shu')
        self.assertIsNone(game.state.officers[defender].faction_id)
        self.assertNotIn(str(defender), game.state.extension['free_locations'])
        prisoner = game.state.extension[diplomacy.KEY]['prisoners'][str(defender)]
        self.assertEqual((prisoner['city'], prisoner['captor'], prisoner['origin']), ('nanjun', 'shu', 'wei'))
        self.assertEqual(game._city_occupancy(game.state, game.state.cities['yingchuan']),
                         game.catalog.rules.city_officer_capacity)
        game.validate(game.state)

    def test_generated_person_can_preserve_faction_and_inherit_without_consuming_history_id(self):
        game = self.new(free=False)
        clerk = self.hire(game)
        for city in game.state.cities.values():
            if city.owner != 'shu': continue
            for ident in list(city.roster.officer_ids):
                if ident == clerk: continue
                officer = game.state.officers[ident]
                city.reserves += officer.troops
                officer.troops = 0
                officer.alive = False
                officer.faction_id = None
                officer.loyalty = 0
                city.roster.officer_ids.remove(ident)
        game._reconcile_factions(game.state)
        self.assertEqual(game.state.phase, 'city')
        self.assertNotIn('shu', game.state.extension['ended_factions'])
        self.assertEqual(game.state.extension['pending_succession']['shu']['candidates'], [clerk])
        self.cmd(game, 'choose_successor', officer=clerk)
        self.assertEqual(game.state.extension['leaders']['shu'], clerk)
        self.assertEqual(game.state.officers[clerk].loyalty, 100)
        self.assertEqual(self.pool(game)['people'][clerk]['city'], 'nanjun')
        self.assertEqual(self.pool(game)['people'][clerk]['owner'], 'shu')
        self.assertIn(clerk, game.state.officers)
        self.assertNotIn(clerk, game.catalog.by_id)
        from remake.dated_events import visible_factions
        displayed=next(row for row in visible_factions(game.catalog,game.state) if row['id']=='shu')
        self.assertEqual(displayed['name'],self.pool(game)['people'][clerk]['name'])
        self.assertEqual(displayed['captain'],displayed['name'])
        self.assertEqual(displayed['display_name'],displayed['name'])
        self.assertEqual(displayed['ruler_id'],clerk)
        self.assertEqual(displayed['ruler_person_id'],game.state.officers[clerk].person_id)
        game.validate(game.state)


if __name__ == '__main__': unittest.main()
