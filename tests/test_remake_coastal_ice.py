"""Navigation, convoy accounting and thaw use the same daily ice records."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from test_remake_winter_weather import Headless, ROOT
from remake.campaign import Catalog
from remake.grain_units import using
from remake import (ice_routes, logistics, logistics_rules as rules, march_supply, route_hazards,
                    transport_capacity, winter_forecast, winter_travel as travel, winter_weather as weather)


class CoastalIce(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT/'game/data/campaigns/208-10.json')

    def game(self, enabled=True):
        game = Headless(self.catalog, record_journal=False)
        flags = {'coastal_ice': True} if enabled else {}
        game.command('new', dict(faction='observer', seed=2026, weather_rules_version=23,
                                 weather_forecast_version=231, weather_options=flags), 0)
        return game

    def quote(self, game, key, reverse=False):
        raw = self.catalog.climate.routes[key]
        a,b = raw['from'],raw['to']
        if reverse:
            a,b = b,a
        leg = route_hazards.evaluate_leg(self.catalog.data,raw,a,b,game.state.month)
        return game._quote([a,b],[leg])

    def test_both_directions_preserve_work_and_old_campaigns(self):
        game = self.game()
        old = self.game(False)
        self.assertNotIn('coastal_ice', old.state.extension[weather.POOL]['options'])
        self.assertEqual(len(old.state.extension[weather.POOL]['ice']),15)
        for key in ice_routes.SEA:
            for reverse in (False,True):
                quote = self.quote(game,key,reverse)
                parts = travel.plan(game,quote)
                seen = {p.reach for p in parts if p.reach in game.state.extension[weather.POOL]['ice']}
                self.assertEqual(seen,set(weather.SEA_KEYS[key]),key)
                self.assertEqual(sum(p.work for p in parts),quote['days']*travel.QUANTA)
                self.assertFalse({p.reach for p in travel.plan(old,quote)} & seen)
                self.assertEqual(travel.forecast(game,game.state,quote),travel.forecast(old,old.state,quote))
                self.assertEqual(travel.time_rank(game,game.state,quote['routes'][0]),
                                 travel.time_rank(old,old.state,quote['routes'][0]))

    def test_closure_reopens_in_same_turn_and_leaves_strait_open(self):
        game = self.game()
        state = game.state
        key = 'liaoxi:liaodong:sea'
        sea = 'coast:liao'
        water = state.extension[weather.POOL]['ice'][sea]
        state.extension.setdefault(transport_capacity.POOL,{})
        quote = self.quote(game,key)
        leg = quote['routes'][0]
        stages = travel.plan(game,quote)
        with game._strategy_routes():
            for grade,percent in [(0,100),(1,75),(2,50),(3,0),(0,100)]:
                water.update(state=grade,index=[0,2000,4000,6500][grade])
                with travel.candidate_quotes(game,state):
                    graph = game._known_routes(state)
                    self.assertIs(graph,game._known_routes(state))
                    active = {r['id'] for r in graph}
                    self.assertIn('liaodong:donglai:sea',active)
                    self.assertEqual(key in active,grade!=3)
                    self.assertEqual(logistics.safe_capacity_route(game,state,quote),grade!=3)
                    self.assertEqual(weather.blocked(state,leg),grade==3)
                    self.assertEqual(travel.closed_at_node(state,quote,0),sea if grade==3 else None)
                    self.assertEqual(travel.forecast(game,state,quote)[3],sea if grade==3 else None)
                    for part in stages:
                        expected=percent if part.reach==sea and part.mode!='embark' else 100
                        if part.mode=='embark' and grade==3:
                            expected=0
                        self.assertEqual(travel.medium(state,part)[0]*100,expected*travel.SPEED_UNIT)
                    if grade in (1,2):
                        self.assertGreater(travel.forecast(game,state,quote)[0],quote['days'])
                    before=deepcopy(water)
                    winter_forecast.estimate(game,state,quote)
                    self.assertEqual(water,before)

    def test_daily_ice_is_once_per_day_not_once_per_voyage(self):
        game=self.game()
        state=game.state
        pool=state.extension[weather.POOL]
        seen=set()
        for tick in range(1,211):
            with patch.object(weather,'ice_step',wraps=weather.ice_step) as step:
                weather.advance(game,state,tick)
                weather.advance(game,state,tick)
                self.assertEqual(step.call_count,len(pool['ice']))
            seen.add(pool['ice']['coast:liao']['state'])
        self.assertEqual(seen,{0,1,2,3})
        self.assertTrue(all(not v['state'] for k,v in pool['ice'].items() if k.startswith('coast:')))

    def test_partial_voyage_wait_meals_and_thaw(self):
        game=self.game()
        state=game.state
        ident=next(k for k,o in state.officers.items() if o.alive and o.troops and o.faction_id)
        quote=self.quote(game,'liaoxi:liaodong:sea')
        parts=travel.plan(game,quote)
        i=next(i for i,p in enumerate(parts) if p.mode=='sea')
        start=sum(p.work for p in parts[:i])
        cargo={'grain':1500,'reserves':10}
        losses=[]
        def charge(rate,tick):
            n,_=rules.cargo_loss(cargo['grain'],rate,0)
            losses.append(n)
            cargo['grain']-=n
        with using(state):
            supply=march_supply.create(state,[ident],quote,10,game=game,initial_grain=100000)
            row=dict(id=1,source=quote['path'][0],target=quote['path'][-1],owner=state.officers[ident].faction_id,
                     officers=[ident],quote=quote,supply=supply)
            def step(tick):
                march_supply.advance_unit(game,state,row,row,absolute_tick=tick,cargo=cargo,on_cargo_day=charge)
            tick=0
            while travel.work(supply)<=start and tick<15:
                tick+=1
                step(tick)
            position=travel.work(supply)
            self.assertTrue(start<position<start+parts[i].work)
            paid=supply['consumed']
            ice=state.extension[weather.POOL]['ice']['coast:liao']
            ice.update(state=3,index=6500)
            for _ in range(3):
                tick+=1
                step(tick)
            self.assertEqual(travel.work(supply),position)
            self.assertEqual(supply['winter']['blocked'],'coast:liao')
            self.assertGreater(supply['consumed'],paid)
            ice.update(state=1,index=2000)
            tick+=1
            step(tick)
            self.assertEqual(travel.work(supply)-position,travel.QUANTA*3//4)
            self.assertIsNone(supply['winter']['blocked'])
            while tick%10:
                tick+=1
                step(tick)
            march_supply.validate(supply,quote,1,tick//10+1,game=game)
            self.assertEqual(1500,cargo['grain']+sum(losses))
            self.assertEqual(supply['loaded'],supply['consumed']+supply['remaining'])

    def test_road_report_matches_progress_and_sea_uses_its_own_ice(self):
        game = self.game()
        state = game.state
        region = 'liaodong'
        pool = state.extension[weather.POOL]
        land = travel.Part('plain', 2*travel.QUANTA, region, None)
        sea = travel.Part('sea', 2*travel.QUANTA, region, 'coast:liao')
        for snow, depth, percent in [(0, 0, 100), (1, 1, 115), (0, 6, 140), (3, 8, 200)]:
            pool['regions'][region].update(severity=snow, depth=depth)
            report = weather.view(game, state)['regions'][region]
            self.assertEqual(report['road_time_percent'], percent)
            progress = travel.day(state, (land,), 0, rest_region=region)
            self.assertEqual(progress.moved*percent, travel.QUANTA*100)
            self.assertEqual(travel.day(state, (sea,), 0, rest_region=region).moved, travel.QUANTA)

    def test_opening_ice_and_public_forecast_use_the_same_season(self):
        game = self.game()
        pool = game.state.extension[weather.POOL]
        flags = tuple(sorted(pool['options'].items()))
        for key in ('coast:liao', 'coast:laizhou', 'liao:1:7'):
            year = winter_forecast._water_calendar(flags, key)
            self.assertTrue(any(year))
            self.assertFalse(any(year[12:30]))
        self.assertGreater(winter_forecast._water_calendar(flags, 'coast:liao')[3],
                           winter_forecast._water_calendar(flags, 'coast:laizhou')[3])
