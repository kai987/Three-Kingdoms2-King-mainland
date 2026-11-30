"""Real outbound node meals, dated warehouse protection and rule isolation."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from browser_resupply_fixture import resupply_catalog
from test_remake_army_ration_budget import historical_return_game, RETURN_CATALOG
from test_remake_winter_weather import Headless, ROOT

from remake import (army_relief, city_economy, grain_units, logistics_strategy, march_supply,
                    node_refill, staging_supply, winter_travel)
from remake.campaign import Catalog
from remake.errors import GameError
from remake.march_core import backend_status, using_backend
from remake.session import CampaignSession

STAGING = dict(occupation=True, after_six=60, no_source=55)
SOURCE, RELAY, TARGET = 'nanyang', 'nanjun', 'bajun'


class NodeRefill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = resupply_catalog()

    def opening(self, *, node=3062, budget=0, stages=False, player='shu', weather=23, transit=0):
        game = Headless(self.catalog)
        with logistics_strategy.experiment(4, army=True, recovery=True, candidate=STAGING if stages else None):
            payload = dict(faction=player, seed=2026, weather_rules_version=weather,
                           army_ration_budget_rules_version=budget, transport_coordination_rules_version=transit)
            if node is not None:
                payload[node_refill.FIELD] = node
            game.command('new', payload, 0)
        return game

    def at_depot(self, *, budget=0, stages=False, transit=0, double=False):
        game = self.opening(budget=budget, stages=stages, transit=transit)
        state = game.state
        ids = state.cities[SOURCE].roster.officer_ids[1:3]
        for ident in ids if double else ids[:1]:
            game.command('transfer',dict(source=SOURCE,target=TARGET,officers=[ident],route_mode='land'),game.revision)
        state=game.state
        with grain_units.using(state):
            march_supply.process_march_supply(game,state,through_turn=2)
        for unit in state.extension['travel']['marches']:
            self.assertEqual(march_supply.current_city(unit), RELAY)
            self.assertEqual((unit['supply']['remaining'],unit['supply']['credit_units']), (0,0))
        return game

    def daily(self, game, unit, tick, **context):
        state=game.state
        rows=[]
        with grain_units.using(state), logistics_strategy.observing(lambda kind,row: rows.append((kind,row))):
            march_supply.advance_unit(game,state,unit,unit,absolute_tick=tick,**context)
        return [r for kind,r in rows if kind=='unit_meal_settled'][-1]

    def booking(self, state, unit, grain, *, expires=20):
        staging_supply.reserve(state,unit,[dict(city=RELAY,route_day=10,arrival=expires-10,
                                              required=grain,reserved=grain,expires=expires)])
        return state.extension[staging_supply.FIELD][-1]

    def test_rule_option_legacy_no_weather_and_cross_backend_save(self):
        legacy,explicit=self.opening(node=None),self.opening(node=0)
        self.assertEqual(legacy.to_dict(),explicit.to_dict())
        for invalid in (None,306,False,'3062',-1):
            if invalid is None:
                with self.assertRaises(GameError):
                    explicit.command('new',dict(faction='shu',seed=2026,**{node_refill.FIELD:None}),explicit.revision)
            else:
                with self.assertRaises(GameError):
                    self.opening(node=invalid)
        fallback=self.opening(weather=0)
        self.assertFalse(node_refill.supported(fallback.state))
        self.assertEqual(fallback.state.extension[node_refill.FIELD],3062)
        game=self.opening()
        self.assertNotIn('army_ration_budget_rules_version',game.state.extension)
        for compact in (True,False):
            save=game.export_save(compact=compact)
            # The required Rust CI lane exercises an actual cross-backend load.
            readers=('python','rust') if backend_status()['engine']=='rust' else ('python',)
            for backend in readers:
                with using_backend(backend):
                    reader=Headless(game.catalog)
                    reader.load_save(save,0)
                    self.assertEqual(reader.export_save(compact=compact),save)

    def test_independent_historical_arithmetic_optional_and_capacity_edges(self):
        # 10100 ration units and a 5,000,000 denominator in both original records.
        for stock, city_due, weight, credit, basic in (
                (7049,1147,3450000,2500000,6969),(4251,524,2250000,0,4545)):
            funds=credit
            need=(10100*weight-funds+4999999)//5000000
            day=(10100*100000-funds+4999999)//5000000
            self.assertEqual(need,basic)
            self.assertEqual(node_refill.deficit(10100,weight,funds,5000000),basic)
            self.assertLess(stock,basic+city_due)
            self.assertEqual(node_refill.pickup(stock-city_due,need,day,need,None),202)
        self.assertEqual(node_refill.pickup(139,140,6,160,None),6)
        self.assertEqual(node_refill.pickup(140,140,6,160,None),140)
        self.assertEqual(node_refill.pickup(147,140,6,160,None),147)
        self.assertEqual(node_refill.pickup(129,140,0,160,None),0)
        self.assertEqual(node_refill.pickup(4,140,6,160,None),4)
        self.assertEqual(node_refill.deficit(280,100000,5*5000000+3000000,5000000),0)
        self.assertEqual(node_refill.pickup(200,140,6,160,'ice'),6)
        self.assertEqual(node_refill.pickup(1,3,2,12,None),1)  # Remaining legal bag capacity.

    def test_live_city_draw_and_civilian_installment_in_both_budget_modes(self):
        for budget in (0,306):
            for free, drawn, paid, moves in ((139,6,6,False),(140,140,7,True),(4,4,4,False),(0,0,0,False)):
                with self.subTest(budget=budget,free=free):
                    game=self.at_depot(budget=budget)
                    state=game.state
                    unit,=state.extension['travel']['marches']
                    city=state.cities[RELAY]
                    # This input is 40,000 inhabitants at town 2, no garrison, no reserves.
                    # Residents pay 960 per month, or 320 at the first installment.
                    city.grain=320+free
                    day=self.daily(game,unit,11)
                    self.assertEqual(day['refill']['city_essential_rations'],320)
                    self.assertEqual(day['refill']['actual_received_grain'],drawn)
                    self.assertEqual(city.grain,320+free-drawn)
                    self.assertEqual(day['paid_grain'],paid)
                    self.assertEqual(unit['supply']['winter']['work']>10*winter_travel.QUANTA,moves)
                    if free<6:
                        self.assertGreater(day['missing_grain'],0)

    def test_staging_priority_live_remainder_expiry_and_competing_columns(self):
        game=self.at_depot(stages=True,double=True)
        state=game.state
        first,second=state.extension['travel']['marches']
        mine=self.booking(state,first,32)
        other=self.booking(state,second,45)
        city=state.cities[RELAY]
        city.grain=77  # All physical grain is booked; both cities and soldiers may still be short.
        first_meal=self.daily(game,first,11)
        second_meal=self.daily(game,second,11)
        self.assertEqual([r['refill']['actual_received_grain'] for r in (first_meal,second_meal)],[6,2])
        self.assertEqual((mine['reserved'],other['reserved'],city.grain), (26,43,69))
        self.assertEqual((mine['expires'],other['expires']), (20,20))
        state.extension[staging_supply.FIELD][0]['reserved']=25
        state.extension[staging_supply.FIELD][1]['reserved']=41
        with grain_units.using(state):
            protection=node_refill.Protection(game,state)
            self.assertEqual(protection.allowance(city,army=first['id'],route_day=9).honored,0)
            self.assertEqual(protection.allowance(city,army=first['id'],route_day=10).honored,25)
            staging_supply.settle(state,first,city.id,0,11,keep_undrawn=True)
            self.assertEqual(protection.allowance(city,army=first['id'],route_day=10).honored,25)
            former=mine['expires']
            staging_supply.update_weather(game,state)
            self.assertEqual(mine['expires'],former)
            first['supply']['clock_tick']=20
            self.assertEqual(protection.allowance(city,army=first['id'],route_day=10).honored,0)
            city.owner='wei'
            staging_supply.synchronize(state)
            self.assertNotIn(staging_supply.FIELD,state.extension)

    def test_protection_date_known_reserves_and_shared_roster_scan(self):
        game=self.at_depot(double=True)
        state=game.state
        state.day,state.month=21,12
        city=state.cities[RELAY]
        city.reserves=7
        state.cities[TARGET].reserves=8
        with (grain_units.using(state),
              patch.object(city_economy,'monthly_income',return_value={'reserves':3000}) as income,
              patch.object(city_economy,'absent_troops',wraps=city_economy.absent_troops) as absent):
            batch=node_refill.Protection(game,state)
            read=batch.meal(city)
            assert batch.meal(city) is read
            batch.meal(state.cities[TARGET])
            self.assertEqual(absent.call_count,1)
            self.assertEqual(income.call_count,2)
            income.assert_any_call(game,city.id,state,date=(state.year+1,1))
            self.assertEqual((read.year,read.month,read.installment,read.reserves),(state.year+1,1,3,3007))
            # Monthly troop cost rounds up to 271; the third draw of 1231 is 411.
            self.assertEqual((read.active,read.grain),(0,411))
            city.reserves=107
            self.assertEqual(node_refill.Protection(game,state).meal(city).reserves,3107)

    def test_blockers_and_player_ai_coordination_use_one_policy(self):
        for blocker in ('hold','ice','route_blocked','retreat',None):
            game=self.at_depot(transit=30412)
            state=game.state
            unit,=state.extension['travel']['marches']
            city=state.cities[RELAY]
            city.grain=520
            if blocker=='hold':
                unit['hold']=True
            if blocker=='retreat':
                unit['supply']['retreat_requested']=True
            # Route obstruction on a genuine intermediate approach is tested through the shared predicate.
            if blocker=='route_blocked':
                unit['quote']['path'].append(SOURCE)
                state.cities[TARGET].owner='wei'
            for player in ('shu','observer'):
                with self.subTest(player=player,blocker=blocker):
                    state.player=player
                    snapshot=deepcopy(state)
                    game.state=snapshot
                    row,=snapshot.extension['travel']['marches']
                    with patch.object(winter_travel,'closed_at_node',return_value='test-ice' if blocker=='ice' else None):
                        day=self.daily(game,row,11)
                    self.assertEqual(day['refill']['actual_received_grain'],6 if blocker else 140)
                    self.assertEqual(row['supply']['route_days'],10 if blocker else 11)
            game.state=state

    def test_origins_and_ordinary_return_keep_existing_dispatch_and_gate(self):
        game=self.at_depot()
        state=game.state
        row,=state.extension['travel']['marches']
        city=state.cities[RELAY]
        city.grain=9
        row['status']='returning'
        day=self.daily(game,row,11)
        self.assertEqual(day['refill']['actual_received_grain'],9)
        self.assertEqual(row['supply']['route_days'],11)
        self.assertEqual(day['refill']['city_essential_rations'],0)
        self.assertFalse(node_refill.at_relay(state,row,row['source'],0,row['quote'],30))
        self.assertFalse(node_refill.at_relay(state,row,TARGET,30,row['quote'],0))

    def test_readonly_preview_reads_changed_bookings_and_relief_uses_protected_stock(self):
        game=self.at_depot(stages=True)
        state=game.state
        row,=state.extension['travel']['marches']
        city=state.cities[RELAY]
        city.grain=459
        with grain_units.using(state):
            self.assertTrue(army_relief.requirement(game,state,row).stopped)
            self.assertEqual(army_relief.requirement(game,state,row).required,140)
            city.grain=460
            self.assertFalse(army_relief.requirement(game,state,row).stopped)
            city.grain=530
            booking=self.booking(state,row,130)
        # Use the formal Session route and object checks on a committed opening clock.
        state.day,state.turn=11,2
        with patch('remake.session.Catalog',return_value=game.catalog):
            session=CampaignSession([None])
        # This synthetic control already has production movement at the relay; keep the same object
        # to check same-revision availability without an extra mutating API call.
        session.game=game
        request=dict(source=SOURCE,target=TARGET,officers=[999],route_mode='land',
                     purpose='transfer',cargo=0,reserves=0,revision=game.revision)
        baseline=deepcopy(game.to_dict())
        quote=lambda:session.preview_logistics(request)['primary']['logistics']['refills'][0]
        first=quote()
        self.assertTrue(first['protected'])
        self.assertEqual(first['stock'],80)
        self.assertEqual(game.to_dict(),baseline)
        booking['reserved']=60
        after=deepcopy(game.to_dict())
        self.assertEqual(quote()['stock'],150)
        self.assertEqual(quote()['stock'],150)
        self.assertEqual(game.to_dict(),after)
        self.assertEqual(session.revision,request['revision'])
        with self.assertRaises(GameError):
            session.preview_logistics(dict(request,revision=request['revision']-1))

    def test_single_leg_v3061_reference_weather_and_convoy_have_identical_quotes(self):
        game=historical_return_game(player=True)
        values=[]
        for flags in (False,True):
            if flags:
                node_refill.configure(game.state,3062)
            session=CampaignSession([RETURN_CATALOG])
            session.load_save(game.export_save(compact=True),0)
            request=dict(source='nanyang',target='yiyang',officers=[146],route_mode='land',
                         purpose='transfer',cargo=0,reserves=0,revision=session.revision)
            result=session.preview_logistics(request)
            values.append(result)
            self.assertEqual(result['primary']['logistics']['return_grain'],1717)
            self.assertEqual(result['primary']['logistics']['weather']['outlook']['return_grain'],1728)
        self.assertEqual(*values)
        catalog=Catalog(ROOT/'game/data/campaigns/208-10.json')
        game=Headless(catalog)
        game.command('new',dict(faction='wu',seed=2026,weather_rules_version=23,
             army_ration_budget_rules_version=306,transport_capacity_rules_version=303),0)
        from remake import logistics
        offers=logistics._eligible(game,game.state,game.state.cities['poyang'])
        results=[]
        for enabled in (False,True):
            if enabled:
                node_refill.configure(game.state,3062)
            session=CampaignSession([ROOT/'game/data/campaigns/208-10.json'])
            session.load_save(game.export_save(),0)
            results.append(session.preview_logistics(dict(source='poyang',target='xindu',officers=[offers[0]],
                route_mode='land',purpose='convoy',cargo=5000,reserves=250,revision=session.revision)))
        self.assertEqual(*results)

    def test_command_rolls_back_after_debit_before_receipt_then_retries(self):
        game=self.opening(stages=True)
        ident=game.state.cities[SOURCE].roster.officer_ids[1]
        game.command('transfer',dict(source=SOURCE,target=TARGET,officers=[ident],route_mode='land'),game.revision)
        with patch.object(game,'_ai',side_effect=lambda state,payload: game._complete_turn(state)):
            game.command('end_turn',{},game.revision)
            game.command('ai',dict(turn=game.state.turn),game.revision)
            if game.state.phase=='arrivals':
                game.command('arrivals',{},game.revision)
            state=game.state
            unit,=state.extension['travel']['marches']
            self.assertEqual(march_supply.current_city(unit),RELAY)
            state.cities[RELAY].grain=390
            booking=dict(city=RELAY,route_day=10,arrival=10,required=25,reserved=25,expires=20)
            # reserve() is tied to the original departure command date.
            staging_supply.reserve(state,unit,[booking])
            item,=state.extension[staging_supply.FIELD]
            item.update(turn=1,plan='shu:1:bajun')
            game.command('end_turn',{},game.revision)
            before=(game.export_save(),game.revision,deepcopy(game.journal))
            receive=march_supply.receive
            hit=[]
            def interrupted(supply,grain,source_kind,source_id,turn,*args,**kwargs):
                if source_id==RELAY:
                    hit.append(grain)
                    raise RuntimeError('lost receipt')
                return receive(supply,grain,source_kind,source_id,turn,*args,**kwargs)
            with patch.object(march_supply,'receive',side_effect=interrupted), self.assertRaisesRegex(RuntimeError,'lost receipt'):
                game.command('ai',dict(turn=game.state.turn),game.revision)
            self.assertEqual(hit,[6])
            self.assertEqual((game.export_save(),game.revision,game.journal),before)
            game.command('ai',dict(turn=game.state.turn),game.revision)
            self.assertEqual(game.state.turn,3)
            self.assertTrue(game.state.extension['travel']['marches'][0]['supply']['refills'])
