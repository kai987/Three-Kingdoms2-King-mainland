"""Exercise actual Rust batches against the scalar campaign, including same-turn mutations."""
import json
import sys
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from random import Random
from types import SimpleNamespace as NS
from unittest import TestCase, skipUnless
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'source'))
from remake import ai_core, diplomacy, diplomacy_ai, domestic, march_core, strategic_ai
from remake import transport_allocation as dispatch
from remake.transport_demands import Demand
from test_remake_ai_council import opening
from test_remake_transport_coordination import offer


@skipUnless(march_core.enabled(), 'requires the native core')
class DecisionBatches(TestCase):
    def test_transport_is_stable_and_matches_exact_fraction_order(self):
        r = Random(8501)
        a = Demand('shu', 'city', 'a', 1, 19, 500, 500)
        b = replace(a, target='b', priority=2)
        rows = [offer(a, 'a', 1), offer(a, 'b', '1'), offer(b, 'c', 1), offer(a, 'a', 1)]
        with patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as call:
            # Keep the only escort for b. Integer 1 and string '1' are distinct.
            self.assertIs(dispatch.select(rows, 2, efficient=True), rows[1])
            self.assertEqual(call.call_count, 1)
            self.assertIs(dispatch.select(rows, 1, efficient=True), rows[0])
            self.assertEqual(call.call_count, 2)
            self.assertIsNone(dispatch.select([], 0, efficient=True))
            self.assertEqual(call.call_count, 2)
        for _ in range(160):
            rows = []
            for i in range(r.randrange(4, 22)):
                need = r.choice((1, 133, 10**10 + 17, 10**10 + 18))
                d = replace(a, kind=r.choice(('city', 'march', 'convoy')), priority=r.randrange(1, 6),
                            remaining=need, target=str(r.randrange(4)), deadline=r.randrange(8, 23))
                rows.append(offer(d, str(r.randrange(6)), r.randrange(5), books=r.randrange(1, 4),
                                  net=r.randrange(1, need + 1), tick=r.randrange(4, 19)))
            for efficient in (False, True):
                kwargs = dict(books=r.randrange(6), reserve_for_orders=r.randrange(4), efficient=efficient)
                self.assertIs(dispatch.select(rows, **kwargs), dispatch._select(rows, **kwargs))

    def test_offices_keep_manual_choices_and_reserve_the_sole_commander(self):
        ids = [10, 'clerk', 2]
        p = NS(intellect=80, politics=90, virtue=80, martial_strength=77)
        state = NS(officers={i: NS(alive=True, faction_id='a', health=99, profile=deepcopy(p)) for i in ids},
                   player='other', extension={})
        post = domestic._new_faction()
        cache = {}

        def compare(away=()):
            before = deepcopy(post)
            domestic._appoint(state, 'a', before, ids, away)
            domestic._appoint_all(state, [('a', post)], {'a': ids}, away, cache)
            self.assertEqual(post, before)

        with (patch.object(domestic.operations, 'stage', return_value=23),
              patch.object(domestic.operations, 'command_id', side_effect=lambda s, i: i == 2),
              patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as native):
            compare()
            self.assertEqual((post['civil'], post['military']), (10, 2))
            compare()
            self.assertEqual(native.call_count, 1)
            state.officers[10].health = 0
            compare()
            self.assertEqual(native.call_count, 2)
            self.assertEqual(post['civil'], 'clerk')
            post['manual_offices'] = ['civil']
            compare({2})
            self.assertIsNone(post['military'])
            state.officers[10].health = 80
            compare()
            self.assertEqual(post['civil'], 'clerk')
            self.assertEqual(post['military'], 2)

    def test_council_alliance_truce_and_conquest_refresh(self):
        game = opening()
        s = game.state
        ai = strategic_ai.StrategicAI(game, s)
        pool = diplomacy._pool(s)
        pool['treaties'] = {'shu|wu': s.turn + 2}
        pool['relations']['shu|wu'] = 100
        pool['truce'] = {}
        with game._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as calls:
            for i in range(4):
                if i == 1:
                    pool['truce']['shu|wei'] = s.turn + 2
                if i == 2:
                    pool['truce'].clear()
                    s.cities['jiangxia'].owner = 'wei'
                if i == 3:
                    pool['treaties'].clear()
                board = diplomacy_ai.Council(ai)
                for owner in board.holdings:
                    self.assertEqual(diplomacy.command_options(game, s, owner, council=board),
                                     diplomacy.command_options(game, s, owner))
                self.assertEqual(sum(c.args[0] == 'council' for c in calls.call_args_list), i+1)

    def test_target_shortlist_top_ten_ties_and_departures(self):
        game = opening()
        s = game.state
        ai = strategic_ai.StrategicAI(game, s)
        keys = sorted(s.cities)[:5]
        for j, k in enumerate(keys):
            ids = list(range(10000 + 14*j, 10014 + 14*j))
            s.cities[k].roster.officer_ids[:] = ids
            for i, ident in enumerate(ids):
                s.officers[ident] = NS(troops=97*i, alive=i != 12, health=int(i != 11))
        with (patch.object(game, '_march_ids', return_value=set()) as moving,
              patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as native):
            for step in range(2):
                if step:
                    moving.return_value.add(10013)
                for shortlist in (True, False):
                    with march_core.using_backend('python'):
                        expected = ai.target_strengths(keys[::-1], shortlist=shortlist)
                    result = ai.target_strengths(keys[::-1], shortlist=shortlist)
                    self.assertEqual(result, expected)
                    if shortlist:
                        self.assertEqual(list(result), keys[:3])
                self.assertEqual(native.call_count, 2*(step+1))
            self.assertLess(result[keys[0]][0], result[keys[1]][0])

    def test_route_delta_order_and_private_nested_geometry(self):
        game = opening()
        data = game.catalog.data
        roads = deepcopy(data['travel_routes'][:4])
        roads[0]['draw'] = [{'z': [0, 12.0], 'a': [3, 4]}]
        roads[0]['one_way'] = True
        batch = dict(catalog=data, road_book={})
        with patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as native:
            for step in range(3):
                if step == 2:
                    roads[0]['draw'][0]['z'][0] = 42
                expected = march_core.invoke('restore_route_legs', data=data, routes=roads, both_directions_month=5)
                dated = {}
                ai_core.price_roads(batch, roads, 5, dated)
                actual = [dated[id(r)][r[k]] for r in roads for k in ('from', 'to')]
                self.assertEqual(json.dumps(actual), json.dumps(expected))
                self.assertIsNone(actual[1])
                actual[0]['draw'][0]['z'][0] = -1
                self.assertNotEqual(roads[0]['draw'][0]['z'][0], -1)
                self.assertEqual(native.call_count, 1 + (step == 2))
