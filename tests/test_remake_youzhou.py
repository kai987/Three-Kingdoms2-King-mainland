"""Check the derived 184 opening, dated labels and conditional Youzhou events."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import diplomacy, history_arc as arc, survey_march, world_campaign
from remake.campaign import Campaign, Catalog, GameError
from remake.session import CampaignSession

OPENING = ROOT / 'game/data/campaigns/184-02.json'


class Youzhou(unittest.TestCase):
    def launch(self, player='shu', full=False):
        session = CampaignSession([OPENING], record_journal=False)
        session.command('new', dict(faction=player, seed=18402, full_world=full), 0)
        return session

    def choose(self, game, key, path='record'):
        game.command('history_choice', dict(kind=arc.kind(key), branch=path), game.revision)

    def test_preview_and_new_game_share_the_same_two_seats(self):
        for full in (False, True):
            session = self.launch(full=full)
            game = session.game
            view = session.view()['catalog']
            preview = view['scenarios'][0]
            self.assertNotIn('liu_yan', game.catalog.factions)
            self.assertIn('劉備在涿郡募義', preview['main_scenario']['summary'])
            self.assertIn('広陽郡', preview['main_scenario']['summary_i18n']['ja'])
            self.assertEqual(game.state.extension['leaders']['shu'], 951)
            self.assertEqual(diplomacy.relation(game.state,'shu','yellow_turban'), 0)
            self.assertEqual(next(f['city'] for f in preview['factions'] if f['id']=='shu'), 'fanyang')
            for key, owner, district, seat, ids in [
                ('yan','han','廣陽','蓟',[471]), ('fanyang','shu','涿郡','涿县',[146,184,655,951])]:
                city = session.preview_city(preview['id'], key)['city']
                self.assertEqual(city['history']['opening']['owner'], owner)
                self.assertEqual(preview['initial_owners'][key], owner)
                self.assertEqual(game.state.cities[key].owner, owner)
                self.assertEqual(preview['map_names'][key], district)
                self.assertEqual(view['map_names'][key], district)
                self.assertEqual(preview['city_names'][key], seat)
                self.assertEqual(sorted(o['id'] for o in city['officers']), ids)
                self.assertEqual(sorted(game.state.cities[key].roster.officer_ids), ids)
            for person in [924,937,960]:
                self.assertIn(person, game.state.cities['henan'].roster.officer_ids)

    def test_legacy_and_current_load_without_switching_the_next_opening(self):
        session = self.launch()
        for full in (False, True):
            old = Catalog(OPENING)
            if full:
                old = world_campaign.expand(old, world_campaign.additions(old.data))
            legacy = Campaign(survey_march.apply(old))
            legacy.command('new',dict(faction='liu_yan',seed=18402,full_world=full),0)
            session.load_save(legacy.export_save(), session.revision)
            self.assertEqual(session.game.state.cities['yan'].owner,'liu_yan')
            self.assertEqual(session.game.state.cities['fanyang'].owner,'neutral')
            self.assertEqual(session.game.to_dict(),legacy.to_dict())
            session.command('new',dict(faction='shu',seed=18402,full_world=full),session.revision)
            save = session.export_save()
            session.load_save(save, session.revision)
            self.assertEqual(session.game.state.cities['fanyang'].owner,'shu')

    def test_dated_names_across_boundaries_and_unaffected_seat(self):
        session = self.launch()
        for y,m,expected in [(184,2,'廣陽郡'), (220,12,'廣陽郡'), (221,1,'燕國'), (222,2,'燕國'),
                             (222,3,'燕郡'), (232,1,'燕郡'), (232,2,'燕國'), (300,12,'燕國')]:
            session.game.state.year, session.game.state.month = y, m
            catalog = session.view()['catalog']
            c = next(site for site in catalog['cities'] if site['id']=='yan')
            self.assertEqual((c['name'], c['administrative_name']), ('蓟',expected))
            self.assertEqual(catalog['map_names']['yan'], '廣陽' if y<221 else expected)
            self.assertEqual(catalog['scenarios'][0]['map_names']['yan'],'廣陽')

    def test_other_start_dates_with_no_preexisting_history_entry(self):
        for date,expected,label in [('190-01','廣陽郡','廣陽'),('221-07','燕國','燕國'),
                                   ('225-07','燕郡','燕郡'),('234-02','燕國','燕國')]:
            session=CampaignSession([OPENING.with_name(date+'.json')])
            preview=session._scenario_previews()[0]
            self.assertEqual(preview['map_names']['yan'],label)
            self.assertEqual(next(c for c in preview['map_cities'] if c['id']=='yan')['name'],expected)
            self.assertEqual(session.game.catalog.map_cities['yan']['name'],expected)
            self.assertEqual(preview['city_names']['yan'],'蓟')
            history=session.preview_city(preview['id'],'yan')['city']['history']
            self.assertEqual(len(history['administrative_names']),4)
            for label in ('前127年','約223年','推定221年'):
                self.assertIn(label,history['detail'])
            self.assertIn('223年頃',history['detail_ja'])
            admin=next(c for c in session.view()['catalog']['cities'] if c['id']=='yan')
            self.assertEqual(admin['administrative_name'],expected)

    def test_actual_turns_and_receipt_rotation(self):
        for player, full in [('shu', False), ('observer', True)]:
            session = self.launch(player,full)
            game = session.game
            for _ in range(9):
                if player == 'observer':
                    game.command('observe_turn',{},game.revision)
                    continue
                for row in arc.view(game,game.state):
                    key = row['kind'].removeprefix('historical_arc_')
                    self.choose(game,key)
                    with self.assertRaises(GameError):
                        self.choose(game,key)
                game.command('end_turn',{},game.revision)
                game.command('ai',{'turn':game.state.turn},game.revision)
                if game.state.phase=='arrivals':
                    game.command('arrivals',{},game.revision)
            session.load_save(session.export_save(), session.revision)
            state = session.game.state
            choices = arc.decisions(state)
            for key, turn in [('zhuo',1),('zoujing',4),('guangyang',7)]:
                self.assertEqual(choices[arc.kind(key)],'record')
                self.assertEqual(state.extension[arc.RECEIPTS][arc.kind(key)],turn)
            self.assertEqual(state.cities['yan'].owner,'han')
            self.assertEqual(state.cities['fanyang'].owner,'shu')

    def test_other_branch_changed_owner_and_appointments(self):
        game = self.launch().game
        self.choose(game, 'zhuo', 'diverge')
        game.state.month = 3
        self.assertFalse(arc.view(game, game.state))
        game = self.launch('han').game
        state = game.state
        state.month = 4
        self.assertEqual([r['kind'] for r in arc.view(game,state)], [arc.kind('guangyang')])
        state.cities['yan'].owner = 'shu'
        self.assertFalse(arc.view(game,state))
        arc.finish(game,state)
        self.assertNotIn(arc.kind('guangyang'),arc.decisions(state))
        state.year, state.month = 188, 3
        self.assertIn(arc.kind('zhoumu'),[r['kind'] for r in arc.view(game,state)])
        before = {key: c.owner for key,c in state.cities.items()}
        arc.finish(game,state)
        state.day = 21
        arc.finish(game,state)
        self.assertEqual(before,{key: c.owner for key,c in state.cities.items()})
        self.assertEqual(arc.decisions(state)[arc.kind('zhoumu')],'record')


if __name__ == '__main__':
    unittest.main()
