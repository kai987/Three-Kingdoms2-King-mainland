"""Real command coverage for the default-off node wait policy."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from node_wait_fixture import (COUNTS,DONOR,ENEMY,HOME,RELAY,TARGET,arrival,catalog,column,courier,depth_at_boundary,
                               inspect_army,issue,march,opening,record,restore,signature,turn)
from remake import army_relief, grain_units, logistics, logistics_strategy, march_supply, node_wait, route_observation
from remake import winter_forecast, winter_travel
from remake.errors import GameError
from test_remake_winter_weather import Headless


class NodeWaitTest(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        print('V307_MECHANISM '+json.dumps(COUNTS,sort_keys=True), flush=True)

    def stalled(self, *, extra=72, policy=0, **options):
        game=opening(policy=policy,**options)
        march(game,extra=extra)
        game=restore(game,compact=True)
        turn(game)
        turn(game)
        with grain_units.using(game.state):
            self.assertEqual(march_supply.current_city(column(game)),RELAY)
        return game

    def test_flag_compatibility_and_read_only_tail(self):
        off = opening(policy=None)
        zero = opening(policy=0)
        self.assertNotIn(node_wait.FIELD,off.state.extension)
        self.assertEqual(signature(off),signature(zero))
        self.assertEqual(signature(restore(off,compact=False))['save'],signature(off)['save'])
        restored_zero=restore(off,compact=False,state_change=lambda s:s['extension'].update({node_wait.FIELD:0}))
        self.assertEqual(restored_zero.to_dict(),off.to_dict())
        for bad in (True,False,None,'307',308):
            with self.assertRaises(GameError):
                issue(Headless(catalog()),'new',faction='shu',seed=2026,**{node_wait.FIELD:bad})
            with self.assertRaises(GameError):
                restore(off,compact=False,expected_failure=True,
                        state_change=lambda s:s['extension'].update({node_wait.FIELD:bad}))
        for key,value in (('weather',0),('node',0)):
            game=opening(**{key:value})
            self.assertEqual(game.state.extension[node_wait.FIELD],307)
            self.assertFalse(node_wait.supported(restore(game,compact=True).state))

        game=self.stalled(ration=0)
        game=restore(game,compact=True,state_change=lambda s:s['extension'].update({node_wait.FIELD:307}))
        self.assertTrue(node_wait.supported(game.state))
        both=self.stalled()
        both=restore(both,compact=True,state_change=lambda s:s['extension'].update({node_wait.FIELD:307}))
        for game in (game,both):
            before=signature(game)
            with grain_units.using(game.state):
                batch,row,relay,reason=inspect_army(game)
                self.assertIsNone(reason)
                self.assertEqual([day for day,_ in relay.tail],list(range(11,21)))
                self.assertEqual((relay.units,relay.divisor,relay.bag,relay.credit,relay.weight,relay.basic),
                                 (280,5_000_000,16,0,2_500_000,124))
                self.assertEqual(batch.exit(row,relay)[0].city,RELAY)
            self.assertEqual(signature(game),before)
            self.assertEqual(restore(game,compact=False).to_dict(),game.to_dict())

    def test_ten_real_meals_and_scope(self):
        meal = [280,6,0,0,100_000,0]
        book=dict(start_tick=0,clock_tick=15,periods=[dict(turn=2,days=[[280,5,1,0]]*5+[meal]*5),
                                                   dict(turn=3,days=[meal]*5)])
        self.assertEqual([tick for tick,_ in node_wait.stationary_tail(book,15)],list(range(6,16)))
        for changed in (None,[280,6,1,0],[]):
            other=deepcopy(book)
            if changed==[]:
                other['periods'][-1]['days'].pop()
            else:
                other['periods'][0]['days'][5]=changed
            self.assertFalse(node_wait.stationary_tail(other,15))
        self.assertFalse(node_wait.stationary_tail(dict(book,start_tick=6),15))
        self.assertFalse(node_wait.stationary_tail(dict(book,history=book['periods'],periods=[]),15))
        self.assertFalse(node_wait.stationary_tail(book,16))

        game=self.stalled()
        state=game.state
        batch,row,relay,_=inspect_army(game)
        self.assertEqual(relay.allowance,0)
        with grain_units.using(state):
            core=batch.protection.meal(state.cities[RELAY]).grain
            for available,reason in ((123,None),(124,'can_depart')):
                state.cities[RELAY].grain=core+available
                read,actual=batch.relay(row)
                self.assertEqual((read.allowance,read.basic,actual),(available,124,reason))
            for change,reason in ((dict(status='returning'),'other_journey'),(dict(kind='convoy'),'other_journey'),
                                  (dict(hold=True),'already_held_or_returning'),
                                  (dict(supply=dict(row['supply'],retreat_requested=True)),'already_held_or_returning')):
                self.assertEqual(batch.relay(dict(row,**change))[1],reason)
            row['supply']['winter']['work']+=1
            self.assertEqual(batch.relay(row)[1],'not_friendly_relay')
            row['supply']['winter']['work']-=1
            state.cities[RELAY].owner='neutral'
            self.assertEqual(batch.relay(row)[1],'not_friendly_relay')

    def test_real_courier_meal_before_handoff_and_next_motion(self):
        game=opening()
        ident=march(game,extra=72)
        game=restore(game,compact=False)
        turn(game)
        row=courier(game,ident,190)
        convoy_id=row['id']
        limit=row['relief']['wait_until']
        self.assertEqual((row['relief']['eta_tick'],limit),(20,30))
        depth_at_boundary(game)
        game=restore(game,compact=True)
        decisions=[]
        turn(game,watch=decisions)
        chosen=[r for kind,r in decisions if kind=='node_wait_decision']
        self.assertEqual(len(chosen),1)
        wait=chosen[0]
        self.assertEqual((wait['decision'],wait['chosen_convoy'],wait['tick']),('wait',convoy_id,20))
        quote,=wait['rescues']
        self.assertEqual((quote['eta'],quote['deadline'],quote['reason']),(21,limit,'eligible'))
        self.assertEqual(quote['wait_cost'],280*100_000)
        row=column(game)
        self.assertEqual(row['supply']['refills'][-1]['kind'],'city')
        self.assertNotIn('delivery_done',row)
        event=[e for e in game.state.extension['events']['items'] if e['kind']=='march_retreat' and e['details']['reason']=='node_wait_rescue'][-1]
        self.assertEqual({k:event['details'][k] for k in ('unit_id','convoy_id','eta_days')},
                         dict(unit_id=ident,convoy_id=convoy_id,eta_days=1))
        arrival(game)
        actual=[]
        turn(game,watch=actual)
        army_meal=next((i,r) for i,(k,r) in enumerate(actual)
                       if k=='unit_meal_settled' and r['unit_kind']=='march' and r['unit_id']==ident and r['tick']==21)
        handoff=next((i,r) for i,(k,r) in enumerate(actual) if k=='relief_handoff' and r['convoy']==convoy_id)
        move=next((i,r) for i,(k,r) in enumerate(actual)
                  if k=='unit_meal_settled' and r['unit_kind']=='march' and r['unit_id']==ident
                     and r['tick']==22)
        self.assertEqual(army_meal[1]['missing_grain'],0)
        self.assertEqual(handoff[1]['tick'],21)
        self.assertLess(army_meal[0],handoff[0])
        self.assertLess(handoff[0],move[0])
        self.assertNotEqual(march_supply.current_city(column(game)),RELAY)
        self.assertEqual(column(game)['supply']['refills'][-1]['grain'],handoff[1]['grain'])
        current=next(c for c in logistics._pool(game.state)['convoys'] if c['id']==convoy_id)
        posting=next(x for x in current['cargo_ledger'] if x['kind']=='army_supply')
        self.assertEqual(posting['before']['grain']-posting['after']['grain'],handoff[1]['grain'])
        record('actual_courier',decision=wait,meal=army_meal[1],handoff=handoff[1],next_meal=move[1],
               next_motion=column(game)['supply']['periods'][-1]['days'][1][2],cargo=posting)

    def test_integer_exit_equal_and_live_zero_receipt(self):
        game=self.stalled()
        state=game.state
        with grain_units.using(state):
            batch,row,relay,reason=inspect_army(game)
            self.assertIsNone(reason)
            self.assertEqual(army_relief.handoff_grain(10,12,5,20),3)
            self.assertEqual(army_relief.handoff_grain(10,23,5,20),0)
            # Independent 10-day return bill, exactly 70 grain, including one scaled unit.
            from dataclasses import replace
            costs = ((70,0,HOME),(69,4_999_999,RELAY))
            for bag, credit, expect in costs:
                selection,reject=batch.exit(row,replace(relay,bag=bag,credit=credit))
                self.assertEqual(selection.city,expect)
            selection,_=batch.exit(row,relay)
            self.assertEqual((selection.city,selection.days,selection.weight,selection.grain_at_receipt),
                             (RELAY,0,0,16))
            self.assertEqual(batch.counts['return_paths'],1)
        # Advance from a real checkpoint so the same event branch runs inside
        # the unmodified player and observer command transactions.
        base=self.stalled(extra=122)
        arrival(base)
        for observer in (False,True):
            def armed(st):
                st['extension'][node_wait.FIELD]=307
                if observer:
                    st['player']='observer'
                else:
                    st['extension'].pop('army_ration_budget_rules_version')
            trial=restore(base,compact=False,state_change=armed)
            results=[]
            old_members=set(trial.state.cities[RELAY].roster.officer_ids)
            ids=column(trial)['officers'][:]
            turn(trial,observer=observer,watch=results)
            rule=[r for event,r in results if event=='node_wait_decision' and r['unit_id']==1]
            self.assertEqual(len(rule),1)
            self.assertEqual((rule[0]['decision'],rule[0]['exit']['city']),('received_here',RELAY))
            self.assertEqual(set(trial.state.cities[RELAY].roster.officer_ids)-old_members,set(ids))
            self.assertFalse(any(r['id']==1 for r in trial.state.extension['travel']['marches']))
            record('actual_zero_receipt',observer=observer,decision=rule[0],members=ids)

    def test_formal_nonzero_return_and_first_receive_boundary(self):
        for days,surplus in ((9,128),(10,130),(11,190)):
            with self.subTest(days=days):
                game=opening(home_days=days)
                march(game,extra=surplus)
                game=restore(game,compact=True)
                traces=[]
                # At 11 days outbound, the first eligible boundary is t=30.
                for _ in range(3 if days==11 else 2):
                    turn(game,watch=traces)
                decision=next(r for kind,r in traces if kind=='node_wait_decision')
                row=column(game)
                bag=row['supply']['remaining']
                self.assertEqual((decision['decision'],row['quote'],row['target'],row['reason']),
                                 ('return_started',decision['exit']['quote'],HOME,'node_wait_return'))
                home_ids=list(game.state.cities[HOME].roster.officer_ids)
                self.assertIn(row['officers'][0],home_ids)  # Already occupies an original slot.
                self.assertEqual(row['mission']['target'],TARGET)
                self.assertEqual((len(row['history']),row['supply']['credit_units']),
                                 (1,row['history'][0]['supply']['credit_units']))
                game=restore(game,compact=True)
                actual=[]
                for _ in range((days+9)//10):
                    turn(game,watch=actual)
                row=column(game)
                book=row['supply']
                physical=march_supply._completion_tick(book,row['quote']['days'])
                paid=sum(meal[1] for p in book['periods'] for meal in p['days'] if meal is not None)
                blanks=sum(meal is None for p in book['periods'] for meal in p['days'])
                self.assertEqual((physical-decision['tick'],book['clock_tick']-decision['tick'],blanks),
                                 (days,((days+9)//10)*10,((-days)%10)))
                self.assertEqual((book['remaining'],book['lost']),(bag-paid,0))
                stock=game.state.cities[HOME].grain
                arrival(game)
                self.assertEqual(game.state.cities[HOME].grain,stock+bag-paid)
                self.assertEqual(game.state.cities[HOME].roster.officer_ids,home_ids)
                record('actual_nonzero_return',decision=decision,physical=physical,accepted=(game.state.turn-1)*10,
                       bag=bag,paid=paid,remaining=bag-paid,blanks=blanks,roster=home_ids)

    def test_late_or_insufficient_convoys_no_double_count(self):
        game=opening(policy=0)
        ident=march(game,extra=72)
        game=restore(game,compact=True)
        turn(game)
        actual=courier(game,ident,190)
        self.assertIsNotNone(actual.get('relief'))
        depth_at_boundary(game)
        turn(game)
        batch,row,relay,reason=inspect_army(game)
        self.assertIsNone(reason)
        with grain_units.using(game.state):
            key,convoy=next(iter(batch._rescuers(row)))
            self.assertEqual(batch.rescue(row,relay,key,convoy)['reason'],'eligible')
            self.assertEqual(batch.counts['convoy_index'],1)
            for changes, reason in (({'status':'returning'},'inactive_relief'),({'delivery_done':True},'inactive_relief'),
                                    ({'reason':'rendezvous_expired'},'inactive_relief'),
                                    ({'target':HOME},'different_meeting'),({'relief':None},'inactive_relief'),
                                    ({'target_march':24},'inactive_relief'),
                                    ({'relief':dict(convoy['relief'],wait_until=20)},'late'),
                                    ({'cargo':dict(convoy['cargo'],grain=1)},'net_insufficient')):
                self.assertEqual(batch.rescue(row,relay,key,dict(convoy,**changes))['reason'],reason)
            from dataclasses import replace
            no_today=replace(relay,bag=5,credit=2_999_999)  # One scaled unit below the next full meal.
            self.assertEqual(batch.rescue(row,no_today,key,convoy)['reason'],'meals_unfunded')
            parked=deepcopy(convoy)
            pb=parked['journeys'][-1]['supply']
            pb['winter']['work']=parked['journeys'][-1]['quote']['days']*winter_travel.QUANTA
            pb['route_days']=parked['journeys'][-1]['quote']['days']
            self.assertEqual(batch.rescue(row,relay,key,parked)['eta'],21)
            self.assertEqual(batch.counts['convoy_index'],1)
            state=game.state
            bag=relay.bag
            state.cities[RELAY].grain=logistics.LIMIT
            chosen,rejected=batch.exit(row,relay)
            self.assertIsNone(chosen)
            self.assertIn((RELAY,'resource_full'),rejected)
            self.assertEqual(row['supply']['remaining'],bag)
            state.cities[RELAY].grain=0
            rows = logistics._pool(state)['convoys']
            daybook=convoy['journeys'][-1]['supply']
            copies=[]
            for i in (1,2):
                little=deepcopy(convoy)
                little['id']=i
                little['cargo']['grain']=80
                copies.append(little)
            rows[:]=copies
            measured=node_wait.Batch(game,state)
            for _,small in measured._rescuers(row):
                values=measured.rescue(row,relay,(small['id'],0),small)
                self.assertEqual(values['reason'],'net_insufficient')
            self.assertEqual(len(measured._rescuers(row)),2)
            self.assertEqual(measured.counts['convoy_index'],1)
            rows[:]=[convoy]
            self.assertEqual(daybook['clock_tick'],20)

    def test_batch_capacity_and_rollback_after_actual_receipt(self):
        game=opening(competition=True, alternative=True)
        first=march(game,roster_offset=1,extra=72)
        second=march(game,roster_offset=2,extra=32)
        game=restore(game,compact=True)
        turn(game)
        issue(game,'end_turn')
        signature_before=signature(game)
        original=game._execute_supply_retreat

        def fail_after_receive(state,row,*args):
            outcome=original(state,row,*args)
            self.assertEqual(outcome,'received_here')
            self.assertEqual(len(state.cities[RELAY].roster.officer_ids),3)
            raise RuntimeError('rollback after the actual receipt')

        with patch.object(game,'_execute_supply_retreat',side_effect=fail_after_receive):
            with self.assertRaisesRegex(RuntimeError,'actual receipt'):
                turn(game,pending_ai=True)
        self.assertEqual(signature_before,signature(game))
        traces=[]
        with patch.object(node_wait.logistics,'_safe_engine',wraps=node_wait.logistics._safe_engine) as build:
            turn(game,watch=traces,pending_ai=True)
        decisions=[r for kind,r in traces if kind=='node_wait_decision']
        self.assertEqual([r['unit_id'] for r in decisions],[first,second])
        self.assertEqual([r['decision'] for r in decisions],['received_here','return_started'])
        self.assertEqual(decisions[1]['exit']['city'],DONOR)
        self.assertEqual(column(game,second)['quote'],decisions[1]['exit']['quote'])
        self.assertIn((RELAY,'city_full'),decisions[-1]['return_rejections'])
        batch=next(r for kind,r in traces if kind=='node_wait_batch')
        self.assertEqual((batch['convoy_index'],batch['road_index'],build.call_count),(1,1,1))
        self.assertEqual(len(game.state.cities[RELAY].roster.officer_ids),3)
        self.assertEqual(column(game,second)['status'],'returning')
        record('same_batch_rollback',decisions=decisions,batch=batch)

    def test_bounded_forecast_never_certifies_an_exit(self):
        game=self.stalled(forecast=True)
        state=game.state
        batch,row,relay,_=inspect_army(game)
        from dataclasses import replace
        funds=replace(relay,bag=80)
        with grain_units.using(state):
            with patch.object(winter_forecast,'estimate',return_value={'bounded':True,'currently_blocked':None}) as future:
                chosen,reject=batch.exit(row,funds)
            self.assertEqual(chosen.city,RELAY)
            self.assertIn((HOME,'no_bounded_route'),reject)
            self.assertEqual(future.call_count,1)
