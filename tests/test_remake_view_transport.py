"""Compact worker views hydrate exactly; legacy transport and saves stay intact."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'source'))
from remake.browser_runtime import BrowserRuntime
from remake.campaign import digest
from remake.session import CampaignSession
from remake.view_transport import ViewTransport
import remake.session as sessions
from campaign_fixtures import controlled_catalog


def hydrate(packet, cached=None, quotes=None, scenarios=None):
    if packet.get('transport') != 'tk2-view-v1':
        return packet
    fixed = packet.get('static_catalog', cached)
    by_id = {str(row['id']): row for row in fixed['library']}
    view = deepcopy(packet['view'])
    view['catalog'] = dict(fixed, **view['catalog'])
    if 'scenarios_token' in packet:
        view['catalog']['scenarios'] = packet.get('shared_scenarios', scenarios)
    if 'travel_quotes' not in packet['view']['catalog']:
        view['catalog']['travel_quotes'] = quotes if quotes is not None else fixed['travel_quotes']
    view['catalog']['library'] = [dict(by_id[str(row['id'])], **row) for row in packet['view']['catalog']['library']]
    return view


class ViewTransportTests(unittest.TestCase):
    def setUp(self):
        catalog = controlled_catalog()
        with patch.object(sessions, 'Catalog', return_value=catalog):
            self.session = CampaignSession([ROOT/'controlled.json'])
        self.transport = ViewTransport()
        self.sha = catalog.sha256

    def test_one_opening_snapshot_only_inside_locked_encoding(self):
        from remake.view_transport import encoding_response
        session = CampaignSession([ROOT/'game/data/campaigns/208-10.json'], record_journal=False)
        ordinary = session.view()['catalog']
        self.assertEqual(ordinary['world_pack'], deepcopy(session._world_pack))
        self.assertIsNot(ordinary['world_pack'], session._world_pack)
        ordinary['world_pack']['factions'][0]['name'] = 'edited'
        ordinary['scenarios'][0]['initial_owners'].clear()
        with session.lock, encoding_response():
            for _ in range(2):
                catalog = session.view()['catalog']
                self.assertIs(catalog['scenarios'], session._opening_previews)
                self.assertIs(catalog['world_pack'], session._world_pack)
                self.assertNotEqual(catalog['world_pack']['factions'][0]['name'], 'edited')
                self.assertTrue(catalog['scenarios'][0]['initial_owners'])
        self.assertIsNot(session.view()['catalog']['scenarios'], session._opening_previews)

    def test_full_and_cached_views_are_identical_after_real_commands(self):
        first = self.session.view()
        packet = self.transport.pack(first, self.sha)
        fixed = deepcopy(packet['static_catalog'])
        fixed['travel_quotes'] = first['catalog']['travel_quotes']
        self.assertEqual(hydrate(packet), first)
        token = packet['catalog_token']+':'+packet['quote_token']
        self.session.command('new', dict(faction='shu', seed=2026), 0)
        saved = self.session.export_save()
        initial_game = self.transport.pack(self.session.view(), self.sha, token)
        fixed['travel_quotes'] = self.session.view()['catalog']['travel_quotes']
        token = initial_game['catalog_token']+':'+initial_game['quote_token']
        for operation in (lambda: self.session.view(), lambda: self.session.command('allocate',
                          dict(city='xiangyang', officer=146, troops=200), self.session.revision)):
            value = operation()
            wire = self.transport.pack(value, self.sha, token)
            self.assertNotIn('static_catalog', wire)
            self.assertIn('quote_token', wire)
            self.assertEqual(hydrate(wire, fixed), value)
            self.assertLess(len(json.dumps(wire)), len(json.dumps(value)) * .6)
        before = self.session.export_save()
        self.transport.pack(self.session.view(), self.sha, token)
        self.assertEqual(self.session.export_save(), before)
        self.session.load_save(saved, self.session.revision)
        self.assertEqual(self.session.export_save(), saved)

    def test_unknown_or_evicted_tokens_resend_static_data_without_losing_dynamic_people(self):
        value = self.session.view()
        p = self.transport.pack(value, 'a')
        self.assertIn('static_catalog', self.transport.pack(value, 'a', 'unknown'))
        changed = deepcopy(value)
        changed['catalog']['library'][0].update(faction='shu', alive=True, year_state='retired', location='nanyang', politics=87)
        self.assertEqual(hydrate(self.transport.pack(changed, 'a', p['catalog_token']), p['static_catalog']), changed)
        for key in ('b', 'c'):
            self.transport.pack(value, key)
        self.assertEqual(len(self.transport.catalogs), 2)
        self.assertEqual(hydrate(self.transport.pack(value, 'a')), value)
        self.assertEqual(self.transport.pack({'error': 'no'}, 'a'), {'error': 'no'})

    def test_cached_packet_round_trips_optional_retirement_and_rule_changes(self):
        value = self.session.view()
        cached = self.transport.pack(value, self.sha)
        for reason in ('whereabouts_unknown', None, 'whereabouts_unknown'):
            row = value['catalog']['library'][0]
            if reason is None:
                row.pop('retirement_reason', None)
            else:
                row['retirement_reason'] = reason
            wire = self.transport.pack(value, self.sha, cached['catalog_token'])
            hydrated = hydrate(wire, cached['static_catalog'])
            self.assertEqual(hydrated['catalog']['library'][0].get('retirement_reason'), reason)
            self.assertEqual(hydrated, value)
        for cost in (10, 1, 10):
            value['catalog']['rules'] = dict(value['catalog']['rules'], recruit_grain_per_100=cost)
            wire = self.transport.pack(value, self.sha, cached['catalog_token'])
            self.assertEqual(hydrate(wire, cached['static_catalog'])['catalog']['rules'], value['catalog']['rules'])

    def test_changed_ice_requotes_effective_routes_even_at_same_saved_tick(self):
        from remake import winter_weather
        from remake.campaign import Campaign, Catalog
        game = Campaign(Catalog(ROOT / 'game/data/campaigns/200-01.json'))
        with winter_weather.experiment(5):
            game.state = game._new('wei', 2026)
        state = game.state
        pool = state.extension[winter_weather.POOL]
        rivers = [r for r in game._known_routes(state) if r.get('river_segments')
                  and r['river_segments'][0]['reach_id'] in pool['ice']]
        # Pick a real river from the graph and place its origin under the player.
        river = rivers[0]
        state.cities[river['from']].owner = state.player
        reach = river['river_segments'][0]['reach_id']
        def packet_view():
            return dict(revision=1, game=game.to_dict(),
                        catalog=dict(library=[], **game._python_travel_view(state)))
        pool['ice'][reach]['state'] = 0
        before = packet_view()
        cached = self.transport.pack(before, self.sha)
        pool['ice'][reach]['state'] = 3
        after = packet_view()
        self.assertNotEqual(before['catalog']['travel_quotes'], after['catalog']['travel_quotes'])
        token = cached['catalog_token'] + ':' + cached['quote_token']
        wire = self.transport.pack(after, self.sha, token)
        self.assertNotEqual(wire['quote_token'], cached['quote_token'])
        self.assertEqual(hydrate(wire, cached['static_catalog'], before['catalog']['travel_quotes']), after)

    def test_newly_founded_factions_are_dynamic_even_with_the_same_catalog_token(self):
        before = self.session.view()
        packet = self.transport.pack(before, self.sha)
        self.assertNotIn('factions', packet['static_catalog'])
        after = deepcopy(before)
        after['catalog']['factions'].append(dict(id='newly-founded', name='新勢力', city='xiangyang'))
        wire = self.transport.pack(after, self.sha, packet['catalog_token'])
        self.assertNotIn('static_catalog', wire)
        self.assertEqual(hydrate(wire, packet['static_catalog']), after)

    def test_quote_cache_ignores_only_fields_that_do_not_change_routes(self):
        self.session.command('new', dict(faction='shu', seed=2026), 0)
        baseline = self.session.view()
        first = self.transport.pack(baseline, self.sha)
        self.assertEqual(hydrate(first), baseline)
        known = first['catalog_token'] + ':' + first['quote_token']
        city_id = next(iter(baseline['game']['cities']))
        officer_id = next(iter(baseline['game']['officers']))
        changes = {
            'troops': lambda view: view['game']['officers'][officer_id].update(troops=17),
            'gold': lambda view: view['game']['cities'][city_id].update(gold=9876),
            'day': lambda view: view['game'].update(day=21),
            'phase': lambda view: view['game'].update(phase='ai'),
            'unrelated_alliance': lambda view: view['catalog'].setdefault('non_aggression', []).append(['wei', 'wu']),
            'revision': lambda view: view.update(revision=view['revision'] + 7),
        }
        for name, change in changes.items():
            with self.subTest(change=name):
                value = deepcopy(baseline)
                change(value)
                packet = self.transport.pack(value, self.sha, known)
                self.assertEqual(packet['quote_token'], first['quote_token'])
                self.assertNotIn('travel_quotes', packet['view']['catalog'])
                self.assertNotIn('static_catalog', packet)
                self.assertEqual(hydrate(packet, first['static_catalog'],
                    baseline['catalog']['travel_quotes']), value,
                    'only repeated wire data is omitted; all changed state survives hydration')
        before = self.session.export_save()
        self.transport.pack(self.session.view(), self.sha, known)
        self.assertEqual(self.session.export_save(), before, 'quote negotiation does not change save or RNG')

    def test_every_route_context_change_resends_quotes_and_hydrates_fully(self):
        self.session.command('new', dict(faction='shu', seed=2026), 0)
        baseline = self.session.view()
        first = self.transport.pack(baseline, self.sha)
        known = first['catalog_token'] + ':' + first['quote_token']
        city_id = next(iter(baseline['game']['cities']))
        changes = {
            'year': lambda view: view['game'].update(year=218),
            'month': lambda view: view['game'].update(month=7),
            'owner': lambda view: view['game']['cities'][city_id].update(owner='wu'),
            'allied_transit': lambda view: view['catalog'].setdefault('non_aggression', []).append(['shu', 'wei']),
            'new_city': lambda view: view['game']['cities'].update(newly_founded=dict(
                baseline['game']['cities'][city_id], id='newly_founded')),
            'player': lambda view: view['game'].update(player='wei'),
            'discovered_route': lambda view: view['game']['extension']['travel']['discovered'].append('sea:new-link'),
            'source_sha': lambda view: None,
        }
        for name, change in changes.items():
            with self.subTest(change=name):
                value = deepcopy(baseline)
                change(value)
                # Distinct route results make stale reuse visible even when the
                # controlled map would happen to retain the same shortest path.
                value['catalog']['travel_quotes'] = {'context': name, 'days': 4}
                source = self.sha + '-changed' if name == 'source_sha' else self.sha
                packet = self.transport.pack(value, source, known)
                self.assertNotEqual(packet['quote_token'], first['quote_token'])
                self.assertEqual(packet['view']['catalog']['travel_quotes'], value['catalog']['travel_quotes'])
                self.assertEqual(hydrate(packet, first['static_catalog'],
                    baseline['catalog']['travel_quotes']), value)
        # The former one-part token still avoids repeated immutable metadata,
        # but cannot claim to have cached the new quote context.
        legacy = self.transport.pack(baseline, self.sha, first['catalog_token'])
        self.assertNotIn('static_catalog', legacy)
        self.assertIn('travel_quotes', legacy['view']['catalog'])
        self.assertEqual(hydrate(legacy, first['static_catalog']), baseline)

    def test_scenario_switch_and_unknown_cache_resend_static_catalog(self):
        first_view = self.session.view()
        first = self.transport.pack(first_view, 'source-a')
        first_known = first['catalog_token'] + ':' + first['quote_token']
        other = deepcopy(first_view)
        other['catalog'].update(scenario_id='other-scenario', title='另一個劇本')
        other['catalog']['library'][0]['virtue'] = 86
        switched = self.transport.pack(other, 'source-b', first_known)
        self.assertIn('static_catalog', switched)
        self.assertNotEqual(switched['catalog_token'], first['catalog_token'])
        self.assertIn('travel_quotes', switched['view']['catalog'])
        self.assertEqual(hydrate(switched), other)
        back = self.transport.pack(first_view, 'source-a',
            switched['catalog_token'] + ':' + switched['quote_token'])
        self.assertIn('static_catalog', back, 'a changed scenario sends the metadata the caller lacks')
        self.assertEqual(hydrate(back), first_view)
        for known in ('', 'unknown-cache', '0' * 64 + ':' + '1' * 64):
            with self.subTest(known=known):
                recovered = self.transport.pack(first_view, 'source-a', known)
                self.assertIn('static_catalog', recovered)
                self.assertIn('travel_quotes', recovered['view']['catalog'])
                self.assertEqual(hydrate(recovered), first_view)
        self.transport.pack(other, 'source-b')
        self.transport.pack(other, 'source-c')
        self.assertNotIn('source-a', self.transport.catalogs)
        reloaded = self.transport.pack(first_view, 'source-a', '')
        self.assertIn('static_catalog', reloaded)
        self.assertEqual(hydrate(reloaded), first_view)

    def test_shared_scenarios_are_independent_of_scenario_catalogs_and_resend_on_a_stale_token(self):
        current = self.session.view()
        previews = self.session._opening_previews
        first = self.transport.pack(current, 'source-a', known_scenarios='', scenario_previews=previews)
        token = first['scenarios_token']
        self.assertNotIn('scenarios', first['static_catalog'])
        self.assertEqual(hydrate(first), current)
        switched = deepcopy(current)
        switched['catalog']['title'] = 'Another scenario'
        with patch('remake.view_transport.hashlib.sha256',
                   wraps=hashlib.sha256) as hashed:
            warm = self.transport.pack(switched, 'source-b', known_scenarios=token, scenario_previews=previews)
            self.assertEqual(hashed.call_count, 2, 'Only the new scenario catalog and route key are hashed')
        self.assertEqual(warm['scenarios_token'], token)
        self.assertNotIn('shared_scenarios', warm)
        self.assertEqual(hydrate(warm, scenarios=first['shared_scenarios']), switched)
        self.assertEqual(hydrate(self.transport.pack(switched, 'source-b')), switched)
        stale = self.transport.pack(switched, 'source-b', known_scenarios='0' * 64, scenario_previews=previews)
        self.assertEqual(stale['shared_scenarios'], switched['catalog']['scenarios'])

    def test_runtime_version_change_refreshes_shared_scenarios_and_leaves_saves_intact(self):
        runtime = object.__new__(BrowserRuntime)
        runtime.session = self.session
        runtime._view_transport = ViewTransport()
        self.session.command('new', dict(faction='shu', seed=2026), 0)
        saved = runtime.dispatch_json('/api/save')

        first = json.loads(runtime.dispatch_compact_json('/api/state', known='scenarios-v1||')['body'])
        known = f"scenarios-v1|{first['catalog_token']}:{first['quote_token']}|{first['scenarios_token']}"
        warm = json.loads(runtime.dispatch_compact_json('/api/state', known=known)['body'])
        self.assertNotIn('shared_scenarios', warm)
        catalog = dict(first['static_catalog'], travel_quotes=first['view']['catalog']['travel_quotes'])
        self.assertEqual(hydrate(warm, catalog, scenarios=first['shared_scenarios']),
                         json.loads(runtime.dispatch_json('/api/state')['body']))

        self.session._opening_previews = [dict(row, title=row['title']+' revised')
                                          for row in self.session._opening_previews]
        changed = json.loads(runtime.dispatch_compact_json('/api/state', known=known)['body'])
        self.assertNotEqual(changed['scenarios_token'], first['scenarios_token'])
        self.assertNotIn('static_catalog', changed)
        self.assertEqual(hydrate(changed, catalog), json.loads(runtime.dispatch_json('/api/state')['body']))
        self.assertEqual(runtime.dispatch_json('/api/save'), saved)
        for bad in ('scenarios-v1|', 'scenarios-v1|invalid|', 'scenarios-v1||stale',
                    'scenarios-v1||'+'1'*64+'|extra'):
            with self.subTest(known=bad):
                self.assertEqual(runtime.dispatch_compact_json('/api/state', known=bad)['status'], 400)

    def test_shared_bytes_keep_the_complete_legacy_response_available(self):
        runtime = object.__new__(BrowserRuntime)
        runtime.session = self.session
        runtime._view_transport = ViewTransport()
        self.session.command('new', dict(faction='shu', seed=2026), 0)
        before = self.session.game.export_save()
        full = json.loads(runtime.dispatch_compact_bytes('/api/state')['body'])
        shared = json.loads(runtime.dispatch_shared_bytes('/api/state')['body'])
        self.assertNotIn('convoys_from_ledger', full)
        self.assertTrue(shared.pop('convoys_from_ledger'))
        self.assertNotIn('convoys', shared['view']['catalog']['logistics'])
        shared['view']['catalog']['logistics']['convoys'] = shared['view']['game']['extension']['logistics']['convoys']
        self.assertEqual(shared, full)
        self.assertEqual(self.session.game.export_save(), before)

    def test_runtime_legacy_and_compact_paths_preserve_raw_saves_rng_and_errors(self):
        runtime = object.__new__(BrowserRuntime)
        runtime.session = self.session
        runtime._view_transport = ViewTransport()
        full = runtime.dispatch_json('/api/state')
        packet = json.loads(runtime.dispatch_compact_json('/api/state')['body'])
        self.assertEqual(hydrate(packet), json.loads(full['body']))
        body = json.dumps(dict(kind='new', payload=dict(faction='shu', seed=2026), revision=0))
        self.assertEqual(runtime.dispatch_compact_json('/api/command', 'POST', body, 'bad')['status'], 400)
        self.assertIsNone(self.session.game.state)
        # This controlled runtime does not need scenario loading for non-new commands.
        self.session.command('new', dict(faction='shu', seed=2026), 0)
        saved = runtime.dispatch_json('/api/save')
        self.assertEqual(runtime.dispatch_compact_json('/api/save'), saved)
        state_hash = digest(self.session.to_dict())
        body = json.dumps(dict(kind='allocate', payload=dict(city='xiangyang', officer=146, troops=200), revision=-1))
        self.assertEqual(runtime.dispatch_compact_json('/api/command', 'POST', body)['status'], 409)
        self.assertEqual(digest(self.session.to_dict()), state_hash)
        self.assertEqual(runtime.dispatch_compact_json('/api/save'), saved)

if __name__ == '__main__':
    unittest.main()
