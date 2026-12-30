"""History 2.0: real commands and saves, using the historical opening fixtures."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
import test_remake_historical_campaigns as fixtures
from remake import history_arc as arc, historical_campaigns, observer, diplomacy, domestic, strategic_ai
from remake import succession_depositions
from remake.errors import GameError


class HistoryChoices(unittest.TestCase):
    def setUp(self):
        self.base = fixtures.HistoricalCampaignTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)

    def choose(self, game, key, branch='record'):
        kind = arc.kind(key)
        payload = dict(kind=kind, branch=branch)
        game.command(arc.COMMAND, payload, game.revision)
        game = self.base.resume(game)
        self.assertEqual(arc.decisions(game.state)[kind], branch)
        self.assertEqual(len(self.base.events(game, kind)), 1)
        revision = game.revision
        with self.assertRaises(GameError):
            game.command(arc.COMMAND, payload, revision)
        self.assertEqual(game.revision, revision)
        return game

    def _envoys(self, side='wei', month=2, group=None):
        return self.base.opening('221-07', side, start_year=222, start_month=month, group=group)

    def test_xiyu_choices_once_and_no_transfer(self):
        kind = arc.kind('xiyu')
        for branch in ('record', 'diverge'):
            game = self._envoys()
            owners = {k:c.owner for k,c in game.state.cities.items()}
            gold = game.state.cities['henan'].gold
            morale = domestic.morale(game.state, 'henan')
            before = game.export_save()
            for _ in range(2):
                choice, = arc.view(game, game.state)
                self.assertEqual((choice['kind'], choice['city'], choice['can_record']), (kind, 'henan', True))
            self.assertEqual(before, game.export_save())
            game = self.choose(game, 'xiyu', branch)
            arc.finish(game, game.state)
            self.assertEqual(arc.view(game, game.state), [])
            self.assertEqual(owners, {k:c.owner for k,c in game.state.cities.items()})
            event, = self.base.events(game, kind)
            self.assertEqual(event['person_ids'], [arc.pid(526)])
            self.assertEqual(event['details'], dict(branch=branch, grain=0, relation=0, troops=0,
                gold=0 if branch=='record' else -min(50,gold),
                morale=0 if branch=='record' else min(4,100-morale)))
            self.assertFalse(arc.valid_details(arc.STORIES[kind], dict(event['details'], relation=1)))

    def test_xiyu_current_month_ruler_and_seat(self):
        kind = arc.kind('xiyu')
        for month, group in ((1,None), (3,None), (2,'if')):
            game = self._envoys(month=month, group=group)
            self.assertNotIn(kind, [r['kind'] for r in arc.view(game, game.state)])
        game = self._envoys()
        for changed in (patch.dict(game.state.extension['leaders'], {'wei':-1}),
                        patch.object(game.state.cities['henan'], 'owner', 'wu')):
            with changed:
                self.assertFalse(arc.view(game, game.state))
                with self.assertRaises(GameError):
                    game.command(arc.COMMAND, dict(kind=kind,branch='record'), game.revision)
            self.assertTrue(arc.view(game, game.state))

    def test_xiyu_player_skip_other_side_and_observer(self):
        kind = arc.kind('xiyu')
        for side in ('wei', 'shu', observer.SEAT):
            game = self._envoys(side)
            if side == 'wei':
                with patch.object(strategic_ai, '_open_ai_queue'):
                    for _ in range(2):
                        self.base.advance(game)
                        self.base.arrivals(game)
                        self.assertFalse(self.base.events(game, kind))
            else:
                self.assertFalse(arc.view(game, game.state))
            game.command('observe_turn' if side==observer.SEAT else 'end_turn', {}, game.revision)
            game = self.base.resume(game)
            arc.finish(game, game.state)
            event, = self.base.events(game, kind)
            self.assertEqual(event['details']['branch'], 'record')
            self.assertEqual(event['day'], 21 if side=='wei' else 1)

    def _ganlu_court(self, faction='wei'):
        # Reuse the late Wei roster after its reviewed debut dates are applied.
        # Rewind the test court only. The full 249 opening is covered by replay.py.
        data = fixtures.Catalog(fixtures.ROOT / 'game/data/campaigns/263-05.json').data
        data['start_year'] = 260
        people = {row['person_id']: row for row in data['people']}
        mao, huan = arc.pid(530), arc.pid(503)
        data['faction_rulers']['wei'] = people[mao]['runtime_id']
        next(row for row in data['factions'] if row['id'] == 'wei')['captain'] = people[mao]['name']
        for field in ('initial_officers', 'initial_free_officers'):
            data[field] = [row for row in data[field] if (people[row['person_id']]['service_year'] or 0) <= 260]
        ruler = next(row for row in data['initial_officers'] if row['person_id'] == huan)
        ruler.update(person_id=mao, resolve_death_year=True)
        data['initial_free_officers'].append(dict(person_id=huan, city='henan'))
        data['appearance_locations'][mao] = 'henan'
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'court.json'
            path.write_text(json.dumps(data, ensure_ascii=False))
            game = fixtures.Headless(fixtures.Catalog(path))
        game.command('new', dict(faction=faction, seed=2026), 0)
        return game

    def _to_june(self, game):
        with patch.object(strategic_ai, '_open_ai_queue'):
            for _ in range(3):
                self.base.advance(game)
                self.base.arrivals(game)
        self.assertEqual((game.state.year, game.state.month, game.state.day), (260, 6, 1))
        return self.base.resume(game)

    def test_ganlu_once_then_june_accession(self):
        game = self._ganlu_court()
        state = game.state
        mao, zhao, huan = (game.catalog.ids[arc.pid(n)] for n in (530, 348, 503))
        before = game.export_save()
        for _ in range(2):
            choice, = arc.view(game, state)
            self.assertTrue(choice['can_record'])
            self.assertEqual(choice['city'], 'henan')
        self.assertEqual(game.export_save(), before)
        game = self.choose(game, 'ganlu')
        event, = self.base.events(game, arc.kind('ganlu'))
        released = state.officers[mao].troops
        self.assertEqual(event['details'], dict(branch='record', gold=0, grain=0, troops=released,
                                               relation=0, morale=-10))
        self.assertEqual(game.state.cities['henan'].reserves, state.cities['henan'].reserves + released)
        self.assertEqual(domestic.morale(game.state, 'henan'), domestic.morale(state, 'henan') - 10)
        self.assertFalse(game.state.officers[mao].alive)
        self.assertNotIn(mao, game.state.cities['henan'].roster.officer_ids)
        self.assertEqual(game.state.extension['leaders']['wei'], zhao)
        self.assertFalse(self.base.events(game, 'officer_death'))
        self.assertEqual(game.state.rng.draws, state.rng.draws)
        self.assertFalse(arc.valid_details(arc.STORIES[event['kind']], dict(event['details'], morale=-11)))
        game = self._to_june(game)
        self.assertEqual(game.state.extension['leaders']['wei'], huan)
        self.assertEqual(game.state.officers[huan].loyalty, 100)
        self.assertEqual(game.state.cities['henan'].roster.officer_ids.count(huan), 1)
        self.assertTrue(game.state.officers[zhao].alive)
        self.assertEqual(len(self.base.events(game, arc.kind('ganlu'))), 1)
        self.assertEqual([e['person_ids'] for e in self.base.events(game, 'succession')
                          if e['factions'] == ['wei']], [[arc.pid(348)], [arc.pid(503)]])
        after = game.export_save()
        succession_depositions.process(game, game.state)
        self.assertEqual(game.export_save(), after)

    def test_ganlu_diverge_or_skip_keeps_cao_mao(self):
        for choose in (True, False):
            with self.subTest(choose=choose):
                game = self._ganlu_court()
                mao = game.catalog.ids[arc.pid(530)]
                if choose:
                    gold = game.state.cities['henan'].gold
                    game = self.choose(game, 'ganlu', 'diverge')
                    self.assertEqual(game.state.cities['henan'].gold, gold - 50)
                    self.assertEqual(game.state.extension[arc.REPRIEVES], {arc.pid(530): 1})
                    self.assertEqual(game.person_definition(game.state, mao).death_year, 263)
                game = self._to_june(game)
                self.assertFalse(arc.view(game, game.state))
                self.assertEqual(len(self.base.events(game, arc.kind('ganlu'))), int(choose))
                self.assertTrue(game.state.officers[mao].alive)
                self.assertEqual(game.state.extension['leaders']['wei'], mao)
                # Even a matching interim leader without a historical choice is insufficient.
                game.state.extension['leaders']['wei'] = game.catalog.ids[arc.pid(348)]
                before = game.export_save()
                succession_depositions.process(game, game.state)
                self.assertEqual(game.export_save(), before)

    def test_ganlu_rechecks_court_at_choice_and_accession(self):
        game = self._ganlu_court()
        s = game.state
        payload = dict(kind=arc.kind('ganlu'), branch='record')
        mao, zhao, jia, huan = (game.catalog.ids[arc.pid(n)] for n in (530, 348, 130, 503))
        for actor, field, value in ((s.cities['henan'], 'owner', 'wu'), (s.officers[zhao], 'alive', False),
                                    (s.officers[jia], 'faction_id', 'shu'), (s, 'month', 4)):
            with patch.object(actor, field, value):
                self.assertFalse(arc.view(game, s))
        with patch.dict(s.extension['leaders'], wei=zhao):
            self.assertFalse(arc.view(game, s))
        roster = s.cities['henan'].roster.officer_ids
        roster.remove(mao)
        self.assertFalse(arc.view(game, s))
        roster.append(mao)
        for absent in (mao, zhao, jia):
            with patch.object(game, '_march_ids', return_value={absent}):
                self.assertFalse(arc.view(game, s)[0]['can_record'])
                with self.assertRaises(GameError):
                    arc.execute(game, s, payload)
        with patch.dict(s.extension, lifespan='none'):
            self.assertFalse(arc.view(game, s)[0]['can_record'])
        game = self.choose(game, 'ganlu')
        s = game.state
        s.month = 6
        for obj, field, value in ((s.cities['henan'], 'owner', 'wu'), (s.officers[huan], 'alive', False),
                                  (s.officers[huan], 'faction_id', 'shu')):
            with patch.object(obj, field, value):
                before = game.export_save()
                succession_depositions.process(game, s)
                self.assertEqual(game.export_save(), before)

    def test_ganlu_observer_and_other_player_use_one_resolution(self):
        for faction in (observer.SEAT, 'shu'):
            with self.subTest(faction=faction):
                game = self._ganlu_court(faction)
                self.assertFalse(arc.view(game, game.state))
                game.command('observe_turn' if faction == observer.SEAT else 'end_turn', {}, game.revision)
                game = self.base.resume(game)
                arc.finish(game, game.state)
                self.assertEqual(len(self.base.events(game, arc.kind('ganlu'))), 1)
                self.assertEqual(game.state.extension['leaders']['wei'], game.catalog.ids[arc.pid(348)])

    def _third_visit(self):
        game = self.base.opening('207-09', 'shu')
        for visit in range(1, 4):
            self.assertEqual(arc.view(game, game.state), [])
            with self.assertRaises(GameError):
                game.command(arc.COMMAND, dict(kind=arc.kind('longzhong'), branch='record'), game.revision)
            game.command('three_visits', dict(visit=visit), game.revision)
            if visit < 3:
                with patch.object(strategic_ai, '_open_ai_queue'):
                    self.base.advance(game)
                self.base.arrivals(game)
        return self.base.resume(game)

    def test_longzhong_requires_three_visits_and_settles_only_once(self):
        for branch in ('record', 'diverge'):
            with self.subTest(branch=branch):
                game = self._third_visit()
                state, kind = game.state, arc.kind('longzhong')
                saved = game.export_save()
                for _ in range(2):
                    choice, = arc.view(game, state)
                    self.assertEqual((choice['kind'], choice['city']), (kind, 'yiyang'))
                self.assertEqual(game.export_save(), saved)
                before = diplomacy.relation(state, 'shu', 'wu')
                gold = state.cities['yiyang'].gold
                spirit = domestic.morale(state, 'yiyang')
                roster = list(state.cities['yiyang'].roster.officer_ids)
                game = self.choose(game, 'longzhong', branch)
                event, = self.base.events(game, kind)
                self.assertEqual(event['turn'], 3)
                self.assertEqual(event['city_ids'], ['yiyang'])
                self.assertEqual(game.state.cities['yiyang'].roster.officer_ids, roster)
                self.assertEqual(arc.view(game, game.state), [])
                arc.finish(game, game.state)
                self.assertEqual(len(self.base.events(game, kind)), 1)
                self.assertEqual(diplomacy.relation(game.state, 'shu', 'wu'),
                                 before + (10 if branch == 'record' else 0))
                self.assertEqual(game.state.cities['yiyang'].gold, gold - (50 if branch == 'diverge' else 0))
                self.assertEqual(domestic.morale(game.state, 'yiyang'),
                                 min(100, spirit + (4 if branch == 'diverge' else 0)))
                self.assertEqual(state.rng.draws, game.state.rng.draws)
                game.state.extension['three_visits'].pop()
                with self.assertRaises(ValueError):
                    historical_campaigns.validate_state(game.catalog, game.state)

    def test_longzhong_month_end_and_lapsed_window(self):
        game = self._third_visit()
        before = diplomacy.relation(game.state, 'shu', 'wu')
        game.command('end_turn', {}, game.revision)
        game = self.base.resume(game)
        self.assertEqual(diplomacy.relation(game.state, 'shu', 'wu'), before + 10)
        self.assertEqual(len(self.base.events(game, arc.kind('longzhong'))), 1)
        self.assertIsNone(arc.longzhong_city(game.state, 4))

    def test_longzhong_respects_live_rulers_seat_and_relation_limit(self):
        game = self._third_visit()
        state = game.state
        visits = state.extension['three_visits']
        visits[-1]['city'] = 'xiangyang'
        self.assertEqual(arc.view(game, state), [], 'cannot spend a different ruler’s gold')
        visits[-1]['city'] = 'yiyang'
        officer = state.officers[game.catalog.ids[arc.pid(440)]]
        officer.alive = False
        self.assertFalse(arc.view(game, state))
        officer.alive = True
        diplomacy._change_relation(state, 'shu', 'wu', 1000)
        game = self.choose(game, 'longzhong')
        self.assertEqual(self.base.events(game, arc.kind('longzhong'))[0]['details']['relation'], 0)

    def test_two_paths_and_same_turn_follow_up(self):
        for branch in ('record', 'diverge'):
            game = self.base.opening('200-01', 'yuan_shao', start_month=10)
            city = game.state.cities['wei']
            grain, gold = city.grain, city.gold
            self.assertEqual([r['kind'] for r in arc.view(game, game.state)], [arc.kind('xuyou')])
            game = self.choose(game, 'xuyou', branch)
            officer = game.state.officers[game.catalog.ids[arc.pid(217)]]
            if branch == 'record':
                self.assertEqual(officer.faction_id, 'wei')
                self.assertEqual([r['kind'] for r in arc.view(game, game.state)], [arc.kind('wuchao')])
                game = self.choose(game, 'wuchao')
                self.assertEqual(game.state.cities['wei'].grain, grain - grain * 40 // 100)
            else:
                self.assertEqual(officer.faction_id, 'yuan_shao')
                self.assertEqual(game.state.cities['wei'].gold, max(0, gold - 50))
                self.assertEqual(arc.view(game, game.state), [])
                with self.assertRaises(GameError):
                    game.command(arc.COMMAND, dict(kind=arc.kind('wuchao'), branch='record'), game.revision)

    def test_lifespan_is_local_and_survives_new_year(self):
        game = self.base.opening('234-02', 'shu', start_month=8)
        ident = game.catalog.ids[arc.pid(440)]
        game = self.choose(game, 'wuzhang', 'diverge')
        self.assertEqual(game.person_definition(game.state, ident).death_year, 237)
        self.assertEqual(game.catalog.definitions[arc.pid(440)].death_year, 234)
        for _ in range(15):
            self.base.advance(game)
            self.base.arrivals(game)
            self.base.finish_pending_battles(game)
        game = self.base.resume(game)
        self.assertEqual(game.state.year, 235)
        self.assertTrue(game.state.officers[ident].alive)
        game.state.extension[arc.REPRIEVES][arc.pid(440)] = 2
        with self.assertRaises(ValueError):
            historical_campaigns.validate_state(game.catalog, game.state)

    def test_no_forced_death_and_succession(self):
        game = self.base.opening('200-01', 'wu', start_month=4)
        game.state.day = 21
        arc.finish(game, game.state)
        self.assertEqual(arc.decisions(game.state), {})
        game.state.day = 1
        game = self.choose(game, 'sunce')
        self.assertFalse(game.state.officers[game.catalog.ids[arc.pid(557)]].alive)
        self.assertEqual(game.state.extension['leaders']['wu'], game.catalog.ids[arc.pid(553)])
        self.choose(game, 'sunquan')

    def test_trigger_needs_actual_control_and_actor(self):
        game = self.base.opening('208-10', 'wu', start_month=12)
        state = game.state
        self.assertTrue(arc.view(game, state))
        state.cities['nanjun'].owner = 'shu'
        self.assertFalse(arc.view(game, state))
        state.cities['nanjun'].owner = 'wei'
        officer = state.officers[game.catalog.ids[arc.pid(247)]]
        officer.alive = False
        self.assertFalse(arc.view(game, state))
        officer.alive = True
        self.choose(game, 'huang')
        alternate = self.base.opening('184-02', 'yellow_turban', group='if')
        self.assertFalse(arc.view(alternate, alternate.state))

    def test_real_observer_and_player_end_turn(self):
        for side in ('han', observer.SEAT):
            game = self.base.opening('184-02', side)
            self.assertFalse(arc.view(game, game.state))
            game.command('observe_turn' if side == observer.SEAT else 'end_turn', {}, game.revision)
            restored = self.base.resume(game)
            arc.finish(restored, restored.state)
            self.assertEqual(len(self.base.events(restored, arc.kind('scarves'))), 1)

    def test_reject_wrong_seat_and_malformed_action(self):
        game = self.base.opening('184-02', 'han')
        for branch in ('record', 'fake', []):
            with self.assertRaises(GameError):
                game.command(arc.COMMAND, dict(kind=arc.kind('scarves'), branch=branch), game.revision)
        self.assertFalse(arc.decisions(game.state))

    def test_lu_bu_at_the_palace_depends_on_allegiance(self):
        for branch in ('record', 'diverge'):
            game = self.base.opening('191-10', 'dong_zhuo', start_year=192, start_month=4)
            lu = game.state.officers[game.catalog.ids[arc.pid(987)]]
            lu.faction_id = 'yuan_shao'
            self.assertFalse(arc.view(game, game.state))
            lu.faction_id = 'dong_zhuo'
            game = self.choose(game, 'lubu', branch)
            leader = game.state.extension['leaders']['dong_zhuo']
            self.assertEqual(leader, game.catalog.ids[arc.pid(42 if branch == 'record' else 736)])
            self.assertFalse(self.base.events(game, 'officer_death'))
            save = game.export_save(compact=True)
            restored = fixtures.Headless(game.catalog)
            restored.load_save(save, 0)
            self.assertEqual(restored.export_save(compact=True), save)
            # Keep Guo Si with the court until the June decision. A monthly
            # defection otherwise legitimately cancels the historical branch.
            restored.state.officers[restored.catalog.ids[arc.pid(97)]].loyalty = 100
            for _ in range(6):
                self.base.advance(restored)
                self.base.arrivals(restored)
                self.base.finish_pending_battles(restored)
            if branch == 'record':
                guo = restored.state.officers[restored.catalog.ids[arc.pid(97)]]
                with patch.object(guo, 'faction_id', 'zhang_yang'):
                    self.assertFalse(arc.view(restored, restored.state))
                restored = self.choose(restored, 'changan')
                self.assertEqual(restored.state.extension['leaders']['dong_zhuo'],
                                 game.catalog.ids[arc.pid(893)])
            else:
                self.assertFalse(arc.view(restored, restored.state))

    def test_opening_windows(self):
        for date, side, month, key in (
                ('184-02', 'yellow_turban', 10, 'zhangjue'),
                ('219-07', 'shu', 10, 'white'),
                ('234-02', 'shu', 8, 'wuzhang'),
                ('263-05', 'shu', 10, 'yinping')):
            with self.subTest(key=key):
                self.choose(self.base.opening(date, side, start_month=month), key)
