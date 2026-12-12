"""A shared route search must preserve the per-target search and its tie order."""
from random import Random
from unittest import TestCase
from unittest.mock import patch

from remake import logistics, march_core, route_hazards, winter_weather
from test_remake_regional_market import OWNER, SOURCE, TARGET, controlled


class SupplyRouteBatchTests(TestCase):
    def test_direct_queries_share_adjacency_and_keep_parallel_link_order(self):
        from remake.campaign import Catalog
        from test_remake_winter_weather import Headless, ROOT
        game = Headless(Catalog(ROOT/'game/data/campaigns/208-10.json'), record_journal=False)
        game.command('new', dict(faction='observer', seed=2026), 0)
        state = game.state
        routes = game._known_routes(state)
        water = next(row for row in routes if row['mode'] in ('river', 'sea'))
        a, b = water['from'], water['to']
        def read():
            return game._python_travel_path(state, a, b, state.cities[b].owner, water['mode'])
        reference = read()
        self.assertIsNotNone(reference)
        with game._strategy_routes():
            self.assertEqual(read(), reference)
            _, adjacency, _ = game._python_route_graph(state)
            index = adjacency['fastest']
            self.assertEqual(index[a], [r for r in routes if a in (r['from'], r['to'])])
            self.assertEqual(read(), reference)
            self.assertIs(game._python_route_graph(state)[1]['fastest'], index)
            state.month = state.month % 12 + 1
            self.assertIsNot(game._python_route_graph(state)[1], adjacency)
            changed = read()
        self.assertEqual(changed, read())

    def test_qualified_route_batches_match_independent_queries_after_input_changes(self):
        with winter_weather.experiment(5, adjustments=winter_weather.CORRECTIONS):
            game = controlled()
        state = game.state
        random = Random(3021)
        keys = list(state.cities)
        policy = logistics._pool(state)['cities'][SOURCE]['policy']
        with march_core.using_backend('python'):
            for revision in range(20):
                state.month = revision % 12 + 1
                state.cities[TARGET].owner = OWNER if revision % 3 else 'neutral'
                pool = state.extension[winter_weather.POOL]
                pool['tick'] = revision
                for index, row in enumerate(pool['regions'].values()):
                    row.update(severity=(revision + index) % 3, depth=revision % 7)
                for index, row in enumerate(pool['ice'].values()):
                    row['state'] = (revision + index) % 4
                policy.update(allow_sea=bool(revision % 2), allow_special=bool(revision % 3))
                owned = [key for key, city in state.cities.items() if city.owner == OWNER]
                pairs = [(random.choice(owned if slot % 2 else keys), random.choice(owned))
                         for slot in range(50)]
                before = game.to_dict()
                engine = logistics._safe_engine(game, policy)
                expected = {f'{a}:{b}:{mode}': engine._python_travel_path(state, a, b, OWNER, mode)
                            for a, b in pairs for mode in ('land', 'fastest')}
                with patch.object(engine, '_known_routes', wraps=engine._known_routes) as graph:
                    actual = engine._python_supply_paths(state, OWNER, pairs)
                self.assertEqual(graph.call_count, 1)
                self.assertEqual(list(expected.items()), list(actual.items()))
                self.assertEqual(game.to_dict(), before)

    def test_multiple_targets_share_the_same_search_and_owner_access(self):
        game = controlled()
        state = game.state
        owned = [key for key, city in state.cities.items() if city.owner == OWNER and key != SOURCE]
        self.assertGreater(len(owned), 1)
        pairs = [(SOURCE, key) for key in owned]
        with patch.object(game, '_python_path_search', wraps=game._python_path_search) as search:
            actual = game._python_supply_paths(state, OWNER, pairs)
        self.assertEqual(search.call_count, 2)
        self.assertTrue(any(quote is not None for quote in actual.values()))

    def test_phase_reuses_physical_legs_but_rechecks_access_and_weather(self):
        with winter_weather.experiment(5, adjustments=winter_weather.CORRECTIONS):
            game = controlled()
        state = game.state
        pairs = [(SOURCE, TARGET)]
        game._ai_routes = (game.catalog.data, {})
        for region in state.extension[winter_weather.POOL]['regions'].values():
            region['severity'] = 1
        with patch.object(route_hazards, 'evaluate_leg', wraps=route_hazards.evaluate_leg) as evaluate:
            first = game._python_supply_paths(state, OWNER, pairs)
            evaluated = evaluate.call_count
            self.assertGreater(evaluated, 0)
            self.assertEqual(game._python_supply_paths(state, OWNER, pairs), first)
            self.assertEqual(evaluate.call_count, evaluated)
            state.cities[TARGET].owner = 'neutral'
            self.assertTrue(all(q is None for q in game._python_supply_paths(state, OWNER, pairs).values()))
            state.cities[TARGET].owner = OWNER
            state.extension[winter_weather.POOL]['tick'] += 1
            self.assertEqual(game._python_supply_paths(state, OWNER, pairs), first)
            self.assertGreater(evaluate.call_count, evaluated)

    def test_batch_input_order_multiplicity_and_iterators_preserve_quotes(self):
        game = controlled()
        random = Random(596)
        examples = [(SOURCE, TARGET), (TARGET, SOURCE), (SOURCE, SOURCE), ('missing', TARGET)]
        for size in range(16):
            pairs = random.choices(examples, k=size)
            reference = {f'{a}:{b}:{mode}': game._python_travel_path(game.state, a, b, OWNER, mode)
                         for a, b in pairs for mode in ('land', 'fastest')}
            actual = game._python_supply_paths(game.state, OWNER, iter(pairs))
            self.assertEqual(list(actual.items()), list(reference.items()), pairs)

    def test_phase_shares_weather_costs_across_scoped_calls(self):
        with winter_weather.experiment(5, adjustments=winter_weather.CORRECTIONS):
            game = controlled()
        state = game.state
        game._ai_routes = (game.catalog.data, {})
        for region in state.extension[winter_weather.POOL]['regions'].values():
            region['severity'] = 1

        def read():
            return game._python_supply_paths(state, OWNER, [(SOURCE, TARGET)], prepared_directions={})
        with patch.object(route_hazards, 'evaluate_leg', wraps=route_hazards.evaluate_leg) as evaluate:
            first = read()
            calls = evaluate.call_count
            self.assertGreater(calls, 0)
            self.assertEqual(read(), first)
            self.assertEqual(evaluate.call_count, calls)
            state.extension[winter_weather.POOL]['tick'] += 1
            self.assertEqual(read(), first)
            self.assertGreater(evaluate.call_count, calls)

    def test_strategic_queries_resume_search_and_recheck_transit(self):
        with winter_weather.experiment(5, adjustments=winter_weather.CORRECTIONS):
            game = controlled()
        state = game.state
        for region in state.extension[winter_weather.POOL]['regions'].values():
            region['severity'] = 1
        holdings = [key for key, city in state.cities.items() if city.owner == OWNER and key != SOURCE]
        self.assertGreaterEqual(len(holdings), 2)
        pairs = [(SOURCE, target) for target in holdings]
        expected = game._python_supply_paths(state, OWNER, pairs)
        with game._strategy_routes(), patch.object(game, '_walk_paths', wraps=game._walk_paths) as walk:
            for pair in pairs:
                for key, answer in game._python_supply_paths(state, OWNER, [pair]).items():
                    self.assertEqual(expected[key], answer)
            self.assertEqual(walk.call_count, 2)
            # Closing a transit city invalidates both partially explored trees.
            state.cities[holdings[0]].owner = 'wei'
            revised = game._python_supply_paths(state, OWNER, pairs)
            self.assertEqual(walk.call_count, 4)
            state.extension[winter_weather.POOL]['tick'] += 1
            self.assertEqual(game._python_supply_paths(state, OWNER, pairs), revised)
            self.assertEqual(walk.call_count, 6)
        self.assertEqual(revised, game._python_supply_paths(state, OWNER, pairs))
        self.assertFalse(hasattr(game, '_supply_search'))

    def test_native_winter_legs_are_batched_across_filtered_graphs(self):
        if not march_core.enabled():
            self.skipTest('native route batch required')
        from remake import ai_core

        with winter_weather.experiment(5, adjustments=winter_weather.CORRECTIONS):
            game = controlled()
        state = game.state
        for region in state.extension[winter_weather.POOL]['regions'].values():
            region['severity'] = 1
        policy = logistics._pool(state)['cities'][SOURCE]['policy']
        pairs = [(SOURCE, TARGET), (TARGET, SOURCE)]
        expected = logistics._safe_engine(game, policy)._python_supply_paths(state, OWNER, pairs)
        with game._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as batch:
            game._python_supply_paths(state, OWNER, [(SOURCE, TARGET)])
            batch.assert_not_called()
            game._python_supply_paths(state, OWNER, pairs)
            safe = logistics._safe_engine(game, policy)
            self.assertEqual(expected, safe._python_supply_paths(state, OWNER, pairs))
            ops = [call.args[0] for call in batch.call_args_list]
            # This territory has only land. The first search must receive
            # every permitted new road, the filtered graph must reuse them.
            self.assertEqual(ops, ['supply_forest', 'supply_forest'])
            opened, filtered = batch.call_args_list
            self.assertGreater(len(opened.kwargs['routes']), 0)
            self.assertEqual(len(opened.kwargs['routes']), len(opened.kwargs['dated']))
            self.assertTrue(all(r['mode'] == 'land' for r in opened.kwargs['routes']))
            self.assertEqual(filtered.kwargs['routes'], [])
            self.assertTrue(all(row[4] is not None for row in filtered.kwargs['dated']))
            state.extension[winter_weather.POOL]['tick'] += 1
            self.assertEqual(expected, safe._python_supply_paths(state, OWNER, pairs))
            self.assertEqual(len(batch.call_args_list), len(ops) + 1)
            self.assertEqual(batch.call_args.args[0], 'supply_forest')
            for region in state.extension[winter_weather.POOL]['regions'].values():
                region['severity'] = 2
            changed = safe._python_supply_paths(state, OWNER, pairs)
            self.assertEqual(batch.call_args.args[0], 'supply_forest')
            self.assertEqual(len(batch.call_args_list), len(ops) + 2)
        self.assertEqual(changed, logistics._safe_engine(game, policy)._python_supply_paths(state, OWNER, pairs))

    def test_clear_supply_trees_match_rust_for_friendly_endpoints_and_policy_changes(self):
        from remake import ai_core
        if not ai_core.enabled():
            self.skipTest('native reference required')
        game = controlled()
        state = game.state
        self.assertFalse(winter_weather.movement(state))
        owned = [key for key, city in state.cities.items() if city.owner == OWNER]
        pairs = [(SOURCE, key) for key in state.cities] + [(key, SOURCE) for key in owned]
        excluded = [road['id'] for road in game.catalog.data['travel_routes'] if road['mode'] == 'sea']
        with game._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as invoke:
            for month, denial, occupant in [(2, [], OWNER), (2, [], OWNER), (2, excluded, OWNER),
                                            (2, excluded, 'wei'), (9, [], OWNER)]:
                state.month = month
                state.cities[TARGET].owner = occupant
                expected = ai_core.invoke('strategic_routes', data=game.catalog.data, **march_core.state_input(state, OWNER),
                                          owner=OWNER, pairs=pairs, excluded=denial)
                actual = ai_core.routes(game, state, OWNER, pairs, excluded=denial)
                self.assertEqual(list(actual.items()), list(expected.items()))
                if not denial and month == 2:
                    previous = sum(call.args[0] == 'supply_forest' for call in invoke.call_args_list)
                    self.assertGreater(previous, 0)
                    ai_core.routes(game, state, OWNER, pairs)
                    self.assertEqual(sum(call.args[0] == 'supply_forest' for call in invoke.call_args_list), previous)

    def test_dated_forests_match_directed_legs_and_prepriced_search_all_months(self):
        if not march_core.enabled():
            self.skipTest('native route batch required')
        import json
        from remake import ai_core, travel, winter_travel
        from remake.campaign import Catalog
        from test_remake_winter_weather import Headless, ROOT
        game = Headless(Catalog(ROOT/'game/data/campaigns/227-02.json'), record_journal=False)
        with winter_weather.experiment(5, adjustments=winter_weather.CORRECTIONS):
            game.command('new', dict(faction='observer', seed=2026), 0)
        state = game.state
        for city in state.cities.values():
            city.owner = OWNER
        pool = state.extension[winter_weather.POOL]
        seen = set()
        with game._strategy_routes():
            for month in range(1, 13):
                state.month = month
                cold = month in (1, 2, 4, 10, 11, 12)
                for n, row in enumerate(pool['regions'].values()):
                    row.update(severity=(n+month) % 4 if cold else 0,
                               depth=(n+month) % 8 if cold else 0)
                for n, row in enumerate(pool['ice'].values()):
                    row['state'] = (n+month) % 4 if cold else 0
                graph = game._python_route_graph(state, batch_supply=True)
                access = frozenset(state.cities)
                roads = [r for r in graph[0] if r['from'] in access and r['to'] in access]
                checks = [(i, a, b, month) for i, r in enumerate(roads)
                          for a,b in ((r['from'],r['to']), (r['to'],r['from']))]
                baseline = ai_core.invoke('restore_route_legs', data=game.catalog.data,
                                          routes=roads, checks=checks)
                ids, edges, legs, parents, _ = game._first_supply_forest(
                    graph, access, {}, state, OWNER)
                reference = []
                for leg in baseline:
                    if leg is None:
                        continue
                    seen.add((cold,leg['mode']))
                    rank = winter_travel.time_rank(game,state,leg) if cold else leg['days']
                    reference.append((ids[leg['from']], ids[leg['to']], rank,
                                      leg['distance_km'], leg['mode']=='land'))
                self.assertEqual(len(reference),len(legs))
                for i, original in enumerate(leg for leg in baseline if leg is not None):
                    rebuilt = legs[i]
                    if type(rebuilt) is tuple:
                        pair, raw, src, dst = rebuilt
                        rebuilt = travel._land_leg(raw, src, dst, pair[src])
                    self.assertEqual(json.dumps(rebuilt), json.dumps(original))
                    self.assertEqual(edges[i], reference[i])
                self.assertEqual(list(parents.values()), ai_core.invoke(
                    'supply_forest', nodes=len(ids), edges=reference,
                    sources=[ids[k] for k in parents]))
        self.assertEqual(seen, {(cold,mode) for cold in (False,True)
                                for mode in ('land','river','sea')})

    def test_dated_graph_rechecks_access_and_discards_failed_phase(self):
        if not march_core.enabled():
            self.skipTest('native route batch required')
        from remake import ai_core
        game = controlled()
        state = game.state
        pairs = [(SOURCE,TARGET),(TARGET,SOURCE)]
        baseline = game._python_supply_paths(state, OWNER, pairs)
        with self.assertRaisesRegex(ValueError, 'Incomplete dated'), game._strategy_routes():
            with patch.object(ai_core, 'invoke', return_value=([],[])):
                game._python_supply_paths(state, OWNER, pairs)
        self.assertFalse(hasattr(game, '_supply_search'))
        with game._strategy_routes():
            self.assertEqual(game._python_supply_paths(state, OWNER, pairs), baseline)
            state.cities[TARGET].owner = 'wei'
            self.assertIsNone(game._python_supply_paths(state, OWNER, pairs)[f'{SOURCE}:{TARGET}:land'])
            state.cities[TARGET].owner = OWNER
            self.assertEqual(game._python_supply_paths(state, OWNER, pairs), baseline)
