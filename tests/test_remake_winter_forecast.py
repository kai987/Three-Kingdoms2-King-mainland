"""Seasonal estimates are versioned, bounded and independent of actual weather."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from test_remake_winter_weather import Headless, ROOT
from remake import granary_planning, logistics_rules, route_hazards
from remake import winter_climate, winter_forecast as forecast, winter_travel as travel, winter_weather as weather
from remake.campaign import Catalog
from remake.errors import GameError


class WinterForecastTests(TestCase):
    def test_feasibility_unfrozen_arrival_bounds_against_seasonal_quotes(self):
        # If the speed table changes, recheck the bounds before using the shortcut.
        self.assertEqual(travel.QUANTA % (2 * forecast.DAY), 0)
        for mode in logistics_rules.MARCH_SUPPLY_PERCENT:
            for snow in range(4):
                for road in range(4):
                    speed, food, _ = travel._medium(mode, snow, road, 0, True)
                    self.assertGreater(food, 0)
                    self.assertLessEqual(speed, travel.SPEED_UNIT)
                    self.assertGreaterEqual(speed * 2, travel.SPEED_UNIT)
        game = self.campaign()
        state = game.state
        out, back = self.route(game)
        pair = game._quote(out['path'] + back['path'][1:], out['routes'] + back['routes'])
        for month, snow in ((1, 3), (3, 1), (7, 0), (12, 2)):
            state.month = month
            for cell in state.extension[weather.POOL]['regions'].values():
                cell.update(severity=snow, depth=snow * 3)
            legs = {}
            for route in (out, back, pair):
                low, high = forecast.unfrozen_window(game, state, route, legs)
                for start in (0, 17, 89):
                    for strict in (False, True):
                        q = forecast.estimate(game, state, route, start_in=start, conservative=strict)
                        self.assertFalse(q['bounded'] or q['currently_blocked'])
                        self.assertLessEqual(low, q['expected_arrival_days'])
                        self.assertLessEqual(q['expected_arrival_days'], high)
                        self.assertGreater(q['total_ration_weight'], 0)
            self.assertEqual(len(legs), 2)

    def test_feasibility_keeps_strict_installment_and_inclusive_deadlines(self):
        from remake import supply_batch, transport_candidates
        from remake.transport_demands import Demand
        game = self.campaign()
        state = game.state
        route, back = self.route(game)
        actor = next(i for i,o in state.officers.items() if o.troops)
        owner = state.officers[actor].faction_id
        op = transport_candidates.Pass(game, state, owner, efficient=True, features={'route_reuse': True})
        batch = supply_batch.RouteBatch(op)
        for priority in (1, 4):
            full = op.trip(route, back, [actor], strict=priority <= 2)
            self.assertGreater(full[3], 0)
            due = op._arrival(full[2] if priority <= 2 else full[0])
            for delta in (-10, 0, 10):
                for options in ({}, {'plan_id': 'p'}, {'installments': ((due-10, 1), (due+delta, 3))}):
                    demand = Demand(owner, 'city', 'target', priority, due+delta, 4, 4, **options)
                    expected = 'source_rations' if demand.after(due) else 'too_late_or_already_covered'
                    self.assertEqual(batch.unfunded_reason(demand, route, back), expected)
        with patch.object(batch, 'outlook', side_effect=AssertionError('unnecessary forecast')):
            for offset, expected in ((0, 'too_late_or_already_covered'), (8000, 'source_rations')):
                demand = Demand(owner, 'city', 'target', 1, op.now + offset, 10, 10)
                self.assertEqual(batch.unfunded_reason(demand, route, back), expected)

    def test_feasibility_defers_if_either_direction_can_freeze_or_exceed_the_horizon(self):
        from remake import supply_batch, transport_candidates
        from remake.transport_demands import Demand
        game = self.campaign()
        state = game.state
        safe, back = self.route(game)
        water, _ = self.route(game, river=True)
        demand = Demand('wei', 'city', 'target', 1, 0, 10, 10)
        op = transport_candidates.Pass(game, state, 'wei', efficient=True)
        batch = supply_batch.RouteBatch(op)
        for unknown in (water, dict(safe, days=forecast.MAX_DAYS), dict(safe, days=0)):
            self.assertIsNone(batch.unfunded_reason(demand, safe, unknown))
            self.assertIsNone(batch.unfunded_reason(demand, unknown, back))

    def test_fresh_capacity_proof_ends_at_same_tick_weather_change(self):
        from remake import logistics, transport_capacity
        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        state.extension.setdefault(transport_capacity.POOL, {})
        pool = state.extension[weather.POOL]
        for row in pool['ice'].values():
            row.update(index=0, state=0)
        reach = next(iter(pool['ice']))
        quote = dict(routes=[dict(river_segments=[dict(reach_id=reach)])])
        with game._strategy_routes():
            with travel.candidate_quotes(game, state):
                self.assertTrue(travel.ice_free_window(game, state))
                self.assertTrue(logistics.safe_capacity_route(game, state, quote))
            self.assertFalse(travel.ice_free_window(game, state))
            pool['ice'][reach].update(index=10000, state=3)
            with travel.candidate_quotes(game, state):
                self.assertFalse(travel.ice_free_window(game, state))
                self.assertFalse(logistics.safe_capacity_route(game, state, quote))

    def test_fresh_market_terms_share_geometry_but_reprice_troops_and_wait(self):
        from remake import regional_procurement, supply_batch, transport_candidates, transport_capacity
        game = self.campaign()
        state = game.state
        state.phase, state.month = 'ai', 7
        pool = state.extension[weather.POOL]
        for row in pool['regions'].values():
            row.update(depth=0, severity=0, cold=0)
        for row in pool['ice'].values():
            row.update(index=0, state=0)
        ident = next(i for i,o in state.officers.items() if o.troops)
        officer = state.officers[ident]
        out, back = self.route(game, river=True)
        op = transport_candidates.Pass(game, state, officer.faction_id, efficient=True)
        op.route_facts = supply_batch.RouteFacts()
        with patch.object(transport_capacity,'physical',wraps=transport_capacity.physical) as profile:
            amounts = []
            for strength in (0, 1, 99, 100, 3000, 9999):
                officer.troops = strength
                batch = supply_batch.RouteBatch(op)
                for route, offset in ((out, 0), (back, out['days'])):
                    paid = regional_procurement._meal(game,state,route,ident,offset=offset,batch=batch)
                    self.assertEqual(paid,regional_procurement._meal(game,state,route,ident,offset=offset))
                    batch.profile(route)
                    amounts.append(paid[1])
            self.assertEqual(profile.call_count, 2)
            self.assertEqual(len(op.route_facts.meals), 2)
            self.assertGreater(amounts[-1],amounts[1])
            op.next_plan()
            supply_batch.RouteBatch(op).profile(out)
            self.assertEqual(profile.call_count,3)

    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog(ROOT/'game/data/campaigns/200-01.json')

    def campaign(self,forecast_version=231,weather_version=23):
        game=Headless(self.catalog,record_journal=False)
        settings=dict(faction='observer',seed=2026,weather_rules_version=weather_version)
        if forecast_version is not None:
            settings[forecast.FIELD]=forecast_version
        game.command('new',settings,0)
        return game

    def route(self,game,*,river=False):
        for row in sorted(game._known_routes(None),key=lambda route:route['id']):
            a,b=row['from'],row['to']
            if not all(route_hazards.route_allowed(self.catalog.data,row,x,y) for x,y in ((a,b),(b,a))):
                continue
            outward=route_hazards.evaluate_leg(self.catalog.data,row,a,b,3)
            parts=travel._parts_for_leg(game,outward)
            if river:
                match=any(part.reach in self.catalog.climate.frozen_reaches for part in parts)
            else:
                match=all(part.region=='liaodong' and part.mode in forecast.LAND for part in parts)
            if match:
                returning=route_hazards.evaluate_leg(self.catalog.data,row,b,a,3)
                return game._quote([a,b],[outward]),game._quote([b,a],[returning])
        self.fail('Actual catalog route required')

    def test_calm_whole_prices_cover_both_directions_offsets_and_overnight_rounding(self):
        game = self.campaign()
        state = game.state
        state.phase, state.month, state.day = 'ai', 7, 11
        pool = state.extension[weather.POOL]
        for row in pool['regions'].values():
            row.update(depth=0, severity=0, cold=0)
        for cell in pool['ice'].values():
            cell.update(index=0,state=0)
        prices = forecast.ClearPrices(game,state)
        covered = set()
        overnight = 0
        for row in game._known_routes(None):
            for a,b in ((row['from'],row['to']),(row['to'],row['from'])):
                if not route_hazards.route_allowed(self.catalog.data,row,a,b):
                    continue
                leg = route_hazards.evaluate_leg(self.catalog.data,row,a,b,3)
                quote = game._quote([a,b],[leg])
                facts = prices.get(quote,0)
                if facts is None:
                    continue
                covered.add(leg['mode'])
                overnight += facts['extra_days']>0
                last = prices.prices[id(quote)][1][0]
                for offset in (0,last):
                    expected = prices.get(quote,offset)
                    for strict in (False,True):
                        scalar = forecast.estimate(game,state,quote,start_in=offset,conservative=strict)
                        self.assertEqual(expected,scalar,(a,b,offset,strict))
                self.assertIsNone(prices.get(quote,last+1))
                facts.clear()
                self.assertTrue(prices.get(quote,0))
        self.assertTrue({'land','sea','river'} <= covered)
        self.assertGreater(overnight,0)

    def test_dated_return_falls_back_beyond_clear_window_and_on_same_tick_weather_change(self):
        from remake import supply_batch, transport_candidates
        game = self.campaign()
        state = game.state
        state.phase, state.month, state.day = 'ai', 7, 1
        pool = state.extension[weather.POOL]
        for row in pool['regions'].values():
            row.update(depth=0, severity=0, cold=0)
        for cell in pool['ice'].values():
            cell.update(index=0,state=0)
        out,back = self.route(game)
        ident = next(i for i,o in state.officers.items() if o.troops)
        owner = state.officers[ident].faction_id
        def operation():
            return transport_candidates.Pass(game,state,owner,efficient=True,features={'route_reuse':True})
        op = operation()
        batch = supply_batch.RouteBatch(op)
        prices = batch.clear_prices = forecast.ClearPrices(game,state)
        route = game._quote(out['path']+back['path'][1:],out['routes']+back['routes'])
        with patch.object(forecast,'_clear_leg',wraps=forecast._clear_leg) as leg:
            initial = batch.outlook(route)
            self.assertEqual(leg.call_count,2)
            self.assertEqual(initial,forecast.estimate(game,state,route))
            with patch.object(forecast,'estimate',wraps=forecast.estimate) as full:
                both = batch.trip(out,back,[ident],strict=True)
                self.assertEqual(full.call_count,0)
            self.assertEqual(leg.call_count,2)
            self.assertEqual(both,operation().trip(out,back,[ident],strict=True))
        first_ineligible = prices.prices[id(back)][1][0]+1
        with patch.object(forecast,'estimate',wraps=forecast.estimate) as full:
            late = batch.outlook(back,first_ineligible)
            self.assertEqual(full.call_count,1)
        self.assertEqual(late,forecast.estimate(game,state,back,start_in=first_ineligible))
        pool['regions']['liaodong'].update(severity=1,depth=3)
        with self.assertRaises(ValueError):
            forecast.ClearPrices(game,state)
        refreshed = supply_batch.RouteBatch(operation())
        self.assertFalse(refreshed.calm)
        self.assertEqual(refreshed.outlook(out),forecast.estimate(game,state,out))

    def test_batch_shipment_keeps_exact_daily_losses_and_published_escort_meals(self):
        from remake import logistics, regional_procurement, supply_batch, transport_candidates, transport_capacity
        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        pool = state.extension[weather.POOL]
        officer = next(i for i,o in state.officers.items() if o.troops > 0)
        owner = state.officers[officer].faction_id
        operation = transport_candidates.Pass(game, state, owner, efficient=True,
                                               features={'route_reuse':True})
        leg, back = self.route(game, river=True)
        for grade in (0, 1, 3):
            for region in pool['regions'].values():
                region.update(depth=0, severity=0)
            for cell in pool['ice'].values():
                cell.update(index=(0,3000,6500,10000)[grade],state=grade)
            prices = supply_batch.RouteBatch(operation)
            self.assertEqual(prices.calm, grade == 0)
            for q in (leg, back):
                self.assertEqual(prices.profile(q),transport_capacity.physical(game,state,q))
                for offset in (0,1,23):
                    self.assertEqual(regional_procurement._meal(game,state,q,officer,offset=offset,batch=prices),
                                     regional_procurement._meal(game,state,q,officer,offset=offset))
                for offset in (0, 4, 28):
                    with patch.object(forecast,'estimate',wraps=forecast.estimate) as calls:
                        first = prices.outlook(q,offset)
                        self.assertIs(prices.outlook(q,offset),first)
                        self.assertEqual(calls.call_count,1)
                    self.assertEqual(first,forecast.estimate(game,state,q,start_in=offset))
                for stock,room,rations in ((100,80,25),(9,100,15),(1000,0,20),(100000,60000,1)):
                    policy = dict(max_grain=50)
                    capacity = transport_capacity.loading(game,state,owner,policy,q,rations,stock,room,
                                                          automatic=True,profile=prices.profile(q))
                    self.assertEqual(prices.cargo_limit(policy,q,rations,stock,room,automatic=True),
                                     capacity['max_cargo'])
                    self.assertEqual(prices.nominal(q,stock),logistics.projected_grain(game,q,stock))
                for need,limit in ((0,100),(1,1),(1,750),(1234,4000),(9999,5000),(101,0)):
                    gross = logistics.gross_shipment(game,q,need,limit,state=state)
                    net = logistics.projected_grain(game,q,gross,state=state)
                    self.assertEqual(prices.shipment(q,need,limit),(gross,net))

    def test_repeated_step_prices_keep_partial_days_and_all_rate_dimensions(self):
        step = forecast._normal_step
        step.cache_clear()
        self.addCleanup(step.cache_clear)
        rates = forecast.Rates(travel.QUANTA - 17, 1099, 201, 0)
        for rate in (rates, rates._replace(food=1100), rates._replace(work=12345), rates._replace(cargo=0)):
            for work in (1, rate.work, 7 * rate.work + 117):
                for block in (1, 999, 1000, 10000):
                    time = min(block, (work * forecast.DAY + rate.work - 1) // rate.work)
                    expected = (time, max(0, work - time * rate.work // forecast.DAY),
                                time * rate.food, time * rate.cargo)
                    for _ in range(3):
                        self.assertEqual(step(work, block, rate), expected)
        self.assertEqual(step.cache_info().misses, 48)
        self.assertEqual(step.cache_info().hits, 96)

    def test_clipped_segments_share_only_exact_bounds_and_directed_parts(self):
        part = travel.Part('plain', 800, 'liaodong', None)
        parts = (part, part._replace(work=500))
        with patch.object(travel, '_segments', wraps=travel._segments) as scan:
            travel._clipped_parts.cache_clear()
            self.addCleanup(travel._clipped_parts.cache_clear)
            for _ in range(3):
                self.assertEqual(travel._clipped_parts(parts, 1, 800), ((part, 799),))
            self.assertEqual(scan.call_count, 1)
            self.assertEqual(travel._clipped_parts(parts, 0, 800), ((part, 800),))
            self.assertEqual(travel._clipped_parts(parts, 1, 801)[-1][1], 1)
            self.assertEqual(travel._clipped_parts(parts[::-1], 1, None)[0][1], 499)
            self.assertEqual(scan.call_count, 4)

    def test_calm_days_cross_slots_with_identical_daily_food_and_work_rounding(self):
        # The independent daily path has an explicit open-ice observation
        # each day. Mock its conditional rate to the same normal value.
        mode, region, reach = 'plain', next(iter(winter_climate.REGIONS)), 'sample'
        part = travel.Part(mode, 1, region, reach)
        visible = {region: ((0,)*20, 0)}
        rates = forecast.Rates(travel.QUANTA-17, 1099, 201, 0)
        with patch.object(forecast, '_normal_rates', return_value=rates) as lookups, patch.object(
                forecast, '_conditional_rates', return_value=rates):
            for ordinal, start in [(5, 0), (9, 1), (357, 2), (60, 17)]:
                work = 17*rates.work+117
                legs = ((((part, work),), region),)
                daily, combined = [], []
                traced = forecast._project(legs, ordinal, start, (), visible, {reach: (0,)*20}, False, meals=daily)
                individual = lookups.call_count
                lookups.reset_mock()
                actual = forecast._project(legs, ordinal, start, (), visible, {}, False, meals=combined)
                self.assertEqual((actual, combined), (traced, daily))
                self.assertLess(lookups.call_count, individual)
                lookups.reset_mock()

    def test_opt_in_and_both_save_formats(self):
        for version in (0,22,221,23):
            game=self.campaign(None,version)
            self.assertNotIn(forecast.FIELD,game.state.extension)
            checkpoint=game.export_save(compact=True)
            loader=Headless(self.catalog,record_journal=False)
            loader.load_save(checkpoint,0)
            self.assertEqual(loader.export_save(compact=True),checkpoint)
        game=self.campaign()
        for compact in (False,True):
            loader=Headless(self.catalog,record_journal=False)
            checkpoint=game.export_save(compact=compact)
            loader.load_save(checkpoint,0)
            self.assertEqual(loader.to_dict(),game.to_dict())
            self.assertEqual(loader.export_save(compact=compact),checkpoint)
        with self.assertRaises(GameError):
            self.campaign(231,221)
        with self.assertRaises(GameError):
            self.campaign(True)

    def test_same_weather_and_agriculture_over_full_season(self):
        old,new=self.campaign(None),self.campaign()
        for tick in range(1,520):
            for game in (old,new):
                weather.advance(game,game.state,tick)
            self.assertEqual(old.state.extension[weather.POOL],new.state.extension[weather.POOL])
        self.assertEqual(old.state.rng,new.state.rng)

    def test_april_snowpack_even_when_ordinary_event_probability_is_zero(self):
        game=self.campaign()
        state=game.state
        state.month,state.day=4,1
        route,_=self.route(game)
        region=state.extension[weather.POOL]['regions']['liaodong']
        region.update(depth=30,severity=0,cold=3)
        self.assertEqual(winter_climate.snow_probability(state,'liaodong',4),0)
        outlook=forecast.estimate(game,state,route)
        self.assertGreater(outlook['expected_arrival_days'],outlook['base_days'])
        self.assertGreater(forecast.snowpack_risk(state,'liaodong'),0)
        self.assertGreater(outlook['base_ration_weight'],0)
        self.assertEqual(
            travel._medium('plain',0,2,0,True)[1],
            travel._medium('plain',2,2,0,True)[1]*100//weather.WARMTH[2])

    def test_cache_keys_include_the_published_snow_and_current_date(self):
        game=self.campaign()
        state=game.state
        state.month,state.day=3,21
        route,_=self.route(game)
        region=state.extension[weather.POOL]['regions']['liaodong']
        region.update(depth=50,severity=0,cold=2)
        before=forecast.cache_stats()['route']['hits']
        old=forecast.estimate(game,state,route)
        self.assertEqual(old,forecast.estimate(game,state,route))
        self.assertGreater(forecast.cache_stats()['route']['hits'],before)
        region.update(depth=0,cold=0)
        state.month,state.day=6,21
        new=forecast.estimate(game,state,route)
        self.assertGreater(old['expected_arrival_days'],new['expected_arrival_days'])

    def test_departure_delay_dates_return_and_cost_without_future_draws(self):
        game=self.campaign()
        state=game.state
        state.month,state.day=12,20
        route,back=self.route(game)
        before=deepcopy(game.to_dict())
        with patch.object(weather,'draw',side_effect=AssertionError), patch.object(weather,'advance',side_effect=AssertionError):
            result=forecast.trip(game,state,route,back)
            returning=forecast.estimate(game,state,back,start_in=result['expected_arrival_days'])
        self.assertEqual(game.to_dict(),before)
        self.assertEqual(result['return_departure_days'],result['expected_arrival_days'])
        self.assertEqual(result['return_ration_weight'],returning['total_ration_weight'])
        self.assertGreaterEqual(result['conservative_arrival_days'],result['expected_arrival_days'])
        self.assertEqual(result['expected_arrival_days'],sum(result[key] for key in (
            'base_days','visible_weather_extra_days','seasonal_extra_days','predicted_ice_wait_days')))
        self.assertEqual(result['total_ration_weight'],sum(result[key] for key in (
            'base_ration_weight','visible_weather_extra_weight','seasonal_extra_weight','waiting_ration_weight')))
        self.assertLess(forecast.net_cargo(10_000,result),10_000)

    def test_forecast_thaw_is_not_present_legal_navigation(self):
        game=self.campaign()
        state=game.state
        state.month,state.day=3,21
        route,_=self.route(game,river=True)
        reach=next(part.reach for part in travel.plan(game,route)
                   if part.reach in self.catalog.climate.frozen_reaches)
        state.extension[weather.POOL]['ice'][reach].update(state=3,index=6_000)
        self.assertEqual(travel.closed_at_node(state,route,0),reach)
        self.assertIsNone(granary_planning._risk(game,state,route,seasonal=True))
        expected=forecast.estimate(game,state,route)
        self.assertFalse(expected['bounded'])
        self.assertEqual(expected['currently_blocked'],reach)
        self.assertGreaterEqual(expected['expected_arrival_days'],route['days'])
        self.assertIsNotNone(granary_planning._risk(game,state,route,offset=25,seasonal=True))
        self.assertEqual(travel.closed_at_node(state,route,0),reach)

    def test_departure_offsets_and_army_meals_share_only_identical_observations(self):
        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        route, back = self.route(game, river=True)
        reach = next(p.reach for p in travel.plan(game, route)
                     if p.reach in self.catalog.climate.frozen_reaches)
        pool = state.extension[weather.POOL]
        days = route['days'] * travel.QUANTA
        def meals():
            return forecast.ration_profile(game, state, deepcopy(route), position=0, stop=None,
                                           ordinal=270, start_in=13)
        original = meals()
        delayed = forecast.estimate(game, state, route, start_in=13, conservative=True)
        with game._strategy_routes(), patch.object(forecast, '_legs', wraps=forecast._legs) as sections:
            with travel.candidate_quotes(game, state):
                forecast.estimate(game, state, route)
                self.assertEqual(meals(), original)
                self.assertEqual(forecast.estimate(game, state, deepcopy(route), start_in=13,
                                                   conservative=True), delayed)
                self.assertEqual(sections.call_count, 1)
                forecast.estimate(game, state, back)
                forecast.estimate(game, state, route, position=1)
                forecast.estimate(game, state, route, stop=days-1)
                self.assertEqual(sections.call_count, 4)
            pool['ice'][reach].update(state=3, index=6000)
            with travel.candidate_quotes(game, state):
                frozen = forecast.estimate(game, state, route)
                self.assertEqual(frozen['currently_blocked'], reach)
                self.assertEqual(sections.call_count, 5)
        self.assertEqual(frozen, forecast.estimate(game, state, route))

    def test_planning_duplicates_and_live_weather_on_equal_tick(self):
        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        route, back = self.route(game, river=True)
        reach = next(part.reach for part in travel.plan(game, route)
                     if part.reach in self.catalog.climate.frozen_reaches)
        pool = state.extension[weather.POOL]
        state.month, state.day = 3, 21
        seasonal_reference = forecast._estimate_uncached
        today_reference = travel._forecast_uncached
        with game._strategy_routes(), patch.object(forecast, '_estimate_uncached',
                wraps=seasonal_reference) as calls, patch.object(travel, '_forecast_uncached',
                wraps=today_reference) as today:
            def seasonal(route, **args):
                with travel.candidate_quotes(game, state):
                    return forecast.estimate(game, state, route, **args)

            def current(route):
                with travel.candidate_quotes(game, state):
                    return travel.forecast(game, state, route)

            first = seasonal(route)
            first['bounded'] = 'changed by caller'
            self.assertIs(seasonal(deepcopy(route))['bounded'], False)
            self.assertEqual(calls.call_count, 1)
            for other, args in ((back, {}), (back, {'start_in': 1}), (back, {'conservative': True}),
                                (back, {'position': 1}), (back, {'stop': travel.QUANTA})):
                self.assertEqual(seasonal(other, **args), seasonal_reference(game, state, other, **args))
            self.assertEqual(calls.call_count, 6)
            self.assertEqual(current(route), current(deepcopy(route)))
            self.assertEqual(today.call_count, 1)
            pool['ice'][reach].update(state=3, index=6000)
            self.assertEqual(seasonal(route)['currently_blocked'], reach)
            self.assertEqual(current(route), today_reference(game, state, route))
            self.assertEqual((calls.call_count, today.call_count), (7, 2))
            region = next(iter(travel.plan(game, route))).region
            pool['regions'][region]['depth'] += 1
            seasonal(route)
            pool['options']['exceptional_cold_wave'] = not pool['options']['exceptional_cold_wave']
            seasonal(route)
            state.day += 1
            seasonal(route)
            self.assertEqual(calls.call_count, 10)

    def test_market_escort_cost_reuses_lane_but_reads_current_troops(self):
        from remake import regional_procurement
        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        route, _ = self.route(game)
        ident = next(ident for ident, officer in state.officers.items() if officer.alive)
        officer = state.officers[ident]
        with game._strategy_routes(), patch.object(regional_procurement, '_meal_terms',
                wraps=regional_procurement._meal_terms) as terms:
            with travel.candidate_quotes(game, state):
                initial = regional_procurement._meal(game, state, route, ident)
            officer.troops += 1000
            with travel.candidate_quotes(game, state):
                revised = regional_procurement._meal(game, state, route, ident)
            self.assertEqual(terms.call_count, 1)
        self.assertGreater(revised[1], initial[1])
        self.assertEqual(revised, regional_procurement._meal(game, state, route, ident))

    def test_completed_route_pairs_share_rank_but_not_partial_results_or_policy(self):
        from types import SimpleNamespace
        from remake import logistics, supply_batch, transport_candidates

        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        out, back = self.route(game)
        a, b = [SimpleNamespace(id=k) for k in out['path']]
        op = transport_candidates.Pass(game, state, 'wei', efficient=True)
        op.route_facts = supply_batch.RouteFacts()
        policy = dict(allow_sea=False, allow_special=False)
        quotes, ready = {}, set()
        op.routes[False, False] = quotes, ready
        def read(start=a, end=b, rules=policy):
            return supply_batch.RouteBatch(op).choices(start, end, rules, quotes)
        with patch.object(logistics, '_safe_options', wraps=logistics._safe_options) as ranks:
            self.assertEqual(read(), [])
            quotes[f'{a.id}:{b.id}:land'] = out
            quotes[f'{b.id}:{a.id}:land'] = back
            ready.update([(a.id,b.id), (b.id,a.id)])
            first = read()
            self.assertEqual(first, [('land',out)])
            first.clear()
            self.assertEqual(read(), [('land',out)])
            self.assertEqual(ranks.call_count, 2)
            self.assertEqual(read(b,a), [('land',back)])
            self.assertEqual(read(rules=dict(policy,allow_sea=True)), [('land',out)])
            self.assertEqual(ranks.call_count, 4)
            op.route_facts = supply_batch.RouteFacts()
            self.assertEqual(read(), [('land',out)])
            self.assertEqual(ranks.call_count, 5)

    def test_shared_trip_uses_live_strength_dated_weights_and_outbound_reserves(self):
        from remake import supply_batch, transport_candidates, winter_transport

        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        out, back = self.route(game)
        person = next(i for i, officer in state.officers.items() if officer.alive)
        actor = state.officers[person]
        actor.troops = 100
        op = transport_candidates.Pass(game, state, actor.faction_id, efficient=True, features={'route_reuse':True})
        facts = supply_batch.RouteFacts()
        def read():
            op.next_plan()
            op.route_facts = facts
            return supply_batch.RouteBatch(op)
        with game._strategy_routes(), travel.candidate_quotes(game, state), \
             patch.object(op, 'trip', wraps=op.trip) as quotes:
            first = read().trip(out, back, [person], strict=True)
            self.assertEqual(read().trip(out, back, [person], strict=True), first)
            self.assertEqual(quotes.call_count, 1)
            read().trip(out, back, [person], strict=False)
            read().trip(back, out, [person], strict=True)
            self.assertEqual(quotes.call_count, 3)
            actor.troops = 9100
            changed = read().trip(out, back, [person], strict=True)
            self.assertGreater(changed[3], first[3])
            self.assertEqual(quotes.call_count, 4)
            meal = winter_transport.seasonal_meals
            forward = {'total_ration_weight': 400000}
            returning = {'total_ration_weight': 200000}
            with patch.object(winter_transport, 'seasonal_meals', wraps=meal) as bills:
                for x, y, reserves in [(forward,returning,9), (forward,returning,9),
                                       (returning,forward,9), (forward,returning,5000)]:
                    self.assertEqual(read().provisions([person], x, y, reserves=reserves),
                                     meal(state, [person], x, y, reserves=reserves))
                self.assertEqual(bills.call_count, 3)

    def test_new_order_reprices_escort_strength_while_reusing_physical_route(self):
        from remake import transport_candidates
        game = self.campaign()
        state = game.state
        state.phase = 'ai'
        out, back = self.route(game)
        ident = next(ident for ident, officer in state.officers.items() if officer.alive)
        officer = state.officers[ident]
        operation = transport_candidates.Pass(game, state, officer.faction_id, efficient=True)
        with game._strategy_routes(), patch.object(forecast, '_estimate_uncached',
                wraps=forecast._estimate_uncached) as kernel:
            officer.troops = 100
            with travel.candidate_quotes(game, state):
                before = operation.trip(out, back, [ident], strict=True)
            count = kernel.call_count
            operation.next_plan()
            officer.troops = 9500
            with travel.candidate_quotes(game, state):
                after = operation.trip(out, back, [ident], strict=True)
            self.assertGreater(count, 0)
            self.assertEqual(kernel.call_count, count)
            self.assertEqual(before[:3], after[:3])
            self.assertGreater(after[3], before[3])

    def test_public_probabilities_are_normalized(self):
        for table in (forecast.ROAD_NORMALS,forecast.RIVER_NORMALS):
            for profile in table.values():
                for slots in profile.values():
                    self.assertEqual(len(slots),36)
                    for slot in slots:
                        joint=slot[0] if table is forecast.ROAD_NORMALS else slot
                        self.assertEqual(sum(row[-1] for row in joint),forecast.SHARES)
