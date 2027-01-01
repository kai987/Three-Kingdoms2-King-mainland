"""Browser transport parity, bounded catalog loading and isolated transactions."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake.browser_runtime import BrowserRuntime, MAX_BODY_BYTES
from remake.campaign import Catalog, digest
from remake.session import CampaignSession
from remake.preview_transport import pack as pack_previews
from campaign_fixtures import controlled_catalog


class BrowserRuntimeTests(unittest.TestCase):
    def test_process_tuning_keeps_custom_settings_and_collection_modes(self):
        from remake.session import configure_game_process
        with patch('gc.get_threshold', side_effect=[(700, 7, 9), (2000, 7, 9), (14000, 7, 9), (0, 7, 9), (800, 7, 9)]), \
                patch('gc.set_threshold') as setter:
            for _ in range(5):
                configure_game_process()
            self.assertEqual(setter.call_count, 2)
            setter.assert_called_with(36000, 7, 9)

    def test_view_containers_do_not_alias_live_cargo_and_policies(self):
        from remake.view_transport import copy_json
        row = {'journeys': [{'supply': [3, True, None]}], 'policy': {'targets': ['a', 'b']}}
        result = copy_json(row)
        self.assertEqual(result, row)
        result['policy']['targets'].clear()
        result['journeys'][0]['supply'].append(15)
        self.assertEqual(row['policy']['targets'], ['a', 'b'])
        self.assertEqual(row['journeys'][0]['supply'], [3, True, None])

    def test_worker_buffer_preserves_exact_json_and_public_save_state(self):
        from remake.campaign import _wire_state
        self.start()
        game = self.runtime.session.game
        self.assertEqual(_wire_state(game.state), game.to_dict())
        for known in ('', 'invalid'):
            original = self.runtime.dispatch_compact_json('/api/state', known=known)
            binary = self.runtime.dispatch_compact_bytes('/api/state', known=known)
            self.assertEqual(binary, dict(status=original['status'], body=original['body'].encode('utf-8')))
        self.assertEqual(_wire_state(game.state), game.to_dict())

    def test_compact_save_packs_once_and_leaves_no_live_header_references(self):
        from remake import compact_save
        self.start()
        game = self.runtime.session.game
        original = game.export_save()
        expected = compact_save.pack({k: v for k, v in original.items() if k != 'checksum'})
        with patch.object(game, 'to_dict', wraps=game.to_dict) as full_copy, patch.object(
                compact_save, 'pack', wraps=compact_save.pack) as pack:
            saved = game.export_save(compact=True)
            pack.assert_called_once()
            full_copy.assert_not_called()
        self.assertEqual(saved, dict(expected, checksum=digest(expected)))
        saved['state']['extension'].clear()
        self.assertEqual(game.export_save(), original)
        game.state.cities[next(iter(game.state.cities))].grain += 1
        self.assertNotEqual(game.export_save(compact=True)['deflate'], expected['deflate'])

    def test_compact_previews_preserve_existing_state_view(self):
        runtime = BrowserRuntime(self.paths, pack_previews(self.previews), self.identities[0])
        self.assertEqual(self.request('/api/state', runtime=runtime)[1]['catalog']['scenarios'], self.previews)

    def test_wire_previews_isolate_nested_routes_and_refresh_stale_tokens(self):
        from remake.preview_transport import unpack
        rows = deepcopy(self.previews)
        for row in rows:
            row['river_routes'] = [{'path': [[x, 4] for x in range(500)]}]
        packed = json.loads(json.dumps(pack_previews(rows)))
        slot = packed['rows'][0]['refs']['river_routes']
        decoded = unpack(packed)
        self.assertIsNot(decoded[0]['river_routes'], decoded[1]['river_routes'])
        runtime = BrowserRuntime(self.paths, packed, self.identities[0])
        packed['shared'][slot]['value'][0]['path'][0][0] = -1
        public = runtime.session.view()['catalog']['scenarios']
        public[0]['river_routes'][0]['path'][0][0] = -2
        self.assertEqual(public[1], rows[1])
        self.assertEqual(runtime.session.view()['catalog']['scenarios'], rows)

        def packet(token):
            result = runtime.dispatch_shared_bytes('/api/state', known='scenarios-v1||' + token)
            self.assertEqual(result['status'], 200)
            return json.loads(result['body'])

        with patch('remake.browser_runtime.deepcopy', side_effect=AssertionError('copied wire preview')):
            first = packet('')
        self.assertEqual(first['shared_scenarios'], rows)
        self.assertNotIn('shared_scenarios', packet(first['scenarios_token']))
        self.start(1, runtime=runtime)
        self.assertEqual(packet('0'*64)['shared_scenarios'], rows)
        self.assertEqual(self.request('/api/state', runtime=runtime)[1]['catalog']['scenarios'], rows)

    def test_wire_previews_validate_every_reference_before_copying(self):
        rows = [dict(id=key, river_routes=[[x, 4] for x in range(500)]) for key in self.paths]
        packed = pack_previews(rows)
        with patch('remake.preview_transport.MAX_EXPANDED_BYTES', 6000), \
                patch('remake.preview_transport.deepcopy') as copy:
            with self.assertRaisesRegex(ValueError, 'expansion budget'):
                BrowserRuntime(self.paths, packed, self.identities[0])
            copy.assert_not_called()
        for bad in (-1, False, len(packed['shared'])):
            packed['rows'][-1]['refs']['river_routes'] = bad
            with self.assertRaisesRegex(ValueError, 'reference'):
                BrowserRuntime(self.paths, packed, self.identities[0])

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.paths = {}
        base = controlled_catalog().data
        for index in range(3):
            data = deepcopy(base)
            identity = 'controlled-browser-' + str(index)
            data.update(id=identity, title='受控浏览器剧本' + str(index))
            path = Path(cls.directory.name) / (identity + '.json')
            path.write_text(json.dumps(data, ensure_ascii=False) + '\n', encoding='utf-8')
            cls.paths[identity] = str(path)
        cls.identities = list(cls.paths)
        original = CampaignSession([Path(path) for path in cls.paths.values()])
        cls.previews = original._scenario_previews()
        del original

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def setUp(self):
        self.runtime = BrowserRuntime(self.paths, self.previews, self.identities[0])

    def request(self, path, payload=None, *, runtime=None, method=None):
        response = (runtime or self.runtime).dispatch_json(
            path, method or ('GET' if payload is None else 'POST'),
            None if payload is None else json.dumps(payload, ensure_ascii=False))
        return response['status'], json.loads(response['body'])

    def start(self, index=0, *, runtime=None):
        runtime = runtime or self.runtime
        status, result = self.request('/api/command', dict(kind='new',
            payload=dict(scenario=self.identities[index], faction='shu', seed=2026),
            revision=runtime.session.revision), runtime=runtime)
        self.assertEqual(status, 200, result)
        return result

    def snapshot(self):
        session = self.runtime.session
        return deepcopy((session.to_dict(), session.revision, session.journal,
                         session.game.catalog.sha256))

    def test_lazy_constructor_and_full_openings_without_catalog_rescan(self):
        with patch('remake.session.Catalog', wraps=Catalog) as loader:
            runtime = BrowserRuntime(self.paths, self.previews, self.identities[0])
        self.assertEqual(loader.call_count, 1)
        self.assertEqual(list(runtime.session.catalogs), [self.identities[0]])
        with patch.object(runtime.session, '_scenario_previews',
                          wraps=runtime.session._scenario_previews) as openings:
            status, result = self.request('/api/state', runtime=runtime)
        self.assertEqual(status, 200)
        self.assertIsNone(result['game'])
        self.assertEqual(result['catalog']['scenarios'], self.previews)
        self.assertEqual(openings.call_count, 1)
        self.assertEqual(list(runtime.session.catalogs), [self.identities[0]])

    def test_disaster_batch_reaches_campaign_and_preserves_receipts_on_stale_retry(self):
        from test_remake_disaster_response import opening, proposals
        session = opening().session
        self.runtime.session = session
        ids = [i['id'] for i in proposals(session)[:2]]
        order = dict(kind='disaster_batch', revision=session.revision, payload=dict(ids=ids))
        status, view = self.request('/api/command', order)
        self.assertEqual(status, 200, view.get('error'))
        self.assertEqual(view['catalog']['command_books']['factions']['ma_teng']['used'], 2)
        saved = session.export_save(compact=True)
        self.assertEqual(self.request('/api/command', order)[0], 409)
        self.assertEqual(session.export_save(compact=True), saved)

    def test_council_worker_order_once_and_compact_roundtrip(self):
        view = self.start()
        order = dict(kind='strategy', revision=view['revision'],
                     payload=dict(action='workshop', city='xiangyang'))
        before = view['game']['cities']['xiangyang']['gold']
        status, updated = self.request('/api/command', order)
        self.assertEqual(status, 200, updated.get('error'))
        self.assertEqual(updated['game']['cities']['xiangyang']['gold'], before-150)
        self.assertEqual(updated['game']['extension']['strategy_council']['works']['xiangyang']['level'], 1)
        saved = self.runtime.dispatch_json('/api/save')['body']
        self.assertEqual(self.request('/api/command', order)[0], 409)
        self.assertEqual(self.runtime.dispatch_json('/api/save')['body'], saved)
        status, _ = self.request('/api/load', dict(save=json.loads(saved), revision=updated['revision']))
        self.assertEqual(status, 200)
        self.assertEqual(self.runtime.dispatch_json('/api/save')['body'], saved)

    def test_new_commands_and_save_bytes_match_local_campaign(self):
        local = CampaignSession([Path(self.paths[self.identities[0]])])
        local._opening_previews = deepcopy(self.previews)
        payload = dict(scenario=self.identities[0], faction='shu', seed=2026)
        expected = local.command('new', payload, 0)
        status, actual = self.request('/api/command',
            dict(kind='new', payload=payload, revision=0))
        self.assertEqual(status, 200)
        self.assertEqual(actual, expected)
        allocation = dict(city='xiangyang', officer=146, troops=250)
        expected = local.command('allocate', allocation, local.revision)
        status, actual = self.request('/api/command', dict(kind='allocate',
            payload=allocation, revision=self.runtime.session.revision))
        self.assertEqual(status, 200)
        self.assertEqual(actual, expected)
        self.assertEqual(self.runtime.dispatch_json('/api/save'), dict(status=200,
            body=json.dumps(local.export_save(), ensure_ascii=False, allow_nan=False)))
        saved = self.runtime.dispatch_json('/api/save')['body']
        status, _ = self.request('/api/load', dict(save=json.loads(saved),
                                                  revision=self.runtime.session.revision))
        self.assertEqual(status, 200)
        self.assertEqual(self.runtime.dispatch_json('/api/save')['body'], saved)

    def test_optional_campaign_id_round_trips_through_save_and_cached_view(self):
        legacy = self.start()
        legacy_save = self.runtime.session.export_save()
        self.assertNotIn('campaign_id', legacy_save['state']['extension'])
        payload = dict(scenario=self.identities[0], faction='shu', seed=2026)
        for ident in ('ab' * 16, 'cd' * 16):
            request = dict(kind='new', payload=dict(payload, campaign_id=ident),
                           revision=self.runtime.session.revision)
            status, new = self.request('/api/command', request)
            self.assertEqual(status, 200, new)
            self.assertEqual(new['game']['extension']['campaign_id'], ident)
            self.assertEqual(new['game']['rng'], legacy['game']['rng'])
            self.assertEqual(self.runtime.session.export_save()['state']['extension']['campaign_id'], ident)
            if ident == 'ab' * 16:
                first_save = self.runtime.session.export_save()

        invalid = deepcopy(first_save)
        invalid['state']['extension']['campaign_id'] = 'AB' * 16
        invalid['checksum'] = digest({key: value for key, value in invalid.items() if key != 'checksum'})
        before = self.snapshot()
        revision = self.runtime.session.revision
        for path, request in (
                ('/api/command', dict(kind='new', payload=dict(payload, campaign_id=None), revision=revision)),
                ('/api/load', dict(save=invalid, revision=revision))):
            status, _ = self.request(path, request)
            self.assertEqual(status, 400)
            self.assertEqual(self.snapshot(), before)

        for saved in (first_save, legacy_save):
            status, restored = self.request('/api/load', dict(save=saved, revision=self.runtime.session.revision))
            self.assertEqual(status, 200, restored)
            self.assertEqual(self.runtime.session.export_save(), saved)
            cached = self.runtime.dispatch_json('/api/state', _known='')
            self.assertEqual(cached['status'], 200)
            self.assertEqual(json.loads(cached['body'])['view']['game']['extension'],
                             saved['state']['extension'])

    def test_preview_and_march_reads_do_not_draw_rng_or_change_current_game(self):
        self.start()
        before = self.snapshot()
        for identity in self.identities:
            status, result = self.request('/api/city-preview?scenario=' + identity + '&city=xiangyang')
            self.assertEqual(status, 200)
            self.assertEqual(result['scenario'], identity)
            status, config = self.request('/api/march-config?scenario=' + identity)
            self.assertEqual(status, 200)
            self.assertIn('travel_routes', config)
            self.assertEqual(self.snapshot(), before)
        status, result = self.request('/api/march-status')
        self.assertEqual(status, 200)
        self.assertEqual(result['engine'], 'python')
        self.assertEqual(self.snapshot(), before)

    def test_paid_city_allocation_and_precise_close_reach_the_real_worker_api(self):
        view=self.start()
        def command(kind, **payload):
            status,result=self.request('/api/command',dict(kind=kind,payload=payload,
                revision=self.runtime.session.revision))
            self.assertEqual(status,200,result)
            return result
        city=view['game']['cities']['xiangyang'];first,second=city['roster']['officer_ids'][:2]
        view=command('allocate',city='xiangyang',officer=first,troops=200,flow=None)
        active=view['catalog']['command_books']['factions']['shu']['allocation_flow']
        view=command('allocate',city='xiangyang',officer=second,troops=220,flow=active['id'])
        self.assertEqual(view['catalog']['command_books']['factions']['shu']['used'],1)
        saved=self.runtime.dispatch_json('/api/save')['body']
        status,_=self.request('/api/load',dict(save=json.loads(saved),revision=self.runtime.session.revision))
        self.assertEqual(status,200)
        self.assertEqual(self.runtime.dispatch_json('/api/save')['body'],saved)
        view=command('allocation_close',city='xiangyang',flow=active['id'])
        self.assertNotIn('allocation_flow',view['catalog']['command_books']['factions']['shu'])
        self.assertEqual(view['catalog']['command_books']['factions']['shu']['used'],1)

    def test_tactical_move_and_side_end_reach_the_domain_through_the_fixed_worker_api(self):
        view=self.start()
        def command(kind, **payload):
            status,value=self.request('/api/command',dict(kind=kind,payload=payload,
                revision=self.runtime.session.revision))
            self.assertEqual(status,200,value)
            return value
        view=command('depart',source='xiangyang',target='nanyang',officers=[146])
        for _ in range(20):
            phase=view['game']['phase']
            if phase=='battle':break
            if phase=='city':view=command('end_turn')
            elif phase=='ai':view=command('ai',turn=view['game']['turn'])
            elif phase=='arrivals':view=command('arrivals')
            else:self.fail('Unexpected phase before the real arrival: '+phase)
        self.assertEqual(view['game']['phase'],'battle')
        while view['catalog']['battle_tactical'].get('placement',{}).get('pending'):
            placement=view['catalog']['battle_tactical']['placement']
            battle=view['game']['battle'];actor=placement['actor']
            point=battle['extended']['tactical']['positions'][str(actor)]
            view=command('battle_place',battle_id=battle['id'],actor=actor,**point)
        battle=view['game']['battle']
        reachable=view['catalog']['battle_tactical']['actors']['146']['reachable']
        destination=min(reachable,key=lambda p:(p['cost'],p['y'],p['x']))
        before=deepcopy(view['game'])
        view=command('battle_move',battle_id=battle['id'],actor=146,
            x=destination['x'],y=destination['y'])
        tactical=view['game']['battle']['extended']['tactical']
        self.assertEqual(tactical['positions']['146'],{key:destination[key] for key in ('x','y')})
        self.assertEqual(tactical['points']['attackers'],
            before['battle']['extended']['tactical']['points']['attackers']-destination['cost'])
        self.assertEqual(view['game']['rng'],before['rng'])
        view=command('battle_wait',battle_id=battle['id'])
        self.assertEqual(view['game']['battle']['extended']['tactical']['side'],'attackers')
        self.assertGreater(view['game']['battle']['round'],before['battle']['round'])

    def test_cache_never_evicts_active_game_and_is_bounded_at_two(self):
        self.start()
        cache = self.runtime.session.catalogs
        for identity in [self.identities[1], self.identities[2], self.identities[1]]:
            status, _ = self.request('/api/march-config?scenario=' + identity)
            self.assertEqual(status, 200)
            self.assertEqual(len(cache), 2)
            self.assertIn(self.identities[0], cache)
            self.assertIn(identity, cache)
        self.start(2)
        self.assertEqual(self.runtime.session.game.catalog.data['id'], self.identities[2])
        self.assertEqual(len(cache), 2)
        self.request('/api/march-config?scenario=' + self.identities[1])
        self.assertEqual(set(cache), {self.identities[2], self.identities[1]})
        self.start(1)
        self.assertEqual(self.runtime.session.game.catalog.data['id'], self.identities[1])
        self.assertEqual(len(cache), 2)
        self.assertEqual(self.request('/api/state')[1]['catalog']['scenarios'], self.previews)

    def test_cross_scenario_load_retains_catalog_identity_and_rng(self):
        self.start(1)
        save = self.runtime.dispatch_json('/api/save')['body']
        self.start(2)
        self.start(0)
        self.assertNotIn(self.identities[1], self.runtime.session.catalogs)
        status, _ = self.request('/api/load', dict(save=json.loads(save),
            revision=self.runtime.session.revision))
        self.assertEqual(status, 200)
        self.assertEqual(self.runtime.dispatch_json('/api/save')['body'], save)
        self.assertEqual(self.runtime.session.game.catalog.data['id'], self.identities[1])
        self.assertEqual(len(self.runtime.session.catalogs), 2)

    def test_two_workers_have_independent_games_and_revisions(self):
        other = BrowserRuntime(self.paths, self.previews, self.identities[0])
        baseline = other.dispatch_json('/api/state')
        self.start()
        self.assertEqual(other.dispatch_json('/api/state'), baseline)
        self.assertEqual(other.session.revision, 0)
        self.assertIsNone(other.session.game.state)

    def test_encoded_view_reuses_static_equipment_and_returns_detached_json(self):
        self.start()
        from remake import equipment
        from remake import view_transport
        with patch.object(equipment, 'initial_view', wraps=equipment.initial_view) as initial:
            status, web = self.request('/api/state')
            self.assertEqual(status, 200)
            self.assertEqual(initial.call_count, 0)  # Warmed by the new-game view.
        self.assertFalse(view_transport.encoding())
        normal = self.runtime.session.view()
        self.assertEqual(json.loads(json.dumps(normal)), web)
        web['game']['extension']['travel']['marches'].append('changed')
        normal['game']['extension']['travel']['marches'].append('changed')
        self.assertNotIn('changed', self.runtime.session.game.state.extension['travel']['marches'])

    def test_failed_commands_and_loads_keep_state_rng_revision_and_game(self):
        self.start()
        before = self.snapshot()
        game = self.runtime.session.game
        invalid = self.runtime.session.export_save()
        invalid['scenario'] = self.identities[1]
        invalid['checksum'] = 'invalid'
        cases = [
            ('/api/command', dict(kind='new', payload=dict(scenario='unknown', faction='shu', seed=1), revision=1), 400),
            ('/api/command', dict(kind='new', payload=dict(scenario=self.identities[1], faction='missing', seed=1), revision=1), 400),
            ('/api/command', dict(kind='allocate', payload=dict(city='nanyang', officer=146, troops=250), revision=1), 400),
            ('/api/command', dict(kind='allocate', payload=dict(city='xiangyang', officer=146, troops=250), revision=0), 409),
            ('/api/load', dict(save=invalid, revision=1), 400),
            ('/api/load', dict(save=self.runtime.session.export_save(), revision=0), 409),
        ]
        for path, payload, expected in cases:
            with self.subTest(path=path, payload=payload.get('kind')):
                status, result = self.request(path, payload)
                self.assertEqual(status, expected, result)
                self.assertIs(self.runtime.session.game, game)
                self.assertEqual(self.snapshot(), before)

    def test_intact_old_save_and_corrupt_save_have_different_errors(self):
        self.start()
        before = self.snapshot()
        active = self.runtime.session.game
        identity = self.identities[1]
        old_catalog = json.loads(Path(self.paths[identity]).read_bytes())
        old_catalog['title'] += '・旧版'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'old.json'
            path.write_text(json.dumps(old_catalog, ensure_ascii=False), encoding='utf-8')
            old_session = CampaignSession([path])
            old_session.command('new', dict(faction='shu', seed=7), 0)
            old = old_session.export_save()

        corrupt = deepcopy(old)
        corrupt['state']['seed'] += 1
        corrupt_scenario = dict(old, scenario='unknown')
        for save, error in (
                (old, '此存档与当前剧本版本不兼容。请使用创建存档时的游戏版本。'),
                (corrupt, '存档无效，当前进度未改变。'),
                (corrupt_scenario, '存档无效，当前进度未改变。')):
            with self.subTest(error=error, scenario=save['scenario']):
                status, result = self.request('/api/load', dict(save=save, revision=active.revision))
                self.assertEqual((status, result), (400, {'error': error}))
                self.assertIs(self.runtime.session.game, active)
                self.assertEqual(self.snapshot(), before)

    def test_unknown_paths_methods_and_query_ambiguity_are_rejected(self):
        self.start()
        before = self.snapshot()
        identity = self.identities[0]
        paths = [
            '/api/cloud-config', '/api/python', '/api/../state', '//api/state',
            'https://evil.example/api/state', '/api/state#x', '/api/state#', '/api/state?',
            '/api/state?x=1', '/api/state\n', '/api/state\\',
            '/api/march-config', '/api/march-config?scenario=' + identity + '&scenario=' + identity,
            '/api/march-config?scenario=' + identity + '&extra=1',
            '/api/march-config?scenario=%ZZ', '/api/march-config?scenario=%ff',
            '/api/march-config?scenario=../../private',
            '/api/city-preview?scenario=' + identity,
            '/api/city-preview?scenario=' + identity + '&city=xiangyang&city=xiangyang',
            '/api/city-preview?scenario=' + identity + '&city=unknown',
            '/api/state?' + 'a' * 2048,
        ]
        for path in paths:
            with self.subTest(path=path):
                status, _ = self.request(path)
                self.assertIn(status, (400, 404))
                self.assertEqual(self.snapshot(), before)
        for path, method in [('/api/state', 'POST'), ('/api/command', 'GET'),
                             ('/api/load', 'DELETE'), ('/api/state', 'get')]:
            self.assertEqual(self.runtime.dispatch_json(path, method)['status'], 405)
        self.assertEqual(self.runtime.dispatch_json('/api/state', 'GET', '{}')['status'], 400)
        self.assertEqual(self.snapshot(), before)

    def test_strict_json_shapes_numbers_duplicates_depth_and_size(self):
        self.start()
        before = self.snapshot()
        invalid = [
            None, {}, '[]', '{}', 'null', '{', b'\xff',
            '{"kind":"new","kind":"ai","payload":{},"revision":1}',
            '{"kind":"ai","payload":{"turn":NaN},"revision":1}',
            '{"kind":"ai","payload":{"turn":Infinity},"revision":1}',
            '{"kind":"ai","payload":{"turn":1e9999},"revision":1}',
            '{"kind":"ai","payload":{},"revision":true}',
            '{"kind":"exec","payload":{},"revision":1}',
            '{"kind":"ai","payload":[],"revision":1}',
            '{"kind":"ai","payload":{},"revision":1,"exec":"ignored"}',
            '{"kind":"ai","payload":' + '[' * 65 + '0' + ']' * 65 + ',"revision":1}',
            '"' + 'a' * MAX_BODY_BYTES + '"', '\ud800',
        ]
        for body in invalid:
            with self.subTest(body_type=type(body).__name__):
                result = self.runtime.dispatch_json('/api/command', 'POST', body)
                self.assertIn(result['status'], (400, 413))
                self.assertEqual(self.snapshot(), before)
        for body in ('{}', '{"save":{},"revision":true}',
                     '{"save":[],"revision":1}', '{"save":{},"revision":1,"extra":0}'):
            self.assertEqual(self.runtime.dispatch_json('/api/load', 'POST', body)['status'], 400)
        self.assertEqual(self.snapshot(), before)

    def test_missing_download_and_wrong_catalog_never_replace_current_game(self):
        paths = dict(self.paths)
        paths[self.identities[1]] = str(Path(self.directory.name) / 'not-yet-downloaded.json')
        runtime = BrowserRuntime(paths, self.previews, self.identities[0])
        self.start(runtime=runtime)
        before = runtime.dispatch_json('/api/save')
        status, result = self.request('/api/march-config?scenario=' + self.identities[1], runtime=runtime)
        self.assertEqual(status, 503)
        self.assertNotIn(self.directory.name, json.dumps(result))
        self.assertEqual(runtime.dispatch_json('/api/save'), before)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'wrong.json'
            path.write_bytes(Path(self.paths[self.identities[0]]).read_bytes())
            paths[self.identities[1]] = str(path)
            runtime = BrowserRuntime(paths, self.previews, self.identities[0])
            self.assertEqual(runtime.dispatch_json('/api/march-config?scenario=' + self.identities[1])['status'], 503)
            self.assertEqual(list(runtime.session.catalogs), [self.identities[0]])

    def test_configuration_does_not_load_unlisted_or_mutate_caller_previews(self):
        previews = deepcopy(self.previews)
        runtime = BrowserRuntime(self.paths, previews, self.identities[0])
        previews[0]['city_names']['nanyang'] = 'corrupted'
        self.assertEqual(self.request('/api/state', runtime=runtime)[1]['catalog']['scenarios'], self.previews)
        for paths, rows, initial in [
            ({}, self.previews, self.identities[0]),
            (self.paths, self.previews[:-1], self.identities[0]),
            (self.paths, self.previews + [self.previews[0]], self.identities[0]),
            (self.paths, self.previews, 'unlisted'),
            ({**self.paths, self.identities[1]: 'relative.json'}, self.previews, self.identities[0]),
        ]:
            with self.assertRaises(ValueError):
                BrowserRuntime(paths, rows, initial)

    def test_python_backend_is_forced_without_changing_host_environment(self):
        with patch.dict('os.environ', {'MARCH_CORE_BACKEND': 'rust'}), \
             patch('remake.march_core._load', side_effect=AssertionError('native adapter was used')):
            runtime = BrowserRuntime(self.paths, self.previews, self.identities[0])
            self.start(runtime=runtime)
            self.assertEqual(runtime.dispatch_json('/api/march-status')['status'], 200)

    def test_stale_completed_ai_retry_retains_domain_idempotency(self):
        self.start()
        turn = self.runtime.session.game.state.turn
        status, _ = self.request('/api/command', dict(kind='end_turn', payload={},
            revision=self.runtime.session.revision))
        self.assertEqual(status, 200)
        payload = dict(kind='ai', payload=dict(turn=turn), revision=self.runtime.session.revision)
        status, _ = self.request('/api/command', payload)
        self.assertEqual(status, 200)
        before = self.snapshot()
        status, _ = self.request('/api/command', payload)
        self.assertEqual(status, 200)
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
