"""Paid disaster response through campaign orders, queue entry, observer and loads."""
from unittest import TestCase
from unittest.mock import patch

import test_remake_seismic_damage as quake
from test_remake_historical_disasters import campaign
from remake import (command_books, disaster_response as response, facilities,
                    public_granary, road_disasters, seismic_recovery, strategic_granary)
from remake.errors import GameError


def opening(seat='ma_teng', version=12):
    case = campaign('190-01', seat, version)
    case.open(63996, version, seat)
    return case


def proposals(session):
    return session.view()['catalog'].get('disaster_advice', {}).get('items', [])


def books(state, owner='ma_teng'):
    return state.extension['command_books']['factions'][owner]


def submit(session, item):
    return session.command(item['kind'], item['payload'], session.revision)


class DisasterResponse(TestCase):
    def test_batch_quotes_once_in_priority_order_and_pays_like_two_single_orders(self):
        case = opening()
        s = case.session
        orders = proposals(s)
        ids = [i['id'] for i in orders[:2]]
        self.assertEqual(len({r['id'] for r in orders}), len(orders))
        before = s.game.state.cities['wuwei']
        revision = s.revision
        with patch.object(response, '_plans', wraps=response._plans) as plans:
            s.command('disaster_batch', dict(ids=ids[::-1]), revision)
        self.assertEqual(sum(call.args[3] is None for call in plans.call_args_list), 1)
        self.assertEqual(s.revision, revision+1)
        t = s.game.state
        self.assertEqual([r['kind'] for r in books(t)['orders']], ['relieve_city', 'rebuild_city'])
        self.assertEqual((books(t)['used'], before.grain-t.cities['wuwei'].grain,
                          before.gold-t.cities['wuwei'].gold), (2, 100, 120))
        self.assertEqual(t.extension['road_disasters']['aftermath']['wuwei']['wall'], 0)
        self.assertFalse(set(ids).intersection(i['id'] for i in proposals(s)))
        case.reload(True)
        saved = s.export_save()
        with self.assertRaises(GameError):
            s.command('disaster_batch', dict(ids=ids), s.revision)
        self.assertEqual(s.export_save(), saved)

    def test_batch_rejects_over_budget_forged_or_duplicate_offers_and_rolls_back(self):
        s = opening().session
        ids = [i['id'] for i in proposals(s)]
        saved, rev = s.export_save(), s.revision
        self.assertGreater(len(ids), command_books.remaining(s.game.state, 'ma_teng'))
        for bad in (None, [], [{}], ids, ids[:1]*2, [ids[0], 'forged']):
            with self.assertRaises(GameError):
                s.command('disaster_batch', dict(ids=bad), rev)
        with patch.object(facilities, 'relieve_city', wraps=facilities.relieve_city) as first, \
                patch.object(facilities, 'rebuild_city', side_effect=GameError('insufficient funds')) as second:
            with self.assertRaises(GameError):
                s.command('disaster_batch', dict(ids=ids[:2]), rev)
            self.assertEqual((first.call_count, second.call_count), (1, 1))
        self.assertEqual((s.revision, s.export_save()), (rev, saved))

    def test_read_only_reuse_same_turn_two_decisions_stale_resubmit_and_load(self):
        r = opening()
        s = r.session
        t = s.game.state
        saved = s.export_save()
        catalog = s.view()['catalog']
        advice = catalog['disaster_advice']
        self.assertEqual(advice['civil'], t.extension['domestic']['factions']['ma_teng']['civil'])
        with patch.object(seismic_recovery, 'quote', side_effect=AssertionError('duplicate recovery quote')), \
                patch.object(facilities, '_trade_quote', side_effect=AssertionError('duplicate market quote')), \
                patch.object(s.game, '_march_ids', side_effect=AssertionError('duplicate staff scan')):
            self.assertEqual(response.player_view(s.game, t, catalog), advice)
        self.assertEqual(s.export_save(), saved)
        first = advice['items'][0]
        self.assertEqual((first['city'], first['kind'], first['grain']), ('wuwei', 'relieve_city', 100))
        revision = s.revision
        before = t.cities['wuwei']
        submit(s, first)
        after = s.export_save()
        with self.assertRaises(GameError) as failure:
            s.command(first['kind'], first['payload'], revision)
        self.assertEqual(failure.exception.status, 409)
        with self.assertRaises(GameError):
            submit(s, first)
        self.assertEqual(after, s.export_save())
        self.assertNotIn('relieve_city', [p['kind'] for p in proposals(s)])
        submit(s, proposals(s)[0])
        r.reload(True)
        t = s.game.state
        self.assertEqual([o['kind'] for o in books(t)['orders']], ['relieve_city', 'rebuild_city'])
        self.assertEqual((books(t)['used'], before.grain-t.cities['wuwei'].grain,
                          before.gold-t.cities['wuwei'].gold), (2, 100, 120))
        self.assertEqual(t.extension['road_disasters']['aftermath']['wuwei']['wall'], 0)
        self.assertNotIn('rebuild_city', [p['kind'] for p in proposals(s)])

    def test_civil_availability_player_only_books_and_actor_revalidation(self):
        r = opening()
        s = r.session
        t = s.game.state
        first = proposals(s)[0]
        self.assertTrue(all(t.cities[p['city']].owner == t.player for p in proposals(s)))
        post = t.extension['domestic']['factions'][t.player]
        civil = post['civil']
        post['civil'] = None
        self.assertFalse(proposals(s))
        post['civil'] = civil
        officer = t.officers[civil]
        hp = officer.health
        officer.health = 0
        self.assertFalse(proposals(s))
        officer.health = hp
        self.assertEqual(proposals(s)[0], first)
        account = books(t)
        account['used'] = account['total']
        self.assertFalse(proposals(s))
        with self.assertRaises(GameError):
            submit(s, first)
        self.assertEqual(seismic_recovery.sites(t)['wuwei']['waiting'], 100)
        self.assertFalse(account['orders'])

    def test_each_service_goes_through_a_single_normal_receipt(self):
        r = opening()
        s = r.session
        original = s.export_save(compact=True)
        for item in proposals(s):
            with self.subTest(kind=item['kind']):
                s.load_save(original, s.revision)
                t = s.game.state
                before = t.cities['wuwei']
                submit(s, item)
                after = s.game.state
                city = after.cities['wuwei']
                self.assertEqual(books(after)['orders'], [dict(kind=item['kind'], city='wuwei', cost=1)])
                self.assertLessEqual(before.gold-city.gold, item.get('gold', 0))
                self.assertGreaterEqual(before.gold-city.gold, item.get('gold_min', item.get('gold', 0)))
                if item['kind'] == 'treat_officer':
                    self.assertGreater(after.officers[item['payload']['officer']].health, item['health'])
                if item['kind'] == 'improve_prevention':
                    self.assertLess(after.extension['facilities']['cities']['wuwei']['damage'], item['damage'])
                if item['kind'].startswith('develop_'):
                    metric = item['kind'][8:]
                    self.assertGreater(after.extension['city_development']['cities']['wuwei'][metric], item['before'])
                r.reload(True)

    def test_crop_failure_shortage_market_limit_and_stock_protection(self):
        r = campaign('194-06', 'wei', 12)
        r.open(151514, 12, 'wei', public_granary_version=1)
        t = r.at(6)
        s = r.session
        self.assertFalse(any(p['kind']=='trade_grain' and p['city']=='jiyin' for p in proposals(s)))
        # Stress input isolates inventory, keeping the real crop failure and prices.
        t.cities['jiyin'].grain = 0
        gold = t.cities['jiyin'].gold
        buy = proposals(s)[0]
        self.assertEqual((buy['kind'], buy['crop'], buy['grain'], buy['gold']), ('trade_grain', 100, 2000, 54))
        submit(s, buy)
        city = s.game.state.cities['jiyin']
        self.assertEqual((city.grain, gold-city.gold, books(s.game.state, 'wei')['used']), (2000, 54, 1))
        self.assertFalse(any(p['kind']=='trade_grain' and p['city']=='jiyin' for p in proposals(s)))
        r.reload(True)
        s = opening().session
        with patch.object(strategic_granary, 'available', return_value=100):
            options = proposals(s)
            self.assertNotIn('relieve_city', [p['kind'] for p in options])
            self.assertEqual(options[0]['kind'], 'trade_grain')

    def test_plague_population_investment_is_paid_and_does_not_erase_losses(self):
        r = campaign('217-07', 'wei', 12)
        t = r.at(13)
        s = r.session
        order = next(p for p in proposals(s) if p['kind']=='develop_population' and p['city']=='wei')
        history = t.extension['road_disasters']['chronicle']
        self.assertEqual(history[-1]['episode'], 'jianan')
        submit(s, order)
        t = s.game.state
        self.assertEqual(t.extension['road_disasters']['chronicle'], history)
        self.assertGreater(t.extension['city_development']['cities']['wei']['population'], order['before'])
        self.assertEqual(books(t, 'wei')['used'], 1)
        r.reload(True)

    def test_ai_once_in_player_and_observer_and_old_version_unchanged(self):
        for version, seat in ((11, 'observer'), (12, 'observer'), (12, 'liu_yan'), (12, 'ma_teng'),
                              (13, 'observer'), (13, 'liu_yan'), (13, 'ma_teng')):
            with self.subTest(version=version, seat=seat):
                case = opening(seat, version)
                s = case.session
                if version == 11 or seat == 'observer':
                    self.assertFalse(proposals(s))
                with patch.object(response, 'run_ai', wraps=response.run_ai) as calls, \
                        patch.object(facilities, 'relieve_city', wraps=facilities.relieve_city) as relief:
                    if seat == 'observer':
                        case.order('observe_turn')
                    else:
                        case.order('end_turn')
                        case.order('ai', turn=1)
                    self.assertEqual(calls.call_count, int(version in (12, 13)))
                    expected = int(version in (12, 13) and seat != 'ma_teng')
                    self.assertEqual(relief.call_count, expected)
                t = s.game.state
                self.assertEqual(seismic_recovery.sites(t)['wuwei']['assisted'], expected*100)
                self.assertEqual(t.completed_ai_turns, [1])
                case.reload(True)

    def test_ai_shared_scans_owner_budget_and_interrupted_queue(self):
        s = opening('observer').session
        g, t = s.game, s.game.state
        t.phase = 'ai'
        owner = 'ma_teng'
        t.cities['wuwei'].grain = 0
        # A second city competes for the same faction's single emergency slot.
        t.extension['facilities']['cities']['tianshui']['damage'] = 8
        with patch.object(g, '_march_ids', wraps=g._march_ids) as scans, \
                patch.object(public_granary, 'headquarters', wraps=public_granary.headquarters) as seats:
            plans = response._plans(g, t, {owner})
            self.assertEqual((scans.call_count, seats.call_count), (1, 1))
        self.assertEqual({p['city'] for p in plans}, {'wuwei', 'tianshui'})
        t.extension['ai_queue'] = ['wuwei']
        response.run_ai(g, t)
        self.assertEqual(books(t)['used'], 0)
        t.extension['ai_queue'] = []
        response.run_ai(g, t)
        self.assertEqual(books(t)['orders'], [dict(kind='trade_grain', city='wuwei', cost=1)])
        self.assertGreater(t.cities['wuwei'].grain, 0)

    def test_two_columns_one_repair_one_payment(self):
        case = quake.FieldDamage()
        case.session = campaign('190-01', 'liu_yan', 12).session
        case.open(116863, 12)
        for origin, officer in [('fuxian',960), ('hanzhong',937)]:
            case.order('transfer', source=origin, target='shujun', officers=[officer], route_mode='land')
        case.until(14)
        case.send(True, 'shujun', 'zhuti', 924)
        case.send(False, 'shujun', 'zhuti', 937)
        t = case.until(16)
        s = case.session
        start = t.cities['qianwei'].gold
        units = s.view()['catalog']['map_field']['units']
        self.assertEqual({u['kind'] for u in units}, {'convoy','march'})
        repair, = [p for p in proposals(s) if p['kind']=='field_response']
        self.assertEqual(repair['city'], 'qianwei')
        submit(s, repair)
        t = s.game.state
        self.assertNotIn('nanguang:qianwei:land', road_disasters.blocked(t))
        self.assertEqual((books(t, t.player)['used'], start-t.cities['qianwei'].gold), (1,120))
        self.assertFalse(any(p['kind']=='field_response' for p in proposals(s)))
        case.reload(True)
