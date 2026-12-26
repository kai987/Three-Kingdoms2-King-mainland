"""Disaster 1.5. The city clock, conserved accounts, access and real campaigns."""
from copy import deepcopy
from unittest.mock import patch

from test_remake_road_disasters import DisasterFixture
from remake import events, march_core, march_preview, road_disasters as rd
from remake import seismic_cascades as cascades, seismic_damage as damage, seismic_recovery as recovery
from remake import treasures
from remake.campaign import digest
from remake.errors import GameError


def reports(state, kind='quake_damage'):
    return [e for e in state.extension['events']['items'] if e['kind'] == kind and e['turn'] == state.turn]


def detail(state, key):
    row, = [e['details'] for e in reports(state) if e['city_ids'] == [key]]
    return row


class EarthquakeDamage(DisasterFixture):
    def start(self, seed=63996, seat='ma_teng', storage=1):
        self.open(seed, cascades.VERSION, faction=seat, public_granary_version=storage)
        return self.session.game.state

    def until(self, turn):
        while self.session.game.state.turn < turn:
            self.advance()
        return self.session.game.state

    def test_map_bands_and_lake_follow_settled_clock_only(self):
        s = self.session
        t = self.start(94730)
        before = s.export_save()
        with patch.object(damage, 'advance', wraps=damage.advance) as settle:
            marker, = s.view()['catalog']['map_earthquakes']
            self.assertEqual(marker['bands'], [[7, 1373, 807], [8, 577, 340], [9, 341, 200]])
            self.assertNotIn('bands', reports(t, 'earthquake')[0]['details'])
            self.assertEqual(s.view()['catalog']['map_earthquakes'], [marker])
            self.assertEqual(settle.call_count, 0)
        self.assertEqual(s.export_save(), before)

        self.start(116863, 'liu_yan')
        self.until(16)
        expected = {'nanguang': 'jiangyang'}
        with patch.object(damage, 'advance', wraps=damage.advance) as settle:
            self.assertEqual(s.view()['catalog']['map_lakes'], expected)
            self.assertEqual(settle.call_count, 0)
            self.advance()
            self.assertEqual(s.view()['catalog']['map_lakes'], expected)
            self.advance()
            self.assertEqual(s.view()['catalog']['map_lakes'], {})
            self.assertEqual(settle.call_count, 2)
        self.reload(True)
        self.assertEqual(s.view()['catalog']['map_lakes'], {})

    def test_unchanged_14_shocks_and_legacy_saves(self):
        s = self.session
        self.open(63996, 5, 'ma_teng', public_granary_version=1)
        old = s.game.state
        self.assertNotIn(cascades.FIELD, old.extension[rd.POOL])
        saved = s.export_save()
        current = self.start()
        self.assertEqual(reports(old, 'earthquake'), reports(current, 'earthquake'))
        self.assertEqual(rd.active(old), rd.active(current))
        self.assertEqual(old.rng.draws, current.rng.draws)
        self.assertEqual(old.cities['wuwei'].grain, current.cities['wuwei'].grain)
        self.assertEqual(old.soldiers['lost']+26, current.soldiers['lost'])
        s.load_save(saved, s.revision)
        self.assertEqual(saved, s.export_save())

    def test_opening_once_even_with_three_blocked_roads_and_repeated_views(self):
        s = self.session
        with patch.object(damage, '_settle', wraps=damage._settle) as settle, \
                patch.object(damage, 'estimate', wraps=damage.estimate) as estimate:
            t = self.start()
            self.assertEqual(len(rd.active(t)), 3)
            city = t.cities['wuwei']
            d = detail(t, city.id)
            self.assertEqual(d['loss'], dict(dead=0, displaced=0, damage=0, wall=5, industry=1,
                                             land=1, governance=2, gold=6, grain=0, reserves=3))
            self.assertEqual(d['staff'], dict(troops=23, injured=4, health=8))
            self.assertEqual((city.grain, city.gold, city.reserves), (26646, 914, 481))
            district = t.extension['city_development']['cities'][city.id]
            self.assertEqual([district[k] for k in ('population','land','industry','governance')],
                             [30100,104,89,66])
            self.assertEqual(sum(t.officers[i].troops for i in (768,770,803,829)), 6476-23)
            self.assertEqual(t.officers[768].health, 95)
            snapshot = s.export_save()
            for _ in range(2):
                rd.settle(s.game, t)
                self.assertEqual(s.view()['catalog']['facilities']['cities'][city.id]['recovery']['wall'], 95)
            self.assertEqual(s.export_save(), snapshot)
            s.game.validate(t)
            self.assertEqual(estimate.call_count, 1)
            self.reload(True)
            self.reload()
            self.assertEqual(estimate.call_count, 3)
            self.assertEqual(settle.call_count, 1)

    def test_enemy_wall_changes_only_defender_snapshot_and_real_repairs(self):
        s = self.session
        for repair in (False, True):
            self.start()
            if repair:
                rev = s.revision
                order = dict(city='wuwei', actor=768)
                s.command('rebuild_city', order, rev)
                self.assertEqual(s.game.state.cities['wuwei'].gold, 794)
                for revision in (rev, s.revision):
                    with self.assertRaises(GameError):
                        s.command('rebuild_city', dict(order, actor=770), revision)
            t = self.until(2)
            game = s.game
            game._start_expanded_battle(t,t.cities['jincheng'],t.cities['wuwei'],[29])
            treasures.synchronize(game,t)
            game.validate(t)
            support = t.battle['extended']['support']
            self.assertEqual(support['768'].get('garrison_spirit',100), 100 if repair else 98)
            self.assertEqual(support['29'].get('garrison_spirit',100), 100)
            self.reload(True)

    def test_wall_only_and_auto_work_do_not_repair_unrelated_damage(self):
        t = self.start()
        key = 'wuwei'
        facility = t.extension['facilities']['cities'][key]
        facility['damage'] = 17
        damage.sites(t)[key]['wall'] = 21
        recovery.rebuild(t, key, 3)
        quote = recovery.quote(t, t.cities[key])
        self.assertEqual((quote['damage'], quote['wall'], quote['repair'], quote['gold']), (0,94,2,80))
        self.assertEqual(quote['after_penalty'], 0)
        t.turn += 3
        recovery.advance(self.session.game, t)
        self.assertEqual((damage.wall_loss(t,key), facility['damage']), (1,14))
        recovery.rebuild(t,key,1)
        self.assertEqual((damage.wall_loss(t,key), facility['damage']), (0,14))

    def test_fire_and_disease_are_conditional_and_not_two_debits(self):
        s = self.session
        for assisted in (True,False):
            t = self.start(24670, 'dong_zhuo')
            key = 'jingzhao'
            self.assertIn('fire', detail(t,key)['causes'])
            self.assertEqual(recovery.sites(t)[key]['waiting'], 500)
            self.assertEqual(damage.sites(t)['fufeng']['dead'], 100)
            if assisted:
                s.command('relieve_city',dict(city=key,actor=96),s.revision)
            t = self.until(2)
            d = detail(t,key)
            self.assertIn('spread',d['causes'])
            self.assertEqual('illness' in d['causes'],not assisted)
            self.assertEqual(d['before']['population']-d['loss']['dead']-d['loss']['displaced'],
                             t.extension['city_development']['cities'][key]['population'])
            self.assertEqual(damage.sites(t)[key]['dead'],d['loss']['dead'])
            self.assertEqual(recovery.sites(t)[key]['displaced'],500+d['loss']['displaced'])
            self.assertEqual(recovery.sites(t)[key]['assisted'],500 if assisted else 0)
            self.reload(True)

    def test_alluvial_and_inland_filters(self):
        t = self.start(25430,'dong_zhuo')
        self.assertIn('liquefaction',detail(t,'hongnong')['causes'])
        self.assertFalse(rd.waterways(t))
        self.reload()
        base = reports(t,'earthquake')[0]['details']
        self.assertFalse(list(cascades.waves(self.session.game.catalog,t.cities,
                                             dict(base,magnitude=80),t.seed,t.turn)))
        t = self.start(94730)
        base = reports(t,'earthquake')[0]['details']
        for change in (dict(magnitude=69),dict(origin=dict(base['origin'],depth=41))):
            self.assertFalse(list(cascades.waves(self.session.game.catalog,t.cities,
                                                 dict(base,**change),t.seed,t.turn)))

    def test_tsunami_blocks_port_and_exploration_until_reopening(self):
        t = self.start(94730)
        game = self.session.game
        key = 'yizhou'
        self.assertFalse(rd.active(t))
        self.assertEqual(reports(t,'earthquake')[0]['details']['towns'],[['yizhou',6]])
        d = detail(t,key)
        self.assertEqual((d['offset']['grain'],d['loss']['grain'],t.cities[key].grain),(99,1499,25402))
        self.assertEqual(detail(t,key)['wave'],2)
        route = 'kuaiji:yizhou:sea'
        extra = 'explore:beihai:yizhou:sea'
        self.assertTrue({route,extra} <= rd.blocked(t))
        self.assertNotIn(route,{r['id'] for r in game._known_routes(t)})
        self.assertIn(route, march_core.state_input(t,t.player)['interrupted'])
        status = [r for r in self.session.view()['catalog']['map_road_status'] if r.get('reason')=='tsunami']
        self.assertEqual(len(status),2)  # do not reveal unexplored services
        self.assertTrue(all(r['reopens']==[190,1,21] and r['paths'] for r in status))
        raw = next(r for r in game.catalog.data['sea_routes'] if r['id']==route)
        notice = march_preview._interruption(t,raw)
        self.assertEqual((notice['reason'],notice['turns']),('tsunami',2))
        self.assertTrue(all(p['mode']=='sea' for p in notice['segments']))
        trip = {'quote':dict(routes=[raw])}
        self.assertTrue(rd.at_stop(t,trip,'kuaiji',key))
        self.assertFalse(rd.at_stop(t,trip,None,key))
        self.reload(True)
        t = self.until(2)
        self.assertEqual(rd.waterways(t)[route],1)
        t = self.until(3)
        self.assertNotIn(route,rd.blocked(t))
        self.assertIn(route,{r['id'] for r in self.session.game._known_routes(t)})
        self.reload()

    def test_tsunami_without_any_local_intensity_vi(self):
        self.start(1086)
        t = self.until(6)
        self.assertEqual(reports(t,'earthquake')[0]['details']['towns'],[])
        d = detail(t,'luzon')
        self.assertEqual((d['causes'],d['degree'],d['wave']),(['tsunami'],0,1))
        self.assertEqual((d['loss']['wall'],d['loss']['grain']),(5,0))
        self.assertIn('yizhou:luzon:sea',rd.blocked(t))
        self.reload(True)

    def test_upstream_before_downstream_and_no_repeat_when_flood_and_debris_overlap(self):
        self.start(116863, 'liu_yan')
        upstream, downstream = 'nanguang', 'jiangyang'
        route = 'nanguang:jiangyang:river'
        t = self.until(16)
        self.assertIn('lake',detail(t,upstream)['causes'])
        self.assertEqual(rd.waterways(t)[route],2)
        self.assertFalse(any(r['city_ids']==[downstream] for r in reports(t)))
        self.assertTrue(any(row.get('reason')=='lake' for row in self.session.view()['catalog']['map_road_status']))
        self.reload(True)
        with patch.object(damage, '_settle',wraps=damage._settle) as charge:
            t = self.until(17)
            self.assertEqual(charge.call_count,1)
            d = detail(t,upstream)
            self.assertEqual(d['causes'],['backwater','debris'])
            self.assertEqual(rd.waterways(t)[route],1)
            self.assertEqual(t.cities[upstream].grain,d['before']['grain']-d['loss']['grain'])
            self.assertGreater(d['loss']['land'],0)
        self.reload()
        t = self.until(18)
        self.assertNotIn(route,rd.blocked(t))
        self.assertEqual(detail(t,downstream)['causes'],['outburst'])
        self.assertEqual(damage.sites(t)[downstream]['dead'],300)
        self.assertEqual(recovery.sites(t)[downstream]['waiting'],700)
        self.reload(True)
        t = self.until(19)
        self.assertIn('illness',detail(t,downstream)['causes'])
        self.reload()

    def test_drainage_branch_without_downstream_damage(self):
        self.start(29965,'liu_yan')
        t = self.until(17)
        self.assertIn('lake',detail(t,'xicheng')['causes'])
        t = self.until(19)
        self.assertEqual(detail(t,'xicheng')['causes'],['drained'])
        self.assertFalse(any(any(r['details']['loss'].values()) for r in reports(t)))
        self.assertFalse(rd.waterways(t))
        self.reload(True)

    def test_actual_month_boundary_passes_its_inundated_cities_to_the_new_clock(self):
        self.start(116863, 'liu_yan')
        t = self.until(15)
        game = self.session.game
        with patch.dict(game.catalog.data['facility_rules'],flood_mountain_chance=100):
            self.advance()
        key = 'nanguang'
        monthly, = [r for r in t.extension['events']['items'] if r['kind']=='city_disaster'
                    and r['turn']==15 and r['city_ids']==[key]]
        self.assertGreater(monthly['details']['grain'],0)
        d = detail(t,key)
        self.assertEqual(d['offset']['monthly'],'flood')
        self.assertIn('lake',d['causes'])
        self.assertTrue(all(d['loss'][k]==0 for k in ('grain','land','industry','gold')))
        self.reload(True)

    def test_no_repeated_staff_scan_or_schedule_roll_in_multi_city_views(self):
        from remake import facilities
        with patch.object(facilities,'_battle_ids',wraps=facilities._battle_ids) as scan:
            # Isolate the two city write phase from the normal facility views.
            self.start(116863,'liu_yan')
            t = self.until(17)
            scan.reset_mock()
            with patch.object(cascades,'collect',wraps=cascades.collect) as collect:
                self.advance()
                self.assertEqual(collect.call_count,1)
                self.assertEqual(len(reports(t)),2)
                self.assertEqual(scan.call_count,1)
                self.session.view()
                self.session.view()
                self.assertEqual(collect.call_count,1)

    def test_monthly_and_simultaneous_overlap_caps_and_zero_stocks(self):
        t = self.start(94730)
        d = detail(t,'yizhou')
        def example(before, **offset):
            return damage.estimate(0,2,{'tsunami'},before,dict(d['offset'],**offset),[])[0]
        b = d['before']
        first = example(b)
        total = d['offset']['grain']+first['grain']
        self.assertEqual(total, (b['grain']+d['offset']['grain'])*8*74//10000)
        self.assertEqual(example(dict(b,grain=b['grain']-first['grain']),grain=total)['grain'],0)
        for key in ('grain','gold','land','industry','damage'):
            self.assertEqual(example(b,monthly='flood')[key],0)
        for key in ('grain','land','reserves'):
            self.assertEqual(example(b,monthly='drought')[key],0)
        self.assertLess(example(b,level=3)['grain'],first['grain'])
        for zero in (0,99):
            before = {k:0 for k in b}
            before.update(population=zero,wall=100,damage=50)
            self.assertFalse(any(example(before).values()))
        self.assertTrue(all(n<=first[k] for k,n in example(dict(b,preparedness=99)).items()))
        self.assertEqual(list(damage._staff([[0,0],[1,1],[10,2]],100,9)),[(0,0),(0,0),(0,1)])

    def test_away_officers_and_prior_casualties_do_not_count_again(self):
        t = self.start()
        game = self.session.game
        city = t.cities['wuwei']
        hit = cascades.Exposure(degree=8,causes={'shaking'})
        original = t.officers[768]
        before = (original.troops,original.health)
        lost = t.soldiers['lost']
        damage._settle(game,t,city.id,hit,damage.sites(t)[city.id],{},dict(waiting=100,damage=3,cutoff=True),'',{768})
        self.assertEqual((original.troops,original.health),before)
        d = reports(t)[-1]['details']
        self.assertEqual(d['staff']['injured'],3)
        self.assertEqual(t.soldiers['lost']-lost,d['loss']['reserves']+d['staff']['troops'])

    def test_invalid_rechecksummed_save_cannot_change_losses_or_close_ports(self):
        s = self.session
        self.start(94730)
        before = s.export_save()
        for field in ('damage','wave','staff','dead','timer','closure','version','extra'):
            with self.subTest(field=field):
                bad = deepcopy(before)
                x = bad['state']['extension']
                d = next(e['details'] for e in x['events']['items'] if e['kind']=='quake_damage')
                pool = x[rd.POOL]
                if field=='damage':
                    d['loss']['gold'] += 1
                elif field=='wave':
                    d['causes'] = ['outburst']
                elif field=='staff':
                    d['staff']['troops'] = True
                elif field=='dead':
                    pool['aftermath']['yizhou']['dead'] += 100
                elif field=='timer':
                    pool['aftermath']['yizhou']['timers']['water'] = 2
                elif field=='closure':
                    pool['waterways'].clear()
                elif field=='version':
                    pool['version'] = 5
                else:
                    d['extra'] = True
                del bad['checksum']
                bad['checksum'] = digest(bad)
                with self.assertRaises(GameError):
                    s.load_save(bad,s.revision)
                self.assertEqual(s.export_save(),before)

    def test_truncated_history_drops_old_reports_but_not_reopening_clock(self):
        t = self.start(94730)
        for _ in range(events.LIMIT):
            events.emit(self.session.game,t,'officer_appeared',audience='world')
        self.reload(True)
        t = self.until(4)
        self.assertFalse(rd.waterways(t))
        self.assertFalse(damage.sites(t)['yizhou']['timers'])
        self.reload()


class FieldDamage(DisasterFixture):
    """Disaster 1.6. Native commands, unedited saves and one strategic clock."""

    def order(self, name, **payload):
        return self.session.command(name, payload, self.session.revision)

    def until(self, turn):
        while self.session.game.state.turn < turn:
            self.advance()
            if self.session.game.state.phase == 'arrivals':
                self.order('arrivals')
        return self.session.game.state

    def blocked(self, convoy=False):
        self.open(116863, 7)
        for origin, officer in [('fuxian',960), ('hanzhong',937)]:
            self.order('transfer',source=origin,target='shujun',officers=[officer],route_mode='land')
        # Start in Wenshan so the 30-day approach reaches the depot on
        # the actual quake tick. Mid-road columns cannot turn at a node.
        self.until(9)
        self.order('transfer', source='shujun', target='wenshan', officers=[924, 960, 937], route_mode='land')
        self.until(13)
        self.send(convoy, 'wenshan', 'zhuti', 924)
        return self.until(16)

    def send(self, convoy, source, target, officer):
        payload = dict(source=source,target=target,officers=[officer],route_mode='land')
        if convoy:
            payload['cargo'] = dict(gold=100,grain=900,reserves=0)
        self.order('dispatch_transport' if convoy else 'transfer', **payload)

    def test_arrival_before_closure_is_not_a_new_departure(self):
        for version in (6,7):
            self.open(1231,version,'dong_zhuo')
            from remake import diplomacy
            # Tianshui now controls part of the Fufeng approach.
            diplomacy.reconcile_treaty(self.session.game.state, 'dong_zhuo', 'ma_teng', duration=10)
            self.order('depart',source='fufeng',target='hanzhong',officers=[41],route_mode='land')
            for turn in range(1,4):
                self.order('end_turn')
                self.order('ai',turn=turn)
                if turn < 3 and self.session.game.state.phase == 'arrivals':
                    self.order('arrivals')
            t = self.session.game.state
            self.assertEqual((t.turn,t.phase),(4,'arrivals'))
            self.assertNotIn('hanzhong',self.session.game._neighbors('fufeng', t))
            self.order('arrivals')
            self.assertEqual(self.session.game.state.phase, 'battle')
            self.reload(True)

    def test_exposure_and_cargo_replay_with_no_second_impact(self):
        from remake import seismic_field as field
        s = self.session
        for convoy in (False, True):
            self.open(32853,7)
            self.until(13)
            self.send(convoy,'hanzhong','zitong',937)
            with patch.object(field,'settle',wraps=field.settle) as settle:
                t = self.until(14)
                rd.settle(s.game,t)
                row, = field.view(s.game,t)['impacts']
                self.assertEqual((row['degree'],row['progress'],row['lost'],t.officers[937].troops),
                                 (6,6250,22,700))
                self.assertEqual(settle.call_count,1)
                self.assertFalse(field.view(s.game,t)['units'][0]['block']['current'])
            if convoy:
                self.assertEqual((row['cargo']['gold'], row['cargo']['grain']), (3,25))
            self.reload(True)
            before = s.export_save()
            for key in ('work','loss','report'):
                bad = deepcopy(before)
                x = bad['state']['extension']
                journey = x['logistics']['convoys'][0]['journeys'][0] if convoy else x['travel']['marches'][0]
                receipt = journey['supply']['quakes'][0]
                if key == 'work':
                    receipt['work'] += 1
                elif key == 'loss':
                    receipt['after']['937'] -= 1
                else:
                    x[rd.POOL]['field']['impacts'][0]['lost'] += 1
                del bad['checksum']
                bad['checksum'] = digest(bad)
                with self.assertRaises(GameError):
                    s.load_save(bad,s.revision)
                self.assertEqual(s.export_save(),before)
            self.assertTrue(next(field.columns(self.until(15)))[2]['supply']['waiting'])
            self.reload()
            arriving = self.until(16)
            if convoy:
                returning, = arriving.extension['logistics']['convoys']
                self.assertTrue(returning['delivery_done'])
                self.assertEqual(returning['target'],'hanzhong')
                self.reload(True)
                arriving = self.until(19)
            self.assertFalse(list(field.columns(arriving)))
            self.reload(True)

    def test_slide_before_and_after_the_same_break(self):
        from remake import seismic_field as field
        # 29 or 39 approach days place the same officer just before or
        # beyond the slide on the 25-day Qianwei road.
        for origin,turn,progress,trapped,lost,days in [('zitong',12,4400,True,318,40),('baxi',10,8400,False,104,64)]:
            self.open(116863,7)
            self.order('transfer',source='shujun',target=origin,officers=[924],route_mode='land')
            self.until(turn)
            self.send(False,origin,'zhuti',924)
            t = self.until(16)
            report = field.view(self.session.game,t)
            unit, = report['units']
            hit, = report['impacts']
            self.assertEqual((unit['progress'],unit['block']['current'],hit['slide'],hit['lost']),
                             (progress,trapped,trapped,lost))
            self.assertFalse(unit['plans'])
            with self.assertRaises(GameError):
                self.order('field_response',kind='march',unit=unit['unit'],action='detour')
            self.reload(True)
            book = next(field.columns(self.until(17)))[2]['supply']
            self.assertEqual(book['route_days'],days)
            self.assertEqual(len(book['quakes']),1)
            self.reload()

    def test_repair_wait_detour_return_and_delivery(self):
        from remake import seismic_field as field
        s = self.session
        for convoy in (False,True):
            t = self.blocked(convoy)
            unit, = field.view(s.game,t)['units']
            self.assertEqual(unit['plans']['detour'],['qianwei','shujun','yuexi','zhuti'])
            self.assertEqual(unit['plans']['retreat'],['qianwei','shujun','wenshan'])
            self.assertEqual(unit['block']['turns'],3)
            save = s.export_save(compact=True)
            original = t.cities['qianwei'].gold
            for action in ('repair','wait','retreat','detour'):
                with self.subTest(convoy=convoy,action=action):
                    s.load_save(save,s.revision)
                    args = dict(kind=unit['kind'],unit=unit['unit'],action=action)
                    self.order('field_response',**args)
                    t = s.game.state
                    self.assertEqual(original-t.cities['qianwei'].gold,120 if action=='repair' else 0)
                    if action == 'repair':
                        self.assertNotIn('nanguang:qianwei:land',rd.blocked(t))
                        self.assertIn('nanguang:zhuti:land',rd.blocked(t))
                        self.assertFalse(field.view(s.game,t)['units'][0]['block']['current'])
                    after = s.export_save()
                    with self.assertRaises(GameError):
                        self.order('field_response',**args)
                    self.assertEqual(after,s.export_save())
                    self.reload(True)
                    if convoy and action in ('detour','wait'):
                        returning, = self.until(25 if action=='detour' else 23).extension['logistics']['convoys']
                        self.assertTrue(returning['delivery_done'])
                        self.assertEqual(returning['target'],'wenshan')
                    end = self.until(33 if convoy else 25)
                    self.assertFalse(list(field.columns(end)))
                    city = 'wenshan' if convoy or action=='retreat' else 'zhuti'
                    self.assertIn(924,end.cities[city].roster.officer_ids)
                    self.reload()

    def test_ai_once_and_no_repeated_migration_projection(self):
        from remake import seismic_field as field
        t = self.blocked()
        g = self.session.game
        before = self.session.export_save(compact=True)
        # Re-evaluate this exact opening as a computer-owned column.
        t.player = 'observer'
        prior = t.cities['qianwei'].gold
        field.assist(g,t)
        field.assist(g,t)
        self.assertEqual(t.cities['qianwei'].gold,prior-120)
        self.assertEqual(len(field.view(g,t)['orders']),1)
        self.session.load_save(before,self.session.revision)
        t = self.until(19)
        self.assertEqual([(m['origin'],m['target'],m['people']) for m in field.view(g,t)['moves']],
                         [('jiangyang','bajun',500),('nanguang','qianwei',400)])
        self.reload(True)
        self.assertEqual(field.view(self.session.game,self.until(20))['moves'],
                         [dict(origin='jiangyang',target='bajun',people=300)])

    def test_both_sides_fire_collapse_and_day_two_once(self):
        # The 190 historical front now draws reinforcements from Chang'an.
        self.check_fire_and_collapse((1_685, 269))

    def test_fire_and_collapse_before_luoyang_reinforcement(self):
        from remake import starting_garrisons
        catalog = self.session.game.catalog
        with patch.dict(starting_garrisons.FRONTS, clear=True), patch.object(
                catalog, 'opening_garrisons', starting_garrisons.resolve(catalog)):
            self.check_fire_and_collapse((2_083, 330))

    def check_fire_and_collapse(self, defenders):
        from remake import battle_experience_v1 as xp, seismic_field as field
        self.open(24670,7,'ma_teng',public_granary_version=1)
        g = self.session.game
        t = g.state
        g._start_expanded_battle(t,t.cities['anding'],t.cities['jingzhao'],[968])
        treasures.synchronize(g,t)
        for day,losses in [(1,(129,defenders[0])),(2,(31,defenders[1]))]:
            if day == 2:
                g._end_tactical_side(t)
                g._end_tactical_side(t)
            before = deepcopy(t.battle)
            field.battle_day(g,t,t.battle)
            self.assertEqual(t.battle,before)
            reports = field.view(g,t)['battles']
            self.assertEqual(len(reports),day)
            hit = reports[-1]
            self.assertEqual((hit['attackers'],hit['defenders']),losses)
            self.assertEqual((hit['fire'],hit['collapse'],hit['aftershock']),(day==1,day==1,day==2))
            journal = t.battle['extended'][xp.FIELD]
            daily = [e for e in journal['events'] if e['day'] == day and e.get('cause') == 'seismic']
            self.assertEqual(len(daily), len({e['target'] for e in daily}))
            self.assertTrue(all(e['kind'] == 'loss' and 'actor' not in e for e in daily))
            replay = xp.Replay(journal)
            for side, expected in zip(xp.SIDES, losses, strict=True):
                self.assertEqual(sum(e['amount'] for e in daily if e['target_before'][0] == side), expected)
                for unit in t.battle[side]:
                    self.assertEqual(xp._count(replay.columns[unit['id']].troops), unit['troops'])
            g.validate(t)
        self.reload(True)
        self.order('retreat',battle_id='battle-1')
        self.order('settle',battle_id='battle-1')
        self.assertEqual(self.session.game.state.settled_battles,['battle-1'])
        self.reload()
