"""Natural dated campaigns exercise delegation through public transactions.

No fixture rewrites ownership, dates, profiles, RNG or starting resources. Every
phase is saved as JSON, restored and continued; the small 184 faction is also
replayed command-for-command through both marching engines.

Automatic facility visits, new city-development AI and weighted duel combat are
disabled in the copied catalog to preserve the
office-only persuasion/reappointment regression. Actual facility AI, its action
competition and seasonal disasters are covered by the facility campaign tests
and the unmodified cross-year campaign soak.
The two one-city Liu Yan replays also use the ordinary offensive planner so
they can exercise the appointed officers before that opening is overrun.
"""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake.campaign import Campaign, Catalog, digest
from remake import civil_staff, battle_grid, battle_placement, battle_reinforcements, command_books, domestic, logistics
from remake.march_core import using_backend
from remake.officers import ref_sort_key
from campaign_fixtures import confirm_default_placement


class HeadlessCampaign(Campaign):
    def view(self):
        # Same test-only boundary as tools/campaign-soak/run.py. Transactions,
        # validation, JSON saves and actual load/continuation remain unchanged.
        return {'revision': self.revision}


class PlacementCommands:
    """Keep each public confirmation in the replay's dual-backend checkpoint."""
    def __init__(self,replay):self.replay=replay
    @property
    def state(self):return self.replay.games[0].state
    @property
    def revision(self):return self.replay.games[0].revision
    def view(self):return Campaign.view(self.replay.games[0])
    def command(self,kind,payload,revision):
        self.replay.assertEqual(revision,self.revision)
        return self.replay.command(kind,**payload)


class DelegationReplayTests(unittest.TestCase):
    def presentation_checkpoint(self, backend, game, saved):
        state = game.state
        battle = state.battle
        encounter = (battle or {}).get('extended', {}).get('siege')
        active = (battle['id'], encounter['actor'], encounter['target']) if encounter else None
        if active is not None and self.previous_encounters.get(backend) != active:
            self.encounter_serial[backend] += 1
        key = (backend, state.turn, state.phase, (battle or {}).get('id'),
               self.encounter_serial[backend], (encounter or {}).get('stage'))
        self.previous_encounters[backend] = active
        if key in self.render_checkpoints:
            return
        self.render_checkpoints.add(key)
        rng = deepcopy(state.rng)
        full = Campaign.view(game)
        self.assertEqual(full['revision'], game.revision)
        expected = game.to_dict()
        month = civil_staff.month_index(state)
        for ident, officer in state.officers.items():
            expected['officers'][str(ident)]['age'] = civil_staff.person_age(game, state, ident, month)
            profile = officer.profile
            # The UI shows the neutral command rating only for missing values.
            # Preserve explicit zeroes and keep the raw save checks below.
            expected['officers'][str(ident)]['profile'].update(
                leadership=50 if profile.leadership is None else profile.leadership,
                politics=profile.politics, charisma=profile.charisma)
        self.assertEqual(full['game'], expected)
        self.assertEqual(len(full['catalog']['library']), 1083)
        self.assertEqual(full['catalog']['command_books'], command_books.view(game, state))
        metadata = full['catalog']['officer_troop_types']['officers']
        self.assertEqual(set(metadata), {str(i) for i in state.officers})
        from remake import troop_types
        for ident, officer in state.officers.items():
            self.assertEqual(metadata[str(ident)], troop_types.metadata(
                officer.person_id, officer.profile.terrain_affinity))
        self.assertEqual(game.export_save(), saved, 'Full view must preserve the exact saved state')
        self.assertEqual(state.rng, rng, 'Full view must not draw gameplay RNG')

    def checkpoint(self):
        saves = []
        restored = []
        for backend, game in zip(self.backends, self.games):
            with using_backend(backend):
                game.validate(game.state)
                state = game.state
                current = (sum(c.reserves for c in state.cities.values())
                    + sum(p.troops for p in state.officers.values())
                    + logistics.in_transit_reserves(state))
                self.assertEqual(current + state.soldiers['lost'],
                    state.soldiers['initial'] + state.soldiers['recruited'])
                self.assertTrue(all(0 <= len(c.roster.officer_ids) <= 99
                                    for c in state.cities.values()))
                self.assertTrue(all(min(c.gold, c.grain, c.reserves) >= 0
                                    for c in state.cities.values()))
                saved = game.export_save()
                # Exercise the actual browser/cloud JSON representation, not
                # merely an in-memory dataclass copy.
                wire = json.loads(json.dumps(saved, ensure_ascii=False))
                clone = HeadlessCampaign(game.catalog)
                clone.load_save(wire, 0)
                self.assertEqual(clone.export_save(), saved)
                self.presentation_checkpoint(backend, clone, saved)
                self.restore_counts[backend] += 1
                saves.append(saved)
                restored.append(clone)
        for save in saves[1:]:
            self.assertEqual(save, saves[0], 'Python and Rust diverged at a real phase boundary')
        self.games = restored
        state = self.games[0].state
        self.phases[state.phase] += 1
        self.player_reports.update((r['turn'], r['city'], r['kind'])
            for r in state.extension['domestic']['reports'] if r['owner'] == state.player)
        self.ai_reports.update((r['turn'], r['city'], r['kind'])
            for r in state.extension['domestic']['reports']
            if r['owner'] not in {state.player, 'neutral'})
        self.convoy_reports.update((r['turn'], r['source'], r['target'], r['kind'])
            for r in state.extension['logistics']['reports'])
        self.ai_work.update((key, row['last_work_turn'])
            for key, row in state.extension['domestic']['cities'].items()
            if row['owner'] not in {state.player, 'neutral'} and row['last_work_turn'])
        return state

    def command(self, kind, **payload):
        for backend, game in zip(self.backends, self.games):
            with using_backend(backend):
                game.command(kind, deepcopy(payload), game.revision)
        self.commands[kind] += 1
        return self.checkpoint()

    def configure(self):
        game, state = self.games[0], self.games[0].state
        cities = sorted((c for c in state.cities.values()
                         if c.owner == state.player and c.roster.officer_ids),
                        key=lambda c: (-len(c.roster.officer_ids), c.id))[:2]
        ids = [i for c in state.cities.values() if c.owner == state.player
               for i in c.roster.officer_ids]
        self.assertGreaterEqual(len(ids), 2, 'Real faction must offer two distinct appointees')
        civil = min(ids, key=lambda i: (-state.officers[i].profile.intellect, ref_sort_key(i)))
        military = min((i for i in ids if i != civil),
            key=lambda i: (-state.officers[i].profile.martial_strength, ref_sort_key(i)))
        self.original_military = military
        self.command('set_domestic', faction=state.player, civil=civil, military=military,
            policy=dict(auto_recruit=True, auto_persuade=True, min_chance=0,
                recruit_enabled=True, training_enabled=True,
                reserve_target=max(c.reserves for c in cities) + 1000, recruit_budget=100,
                task_order=['recruit', 'personnel', 'transport']))
        # Appointment is faction-wide; these two sources only bound the real
        # geographic transport search, not the number of governed cities.
        self.appointed = [city.id for city in cities]
        # A single-city faction has no legal friendly destination. Larger
        # factions choose a real reachable front and use ordinary policy knobs;
        # no cargo or soldiers are injected into the campaign.
        game, state = self.games[0], self.games[0].state
        choices = []
        for source in self.appointed:
            for target in logistics._fronts(game, state, state.player):
                if target.id == source:
                    continue
                quote = game._travel_path(state, source, target.id, state.player, 'land')
                if quote and all(not leg.get('hazard') for leg in quote['routes']):
                    choices.append((quote['days'], source, target.id))
        self.transport_source = None
        if choices:
            _, source, target = min(choices)
            city = state.cities[target]
            self.command('set_logistics', city=source, policy=dict(enabled=True,
                target_city=target, target_gold=city.gold + 100,
                target_grain=city.grain + 300, target_reserves=city.reserves + 200,
                target_officers=len(city.roster.officer_ids) + 1,
                reserve_officers=2, max_gold=100, max_grain=300,
                max_reserves=200, max_officers=1))
            self.command('set_domestic', faction=state.player,
                         policy=dict(task_order=['transport', 'recruit', 'personnel']))
            self.transport_source = source

    def generated_maneuver(self):
        """A hired rear-area clerk uses the same transfer and attack commands."""
        if self.generated is None or self.staff_battles:
            return
        game, state = self.games[0], self.games[0].state
        ident = self.generated
        away = game._march_ids(state)
        if ident in away or not state.officers[ident].alive:
            return
        home = next((c for c in state.cities.values() if ident in c.roster.officer_ids), None)
        if home is None or home.owner != state.player or not command_books.can_spend(state,state.player):
            return
        if not state.officers[ident].troops:
            # The automatic arrival rebalance may assign the clerk's escort to
            # stronger officers. Equip the clerk again with the normal city
            # allocation order before using it to exercise combat.
            if not command_books.can_spend(state, state.player, 'allocate'):
                return
            donors = [i for i in home.roster.officer_ids if i not in away and state.officers[i].troops > 1]
            if home.reserves < 999 and donors:
                donor = min(donors, key=lambda i: (-state.officers[i].troops, ref_sort_key(i)))
                strength = state.officers[donor].troops
                self.command('allocate', city=home.id, officer=donor,
                             troops=strength-min(999-home.reserves, strength-1))
                state = self.games[0].state
                home = state.cities[home.id]
            if not home.reserves:
                return
            self.command('allocate', city=home.id, officer=ident, troops=min(999,home.reserves))
            game, state = self.games[0], self.games[0].state
            home = state.cities[home.id]
        threatened = {row['target'] for row in state.extension['travel']['marches']
                      if row['owner'] != state.player and row['kind'] == 'attack'
                      and row['status'] == 'outbound'}
        choices = []
        if home.id not in threatened:
            for target in game._neighbors(home.id, state):
                if target not in state.cities:
                    continue
                city = state.cities[target]
                if city.owner in {state.player, 'neutral'} or not city.roster.officer_ids:
                    continue
                quote = game._travel_path(state, home.id, target, state.player, 'land', adjacent=True)
                if quote and all(not leg.get('hazard') for leg in quote['routes']):
                    choices.append((quote['days'], target))
        if choices:
            _, target = min(choices)
            self.command('depart', source=home.id, target=target,
                         officers=[ident], route_mode='land')
            self.staff_attack_sent = True
            return
        # A real intervening city is now a stop, so Xiangyang need not itself
        # border the enemy. Move the clerk to the nearest actual land front
        # through public commands. An already incoming army can take a
        # departure city before the clerk reaches the destination.
        fronts = []
        for city in state.cities.values():
            if city.owner != state.player or city.id == home.id or city.id in threatened:
                continue
            if not any(state.cities[key].owner not in {state.player, 'neutral'}
                       and state.cities[key].roster.officer_ids
                       and game._travel_path(state, city.id, key, state.player, 'land', adjacent=True)
                       for key in game._neighbors(city.id, state) if key in state.cities):
                continue
            quote = game._travel_path(state, home.id, city.id, state.player, 'land')
            if quote and all(not leg.get('hazard') for leg in quote['routes']):
                fronts.append((quote['days'], city.id))
        if fronts:
            self.command('transfer', source=home.id, target=min(fronts)[1],
                         officers=[ident], route_mode='land')

    def reinforce_184_guards(self):
        """Use available reserves before defending the exposed one-city start."""
        game, state = self.games[0], self.games[0].state
        for city in sorted(state.cities.values(), key=lambda c: c.id):
            if city.owner != state.player:
                continue
            ids = sorted((i for i in city.roster.officer_ids
                if i not in game._march_ids(state) and state.officers[i].health > 0),
                key=lambda i: (-state.officers[i].profile.martial_strength, ref_sort_key(i)))[:2]
            for ident in ids:
                current = self.games[0].state
                person, home = current.officers[ident], current.cities[city.id]
                # Keep reserves available for the other guards and appointed
                # officer. This is the replay's manual target, not the game cap.
                target = min(800, person.troops + home.reserves)
                if target > person.troops and command_books.can_spend(current,current.player,'allocate'):
                    self.command('allocate', city=city.id, officer=ident, troops=target)

    def resolve_phases(self):
        # A real battle now includes travel over the original grid and up to30
        # tactical days. Keep a finite bound without assuming remote attacks.
        for _ in range(2000):
            game, state = self.games[0], self.games[0].state
            pending = state.extension['pending_succession'].get(state.player)
            if pending:
                self.command('choose_successor', officer=pending['candidates'][0])
            elif state.phase == 'city' or state.phase == 'finished':
                return
            elif state.phase == 'ai':
                self.command('ai', turn=state.turn)
            elif state.phase == 'arrivals':
                self.command('arrivals')
            elif state.phase == 'result':
                self.command('settle', battle_id=state.battle['id'])
            elif state.phase == 'battle':
                battle = state.battle
                if battle_reinforcements.supporting_side(battle):
                    self.command('battle_decline_support', battle_id=battle['id'])
                    continue
                if battle_placement.pending(battle):
                    with using_backend(self.backends[0]):
                        confirm_default_placement(PlacementCommands(self))
                    continue
                if battle['extended']['duel']:
                    self.command('duel_action', battle_id=battle['id'], move='withdraw')
                    continue
                encounter=battle['extended'].get('siege')
                if encounter:
                    # Advance the real saved soldier encounter before asking
                    # the outer tactical planner for another legal action.
                    # Every command still checkpoints both complete saves/RNG.
                    if encounter['stage']=='formation':
                        self.command('siege_form',battle_id=battle['id'],formation=3)
                    elif encounter['stage']=='orders':
                        self.command('siege_orders',battle_id=battle['id'],orders={
                            kind:'advance'for kind in ('infantry','archer','cavalry','general')})
                    else:self.command('siege_step',battle_id=battle['id'])
                    continue
                own, foe = game._player_sides(state)
                controllable = {unit['id'] for unit in battle[own] if battle_grid.player_controls(state, battle, unit)}
                actors = [u for u in battle[own] if u['troops'] > 0 and u['id'] in controllable
                          and isinstance(u['id'], str) and u['id'].startswith('clerk-')]
                targets = [u for u in battle[foe] if u['troops'] > 0]
                if actors and targets and battle['id'] not in self.staff_battles:
                    from remake.campaign_expansion import TACTICS
                    from remake.tactical_ai import candidates
                    choices = candidates(state, battle, own, foe,
                        game.catalog.map_cities[battle['target']]['terrain'], TACTICS,
                        damage_percent=game.catalog.data['rules']['battle_damage_percent'], depth=0)
                    staff_choices = [row for row in choices if row['actor'] == actors[0]['id']]
                    choice = next((row for row in staff_choices if row['kind'] == 'attack'),
                        next((row for row in staff_choices if row['kind'] == 'move'),
                             dict(kind='wait')))
                    self.tactical_command(battle, choice)
                    if choice['kind'] in {'move', 'attack'}:
                        # Movement now spends real shared AP and participates
                        # in the same battle/save ledger. A weak civil clerk
                        # can legitimately be routed before reaching melee.
                        self.staff_battles.add(battle['id'])
                elif own == 'defenders' and targets:
                    # Defend the historical single-city 184 start instead of
                    # surrendering its only city just to advance the clock.
                    # The actual tactical planner supplies legal ordinary or
                    # stratagem commands, including their normal RNG/counters.
                    from remake.campaign_expansion import TACTICS
                    from remake.difficulty import get_settings
                    from remake.tactical_ai import choose_action
                    choice = choose_action(state, battle, own, foe,
                        game.catalog.map_cities[battle['target']]['terrain'], TACTICS,
                        settings=get_settings(state),
                        damage_percent=game.catalog.data['rules']['battle_damage_percent'],
                        allowed_actors=controllable)
                    self.assertIsNotNone(choice)
                    self.tactical_command(battle, choice)
                else:
                    self.command('retreat', battle_id=battle['id'])
            else:
                self.fail(f'Unhandled natural phase: {state.phase}')
        self.fail('Natural phase flow exceeded the bounded command budget')

    def tactical_command(self, battle, choice):
        kind = choice['kind']
        payload = dict(battle_id=battle['id'])
        if kind == 'wait':
            return self.command('battle_wait', **payload)
        payload['actor'] = choice['actor']
        if kind == 'move':
            return self.command('battle_move', **payload, x=choice['x'], y=choice['y'])
        payload['target'] = choice['target']
        if kind == 'tactic':
            payload['tactic'] = choice['tactic']
        return self.command(kind, **payload)

    def replay(self, filename, faction, turns, *, backends=('rust',), staff=False, seed=2026,
               legacy_economy=False):
        self.backends, self.games = backends, []
        started = time.monotonic()
        self.render_checkpoints, self.previous_encounters = set(), {}
        self.encounter_serial, self.restore_counts = Counter(), Counter()
        self.phases, self.commands = Counter(), Counter()
        self.player_reports, self.ai_reports, self.ai_work, self.convoy_reports = set(), set(), set(), set()
        self.generated, self.staff_attack_sent, self.staff_battles = None, False, set()
        data = json.loads((ROOT / 'game/data/campaigns' / filename).read_text())
        data['facility_ai_default'] = False
        # This office-only seeded persuasion/reappointment regression keeps
        # current development state/income and battle provisions. Only the new
        # competing AI action policy is disabled, as facility visits are above.
        data['city_development_rules'] = dict(data.get('city_development_rules', {}), ai_enabled=False)
        data['equipment_rules']['combat_enabled'] = False
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / filename
            path.write_text(json.dumps(data, ensure_ascii=False))
            catalog = Catalog(path)
        original_catalog = digest(catalog.data)
        for backend in backends:
            game = HeadlessCampaign(catalog)
            with using_backend(backend):
                game.command('new', dict(faction=faction, seed=seed), 0)
                if legacy_economy:
                    from remake import economy_rules, grain_market, logistics_rules, logistics_strategy
                    saved = game.export_save()
                    saved['state']['extension'].pop(economy_rules.FIELD)
                    saved['state']['extension'].pop(grain_market.FIELD)
                    saved['state']['extension'].pop(logistics_rules.FIELD)
                    saved['state']['extension'].pop(logistics_strategy.FIELD)
                    saved['checksum'] = digest({key: value for key, value in saved.items() if key != 'checksum'})
                    game = HeadlessCampaign(catalog)
                    game.load_save(saved, 0)
            self.games.append(game)
        self.checkpoint()
        self.configure()
        if filename == '184-02.json':
            # The legacy economy replay uses a public departure to exercise
            # automatic replacement across Python/Rust and JSON restores.
            self.reinforce_184_guards()
            officers = [951]
            if legacy_economy:
                self.command('set_domestic', faction=faction, military='auto')
                officers.append(self.original_military)
            state = self.command('depart', source='yan', target='fanyang', officers=officers, route_mode='land')
            if legacy_economy:
                replacement = domestic.appointments(state, faction)['military']
                self.assertIsNotNone(replacement)
                self.assertNotIn(replacement, officers)
                reappointed_turn = state.turn
        if staff:
            # Nanyang's earlier offer is displaced by the ten-person realm pool.
            # Yingchuan retains an actual opening candidate near the front.
            site = 'yingchuan'
            candidate = self.games[0].state.extension['civil_staff']['cities'][site]['candidate']
            self.assertIsNotNone(candidate)
            self.generated = candidate['id']
            self.command('hire_staff', city=site, candidate=self.generated)
            self.command('allocate', city=site, officer=self.generated, troops=999)
        initial_turn = self.games[0].state.turn
        for _ in range(turns):
            self.resolve_phases()
            self.assertEqual(self.games[0].state.phase, 'city', 'Faction ended before the replay budget')
            if filename == '184-02.json':
                self.reinforce_184_guards()
            if self.games[0].state.turn > initial_turn:
                self.generated_maneuver()
            prior = self.games[0].state.turn
            self.command('end_turn')
            self.resolve_phases()
            self.assertEqual(self.games[0].state.turn, prior + 1)
        final = self.games[0].state
        self.assertEqual(final.turn, initial_turn + turns)
        self.assertEqual(final.completed_ai_turns, list(range(initial_turn, final.turn)))
        self.assertGreater(self.phases['ai'], 0)
        self.assertTrue(self.ai_work, 'Real AI factions must execute the shared office service')
        self.assertTrue(self.ai_reports, 'Real AI must produce an actual paid or personnel action')
        self.assertTrue(any(kind == 'recruit' for _, _, kind in self.player_reports))
        self.assertGreater(final.soldiers['recruited'], 0)
        if self.transport_source:
            self.assertTrue(any(source == self.transport_source and kind == 'transport_departed'
                for _, source, _, kind in self.convoy_reports))
            self.assertTrue(any(source == self.transport_source
                and kind in {'transport_arrived', 'transport_returned'}
                for _, source, _, kind in self.convoy_reports))
        if staff:
            self.assertTrue(self.staff_attack_sent)
            self.assertTrue(self.staff_battles, 'A generated officer must enter and act in a real arrival battle')
            receipts = [row['details']['experience'] for row in final.extension['events']['items']
                        if row['kind'] == 'battle_result' and row['details']['battle_id'] in self.staff_battles]
            self.assertEqual({receipt['battle_id'] for receipt in receipts}, self.staff_battles)
            expected = sum(receipt['applied'].get(self.generated, 0) for receipt in receipts)
            self.assertEqual(final.officers[self.generated].experience, 50 * expected)
            self.assertNotIn(self.generated, catalog.by_id)
            self.assertEqual(len(catalog.definitions), 1083)
        if filename == '184-02.json' and legacy_economy:
            self.assertTrue(any(kind == 'allocation' and turn >= reappointed_turn
                                for turn, _, kind in self.player_reports),
                            'The replacement official must resume actual local reserve allocation')
        self.assertEqual(digest(catalog.data), original_catalog, 'Replay mutated the real catalog')
        self.assertEqual(dict(self.restore_counts), {backend: sum(self.commands.values()) + 1 for backend in backends})
        print(json.dumps(dict(scenario=filename, elapsed_seconds=round(time.monotonic()-started, 3),
            commands=dict(self.commands), actual_json_restores=dict(self.restore_counts),
            full_view_checkpoints=len(self.render_checkpoints),
            economy_rules_version=1 if legacy_economy else 2,
            final_save_sha256=self.games[0].export_save()['checksum'],
            final_rng=vars(self.games[0].state.rng)), ensure_ascii=False), flush=True)

    def test_184_liu_yan_six_turns_are_identical_in_python_and_rust(self):
        with patch('remake.strategic_ai.leading_faction_cities', return_value={}):
            self.replay('184-02.json', 'liu_yan', 6, backends=('python', 'rust'))

    def test_184_historical_save_preserves_departure_reappointment_and_allocation(self):
        with patch('remake.strategic_ai.leading_faction_cities', return_value={}):
            self.replay('184-02.json', 'liu_yan', 9, backends=('python', 'rust'),
                        legacy_economy=True, seed=2027)

    def test_217_wei_six_turns_staff_arrival_combat_and_real_convoys(self):
        self.replay('217-07.json', 'wei', 6, staff=True)

    def test_263_shu_six_turns_offices_ai_and_frontline_transport(self):
        self.replay('263-05.json', 'shu', 6)


if __name__ == '__main__':
    unittest.main()
