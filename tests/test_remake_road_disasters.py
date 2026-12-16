"""Disaster 1.0 uses real campaign roads and calendar seeds, without a debug command."""
from copy import deepcopy
from pathlib import Path
import sys
from unittest import TestCase
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from remake import ai_core, civil_staff, march_core, road_disasters as rd, route_network, seismic
from remake.campaign import digest
from remake.errors import GameError
from remake.session import CampaignSession
from remake.view_transport import ViewTransport


class RoadDisasters(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.session = CampaignSession([ROOT/'game/data/campaigns/190-01.json'], record_journal=False)

    def open(self, seed=212740, version=1, faction='liu_yan', **options):
        s = self.session
        payload = dict(scenario=next(iter(s.catalogs)), seed=seed, faction=faction, **options)
        if version is not None:
            payload[rd.FIELD] = version
        return s.command('new', payload, s.revision)

    def advance(self):
        game = self.session.game
        state = game.state
        game._complete_turn(state)
        game._spawn_eligible(state)
        game._reconcile_factions(state)
        civil_staff.synchronize(game, state, monthly=state.day == 1)
        game.validate(state)

    def reload(self, compact=False):
        s = self.session
        before = s.export_save()
        s.load_save(s.export_save(compact=True) if compact else before, s.revision)
        self.assertEqual(s.export_save(), before)

    def test_no_change_to_legacy_saves_or_rng(self):
        s = self.session
        with patch.object(rd, '_draw', side_effect=AssertionError('disabled rules drew a quake')):
            self.open(version=None)
            before = s.export_save()
            self.assertNotIn(rd.POOL, before['state']['extension'])
            self.open(version=0)
            self.assertEqual(s.export_save(), before)
            self.reload()
        for version in (True, '1', 2, -1):
            with self.assertRaises(GameError):
                self.open(version=version)
        self.assertEqual(s.export_save(), before)
        self.open()
        self.assertEqual(s.export_save()['state']['rng'], before['state']['rng'])
        s.load_save(before, s.revision)
        self.assertEqual(s.export_save(), before)
        self.assertNotIn('interrupted_routes', s.view()['catalog'])

    def test_zone_partition_physical_index_and_independent_calendar(self):
        self.open()
        self.assertEqual(len(rd.REGIONS), 19)
        self.assertEqual(sum(len(ids.split()) for _, ids in rd.REGIONS), len(rd.ZONES))
        self.assertEqual(set(rd.ZONES), set(self.session.game.catalog.map_cities))
        index = rd.road_index()
        self.assertEqual(len(index.curves), 475)
        self.assertIs(rd.road_index(), index)
        for key, pieces in index.sections.items():
            for piece in pieces:
                self.assertIn(key, index.routes[piece])
        for year in range(190, 250):
            calendar = rd.calendar(44675, year)
            zones = set()
            for slot, hits in calendar.items():
                self.assertIn(slot, range(36))
                for zone, _, mag, fraction in hits:
                    self.assertNotIn(zone, zones)
                    zones.add(zone)
                    self.assertIn(mag, (55, 62, 68))
                    self.assertTrue(0 <= fraction < 1)

    def test_state_changes_once_per_turn_preview_observer_and_month_rollover(self):
        s = self.session
        with patch.object(rd, '_draw', wraps=rd._draw) as draw:
            v = self.open(weather_rules_version=23)
            game = s.game
            state = game.state
            before = s.export_save()
            self.assertEqual(draw.call_count, 1)
            for _ in range(2):
                rd.settle(game, state)
                preview = s.preview_march('hanzhong', 'jiameng', str(s.revision))
                self.assertEqual([(r['reason'], r['date']) for r in preview['restrictions']],
                                 [('earthquake', [190, 2, 1])])
            self.assertEqual(s.export_save(), before)
            piece = rd.active(state)[0]['piece']
            for turns in (3, 2, 1):
                row, = [r for r in v['catalog']['map_road_status'] if r.get('reason') == 'earthquake']
                self.assertEqual((row['turns'], row['reopens']), (turns, [190, 2, 1]))
                self.assertEqual(row['paths'], [rd.road_index().curves[piece]])
                self.assertEqual(row['alternative']['path'], ['hanzhong', 'baxi', 'jiameng'])
                self.assertEqual((row['alternative']['days'], row['alternative']['extra']), (37, 22))
                self.advance()
                rd.settle(game, state)
                v = s.view()
            self.assertEqual(draw.call_count, 4)
            self.assertFalse(rd.blocked(state))
            self.assertFalse(any(r.get('reason') == 'earthquake' for r in v['catalog']['map_road_status']))
            self.assertEqual(v['catalog']['travel_quotes']['hanzhong:zitong:land']['days'], 24)
            self.assertEqual([(r['kind'], r['turn']) for r in state.extension['events']['items']
                              if r['kind'].startswith('road_')], [('road_interrupted', 1), ('road_restored', 4)])
        self.reload(compact=True)
        self.open(faction='observer')
        self.assertEqual(rd.active(s.game.state)[0]['piece'], piece)
        self.reload()

    def test_shared_section_endpoints_batches_and_transport_cache(self):
        s = self.session
        v = self.open()
        g = s.game
        state = g.state
        blocked = rd.blocked(state)
        self.assertEqual(v['catalog']['interrupted_routes'], sorted(blocked))
        self.assertTrue({'jiameng:hanzhong:land', 'hanzhong:zitong:land@0-1'} <= blocked)
        self.assertNotIn('hanzhong:zitong:land@1-2', blocked)
        pairs = [('hanzhong', 'zitong'), ('zitong', 'hanzhong'), ('jiameng', 'zitong')]
        quotes = g._python_supply_paths(state, state.player, pairs)
        for a, b in pairs:
            key = f'{a}:{b}:land'
            with march_core.using_backend('python'):
                reference = g._travel_path(state, a, b, state.player, 'land')
            self.assertEqual(reference, g._travel_path(state, a, b, state.player, 'land'))
            self.assertEqual(reference, v['catalog']['travel_quotes'][key])
            self.assertEqual(reference, quotes[key])
            self.assertEqual(reference['days'], 9 if a == 'jiameng' else 39)
            self.assertTrue(blocked.isdisjoint(r['id'] for r in reference['routes']))
        if ai_core.enabled():
            actual = ai_core.routes(g, state, state.player, pairs)
            self.assertEqual(actual, {k: q for k, q in quotes.items() if q})
            denied = ai_core.routes(g, state, state.player, pairs, excluded=['hanzhong:zitong:land'])
            self.assertNotIn('hanzhong:zitong:land@1-2',
                             {r['id'] for q in denied.values() for r in q['routes']})
        cache = ViewTransport()
        initial = cache.pack(v, g.catalog.sha256)
        known = initial['catalog_token'] + ':' + initial['quote_token']
        self.assertNotIn('travel_quotes', cache.pack(s.view(), g.catalog.sha256, known)['view']['catalog'])
        old = self.open(version=None)
        fresh = cache.pack(old, g.catalog.sha256, known)
        self.assertNotEqual(initial['quote_token'], fresh['quote_token'])
        self.assertEqual(fresh['view']['catalog']['travel_quotes']['hanzhong:zitong:land']['days'], 24)

    def test_land_only_parallel_river_open_refusal_is_free(self):
        self.open(14880)
        self.advance()
        g = self.session.game
        st = g.state
        for a, b in [('xicheng', 'hanzhong'), ('hanzhong', 'xicheng')]:
            self.assertIsNone(g._travel_path(st, a, b, st.player, 'land', adjacent=True))
        river = g._travel_path(st, 'hanzhong', 'xicheng', st.player, 'fastest', adjacent=True)
        self.assertEqual(river['modes'], ['river'])
        before = g.export_save()
        with self.assertRaisesRegex(GameError, '路线'):
            g.command('depart', dict(source='hanzhong', target='xicheng', officers=[937],
                                     route_mode='land'), g.revision)
        self.assertEqual(g.export_save(), before)
        self.advance()
        self.assertIsNotNone(g._travel_path(g.state, 'hanzhong', 'xicheng', st.player,
                                            'land', adjacent=True))

    def test_survey_distance_magnitude_and_terrain(self):
        self.assertEqual([seismic.magnitude(p) for p in [0, .049, .05, .19, .20, .99]],
                         [68, 68, 62, 62, 55, 55])
        for mag, radii in seismic.RADII.items():
            for degree, limit in enumerate(radii, 6):
                self.assertEqual(seismic.intensity(mag, limit), degree)
                self.assertEqual(seismic.intensity(mag, limit+.01), degree-1 if degree > 6 else 0)
        self.assertEqual([seismic.repair_turns(i, 'mountain') for i in range(6, 10)], [0, 1, 3, 3])
        self.assertEqual([seismic.repair_turns(i, 'plain') for i in range(6, 10)], [0, 1, 2, 3])
        # A long road can cross the close-in zone with both ends outside it.
        raw = {'terrain':'plain','id':'route'}
        coords = {'a':(105,33), 'b':(107,33), 'c':(106,33.15), 'd':(106,33.4)}
        lines = {'epicentre':(raw,coords['a'],coords['b']),
                 'adjacent':(raw,coords['c'],coords['d']),
                 'far':(raw,coords['d'],(106,34))}
        towns, damage = seismic.survey(coords, coords, lines, 'epicentre', .5, 62)
        self.assertEqual(towns, [['c',7],['d',6]])
        self.assertEqual(damage, [('epicentre','route',8,2),('adjacent','route',7,1)])

    def test_one_epicentre_different_local_intensities_and_repair_times(self):
        s = self.session
        v = self.open(44675, weather_rules_version=23)
        for turn, days, alternatives in [(1,49,[(9,58),(7,58)]), (2,39,[(9,37)]),
                                           (3,39,[(9,50)]), (4,24,[])]:
            state = s.game.state
            self.assertEqual(state.turn, turn)
            info = [r for r in v['catalog']['map_road_status'] if r.get('reason') == 'earthquake']
            self.assertEqual([(r['intensity'],r['alternative']['days']) for r in info], alternatives)
            self.assertEqual(v['catalog']['travel_quotes']['hanzhong:zitong:land']['days'], days)
            breaks = [r for r in state.extension['events']['items'] if r['kind'] == 'road_interrupted']
            self.assertEqual(len(breaks), 1)
            details = breaks[0]['details']
            self.assertEqual((details['magnitude'], details['radius_km'], details['roads']), (68,78,2))
            self.assertEqual(details['towns'], [['jiameng',6]])
            self.reload(compact=True)
            if turn < 4:
                self.advance()
                v = s.view()
        self.assertEqual([r['turn'] for r in s.game.state.extension['events']['items']
                          if r['kind'] == 'road_restored'], [2,4])

    def test_interruption_supersedes_only_the_affected_pass_icon(self):
        from remake.march_preview import map_road_status
        self.open()
        game = self.session.game
        state = game.state
        row, = rd.active(state)
        route = 'hanzhong:jingzhao:ziwu'
        piece, = rd.road_index().sections[route]
        with patch.dict(row, piece=piece, route=route):
            by_id = {item['id']: item for item in map_road_status(game.catalog, state)}
            self.assertNotIn(route, by_id)
            self.assertEqual(by_id['quake-' + piece]['kind'], 'closed')
            self.assertEqual(by_id['yinping:shujun:land']['kind'], 'yinping')
        self.assertIn(route, [item['id'] for item in map_road_status(game.catalog, state)])

    def test_overlap_expires_once_and_dated_rules_still_apply(self):
        self.open()
        g = self.session.game
        st = g.state
        first, = rd.active(st)
        # A controlled second cause on the same physical stroke, ending later.
        second = dict(first, id='quake-190-12', start=2, end=5)
        with patch.object(rd, '_draw', side_effect=[[second], [], [], []]):
            for turn in range(2, 6):
                st.turn = turn
                rd.settle(g, st)
                self.assertEqual(bool(rd.blocked(st)), turn < 5)
                self.assertEqual(sum(r['kind'] == 'road_restored' for r in st.extension['events']['items']),
                                 int(turn == 5))
        historic = dict(id=first['route'], closures=[{'from': [190, 1], 'to': [190, 3]}])
        self.assertFalse(route_network.effective([historic], st.cities, 190, 2, blocked=rd.blocked(st)))

    def test_transport_and_transfer_wait_eat_reload_and_arrive_once(self):
        for command in ('transfer', 'dispatch_transport'):
            for seed, arrival, wait in [(17833, 4, 5), (563792, 6, 25)]:
                with self.subTest(command=command, seed=seed):
                    self.open(seed)
                    s = self.session
                    order = dict(source='hanzhong', target='zitong', officers=[937], route_mode='land')
                    convoy = command == 'dispatch_transport'
                    if convoy:
                        order['cargo'] = dict(gold=100, grain=200, reserves=0)
                    s.command(command, order, s.revision)
                    consumed = 0
                    for turn in range(2, arrival+1):
                        self.advance()
                        st = s.game.state
                        row = (st.extension['logistics']['convoys'] if convoy else st.extension['travel']['marches'])[0]
                        journey = row['journeys'][0] if convoy else row
                        supply = journey['supply']
                        self.assertEqual(supply['route_days'], 10 if turn == 2 else 24 if turn == arrival else 15)
                        self.assertEqual(supply['waiting'], 2 < turn < arrival)
                        self.assertGreater(supply['consumed'], consumed)
                        consumed = supply['consumed']
                        self.assertEqual(supply['loaded'] + supply['received'], consumed + supply['remaining'])
                        self.assertNotIn(937, st.cities['zitong'].roster.officer_ids)
                        if convoy:
                            self.assertFalse(row['delivery_done'])
                            self.assertEqual(row['cargo']['gold'], 100)
                            self.assertFalse(any(15 < loss['day'] <= 15+wait for loss in row['cargo_ledger']))
                        if turn == 3:
                            self.reload(compact=True)
                    self.assertEqual(supply['elapsed_days'], 24+wait)
                    self.assertEqual(st.phase, 'arrivals')
                    gold = st.cities['zitong'].gold
                    result = s.command('arrivals', {}, s.revision)['game']
                    if convoy:
                        delivered, = result['extension']['logistics']['convoys']
                        self.assertTrue(delivered['delivery_done'])
                        self.assertEqual(delivered['delivered'], row['cargo'])
                        self.assertEqual(result['cities']['zitong']['gold'], gold+100)
                    else:
                        self.assertIn(937, s.game.state.cities['zitong'].roster.officer_ids)
                    after = s.export_save()
                    with self.assertRaises(GameError):
                        s.command('arrivals', {}, s.revision)
                    self.assertEqual(s.export_save(), after)

    def test_load_rejects_forged_closures_or_events_without_mutating_session(self):
        self.open()
        self.reload(compact=True)
        s = self.session
        original = s.export_save()
        for key in ('version', 'clock', 'deleted', 'duplicate', 'piece', 'end', 'event', 'duration', 'magnitude', 'towns', 'roads'):
            with self.subTest(key=key):
                bad = deepcopy(original)
                ext = bad['state']['extension']
                pool = ext[rd.POOL]
                rows = pool['closures']
                event = next(r for r in ext['events']['items'] if r['kind'] == 'road_interrupted')
                if key == 'version':
                    pool['version'] = True
                elif key == 'clock':
                    pool['settled_turn'] += 1
                elif key == 'deleted':
                    rows.clear()
                elif key == 'duplicate':
                    rows.append(rows[0].copy())
                elif key == 'piece':
                    rows[0]['piece'] = '0000000000000000'
                elif key == 'end':
                    rows[0]['end'] -= 1
                else:
                    event['details'][key] = dict(duration=1, event='quake-190-12', magnitude=68,
                                                 towns=[['jiameng', 8]], roads=2)[key]
                del bad['checksum']
                bad['checksum'] = digest(bad)
                with self.assertRaises(GameError):
                    s.load_save(bad, s.revision)
                self.assertEqual(s.export_save(), original)
