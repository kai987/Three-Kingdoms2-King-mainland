"""Full-world rules 19. Historical dates exercise synthetic, reproducible games."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import canals, coastal_passage, diplomacy, linked_weather, refugees, regional_hazards
from remake import events, road_disasters, seismic_belts, seismic_recovery, world_sites
from remake.errors import GameError
from remake.session import CampaignSession
from campaign_fixtures import CompiledRoadSession

ROOT = Path(__file__).resolve().parents[1]


def start(seat='observer', seed=228, year='208-10', world=True, version=19, *, session_type=CampaignSession):
    session = session_type([ROOT/'game/data/campaigns'/(year+'.json')], record_journal=False)
    session.command('new', dict(faction=seat, seed=seed, full_world=world, disaster_rules_version=version), 0)
    return session


def reload_game(test, session):
    save = session.export_save(compact=True)
    session.load_save(save, session.revision)
    test.assertEqual(save, session.export_save(compact=True))


class Households(TestCase):
    def test_non_round_population_and_gold_are_paid_only_once(self):
        s = start('wu')
        state = s.game.state
        city = state.cities['kuaiji']
        before = seismic_recovery._population(state, city.id)['population']
        people = refugees.share(before,137,state)
        self.assertEqual(people,941)
        self.assertEqual(refugees.share(before,137),900)
        refugees.displace(state,city.id,'weather',people)
        order = dict(city=city.id, actor=133)
        gold, grain = city.gold, city.grain
        plan = seismic_recovery.quote(state,city)
        self.assertEqual((plan['grain'],plan['relief_gold']),(677,7))
        city.gold = 6
        save = s.export_save(compact=True)
        with self.assertRaises(GameError):
            s.command('relieve_city',order,s.revision)
        self.assertEqual(s.export_save(compact=True),save)
        city.gold = gold
        revision = s.revision
        s.command('relieve_city',order,revision)
        with self.assertRaises(GameError):
            s.command('relieve_city',order,revision)
        reload_game(self,s)
        state = s.game.state
        remaining = seismic_recovery.sites(state)[city.id]['waiting']
        paid = state.cities[city.id]
        self.assertEqual((gold-paid.gold,grain-paid.grain,remaining),(7,677,264))
        self.assertEqual(seismic_recovery._population(state,city.id)['population']+remaining,before)

    def test_proposal_and_replay_agree_on_quake_cost(self):
        s = start('ma_teng',63996,'190-01',False)
        item = next(r for r in s.view()['catalog']['disaster_advice']['items']
                    if r['city']=='wuwei' and r['kind']=='relieve_city')
        self.assertEqual((item['waiting'],item['grain'],item['gold']),(268,268,3))
        s.command(item['kind'],item['payload'],s.revision)
        reload_game(self,s)
        self.assertEqual(seismic_recovery.sites(s.game.state)['wuwei']['assisted'],268)

    def test_all_canal_instalments_and_legacy(self):
        for key, work in canals.WORKS.items():
            total = sum(gold for rows in canals._BILLS.values() for name,city,gold in rows if name==key)
            self.assertEqual(total,work.gold,key)
        s = start(version=18)
        self.assertNotIn('canal_paid',s.game.state.extension[road_disasters.POOL])
        self.assertNotIn('canal_paid',s.view()['catalog'])
        reload_game(self,s)

    def test_completed_period_only_and_never_negative(self):
        s = start()
        state = s.game.state
        state.year,state.month,state.day,state.turn = 202,1,11,2
        cities = [state.cities[k] for k in ('chenliu','liang')]
        for city in cities:
            city.owner = 'wei'
        cities[0].gold,cities[1].gold=1,100
        book = {}
        canals.settle(s.game,state,book)
        self.assertEqual((cities[0].gold,cities[1].gold),(0,93))
        self.assertEqual(book,{'sui':{'chenliu':1,'liang':7}})
        canals.validate(state,book)
        book['sui']['liang']+=1
        with self.assertRaises(ValueError):
            canals.validate(state,book)
        s = start()
        with patch.object(canals,'settle',wraps=canals.settle) as pay:
            s.command('observe_turn',{},s.revision)
            road_disasters.settle(s.game,s.game.state)
            s.view()
            self.assertEqual(pay.call_count,1)


class SeasonalWeather(TestCase):
    def test_kyushu_shock_and_v18_isolation(self):
        s = start(seed=1164)
        markers=s.view()['catalog']['map_earthquakes']
        self.assertTrue(any('kyushu' in q['event'] for q in markers))
        # Fumi now starts at 4,600 residents, not the earlier generic 5,400.
        # Intensity VI, preparedness 40: floor(4600 * 20 * 74 / 1,000,000).
        district = seismic_recovery._population(s.game.state, 'fumi')
        self.assertEqual(district['baseline']['population'], 4600)
        site = seismic_recovery.sites(s.game.state)['fumi']
        self.assertEqual((site['waiting'], site['displaced'], district['population']), (6, 6, 4594))
        reload_game(self,s)
        s.command('observe_turn',{},s.revision)
        reload_game(self,s)
        for version,world in ((18,True),(19,False)):
            old = start(seed=1164,version=version,world=world)
            self.assertFalse(any('kyushu' in q['event'] for q in old.view()['catalog']['map_earthquakes']))

    def test_each_world_belt_can_be_saved_at_the_scenario_opening(self):
        # Choose real first-slot shocks so that adding another belt requires
        # a reproducible event, not just a nonzero calendar frequency.
        seeds = dict(tianshan=38, java=301, sunda=342, kyushu=392, nankai=646,
                     sagaing=907, himalaya=1842, kinki=2354)
        self.assertEqual(set(seeds), {belt.key for belt in seismic_belts.WORLD_BELTS})
        s = CampaignSession([ROOT/'game/data/campaigns/208-10.json'], record_journal=False)
        for belt, seed in seeds.items():
            with self.subTest(belt=belt):
                s.command('new', dict(faction='observer', seed=seed, full_world=True,
                                      disaster_rules_version=19), s.revision)
                rows = s.game.state.extension['events']['items']
                self.assertEqual(sum(r['kind'] == 'earthquake' and r['details']['event'] == 'belt-208-' + belt
                                     for r in rows), 1)
                reload_game(self, s)

    def test_chibi_turn_62_validates_both_hemispheres(self):
        # Exercise just the disaster phase here. Full observer replay starts
        # from October 208 in the standalone acceptance script.
        s = start(seed=2026)
        state = s.game.state
        state.year, state.month, state.day = road_disasters.date_at(state, 62)
        state.turn = 62
        state.extension[road_disasters.POOL]['settled_turn'] = 61
        self.assertEqual((state.year, state.month, state.day), (210, 6, 11))
        with patch.object(road_disasters, '_impacts', wraps=road_disasters._impacts) as impacts:
            road_disasters.settle(s.game, state)
            road_disasters.settle(s.game, state)
            events.validate(s.game, state)
            self.assertEqual(impacts.call_count, 1)
        reports = [r['details'] for r in state.extension['events']['items']
                   if r['kind'] == 'earthquake' and r['turn'] == 62]
        self.assertCountEqual([(d['event'], d['origin']['lat']) for d in reports],
                              [('belt-210-fenwei', 3931), ('belt-210-sunda', -765)])

    def test_southern_latitude_survives_turn_commit_and_reload(self):
        # Deterministic October 208 world calendars. Sunda also has an aftershock.
        for seed, belt, latitudes in ((378, 'sunda', [-554, -556]), (2651, 'java', [-660])):
            with self.subTest(belt=belt):
                s = start(seed=seed)
                for turn, latitude in enumerate(latitudes, start=2):
                    revision = s.revision
                    s.command('observe_turn', {}, revision)
                    self.assertEqual((s.game.state.turn, s.revision), (turn, revision + 1))
                    rows = [r for r in s.game.state.extension['events']['items']
                            if r['kind'] == 'earthquake' and r['turn'] == turn
                            and r['details']['event'].startswith('belt-208-' + belt)]
                    report, = rows
                    self.assertEqual(report['details']['origin']['lat'], latitude)
                    self.assertEqual('aftershock' in report['details'], turn == 3)
                    snapshot = s.export_save(compact=True)
                    road_disasters.settle(s.game, s.game.state)
                    s.view()
                    self.assertEqual(s.export_save(compact=True), snapshot)
                    with self.assertRaises(GameError):
                        s.command('observe_turn', {}, revision)
                    reload_game(self, s)
                    self.assertEqual(s.export_save(compact=True), snapshot)

    def test_southern_latitude_does_not_relax_other_event_fields(self):
        from remake.campaign import digest

        s = start(seed=378)
        s.command('observe_turn', {}, s.revision)
        original = s.export_save()
        revision = s.revision
        for key, value in (('lat', -555), ('lat', -9001), ('lat', -554.0), ('lat', True),
                           ('depth', -14), ('lon', -1), ('major', -1)):
            with self.subTest(key=key, value=value):
                save = deepcopy(original)
                rows = save['state']['extension']['events']['items']
                report, = [r for r in rows if r['kind'] == 'earthquake'
                           and r['details']['event'] == 'belt-208-sunda']
                report['details']['origin'][key] = value
                del save['checksum']
                save['checksum'] = digest(save)
                with self.assertRaises(GameError):
                    s.load_save(save, revision)
                self.assertEqual(s.revision, revision)
                self.assertEqual(s.export_save(), original)

    def test_dry_intervals_and_opposite_monsoon_seasons(self):
        self.assertEqual(world_sites.SITES.keys() | {'zhouhu', 'ujjain', 'paithan','vijayapuri','sogd','kangju','dayuan','merv','khwarazm'},
                         linked_weather.CLIMATE.keys())
        s = start()
        t = s.game.state
        cities={'tamralipti','mathura','madurai','anuradhapura'}
        def hazards(month, rainfall):
            data = regional_hazards.empty()
            hits={}
            def draw(stream, key, *, limit):
                return 2 if stream=='rain-band' else rainfall
            for i in range(3):
                hits={}
                linked_weather.water(s.game.catalog,data,(210,month,1+10*i),i+1,cities,hits,draw,regional=True)
                data['history'].append(dict(turn=i+1,hits=hits))
            return data['history']
        for month, wet in ((7,{'tamralipti','mathura'}),(11,{'madurai','anuradhapura'})):
            first,second,last=hazards(month,17)
            self.assertEqual(set(first['hits']),wet)
            self.assertFalse(second['hits'] or last['hits'])
            first,second,last=hazards(month,800)
            self.assertFalse(first['hits'] or second['hits'])
            self.assertEqual(set(last['hits']),cities-wet)
            self.assertTrue(all('drought' in v for v in last['hits'].values()))
        for month in (1,5,8,12):
            hits=regional_hazards.events(s.game.catalog,t,regional_hazards.empty(),(210,month,1),2,cities)
            self.assertFalse(any('snow' in r or 'frost' in r for r in hits.values()))


class CoastalTravel(TestCase):
    def test_real_orders_save_raid_rest_and_depart_again(self):
        # The day-19 coastal receipts were recorded on the compiled sea lanes.
        s = start(session_type=CompiledRoadSession)
        s.command('observer_control',dict(faction='wu'),s.revision)
        state = s.game.state
        actor = next(i for i in state.cities['xindu'].roster.officer_ids if state.officers[i].troops)
        s.command('depart',dict(source='xindu',target='hepu',officers=[actor],route_mode='sea'),s.revision)
        s.command('observer_control',dict(faction='observer'),s.revision)
        for turn in range(2,5):
            s.command('observe_turn',{},s.revision)
            reload_game(self,s)
            t = s.game.state
            self.assertEqual(t.turn,turn)
            march=next(x for x in t.extension['travel']['marches'] if x['source']=='xindu' and actor in x['officers'])
            book=march['supply']
            if turn == 3:
                call, = (r for r in book['refills'] if r['kind']=='coast')
                self.assertEqual((call['source'],call['grain'],book['route_days']),('kuaiji',30,19))
                self.assertEqual(book['periods'][1]['days'][call['tick']%10][2],0)
        raid, = book['coastal_raids']
        self.assertEqual((raid['coast'],raid['lost'],t.officers[actor].troops),('gaoliang',8,391))
        copy = deepcopy(t)
        found = next(x for x in copy.extension['travel']['marches'] if x['id']==march['id'])
        found['supply']['coastal_raids'][0]['coast']='luoyang'
        with self.assertRaises(ValueError):
            s.game._validate_travel(copy)

    def test_convoy_call_does_not_create_trade_goods(self):
        # The day-19 coastal receipts were recorded on the compiled sea lanes.
        s = start(session_type=CompiledRoadSession)
        s.command('observer_control',dict(faction='gongsun'),s.revision)
        s.command('set_logistics',dict(city='liaodong',policy={'allow_sea':True}),s.revision)
        s.command('dispatch_transport',dict(source='liaodong',target='daifang',officers=[173],
            route_mode='sea',cargo=dict(grain=100,gold=0,reserves=0)),s.revision)
        s.command('observer_control',dict(faction='observer'),s.revision)
        for _ in range(2):
            s.command('observe_turn',{},s.revision)
        reload_game(self,s)
        row = next(x for x in s.game.state.extension['logistics']['convoys'] if x['source']=='liaodong')
        book = row['journeys'][-1]['supply']
        call, = (r for r in book['refills'] if r['kind']=='coast')
        self.assertEqual((call['source'],book['route_days']),('lelang',19))
        self.assertGreater(call['grain'],0)
        self.assertLessEqual(row['cargo']['grain'],100)
        self.assertFalse(book.get('coastal_raids'))

    def test_survey_cached_but_ownership_and_war_are_live(self):
        s=start('wu')
        g,t=s.game,s.game.state
        q=g._travel_path(t,'kuaiji','jiaozhi','wu','sea',adjacent=True)
        with patch.object(coastal_passage,'survey',wraps=coastal_passage.survey) as survey:
            first = list(coastal_passage.crossing_points(g.catalog,q))
            self.assertEqual(first,list(coastal_passage.crossing_points(g.catalog,q)))
            self.assertLessEqual(survey.call_count,1)
        unit=dict(owner='wu',id=1,officers=[133],source='kuaiji',target='jiaozhi',quote=q)
        coast = t.cities['nanhai']
        at = next(at for at,key in first if key==coast.id)
        def pass_coast():
            unit['supply']=dict(clock_tick=10,start_tick=0,winter=dict(work=at),
                loaded=500,remaining=0,received=0,route_days=0,refills=[],closed_tick=None)
            coastal_passage.arrive(g,t,unit,unit,[133],529,at-1,10)
            return unit['supply']
        self.assertEqual(pass_coast()['refills'],[])
        self.assertEqual(t.officers[133].troops,429)
        unit.update(kind='attack',status='outbound')
        t.extension['travel']['marches'].append(unit)
        self.assertEqual(pass_coast()['coastal_raids'][0]['lost'],9)
        diplomacy.reconcile_treaty(t,'wu',coast.owner,duration=4)
        gold,grain=coast.gold,coast.grain
        got=pass_coast()['refills'][0]['grain']
        self.assertEqual((coast.gold,coast.grain),(gold,grain-got))
        t.extension['road_disasters']['aftermath'][coast.id]={'timers':{'port':2}}
        self.assertEqual(pass_coast()['refills'],[])
        t.extension['road_disasters']['aftermath'].pop(coast.id)
        self.assertTrue(pass_coast()['refills'])
        coast.owner='neutral'
        self.assertEqual(pass_coast()['refills'],[])
