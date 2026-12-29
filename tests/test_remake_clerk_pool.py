"""Campaign transactions, including a real last-city victory and same-turn commands."""

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source'))
from campaign_fixtures import controlled_catalog
from test_remake_civil_staff_campaign import staff_catalog
from remake import (
    civil_staff as staff,
    clerk_pool as pool,
    command_books,
    diplomacy,
    family_ai,
    households,
    realm_support,
)
from remake.campaign import Campaign, Catalog
from remake.errors import GameError


def new(catalog=None, player='shu', seed=2026, families=True):
    game = Campaign(catalog or staff_catalog(free=False, extra=True))
    game.command('new', dict(faction=player, seed=seed, **({'households': True} if families else {})), 0)
    return game


def cmd(game, kind, **payload):
    return game.command(kind, payload, game.revision)


def manage(game, action, key):
    return cmd(game, 'manage_staff', city='xiangyang', action=action, candidate=key)


def ledger(game):
    return game.state.extension['civil_staff']


def ids(game, group='main'):
    return [p['id'] for p in pool.view(game, game.state)[group]]


def append(game, owner, site, n):
    result = []
    for _ in range(n):
        p = staff.new_candidate(game, game.state, site)
        pool.file(ledger(game), owner, site, p)
        result.append(p['id'])
    return result


def capture(game, alone=False):
    s = game.state
    if alone:
        diplomacy._accept_surrender(game, s, 'wei', 'wu', [s.cities['jiangxia']])
    a, b = s.cities['nanyang'], s.cities['xiangyang']
    for i in b.roster.officer_ids:
        b.reserves += s.officers[i].troops
        s.officers[i].troops = 0
    staff.synchronize(game, s, checks=False)
    game._start_expanded_battle(s, a, b, [123])
    assert s.battle['outcome'] == 'victory'
    cmd(game, 'settle', battle_id=s.battle['id'])


class ClerkPoolTests(unittest.TestCase):
    def reload(self, g):
        g.validate(g.state)
        save = g.export_save(compact=True)
        g.load_save(save, g.revision)
        self.assertEqual(save, g.export_save(compact=True))

    def refused(self, g, kind, **payload):
        before = g.export_save()
        rev = g.revision
        with self.assertRaises(GameError):
            cmd(g, kind, **payload)
        self.assertEqual((g.revision, g.export_save()), (rev, before))

    def test_defer_keep_id_across_months_hire_elsewhere_and_stale_rollback(self):
        g = new()
        key, other = ids(g)
        profile = deepcopy(ledger(g)['cities']['nanjun']['candidate'])
        manage(g, 'keep', key)
        self.assertEqual(ids(g), [key, other])
        self.assertIsNone(ledger(g)['cities']['nanjun']['candidate'])
        self.assertEqual(command_books.remaining(g.state, 'shu'), 3)
        self.refused(g, 'hire_staff', city='nanjun', candidate=key)
        for _ in range(10):
            turn = g.state.turn
            cmd(g, 'end_turn')
            for _ in range(30):
                if g.state.phase != 'ai':
                    break
                cmd(g, 'ai', turn=turn)
            if g.state.phase == 'arrivals':
                cmd(g, 'arrivals')
            self.assertEqual(g.state.turn, turn + 1)
        self.assertGreaterEqual(staff.month_index(g.state), profile['expires_month'])
        self.assertEqual(ids(g)[:2], [key, other])
        self.assertFalse(pool.view(g, g.state)['main'][1]['live'])
        self.reload(g)
        gold = g.state.cities['xiangyang'].gold
        cmd(g, 'hire_staff', city='xiangyang', candidate=key, from_pool=True)
        self.assertEqual(g.state.cities['xiangyang'].gold, gold - 60)
        self.assertIn(key, g.state.cities['xiangyang'].roster.officer_ids)
        self.assertEqual(ledger(g)['people'][key]['profile'], profile['profile'])
        self.refused(g, 'hire_staff', city='xiangyang', candidate=key, from_pool=True)
        self.reload(g)

    def test_paid_replacement_is_exactly_one_draw_and_free_management_still_works(self):
        g = new()
        first, key = ids(g)
        before = g.export_save()
        original = pool.view(g, g.state)['main'][1]
        number = ledger(g)['next_id']
        rng = deepcopy(g.state.rng)
        gold = g.state.cities['xiangyang'].gold
        for n in range(3):
            with patch.object(staff, 'new_candidate', wraps=staff.new_candidate) as draw:
                cmd(g, 'refresh_staff', city='xiangyang', candidate=key)
                self.assertEqual(draw.call_count, 1)
            self.assertEqual(ids(g), [first, f'clerk-{number + n:06d}'])
            self.assertEqual(g.state.cities['xiangyang'].gold, gold - (n + 1) * 60)
            self.assertEqual(command_books.remaining(g.state, 'shu'), 2 - n)
            self.refused(g, 'refresh_staff', city='xiangyang', candidate=key)
            key = ids(g)[-1]
        last = pool.view(g, g.state)['main'][1]
        for field in ('gender', 'profile', 'portrait', 'name'):
            self.assertNotEqual(original[field], last[field])
        self.assertLessEqual(40, last['profile']['leadership'])
        self.assertLessEqual(last['profile']['leadership'], 60)
        self.assertNotEqual(original['profile']['leadership'], last['profile']['leadership'])
        self.assertEqual(g.state.rng, rng)
        self.refused(g, 'refresh_staff', city='xiangyang', candidate=key)
        manage(g, 'drop', key)
        self.assertEqual(ids(g), [first])
        g.load_save(before, g.revision)
        g.state.cities['xiangyang'].gold = 59
        self.refused(g, 'refresh_staff', city='xiangyang', candidate=first)
        self.refused(g, 'manage_staff', city='xiangyang', candidate=first, action='refresh')
        self.refused(
            g,
            'manage_staff',
            city='xiangyang',
            candidate=ledger(g)['cities']['yingchuan']['candidate']['id'],
            action='drop',
        )

    def test_live_and_deferred_share_one_fifo_and_replacement_receipt(self):
        g = new(families=False)
        oldest, second = ids(g)
        manage(g, 'keep', oldest)
        rest = append(g, 'shu', 'runan', 9)
        pool.trim(g, g.state)
        self.assertEqual(ids(g), [second] + rest)
        event = g.state.extension['events']['items'][-1]
        self.assertEqual((event['details']['staff_id'], event['details']['reason']), (oldest, 'replaced'))
        more = append(g, 'shu', 'nanjun', 1)
        pool.trim(g, g.state)
        self.assertEqual(ids(g), rest + more)
        self.assertIsNone(ledger(g)['cities']['runan']['candidate'])
        self.reload(g)
        entry = ledger(g)['reserves']['shu']['kept'][0]
        ledger(g)['reserves']['shu']['waiting'].append(deepcopy(entry))
        with self.assertRaises(ValueError):
            staff.validate(g, g.state)

    def test_legacy_opening_over_limit_migrates_without_randomness(self):
        # Reproduce a v2 save with the former per-city offers.
        with patch.object(
            pool, 'trim', side_effect=lambda game, s, **kw: pool.index(s.extension['civil_staff'])
        ):
            with patch.object(pool, 'validate'):
                g = new(Catalog(ROOT / 'game/data/campaigns/184-02.json'), player='han')
                self.assertGreater(len(ids(g)), 10)
                save = g.export_save()
                retained, rng = ids(g)[-10:], deepcopy(g.state.rng)
        g.load_save(save, g.revision)
        self.assertEqual(ids(g), retained)
        self.assertEqual(g.state.rng, rng)
        self.reload(g)

    def test_candidates_can_only_receive_marriage_no_implicit_pay_or_seat(self):
        g = new()
        key = ids(g)[0]
        self.refused(g, 'strategy', action='marry', city='nanjun', first=key, second=951)
        manage(g, 'keep', key)
        people = list(households._candidates(g, g.state, ai_owners={'shu'}))
        only = [p for p in people if p.get('pool_only')]
        self.assertIsNone(family_ai._choice(only, 99, {k: 900 for k in g.state.cities}, 951))
        a, b = family_ai._choice(
            [dict(next(p for p in people if p['key'] == 951), age=24), only[0]], 99, {'xiangyang': 900}, 951
        )
        self.assertEqual((a['key'], b['key']), (951, key))
        # One decision, one new view after removing the spouse. No per-pair scans.
        old = ids(g)
        observations = []
        index = pool.index

        def observe(*args, **kwargs):
            result = index(*args, **kwargs)
            observations.append([e['person']['id'] for e in result['shu']])
            return result

        with patch.object(pool, 'index', side_effect=observe):
            cmd(g, 'strategy', action='marry', city='xiangyang', first=951, second=key)
        self.assertEqual(observations, [old, old[1:]])
        self.assertNotIn(key, ids(g))
        self.assertEqual(ledger(g)['discharges'][key], 'local')
        self.assertNotIn(key, g.state.cities['xiangyang'].roster.officer_ids)
        self.assertFalse(ledger(g)['people'][key]['working'])
        self.assertEqual(g.state.cities['xiangyang'].gold, 1160)
        self.reload(g)
        cmd(g, 'rehire_staff', city='xiangyang', staff=key)
        self.assertIn(key, g.state.cities['xiangyang'].roster.officer_ids)
        self.assertEqual(g.state.extension['households']['couples'][0]['parents'], [951, key])
        self.reload(g)

    def test_surrender_overflow_selective_admission_discard_and_direct_match(self):
        g = new()
        before = ids(g) + append(g, 'shu', 'xiangyang', 7)
        live = ledger(g)['cities']['yingchuan']['candidate']['id']
        incoming = append(g, 'wei', 'nanyang', 6)
        diplomacy._accept_surrender(g, g.state, 'shu', 'wei', diplomacy._holdings(g.state, 'wei'))
        staff.synchronize(g, g.state, checks=False)
        self.assertEqual(ids(g), before + [live])
        self.assertEqual(ids(g, 'waiting'), incoming)
        self.refused(g, 'manage_staff', city='xiangyang', candidate=incoming[0], action='admit')
        self.refused(g, 'hire_staff', city='xiangyang', candidate=incoming[0], from_pool=True)
        manage(g, 'drop', before[0])
        manage(g, 'admit', incoming[-1])
        self.assertEqual(ids(g), before[1:] + [live, incoming[-1]])
        self.reload(g)
        choices = list(households._candidates(g, g.state))
        a = next(p for p in choices if p['key'] == 951)
        match = next(p['key'] for p in choices if p['key'] in incoming[:-1] and households._compatible(a, p))
        cmd(g, 'strategy', action='marry', city=a['city'], first=a['key'], second=match)
        self.assertNotIn(match, ids(g, 'waiting'))
        rest = ids(g, 'waiting')
        manage(g, 'drop', rest[0])
        self.assertEqual(ids(g, 'waiting'), rest[1:])
        self.reload(g)

    def test_final_battle_has_three_destinations_no_duplicate_settlement(self):
        g = new(controlled_catalog(), 'wei', 1)
        own = append(g, 'wei', 'nanyang', 9)
        incoming = append(g, 'shu', 'xiangyang', 4)
        with patch.object(realm_support, '_refuges', wraps=realm_support._refuges) as search:
            capture(g)
            self.assertEqual(search.call_count, 1)
        self.assertEqual(ids(g), own + incoming[:1])
        self.assertEqual(ids(g, 'waiting'), incoming[1:])
        self.assertEqual(
            [g.state.officers[k].faction_id for k in (999, 951, 146, 439)], ['wei', 'wu', None, None]
        )
        displaced = g.state.extension['diplomacy']['displaced']
        self.assertEqual({k for k,v in displaced.items() if v == 'shu'}, {'146','439'})
        options = {p['key'] for p in households._candidates(g,g.state) if p.get('recruit') == 'displaced'}
        self.assertEqual(options,{146,439})
        snapshot = g.revision, g.export_save()
        cmd(g, 'settle', battle_id=g.state.settled_battles[-1])
        self.assertEqual(snapshot, (g.revision, g.export_save()))
        self.reload(g)

    def test_displaced_origin_survives_late_family_enable_and_normal_hiring(self):
        g = new(controlled_catalog(), 'wei', 1, families=False)
        capture(g)
        self.reload(g)
        cmd(g,'strategy',city='xiangyang',action='family_enable')
        options = lambda: {p['key'] for p in households._candidates(g,g.state) if p.get('recruit')}
        self.assertEqual(options(), {146,439})
        # Permit a normal local hire without simulating another turn.
        del g.state.extension['officer_actions']['123']
        with patch('remake.domestic.personnel_chance',return_value=100):
            cmd(g,'recruit_officer',city='xiangyang',actor=123,officer=146)
        self.assertEqual(g.state.officers[146].faction_id,'wei')
        self.assertEqual(g.state.extension['diplomacy']['displaced'],{'439':'shu'})
        self.reload(g)
        self.assertEqual(options(), {439})

    def test_last_opponent_including_captives_joins_without_rng_or_troop_loss(self):
        for seed in (1, 18402, 20810):
            g = new(controlled_catalog(), 'wei', seed)
            s = g.state
            members = list(s.cities['xiangyang'].roster.officer_ids)
            prisoner = s.officers[439]
            s.cities['xiangyang'].roster.officer_ids.remove(439)
            diplomacy.capture(s, prisoner, city='nanyang', captor='wei', origin='shu')
            s.cities['nanyang'].reserves += prisoner.troops
            prisoner.faction_id, prisoner.loyalty, prisoner.troops = None, 0, 0
            with patch.object(realm_support, '_refuges', side_effect=AssertionError):
                capture(g, alone=True)
            self.assertFalse(g.state.extension['diplomacy']['prisoners'])
            self.assertTrue(all(g.state.officers[k].faction_id == 'wei' for k in members))
            self.reload(g)

    def test_partial_loss_keeps_nominee_and_chain_surrender_forwards_both_lists(self):
        g = new()
        s = g.state
        nominee = ids(g)[0]
        s.cities['nanjun'].owner = 'wei'
        staff.synchronize(g, s, checks=False)
        self.assertIn(nominee, ids(g))
        self.assertFalse(pool.view(g, s)['main'][0]['live'])
        expected = set(ids(g))
        expected.update(append(g, 'wei', 'nanyang', 9))
        expected.add(ledger(g)['cities']['yingchuan']['candidate']['id'])
        expected.update(append(g, 'wu', 'jiangxia', 9))
        diplomacy._accept_surrender(g, s, 'wei', 'wu', diplomacy._holdings(s, 'wu'))
        diplomacy._accept_surrender(g, s, 'shu', 'wei', diplomacy._holdings(s, 'wei'))
        staff.synchronize(g, s, checks=False)
        self.assertEqual(len(ids(g)), 10)
        self.assertEqual(len(ids(g, 'waiting')), 11)
        self.assertEqual(set(ids(g) + ids(g, 'waiting')), expected)
        self.assertEqual(set(ledger(g)['reserves']), {'shu'})
        self.reload(g)

    def test_loyalty_uses_same_draw_at_different_thresholds(self):
        # Only the loyalty of one non-ruler differs between these real battles.
        outcomes = []
        for loyalty in (1, 100):
            g = new(controlled_catalog(), 'wei', 1)
            g.state.officers[146].loyalty = loyalty
            capture(g)
            outcomes.append(g.state.officers[146].faction_id)
        self.assertEqual(outcomes[0], 'wei')
        self.assertNotEqual(outcomes[1], 'wei')

    def test_overflow_can_be_rerolled_without_displacing_main_and_tampering_is_rejected(self):
        g = new()
        before = ids(g) + append(g, 'shu', 'runan', 8)
        diplomacy._accept_surrender(g, g.state, 'shu', 'wei', diplomacy._holdings(g.state, 'wei'))
        staff.synchronize(g, g.state, checks=False)
        (key,) = ids(g, 'waiting')
        cmd(g, 'refresh_staff', city='xiangyang', candidate=key)
        self.assertNotIn(key, ids(g, 'waiting'))
        self.assertEqual(len(ids(g, 'waiting')), 1)
        self.assertEqual(ids(g), before)
        self.reload(g)
        ledger(g)['reserves']['shu']['waiting'][0]['person']['profile']['leadership'] = 100
        with self.assertRaises(ValueError):
            staff.validate(g, g.state)
