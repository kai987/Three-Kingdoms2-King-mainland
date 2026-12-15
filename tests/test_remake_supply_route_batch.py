"""A shared route search must preserve the per-target search and its tie order."""
from random import Random
from unittest import TestCase
from unittest.mock import patch

from remake import logistics, march_core, route_hazards, winter_weather
from test_remake_regional_market import OWNER, SOURCE, TARGET, controlled


class SupplyRouteBatchTests(TestCase):
    def test_share_native_path_summary_only_when_all_edges_match(self):
        game = controlled()
        nodes = {'a': 0, 'b': 1, 'c': 2}
        # Two parallel links into b. Both modes finish with the same b to c leg.
        legs = [dict(id=i, mode=mode, days=4, distance_km=120, **{'from': a, 'to': b})
                for i, (a, b, mode) in enumerate([('a', 'b', 'land'), ('a', 'b', 'river'),
                                                ('b', 'c', 'land')])]
        for variant in (0, 1):
            parents = {'a': ([-1, 0, 2], [-1, variant, 2])}
            trees = {'forest': (nodes, [], legs, parents, {})}
            def read():
                return game._native_supply_quotes(trees, None, nodes, {'a': ['c']}, game.state, OWNER)
            with patch.object(game, '_quote', wraps=game._quote) as priced:
                answers = read()
                land, fast = (answers['a', mode]['c'] for mode in ('land', 'fastest'))
                self.assertEqual(priced.call_count, 1 + variant)
                self.assertEqual(fast['routes'], [legs[variant], legs[2]])
                self.assertEqual(land['routes'], [legs[0], legs[2]])
                saved = read()
                for field in ('path', 'routes', 'modes'):
                    land[field].clear()
                    self.assertTrue(fast[field])
                self.assertEqual(read(), saved)
                self.assertEqual(priced.call_count, 1 + variant)

    def test_ice_free_routes_expire_between_reads_even_on_the_same_tick(self):
        from remake import winter_travel
        from remake.campaign import Catalog
        from test_remake_winter_weather import Headless, ROOT
        game = Headless(Catalog(ROOT/'game/data/campaigns/184-02.json'), record_journal=False)
        with winter_weather.experiment(5):
            game.command('new', dict(faction='observer', seed=2026), 0)
        state = game.state
        state.phase = 'ai'
        ice = state.extension[winter_weather.POOL]['ice']
        for row in ice.values():
            row['state'] = 0
        with game._strategy_routes():
            with winter_travel.candidate_quotes(game, state):
                self.assertTrue(winter_travel.ice_free_window(game, state))
                routes = game._known_routes(state)
                route = next(r for r in routes if r.get('river_segments')
                             and r['river_segments'][0]['reach_id'] in ice)
            reach = ice[route['river_segments'][0]['reach_id']]
            reach['state'] = 3
            with winter_travel.candidate_quotes(game, state):
                self.assertNotIn(route, game._known_routes(state))
            reach['state'] = 0
            self.assertEqual(game._known_routes(state), routes)

    def test_filtered_graphs_share_only_physical_dated_legs(self):
        game = controlled()
        state = game.state
        raw = next(r for r in game._known_routes(state)
                   if r['mode'] == 'land' and 'special' not in r
                   and route_hazards.route_allowed(game.catalog.data, r, r['from'], r['to'])
                   and route_hazards.route_allowed(game.catalog.data, r, r['to'], r['from']))
        a, b = raw['from'], raw['to']
        policy = dict(allow_sea=False, allow_special=True)
        with patch.object(route_hazards, 'evaluate_leg', wraps=route_hazards.evaluate_leg) as price:
            with game._strategy_routes():
                reference = game._python_route_graph(state)[2](raw, a, b)
                inland = logistics._safe_engine(game, policy)
                roads, _, prepared = inland._python_route_graph(state)
                self.assertFalse(any(r['mode'] == 'sea' for r in roads))
                self.assertEqual(prepared(raw, a, b), reference)
                self.assertEqual(price.call_count, 1)
                self.assertEqual(prepared(raw, b, a)[0]['from'], b)
                state.month = state.month % 12 + 1
                inland._python_route_graph(state)[2](raw, a, b)
                self.assertEqual(price.call_count, 3)
            with game._strategy_routes():
                game._python_route_graph(state)[2](raw, a, b)
                self.assertEqual(price.call_count, 4)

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
            self.assertEqual(ops, ['restore_route_legs', 'supply_forest', 'supply_forest'])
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
