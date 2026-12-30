"""Disaster 1.3 accounting and campaign integration, with real 190 CE data."""
from copy import deepcopy
from unittest.mock import patch

from test_remake_road_disasters import DisasterFixture
from remake import (command_books, facilities, public_granary as pg, quake_losses,
                    road_disasters as rd, seismic_recovery as recovery, strategic_granary)
from remake.campaign import digest
from remake.errors import GameError

HOME = 'jiuzhen'
HOST = 'jiaozhi'
OWNER = 'shi_xie'


def households(state):
    population = state.extension['city_development']['cities']
    return (sum(row['population'] for row in population.values())
            + sum(site['waiting'] for site in recovery.sites(state).values()))


def order(actor=331):
    return dict(city=HOME, actor=actor)


class Recovery(DisasterFixture):
    def start(self, seat=OWNER, *, storage=1, seed=28106):
        self.open(seed, 4, faction=seat, public_granary_version=storage)
        g = self.session.game
        return g, g.state, recovery.sites(g.state)[HOME]

    def test_same_shock_same_stock_and_same_rng_with_unchanged_legacy_games(self):
        s = self.session
        old = self.open(28106, 3, faction=OWNER, public_granary_version=1)
        before = s.export_save()
        prior = s.game.state
        self.assertNotIn('recovery', old['catalog']['facilities']['cities'][HOME])
        for action in ('relieve_city', 'rebuild_city'):
            with self.assertRaises(GameError):
                s.command(action, order(), s.revision)
        self.assertEqual(before, s.export_save())
        with patch.object(recovery, 'record', wraps=recovery.record) as register, \
                patch.object(recovery, '_neighbors', side_effect=AssertionError('early migration')):
            game, state, site = self.start()
            rd.settle(game, state)
            s.view()
            self.reload(True)
            self.assertEqual(register.call_count, 1)
        self.assertEqual(state.rng, prior.rng)
        self.assertEqual(state.cities[HOME].grain, prior.cities[HOME].grain)
        self.assertEqual(state.extension['city_development'], prior.extension['city_development'])
        self.assertEqual(state.extension['facilities'], prior.extension['facilities'])
        self.assertEqual(rd.active(state), rd.active(prior))
        self.assertEqual((site['waiting'], site['displaced'], site['damage']), (100, 100, 3))
        self.assertEqual(pg.capacity(game, state, state.cities[HOME]), 75200)
        self.assertEqual(pg.quote(game, state, state.cities[HOME])['next_capacity'], 94000)
        s.load_save(before, s.revision)
        self.assertEqual(before, s.export_save())

    def test_real_road_reopens_one_batch_same_for_observer_and_player(self):
        for seat in (OWNER, 'observer'):
            game, state, site = self.start(seat)
            opening = households(state)
            population = state.extension['city_development']['cities']
            before = population[HOST]['population']
            self.assertEqual(len(rd.active(state)), 2)
            with patch.object(recovery, '_neighbors', wraps=recovery._neighbors) as batch:
                self.advance()
                rd.settle(game, state)
                self.session.view()
                self.assertEqual(batch.call_count, 1)
            self.assertEqual(rd.active(state), [])
            self.assertEqual((site['waiting'], site['moved']), (0, {HOST: 100}))
            self.assertEqual(population[HOST]['population'], before+100)
            self.assertEqual(households(state), opening)
            self.assertEqual(facilities.view(game,state)['cities'][HOST]['recovery']['received'], 100)
            with patch.object(recovery, '_neighbors', side_effect=AssertionError('unneeded scan')):
                self.advance()
                self.assertEqual(population[HOST]['population'], before+100)
                self.reload(True)

    def test_real_player_and_observer_transactions_move_once_and_reload(self):
        s = self.session
        for seat in (OWNER, 'observer'):
            with self.subTest(seat=seat):
                self.start(seat)
                with patch.object(recovery, 'advance', wraps=recovery.advance) as advance:
                    if seat == 'observer':
                        s.command('observe_turn', {}, s.revision)
                    else:
                        s.command('end_turn', {}, s.revision)
                        s.command('ai', {'turn': 1}, s.revision)
                        if s.game.state.phase == 'arrivals':
                            s.command('arrivals', {}, s.revision)
                    self.reload(True)
                    s.view()
                    self.assertEqual(advance.call_count, 1)
                state = s.game.state
                self.assertEqual((state.turn, state.phase), (2, 'city'))
                self.assertEqual(state.extension['city_development']['cities'][HOST]['population'], 42600)
                self.assertEqual(recovery.sites(state)[HOME]['moved'], {HOST: 100})

    def test_issuance_charges_once_and_rebuild_reprices_stock_in_same_turn(self):
        game, state, _ = self.start()
        s, city = self.session, state.cities[HOME]
        population = households(state)
        books = command_books.remaining(state, OWNER)
        revision = s.revision
        with patch.object(command_books, 'spend', wraps=command_books.spend) as spent:
            s.command('relieve_city', order(), revision)
            self.assertEqual(spent.call_count, 1)
            saved = s.export_save()
            for rev in (revision, s.revision):
                with self.assertRaises(GameError):
                    s.command('relieve_city', order(), rev)
            self.assertEqual(saved, s.export_save())
            view = s.command('rebuild_city', order(339), s.revision)
            self.assertEqual(spent.call_count, 2)
        current = s.game.state
        quoted = view['catalog']['facilities']['cities'][HOME]
        self.assertEqual(quoted['granary']['capacity'], 80000)
        self.assertEqual(quoted['damage'], 0)
        self.assertEqual(quoted['recovery']['assisted'], 100)
        self.assertEqual(quoted['recovery']['waiting'], 0)
        self.assertEqual(current.cities[HOME].grain, city.grain-100)
        self.assertEqual(current.cities[HOME].gold, city.gold-120)
        self.assertEqual(command_books.remaining(current, OWNER), books-2)
        self.assertEqual(households(current), population)
        self.assertEqual(state.rng, current.rng)
        with self.assertRaises(GameError):
            s.command('rebuild_city', order(), s.revision)
        self.reload()
        self.advance()
        self.assertEqual(recovery.sites(s.game.state)[HOME]['moved'], {})
        self.assertEqual(households(s.game.state), population)

    def test_rebuild_first_then_free_return_no_automatic_charge(self):
        game, state, site = self.start(storage=0)
        opening = households(state)
        city = state.cities[HOME]
        self.assertNotIn(pg.POOL, state.extension)
        facilities.rebuild_city(game, state, order(), OWNER)
        self.assertEqual((site['damage'], site['waiting']), (0, 100))
        before = city.gold
        with patch.object(recovery, '_neighbors', side_effect=AssertionError('home first')):
            self.advance()
        self.assertEqual((site['waiting'], site['returned'], site['assisted']), (0, 100, 0))
        self.assertEqual((city.gold, households(state)), (before, opening))
        self.reload(True)

    def test_auto_repairs_one_point_every_three_turns_and_never_duplicates(self):
        game, state, site = self.start()
        with patch.object(recovery, '_neighbors', return_value={HOME: set()}):
            for elapsed in range(1,10):
                self.advance()
                rd.settle(game, state)
                self.assertEqual(site['damage'], 3-elapsed//3)
                self.assertEqual(site['waiting'], 100 if elapsed < 9 else 0)
                self.assertEqual(pg.capacity(game,state,state.cities[HOME]), 75200+1600*(elapsed//3))
        self.assertEqual(site['returned'], 100)
        self.assertEqual(site['moved'], {})
        self.reload(True)

    def test_repair_and_stock_carry_never_double_charge_or_restore_lost_food(self):
        game, state, site = self.start()
        city = state.cities[HOME]
        city.grain = 79900
        pg.reconcile(game, state)
        self.assertEqual(pg.quote(game,state,city)['over'], 4700)
        self.assertEqual(pg.credit_crop(game,state,city,20,pg.headquarters(game,state)), 0)
        old = state.extension['facilities']['cities'][HOME]
        old['damage'] += 4  # earlier damage from another disaster
        facilities.rebuild_city(game,state,order(),OWNER)
        pg.reconcile(game, state)
        self.assertEqual((site['damage'], old['damage']), (0, 4))
        self.assertEqual(city.grain, 79900)
        self.assertEqual(pg.credit_crop(game,state,city,150,pg.headquarters(game,state)), 100)
        self.assertEqual(city.grain, 80000)
        self.assertEqual(state.extension[pg.POOL]['carry'], {})
        self.reload(True)

    def test_prevention_repairs_existing_quake_damage_without_an_extra_repair(self):
        game, state, site = self.start()
        result = facilities.prevent(game, state, order(), OWNER)
        self.assertGreater(result['repair'], 0)
        self.assertEqual(site['damage'], result['damage_after'])
        self.assertEqual(pg.capacity(game,state,state.cities[HOME]), 80000-1600*site['damage'])
        self.reload(True)

    def test_short_funds_reserved_grain_bad_actor_and_forged_payload_are_free(self):
        game, state, _ = self.start()
        city = state.cities[HOME]
        city.gold = 119
        for command, payload in [('rebuild_city', order()), ('relieve_city', order(336)),
                                  ('relieve_city', dict(order(), grain=0)),
                                  ('relieve_city', dict(order(), city=HOST))]:
            before = self.session.export_save()
            with self.assertRaises(GameError):
                self.session.command(command, payload, self.session.revision)
            self.assertEqual(self.session.export_save(), before)
        with patch.object(strategic_granary, 'available', return_value=99):
            before = self.session.export_save()
            self.assertFalse(facilities.view(game,state)['cities'][HOME]['recovery']['can_relieve'])
            with self.assertRaises(GameError):
                self.session.command('relieve_city', order(), self.session.revision)
            self.assertEqual(self.session.export_save(), before)

    def test_overlapping_quakes_use_current_population_once_and_resume_rebuilding(self):
        game, state, site = self.start()
        total = households(state)
        initial_stock = state.cities[HOME].grain
        second = dict(event='belt-190-background',towns=[[HOME,8]])
        quake_losses.apply(game,state,second)
        recovery.record(state,second)
        loss = second['losses'][0]
        self.assertEqual((loss['stock'],loss['residents']), (initial_stock,25600))
        self.assertEqual(site['waiting'], 100+loss['population_loss'])
        self.assertEqual(site['damage'], 3+loss['damage_added'])
        self.assertEqual(households(state), total)
        rd.settle(game,state)
        self.assertEqual(households(state), total)
        self.assertEqual(site['moved'], {})

    def test_second_hit_interrupts_repairs_without_displacing_the_same_people_again(self):
        game, state, site = self.start()
        # No eligible host until a new shock interrupts the first scheduled repair.
        with patch.object(recovery, '_neighbors', return_value={HOME: set()}):
            self.advance()
            self.advance()
        state.turn += 1
        before = households(state)
        second = dict(event='belt-190-background', towns=[[HOME, 8]])
        quake_losses.apply(game, state, second)
        recovery.record(state, second)
        with patch.object(recovery, '_neighbors', side_effect=AssertionError('too early')):
            recovery.advance(game, state)
        loss = second['losses'][0]
        self.assertEqual(site['damage'], 3 + loss['damage_added'])
        self.assertEqual(site['waiting'], 100 + loss['population_loss'])
        self.assertEqual(recovery.quote(state, state.cities[HOME])['next_repair'], 3)
        self.assertEqual(recovery._host_room(state, HOME), 0)
        self.assertEqual(households(state), before)
        state.turn += 3
        recovery.advance(game, state)
        self.assertEqual(site['damage'], 2 + loss['damage_added'])
        self.assertEqual(households(state), before)

    def test_batch_limits_partial_relief_and_emergency_storage_ceiling(self):
        game, state, site = self.start()
        site.update(displaced=900, waiting=900, damage=16)
        state.extension['facilities']['cities'][HOME]['damage'] = 16
        city = state.cities[HOME]
        before = households(state)
        self.assertEqual(pg.capacity(game, state, city), 56000)
        self.assertEqual(recovery.quote(state, city)['after_penalty'], 26)
        first = facilities.relieve_city(game, state, order(), OWNER)
        self.assertEqual((first['grain'], site['waiting']), (500, 400))
        city.grain = 249
        second = facilities.relieve_city(game, state, order(339), OWNER)
        self.assertEqual((second['grain'], city.grain, site['waiting']), (200, 49, 200))
        self.assertEqual(households(state), before)

    def test_routes_ownership_population_and_shared_destination_slots(self):
        game, state, site = self.start()
        neighbor = 'rinan'
        sites = recovery.sites(state)
        state.turn += 1
        site.update(displaced=700,waiting=700)
        sites[neighbor] = deepcopy(site)
        population = state.extension['city_development']['cities']
        population[HOST]['population'] = 49700
        state.cities[HOST].grain = 448
        initial = households(state)
        land = dict(mode='land', **{'from':HOME,'to':HOST})
        other = dict(land, **{'from':neighbor})
        with patch.object(game, '_known_routes', return_value=[land, other]) as roads, \
                patch.object(recovery,'_host_room',wraps=recovery._host_room) as hosts:
            recovery.advance(game, state)
        self.assertEqual((roads.call_count, hosts.call_count), (1,1))
        self.assertEqual(population[HOST]['population'], 50000)
        self.assertEqual(sum(s['waiting'] for s in sites.values()), 1100)
        self.assertEqual(households(state), initial)
        self.assertEqual(state.cities[HOST].grain, 448)
        with patch.object(game,'_known_routes',return_value=[dict(land,mode='sea'),
                dict(land,one_way=True,**{'from':HOST,'to':HOME})]):
            self.assertFalse(recovery._neighbors(game,state,{HOME})[HOME])
        with patch.object(game,'_known_routes',return_value=[land]):
            state.cities[HOST].owner = 'neutral'
            self.assertFalse(recovery._neighbors(game,state,{HOME})[HOME])

    def test_reject_changed_totals_version_and_receipts_even_with_recomputed_checksum(self):
        self.start()
        s = self.session
        original = s.export_save()
        for field, value in [('damage',4), ('turn',2), ('waiting',False), ('waiting',200),
                             ('moved',{HOME:100}), ('assisted',10), ('version',3), ('missing',None),
                             ('receipt',None), ('inflate',None)]:
            with self.subTest(field=field):
                data = deepcopy(original)
                ext = data['state']['extension']
                pool = ext[rd.POOL]
                if field == 'version':
                    pool['version'] = value
                elif field == 'missing':
                    pool['recovery'].clear()
                elif field == 'receipt':
                    row = next(row for row in ext['events']['items'] if row['kind']=='earthquake')
                    row['details']['recovery'][0][2] += 100
                elif field == 'inflate':
                    pool['recovery'][HOME].update(displaced=300, waiting=300)
                else:
                    pool['recovery'][HOME][field] = value
                del data['checksum']
                data['checksum'] = digest(data)
                with self.assertRaises(GameError):
                    s.load_save(data, s.revision)
                self.assertEqual(s.export_save(), original)
