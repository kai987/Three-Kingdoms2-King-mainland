"""Opt-in world, real strategic routes and seasonal flood settlement."""
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from remake import epidemics, grain_units, refugees, road_disasters, world_campaign
from remake.errors import GameError
from remake.session import CampaignSession
from remake.strategic_ai import StrategicAI
from test_remake_historical_disasters import campaign
from test_remake_refugees import people

ROOT = Path(__file__).resolve().parents[1]


class WorldRoadDisasters(TestCase):
    def setUp(self):
        self.session = CampaignSession([ROOT/'game/data/campaigns/190-01.json'], record_journal=False)

    def test_world_geometry_preserves_mainland_ids_and_matches_every_drawn_leg(self):
        import re
        from remake import march_preview

        base = road_disasters.catalog_index(self.session.game.catalog)
        pack = self.session.view()['catalog']['world_pack']
        self.session.command('new', dict(faction='shi_xie', full_world=True, seed=2026,
                                         disaster_rules_version=18), 0)
        index = road_disasters.catalog_index(self.session.game.catalog)
        self.assertIsNot(base, index)
        for mapping, expanded in zip(base, index):
            for key, value in mapping.items():
                self.assertEqual(expanded[key], value, key)
        dated=pack['stations']['liuzhong']['roads']
        routes = [dated.get(r['id'],r) for r in pack['regional_roads']] + pack['sea_routes']
        self.assertEqual(len(routes), len(world_campaign.ROUTES))
        for leg in routes:
            with self.subTest(route=leg['id']):
                a, b = leg['from'], leg['to']
                self.assertNotIn(leg['id'], base.sections)
                self.assertEqual(road_disasters.endpoints(leg['id']), (a, b))
                parts, forward = march_preview.route_parts(leg, a, b)
                self.assertTrue(forward)
                self.assertEqual(march_preview.route_parts(leg, b, a), (parts, False))
                self.assertEqual([part['mode'] for part in parts], [row['mode'] for row in leg['draw']])
                for part, draw in zip(parts, leg['draw']):
                    self.assertEqual([float(x) for x in re.split('[ML ]', part['d'])[1:]],
                                     [x for point in draw['points'] for x in point])
                self.assertEqual([index.curves[p] for p in index.sections[leg['id']]],
                                 [part['d'] for part in parts if part['mode'] == 'land'])
        self.assertIs(road_disasters.road_index(), base)

    def test_world_earthquake_settles_once_reloads_and_reopens(self):
        from remake import march_preview, seismic_field

        s = self.session
        s.command('new', dict(faction='observer', full_world=True, seed=2278, disaster_rules_version=18), 0)
        key = 'lelang:gaya:land'
        with patch.object(road_disasters, '_lines', wraps=road_disasters._lines) as lines:
            view = s.command('observe_turn', {}, s.revision)
            self.assertEqual(lines.call_count, 1)
            save = s.export_save(compact=True)
            road_disasters.settle(s.game, s.game.state)
            s.view()
            self.assertEqual(s.export_save(compact=True), save)
            self.assertEqual(lines.call_count, 1)
        s.load_save(save, s.revision)
        state, catalog = s.game.state, s.game.catalog
        self.assertEqual(state.turn, 2)
        self.assertEqual(road_disasters.blocked(state), {key,'saro:gaya:land','mokji:gaya:land'})
        piece, = road_disasters.catalog_index(catalog).sections[key]
        self.assertEqual(seismic_field.breaks(key, 'lelang'), {piece: (5000, 1000)})
        markers = {row['id']:row for row in view['catalog']['map_road_status'] if row.get('reason') == 'earthquake'}
        self.assertEqual(len(markers),3)
        marker = markers['quake-'+piece]
        self.assertEqual((marker['id'], marker['reopens']), ('quake-' + piece, [190, 1, 21]))
        interruption = march_preview._interruption(state, catalog.disaster_land_routes[key])
        self.assertEqual([p['d'] for p in interruption['segments']], marker['paths'])
        result = s.command('observe_turn', {}, s.revision)
        self.assertEqual(road_disasters.blocked(s.game.state), {'saro:gaya:land'})
        self.assertNotIn(marker['id'], [r['id'] for r in result['catalog']['map_road_status']])
        s.load_save(s.export_save(compact=True), s.revision)
        self.assertEqual(s.game.state.turn, 3)
        for _ in range(2):
            s.command('observe_turn', {}, s.revision)
        self.assertFalse(road_disasters.blocked(s.game.state))

    def test_world_tsunami_marks_only_the_sea_part(self):
        from remake import march_preview

        s = self.session
        s.command('new', dict(faction='observer', full_world=True, seed=2278, disaster_rules_version=18), 0)
        state, catalog = s.game.state, s.game.catalog
        key = 'gaya:tsushima:sea'
        self.assertIn(key, catalog.seismic_waterways[0]['tsushima'])
        route = next(r for r in catalog.data['sea_routes'] if r['id'] == key)
        with patch.dict(road_disasters.waterways(state), {key: 2}):
            marker, = [r for r in march_preview.map_road_status(catalog, state) if r['id'] == 'water-' + key]
            self.assertEqual((marker['reason'], marker['turns']), ('tsunami', 2))
            segments = march_preview._interruption(state, route)['segments']
            self.assertEqual([p['mode'] for p in segments], ['sea'])
            self.assertEqual(marker['paths'], [segments[0]['d']])
        self.assertIsNone(march_preview._interruption(state, route))


class WorldCampaign(TestCase):
    def session(self):
        return CampaignSession([ROOT/'game/data/campaigns/190-01.json'], record_journal=False)

    def test_two_graphs_with_one_scenario_and_cache_isolation(self):
        s = self.session()
        base = s.game.catalog
        opts = dict(seed=2026, faction='shi_xie', disaster_rules_version=18)
        preview = s.view()['catalog']
        preview['world_pack']['cities'][0]['name'] = 'changed'
        s.command('new', opts, 0)
        ordinary = s.export_save(compact=True)
        regional = s.game.catalog
        self.assertNotEqual(regional.sha256,base.sha256)
        with patch.object(world_campaign, 'expand', wraps=world_campaign.expand) as expand:
            s.preview_city(base.data['id'], 'shule')
            result = s.command('new', dict(opts, full_world=True), s.revision)
            full = s.game.catalog
            self.assertIs(s.march_catalog(base.data['id']), full)
            self.assertNotEqual(full.data['travel_rules']['geometry_sha256'],
                                base.data['travel_rules']['geometry_sha256'])
            self.assertEqual(full.map_cities['yueban']['name'], '悅般國')
            self.assertEqual(set(s.game.state.cities)-set(base.data['active_cities']), set(world_campaign.SITES))
            self.assertEqual(len(full.data['travel_routes'])-len(base.data['travel_routes']), 105)
            self.assertTrue(result['catalog']['full_world'])
            with grain_units.using(s.game.state), s.game._strategy_routes():
                ai = StrategicAI(s.game, s.game.state)
                for a,b,kind,_ in world_campaign.ROUTES:
                    for start,end in ((a,b),(b,a)):
                        city = s.game.state.cities[start]
                        self.assertIn(end, {c.id for c in ai.neighbors(city)})
                        # Panpan–Langyaxiu has both a coastal sailing and an inland road.
                        mode = 'sea' if kind=='sea' else 'land'
                        quote = s.game._travel_path(s.game.state,start,end,'shi_xie',mode,adjacent=True)
                        self.assertEqual(quote['path'],[start,end])
                        self.assertGreater(quote['days'],0)
                        self.assertEqual(quote['modes'],[mode])
                        self.assertEqual(quote['routes'][0]['id'],f'{a}:{b}:{mode}')
            officer = s.game.state.cities['rinan'].roster.officer_ids[0]
            s.command('depart',dict(source='rinan',target='linyi',officers=[officer]),s.revision)
            expanded = s.export_save(compact=True)
            s.load_save(ordinary,s.revision)
            self.assertIs(s.catalogs[base.data['id']],base)
            self.assertIs(s.march_catalog(base.data['id']),regional)
            self.assertEqual(s.export_save(compact=True),ordinary)
            self.assertNotIn('linyi',s.game.state.cities)
            with self.assertRaises(GameError):
                s.command('new',dict(opts,full_world='1'),s.revision)
            self.assertEqual(s.export_save(compact=True),ordinary)
            s.load_save(expanded,s.revision)
            self.assertIs(s.game.catalog,full)
            self.assertEqual(s.export_save(compact=True),expanded)
            self.assertEqual(s.game.state.extension['travel']['marches'][0]['target'],'linyi')
            self.assertEqual(expand.call_count,1)
        self.assertNotIn('linyi',base.map_cities)
        self.assertNotIn('linyi',base.data['city_coordinates'])

    def test_legacy_ai_dispatch_arrival_and_occupation_after_resume(self):
        from remake.campaign import Campaign
        s = self.session()
        self.assertEqual(world_campaign.identity('x',True),
                         '4335f46d00c1d8e1145e02edd40ac96d40821f3ba08c440f1de2e89a781bd583')
        catalog=world_campaign.expand(s.game.catalog,s._world_pack,legacy=True)
        original=Campaign(catalog,record_journal=False)
        original.command('new',dict(faction='observer',seed=2026,disaster_rules_version=18),0)
        s.load_save(original.export_save(compact=True),s.revision)
        self.assertNotIn('danhan',s.game.state.cities)
        self.assertEqual(s.game.state.cities['linyi'].owner,'neutral')
        for turn in range(2,5):
            s.command('observe_turn',{},s.revision)
            t = s.game.state
            self.assertEqual(t.turn,turn)
            orders = [m for m in t.extension['travel']['marches'] if m['target']=='linyi']
            self.assertEqual([m['source'] for m in orders],['rinan'] if turn<4 else [])
            self.assertEqual(t.cities['linyi'].owner,'neutral' if turn<4 else 'shi_xie')
            copy = s.export_save(compact=True)
            s.load_save(copy,s.revision)
            self.assertEqual(copy,s.export_save(compact=True))
        self.assertTrue(s.game.state.cities['linyi'].roster.officer_ids)


    def test_realms_have_live_garrisons_and_ai_respects_the_mainland(self):
        s = self.session()
        result = s.command('new',dict(faction='observer',seed=2026,full_world=True),0)
        pack = result['catalog']['world_pack']
        t = s.game.state
        self.assertEqual(len(world_campaign.V7_SITES),68)
        self.assertEqual(len(world_campaign.SITES),77)
        self.assertEqual(len(world_campaign.REALMS),58)
        for key,owner in world_campaign.OWNERS.items():
            self.assertEqual(t.cities[key].owner,owner)
            self.assertEqual(pack['initial_owners'][key],owner)
            self.assertEqual(len(t.cities[key].roster.officer_ids),2)
            self.assertIn(owner,t.extension['leaders'])
            self.assertEqual(result['catalog']['faction_resources'][owner],pack['faction_resources'][owner])
        with grain_units.using(t),s.game._strategy_routes():
            ai = StrategicAI(s.game,t)
            for owner in set(world_campaign.OWNERS.values()):
                self.assertLessEqual(set(ai.attack_approaches(owner)),world_campaign.SITES.keys())
            self.assertIn('linyi',ai.attack_approaches('shi_xie'))
            self.assertIn('taxila',ai.attack_approaches('realm_wucha'))
            self.assertIn('buyeo',ai.attack_approaches('realm_danhan'))
            self.assertIsNone(ai.attack_option(t.cities['linyi'],t.cities['rinan']))
            with self.assertRaises(GameError):
                s.game._queue_march(t,t.cities['linyi'],t.cities['rinan'],
                                    t.cities['linyi'].roster.officer_ids[:1],'attack','land')
        attacks=set()
        for turn in range(2,5):
            s.command('observe_turn',{},s.revision)
            self.assertEqual(s.game.state.turn,turn)
            for m in s.game.state.extension['travel']['marches']:
                if m['kind']=='attack' and m['owner'] in world_campaign.REALMS:
                    self.assertIn(m['target'],world_campaign.SITES)
                    attacks.add((m['source'],m['target']))
            save=s.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertEqual(s.export_save(compact=True),save)
        self.assertTrue(attacks)

    def test_cross_region_attack_uses_the_real_pass_and_roster(self):
        s = self.session()
        view = s.command('new',dict(faction='observer',seed=2026,full_world=True),0)
        palette = view['catalog']['faction_colors']
        self.assertEqual(len(palette),len(set(palette.values())))
        for owner,color in view['catalog']['world_pack']['faction_colors'].items():
            self.assertEqual(palette[owner],color)
        t = s.game.state
        with grain_units.using(t),s.game._strategy_routes():
            ai = StrategicAI(s.game,t)
            city,target = t.cities['taxila'],t.cities['wucha']
            choice = ai.attack_option(city,target)
            self.assertIsNotNone(choice)
            ai.issue_attack(city,target,choice['officers'],choice['mode'],None)
            march = t.extension['travel']['marches'][-1]
            self.assertEqual((march['source'],march['target'],march['kind']),('taxila','wucha','attack'))

    def test_paused_control_is_reversible_and_allocation_stays_paid(self):
        s=self.session()
        s.command('new',dict(faction='observer',seed=2026,full_world=True),0)
        def switch(faction):
            s.command('observer_control',dict(faction=faction),s.revision)
        def control_snapshot():
            t=s.game.state
            return t.turn,t.day,t.rng.draws,t.soldiers.copy(),list(t.completed_ai_turns)
        before=control_snapshot()
        for invalid in ('observer','neutral','missing',[],None):
            with self.assertRaises(GameError):
                switch(invalid)
        self.assertEqual(s.revision,1)
        with patch.object(s.game,'_ai',wraps=s.game._ai) as ai:
            switch('realm_danhan')
            with self.assertRaises(GameError):
                switch('shi_xie')
            with self.assertRaises(GameError):
                s.command('observe_turn',{},s.revision)
            with self.assertRaises(GameError):
                s.command('observer_control',dict(faction='observer'),1)
            t=s.game.state
            officer=t.cities['danhan'].roster.officer_ids[0]
            start=t.officers[officer].troops
            s.command('allocate',dict(city='danhan',officer=officer,troops=start+1),s.revision)
            self.assertEqual(ai.call_count,0)
        save=s.export_save(compact=True)
        s.load_save(save,s.revision)
        switch('observer')
        paid=s.game.state.extension['command_books']['factions']['realm_danhan']
        self.assertEqual(paid['used'],1)
        switch('shi_xie')
        switch('observer')
        switch('realm_danhan')
        self.assertEqual(s.game.state.officers[officer].troops,start+1)
        self.assertEqual(paid,s.game.state.extension['command_books']['factions']['realm_danhan'])
        switch('observer')
        self.assertEqual(control_snapshot(),before)
        with patch.object(s.game,'_ai',wraps=s.game._ai) as ai:
            s.command('observe_turn',{},s.revision)
            self.assertEqual(ai.call_count,1)
        self.assertEqual(s.game.state.turn,before[0]+1)
        s.command('new',dict(faction='shi_xie',seed=2026),s.revision)
        with self.assertRaises(GameError):
            switch('observer')


class FloodSettlement(TestCase):
    def test_grade_probability_boundaries_and_one_draw(self):
        case = campaign('208-10', version=18)
        t = case.session.game.state
        key = 'henan'
        t.turn, t.day = 2,11
        t.extension['facilities']['cities'][key]['preparedness'] = 100
        for grade,risk in enumerate((500,1250,2400),1):
            t.extension['road_disasters']['regional']['history'] = [
                dict(turn=1,hits={key:{'flood':grade}}),dict(turn=2,hits={})]
            self.assertEqual(epidemics.background(t),{key:risk})
            for draw, expected in [(risk//2,False),(risk//2-1,True)]:
                with patch.object(epidemics,'_draw',return_value=draw) as rng:
                    epidemics._seed(case.session.game,t,epidemics.sites(t))
                self.assertEqual(sum(c.args[1:]==(key,'entry') for c in rng.call_args_list),1)
                row=epidemics.sites(t).pop(key,None)
                self.assertEqual(row and row['cause'] or None, 'flood' if expected else None)
        t.extension['city_development']['cities'][key]['population'] = 0
        self.assertNotIn(key,epidemics.background(t))

    def test_weather_grades_compound_and_conservation(self):
        for kind in refugees.SEASONAL_EVACUATION:
            a,b,c = [refugees.weather_rate({kind:n},True) for n in (1,2,3)]
            self.assertTrue(0<a<b<c)
        joint = {'flood':3,'typhoon':3}
        self.assertEqual(refugees.weather_rate(joint,False),300)
        self.assertEqual(refugees.weather_rate(joint,True),1352)
        self.assertEqual(refugees.weather_rate({k:3 for k in refugees.SEASONAL_EVACUATION},True),1500)
        for seat in ('wei','observer'):
            case = campaign('208-10',seat,version=18)
            game = case.session.game
            t = game.state
            key = 'henan'
            town = t.extension['city_development']['cities'][key]
            town['population'] = 100000
            t.extension['facilities']['cities'][key]['preparedness'] = 0
            before = people(t)
            with patch.object(refugees,'displace',wraps=refugees.displace) as transfer:
                refugees.advance(game,t,{key:joint})
                road_disasters.settle(game,t)  # guarded phase already complete
                transfer.assert_called_once_with(t,key,'weather',13500)
            self.assertEqual(town['population'],86500)
            self.assertEqual(people(t),before)
            self.assertEqual(refugees.share(town['population'],800),6900)


class FrontierIdentities(TestCase):
    def session(self):
        return CampaignSession([ROOT/'game/data/campaigns/208-10.json'],record_journal=False)

    def test_world_two_keeps_old_garrisons_and_travel_times(self):
        s=self.session()
        old=world_campaign.expand(s.game.catalog,s._world_pack,legacy=2)
        self.assertEqual(old.sha256,'4cdd997a511f6fabd9decdb67cb5e3972bdff326a97ef6c2aebb97a93d94a9bc')
        self.assertEqual(len(old.data['active_cities']),184)
        self.assertNotIn('saro',old.data['active_cities'])
        # V8 was the last edition with identical stations and road lengths.
        new=world_campaign.expand(s.game.catalog,s._world_pack,legacy=8)
        legs={r['id']:r for r in old.data['travel_routes']}
        for leg in new.data['travel_routes']:
            key=leg['id']
            if key in world_campaign.BRIDGE_DAYS and key in legs:
                self.assertEqual(legs[key]['bridge_days'],0)
                self.assertEqual(leg['days']-legs[key]['days'],leg['bridge_days'])
        self.assertEqual(len({tuple(p['profile'][k] for k in ('martial_strength','intellect','virtue'))
                              for p in new.data['people'] if p['person_id'].startswith('world-')}),138)

    def test_kushan_seats_and_previous_direct_road(self):
        s = self.session()
        old = world_campaign.expand(s.game.catalog, s._world_pack, legacy=3)
        self.assertEqual(old.sha256, '8e8bbc86e6e0f6ea83d227f3506a6a054abd1d800e54f05db246c935c050e22f')
        new = world_campaign.expand(s.game.catalog, s._world_pack, legacy=4)
        self.assertEqual(new.sha256, 'ccdf1225db139bd2b8298126ae2e3c307c98614a58f74816f9efa74000acda9f')
        latest = s.world_catalog(s.game.catalog)
        self.assertEqual(set(latest.data['active_cities']) - set(new.data['active_cities']),
                         {'huangzhong', 'liangshao', 'zhangzhung', 'zhouhu'} | world_campaign.RIM | world_campaign.india.SITES.keys() | world_campaign.silk_road.SITES.keys())
        for place in world_campaign.PLATEAU:
            self.assertTrue(latest.climate.cities[place]['snow_enabled'])
            self.assertEqual(latest.climate.cities[place]['elevation_class'], 'highland')
        self.assertEqual(latest.climate.land('yutian:zhangzhung:land','yutian','zhangzhung','mountain'),
                         (('northwest', 16),))
        extra = {'saketa', 'kausambi', 'pataliputra', 'campa'}
        self.assertEqual(set(new.data['active_cities']) - set(old.data['active_cities']), extra)
        self.assertEqual({k for k,v in new.data['initial_owners'].items() if v == 'realm_taxila'},
                         extra | {'taxila', 'mathura'})
        direct = 'mathura:tamralipti:land'
        roads = lambda cat: {r['id']: r for r in cat.data['travel_routes']}
        self.assertEqual(roads(old)[direct]['bridge_days'], 10)
        self.assertNotIn(direct, roads(new))
        self.assertEqual(set(roads(new)) - set(roads(old)), {
            'mathura:saketa:land', 'saketa:pataliputra:land', 'pataliputra:campa:land',
            'campa:tamralipti:land', 'mathura:kausambi:land', 'kausambi:saketa:land',
            'kausambi:pataliputra:land'})

    def test_monsoon_replay_uses_saved_world_catalog(self):
        from remake import linked_weather, regional_hazards
        from remake.campaign import Campaign, digest

        s = self.session()
        base = s.game.catalog
        # 208-10, seed 3127. Rain 5 floods Yamatai only under the 184-city band.
        # These regional state hashes come from V3.1.0.1 and the peninsula branch.
        cases = (
            (2, 'gaya', '73fbb885ec4f2627ff134c4b66d9f9aee0122454871757b4e575aa100f3426fb'),
            (6, 'okjeo', '6050258ac6824b0e03f554a75e4035d6d824eebfec921386a1dbf033c2fb3923'),
            (False, 'okjeo', 'eae331bbbf24c25faa73f6bf4cc7855d5fe6df45a6db44fa10bd83de4ce25b41'),
            (11, 'okjeo', '98dee51184ecdc4bb86aafd8d126e0e913d215e873fa189d2ea9a07d63d6708a'),
            (9, 'okjeo', 'b0a5fa07d3d659d1a3eeecd1cbd5a90146d9dddfadf73677b2801d0ac625ce70'),
            (4, 'okjeo', 'f3c2606c06996e1747e96b7421311a109b0540210cf48bf2b47e3e820f1c47d1'),
            (3, 'okjeo', '40966448b3d8d3a3ae37648ea32b4af937550e3577df29054127030d7b357b0d'),
        )
        for legacy, basin, expected in cases:
            with self.subTest(basin=basin, legacy=legacy):
                catalog = world_campaign.expand(base, s._world_pack, legacy=legacy)
                game = Campaign(catalog, record_journal=False)
                game.command('new', dict(faction='observer', seed=3127, disaster_rules_version=19), 0)
                data = regional_hazards.pool(game.state)
                self.assertEqual(digest(data), expected)
                self.assertEqual(data['history'][-1]['hits'].get('yamatai'),
                                 {'flood': 1} if legacy == 2 else None)
                save = game.export_save(compact=True)
                s.load_save(save, s.revision)
                self.assertEqual(s.export_save(compact=True), save)

                # Neighbouring cities share exactly one band draw even in a subset.
                bands = []
                def draw(stream, key, *, limit):
                    if stream == 'rain-band':
                        bands.append(key)
                    return regional_hazards.roll(3127, 1, stream, key, limit=limit)

                linked_weather.water(catalog, regional_hazards.empty(), (208, 10, 1), 1,
                                     {'gaya', 'yamatai'}, {}, draw, regional=True)
                self.assertEqual(bands, ['monsoon-' + basin])

    def test_local_pool_and_assets(self):
        from hashlib import sha256
        from remake import civil_staff, local_staff
        s=self.session()
        s.command('new',dict(faction='realm_saro',full_world=True,seed=228),0)
        self.assertEqual(set(local_staff.NAMES),{local_staff.locale(k) for k in world_campaign.SITES}|{'wuhuan','goguryeo','xiongnu','sasan'})
        state=s.game.state
        # v1 replays keep all five exact slots, including the old shared pools.
        state.extension['civil_staff']['schema'] = civil_staff.SCHEMA
        names=set()
        files=ROOT/'game/assets/frontier'
        for key in (*world_campaign.SITES,'liucheng','guonei'):
            culture=local_staff.locale(key, original=True)
            pool=local_staff.LEGACY_NAMES[culture]
            seen=set()
            for number in range(1,100):
                record=civil_staff._recruit_record(s.game,state,number,origin=key)
                names.add(record['name'])
                index=pool.index(record['name'])+1
                self.assertEqual(record['portrait'],f'local-{culture}-{index}')
                seen.add(index)
                slots = dict(local_staff.WEIGHTS[culture][index >= 4])
                slot = index if index in slots else index+12
                self.assertIn(slot, slots)
                self.assertTrue((files/'bust'/f'local-{culture}-{slot}.webp').is_file())
            self.assertEqual(seen,{1,2,3,4,5})
        self.assertEqual(len(names),280)
        old_keys = {f'local-{c}-{i}' for c in local_staff.LEGACY_NAMES for i in range(1,6)}
        original = {sha256(p.read_bytes()).digest() for p in files.glob('*.webp')
                    if p.stem in old_keys or not p.name.startswith(('local-', 'kin-'))}
        families = {sha256(p.read_bytes()).digest() for p in files.glob('kin-*.webp')}
        # Keep the 280 legacy keys, but ship no v1-only portrait files.
        retired = set()
        for culture in local_staff.LEGACY_NAMES:
            for slot in range(1, 6):
                key = f'local-{culture}-{slot}'
                group = slot >= 4
                pools = (local_staff.WEIGHTS, local_staff.PREVIOUS_WEIGHTS)
                if not any(slot in dict(table[culture][group]) for table in pools):
                    retired.add(key)
                    self.assertTrue(all(slot+12 in dict(table[culture][group]) for table in pools))
        self.assertEqual(len(retired), 44)
        self.assertEqual(old_keys - {p.stem for p in files.glob('local-*.webp')}, retired)
        for title,source in (('chief','gaya-1'),('guard','saro-2')):
            self.assertNotEqual((files/f'world-zhouhu-{title}.webp').read_bytes(),
                                (files/'bust'/f'local-{source}.webp').read_bytes())
        self.assertEqual(len(original),410)
        self.assertEqual(len(families),360)
        self.assertTrue(original.isdisjoint(families))
        for key in [*world_campaign.V11_SITES,*world_campaign.silk_courts.COURTS]:
            for title in ('chief','guard'):
                folder=files.parent/'officers' if key in world_campaign.india.SITES or key in world_campaign.silk_courts.COURTS else files
                self.assertTrue((folder/f'world-{key}-{title}.webp').is_file())

    def test_regional_face_distribution_and_unique_files(self):
        from collections import Counter
        from hashlib import sha256
        from remake import civil_staff, local_staff, family_portraits as art
        import json
        folder = ROOT/'docs/verification/turn25'
        roster = json.loads((folder/'officers.json').read_text())
        poses = Counter(v[0] for v in roster.values())
        poses[4] += poses.pop(1)
        paintings = json.loads((folder.parent/'art31/selected.json').read_text())
        # Keep the original slot and direction weights used by saved draws.
        # Pose corrections replace the bitmap, without reassigning the slot.
        changes = json.loads((folder.parent/'faces90/changes.json').read_text())
        hashes = set()
        seen = set()
        self.assertEqual(len(local_staff.NAMES),61)
        self.assertEqual(len(paintings),1220)
        for key in ('paithan','vijayapuri','ujjain','zhouhu'):
            self.assertEqual(local_staff.locale(key),key)
        for sex, gender in enumerate(('male','female')):
            counts = Counter()
            for group,names in local_staff.NAMES.items():
                self.assertEqual(len(set(names)),20)
                roll = 0
                for slot,(key,w) in zip(local_staff.SLOTS[gender],civil_staff.WEIGHTS[group][sex],strict=True):
                    face = f'local-{group}-{key}'
                    self.assertGreater(w,0)
                    self.assertIn(face,civil_staff.PORTRAITS)
                    for r in (roll,roll+w-1):
                        self.assertEqual(local_staff.choose(group,gender,r), (names[slot-1],face))
                    roll += w
                    path = ROOT/'game/assets/frontier/bust'/(face+'.webp')
                    sha = sha256(path.read_bytes()).hexdigest()
                    info = paintings[face]
                    edit = changes.get(path.relative_to(ROOT/'game').as_posix())
                    if edit:
                        self.assertEqual(edit['before'], info[4])
                    self.assertEqual(sha, edit['after'] if edit else info[4])
                    self.assertNotIn(sha,hashes)
                    hashes.add(sha)
                    seen.add(face)
                    self.assertEqual(w,info[5])
                    self.assertLessEqual(abs(info[2]),25)
                    x, y = info[2:4]
                    self.assertEqual(info[1], 4 + (x >= 10) - (x <= -10) - 3*(y >= 10))
                    if abs(x) < 10:
                        self.assertLess(y, 5, face)
                    self.assertTrue(-10 < info[3] <= 16)
                    counts[info[1]] += w
                self.assertEqual(roll,10000)
                home = {art.region('',group):1024}
                parents = {local_staff.choose(group,g,0)[1] for g in local_staff.SLOTS}
                kids = [art.descendant(home,gender,222,parents,i,culture=group) for i in range(4)]
                self.assertEqual(len(set(kids)),4)
                self.assertTrue(parents.isdisjoint(kids))
                self.assertTrue(all(k.startswith(f'local-{group}-') for k in kids))
            for z in range(6):
                self.assertLess(abs(counts[z]/sum(counts.values()) - poses[z]/len(roster)),.01)
        self.assertEqual(seen,set(paintings))

    def test_regional_clerks_keep_previous_gender_and_profile(self):
        from remake import civil_staff as staff, households, local_staff
        s=self.session()
        s.command('new',dict(faction='realm_saro',full_world=True,seed=228,households=True),0)
        state=s.game.state
        ledger=state.extension['civil_staff']
        before=dict(ledger['rng'])
        self.assertEqual(ledger['schema'],staff.REGIONAL_SCHEMA)
        for city in world_campaign.SITES:
            for recruit in (staff._recruit_record,households.recruit):
                for number in range(1,16):
                    args=(s.game,state,number,city) + ((70,) if recruit==households.recruit else ())
                    ledger['schema']=staff.SCHEMA
                    old=recruit(*args)
                    ledger['schema']=staff.PREVIOUS_SCHEMA
                    prior=recruit(*args)
                    self.assertLessEqual(int(prior['portrait'].split('-')[-1]),17)
                    ledger['schema']=staff.REGIONAL_SCHEMA
                    new=recruit(*args)
                    self.assertEqual(new,recruit(*args))
                    for attr in ('id','profile','gender','origin','specialty'):
                        self.assertEqual(old[attr],new[attr])
                    self.assertTrue(new['portrait'].startswith('local-'+staff._culture(s.game,city)+'-'))
        self.assertEqual(ledger['rng'],before)
        saved=s.export_save(compact=True)
        s.load_save(saved,s.revision)
        self.assertEqual(s.export_save(compact=True),saved)

    def test_offer_hire_and_restore_identity(self):
        from remake import civil_staff
        s=self.session()
        s.command('new',dict(faction='realm_saro',full_world=True,seed=228),0)
        state=s.game.state
        row=state.extension['civil_staff']['cities']['saro']
        city=state.cities['saro']
        # Reproduce a one-officer shortage without changing the scenario roster.
        with patch.object(civil_staff,'_effective_count',return_value=1):
            civil_staff._offer(s.game,state,city,row,'ordinary')
            person=row['candidate'].copy()
            # The 14 rim and five oasis offers advance the sequence. An older ID
            # must still resolve to exactly the previous saved portrait.
            state.extension['civil_staff']['schema']=civil_staff.SCHEMA
            old=civil_staff._recruit_record(s.game,state,int(person['id'].split('-')[1])-19,'saro')
            self.assertEqual((old['portrait'],old['name']),('local-saro-2','昔達'))
            previous=civil_staff._recruit_record(s.game,state,int(person['id'].split('-')[1])-5,'saro')
            self.assertEqual((previous['portrait'],previous['name']),('local-saro-1','朴阿干'))
            current=civil_staff._recruit_record(s.game,state,int(person['id'].split('-')[1]),'saro')
            self.assertEqual((current['portrait'],current['name']),('local-saro-2','昔達'))
            state.extension['civil_staff']['schema']=civil_staff.REGIONAL_SCHEMA
            # The candidate pipeline separately assigns command aptitude after the identity draw.
            number=int(person['id'].split('-')[1])
            self.assertEqual(person['profile'],dict(current['profile'],leadership=civil_staff._leadership(state,number)))
            self.assertEqual(person['gender'],current['gender'])
            row['candidate']['portrait']='local-saro-4'
            with self.assertRaisesRegex(ValueError,'identity'):
                civil_staff.validate(s.game,state)
            row['candidate']['portrait']=person['portrait']
            before=city.gold
            s.command('hire_staff',dict(city='saro',candidate=person['id']),s.revision)
        self.assertEqual(s.game.state.cities['saro'].gold,before-civil_staff.RULES['hire_gold'])
        save=s.export_save(compact=True)
        s.load_save(save,s.revision)
        hired=s.game.state.extension['civil_staff']['people'][person['id']]
        self.assertEqual(hired['portrait'],person['portrait'])
        self.assertEqual(s.export_save(compact=True),save)


class SouthernCourt(TestCase):
    def chapter(self, date):
        return CampaignSession([ROOT/'game/data/campaigns'/(date+'.json')], record_journal=False)

    def test_changing_a_returned_preview_does_not_edit_the_next_opening(self):
        s=self.chapter('184-02')
        preview=s._scenario_previews()[0]['steppe']
        preview['posts']['world-xiongnu-chief'][1]=0
        preview['note'].clear()
        next_preview=s._scenario_previews()[0]['steppe']
        self.assertEqual(next_preview['posts']['world-xiongnu-chief'],['xihe',1200])
        self.assertEqual(len(next_preview['note']),2)

    def test_council_previews_the_opening_camp_before_the_court_visit(self):
        from remake import strategy_history
        for date,seat in [('184-02','xihe'),('208-10','shangjun'),('227-02',None)]:
            s=self.chapter(date)
            s.command('new',dict(faction='south_xiongnu' if seat else 'wei',seed=2026,full_world=True),0)
            saved=s.export_save(compact=True)
            chapters=strategy_history.overview(s.game,s.game.state)['chapters']
            rows={r['kind']:r['seats'][0] for r in chapters if r['kind'].startswith('historical_arc_south')}
            expected={f'historical_arc_{key}':[seat,'south_xiongnu',True]
                      for key in ('southrevolt','southescort','southcourt')} if seat else {}
            self.assertEqual(rows,expected)
            self.assertEqual(s.export_save(compact=True),saved)

    def test_camp_clerks_keep_their_identity_when_control_changes(self):
        from remake import civil_staff, local_staff
        s=self.chapter('208-10')
        s.command('new',dict(faction='south_xiongnu',seed=2026,full_world=True),0)
        t=s.game.state
        self.assertIsNone(local_staff.locale('shangjun'))
        self.assertEqual(s.game.catalog.data['steppe_camp'],'shangjun')
        portraits=set()
        for n in range(1,501):
            person=civil_staff._recruit_record(s.game,t,n,'shangjun')
            self.assertEqual(person['profile'],civil_staff._immutable_record(s.game,t,n)['profile'])
            self.assertIn(person['name'],local_staff.NAMES['xiongnu'])
            self.assertTrue((ROOT/'game/assets/frontier/bust'/(person['portrait']+'.webp')).exists())
            portraits.add(person['portrait'])
        self.assertEqual(portraits,{'local-xiongnu-'+str(i) for group in civil_staff.WEIGHTS['xiongnu'] for i,_ in group})
        self.assertEqual(len(portraits),20)
        t.cities['shangjun'].owner='wei'
        self.assertEqual(civil_staff._recruit_record(s.game,t,n,'shangjun'),person)

    def test_geometry_encoded_once_per_revision_across_chapters(self):
        world_campaign._world_settings.cache_clear()
        for base in ('chapter-one','chapter-two'):
            self.assertNotEqual(world_campaign.identity(base),world_campaign.identity(base,10))
        self.assertEqual(world_campaign._world_settings.cache_info().misses,2)
        self.assertEqual(world_campaign._world_settings.cache_info().hits,2)

    def test_prior_world_identity_and_opening_diplomacy_survive_reload(self):
        from remake.campaign import Campaign
        from remake import diplomacy
        s = self.chapter('190-01')
        self.assertEqual(world_campaign.identity('x',10),
                         '77ce2a13e19153f93590f94bee5eddfce82ed3af30357b6ef792d5d1434d5044')
        old = Campaign(world_campaign.expand(s.game.catalog,s._world_pack,legacy=10),record_journal=False)
        old.command('new',dict(seed=2026,faction='observer'),0)
        save = old.export_save(compact=True)
        s.load_save(save,0)
        self.assertNotIn('south_xiongnu',s.game.catalog.factions)
        self.assertEqual(s.export_save(compact=True),save)
        self.assertEqual(diplomacy.relation(s.game.state,'realm_funan','realm_dunxun'),65)

    def test_seat_choice_both_branches_once_and_save(self):
        from remake import history_arc as arc
        from remake.southern_xiongnu import FACTION
        # Move just the decision window to the first turn. Retain the full opening,
        # command books, logistics and save validators. Test true dates separately.
        for date,key,stamp,seat in [('184-02','southrevolt',18803,'xihe'),
                                    ('194-06','southescort',19511,'shangjun'),
                                    ('215-08','southcourt',21607,'shangjun')]:
            real = arc.STORIES[arc.kind(key)]
            self.assertEqual(real.start, stamp//100*12 + stamp%100-1)
            for branch in ('diverge','record','observer'):
                with self.subTest(key=key,branch=branch):
                    s = self.chapter(date)
                    observer = branch=='observer'
                    s.command('new',dict(faction='observer' if observer else FACTION,seed=2026,full_world=True),0)
                    game,t = s.game,s.game.state
                    start = t.year*12+t.month-1
                    story = real._replace(start=start)
                    with patch.dict(arc.STORIES,{story.kind:story}),patch.dict(arc.BY_MONTH,{start:(story,)}):
                        if not observer:
                            self.assertEqual(arc.view(game,t)[0]['city'],seat)
                            arc.execute(game,t,dict(kind=story.kind,branch=branch))
                        arc.finish(game,t)
                        arc.finish(game,t)
                        self.assertEqual(arc.decisions(t)[story.kind],'record' if observer else branch)
                        self.assertEqual(sum(r['kind']==story.kind for r in t.extension['events']['items']),1)
                        if branch=='diverge':
                            self.assertEqual(t.cities[seat].owner,FACTION)
                        elif key=='southcourt':
                            self.assertEqual(t.cities[seat].owner,'wei')
                            self.assertIsNone(t.extension['leaders'][FACTION])
                        elif key=='southrevolt':
                            self.assertEqual(t.extension['leaders'][FACTION],game.catalog.ids[arc.pid(81)])
                        save=s.export_save(compact=True)
                        s.load_save(save,s.revision)
                        self.assertEqual(s.export_save(compact=True),save)

    def test_dated_contacts_once_neutral_unknowns_and_no_automatic_treaty(self):
        from remake import diplomacy, diplomacy_openings
        s = self.chapter('249-01')
        with patch.object(diplomacy_openings,'apply',wraps=diplomacy_openings.apply) as seed:
            s.command('new',dict(seed=2026,faction='wei',full_world=True),0)
            t = s.game.state
            for a,b,score in [('wei','realm_yamatai',80),('realm_buyeo','realm_yilou',20),
                              ('wu','realm_funan',72),('shu','realm_liangshao',60),
                              ('wei','realm_anuradhapura',50)]:
                self.assertEqual(diplomacy.relation(t,a,b),score)
                self.assertNotIn(diplomacy._pair(a,b),t.extension['diplomacy']['treaties'])
            diplomacy._change_relation(t,'wei','realm_yamatai',-4)
            self.assertEqual(diplomacy.relation(t,'wei','realm_yamatai'),76)
            s.load_save(s.export_save(compact=True),s.revision)
            self.assertEqual(diplomacy.relation(s.game.state,'wei','realm_yamatai'),76)
            self.assertEqual(seed.call_count,1)


class SilkRoadOpenings(TestCase):
    def test_seats_emissaries_and_local_staff(self):
        from remake import civil_staff, diplomacy, diplomacy_openings, silk_road
        for date,court,contacts in (
                ('208-10','arsacid',{'realm_taxila':55,'realm_sogd':60}),
                ('225-07','sasan',{'realm_taxila':30,'realm_sogd':55}),
                ('249-01','sasan',{'realm_balkh':85,'realm_taxila':40,'realm_sogd':55})):
            with self.subTest(date=date):
                path=next((ROOT/'game/data').glob('*/'+date+'.json'))
                s=CampaignSession([path], record_journal=False)
                realm='realm_'+court
                with patch.object(diplomacy_openings,'apply',wraps=diplomacy_openings.apply) as initialize, \
                     patch.object(civil_staff,'_offer',wraps=civil_staff._offer) as offer:
                    s.command('new',dict(faction=realm,full_world=True,seed=566),0)
                    game=s.game
                    t=game.state
                    self.assertEqual(set(game.catalog.factions)&{'realm_arsacid','realm_sasan'},{realm})
                    self.assertEqual(t.cities['merv'].owner,realm)
                    for other,score in contacts.items():
                        self.assertEqual(diplomacy.relation(t,realm,other),score)
                    self.assertEqual(diplomacy.relation(t,'realm_dayuan','wei'),50)
                    self.assertEqual(diplomacy.relation(t,'realm_kangju','realm_sogd'),70)
                    self.assertEqual(diplomacy.relation(t,realm,'wu'),50)
                    self.assertEqual(diplomacy._change_relation(t,realm,'realm_sogd',-3),contacts['realm_sogd']-3)
                    civil_staff.synchronize(game,t,opening=True)
                    s.view()
                    self.assertCountEqual([c.args[2].id for c in offer.call_args_list
                                           if c.args[2].id in silk_road.SITES],silk_road.SITES)
                    candidate=t.extension['civil_staff']['cities']['merv']['candidate']
                    self.assertTrue(candidate['portrait'].startswith('local-'+court+'-'))
                    guard=t.cities['merv'].roster.officer_ids[1]
                    s.command('hire_staff',dict(city='merv',candidate=candidate['id']),s.revision)
                    s.command('depart',dict(source='merv',target='sogd',officers=[guard]),s.revision)
                    save=s.export_save(compact=True)
                    s.load_save(save,s.revision)
                    self.assertEqual(initialize.call_count,1)
                    self.assertEqual(save,s.export_save(compact=True))
                    restored=s.game.state
                    self.assertEqual(diplomacy.relation(restored,realm,'realm_sogd'),contacts['realm_sogd']-3)
                    self.assertEqual(restored.extension['civil_staff']['people'][candidate['id']]['portrait'],
                                     candidate['portrait'])

    def test_legacy_world_and_jin_embassy(self):
        from remake import diplomacy, survey_march
        from remake.campaign import Campaign
        self.assertEqual(world_campaign.identity('x',11),
                         '4ec2fe0eb1ea870854411e47dd1f3a24aa6e45c39c9edc3baaaab008394141b3')
        s=CampaignSession([ROOT/'game/data/supplements/279-11.json'],record_journal=False)
        base=s.game.catalog
        s.command('new',dict(faction='realm_kangju',full_world=True,seed=566),0)
        self.assertEqual(diplomacy.relation(s.game.state,'realm_kangju','wei'),70)
        self.assertEqual(diplomacy.relation(s.game.state,'realm_dayuan','wei'),50)
        old=world_campaign.expand(base,s._world_pack,legacy=11)
        for catalog in (old,survey_march.apply(old)):
            game=Campaign(catalog,record_journal=False)
            game.command('new',dict(faction='realm_balkh',seed=565),0)
            save=game.export_save(compact=True)
            s.load_save(save,s.revision)
            self.assertEqual(save,s.export_save(compact=True))
            self.assertEqual(len(s.game.state.cities),231)
            self.assertFalse(s.game.state.cities.keys() & world_campaign.silk_road.SITES.keys())
