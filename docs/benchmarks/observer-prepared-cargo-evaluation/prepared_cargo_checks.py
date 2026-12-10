"""Prepared cargo trials are independent evaluations of the published route."""
from contextlib import nullcontext
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_remake_winter_forecast as seasonal
from test_remake_transshipment import FEEDERS, HUBS, Headless, world
from remake import army_relief, command_books, faction_economy, grain_units, logistics
from remake import logistics_rules as rules, transport_candidates, winter_forecast as forecast
from remake import winter_travel as travel, winter_weather as weather
from remake.transport_demands import Demand


class PreparedCargoTests(TestCase):
    @classmethod
    def setUpClass(cls):
        seasonal.WinterForecastTests.setUpClass()

    def test_first_deliverable_load_and_ordered_hazards(self):
        fixture = seasonal.WinterForecastTests()
        game = fixture.campaign()
        state = game.state
        quote, _ = fixture.route(game, river=True)
        quote = deepcopy(quote)
        quote['routes'][0]['hazard'] = {'loss_percent_max':37}
        parts = rules.plan(quote, game.catalog.data['travel_rules'])
        risks = [dict(applied=False, survival_numerator=2, survival_denominator=3),
                 dict(applied=True, survival_numerator=0, survival_denominator=100),
                 dict(applied=False, legs=[0], survival_numerator=None, survival_denominator=100)]
        for current in (None,state):
            delivered = [army_relief.net_cargo(game,quote,n,parts=parts,risks=risks,state=current)
                         for n in range(202)]
            reversed_net = [army_relief.net_cargo(game,quote,n,parts=parts,risks=risks[::-1],state=current)
                            for n in range(202)]
            self.assertNotEqual(delivered,reversed_net)
            with rules.reuse_cargo_profiles({}):
                for room in (1,29,201):
                    for need in (0,1,6,17,room,room+3):
                        gross = next((i for i in range(room+1) if delivered[i]>=need),room)
                        self.assertEqual(army_relief.shipment(game,quote,need,room,parts,risks,state=current),
                                         (gross,delivered[gross]))
                        if gross and delivered[gross]>=need:
                            self.assertLess(delivered[gross-1], need)
                        raw = [logistics.projected_grain(game,quote,n,state=current) for n in range(room+1)]
                        self.assertEqual(logistics.gross_shipment(game,quote,need,room,state=current),
                                         next((i for i in range(room+1) if raw[i]>=need),room))

    def test_no_demand_does_not_touch_route_and_each_search_prepares_once(self):
        with rules.reuse_cargo_profiles({}), patch.object(logistics,'_cargo_projection',wraps=logistics._cargo_projection) as prepare:
            for need,limit in ((0,20),(12,0),(0,0)):
                self.assertEqual(logistics.gross_shipment(None,{},need,limit),0)
                self.assertEqual(army_relief.shipment(None,{},need,limit,None,None),(0,0))
            self.assertEqual(prepare.call_count,0)
            fixture = seasonal.WinterForecastTests()
            game = fixture.campaign()
            route,_ = fixture.route(game)
            for room in (2500, 29):
                result = logistics.gross_shipment(game,route,220,room,state=game.state)
                self.assertEqual(result,rules.minimum_shipment(220,room,lambda g:
                    logistics.projected_grain(game,route,g,state=game.state))[0])
            self.assertEqual(prepare.call_count,2)

    def test_partial_position_loss_remainder_and_published_ice(self):
        fixture = seasonal.WinterForecastTests()
        game = fixture.campaign()
        state = game.state
        route,_ = fixture.route(game,river=True)
        pool = state.extension[weather.POOL]
        reach = next(p.reach for p in travel.plan(game,route) if p.reach in pool['ice'])
        state.phase = 'ai'
        with game._strategy_routes():
            for ice in (0,3,0):
                pool['ice'][reach].update(index=9000 if ice else 0,state=ice)
                with travel.candidate_quotes(game,state), rules.reuse_cargo_profiles({}):
                    for pos in (0, 1, travel.QUANTA+17):
                        evaluate = logistics._cargo_projection(game,route,state=state,position=pos,
                                                                remainder=rules.LOSS_SCALE-1)
                        for gross in (0,1,109,1200,109):
                            net = logistics.projected_grain(game,route,gross,state=state,position=pos,
                                                            remainder=rules.LOSS_SCALE-1)
                            self.assertEqual(evaluate(gross),net)
                            if ice==3 and pos==0:
                                self.assertEqual(net,0)
                            if ice==0 and gross==1200:
                                self.assertGreater(net,0)

    def test_real_ordinary_dispatch(self):
        def dispatch(prepared):
            command = Headless.command
            def configured(engine,kind,payload,revision):
                if kind == 'new':
                    payload = payload | {weather.FIELD:23,forecast.FIELD:forecast.VERSION}
                return command(engine,kind,payload,revision)
            with patch.object(Headless,'command',configured):
                game = world(granary=3021,weather=True)
            game.command('set_logistics',dict(city=FEEDERS[0],policy={'enabled':True}),game.revision)
            state = game.state
            state.phase,state.month,state.day = 'ai',7,1
            source,target = FEEDERS[0],HUBS[0]
            with game._strategy_routes(),grain_units.using(state):
                plan = faction_economy.plan(game,state,'wu',coordinated=True,granary=True)
                operation = transport_candidates.Pass(game,state,'wu',efficient=True,
                                features={'route_reuse':True,'incremental':True,'requote':True})
                demand = Demand('wu','city',target,1,operation.now+150,1200,1200,channels=('ordinary',))
                with travel.candidate_quotes(game,state), (rules.reuse_cargo_profiles({}) if prepared else nullcontext()):
                    rows = list(operation._city_routes([demand],plan,sources=frozenset([source])))
                offer = next(row for row in rows if row.channel=='ordinary')
                books = command_books.remaining(state,'wu')
                ident,_,_ = transport_candidates.commit(game,state,offer)
                convoy = next(c for c in state.extension['logistics']['convoys'] if c['id']==ident)
                self.assertEqual(convoy['cargo']['grain'],offer.load)
                self.assertEqual(tuple(convoy['officers']),offer.escorts)
                self.assertEqual(command_books.remaining(state,'wu'),books-offer.command_books)
                return offer,convoy,game.export_save()['checksum']
        self.assertEqual(dispatch(False),dispatch(True))
