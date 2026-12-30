"""Map 2.2 uses real campaign orders, known roads and read-only runtime queries."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import historical_campaigns, military_map
from remake.browser_runtime import BrowserRuntime
from remake.campaign_expansion import ExpandedCampaign
from remake.errors import GameError
from test_remake_march_preview import opening


class MilitaryMapTests(TestCase):
    def test_player_and_observer_projection_tracks_same_turn_order(self):
        session = opening('208-10', 'wu')
        game = session.game
        state = game.state
        own, ally, target = (state.cities[key] for key in ('lujiang', 'jiangxia', 'hefei'))
        def fighters(city):
            return [i for i in city.roster.officer_ids if state.officers[i].troops > 0][:5]
        first, second = fighters(own), fighters(ally)
        game._queue_march(state, ally, state.cities['changsha'], second, 'attack')
        rev = session.revision
        before = session.military_map(str(rev))
        self.assertEqual((before['columns'], before['curves']), ([], {}))
        sent = sum(state.officers[i].troops for i in first)
        game.command('depart', dict(source=own.id, target=target.id, officers=first,
                     route_mode='fastest', battle_grain=200), rev)
        self.assertEqual(game.state.turn, state.turn)
        with self.assertRaises(GameError):
            session.military_map(str(rev))
        save = session.export_save()
        with patch.object(game, '_known_routes', wraps=game._known_routes) as routes, \
             patch.object(game, '_march_ids', wraps=game._march_ids) as absent:
            report = session.military_map(str(session.revision))
            self.assertEqual((routes.call_count, absent.call_count), (1, 1))
        self.assertEqual(session.export_save(), save)
        self.assertEqual(before['cities'][own.id]['active'] - report['cities'][own.id]['active'], sent)
        self.assertEqual(before['cities'][own.id]['reserves'], report['cities'][own.id]['reserves'])
        column, = report['columns']
        self.assertEqual((column['owner'], column['kind'], column['troops']), ('wu', 'attack', sent))
        self.assertEqual(column['path'], [own.id, target.id])
        self.assertTrue(report['curves'][column['legs'][0]['id']]['d'].startswith('M'))
        state = deepcopy(game.state)
        state.player = 'observer'
        observed = military_map.snapshot(game, state, session.revision)
        self.assertEqual([r['owner'] for r in observed['columns']], ['shu','wu'])
        self.assertEqual(observed['cities'], report['cities'])
        state.player = 'wu'
        order = state.extension['travel']['marches'][-1]
        order['supply']['retreat_requested'] = True
        self.assertEqual(military_map.snapshot(game,state,0)['columns'][0]['kind'], 'halt')
        order['status'] = 'returning'
        self.assertEqual(military_map.snapshot(game,state,0)['columns'][0]['kind'], 'return')
        order['kind'] = 'transfer'
        order['status'] = 'outbound'
        order['supply']['retreat_requested'] = False
        self.assertEqual(military_map.snapshot(game,state,0)['columns'][0]['kind'], 'transfer')

    def test_directed_parallel_allied_and_neutral_edges(self):
        cities = {k: SimpleNamespace(owner=v) for k,v in
                  dict(a='wu', b='wei', c='shu', d='neutral', e='wu').items()}
        state = SimpleNamespace(cities=cities, extension={'travel':{}})
        routes = [dict(mode='land', **{'from':a, 'to':b}, one_way=True)
                  for a,b in [('a','b'),('a','b'),('c','a'),('d','a'),('e','a'),('a','missing')]]
        game = SimpleNamespace(catalog=SimpleNamespace(data={'travel_hazards':{'yinping':{}}}),
                               _known_routes=lambda state:routes)
        game._directional_neighbors = lambda roads, cache: ExpandedCampaign._directional_neighbors(game,roads,cache)
        with patch.object(historical_campaigns,'allied',side_effect=lambda s,a,b:a=='shu') as allies:
            result = military_map.incoming_neighbors(game,state)
        self.assertEqual(result, {'a':[], 'b':['a'], 'c':[], 'd':[], 'e':[]})
        self.assertEqual(allies.call_count,2)

    def test_earthquake_and_reopening_change_exposure(self):
        from test_remake_historical_disasters import campaign
        run = campaign('190-01','observer',version=12)
        run.open(63996,12,'observer')
        session = run.session
        def rivals():
            return session.military_map(str(session.revision))['cities']['wuwei']['rivals']
        self.assertEqual(rivals(), [])
        run.at(2)
        self.assertIn('jincheng', rivals())

    def test_worker_rejects_stale_and_ambiguous_reads(self):
        session = opening('235-01', 'wei')
        scenario = next(iter(session.catalogs))
        runtime = BrowserRuntime({scenario:str(ROOT/'game/data/campaigns/235-01.json')},
                                 session._scenario_previews(), scenario)
        runtime.session = session
        before = runtime.dispatch_json('/api/save')['body']
        def query(params):
            return runtime.dispatch_json('/api/map-military?'+params)
        self.assertEqual(json.loads(query('revision=1')['body']), session.military_map('1'))
        self.assertEqual(query('revision=0')['status'], 409)
        for args in ('', 'revision=1&revision=1', 'revision=1&owner=wu', 'revision=9e9'):
            self.assertEqual(query(args)['status'], 400)
        self.assertEqual(before, runtime.dispatch_json('/api/save')['body'])
