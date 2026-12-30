"""Road relief assertions against real 208-10 roads and the saved engine."""
from contextlib import ExitStack
from copy import deepcopy
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from remake import command_books, grain_units, logistics, logistics_strategy, march_supply, route_safety, winter_travel
from remake import civil_staff, city_development, domestic, facilities, treasures, transport_emergency as emergency
from remake import strategic_ai, transport_capacity, war_recovery
from remake.campaign import Campaign, Catalog, digest
from remake.errors import GameError


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = 'danyang'
DONOR = 'wujun'
FIRST_ORIGIN = 'xindu'
OWNER = 'wu'
MARCH_ORIGIN = 'qichun'
MARCH_DONOR = 'yuzhang'


class Headless(Campaign):
    def view(self):
        return {}


def catalog():
    return Catalog(ROOT / 'game/data/campaigns/208-10.json')


def advance(game):
    state = game.state
    with grain_units.using(state):
        game._complete_turn(state)
        if state.phase == 'arrivals':
            game._arrivals(state,{})
        treasures.synchronize(game,state)
        domestic.synchronize(game,state)
        city_development.synchronize(game,state)
        game.validate(state)


def start(kind, player=OWNER, *, mode='full', weather=0, engine=Headless, funded_exit=False, version=305):
    game=engine(catalog(),record_journal=False)
    flags={route_safety.FIELD:version, route_safety.MODE:mode} if mode!='off' else {}
    game.command('new',dict(faction=player,seed=2026,weather_rules_version=weather,
                           transport_emergency_rules_version=222,**flags),0)
    state=game.state
    origin_id, home_id = (ORIGIN,DONOR) if kind=='convoy' else (MARCH_ORIGIN,MARCH_DONOR)
    with grain_units.using(state):
        origin=state.cities[origin_id]
        home=state.cities[home_id]
        policy=logistics._pool(state)['cities'][home_id]['policy']
        policy.update(enabled=True,reserve_officers=0)
        roads={raw['id']:raw for raw in game._known_routes(state)}
        road=roads['danyang:wujun:land@0-2' if kind=='convoy' else 'qichun:yuzhang:land']
        outward,_=route_safety._road_quotes(game,state,road,origin_id,home_id)
        cutoff=outward['days']*winter_travel.QUANTA//2
        if kind=='convoy':
            base=state.cities[FIRST_ORIGIN]
            actor=logistics._eligible(game,state,base)[0]
            row=logistics.dispatch(game,state,dict(source=base.id,target=ORIGIN,officers=[actor],route_mode='land',
                                   cargo=dict(gold=0,grain=0,reserves=0)),OWNER)
            journey=row['journeys'][0]
            travel=journey['quote']['days']*winter_travel.QUANTA
            supply=journey['supply']
            units=emergency.convoy_units(state,row)
            dynamic='winter' in supply
            outbound=route_safety._scope(game,state,journey['quote'],0,travel,dynamic)[1]
            crossing=route_safety._scope(game,state,outward,0,2*cutoff if funded_exit else cutoff,dynamic)[1]
            # The new 17-day first leg leaves three days at the depot.
            waits = 20 - journey['quote']['days']
            wait_weight = route_safety._wait(game, state, outward, 0, waits, dynamic)[0] if funded_exit else 0
            amount=route_safety._amount(state,units,outbound+crossing+wait_weight)+2
            base.grain += supply['loaded']-amount
            supply['loaded']=supply['remaining']=amount
            # This second turn reaches Danyang. Keep the actual convoy, road and
            # consumed grain, then apply the controlled local ownership change.
            for _ in range(2):
                game._complete_turn(state)
            if march_supply.current_city(row['journeys'][-1])!=ORIGIN:
                raise AssertionError('Expected actual arrival before the change of ownership')
            for ident in list(origin.roster.officer_ids):
                origin.roster.officer_ids.remove(ident)
                home.roster.officer_ids.append(ident)
            origin.owner='wei'
            civil_staff.synchronize(game,state,checks=False)
            domestic.synchronize(game,state)
            facilities.synchronize(game,state)
            city_development.synchronize(game,state)
            treasures.synchronize(game,state)
            logistics.synchronize(game,state)
            if funded_exit:
                row.update(status='waiting',reason='target_changed')
                supply['waiting']=True
            else:
                logistics.process_arrivals(game,state)
            state.phase='city'
        else:
            actor=logistics._eligible(game,state,origin)[0]
            game._queue_march(state,origin,home,[actor],'transfer','land')
            row=state.extension['travel']['marches'][0]
            supply=row['supply']
            wanted=route_safety._scope(game,state,row['quote'],0,cutoff,'winter' in supply)[1]
            loaded=route_safety._amount(state,march_supply.ration_units(state,[actor]),wanted)+2
            home.grain+=origin.grain+supply['loaded']-loaded
            origin.grain=0
            supply['loaded']=supply['remaining']=loaded
        game.validate(state)
    return game,row['id']


def find_offer(game,kind,target):
    state=game.state
    donor = DONOR if kind=='convoy' else MARCH_DONOR
    with grain_units.using(state):
        return next((offer for offer in route_safety.view(game,state,OWNER)['options'] if
                     (offer['kind'],offer['target'])==(kind,target) and offer['source']==donor),None)


class RoadSafetyTests(unittest.TestCase):
    def test_mode_and_compact_round_trip_keep_new_campaign_opt_in(self):
        plain=Headless(catalog(),record_journal=False)
        plain.command('new',dict(faction=OWNER,seed=2026),0)
        self.assertNotIn(route_safety.FIELD,plain.state.extension)
        with self.assertRaises((GameError,ValueError)):
            plain.command('new',dict(faction=OWNER,seed=2026,route_safety_rules_version=306,
                route_safety_mode='full'),plain.revision)
        for version in route_safety.VERSIONS:
            with self.subTest(version=version):
                game=Headless(plain.catalog,record_journal=False)
                game.command('new',dict(faction=OWNER,seed=2026,route_safety_rules_version=version,
                    route_safety_mode='safety'),0)
                clone=Headless(game.catalog,record_journal=False)
                clone.load_save(game.export_save(compact=True),0)
                self.assertEqual(game.to_dict(),clone.to_dict())
                self.assertEqual(clone.state.extension[route_safety.FIELD],version)

    def test_archived_safe_receipt_boundaries_through_real_observer_commands(self):
        fixtures=ROOT/'tests/fixtures/route-safety-v3053'
        index=json.loads((fixtures/'index.json').read_bytes())
        # Keep the original 3.05.3 receipts with their source saves. Adding
        # the two northern seats changes the state and strategic RNG sequence.
        # Compare all twelve current turn digests, plus the real receipt below.
        migrated=json.loads((fixtures/'map-224.json').read_bytes())
        self.assertEqual(set(index), set(migrated))
        for name, delta in migrated.items():
            self.assertEqual([r['turn'] for r in delta['legacy_commands']],
                             [r['turn'] for r in index[name]['legacy_commands']])
            self.assertLessEqual(delta.keys(), {'legacy_commands','legacy_action','expected_action','receipt_tick'})
            index[name].update(delta)
        # The independently archived 5.55 run includes reviewed abilities,
        # new governor appointments, and the unmodified regional clerk.
        previous=json.loads((fixtures/'map-546.json').read_bytes())
        evidence=ROOT/'docs/verification/map-555/after.tsv'
        self.assertEqual(sha256(evidence.read_bytes()).hexdigest(),
                         'dd680522033ca30bedb1f9a81c81c1617f0356596fad9f24e5ea31768d2b674f')
        current={}
        with evidence.open(encoding='utf-8', newline='') as source:
            for row in csv.DictReader(source, delimiter='\t'):
                if row['family']=='safety':
                    current.setdefault(row['case'],[]).append(dict(
                        turn=int(row['turn']),action=row['checkpoint'],state=row['digest'],
                        rng=dict(state=int(row['rng_state']), draws=int(row['draws']))))
        self.assertEqual(set(index), set(previous))
        self.assertEqual(set(index), set(current))
        for name, rows in current.items():
            for old in (index[name]['legacy_commands'], previous[name]):
                self.assertEqual([(r['turn'],r['action']) for r in old],
                                 [(r['turn'],r['action']) for r in rows])
            index[name]['legacy_commands']=rows
        open_queue = strategic_ai._open_ai_queue

        def open_archived_queue(game, state):
            # The frozen comparison predates faction quotas. Both arms use
            # the original scalar counter while replaying the archived turns.
            open_queue(game, state)
            state.extension['ai_attacks'] = 0

        for name,case in index.items():
            with self.subTest(case=name), ExitStack() as stack:
                stack.enter_context(patch.object(strategic_ai, '_open_ai_queue', side_effect=open_archived_queue))
                # Replay the frozen strategy in both arms before changing road safety.
                stack.enter_context(patch.object(strategic_ai, 'leading_faction_cities', return_value={}))
                flags=dict(army=True,recovery=True)
                if case['strategy']==212:
                    flags['candidate']=dict(occupation=True,after_six=60,no_source=55)
                    stack.enter_context(patch.object(war_recovery,'LATER',60))
                    stack.enter_context(patch.object(war_recovery,'UNFUNDED',55))
                stack.enter_context(logistics_strategy.experiment(4,**flags))
                fixture=fixtures/(name+'.json.gz')
                self.assertEqual(sha256(fixture.read_bytes()).hexdigest(),case['input_sha256'])
                with gzip.open(fixture,'rt',encoding='utf-8') as stream:
                    envelope=json.load(stream)
                # Both arms predate realm-wide hiring and the 100-seat roster.
                # Keep the historical inputs and compare the full archived hashes.
                from dataclasses import replace
                from campaign_fixtures import archived_staff_opening
                from remake import realm_support
                # The 5.55 historical arm sent a defeated last garrison through
                # the ordinary retreat/capture service, before realm absorption.
                stack.enter_context(patch.object(realm_support, 'last_city', return_value=None))
                stack.enter_context(archived_staff_opening())
                # The signed 5.55 inputs predate automatic household registration.
                # Avoid migrating those old inputs while replaying their original hashes.
                from remake import diplomacy, women_debut
                # The fixture predates tracking a defeated officer's former employer.
                # Preserve the actual free location transition in both archived arms.
                def release(state, key, city, origin):
                    state.extension['free_locations'][key] = city
                stack.enter_context(patch.object(diplomacy, 'displace', side_effect=release))
                stack.enter_context(patch.object(women_debut, 'upgrade', return_value=None))
                scenario=Catalog(ROOT/'game/data/campaigns'/(case['scenario']+'.json'))
                self.assertEqual(scenario.rules.city_officer_capacity,100)
                scenario.rules=replace(scenario.rules,city_officer_capacity=99)
                scenario.data['rules']['city_officer_capacity']=99

                def loaded():
                    game=Headless(scenario,record_journal=False)
                    game.load_save(envelope,0)
                    return game

                old=loaded()
                self.assertEqual(old.state.extension[route_safety.FIELD],3052)
                legacy_decisions=[]
                with logistics_strategy.observing(lambda kind,row: legacy_decisions.append(row)
                                                 if kind=='road_safety_decision' else None):
                    for expected in case['legacy_commands']:
                        old.command('observe_turn',{},old.revision)
                        doc=old.to_dict()
                        # Still check the Guonei offer without rewriting the saved state.
                        if name == 'jiameng' and expected['turn'] in (7, 8):
                            clerk = doc['extension']['civil_staff']['cities']['guonei']['candidate']
                            self.assertEqual((clerk['origin'], clerk['name'], clerk['gender'], clerk['portrait']),
                                             ('guonei', '優羅', 'female', 'local-goguryeo-5'))
                        self.assertEqual(dict(action='observe_turn',turn=doc['turn'],
                                             state=digest(doc),rng=doc['rng']),expected)
                legacy=next(d for d in legacy_decisions if d['unit_id']==case['id'] and d['tick']==case['tick'])
                self.assertEqual((legacy['action'],legacy['receiving_city']),
                                 (case['legacy_action'],case['legacy_city']))

                candidate=loaded()
                # The fixture is a lawful committed test boundary. Select a
                # different experiment in an empty safety pool explicitly.
                self.assertEqual(candidate.state.extension[route_safety.POOL],
                                 dict(next_id=1,episodes={},missions={},history=[]))
                candidate.state.extension[route_safety.FIELD]=route_safety.VERSION
                candidate.validate(candidate.state)
                decisions=[]
                receipts=[]
                def collect(kind,row):
                    if kind=='road_safety_decision':
                        decisions.append(row)
                def terminal(kind,row):
                    if kind=='terminal':
                        receipts.append(row)
                with logistics_strategy.observing(collect), transport_capacity.observing(terminal):
                    candidate.command('observe_turn',{},candidate.revision)
                chosen=next(d for d in decisions if d['unit_id']==case['id'] and d['tick']==case['tick'])
                self.assertTrue(chosen['executed'])
                self.assertEqual((chosen['action'],chosen['receiving_city']),
                                 (case['expected_action'],case['expected_city']))
                if name=='guangling-211':
                    self.assertEqual(chosen['reason'],'funded_rear_refuge')
                    self.assertEqual(chosen['selected']['required'],735)

                clone=Headless(scenario,record_journal=False)
                clone.load_save(candidate.export_save(compact=True),0)
                clone.load_save(clone.export_save(compact=False),clone.revision)
                self.assertEqual(clone.to_dict(),candidate.to_dict())
                for _ in range(5):
                    if any(r['id']==case['id'] for r in receipts):
                        break
                    with logistics_strategy.observing(collect), transport_capacity.observing(terminal):
                        candidate.command('observe_turn',{},candidate.revision)
                    clone.command('observe_turn',{},clone.revision)
                    self.assertEqual(clone.to_dict(),candidate.to_dict())
                actual=[r for r in receipts if r['id']==case['id']]
                self.assertEqual(len(actual),1,actual)
                self.assertEqual((actual[0]['city'],actual[0]['end_tick'],actual[0]['received_officers']),
                                 (case['expected_city'],case['receipt_tick'],case['officers']))
                if name.startswith('guangling'):
                    self.assertEqual(actual[0]['hunger_losses'],0)

    def test_real_road_recovery_and_sender_return(self):
        for kind in ('convoy','march'):
            with self.subTest(kind=kind):
                game,target=start(kind)
                before=game.export_save()
                offer=find_offer(game,kind,target)
                self.assertEqual(before,game.export_save())
                self.assertIsNotNone(offer)
                remaining=command_books.remaining(game.state,OWNER)
                keys=('kind','target','source','road','officer')
                order={key:offer[key] for key in keys}
                game.command(route_safety.ORDER,order,game.revision)
                issued=game.to_dict()
                revision=game.revision
                with self.assertRaises(GameError):
                    game.command(route_safety.ORDER,order,revision)
                self.assertEqual((game.to_dict(),game.revision),(issued,revision))
                self.assertEqual(command_books.remaining(game.state,OWNER),remaining-1)
                clone=Headless(game.catalog,record_journal=False)
                clone.load_save(game.export_save(compact=True),0)
                for _ in range(4):
                    advance(game)
                    advance(clone)
                    self.assertEqual(game.to_dict(),clone.to_dict())
                    if game.state.extension[route_safety.POOL]['history']:
                        break
                [result]=game.state.extension[route_safety.POOL]['history']
                self.assertGreater(result['received'],0)
                donor=DONOR if kind=='convoy' else MARCH_DONOR
                self.assertEqual(result['returned']['city'],donor)
                self.assertEqual(result['receiver_end']['city'],donor)
                self.assertIsNotNone(result['reusable_turn'])


    def test_funded_exit_leaves_the_enemy_node_without_a_rescue_order(self):
        game,target=start('convoy',mode='safety',weather=23,funded_exit=True)
        self.assertIsNone(find_offer(game,'convoy',target))
        game.command('road_safety_exit',dict(target=target),game.revision)
        convoy=next(row for row in logistics._pool(game.state)['convoys'] if row['id']==target)
        self.assertEqual(convoy['journeys'][-1]['quote']['path'],[ORIGIN,DONOR])
        advance(game)
        self.assertFalse(any(row['id']==target for row in logistics._pool(game.state)['convoys']))

    def test_same_turn_policy_change_rejects_stale_quote_atomically(self):
        game,target=start('march',weather=23)
        offer=find_offer(game,'march',target)
        policy=logistics._pool(game.state)['cities'][MARCH_DONOR]['policy']
        policy['reserve_grain']=game.state.cities[MARCH_DONOR].grain
        before=game.to_dict()
        with self.assertRaises(GameError):
            game.command(route_safety.ORDER,route_safety._inputs(offer),game.revision)
        self.assertEqual(game.to_dict(),before)
        self.assertIsNone(find_offer(game,'march',target))

    def test_ai_dispatches_and_both_units_finish_without_hunger(self):
        game, target=start('march','observer',weather=23)
        observed=[]
        with logistics_strategy.observing(lambda kind,row: observed.append((kind,row))):
            for _ in range(2):
                game.command('observe_turn',{},game.revision)
        [result]=game.state.extension[route_safety.POOL]['history']
        self.assertEqual(result['target'],target)
        self.assertEqual(result['receiver_end'],dict(city=MARCH_DONOR,tick=10,reason='reached_supply'))
        self.assertEqual(result['returned']['city'],MARCH_DONOR)
        self.assertGreater(result['received'],0)
        payment=[row for kind,row in observed if kind=='unit_meal_settled' and (
            (row['unit_kind'],row['unit_id']) in {('march',target),('convoy',result['sender'])})]
        self.assertTrue(payment)
        self.assertTrue(all(not row['missing_grain'] for row in payment))
        departure=next(row for kind,row in observed if kind=='road_order')
        self.assertEqual(departure['before']-departure['after'],departure['cargo']+departure['sender_provisions'])

    def test_escort_uses_the_other_lawful_end_if_the_original_donor_changes_owner(self):
        game,target=start('convoy',weather=23)
        offer=find_offer(game,'convoy',target)
        game.command(route_safety.ORDER,route_safety._inputs(offer),game.revision)
        advance(game)
        state=game.state
        [duty]=state.extension[route_safety.POOL]['missions'].values()
        self.assertGreater(duty['received'],0)
        sender=next(row for row in logistics._pool(state)['convoys'] if row['id']==duty['sender'])
        old=sender['journeys'][-1]
        position=winter_travel.work(old['supply'])
        with grain_units.using(state):
            home=state.cities[DONOR]
            refuge=state.cities[FIRST_ORIGIN]
            refuge.roster.officer_ids.extend(home.roster.officer_ids)
            home.roster.officer_ids.clear()
            home.owner='wei'
            state.cities[ORIGIN].owner=OWNER
            civil_staff.synchronize(game,state,checks=False)
            facilities.synchronize(game,state)
            city_development.synchronize(game,state)
            logistics.synchronize(game,state)
            domestic.synchronize(game,state)
            treasures.synchronize(game,state)
            route_safety.reconcile(game,state)
            game.validate(state)
        current=sender['journeys'][-1]
        self.assertEqual(current['quote']['path'],[DONOR,ORIGIN])
        self.assertEqual(position+winter_travel.work(current['supply']),current['quote']['days']*route_safety.WORK)
        advance(game)
        [receipt]=game.state.extension[route_safety.POOL]['history']
        self.assertEqual(receipt['returned']['city'],ORIGIN)
        self.assertEqual(receipt['receiver_end']['city'],DONOR)

    def test_recalled_escort_releases_bookings_after_legal_return(self):
        game,target=start('march',weather=23,version=3051)
        offer=find_offer(game,'march',target)
        game.command(route_safety.ORDER,route_safety._inputs(offer),game.revision)
        clone=Headless(game.catalog,record_journal=False)
        clone.load_save(game.export_save(compact=True),0)
        expected=command_books.remaining(game.state,OWNER)
        def interrupt(candidate):
            state=candidate.state
            state.extension['travel']['marches'][0]['supply']['retreat_requested']=True
            with grain_units.using(state):
                route_safety.reconcile(candidate,state)
            self.assertEqual(expected,command_books.remaining(state,OWNER))
            advance(candidate)

        recorded=[]
        with logistics_strategy.observing(lambda kind,row:recorded.append(kind)):
            interrupt(game)
        interrupt(clone)
        self.assertEqual(game.to_dict(),clone.to_dict())
        self.assertIn('road_cancel',recorded)
        [result]=game.state.extension[route_safety.POOL]['history']
        self.assertEqual(result['received'],0)
        self.assertEqual(result['reason'],'movement_interrupted')
        self.assertEqual(result['returned']['city'],MARCH_DONOR)
        self.assertEqual(result['returned']['officers'],[offer['officer']])
        self.assertGreater(result['reusable_turn'],game.state.turn)
        self.assertFalse(result['returned']['officers'][0] in logistics._eligible(game,game.state,game.state.cities[MARCH_DONOR]))


if __name__=='__main__':
    unittest.main()
