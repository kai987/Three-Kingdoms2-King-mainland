"""Real ten-day clock, regional masks, paired movement and tactical grants."""
from copy import deepcopy
from unittest.mock import patch

from test_remake_road_disasters import DisasterFixture
from remake import city_economy, regional_hazards as hazards, road_disasters as roads
from remake import seismic_field, treasures
from remake.campaign import digest
from remake.errors import GameError


class Regional(DisasterFixture):
    def at(self, turn):
        while self.session.game.state.turn < turn:
            self.advance()
            if self.session.game.state.phase == 'arrivals':
                self.order('arrivals')
        return self.session.game.state

    def order(self, kind, **payload):
        s = self.session
        return s.command(kind,payload,s.revision)

    def test_once_across_views_and_calendar_replay(self):
        for seat in ('liu_yan','observer'):
            with patch.object(hazards,'advance',wraps=hazards.advance) as advance:
                self.open(1,8,seat)
                t = self.at(5)
                s = self.session
                before = s.export_save()
                roads.settle(s.game,t)
                for _ in range(2):
                    report = s.view()['catalog']['map_regional']
                    city = report['cities']['jingzhao']
                    self.assertEqual(city['hits'],{'dust':2,'snow':1})
                    self.assertEqual((city['crop'],city['delay'],city['battle']),(1,2,[2,2]))
                self.assertEqual(advance.call_count,5)
                self.assertEqual(before,s.export_save())
            self.reload(True)

    def test_regional_ownership_and_geography(self):
        self.open(2,8,'shi_xie')
        t = self.at(20)
        water = hazards.current(t)
        self.assertEqual(water['jiaozhi']['typhoon'],3)
        self.assertEqual(water['cangwu']['typhoon'],2)
        self.assertNotIn('typhoon',water.get('jingzhao',{}))
        self.assertEqual(hazards.view(t)['cities']['jiaozhi']['sea'],6)
        self.assertEqual(hazards.view(t)['cities']['jiaozhi']['delay'],3)
        # No ownership or roster data in the weather generator.
        prior = deepcopy(t)
        prior.cities['jiaozhi'].owner = 'neutral'
        self.assertEqual(hazards.events(self.session.game.catalog,prior,hazards.empty(),
                                       (190,7,11),20,set(t.cities))['jiaozhi'],water['jiaozhi'])
        self.reload(True)

    def test_autumn_dry_ground_and_single_harvest_cap(self):
        self.open(62,8)
        t = self.session.game.state
        data = hazards.empty()
        active = set(t.cities)
        def sample():
            return hazards.events(self.session.game.catalog,t,data,(190,10,1),28,active)
        self.assertEqual(sample()['dunhuang']['dust'],1)
        data['habitat']['25'] = {'drought':['dunhuang']}
        self.assertEqual(sample()['dunhuang']['dust'],2)
        data['habitat'] = {'22':{'drought':['dunhuang']}}
        self.assertEqual(sample()['dunhuang']['dust'],1)
        with patch.object(hazards,'events',return_value={'liang':dict(hail=3,locust=3)}):
            for day,loss in ((1,24),(11,30)):
                hazards.step(self.session.game.catalog,t,data,(190,10,day),28+day//10,active,{})
                self.assertEqual(data['crop'],{'liang':loss})

    def test_crowding_and_receding_water(self):
        pressure = hazards.pressure
        self.assertEqual(pressure(6,True,True,True,True),0)
        self.assertGreater(pressure(2,False,True,False,True),pressure(2,False,False,False,True))
        for n in range(hazards.WATCH):
            self.assertLess(pressure(n,True,True,False,True),hazards.SWARM)
        self.assertGreaterEqual(pressure(6,True,False,False,True),hazards.SWARM)
        self.assertEqual(pressure(10,True,False,False,True),0)
        self.open(1,8)
        t = self.at(12)
        self.assertTrue(hazards.view(t)['cities']['liang']['watch'])
        self.assertNotIn('locust',hazards.current(t).get('liang',{}))
        self.reload(True)
        t = self.at(13)
        self.assertEqual(hazards.current(t)['liang']['locust'],1)
        self.assertEqual(hazards.pool(t)['crop']['liang'],8)
        self.assertNotIn('liang',hazards.pool(self.at(14))['density'])
        self.reload()

    def test_one_real_monthly_debit_and_reset(self):
        samples = []
        for version in (7,8):
            self.open(1,version,'dong_zhuo')
            t = self.at(6)
            g = self.session.game
            income = city_economy.monthly_income(g,'jingzhao',t)['grain']
            old = t.cities['jingzhao'].grain
            t = self.at(7)
            samples.append((income,old,t.cities['jingzhao'].grain))
            if version == 8:
                self.assertEqual(hazards.pool(t)['crop']['jingzhao'],10)
                self.assertEqual(hazards.crop_percent(t,'jingzhao',(190,5)),0)
                self.reload(True)
        (a,old,full),(b,prior,reduced) = samples
        self.assertEqual(old,prior)
        self.assertEqual(b,a*99//100)
        self.assertEqual(full-reduced,a-b)

    def test_march_and_convoy_wait_days_still_cost_food(self):
        for order in ('transfer','dispatch_transport'):
            for version,expected in ((7,10),(8,7)):
                self.open(1,version)
                cargo = dict(cargo=dict(gold=100,grain=900,reserves=100)) if order=='dispatch_transport' else {}
                self.order(order,source='hanzhong',target='zitong',officers=[937],route_mode='land',**cargo)
                if version==8:
                    unit, = seismic_field.view(self.session.game,self.session.game.state)['units']
                    self.assertEqual(unit['delay'],3)
                book = next(seismic_field.columns(self.at(2)))[-1]['supply']
                self.assertEqual((book['elapsed_days'],book['route_days']),(10,expected))
                self.assertGreater(book['consumed'],0)
                self.reload(True)
                self.assertFalse(any(seismic_field.columns(self.at(11))))
                self.reload()

    def test_real_ai_turns_through_battle_arrival(self):
        self.open(1,8)
        self.order('transfer',source='hanzhong',target='zitong',officers=[937],route_mode='land')
        for turn in (1,2):
            self.order('end_turn')
            self.order('ai',turn=turn)
            state = self.session.game.state
            self.assertEqual(state.completed_ai_turns,list(range(1,turn+1)))
            if turn == 1:
                book, = [j['supply'] for _,unit,j in seismic_field.columns(state) if 937 in unit['officers']]
                self.assertEqual((book['elapsed_days'],book['route_days']),(10,7))
            self.order('arrivals')
            self.reload(True)
        self.assertEqual(self.session.game.state.phase,'battle')

    def test_sea_delay_is_not_restarted_each_day(self):
        self.open(2,8,'shi_xie')
        self.at(20)
        self.order('transfer',source='jiaozhi',target='rinan',officers=[340],route_mode='sea')
        for turn,expected in ((21,4),(22,14)):
            book = next(seismic_field.columns(self.at(turn)))[-1]['supply']
            self.assertEqual(book['route_days'],expected)
            self.reload(True)

    def test_opening_and_daily_grants_both_sides(self):
        for version,expected in ((7,(24,42)),(8,(22,40))):
            self.open(1,version,'ma_teng')
            t = self.at(5)
            g = self.session.game
            g._start_expanded_battle(t,t.cities['anding'],t.cities['jingzhao'],[968])
            treasures.synchronize(g,t)
            g.validate(t)
            self.assertEqual(tuple(t.battle['extended']['tactical']['points'].values()),expected)
            if version == 8:
                self.assertIn('沙塵暴',t.battle['log'][1])
                self.assertEqual([hazards.penalty(hazards.current(t)['jingzhao'],n) for n in (1,2,3)],[2,2,0])
            for day in (2,3):
                points = t.battle['extended']['tactical']['points']
                points.update(attackers=0,defenders=0)
                for _ in range(2):
                    g._end_tactical_side(t)
                self.assertEqual(tuple(points.values()),expected if day==2 else (24,42))
            g.validate(t)
            self.reload(True)
            self.order('retreat',battle_id='battle-1')
            self.order('settle',battle_id='battle-1')
            self.assertEqual(self.session.game.state.settled_battles,['battle-1'])
            self.reload()

    def test_winter_options_and_save_replay(self):
        self.open(1,8,weather_rules_version=23)
        t = self.session.game.state
        for v in hazards.view(t)['cities'].values():
            if v['hits'].keys() <= {'snow','cold'}:
                self.assertEqual(v['delay'],0)
        self.order('transfer',source='hanzhong',target='zitong',officers=[937],route_mode='land')
        self.at(3)
        self.reload(True)
        self.at(29)
        self.reload()
        self.assertLessEqual(len(hazards.pool(self.at(37))['history']),1)
        self.reload(True)

    def test_changed_reports_rejected_atomically(self):
        self.open(1,8)
        self.at(26)
        s = self.session
        before = s.export_save()
        for key in ('history','density','crop','habitat'):
            altered = deepcopy(before)
            data = altered['state']['extension']['road_disasters']['regional']
            if key=='history':
                data[key][-1]['hits']['jiuquan'] = {'typhoon':3}
            else:
                self.assertTrue(data[key])
                data[key].clear()
            del altered['checksum']
            altered['checksum'] = digest(altered)
            with self.assertRaises(GameError):
                s.load_save(altered,s.revision)
            self.assertEqual(s.export_save(),before)
        self.reload(True)
