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

    def test_resident_quotes_reuse_a_graph_and_close_even_on_rollback(self):
        from remake import ai_core
        if not march_core.enabled():
            self.skipTest('native supply planner required')
        game = controlled()
        state = game.state
        third = next(k for k, c in state.cities.items() if c.owner == OWNER and k not in (SOURCE, TARGET))
        initial = [(SOURCE, TARGET), (TARGET, SOURCE)]
        later = [(SOURCE, third), (third, TARGET)]
        expected = game._python_supply_paths(state, OWNER, initial+later)
        old = game.export_save()
        with patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as calls:
            with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                with game._strategy_routes():
                    first = game._python_supply_paths(state, OWNER, initial)
                    self.assertTrue(all(expected[k] == v for k,v in first.items()))
                    for result in first.values():
                        if result:
                            result['path'].clear()
                    second = game._python_supply_paths(state, OWNER, initial+later)
                    self.assertEqual(second, expected)
                    self.assertEqual(game._python_supply_paths(state, OWNER, initial+later), expected)
                    self.assertEqual([c.args[0] for c in calls.call_args_list if c.args[0].startswith('supply_')],
                                     ['supply_forest', 'supply_paths'])
                    ticket = calls.call_args.kwargs['ticket']
                    self.assertNotIn('edges', calls.call_args.kwargs)
                    self.assertEqual(len(calls.call_args.kwargs['pairs']), 2)
                    raise RuntimeError('interrupted')
            self.assertEqual(calls.call_args.args[0], 'supply_close')
            self.assertEqual(calls.call_args.kwargs['ticket'], ticket)
        self.assertFalse(hasattr(game, '_supply_search'))
        with self.assertRaisesRegex(ValueError, 'Unknown supply planner'):
            ai_core.invoke('supply_paths', ticket=ticket, pairs=[[0,1]])
        self.assertEqual(old, game.export_save())

    def test_resident_slot_exhaustion_uses_exact_dense_fallback(self):
        from remake import ai_core
        if not march_core.enabled():
            self.skipTest('native supply planner required')
        game = controlled()
        state = game.state
        initial = [(SOURCE,TARGET),(TARGET,SOURCE)]
        expected = game._python_supply_paths(state,OWNER,initial)
        tickets = []
        try:
            for _ in range(16):
                reply = ai_core.invoke('supply_forest',nodes=2,edges=[],pairs=[[0,1]])
                self.assertIsNotNone(reply)
                tickets.append(reply[0])
            with game._strategy_routes(), patch.object(ai_core,'invoke',wraps=ai_core.invoke) as calls:
                self.assertEqual(game._python_supply_paths(state, OWNER, initial), expected)
                self.assertEqual(game._python_supply_paths(state, OWNER, initial), expected)
                batches = [c.kwargs for c in calls.call_args_list if c.args[0]=='supply_forest']
                self.assertEqual(len(batches), 2)
                self.assertIn('pairs', batches[0])
                self.assertIn('sources', batches[1])
        finally:
            for ticket in tickets:
                self.assertTrue(ai_core.invoke('supply_close',ticket=ticket))

    def test_seeded_resident_scatter_matches_dense_directed_forests(self):
        from remake import ai_core
        if not march_core.enabled():
            self.skipTest('native supply planner required')
        rng = Random(500005)
        for _ in range(64):
            n = rng.randrange(3, 19)
            edges = [(*rng.sample(range(n),2), rng.randrange(1,7), rng.randrange(1,9)/2, bool(rng.getrandbits(1)))
                     for _ in range(4*n)]
            # Preserve parallel edges, the input order and symmetric scores.
            edges += edges[:3]
            dense = ai_core.invoke('supply_forest', nodes=n, edges=edges, sources=list(range(n)))
            pairs = [(a,b) for a in range(n) for b in range(n) if a!=b]
            rng.shuffle(pairs)
            ticket = None
            seen = set()
            try:
                for batch in (pairs[:3], pairs[3:], pairs):
                    if ticket is None:
                        ticket, reply = ai_core.invoke('supply_forest', nodes=n, edges=edges, pairs=batch)
                    else:
                        reply = ai_core.invoke('supply_paths',ticket=ticket,pairs=batch)
                    new = {a for a,b in batch}
                    self.assertEqual(reply[0],len(new-seen))
                    seen.update(new)
                    expected = []
                    for a,b in batch:
                        for parent in dense[a]:
                            path, here = [], b
                            while here != a and parent[here] >= 0:
                                path.append(parent[here])
                                here = edges[path[-1]][0]
                            expected.append(path[::-1])
                    self.assertEqual(reply[1], expected)
            finally:
                if ticket is not None:
                    self.assertTrue(ai_core.invoke('supply_close',ticket=ticket))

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
