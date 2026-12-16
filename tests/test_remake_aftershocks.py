"""Disaster 1.4. Deterministic sequences, effects, views and save replay."""
from copy import deepcopy
from unittest.mock import patch

from test_remake_road_disasters import DisasterFixture
from remake import events, public_granary as pg, quake_losses, road_disasters as rd
from remake import seismic_belts as belts, seismic_recovery as recovery
from remake.campaign import digest
from remake.errors import GameError

VERSION = belts.AFTERSHOCK_VERSION
HOME = 'wuwei'  # 姑臧 in 190 CE


def reports(state):
    return [r for r in state.extension['events']['items'] if r['kind'] == 'earthquake']


def pieces(state):
    return {r['piece'] for r in rd.active(state)}


class Sequences(DisasterFixture):
    def start(self, seed=63996, seat='ma_teng', storage=1):
        self.open(seed, VERSION, faction=seat, public_granary_version=storage)
        return self.session.game.state

    def test_productivity_temporal_decay_depth_and_limits(self):
        for mag in (60, 65, 70, 75, 80):
            rates = [belts.probability(mag, d) for d in range(1, 10)]
            self.assertTrue(all(0 < b < a < 1 for a, b in zip(rates, rates[1:])))
            self.assertGreater(rates[0], belts.probability(mag, 1, 50))
            self.assertGreater(rates[0], belts.probability(mag-1, 1))
        for mag, delay in ((59, 1), (80, 0), (80, 10)):
            self.assertEqual(belts.probability(mag, delay), 0)

    def test_no_chains_no_before_start_and_independent_of_save_rng(self):
        main, = belts.shocks_at(63996, 190, 0, 1, VERSION)
        self.assertEqual(main.magnitude, 65)
        self.assertIsNone(main.parent)
        self.assertIsNone(belts._aftershock(63996, 190, main._replace(magnitude=59), 1))
        for slot in (1, 2, 3, 8):
            child, = belts.shocks_at(63996, 190, slot, slot+1, VERSION)
            self.assertEqual(child.parent.event, main.event_id(190))
            self.assertEqual(child.parent.delay, slot)
            self.assertLess(child.magnitude, main.magnitude)
            self.assertEqual(child.strike, main.strike)
            self.assertEqual(child.belt, main.belt)
            self.assertIsNone(belts._aftershock(63996, 190, child, 1))
            self.assertEqual(belts.shocks_at(63996, 190, slot, slot, VERSION), ())
        # A stronger late aftershock remains possible despite the lower rate.
        self.assertGreater(belts.shocks_at(63996, 190, 3, 4, VERSION)[0].magnitude,
                           belts.shocks_at(63996, 190, 1, 2, VERSION)[0].magnitude)
        legacy = self.open(63996, 4, faction='ma_teng', public_granary_version=1)
        prior = self.session.game.state
        old = self.session.export_save()
        self.advance()
        self.assertEqual(len(reports(prior)), 1)
        current = self.start()
        self.assertEqual(legacy['catalog']['map_earthquakes'], self.session.view()['catalog']['map_earthquakes'])
        self.advance()
        self.assertEqual(current.rng, prior.rng)
        self.assertEqual(current.extension['facilities'], prior.extension['facilities'])
        self.assertEqual(len(reports(current)), 2)
        self.session.load_save(old, self.session.revision)
        self.assertEqual(self.session.export_save(), old)

    def test_reclosing_roads_and_delayed_recovery_use_current_stock_once(self):
        state = self.start()
        game = self.session.game
        first = pieces(state)
        self.assertEqual(len(first), 3)
        site = recovery.sites(state)[HOME]
        self.assertEqual((site['damage'], site['waiting']), (3, 100))
        self.advance()
        continuous = pieces(state)
        self.assertEqual(len(continuous), 1)
        self.advance()
        self.assertEqual(continuous, pieces(state))
        before = state.extension['city_development']['cities'][HOME]['population']
        balances = []
        original = quake_losses.apply

        def measure(game, current, report):
            prior = current.cities[HOME].grain
            original(game, current, report)
            balances.append((prior, current.cities[HOME].grain))

        with patch.object(quake_losses, 'apply', side_effect=measure) as charge, \
                patch.object(recovery, 'advance', wraps=recovery.advance) as clock, \
                patch.object(belts, 'survey', wraps=belts.survey) as survey:
            self.advance()
            rd.settle(game, state)
            view = self.session.view()
            self.session.view()
            self.assertEqual((charge.call_count, clock.call_count, survey.call_count), (1, 1, 1))
        self.assertEqual(pieces(state), first)
        self.assertEqual(len(first-continuous), 2)
        self.assertTrue(all(row['start'] == 4 for row in rd.active(state)))
        self.assertFalse(any(row['turn'] == 4 and row['kind'] == 'road_restored'
                             for row in state.extension['events']['items']))
        detail = reports(state)[-1]['details']
        self.assertEqual(detail['aftershock'], dict(event='belt-190-qilian', magnitude=65, delay=3))
        self.assertEqual(detail['magnitude'], 60)
        self.assertEqual(detail['towns'], [[HOME, 7]])
        loss, = detail['losses']
        self.assertEqual((loss['unrepaired'], loss['extra_damage'], loss['damage_added']), (3, 1, 4))
        self.assertEqual(balances, [(loss['stock'], loss['stock']-loss['grain_loss'])])
        self.assertEqual(loss['residents'], before)
        self.assertEqual(state.extension['city_development']['cities'][HOME]['population'],
                         loss['residents']-loss['population_loss'])
        self.assertEqual((site['damage'], site['turn'], site['waiting']), (7, 4, 200))
        self.assertEqual(recovery.quote(state, state.cities[HOME])['next_repair'], 3)
        self.assertEqual(pg.capacity(game, state, state.cities[HOME]), 103200)
        marker, = view['catalog']['map_earthquakes']
        self.assertEqual(marker['event'], detail['event'])
        self.assertEqual(marker['aftershock'], detail['aftershock'])
        self.assertEqual(sum(row.get('aftershock', False) for row in view['catalog']['map_road_status']), 3)
        for delay in range(1, 4):
            self.advance()
            self.assertEqual(site['damage'], 7 - int(delay == 3))
        self.assertFalse(rd.active(state))
        self.reload(True)

    def test_player_observer_and_preemptive_order_through_real_turns(self):
        s = self.session
        for seat, repair in [('ma_teng', False), ('observer', False), ('ma_teng', True)]:
            with self.subTest(seat=seat, repair=repair):
                self.start(seat=seat)
                if repair:
                    s.command('rebuild_city', dict(city=HOME, actor=768), s.revision)
                for turn in range(1, 4):
                    if seat == 'observer':
                        s.command('observe_turn', {}, s.revision)
                    else:
                        s.command('end_turn', {}, s.revision)
                        s.command('ai', dict(turn=turn), s.revision)
                        if s.game.state.phase == 'arrivals':
                            s.command('arrivals', {}, s.revision)
                    self.assertEqual(s.game.state.turn, turn+1)
                    self.reload(compact=turn != 2)
                state = s.game.state
                after = reports(state)[-1]['details']
                loss, = after['losses']
                self.assertEqual(loss['extra_damage'], 0 if repair else 1)
                site = recovery.sites(state)[HOME]
                self.assertEqual(site['damage'], 3 if repair else 7)
                self.assertEqual(site['returned'], 100 if repair else 0)
                self.assertEqual(site['waiting'] + site['returned'], site['displaced'])
                self.assertEqual(pg.capacity(s.game, state, state.cities[HOME]), 112800 if repair else 103200)

    def test_mild_aftershock_only_adds_structural_loss_to_unrepaired_homes(self):
        state = self.start(40366, storage=0)
        site = recovery.sites(state)['hefei']
        self.assertEqual(site['damage'], 3)
        self.advance()
        d = reports(state)[-1]['details']
        self.assertEqual(d['towns'], [['hefei', 6]])
        self.assertEqual((d['losses'][0]['damage_added'], d['recovery'][0]), (2, ['hefei', 1, 0]))
        self.assertEqual((site['damage'], site['turn']), (4, 2))
        self.assertEqual(state.extension['facilities']['cities']['hefei']['damage'], 5)
        self.assertNotIn(pg.POOL, state.extension)
        self.reload(True)

    def test_cap_and_repairs_limit_additional_damage_without_new_population_or_grain_debit(self):
        self.start()
        for degree in (6, 7, 8, 9):
            for prior in (0, 1, 30, 49, 50):
                args = (self.session.game.catalog, 1, 'test', 2, 1, HOME, degree)
                base = dict(stock=40000, residents=50000, preparedness=40, prior_damage=prior, level=1)
                intact = quake_losses.estimate(*args, **base, unrepaired=0)
                weak = quake_losses.estimate(*args, **base, unrepaired=prior)
                self.assertEqual(intact['extra_damage'], 0)
                expected = min(50-prior-intact['damage_added'], (prior*(degree-5)+11)//12)
                self.assertEqual(weak['extra_damage'], expected)
                self.assertEqual(weak['damage_added'], intact['damage_added']+expected)
                self.assertLessEqual(prior + weak['damage_added'], 50)
                for key in ('grain_loss', 'population_loss', 'secondary'):
                    self.assertEqual(intact[key], weak[key])

    def test_simultaneous_mainshock_and_child_share_one_scan_and_clock(self):
        state = self.start(9190)
        with patch.object(rd, '_lines', wraps=rd._lines) as lines, \
                patch.object(belts, 'survey', wraps=belts.survey) as survey, \
                patch.object(recovery, 'advance', wraps=recovery.advance) as clock, \
                patch.object(quake_losses, 'apply', wraps=quake_losses.apply) as apply:
            self.advance()
            rd.settle(self.session.game, state)
            self.session.view()
            self.assertEqual((lines.call_count, survey.call_count, clock.call_count, apply.call_count),
                             (1, 2, 1, 2))
        self.assertEqual([r['details']['event'] for r in reports(state) if r['turn'] == 2],
                         ['belt-190-background', 'belt-190-fenwei-after-1'])
        self.reload()

    def test_new_year_carries_only_the_campaign_parent_and_replays_across_years(self):
        self.assertEqual(belts.shocks_at(71, 191, 0, 1, VERSION), ())
        self.assertEqual(belts.shocks_at(71, 191, 0, 3, VERSION), ())
        child, = belts.shocks_at(71, 191, 0, 4, VERSION)
        self.assertEqual(child.event_id(191), 'belt-190-haiyuan-after-3')
        state = self.start(71)
        for _ in range(36):
            self.advance()
        self.assertEqual((state.year, state.month, state.day, state.turn), (191, 1, 1, 37))
        self.assertEqual(reports(state)[-1]['details']['aftershock'],
                         dict(event='belt-190-haiyuan', delay=3, magnitude=66))
        self.reload(True)

    def test_removed_old_sibling_is_detected_outside_current_road_window(self):
        self.start()
        for _ in range(6):
            self.advance()
        s = self.session
        bad = s.export_save()
        log = bad['state']['extension']['events']
        items = log['items']
        child = next(r for r in items if r['kind'] == 'earthquake' and r['turn'] == 2)
        self.assertFalse(child['details']['towns'])
        items.remove(child)
        log['next_id'] -= 1
        for r in items:
            if r['id'] > child['id']:
                r['id'] -= 1
        del bad['checksum']
        bad['checksum'] = digest(bad)
        with self.assertRaises(GameError) as rejected:
            s.load_save(bad, s.revision)
        self.assertIn('Missing aftershock report', str(rejected.exception.__cause__))

    def test_truncated_log_still_projects_child_without_reapplying(self):
        state = self.start()
        for _ in range(3):
            self.advance()
        s = self.session
        source = s.view()['catalog']['map_earthquakes']
        with patch.object(quake_losses, 'apply', side_effect=AssertionError('unexpected debit')):
            for _ in range(events.LIMIT):
                events.emit(s.game, state, 'new_year', details={'year': 190}, audience='world')
            self.assertFalse(reports(state))
            self.reload(True)
            self.assertEqual(s.view()['catalog']['map_earthquakes'], source)
            self.assertEqual(recovery.sites(s.game.state)[HOME]['damage'], 7)

    def test_forged_parent_order_and_loss_receipts_rejected_atomically(self):
        self.start()
        for _ in range(3):
            self.advance()
        s = self.session
        before = s.export_save()
        for field, value in (('event', 'belt-190-fenwei'), ('delay', 2), ('magnitude', 64),
                             ('unrepaired', 0), ('extra_damage', True), ('damage_added', 3),
                             ('missing', None), ('closure', None), ('version', 4), ('foreign', None)):
            with self.subTest(field=field):
                bad = deepcopy(before)
                ext = bad['state']['extension']
                shocks = [r['details'] for r in ext['events']['items'] if r['kind'] == 'earthquake']
                d = shocks[-1]
                if field == 'missing':
                    del d['aftershock']
                elif field == 'foreign':
                    shocks[0]['aftershock'] = d['aftershock']
                elif field == 'version':
                    ext[rd.POOL]['version'] = value
                elif field == 'closure':
                    ext[rd.POOL]['closures'][0]['id'] = shocks[0]['event']
                elif field in d['aftershock']:
                    d['aftershock'][field] = value
                else:
                    d['losses'][0][field] = value
                del bad['checksum']
                bad['checksum'] = digest(bad)
                with self.assertRaises(GameError):
                    s.load_save(bad, s.revision)
                self.assertEqual(s.export_save(), before)
