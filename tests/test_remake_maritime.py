"""Map 2.11. Transfers, directional quotes and dated navigable water."""
from copy import deepcopy
from math import ceil
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake import logistics_rules as supply, route_network
from remake.campaign import Campaign, Catalog
from remake.march_core import using_backend
from remake.route_hazards import evaluate_leg
from remake.restore_routes import departure_quote, pre_passage_leg


class MaritimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/234-02.json')
        cls.data = cls.catalog.data
        cls.routes = {r['id']: r for r in cls.data['travel_routes']}

    def test_new_connections_and_calendar(self):
        routes = [r for r in self.routes.values() if r.get('maritime')]
        self.assertEqual(len(routes), 81)
        self.assertEqual(sum(r['mode'] == 'sea' for r in routes), 58)
        for a, targets in {
            'xindu': ['liaodong','nanhai','hepu','jiaozhi'],
            'jianan': ['wujun','danyang','kuaiji','liaodong','nanhai','hepu','jiaozhi'],
            'liaodong': ['lelang','daifang'], 'xiapi': ['liaodong','wujun'],
            'danyang': ['liaodong'], 'jinan': ['liaodong'], 'bohai': ['liaodong','liaoxi'],
        }.items():
            for b in targets:
                self.assertIn(f'{a}:{b}:sea', self.routes)
        for key, year in [('wei:qinghe',204),('hejian:zhangwu',206),('yan:yuyang',206)]:
            route = self.routes[key+':river']
            self.assertFalse(route_network.available(route, year-1, 12))
            self.assertTrue(route_network.available(route, year, 1))
        self.assertIn('langya:xiapi:river',self.routes)
        self.assertIn('xuantu:liaodong:river',self.routes)
        first = self.routes['danyang:liaodong:sea']['draw']
        second = self.routes['xiapi:liaodong:sea']['draw']
        sea = lambda parts: [p['points'] for p in parts if p['mode']=='sea']
        self.assertEqual(sea(first)[-4:],sea(second)[-4:])

    def test_yi_si_huai_connection_and_departure(self):
        from remake.map_211_legacy import EXTRA
        self.assertEqual(len(EXTRA),12)
        for key in EXTRA:
            self.assertTrue(route_network.available(self.routes[key], 184, 2))
        yi = self.routes['langya:xiapi:river']
        west = self.routes['xiapi:jiujiang:river']
        south = self.routes['xiapi:guangling:river']
        self.assertEqual(yi['draw'][-2]['points'][-1], west['draw'][1]['points'][0])
        self.assertEqual(west['draw'][1], south['draw'][1])
        self.assertEqual([(s['river_id'],s['downstream_from']) for s in west['river_segments']],
                         [('si','xiapi'),('huai','jiujiang'),('huai','jiujiang')])
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = Campaign(self.catalog)
                game.command('new', dict(faction='wei', seed=2026), 0)
                a, b = 'jiujiang', 'xiapi'
                for origin, target, days in ((b,a,21),(a,b,15)):
                    quote = game._travel_path(game.state,origin,target,'wei','river')
                    self.assertEqual([r['id'] for r in quote['routes']], [west['id']])
                    self.assertEqual(quote['days'], days)
                officer = next(i for i in game.state.cities[a].roster.officer_ids
                               if game.state.officers[i].troops > 0)
                game.command('transfer', dict(source=a, target=b, officers=[officer],
                                              route_mode='river'),game.revision)
                march, = game.state.extension['travel']['marches']
                self.assertEqual(march['quote'], quote)
                reloaded = Campaign(self.catalog)
                reloaded.load_save(game.export_save(),0)
                self.assertEqual(reloaded.state.extension['travel']['marches'], [march])

    def test_each_transition_once_and_native_parity(self):
        # Keep the original per-trip embark charge separate from each transfer.
        for raw in self.routes.values():
            if not raw.get('maritime') and raw['id'] not in (
                    'qiao:xiapi:river', 'fengyi:hedong:pujin:land', 'liaodong:donglai:sea'):
                continue
            modes = [p['mode'] for p in raw['timing_geometry']['parts']]
            changes = sum(l != r for l,r in zip(modes,modes[1:]))
            self.assertEqual(raw['transfer_days'], changes)
            if raw['id'] == 'danyang:liaodong:sea':
                self.assertEqual(changes, 4)
            without = deepcopy(raw)
            fixed = without.pop('bridge_days') + without.pop('transfer_days')
            without['days'] -= fixed
            for a, b in ((raw['from'],raw['to']), (raw['to'],raw['from'])):
                for month in (1,4,7):
                    with self.subTest(route=raw['id'], origin=a, month=month):
                        with using_backend('python'):
                            q = evaluate_leg(self.data,raw,a,b,month)
                            original = evaluate_leg(self.data,without,a,b,month)
                        with using_backend('rust'):
                            self.assertEqual(evaluate_leg(self.data,raw,a,b,month),q)
                        self.assertEqual(q['days'],original['days']+changes+raw['bridge_days'])
                        parts = supply.leg_parts(q,self.data['travel_rules'])
                        self.assertEqual(sum(t for _, t in parts),q['days']*supply.DAY_TICKS)
                        if raw.get('inland_days'):
                            idx = int(raw['from'] != a)
                            river_ticks = sum(t for mode,t in parts if mode.startswith('river_'))
                            self.assertEqual(river_ticks,raw['inland_days'][idx]*supply.DAY_TICKS)

    def test_departure_and_save(self):
        for backend in ('python', 'rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = Campaign(self.catalog)
                game.command('new', dict(faction='wu', seed=2026), 0)
                a, b = 'wujun', 'xindu'
                quote = game._travel_path(game.state,a,b,'wu','river')
                self.assertEqual(quote['routes'][0]['id'],'xindu:wujun:river')
                self.assertEqual(quote['turns'],ceil(quote['days']/10))
                officer = next(i for i in game.state.cities[a].roster.officer_ids
                               if game.state.officers[i].troops > 0)
                game.command('transfer', dict(source=a, target=b, officers=[officer],
                                               route_mode='river'),game.revision)
                march, = game.state.extension['travel']['marches']
                self.assertEqual(march['quote'],quote)
                saved = game.export_save()
                restored = Campaign(self.catalog)
                restored.load_save(saved,0)
                self.assertEqual(restored.export_save(),saved)

    def test_adjacent_checks_only_requested_legs_and_reads_live_territory(self):
        from remake import battle_reinforcements
        game = Campaign(self.catalog)
        game.command('new', dict(faction='wu', seed=2026), 0)
        state = game.state
        game._ai_routes = self.data, {}
        with using_backend('python'):
            for owner in ('wu', 'shu', 'neutral'):
                state.cities['hefei'].owner = owner
                state.extension['diplomacy']['treaties'].pop('shu|wu', None)
                for faction in ('wu', 'shu', 'wei', 'neutral'):
                    closed = route_network.denied(game, state, faction, attacks=True)
                    self.assertEqual(closed, {key for key in self.data['transit_control']
                                     if route_network.attack_denied(game, state, faction, key)})
                with patch.object(route_network, 'denied', wraps=route_network.denied) as scan:
                    quote = game._travel_path(state, 'danyang', 'jiujiang', 'wu', 'land', adjacent=True)
                    legs = battle_reinforcements._sources(game, state, {'target': 'jiujiang'})
                    self.assertEqual(quote is not None, owner != 'shu')
                    self.assertEqual('danyang:jiujiang:land' in [r['id'] for r in legs.get('danyang', ())],
                                     owner != 'shu')
                    scan.assert_not_called()

    def test_direct_water_checks_only_matching_links_and_reads_new_permissions(self):
        game = Campaign(self.catalog)
        game.command('new', dict(faction='wu', seed=2026), 0)
        state = game.state
        treaties = state.extension['diplomacy']['treaties']
        with using_backend('python'), game._strategy_routes():
            for owner, allied, allowed in [('wu', False, True), ('shu', False, False),
                                             ('shu', True, True), ('shu', False, False)]:
                state.cities['kuaiji'].owner = owner
                treaties['shu|wu'] = state.turn + int(allied)
                with patch.object(route_network, 'denied', side_effect=AssertionError('global scan')):
                    for target, mode in [('wujun', 'river'), ('liaodong', 'sea')]:
                        quote = game._travel_path(state, 'xindu', target, 'wu', mode, adjacent=True)
                        self.assertEqual(quote is not None, allowed, (owner, allied, mode))
                    # The attack target itself is still exempt.
                    self.assertIsNotNone(game._travel_path(state, 'xindu', 'kuaiji', 'wu', 'river', adjacent=True))

    def test_one_transit_snapshot_per_query_and_live_diplomacy(self):
        from remake import defensive_coalitions, historical_campaigns as history, march_core
        game = Campaign(self.catalog)
        game.command('new', dict(faction='wu', seed=2026), 0)
        state = game.state
        pool = state.extension['diplomacy']
        treaties = pool['treaties']
        passage = pool.setdefault('passage', {})
        coalitions = pool.setdefault(defensive_coalitions.FIELD, {})
        state.cities['kuaiji'].owner = 'wei'
        treaties.pop('wei|wu', None)
        original = history.transit_owners
        with game._strategy_routes(), using_backend('rust'):
            def check(expected):
                with patch.object(history, 'transit_owners', wraps=original) as calls:
                    path = game._travel_path(state, 'xindu', 'wujun', 'wu', 'river')
                    calls.assert_called_once_with(state, 'wu')
                self.assertEqual(path is not None, expected)
                allowed = original(state, 'wu')
                projected = march_core.state_input(state, 'wu', permitted=allowed)['cities']
                for row in projected:
                    holder = state.cities[row['id']].owner
                    can_cross = history.transit_allowed(state, 'wu', holder)
                    self.assertEqual(holder in allowed, can_cross)
                    self.assertEqual(row['owner'], 'neutral' if can_cross and holder != 'wu' else holder)

            check(False)
            passage['wei|wu'] = state.turn + 1
            check(True)
            passage['wei|wu'] = state.turn
            check(False)
            treaties['wei|wu'] = state.turn + 1
            check(True)
            del treaties['wei|wu']
            coalitions['shu'] = {'members': ['wu', 'wei']}
            check(True)
            del coalitions['shu']
            check(False)
            state.cities['kuaiji'].owner = 'neutral'
            check(True)

    def test_qiantang_and_hostile_territory(self):
        from remake import logistics, march_preview
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = Campaign(self.catalog)
                game.command('new', dict(faction='wu',seed=2026),0)
                s = game.state
                game._ai_routes = self.data, {}
                def path(a,b,mode='river',attack=False):
                    return game._travel_path(s,a,b,'wu',mode,adjacent=attack)
                for dest in ('wujun','kuaiji'):
                    for a,b in (('xindu',dest),(dest,'xindu')):
                        q = path(a,b)
                        self.assertEqual(q['routes'][0]['id'],f'xindu:{dest}:river')
                for dest in ('liaodong','nanhai','hepu','jiaozhi'):
                    q = path('xindu',dest,'sea',dest=='liaodong')
                    self.assertEqual(q['routes'][0]['transfer_days'],4 if dest=='liaodong' else 3)
                self.assertIsNone(path('danyang','liaodong','sea',True))
                blocked = march_preview.preview(game,s,'danyang','liaodong',0)
                self.assertIn('guangling',blocked['restrictions'][0]['via'])
                self.assertIsNotNone(path('danyang','jiujiang','land',True))
                s.cities['hefei'].owner = 'shu'
                s.extension['diplomacy']['treaties'].pop('shu|wu',None)
                self.assertIsNone(path('danyang','jiujiang','land',True))
                s.cities['kuaiji'].owner = 'wei'
                one = route_network.denied(game,s,'wu')
                self.assertIs(one,route_network.denied(game,s,'wu'))
                self.assertIsNone(path('xindu','wujun'))
                self.assertIsNone(path('wujun','xindu'))
                self.assertIsNone(path('xindu','liaodong','sea',True))
                self.assertIsNotNone(path('xindu','kuaiji','river',True))
                policy = dict(allow_sea=True,allow_special=True)
                self.assertIsNone(logistics._safe_path(game,s,'xindu','wujun','wu','river',policy))
                assault = dict(kind='attack',target='kuaiji',owner='wu')
                relief = logistics.relief_engine(game,s,assault)
                self.assertIsNotNone(logistics._safe_path(relief,s,'xindu','wujun','wu','river',policy))
                self.assertIs(game,logistics.relief_engine(game,s,dict(assault,returning=True)))
                self.assertIsNone(path('xindu','wujun'))
                s.extension['diplomacy']['treaties']['wei|wu'] = s.turn + 1
                self.assertIsNotNone(path('xindu','wujun'))
                self.assertIsNotNone(path('danyang','jianan','sea'))
                s.extension['diplomacy']['treaties'].pop('wei|wu')
                self.assertIsNone(path('xindu','wujun'))
                s.cities['kuaiji'].owner = 'neutral'
                self.assertIsNotNone(path('xindu','wujun'))

    def test_command_and_batch_cannot_bypass_a_third_country(self):
        from remake.errors import GameError
        for backend in ('python','rust'):
            with self.subTest(backend=backend), using_backend(backend):
                game = Campaign(self.catalog)
                game.command('new',dict(faction='wu',seed=2026),0)
                town = game.state.cities['danyang']
                officer = next(i for i in town.roster.officer_ids if game.state.officers[i].troops)
                view = game._travel_view(game.state)
                self.assertIn('danyang:liaodong:sea',view['denied_transit'])
                self.assertNotIn('danyang:liaodong:sea',view['travel_quotes'])
                self.assertNotIn('danyang:jianan:sea',view['travel_quotes'])
                before = game.export_save()
                for command, target in [('depart','liaodong'),('transfer','jianan')]:
                    with self.assertRaisesRegex(GameError,'路线'):
                        game.command(command,dict(source='danyang',target=target,
                                                  officers=[officer],route_mode='sea'),game.revision)
                    self.assertEqual(before,game.export_save())
                game.command('depart',dict(source='danyang',target='jiujiang',
                                            officers=[officer],route_mode='land'),game.revision)
                attack, = game.state.extension['travel']['marches']
                self.assertEqual(attack['quote']['routes'][0]['id'],'danyang:jiujiang:land')

    def test_only_exact_predecessor_quotes_match(self):
        raw = self.routes['qiao:xiapi:river']
        current = evaluate_leg(self.data,raw,'xiapi','qiao',4)
        old = evaluate_leg(self.data,pre_passage_leg(raw),'xiapi','qiao',4)
        self.assertEqual(departure_quote(current, old),old)
        self.assertNotEqual(departure_quote(current, old),dict(old,days=old['days']+1))
        self.assertEqual(departure_quote(current, current),current)
        link = self.routes['danyang:liaodong:sea']
        self.assertEqual(pre_passage_leg(link),link)
