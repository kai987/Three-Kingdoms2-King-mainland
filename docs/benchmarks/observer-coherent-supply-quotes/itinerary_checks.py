"""Focused tests for the optional coherent quote patch. PYTHONPATH=source:tests."""
from contextlib import nullcontext
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch

from remake import command_books, faction_economy, grain_units, supply_itinerary
from remake import transport_candidates, winter_forecast as forecast, winter_travel as travel, winter_weather
from remake.transport_demands import Demand
import test_remake_winter_forecast as seasonal
from test_remake_transshipment import FEEDERS, HUBS, Headless, world


class SupplyItineraryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        seasonal.WinterForecastTests.setUpClass()

    def test_clear_dates_direction_rounding_and_scalar_fallbacks(self):
        fixture = seasonal.WinterForecastTests()
        game = fixture.campaign()
        state = game.state
        state.phase = 'ai'
        state.month, state.day = 7, 1
        route, back = fixture.route(game, river=True)
        pool = state.extension[winter_weather.POOL]
        for cell in pool['regions'].values():
            cell.update(depth=0,severity=0,cold=0)
        for cell in pool['ice'].values():
            cell.update(index=0,state=0)
        before = (state.rng.state,state.rng.draws)
        with game._strategy_routes():
            with travel.candidate_quotes(game,state), supply_itinerary.evaluating(supply_itinerary.Window(game,state)):
                for leg in (route,back):
                    values=travel._planning_forecasts(game,state,leg)
                    certificate=supply_itinerary.facts(game,state,leg,values)
                    self.assertIsNotNone(certificate)
                    for start in (0,1,11,certificate[0]-1,certificate[0],91):
                        for pressure in (False, True):
                            params = dict(start_in=start,conservative=pressure)
                            actual = forecast.estimate(game,state,leg,**params)
                            self.assertEqual(actual, forecast._estimate_uncached(game,state,leg,**params))
                            actual['bounded'] = 'private'
                    for position,stop in ((0,None),(1,None),(0,travel.QUANTA),(travel.QUANTA,2*travel.QUANTA)):
                        self.assertEqual(travel.checkpoint_forecast(game,state,leg,position=position,stop=stop),
                                         travel._checkpoint_cost(game,state,leg,position,stop))
                        params = dict(position=position,stop=stop)
                        self.assertEqual(forecast.estimate(game,state,leg,**params),
                                         forecast._estimate_uncached(game,state,leg,**params))
            reach=next(p.reach for p in travel.plan(game,route) if p.reach in pool['ice'])
            pool['ice'][reach].update(index=9000,state=3)
            with travel.candidate_quotes(game,state), supply_itinerary.evaluating(supply_itinerary.Window(game,state)):
                self.assertIsNone(supply_itinerary.facts(game,state,route,travel._planning_forecasts(game,state,route)))
                self.assertEqual(forecast.estimate(game,state,route),forecast._estimate_uncached(game,state,route))
        self.assertEqual(before,(state.rng.state,state.rng.draws))

    def test_real_ordinary_dispatch_from_both_evaluators(self):
        def dispatch(optimized):
            command = Headless.command
            def configured(engine,kind,payload,revision):
                if kind == 'new':
                    payload = payload | {winter_weather.FIELD:23,forecast.FIELD:forecast.VERSION}
                return command(engine,kind,payload,revision)
            with patch.object(Headless,'command',configured):
                game = world(granary=3021, weather=True)
            game.command('set_logistics',dict(city=FEEDERS[0],policy={'enabled':True}),game.revision)
            state = game.state
            state.phase, state.month, state.day = 'ai', 7, 1
            source, target = FEEDERS[0], HUBS[0]
            with game._strategy_routes(), grain_units.using(state):
                plan = faction_economy.plan(game,state,'wu',coordinated=True,granary=True)
                operation = transport_candidates.Pass(game,state,'wu',efficient=True,
                                features={'route_reuse':True,'incremental':True,'requote':True})
                demand = Demand('wu','city',target,1,operation.now+150,1200,1200,channels=('ordinary',))
                with travel.candidate_quotes(game,state) as snapshot:
                    operation.trip_weather = snapshot
                    scope = supply_itinerary.evaluating(supply_itinerary.Window(game,state)) if optimized else nullcontext()
                    with scope:
                        rows = list(operation._city_routes([demand],plan,sources=frozenset([source])))
                self.assertTrue(any(row.channel=='ordinary' for row in rows), (operation.failures,[r.channel for r in rows]))
                offer = next(row for row in rows if row.channel=='ordinary')
                terms = deepcopy(offer)
                books = command_books.remaining(state,'wu')
                ident,_,_ = transport_candidates.commit(game,state,offer)
                convoy = next(c for c in state.extension['logistics']['convoys'] if c['id']==ident)
                self.assertEqual(convoy['cargo']['grain'],offer.load)
                self.assertEqual(tuple(convoy['officers']),offer.escorts)
                self.assertEqual(command_books.remaining(state,'wu'),books-offer.command_books)
                return terms,convoy,game.export_save()['checksum']
        self.assertEqual(dispatch(False),dispatch(True))


if __name__ == '__main__':
    main()
