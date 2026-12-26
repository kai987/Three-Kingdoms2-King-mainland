"""Map 5.49. Isolate command, martial prowess and the local governor."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_remake_battle_siege as fort
import test_remake_domestic as towns
import test_remake_soldier_rules as soldiers
from test_remake_tactical_ai import actors, battle
from remake import battle_command as command, battle_grid, battle_works, domestic, siege, treasures
from remake import march_core, tactical_ai
from remake.campaign import Campaign, SeedRng, digest
from remake.campaign_expansion import TACTICS
from remake.errors import GameError


def adjust(person, lead, martial=None):
    profile = person.profile
    # Use a synthetic, unreviewed leadership value for the independent spread.
    basis = dict(profile.basis)
    basis['review_547'] = {k:v for k,v in profile.reviewed.items() if k != 'leadership'}
    person.profile = replace(profile, basis=basis, source_stats=dict(profile.source_stats, leadership=lead),
                             martial_strength=martial or profile.martial_strength)


def signed(data):
    data['checksum'] = digest({key: value for key, value in data.items() if key != 'checksum'})
    return data


class BattleCommandTests(unittest.TestCase):
    def test_all_pairs_one_rounding_and_absolute_panel_scale(self):
        self.assertEqual(command.rating(SimpleNamespace(profile=SimpleNamespace())), 50)
        self.assertEqual([command.scale(i) for i in range(10,101,10)], list(range(760,1301,60)))
        for i in range(1,101):
            for j in range(1,101):
                a, d = 700 + 6*i, 700 + 6*j
                expected = (2 * 241 * a + d) // (2 * d)
                self.assertEqual(command.losses(241, (command.Panel(i), command.Panel(j))), expected)

    def test_actual_infantry_field_siege_and_personal_contact(self):
        for field in (True, False):
            game, _ = soldiers.IndividualSoldierCommandTests().start(field=field)
            state = game.state
            b, a, t, _, _ = actors(game)
            row = b['extended']['siege']
            initial = deepcopy(state)
            costs = battle_grid.movement_costs(state, a)
            for i, j in ((50,50), (60,50), (100,50), (50,100), (1,100)):
                state = deepcopy(initial)
                row = state.battle['extended']['siege']
                adjust(state.officers[a['id']], i)
                adjust(state.officers[t['id']], j)
                self.assertEqual(battle_grid.movement_costs(state, a), costs)
                pieces = {p['id']: p for p in row['units']}
                enemy = pieces['d1']
                enemy['kind'] = 'infantry'
                row['attack_bases'] = {side:siege.attack_base(siege._main(state.battle,row,side)['martial'],3)
                                       for side in siege.SIDES}
                before = enemy['troops']
                rng = state.rng.draws
                siege._hit(game,state,row,pieces['a1'],enemy)
                # The common proficiency band and roll 3 give exactly 50 here.
                expected = int(50 * (700 + 6*i) / (700 + 6*j) + .5)
                self.assertEqual(before - enemy['troops'], expected)
                siege._hit(game,state,row,pieces['a0'],pieces['d0'])
                if i == j:
                    health = pieces['d0']['health']
                self.assertEqual(pieces['d0']['health'], health)
                self.assertEqual(state.rng.draws, rng)

    def test_panel_governor_and_committed_turn_read_once(self):
        game, key, *_ = fort.SiegePresentationTests().start()
        game.command('siege_form',dict(battle_id=key,formation=3),game.revision)
        state = game.state
        b, a, t, _, _ = actors(game)
        row = b['extended']['siege']
        before = game.export_save()
        first = game.view()['catalog']['battle_tactical']['command_panels']
        self.assertEqual(first['146'], dict(leadership=94,power=1264,counter=1000))
        self.assertEqual(first['123'], dict(leadership=89,power=1234,counter=1117,
                                            governor=123,resistance=1234))
        self.assertEqual(game.export_save(),before)
        game.command('siege_orders', dict(battle_id=key, piece_orders=dict(row['piece_orders']['attackers'])),game.revision)
        revision = game.revision
        with patch.object(siege, 'contact_panels', wraps=siege.contact_panels) as panels:
            game.command('siege_step', dict(battle_id=key), revision)
            self.assertEqual(panels.call_count, 2)  # turn + view
        saved = game.export_save()
        with self.assertRaises(GameError):
            game.command('siege_step', dict(battle_id=key), revision)
        self.assertEqual(game.export_save(),saved)
        other = Campaign(game.catalog)
        other.load_save(saved,0)
        self.assertEqual(other.export_save(), saved)

    def test_governor_counter_and_fractional_wear_only_at_home(self):
        game, _ = soldiers.IndividualSoldierCommandTests().start()
        state = game.state
        b, a, t, _, _ = actors(game)
        row = b['extended']['siege']
        # An independent incumbent isolates the office from the field leader.
        governor = 439
        post = state.extension['treasury']['cities'][b['target']]
        post.update(governor=governor, governor_mode='manual')
        hits = []
        gate = dict(gate=30, opened=False, fort='defenders', engine='stone', moat=False, defence='hold')
        for level, counter, left in [(50,1000,18), (100,1150,21), (1,853,14)]:
            adjust(state.officers[governor],level)
            panels = siege.contact_panels(state,b,row)
            self.assertEqual(panels[t['id']].counter, counter)
            self.assertEqual(panels[a['id']].counter,1000)
            self.assertEqual(siege.contact_panels(state,b,dict(row,fort=None))[t['id']].counter,1000)
            # Isolate the fort counter from the commander's own leadership.
            adjust(state.officers[a['id']], 50)
            clone = deepcopy(state)
            army = clone.battle['extended']['siege']
            army.pop('works', None)
            pieces = {p['id']: p for p in army['units']}
            siege._hit(game, clone, army, pieces['d1'], pieces['a1'], ranged=True)
            hits.append(100 - pieces['a1']['troops'])
            for attacker in (10,100):
                adjust(state.officers[a['id']],attacker)
                row['works'] = dict(gate)
                for _ in range(4):
                    battle_works.advance(state,b,row)
                self.assertEqual(row['works']['gate'],left)
        self.assertLess(hits[2], hits[0])
        self.assertLess(hits[0], hits[1])
        row['works'] = dict(gate,fort='attackers')
        battle_works.advance(state,b,row)
        self.assertEqual(row['works']['gate'],27)

    def test_forecast_batch_fresh_ratings_and_native_parity(self):
        game = battle(three_enemies=False)
        b,a,t,own,foe = actors(game)
        state = game.state
        def options(backend):
            with march_core.using_backend(backend), patch.object(command,'rating', wraps=command.rating) as reads:
                result = tactical_ai.candidates(state,b,own,foe,'plain',TACTICS)
                self.assertEqual(reads.call_count,2)
                return result
        rng = state.rng.draws
        scores = []
        for lead in (1,50,100):
            adjust(state.officers[a['id']],lead)
            result = options('python')
            if march_core.enabled():
                self.assertEqual(result, options('rust'))
            scores.append(next(c['score'] for c in result if c['kind']=='attack'))
        self.assertLess(scores[0], scores[1])
        self.assertLess(scores[1], scores[2])
        self.assertEqual(state.rng.draws,rng)

    def test_direct_tactic_and_ship_resolution(self):
        hits = []
        for lead, martial in ((1,50),(100,50),(100,100)):
            game = battle(spell=0, three_enemies=False)
            b,a,t,own,foe = actors(game)
            officer = game.state.officers[a['id']]
            adjust(officer,lead,martial)
            before = t['troops']
            with patch.object(SeedRng,'next',side_effect=[0,8]) as rolls:
                game._execute_tactic(game.state,a,t,own,foe,0,finish=False)
                self.assertEqual(rolls.call_count,2)
            hits.append(before-t['troops'])
            self.assertEqual(hits[-1], (6*martial+4*officer.profile.intellect)//5 + 8)
            adjust(game.state.officers[t['id']],50)
            self.assertEqual(command.wins_at_sea(game.state,dict(captain=a['id']),dict(captain=t['id']),9,10),
                             lead==100)
        self.assertEqual(hits[0], hits[1])
        self.assertEqual(hits[2]-hits[1],60)

    def test_training_two_caps_payment_once_and_recruitment(self):
        fixture = towns.DomesticTests()
        game = fixture.game()
        _, ident = fixture.appoint(game,dict(training_enabled=True,reserve_target=3000,
                                              gold_floor=0, grain_floor=0))
        s = game.state
        key = 'xiangyang'
        trainer = s.officers[ident]
        original = trainer.profile
        dev = s.extension['city_development']['cities'][key]
        row = s.extension['domestic']['cities'][key]
        dev['garrison_spirit'] = 90
        quotes = []
        recruits = []
        for i, m in ((1,50),(100,50),(100,100)):
            adjust(trainer,i,m)
            q = domestic.training_preview(game,s,key)
            quotes.append((q['gain'],q['spirit_gain']))
            recruits.append(domestic.recruitment_preview(game,s,key))
        self.assertEqual(quotes, [(2,2),(5,5),(6,6)])
        self.assertEqual(recruits[0],recruits[1])
        self.assertLess(recruits[1]['soldiers'],recruits[2]['soldiers'])
        trainer.profile = original
        row['morale'] = 100
        dev['garrison_spirit'] = 98
        self.assertEqual(domestic.training_preview(game,s,key)['spirit_gain'],2)
        domestic.finish_faction_turn(game,s,'shu')
        self.assertEqual(dev['garrison_spirit'],100)
        self.assertEqual(domestic.training_preview(game,s,key),dict(gain=0,gold=0,grain=0))
        saved = game.export_save()
        domestic.finish_faction_turn(game,s,'shu')
        self.assertEqual(game.export_save(),saved)
        restored = Campaign(game.catalog)
        restored.load_save(saved,0)
        self.assertEqual(restored.export_save(),saved)

    def test_prior_appointments_strict_validation_manual_and_auto(self):
        game = towns.DomesticTests().game()
        state = game.state
        city = state.cities['xiangyang']
        for manual in (False,True):
            data = game.export_save()
            pool = data['state']['extension']['treasury']
            pool['schema'] = treasures.PREVIOUS_SCHEMA
            for key, row in pool['cities'].items():
                if row['governor_mode']=='auto':
                    row['governor'] = treasures._governor(game,state,state.cities[key],previous=True)
            row = pool['cities'][city.id]
            self.assertEqual(row['governor'],439)
            if manual:
                row['governor_mode']='manual'
            restored = Campaign(game.catalog)
            restored.load_save(signed(data),0)
            post = restored.state.extension['treasury']['cities'][city.id]
            self.assertEqual(post['governor'],439 if manual else 146)
            self.assertEqual(post['governor_mode'],'manual' if manual else 'auto')
            row['governor_mode']='auto'
            row['governor']=146  # Valid now but invalid at the old schema.
            with self.assertRaises(GameError):
                restored.load_save(signed(data),restored.revision)
