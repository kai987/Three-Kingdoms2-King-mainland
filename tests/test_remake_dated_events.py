"""Once-only uprisings, non-coercion, exact monthly death and save receipts."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'source'),str(ROOT/'tests')]
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError
from remake import dated_events
from campaign_fixtures import record_garrison_charges
from campaign_dated_fixtures import dated_catalog, SONG, BIAN, BEIGONG, LI, HAN


class Headless(Campaign):
    def view(self):
        return dict(revision=self.revision)


def step(game):
    prior=game.state.turn
    game.command('end_turn',{},game.revision)
    game.command('ai',dict(turn=prior),game.revision)


class HefeiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/200-01.json')

    def setUp(self):
        self.game = Headless(self.catalog)
        self.game.command('new', dict(faction='wei', seed=2026), 0)
        self.state = self.game.state
        self.source = self.state.cities['runan']
        self.target = self.state.cities['hefei']
        self.person = self.catalog.ids[dated_events.LIU_FU]
        self.ledger = self.state.extension['dated_events']

    def test_october_posting_once_without_extra_troops_or_draws(self):
        from remake import historical_campaigns, treasures
        state, game = self.state, self.game
        officer = state.officers[self.person]
        troops = self.source.reserves + officer.troops
        target = self.target.reserves
        draws = state.rng.draws
        for m in range(1, 10):
            state.month = m
            dated_events.process(game, state)
            self.assertNotIn('hefei', self.ledger)
            if m == 4:
                from remake import history_arc
                scene = next(s for s in history_arc._due(game, state) if s.key=='sunce')
                history_arc._resolve(game, state, scene, history_arc._options(game, state, scene))
                self.assertFalse(state.officers[556].alive)
            self.assertIn('hefei', historical_campaigns.reserved_sortie_targets(game,state,'wu'))
            self.assertEqual(self.target.owner, 'wu' if m<4 else 'neutral')
        state.month, state.turn = 10, 28
        with patch.object(dated_events, '_hefei_posting', wraps=dated_events._hefei_posting) as appoint:
            dated_events.process(game, state)
            dated_events.process(game, state)
            appoint.assert_called_once()
        self.assertEqual(self.ledger['hefei'], 'established')
        self.assertEqual(self.target.owner, 'wei')
        self.assertEqual(self.target.roster.officer_ids, [self.person])
        self.assertNotIn(self.person, self.source.roster.officer_ids)
        self.assertEqual(self.source.reserves, troops)
        self.assertEqual((self.target.reserves, officer.troops, state.rng.draws), (target,0,draws))
        self.assertNotIn('hefei', historical_campaigns.reserved_sortie_targets(game,state,'wu'))
        treasures.synchronize(game,state)
        self.assertEqual(state.extension['treasury']['cities']['hefei']['governor'], self.person)
        dated_events.validate_state(game,state)
        with patch.dict(self.ledger,hefei='invalid'), self.assertRaises(ValueError):
            dated_events.validate_state(game,state)

    def test_survival_and_city_control_take_priority(self):
        from remake import history_arc
        for life in ('historical','none'):
            state = deepcopy(self.state)
            state.month, state.turn = 4, 10
            scene = next(s for s in history_arc._due(self.game, state) if s.key=='sunce')
            if life=='none':
                state.extension['lifespan']='none'
                self.assertIsNone(history_arc._options(self.game,state,scene))
            else:
                history_arc._resolve(self.game,state,scene,None)
            state.month, state.turn = 10, 28
            dated_events.process(self.game,state)
            self.assertTrue(state.officers[556].alive)
            self.assertEqual(state.cities['hefei'].owner,'wu')
            self.assertIn(self.person,state.cities['runan'].roster.officer_ids)
        for name in ('occupied','garrison'):
            state = deepcopy(self.state)
            target = state.cities['hefei']
            if name == 'occupied':
                target.owner = 'wei'
            else:
                target.roster.officer_ids.append(552)
            dated_events.release_hefei(self.game,state)
            self.assertNotEqual(target.owner,'neutral')

    def test_no_forced_conquest_recall_or_second_attempt(self):
        for reason in ('survived','occupied','deployed','dead','posted','besieged','moved','successor'):
            with self.subTest(reason=reason):
                state = deepcopy(self.state)
                state.month, state.turn = 10, 28
                target = state.cities['hefei']
                target.owner = 'neutral'
                state.officers[556].alive = reason == 'survived'
                if reason == 'occupied':
                    target.owner = 'wu'
                if reason == 'dead':
                    state.officers[self.person].alive = False
                if reason == 'moved':
                    state.cities['runan'].roster.officer_ids.remove(self.person)
                if reason == 'posted':
                    state.extension['treasury']['cities']['runan'].update(governor_mode='manual', governor=self.person)
                if reason == 'deployed':
                    state.extension['travel']['marches'].append(dict(target='wei', officers=[self.person]))
                if reason == 'besieged':
                    state.extension['travel']['marches'].append(dict(target='hefei', officers=[]))
                if reason == 'successor':
                    state.extension['leaders']['wei'] = self.person
                before = deepcopy(state.cities)
                dated_events.process(self.game,state)
                self.assertEqual(state.extension['dated_events']['hefei'],
                                 'occupied' if reason == 'occupied' else 'unavailable')
                self.assertEqual(state.cities, before)
                target.owner = 'neutral'
                dated_events.process(self.game,state)
                self.assertEqual(target.owner,'neutral')


class DatedEventsTests(unittest.TestCase):
    def game(self,kind='founding'):
        game=Headless(dated_catalog(kind))
        game.command('new',dict(faction='shu' if kind=='retirement' else 'bian_zhang' if kind=='coup' else 'han',seed=2026),0)
        return game

    def test_february_has_five_local_people_and_only_nine_selectable_factions(self):
        catalog=Catalog(ROOT/'game/data/campaigns/184-02.json')
        self.assertEqual(len(catalog.factions),13)
        self.assertEqual(len(dated_events.visible_factions(catalog)),11)
        for faction in ('song_jian','bian_zhang'):
            with self.assertRaises(GameError):
                Headless(catalog).command('new',dict(faction=faction,seed=2026),0)
        game=Headless(catalog)
        game.command('new',dict(faction='han',seed=2026),0)
        for pid,city in ((SONG,'longxi'),(BIAN,'jincheng'),(BEIGONG,'jincheng'),(LI,'jincheng'),(HAN,'jincheng')):
            ident=catalog.ids[pid]; officer=game.state.officers[ident]
            self.assertTrue(officer.alive)
            self.assertIsNone(officer.faction_id)
            self.assertEqual((officer.troops,officer.loyalty),(0,0))
            self.assertEqual(game.state.extension['free_locations'][str(ident)],city)
            self.assertEqual(game.state.cities[city].owner,'neutral')
        game.validate(game.state)

    def test_november_forms_both_factions_once_and_roundtrips_before_and_after(self):
        game=self.game()
        for _ in range(2):
            step(game)
            self.assertEqual(game.state.extension['dated_events']['foundings'],{})
        saved=game.export_save(); loaded=Headless(game.catalog)
        loaded.load_save(saved,0)
        self.assertEqual(loaded.export_save(),saved)
        step(game);step(loaded)
        self.assertEqual(game.export_save(),loaded.export_save())
        self.assertEqual((game.state.year,game.state.month,game.state.day),(184,11,1))
        self.assertEqual(len(dated_events.visible_factions(game.catalog,game.state)),3)
        self.assertEqual(game.state.cities['tianshui'].owner,'bian_zhang')
        for side,city,pids in [('song_jian','longxi',[SONG]),('bian_zhang','jincheng',[BIAN,BEIGONG,LI,HAN])]:
            self.assertEqual(game.state.cities[city].owner,side)
            self.assertEqual({game.state.officers[i].person_id for i in game.state.cities[city].roster.officer_ids},set(pids))
            self.assertEqual(game.state.extension['leaders'][side],game.catalog.ids[pids[0]])
        events=[e for e in game.state.extension['events']['items'] if e['kind']=='faction_founded']
        self.assertEqual(len(events),2)
        self.assertTrue(all(e['turn']==4 and e['day']==1 for e in events))
        saved=game.export_save();loaded.load_save(saved,loaded.revision)
        self.assertEqual(loaded.export_save(),saved)
        receipt=deepcopy(game.state.extension['dated_events'])
        step(game)
        self.assertEqual(game.state.extension['dated_events'],receipt)
        self.assertEqual(len([e for e in game.state.extension['events']['items'] if e['kind']=='faction_founded']),2)

    def test_founding_itself_draws_no_rng_or_new_resources_or_people_or_soldiers(self):
        game=self.game()
        for _ in range(2):step(game)
        before=deepcopy(game.state)
        # Monthly settlement is disabled income in this controlled source. The
        # calendar method bypasses unrelated AI choices, not the event service.
        with record_garrison_charges() as dues, patch.object(game.state.rng,'next',side_effect=AssertionError('founding used RNG')):
            game._complete_turn(game.state)
        game._reconcile_factions(game.state);game.validate(game.state)
        self.assertEqual(game.state.officers.keys(),before.officers.keys())
        self.assertEqual(game.state.soldiers,before.soldiers)
        for city in game.state.cities.values():
            prior=before.cities[city.id]
            self.assertEqual((city.gold,city.grain),(prior.gold,prior.grain-dues[city.id]))
            if city.id in {'jincheng','tianshui','longxi'}:
                assigned=sum(game.state.officers[i].troops for i in city.roster.officer_ids)
                self.assertEqual(city.reserves+assigned,prior.reserves)

    def test_occupied_city_and_recruited_leader_are_skipped_without_stealing(self):
        for mode in ('city','leader'):
            with self.subTest(mode=mode):
                game=self.game();ident=game.catalog.ids[SONG]
                if mode=='city':
                    game.state.cities['longxi'].owner='han'
                else:
                    officer=game.state.officers[ident];officer.faction_id='han';officer.loyalty=80
                    game.state.extension['free_locations'].pop(str(ident))
                    game.state.cities['henan'].roster.officer_ids.append(ident)
                game._reconcile_factions(game.state);game.validate(game.state)
                for _ in range(3):step(game)
                rule='song-jian-rise-184-11'
                row=game.state.extension['dated_events']['foundings'][rule]
                self.assertEqual(row['status'],'skipped')
                self.assertEqual(row['reason'],'city_occupied' if mode=='city' else 'leader_unavailable')
                self.assertEqual((row['members'],row['reserves']),([],0))
                self.assertNotIn('song_jian',{r['id'] for r in dated_events.visible_factions(game.catalog,game.state)})
                self.assertEqual(game.state.officers[ident].faction_id,'han' if mode=='leader' else None)

    def test_recruited_li_wenhou_stays_with_his_faction_but_bian_zhang_can_still_rise(self):
        game=self.game();ident=game.catalog.ids[LI]
        game.state.officers[ident].faction_id='han';game.state.officers[ident].loyalty=80
        game.state.extension['free_locations'].pop(str(ident))
        game.state.cities['henan'].roster.officer_ids.append(ident)
        for _ in range(3):step(game)
        self.assertEqual(game.state.officers[ident].faction_id,'han')
        self.assertEqual(game.state.extension['dated_events']['foundings']['liangzhou-revolt-184-11']['members'],[BIAN,BEIGONG,HAN])

    def test_secondary_city_occupied_prevents_taking_it_through_the_historical_script(self):
        game=self.game()
        game.state.cities['tianshui'].owner='han'
        game._reconcile_factions(game.state);game.validate(game.state)
        for _ in range(3):step(game)
        self.assertEqual(game.state.cities['tianshui'].owner,'han')
        self.assertEqual(game.state.cities['jincheng'].owner,'neutral')
        self.assertEqual(game.state.extension['dated_events']['foundings']['liangzhou-revolt-184-11']['reason'],'city_occupied')

    def test_december186_coup_removes_three_leaders_and_changes_ruler_without_new_resources(self):
        game=self.game('coup');city=game.state.cities['jincheng']
        reserves=city.reserves
        for _ in range(2):
            step(game)
            self.assertEqual(game.state.extension['leaders']['bian_zhang'],game.catalog.ids[BIAN])
        step(game)
        self.assertEqual((game.state.year,game.state.month,game.state.day),(186,12,1))
        for pid in (BIAN,BEIGONG,LI):
            officer=game.state.officers[game.catalog.ids[pid]]
            self.assertFalse(officer.alive);self.assertEqual(officer.troops,0)
        self.assertEqual(game.state.cities["jincheng"].reserves,reserves+900)
        self.assertEqual(game.state.extension['leaders']['bian_zhang'],game.catalog.ids[HAN])
        visible=next(r for r in dated_events.visible_factions(game.catalog,game.state) if r['id']=='bian_zhang')
        self.assertEqual(visible['captain'],'韩遂')
        self.assertEqual(visible['name'],'韩遂')
        self.assertEqual(visible['display_name'],'韩遂')
        self.assertEqual(visible['ruler_person_id'],HAN)
        self.assertEqual([e['kind'] for e in game.state.extension['events']['items']].count('faction_coup'),1)
        self.assertEqual([e['kind'] for e in game.state.extension['events']['items']].count('officer_death'),3)
        saved=game.export_save();loaded=Headless(game.catalog);loaded.load_save(saved,0)
        self.assertEqual(loaded.export_save(),saved)
        step(game)
        self.assertEqual([e['kind'] for e in game.state.extension['events']['items']].count('faction_coup'),1)

    def test_coup_does_not_kill_an_officer_already_recruited_by_another_faction(self):
        game=self.game('coup');ident=game.catalog.ids[LI]
        game.state.cities['jincheng'].roster.officer_ids.remove(ident)
        game.state.cities['henan'].roster.officer_ids.append(ident)
        game.state.officers[ident].faction_id='han';game.state.officers[ident].loyalty=80
        for _ in range(3):step(game)
        self.assertTrue(game.state.officers[ident].alive)
        self.assertEqual(game.state.officers[ident].faction_id,'han')
        self.assertEqual(game.state.extension['leaders']['bian_zhang'],game.catalog.ids[BIAN])
        row=game.state.extension['dated_events']['coups']['han-sui-coup-186-12']
        self.assertEqual((row['status'],row['released_troops']),('conditions_changed',0))

    def test_song_retires_in_october_upper_and_uses_normal_succession_and_death_event(self):
        game=self.game('retirement');ident=game.catalog.ids[SONG]
        game.command('set_domestic', dict(faction='shu', military=None), game.revision)
        def garrison(state):
            city = state.cities['xiangyang']
            return city.reserves + sum(state.officers[i].troops for i in city.roster.officer_ids)
        retire = dated_events._retire
        def record_retirement(campaign, state, person, before_death=None):
            soldiers = garrison(state)
            reserves = state.cities['xiangyang'].reserves
            released = retire(campaign, state, person, before_death)
            self.assertEqual(garrison(state), soldiers)
            self.assertEqual(state.cities['xiangyang'].reserves, reserves + released)
            return released
        for _ in range(2):
            step(game)
            self.assertTrue(game.state.officers[ident].alive)
        game.command('allocate', dict(city='xiangyang', officer=ident, troops=300), game.revision)
        with patch.object(dated_events, '_retire', side_effect=record_retirement):
            step(game)
        self.assertEqual((game.state.year,game.state.month,game.state.day),(214,10,1))
        self.assertFalse(game.state.officers[ident].alive)
        self.assertEqual(game.state.officers[ident].troops,0)
        self.assertNotIn(ident,game.state.cities['xiangyang'].roster.officer_ids)
        self.assertEqual(game.state.extension['dated_events']['retirements'][SONG],dict(date=[214,10],turn=4,released=300))
        self.assertIn('shu',game.state.extension['pending_succession'])
        self.assertNotEqual(game.state.extension['leaders']['shu'],ident)
        self.assertEqual(len([e for e in game.state.extension['events']['items']
                              if e['kind']=='officer_death' and SONG in e['person_ids']]),1)
        saved=game.export_save();loaded=Headless(game.catalog);loaded.load_save(saved,0)
        self.assertEqual(loaded.export_save(),saved)
        successor=game.state.extension['leaders']['shu']
        game.command('choose_successor',dict(officer=successor),game.revision)
        while game.state.year==214:step(game)
        self.assertFalse(game.state.officers[ident].alive)
        self.assertEqual(game.state.extension['dated_events']['retirements'][SONG]['released'],300)
        self.assertEqual(len([e for e in game.state.extension['events']['items']
                              if e['kind']=='officer_death' and SONG in e['person_ids']]),1)

    def test_receipts_cannot_be_deleted_forged_or_applied_early_on_save_load(self):
        for kind in ('founding','retirement','coup'):
            game=self.game(kind)
            for _ in range(3):step(game)
            saved=game.export_save();loaded=Headless(game.catalog);loaded.load_save(saved,0)
            pool={'founding':'foundings','retirement':'retirements','coup':'coups'}[kind]
            key=next(iter(saved['state']['extension']['dated_events'][pool]))
            for mutation in ('missing','date','turn','count'):
                bad=deepcopy(saved);rows=bad['state']['extension']['dated_events'][pool]
                if mutation=='missing':rows.pop(key)
                elif mutation=='date':rows[key]['date'][1]-=1
                elif mutation=='turn':rows[key]['turn']=1
                else:rows[key][{'foundings':'reserves','retirements':'released','coups':'released_troops'}[pool]]=-1
                bad['checksum']=digest({k:v for k,v in bad.items() if k!='checksum'})
                with self.assertRaises(GameError):loaded.load_save(bad,loaded.revision)
                self.assertEqual(loaded.export_save(),saved)


if __name__=='__main__':unittest.main()
