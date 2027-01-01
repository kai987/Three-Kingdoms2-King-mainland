"""A shared route search must preserve the per-target search and its tie order."""
from random import Random
from unittest import TestCase, skipUnless
from unittest.mock import patch

from remake import ai_core, logistics, march_core, route_hazards, winter_travel as travel, winter_weather
from test_remake_regional_market import OWNER, SOURCE, TARGET, controlled


class SupplyRouteBatchTests(TestCase):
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
        with (patch.object(route_hazards, 'evaluate_leg', wraps=route_hazards.evaluate_leg) as price,
              patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as native):
            def count():
                # Count priced directions on both backends. A full-atlas call
                # for one sparse query is never allowed.
                for call in native.call_args_list:
                    self.assertEqual(call.args[0], 'restore_route_legs')
                    self.assertEqual(len(call.kwargs['checks']), 1)
                    self.assertEqual(call.kwargs['routes'], [raw])
                return price.call_count + native.call_count
            with game._strategy_routes():
                reference = game._python_route_graph(state)[2](raw, a, b)
                self.assertEqual(reference[0],route_hazards._python_evaluate_leg(
                    game.catalog.data, raw, a, b, state.month))
                inland = logistics._safe_engine(game, policy)
                roads, _, prepared = inland._python_route_graph(state)
                self.assertFalse(any(r['mode'] == 'sea' for r in roads))
                self.assertEqual(prepared(raw, a, b), reference)
                self.assertEqual(count(), 1)
                self.assertEqual(prepared(raw, b, a)[0]['from'], b)
                state.month = state.month % 12 + 1
                inland._python_route_graph(state)[2](raw, a, b)
                self.assertEqual(count(), 3)
            with game._strategy_routes():
                game._python_route_graph(state)[2](raw, a, b)
                self.assertEqual(count(), 4)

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
            from remake import route_network
            denied = route_network.denied(game, state, state.cities[b].owner)
            _, adjacency, _ = game._python_route_graph(state, denied=denied)
            index = adjacency['fastest']
            self.assertEqual(index[a], [r for r in routes if a in (r['from'], r['to']) and r['id'] not in denied])
            self.assertEqual(read(), reference)
            self.assertIs(game._python_route_graph(state, denied=denied)[1]['fastest'], index)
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
            single = game._python_supply_paths(state, OWNER, [(SOURCE, TARGET)])
            self.assertEqual(single, {k:v for k,v in expected.items() if k.startswith(SOURCE+':')})
            batch.assert_called_once()
            self.assertEqual(batch.call_args.args[0], 'restore_route_legs')
            self.assertEqual(len(batch.call_args.kwargs['checks']), 1)
            self.assertEqual(len(batch.call_args.kwargs['routes']), 1)
            batch.reset_mock()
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


@skipUnless(march_core.enabled(), 'requires the compiled core')
class PlanningBatchTests(TestCase):
    def setUp(self):
        from remake.campaign import Catalog
        from test_remake_winter_weather import Headless, ROOT
        self.game = Headless(Catalog(ROOT/'game/data/campaigns/184-02.json'), record_journal=False)
        with winter_weather.experiment(5):
            self.game.command('new', dict(faction='observer', seed=2026), 0)
        self.state = self.game.state
        self.state.phase = 'ai'

    def test_one_front_read_per_policy_pass(self):
        game, state = self.game, self.state
        with game._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as calls:
            def read():
                data = logistics.opening_fronts(game, state)
                for owner, (cities, front) in data.items():
                    self.assertEqual(cities, [key for key, c in state.cities.items() if c.owner == owner])
                    self.assertEqual(front, {c.id for c in logistics._fronts(game, state, owner)})
                return data
            first = read()
            key = next(iter(next(front for _, front in first.values() if front)))
            state.cities[key].owner = 'neutral'
            self.assertNotEqual(read(), first)
            self.assertEqual(sum(c.args[0]=='supply_fronts' for c in calls.call_args_list), 2)

    def test_weather_projection_owns_only_one_read_window(self):
        game, state = self.game, self.state
        pool = state.extension[winter_weather.POOL]
        roads = [r for r in game._known_routes(state) if r['mode']=='land'][:6]
        quotes = [game._python_travel_path(state, r['from'], r['to'],
                  state.cities[r['to']].owner, 'land') for r in roads]
        quotes = list({tuple(q['path']):q for q in quotes if q}.values())
        self.assertGreaterEqual(len(quotes), 4)
        def costs():
            return [(travel.forecast(game,state,q),travel.cargo_weights(game,state,q,0)) for q in quotes]
        with game._strategy_routes(), patch.object(ai_core, 'invoke', wraps=ai_core.invoke) as calls:
            for severity in (2,3):
                for row in pool['regions'].values():
                    row['severity'] = severity
                reference = costs()
                with travel.candidate_quotes(game,state):
                    for _ in range(2):
                        travel.price_supply_routes(game,state,quotes+quotes)
                        self.assertEqual(costs(),reference)
            batches=[c.kwargs['routes'] for c in calls.call_args_list if c.args[0]=='supply_weather']
            self.assertEqual([len(b) for b in batches], [len(quotes)]*2)

    def test_fractional_days(self):
        rng = Random(62)
        routes, expected = [], []
        for _ in range(80):
            parts = [(rng.randrange(1,5*travel.QUANTA),rng.choice((644,560,460,322,483)),
                      rng.randrange(260000),rng.randrange(300000)) for _ in range(1+rng.randrange(12))]
            wait = rng.randrange(200000)
            work = tuple(p[0] for p in parts)
            rates = tuple((*p[1:],None) for p in parts)
            routes.append((wait,parts))
            days, food, loss, _ = travel._forecast(work,rates,wait)
            weights = travel._cargo_rates(work,rates)
            self.assertEqual(days,len(weights))
            expected.append([food,loss,list(weights)])
        self.assertEqual(ai_core.invoke('supply_weather',routes=routes),expected)
