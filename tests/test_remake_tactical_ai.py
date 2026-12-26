"""Real battle effects are shared; tactical evaluation never samples the RNG."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake.battle_command import Panel
from remake.campaign import Campaign, SeedRng
from remake.campaign_expansion import TACTICS
from remake.difficulty import get_settings
from remake.tactical_ai import candidates, choose_action, legal_tactics, expected_attack
from campaign_fixtures import arrange_contact, arrange_tactic, controlled_catalog


def battle(terrain='plain', *, three_enemies=True, player='shu', seed=2026, tactical=True, spell=None):
    """Controlled identities/rosters; not a claim about historical deployment."""
    game=Campaign(controlled_catalog());game.state=game._new(player,seed)
    state=game.state;source=state.cities['xiangyang'];target=state.cities['nanyang']
    actor=439 if spell is not None else 146
    if spell is not None:
        state.officers[actor].experience=10000  # Real Zhuge Liang, original menu tier6.
        state.officers[actor].tier=6
    if three_enemies:
        # Move two non-rulers within this fixture to exercise area/chain limits.
        ids=[i for i in source.roster.officer_ids if i not in (actor,state.extension['leaders']['shu'])]
        for ident in ids:
            source.roster.officer_ids.remove(ident);target.roster.officer_ids.append(ident)
            state.officers[ident].faction_id=target.owner
    game.catalog.map_cities[target.id]['terrain']=terrain
    game._start_expanded_battle(state,source,target,[actor])
    if tactical:
        if spell is None:arrange_contact(game)
        else:arrange_tactic(game,spell)
    else:
        # Frozen arithmetic/old-effect oracle only. This is never used by
        # playable command integration or the spatial battle release gates.
        state.battle['extended'].pop('tactical')
    return game


def kernel_battle(*args, **kwargs):
    """Explicit legacy numerical kernel, not a playable battle fixture."""
    return battle(*args, **kwargs, tactical=False)


def actors(game,own='attackers'):
    b=game.state.battle;foe='defenders' if own=='attackers' else 'attackers'
    return b,b[own][0],b[foe][0],own,foe


def successful_rng(state):
    # A controlled seed with a first roll below the lowest actual 5% success
    # bound; execution still uses the real generator and all real damage draws.
    seed=next(i for i in range(1,10000) if SeedRng(i).next()%100<5)
    state.rng=SeedRng(seed)


class TacticalAiTests(unittest.TestCase):
    def test_rust_and_python_return_the_same_ordered_candidates(self):
        from remake.march_core import enabled, using_backend
        with using_backend('auto'):
            if not enabled():
                self.skipTest('Build the native march core to compare tactical candidates')
        for grid in (False, True):
            game = battle(tactical=grid)
            state, field = game.state, game.state.battle
            own, foe = game._player_sides(state)
            actor = field[own][0]
            support = field['extended']['support'][str(actor['id'])]
            support.update(morale=51, garrison_spirit=74)
            for guarded, stunned in ((0,0),(1,0),(0,1)):
                field['extended']['support'][str(field[foe][0]['id'])]['guard'] = guarded
                support['stunned'] = stunned
                original = game.to_dict()
                options = dict(game=game, depth=2, allowed_actors={actor['id']})
                with using_backend('python'):
                    expected = candidates(state, field, own, foe, 'plain', TACTICS, **options)
                with using_backend('rust'):
                    actual = candidates(state, field, own, foe, 'plain', TACTICS, **options)
                self.assertEqual(actual, expected)
                self.assertEqual(game.to_dict(), original)


    def test_morale_prediction_matches_actual_all_damage_spreads(self):
        game=kernel_battle(three_enemies=False)
        state=game.state;b,a,t,_,_=actors(game)
        # The reviewed matchup is Guan Yu (94) vs Xiahou Dun (89).
        self.assertEqual([state.officers[u['id']].profile.leadership for u in (a,t)], [94,89])
        for troops in (1,25,999):
            t['troops']=troops
            for morale in (0,50,70,100):
                b['extended']['support'][str(a['id'])]['morale']=morale
                for guard in (0,2):
                    b['extended']['support'][str(t['id'])]['guard']=guard
                    actual=[]
                    for spread in range(21):
                        with patch.object(SeedRng,'next',return_value=spread):
                            amount=game._damage(state,a,t)
                        actual.append(max(1,amount//2) if guard else amount)
                    self.assertEqual(expected_attack(b,a,t,game.catalog.data['rules']['battle_damage_percent'],
                                                     command=(Panel(94), Panel(89))),sum(actual)/21)

    def test_every_tactic_is_a_legal_scored_candidate_on_its_terrain(self):
        found=set()
        for terrain in ('plain','mountain','water'):
            game=kernel_battle(terrain);state=game.state;b,a,t,own,foe=actors(game)
            # This all16-effects fixture needs a genuinely susceptible target.
            # Loyal71+ remains legal for the player but is not an AI candidate;
            # that exact paid/no-RNG failure has dedicated campaign coverage.
            for enemy in b[foe]:
                if enemy['id'] not in state.extension['leaders'].values():
                    state.officers[enemy['id']].loyalty=30
            before=game.to_dict()
            rows=candidates(state,b,own,foe,terrain,TACTICS,depth=2)
            tids={r['tactic'] for r in rows if r['kind']=='tactic'};found|=tids
            self.assertEqual(tids,{tid for enemy in b[foe] for tid in legal_tactics(state,b,a,enemy,own,foe,terrain,TACTICS)})
            self.assertEqual(game.to_dict(),before)
            for row in rows:
                self.assertIn(row['actor'],{u['id'] for u in b[own]})
                self.assertIn(row['target'],{u['id'] for u in b[foe] if u['troops']>0})
        self.assertEqual(found,set(range(16)))

    def test_all16_candidates_execute_the_actual_player_effects(self):
        for tid,(_,cost,effect,_) in enumerate(TACTICS):
            terrain='water' if effect in {'water','chain','flood'} else 'mountain' if effect=='rock' else 'plain'
            for own in ('attackers','defenders'):
                with self.subTest(tactic=tid,side=own):
                    game=kernel_battle(terrain);state=game.state;b,a,t,own,foe=actors(game,own)
                    if effect=='surrender':
                        t=next(unit for unit in b[foe] if unit['id'] not in state.extension['leaders'].values())
                        state.officers[t['id']].loyalty=30
                    # Every actor has at least 100 troops in the controlled
                    # roster. Low health isolates trap/rock's routed-HP effect.
                    if effect in {'trap','rock'}:b['extended']['support'][str(t['id'])]['health']=2
                    successful_rng(state)
                    before=deepcopy(b);grain={key:c.grain for key,c in state.cities.items()}
                    row=next(r for r in candidates(state,b,own,foe,terrain,TACTICS,depth=2,responding=True)
                             if r['kind']=='tactic' and r['tactic']==tid and r['actor']==a['id'] and r['target']==t['id'])
                    self.assertTrue(game._perform_battle_action(state,row,own,foe,finish=False))
                    self.assertEqual(b['extended']['support'][str(a['id'])]['energy'],18-cost)
                    self.assertEqual(b['used'],[],'Counter/shared execution does not spend another player action')
                    if effect=='ambush':self.assertEqual(b['extended']['ambush'],{'actor':a['id']})
                    elif effect=='guard':self.assertEqual(b['extended']['support'][str(a['id'])]['guard'],2)
                    elif effect in {'confuse','chain'}:
                        count=sum(s['stunned'] for key,s in b['extended']['support'].items() if int(key) in {u['id'] for u in b[foe]})
                        self.assertEqual(count,min(len(b[foe]),1 if effect=='confuse' else 3))
                    elif effect=='supply':
                        self.assertEqual({key:c.grain for key,c in state.cities.items()},grain)
                        current=b['extended']['supply']['sides'];previous=before['extended']['supply']['sides']
                        self.assertLess(current[foe]['remaining'],previous[foe]['remaining'])
                        self.assertEqual(current[own],previous[own])
                        self.assertEqual(current[foe]['journal'][-1]['kind'],'fire')
                    elif effect=='surrender':
                        self.assertIn(t,b[own]);self.assertNotIn(t,b[foe])
                        self.assertEqual(t['troops'],next(unit['troops'] for unit in before[foe] if unit['id']==t['id']))
                        self.assertIn(str(t['id']),b['extended']['defections'])
                    else:self.assertLess(sum(u['troops'] for u in b[foe]),sum(u['troops'] for u in before[foe]))
                    if effect in {'trap','rock'}:self.assertEqual(t['troops'],0)
                    self.assertEqual(state.rng.draws,0 if effect in {'ambush','guard'} else 1+(1 if effect=='supply' else 0 if effect in {'confuse','chain','surrender'} else min(len(b[foe]),3 if effect=='area' else 2 if effect=='crossbow' else 20 if effect in {'flood','inferno'} else 1)))

    def test_candidate_evaluation_never_calls_rng_or_changes_inputs(self):
        game=kernel_battle('water');state=game.state;b=state.battle;before=game.to_dict()
        with patch.object(SeedRng,'next',side_effect=AssertionError('RNG lookahead')):
            for own,foe in (('attackers','defenders'),('defenders','attackers')):
                for level in ('easy','normal','hard'):
                    state.extension['difficulty']=level
                    first=choose_action(state,b,own,foe,'water',TACTICS,settings=get_settings(state),responding=True)
                    self.assertEqual(first,choose_action(state,b,own,foe,'water',TACTICS,settings=get_settings(state),responding=True))
        state.extension['difficulty']=before['extension']['difficulty']
        self.assertEqual(game.to_dict(),before)

    def test_terrain_energy_stun_used_and_zero_troops_are_hard_bounds(self):
        game=kernel_battle('plain');state=game.state;b,a,t,own,foe=actors(game)
        self.assertFalse({4,9,10,12}&set(legal_tactics(state,b,a,t,own,foe,'plain',TACTICS)))
        support=b['extended']['support'][str(a['id'])];support['energy']=0
        self.assertEqual(legal_tactics(state,b,a,t,own,foe,'plain',TACTICS),[])
        support['energy']=18;support['stunned']=1
        choice=choose_action(state,b,own,foe,'plain',TACTICS)
        self.assertEqual(choice['kind'],'attack')
        draws=state.rng.draws;game._perform_battle_action(state,choice,own,foe,finish=False)
        self.assertEqual(state.rng.draws,draws);self.assertEqual(support['stunned'],0)
        b['used']=[a['id']];self.assertIsNone(choose_action(state,b,own,foe,'plain',TACTICS))
        self.assertIsNotNone(choose_action(state,b,own,foe,'plain',TACTICS,responding=True))
        b['extended']['duel']={'actor':a['id'],'target':t['id']}
        self.assertIsNone(choose_action(state,b,own,foe,'plain',TACTICS,responding=True))
        b['extended']['duel']=None
        a['troops']=0;self.assertEqual(candidates(state,b,own,foe,'plain',TACTICS,responding=True),[])

    def test_ambush_minimum_single_slot_and_side_ownership(self):
        for owner in ('attackers','defenders'):
            game=kernel_battle();state=game.state;b,a,t,own,foe=actors(game,owner)
            a['troops']=99;self.assertNotIn(11,legal_tactics(state,b,a,t,own,foe,'plain',TACTICS));a['troops']=100
            game._execute_tactic(state,a,t,own,foe,11,finish=False)
            self.assertNotIn(11,legal_tactics(state,b,a,t,own,foe,'plain',TACTICS))
            before=a['troops'];game._trigger_ambush(state,a,own)
            self.assertEqual(a['troops'],before);self.assertIsNotNone(b['extended']['ambush'])
            before=t['troops'];game._trigger_ambush(state,t,foe)
            expected=min(before,max(1,state.officers[a['id']].profile.intellect*2))
            self.assertEqual(t['troops'],before-expected);self.assertIsNone(b['extended']['ambush'])
            game._trigger_ambush(state,t,foe);self.assertEqual(t['troops'],before-expected,'One ambush never fires twice')

    def test_guard_supply_and_surrender_scoring_uses_current_state(self):
        game=kernel_battle();state=game.state;b,a,t,own,foe=actors(game)
        def score(tid):return next(r['score'] for r in candidates(state,b,own,foe,'plain',TACTICS,depth=2) if r['actor']==a['id'] and r['target']==t['id'] and r['tactic']==tid)
        normal=score(15);b['extended']['support'][str(a['id'])]['guard']=2
        self.assertLess(score(15),normal)
        fire=score(5);state.cities[b['target']].grain=0
        self.assertEqual(score(5),fire,'Warehouse stock is not the carried-ration target')
        from remake import battle_supply
        battle_supply.destroy(state,b,foe,battle_supply.available(state,b,foe))
        self.assertLess(score(5),0)
        t['troops']=0;self.assertNotIn(t['id'],{r['target'] for r in candidates(state,b,own,foe,'plain',TACTICS)})
        self.assertGreater(expected_attack(b,a,b[foe][1]),0)

    def test_counter_is_one_shared_action_and_seeded_execution_repeats(self):
        left=kernel_battle('mountain');right=kernel_battle('mountain')
        for game in (left,right):
            state=game.state;b,a,_,_,_=actors(game);draws=state.rng.draws
            choice=choose_action(state,b,'defenders','attackers','mountain',TACTICS,settings=get_settings(state),responding=True)
            enemy=next(u for u in b['defenders']if u['id']==choice['actor'])
            energy=b['extended']['support'][str(enemy['id'])]['energy']
            game._counter(state,'defenders',a)
            self.assertEqual(b['used'],[])
            if choice['kind']=='tactic':self.assertEqual(b['extended']['support'][str(enemy['id'])]['energy'],energy-TACTICS[choice['tactic']][1])
            self.assertGreater(state.rng.draws,draws)
        self.assertEqual(left.to_dict(),right.to_dict())

    def test_failed_tactic_costs_one_roll_and_emits_stable_person_ids(self):
        game=battle();state=game.state;b,a,t,own,foe=actors(game)
        points=b['extended']['tactical']['points'][own]
        state.rng=SeedRng(next(i for i in range(1,10000) if SeedRng(i).next()%100>=95))
        troops=[u['troops']for u in b[foe]]
        game._execute_tactic(state,a,t,own,foe,0,finish=False)
        self.assertEqual(state.rng.draws,1);self.assertEqual([u['troops']for u in b[foe]],troops)
        self.assertEqual(b['extended']['support'][str(a['id'])]['energy'],18)
        self.assertEqual(b['extended']['tactical']['points'][own],points-TACTICS[0][1])
        event=state.extension['events']['items'][-1]
        self.assertEqual(event['details'],{'tactic':0,'success':False})
        self.assertEqual(event['person_ids'],[state.officers[a['id']].person_id,state.officers[t['id']].person_id])
        self.assertEqual(set(event['factions']),{'shu','wei'})
        game.validate(state)

    def test_stunned_counter_spends_only_one_skip_without_drawing_rng(self):
        game=kernel_battle();state=game.state;b,a,_,_,_=actors(game)
        for enemy in b['defenders']:b['extended']['support'][str(enemy['id'])]['stunned']=1
        before=deepcopy(b);draws=state.rng.draws
        game._counter(state,'defenders',a)
        self.assertEqual(state.rng.draws,draws)
        self.assertEqual(sum(s['stunned']for s in b['extended']['support'].values()),len(b['defenders'])-1)
        self.assertEqual(b['used'],[])
        self.assertEqual([u['troops']for u in b['attackers']+b['defenders']],
                         [u['troops']for u in before['attackers']+before['defenders']])

    def test_real_player_action_roundtrip_keeps_counter_and_rng_deterministic(self):
        game=battle('mountain');game.validate(game.state)
        restored=Campaign(game.catalog);restored.load_save(game.export_save(),0)
        for current in (game,restored):
            b,a,t,_,_=actors(current)
            current.command('attack',{'battle_id':b['id'],'actor':a['id'],'target':t['id']},current.revision)
            current.validate(current.state)
        self.assertEqual(game.to_dict(),restored.to_dict())

    def test_ai_versus_ai_uses_both_sides_shared_effects_and_conserves_soldiers(self):
        # A successful opening surrender can legally end this one-unit fight
        # before the defenders act. Select a real RNG seed whose first roll
        # fails even the 80% surrender cap, so this fixture exercises both sides.
        seed=next(i for i in range(1,10000) if SeedRng(i).next()%100>=80)
        states=[]
        for _ in range(2):
            game=battle('mountain',three_enemies=False,player='wu',seed=seed);state=game.state
            # A balanced full-strength controlled deployment exercises both
            # soldier sides before a small early force can be wiped out.
            for side in ('attackers','defenders'):
                for unit in state.battle[side]:
                    extra=1000-unit['troops'];unit['troops']=unit['start']=1000
                    state.officers[unit['id']].troops=1000
                    state.soldiers['recruited']+=extra
            from remake import battle_experience, battle_supply, siege
            battle_experience.initialize(state.battle)
            # Load provisions for the resized fixture using the ordinary service.
            previous = state.battle['extended'].pop('supply')
            for side in previous['sides'].values():
                state.cities[side['origin']].grain += side['loaded']
            battle_supply.initialize(state, state.battle)
            with patch.object(game,'_perform_battle_action',wraps=game._perform_battle_action) as execute, \
                    patch.object(siege,'_hit',wraps=siege._hit) as hit:
                game._resolve_ai_battle(state)
                self.assertLessEqual(execute.call_count,8000)
                # A contact reply can decide the fight before the defender's
                # whole-side policy phase. Observe the actual two-sided hit
                # service without requiring an extra free policy action.
                self.assertEqual({call.args[3]['side'] for call in hit.call_args_list},{'attackers','defenders'})
                self.assertTrue(any(call.args[1]['kind']=='tactic'for call in execute.call_args_list))
            self.assertIsNone(state.battle);self.assertEqual(len(state.settled_battles),1)
            game.validate(state)
            actual=sum(c.reserves for c in state.cities.values())+sum(o.troops for o in state.officers.values())
            self.assertEqual(actual+state.soldiers['lost'],state.soldiers['initial']+state.soldiers['recruited'])
            states.append(game.to_dict())
        self.assertEqual(states[0],states[1])

    def test_easy_policy_remains_ordinary_without_stat_or_resource_bonuses(self):
        game=kernel_battle('water');state=game.state;b=state.battle;state.extension['difficulty']='easy';before=game.to_dict()
        self.assertEqual(choose_action(state,b,'defenders','attackers','water',TACTICS,settings=get_settings(state),responding=True)['kind'],'attack')
        self.assertEqual(game.to_dict(),before)

    def test_autoresolve_nonprogress_rejects_at_bound_without_invented_losses(self):
        game=battle(three_enemies=False,player='wu');state=game.state
        before=game.to_dict()
        from remake.errors import GameError
        with patch.object(game,'_perform_battle_action',return_value=True) as execute:
            with self.assertRaisesRegex(GameError,'合法行動上限'):
                game._resolve_ai_battle(state)
            self.assertEqual(execute.call_count,8000)
        self.assertEqual(game.to_dict(),before)
        self.assertEqual(state.settled_battles,[])
        game.validate(state)


if __name__=='__main__':unittest.main()
