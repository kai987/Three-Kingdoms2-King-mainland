"""Hazard departures, exactly-once arrival losses, exploration and current saves."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'source'))
from remake.campaign import Campaign,Catalog,digest
from remake import civil_staff, domestic, facilities, logistics, march_core, treasures, city_development
from remake.errors import GameError
from remake.route_hazards import evaluate_leg


class HazardMarchTests(unittest.TestCase):
    def catalog(self):
        data=json.loads((ROOT/'game/data/campaigns/217-07.json').read_text())
        data['id']='hazard-march-fixture'
        # Isolate voyage/route losses from unrelated monthly city disasters;
        # monsoons, exploration and special-road hazard draws remain enabled.
        data.setdefault('facility_rules',{})['disasters_enabled']=False
        data['travel_hazards']=dict(
            yinping=dict(from_='yinping'),
            ziwu=dict(rain_months=[7,8,9]),
            monsoon=dict(southwest_months=[5,6,7,8,9],northeast_months=[10,11,12,1,2,3],
                         storm_loss_percent=[80,90]),
            coastal_cities=['hepu','zhuya','yizhou','nanhai','kuaiji','wujun','jiaozhi'])
        data['travel_hazards']['yinping']={'from':'yinping','to':'shujun','time_multiplier':2,
            'survival_numerator':1,'survival_denominator':3}
        data['travel_routes']=[r for r in data['travel_routes'] if r.get('special')!='ziwu']
        data['travel_routes'].append(dict(id='ziwu-fixture',**{'from':'hanzhong','to':'jingzhao'},
            mode='land',terrain='mountain',distance_km=300,land_km=300,sea_km=0,days=20,special='ziwu'))
        if ['hanzhong','jingzhao'] not in data['links']:data['links'].append(['hanzhong','jingzhao'])
        data['exploration_routes']=[dict(id='explore:hepu:yizhou',**{'from':'hepu','to':'yizhou'},
            mode='sea',terrain='sea',distance_km=990,land_km=0,sea_km=990,days=17,exploration=True),
            dict(id='explore:zhuya:yizhou',**{'from':'zhuya','to':'yizhou'},mode='sea',terrain='sea',
                 distance_km=1200,land_km=0,sea_km=1200,days=20,exploration=True)]
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        path=Path(directory.name)/'fixture.json';path.write_text(json.dumps(data,ensure_ascii=False))
        return Catalog(path)

    def game(self,side='wu'):
        game=Campaign(self.catalog());game.command('new',dict(faction=side,seed=2026),0)
        return game

    def empty(self,game,key,owner):
        city=game.state.cities[key]
        for ident in list(city.roster.officer_ids):
            destination=next(c for c in game.state.cities.values() if c.id!=key and c.owner==city.owner
                             and len(c.roster.officer_ids)<game.catalog.rules.city_officer_capacity)
            destination.roster.officer_ids.append(ident)
        city.roster.officer_ids.clear();city.owner=owner
        if key == 'shujun' and owner == 'wei':
            # Wenshan remains Shu territory. This transfer requires passage.
            from remake import diplomacy
            pool = diplomacy._pool(game.state)
            pool['relations']['shu|wei'] = diplomacy.historic_floor(game.state)
            pool['treaties']['shu|wei'] = game.state.turn + 10
        elif key == 'shujun':
            game.state.extension['diplomacy']['treaties'].pop('shu|wei', None)
        # Fixture-only ownership edits must update the independent staff ledger
        # just as a committed capture would, without monthly checks or payroll.
        logistics.synchronize(game, game.state)
        domestic.synchronize(game, game.state)
        civil_staff.synchronize(game,game.state,checks=False)
        treasures.synchronize(game,game.state)
        facilities.synchronize(game,game.state)
        city_development.synchronize(game,game.state)
        game.validate(game.state)
        return city

    def fill(self,game,target):
        """Move actual same-faction people to exercise the real 100-person limit."""
        moved=[];marching=game._march_ids(game.state)
        for city in game.state.cities.values():
            if city.id==target.id or city.owner!=target.owner:continue
            for ident in list(city.roster.officer_ids):
                if ident in marching:continue
                if len(target.roster.officer_ids)==game.catalog.rules.city_officer_capacity:
                    treasures.synchronize(game,game.state)
                    return moved
                city.roster.officer_ids.remove(ident);target.roster.officer_ids.append(ident)
                moved.append((ident,city.id))
        self.fail('Current faction must have enough people for a full-city fixture')

    def set_troops(self,game,ids,amount):
        delta=0
        for ident in ids:
            delta+=amount-game.state.officers[ident].troops
            game.state.officers[ident].troops=amount
        self.assertGreaterEqual(delta,0)
        game.state.soldiers['recruited']+=delta

    def arrive(self,game):
        while game.state.turn<min(row['arrival_turn'] for row in game.state.extension['travel']['marches']):
            game._complete_turn(game.state);game._spawn_eligible(game.state);game._reconcile_factions(game.state)
            game.validate(game.state)
        game.command('arrivals',{},game.revision)

    def test_directional_special_quotes_are_read_only_and_match_fast_view(self):
        game=self.game('wei');before=game.export_save()
        quote=game._travel_path(game.state,'yinping','shujun','wei','special',adjacent=True)
        self.assertIsNotNone(quote)
        self.assertEqual(quote['routes'][0]['days'],quote['routes'][0]['base_days']*2 + 4)  # Four bridges, after the terrain multiplier.
        self.assertIsNone(game._travel_path(game.state,'shujun','yinping','shu','special',adjacent=True))
        ziwu=game._travel_path(game.state,'hanzhong','jingzhao','wei','special')
        self.assertEqual(ziwu['days'],40)
        from remake.march_core import enabled, invoke
        native=enabled()
        # Assert the bounded batch work directly; a wall-clock cutoff changes
        # with shared-runner contention and the size of the authored graph.
        with patch('remake.march_core.invoke',wraps=invoke) as calls, \
             patch.object(game,'_python_travel_view',wraps=game._python_travel_view) as python_views:
            view=game.view()
        self.assertEqual(sum(call.args[0]=='batch' for call in calls.call_args_list),1 if native else 0)
        if native:
            self.assertTrue(python_views.call_args_list)
            self.assertTrue(all(call.args==(None,) for call in python_views.call_args_list),
                            'Native view construction must not repeat Python graph searches')
        self.assertEqual(view['catalog']['travel_quotes']['hanzhong:jingzhao:special'],ziwu)
        self.assertEqual(game.export_save(),before)

    def test_yinping_loss_is_exact_and_is_not_reapplied_while_waiting_full_city(self):
        game=self.game('wei');source=game.state.cities['yinping'];target=self.empty(game,'shujun','wei')
        ids=source.roster.officer_ids[:3];self.set_troops(game,ids,900)
        game.command('transfer',dict(source='yinping',target='shujun',officers=ids,route_mode='special'),game.revision)
        target=game.state.cities['shujun']
        moved=self.fill(game,target)
        self.assertEqual(len(target.roster.officer_ids),100)
        game.validate(game.state);old_lost=game.state.soldiers['lost']
        self.arrive(game)
        self.assertEqual(sum(game.state.officers[i].troops for i in ids),900)
        self.assertEqual(game.state.soldiers['lost']-old_lost,1800)
        row=game.state.extension['travel']['marches'][0]
        self.assertTrue(all(r['applied'] for r in row['risks']))
        saved=game.export_save();copy=Campaign(game.catalog);copy.load_save(saved,0)
        self.assertEqual(copy.to_dict(),game.to_dict())
        previous_turn,previous_month,previous_day=game.state.turn,game.state.month,game.state.day
        game._complete_turn(game.state);game.validate(game.state)
        self.assertEqual(game.state.turn,previous_turn+1)
        self.assertEqual(game.state.day,1 if previous_day==21 else previous_day+10)
        if previous_day!=21:self.assertEqual(game.state.month,previous_month)
        game.command('arrivals',{},game.revision)
        self.assertTrue(any('等待下一旬入城' in note for note in game.state.log))
        self.assertEqual(game.state.soldiers['lost']-old_lost,1800)
        target=game.state.cities['shujun']
        for ident,city in moved[:3]:
            target.roster.officer_ids.remove(ident)
            game.state.cities[city].roster.officer_ids.append(ident)
        game._complete_turn(game.state);game.validate(game.state)
        game.command('arrivals',{},game.revision)
        self.assertFalse(game.state.extension['travel']['marches'])
        self.assertTrue(set(ids)<=set(game.state.cities['shujun'].roster.officer_ids))
        self.assertEqual(game.state.soldiers['lost']-old_lost,1800)

    def test_storm_draws_once_for_complete_multileg_voyage_and_never_in_preview(self):
        game=self.game();data=game.catalog.data
        raw=next(r for r in data['travel_routes'] if r['id']=='hepu:zhuya:sea')
        a=evaluate_leg(data,raw,'hepu','zhuya',7)
        b=evaluate_leg(data,data['exploration_routes'][1],'zhuya','yizhou',7)
        quote=game._quote(['hepu','zhuya','yizhou'],[a,b])
        before=game.state.rng.draws
        template=game._march_risks(quote)
        self.assertEqual(game.state.rng.draws,before)
        self.assertEqual(len(template),1)
        risks=game._march_risks(quote,game.state.rng)
        self.assertEqual(game.state.rng.draws,before+1)
        self.assertEqual(risks[0]['legs'],[0,1])
        self.assertTrue(10<=risks[0]['survival_numerator']<=20)

    def test_published_routes_commit_full_army_losses_on_arrival(self):
        catalog = Catalog(ROOT / 'game/data/campaigns/217-07.json')
        cases = (
            ('wei', 7, 'yinping', 'shujun', 'special', 'depart', None, 10000),
            ('wei', 7, 'hanzhong', 'jingzhao', 'special', 'transfer', None, 15000),
            ('wei', 10, 'hanzhong', 'jingzhao', 'special', 'transfer', None, 24000),
            ('wu', 7, 'hepu', 'zhuya', 'sea', 'depart', 'headwind', 3300),
            ('wei', 7, 'beihai', 'lelang', 'sea', 'depart', 'tailwind', 3300),
        )
        for owner, month, source, target, mode, order, wind, expected in cases:
            with self.subTest(source=source, target=target, month=month):
                game = Campaign(catalog)
                game.command('new', dict(faction=owner, seed=2026), 0)
                while game.state.month != month:
                    game._complete_turn(game.state)
                    game._spawn_eligible(game.state)
                    game._reconcile_factions(game.state)
                # The historical Beihai posting now has one officer. Stage the
                # same three-general loss fixture with two other serving allies.
                home = game.state.cities[source]
                for donor in game.state.cities.values():
                    if donor.id == source or donor.owner != owner:
                        continue
                    for ident in list(donor.roster.officer_ids):
                        if len(home.roster.officer_ids) >= 3:
                            break
                        if ident not in game.state.extension['leaders'].values():
                            donor.roster.officer_ids.remove(ident)
                            home.roster.officer_ids.append(ident)
                ids = home.roster.officer_ids[:3]
                self.assertEqual(len(ids), 3)
                self.set_troops(game, ids, 10000)
                treasures.synchronize(game, game.state)
                domestic.synchronize(game, game.state)
                game.validate(game.state)
                draws = game.state.rng.draws
                game.command(order, dict(source=source, target=target, officers=ids,
                                         route_mode=mode), game.revision)
                row, = game.state.extension['travel']['marches']
                risk, = row['risks']
                hazard = row['quote']['routes'][0]['hazard']
                self.assertEqual(hazard['wind'], wind)
                self.assertEqual(game.state.rng.draws - draws, int(wind is not None))
                if wind:
                    self.assertEqual((hazard['loss_percent_min'], hazard['loss_percent_max']), (80, 90))
                self.assertEqual(30000 * risk['survival_numerator'] // risk['survival_denominator'], expected)
                self.assertFalse(risk['applied'])
                self.assertEqual(sum(game.state.officers[i].troops for i in ids), 30000)
                while game.state.turn < row['arrival_turn']:
                    game._complete_turn(game.state)
                    game._spawn_eligible(game.state)
                    game._reconcile_factions(game.state)
                self.assertEqual(sum(game.state.officers[i].troops for i in ids), 30000)
                lost = game.state.soldiers['lost']
                def destination_garrison(state):
                    city = state.cities[target]
                    return city.reserves + sum(state.officers[i].troops for i in city.roster.officer_ids)
                destination_before = destination_garrison(game.state)
                game.command('arrivals', {}, game.revision)
                self.assertEqual(game.state.soldiers['lost'] - lost, 30000 - expected)
                if order == 'depart':
                    self.assertEqual(sum(game.state.officers[i].troops for i in ids), expected)
                    self.assertEqual(sum(unit['start'] for unit in game.state.battle['attackers']), expected)
                else:
                    self.assertEqual(destination_garrison(game.state), destination_before + expected)

    def test_completed_hazard_applies_before_retreat_from_a_lost_destination(self):
        game = self.game('wei')
        self.empty(game, 'shujun', 'wei')
        ids = game.state.cities['yinping'].roster.officer_ids[:3]
        self.set_troops(game, ids, 10000)
        game.command('transfer', dict(source='yinping', target='shujun', officers=ids,
                                      route_mode='special'), game.revision)
        self.empty(game, 'shujun', 'shu')
        # A pending save from before arrival must still pay the full loss.
        loaded = Campaign(game.catalog)
        loaded.load_save(game.export_save(), 0)
        # The longer itinerary also crosses a monthly payroll. Count only
        # this arrival, independently of other losses during the journey.
        while loaded.state.turn < loaded.state.extension['travel']['marches'][0]['arrival_turn']:
            loaded._complete_turn(loaded.state)
            loaded._spawn_eligible(loaded.state)
            loaded._reconcile_factions(loaded.state)
            loaded.validate(loaded.state)
        lost = loaded.state.soldiers['lost']
        loaded.command('arrivals', {}, loaded.revision)
        self.assertEqual(sum(loaded.state.officers[i].troops for i in ids), 10000)
        self.assertEqual(loaded.state.soldiers['lost'] - lost, 20000)
        self.assertTrue(set(ids).isdisjoint(loaded.state.cities['shujun'].roster.officer_ids))
        march, = loaded.state.extension['travel']['marches']
        outbound = march['history'][0] if march['history'] else march
        self.assertTrue(outbound['risks'][0]['applied'])
        self.assertEqual(outbound['risks'][0]['lost'], 20000)

        weather = lambda: [r['id'] for r in loaded.state.extension['events']['items']
                           if r['kind'] == 'march_weather' and r['city_ids'] == ['yinping', 'shujun']]
        original = weather()
        self.assertEqual(len(original), 1)
        loaded._complete_turn(loaded.state)
        if loaded.state.phase == 'arrivals':
            loaded.command('arrivals', {}, loaded.revision)
        self.assertEqual(weather(), original)
        loaded.validate(loaded.state)

    def test_resolved_hazards_remain_valid_after_waiting_officer_dies(self):
        # Controlled calendar fixture isolates deaths while a full port/city
        # waits; it does not claim a natural multi-year military outcome.
        game=self.game('wei');target=self.empty(game,'shujun','wei')
        source=game.state.cities['yinping']
        # Use the actual current chronology, independent of roster ordering.
        dying=next(i for i in source.roster.officer_ids
            if 217 < (game.catalog.definitions[game.state.officers[i].person_id].death_year or 999) < 220)
        ids=[dying]+[i for i in source.roster.officer_ids if i!=dying][:2]
        self.set_troops(game,ids,900)
        game.command('transfer',dict(source='yinping',target='shujun',officers=ids,route_mode='special'),game.revision)
        target=game.state.cities['shujun']
        target.grain=1_000_000
        self.fill(game,target)
        self.arrive(game)
        self.assertTrue(game.state.extension['travel']['marches'][0]['risks'][0]['applied'])
        while (game.state.year,game.state.month)<(220,1):
            game._complete_turn(game.state);game._spawn_eligible(game.state);game._reconcile_factions(game.state)
            game.validate(game.state)
        self.assertFalse(game.state.officers[ids[0]].alive)
        row=game.state.extension['travel']['marches'][0]
        self.assertNotIn(ids[0],row['officers'])
        self.assertIn(str(ids[0]),row['risks'][0]['after'])
        # JSON object-key order is not state: canonicalizing must not change
        # the casualty allocation tie break or invalidate a genuine save.
        saved=json.loads(json.dumps(game.export_save(),sort_keys=True))
        loaded=Campaign(game.catalog);loaded.load_save(saved,0)
        self.assertEqual(loaded.to_dict(),game.to_dict())

    def test_exploration_reveals_only_after_successful_arrival_and_roundtrips(self):
        game=self.game();source=game.state.cities['hepu'];target=self.empty(game,'yizhou','wu')
        ident=source.roster.officer_ids[0]
        before=game.state.rng.draws
        quote=game._travel_path(game.state,source.id,target.id,'wu','explore')
        self.assertIsNotNone(quote);self.assertEqual(game.state.rng.draws,before)
        game.command('transfer',dict(source=source.id,target=target.id,officers=[ident],route_mode='explore'),game.revision)
        self.assertEqual(game.state.rng.draws,before+1)
        self.assertFalse(game.state.extension['travel']['discovered'])
        self.assertFalse(game.view()['catalog']['discovered_routes'])
        row=game.state.extension['travel']['marches'][0]
        keep=row['risks'][0]['survival_numerator']
        self.arrive(game)
        self.assertEqual(game.state.officers[ident].troops,300*keep//100)
        self.assertEqual(game.state.extension['travel']['discovered'],['explore:hepu:yizhou'])
        self.assertEqual(game.view()['catalog']['discovered_routes'][0]['id'],'explore:hepu:yizhou')
        self.assertIsNone(game._travel_path(game.state,'hepu','yizhou','wu','explore'))
        self.assertIsNotNone(game._travel_path(game.state,'hepu','yizhou','wu','sea'))
        loaded=Campaign(game.catalog);loaded.load_save(game.export_save(),0)
        self.assertEqual(loaded.to_dict(),game.to_dict())

    def test_failed_exploration_does_not_reveal_or_create_empty_battle(self):
        game=self.game();source=game.state.cities['hepu'];ident=source.roster.officer_ids[0]
        old=game.state.officers[ident].troops;game.state.officers[ident].troops=1
        game.state.soldiers['lost']+=old-1
        game.command('depart',dict(source='hepu',target='yizhou',officers=[ident],route_mode='explore'),game.revision)
        self.arrive(game)
        self.assertEqual(game.state.officers[ident].troops,0)
        self.assertIsNone(game.state.battle)
        self.assertFalse(game.state.extension['travel']['marches'])
        self.assertFalse(game.state.extension['travel']['discovered'])
        self.assertTrue(any('带兵全损' in note for note in game.state.log))

    def test_successful_unknown_sea_approach_can_fight_and_settle_enemy_city(self):
        game=self.game();source=game.state.cities['hepu'];ident=source.roster.officer_ids[0]
        game.command('depart',dict(source='hepu',target='yizhou',officers=[ident],route_mode='explore'),game.revision)
        self.assertEqual(game.state.cities['yizhou'].owner,'neutral')
        self.arrive(game)
        self.assertEqual(game.state.phase,'result')
        self.assertEqual(game.state.battle['outcome'],'victory')
        self.assertEqual(game.state.extension['travel']['discovered'],['explore:hepu:yizhou'])
        loaded=Campaign(game.catalog);loaded.load_save(game.export_save(),0)
        self.assertEqual(loaded.to_dict(),game.to_dict())
        game.command('settle',dict(battle_id=game.state.battle['id']),game.revision)
        self.assertEqual(game.state.cities['yizhou'].owner,'wu')
        game.validate(game.state)

    def test_altered_weather_casualties_or_discovery_saves_are_rejected_atomically(self):
        game=self.game();source=game.state.cities['hepu'];target=self.empty(game,'yizhou','wu')
        game.command('transfer',dict(source=source.id,target=target.id,
                     officers=[source.roster.officer_ids[0]],route_mode='explore'),game.revision)
        before=game.to_dict()
        for change in ('weather','ratio','receipt','discovery','date'):
            bad=game.export_save();travel=bad['state']['extension']['travel'];row=travel['marches'][0]
            if change=='weather':row['quote']['routes'][0]['days']+=1
            elif change=='ratio':row['risks'][0]['survival_numerator']=100
            elif change=='receipt':row['risks'][0]['applied']=True
            elif change=='discovery':travel['discovered'].append('not-a-real-coastal-route')
            else:row['departure_month']=4
            bad['checksum']=digest({k:v for k,v in bad.items() if k!='checksum'})
            with self.assertRaises(GameError):game.load_save(bad,game.revision)
            self.assertEqual(game.to_dict(),before)


    def test_restore_batches_active_and_historical_legs_and_rejects_edits(self):
        game = self.game('wu')
        self.empty(game, 'yizhou', 'wu')
        ids = game.state.cities['hepu'].roster.officer_ids[:3]
        self.set_troops(game, ids, 10000)
        game.command('transfer', dict(source='hepu', target='yizhou', officers=ids,
                                      route_mode='explore'), game.revision)
        self.empty(game, 'yizhou', 'wei')
        self.arrive(game)
        saved = game.export_save()
        clone = Campaign(game.catalog)
        native = march_core.enabled()

        with patch.object(march_core, 'invoke', wraps=march_core.invoke) as invoke:
            view = clone.load_save(json.loads(json.dumps(saved)), 0)
            clone.validate(clone.state)
        batches = [call for call in invoke.call_args_list if call.args[0] == 'restore_route_legs']
        self.assertEqual(len(batches), int(native))
        if native:
            self.assertGreaterEqual(len(batches[0].kwargs['checks']), 2)
        self.assertEqual(clone.export_save(), saved)
        self.assertEqual(clone.state.rng, game.state.rng)

        with march_core.using_backend('python'), patch.object(march_core, 'invoke') as invoke:
            reference = Campaign(game.catalog)
            self.assertEqual(reference.load_save(saved, 0), view)
            self.assertEqual(reference.export_save(), saved)
            self.assertEqual(reference.state.rng, clone.state.rng)
            invoke.assert_not_called()

        revision = clone.revision
        before_rng = deepcopy(clone.state.rng)
        for field, value in (('days', 9999), ('id', 'absent-historical-route')):
            with self.subTest(field=field):
                changed = deepcopy(saved)
                march, = changed['state']['extension']['travel']['marches']
                march['history'][0]['quote']['routes'][0][field] = value
                changed['checksum'] = digest({k: v for k, v in changed.items() if k != 'checksum'})
                with self.assertRaises(GameError):
                    clone.load_save(changed, revision)
                self.assertEqual(clone.revision, revision)
                self.assertEqual(clone.state.rng, before_rng)
                self.assertEqual(clone.export_save(), saved)

    def test_restore_with_older_native_library_keeps_scalar_checks(self):
        if not march_core.enabled():
            self.skipTest('Native fallback is exercised by the Rust regression job')
        game = self.game()
        self.empty(game, 'yizhou', 'wu')
        ident = game.state.cities['hepu'].roster.officer_ids[0]
        game.command('transfer', dict(source='hepu', target='yizhou', officers=[ident],
                                      route_mode='explore'), game.revision)
        saved = game.export_save()
        operations = []
        original = march_core.invoke

        def older_native(operation, **payload):
            operations.append(operation)
            if operation == 'restore_route_legs':
                raise ValueError('Unknown march operation')
            return original(operation, **payload)

        with patch.object(march_core, 'invoke', side_effect=older_native):
            clone = Campaign(game.catalog)
            clone.load_save(saved, 0)
        self.assertEqual(operations.count('restore_route_legs'), 1)
        self.assertIn('allowed', operations)
        self.assertIn('evaluate_leg', operations)
        self.assertEqual(clone.export_save(), saved)
        self.assertEqual(clone.state.rng, game.state.rng)



if __name__=='__main__':unittest.main()
