"""Campaign lab. Paired calendar, physical dispatch and local-only controls."""
import sys
from copy import deepcopy
from http.client import HTTPConnection
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

import test_remake_transport_coordination as transport
from test_remake_historical_disasters import campaign
from test_remake_refugees import people
from remake import (canals, city_development, city_economy, command_books, epidemic_effects,
                    epidemics as epi, grain_market, grain_units, historical_disasters as hist,
                    logistics, logistics_rules, public_granary, refugees, road_disasters as roads, route_hazards, seismic_recovery as recovery,
                    transport_coordination as coordination)
from remake.errors import GameError
from remake.march_core import using_backend
sys.path.insert(0, str(transport.ROOT / 'game'))
from serve import GameHTTPServer, TestBench as Bench, make_handler


class GovernanceTests(TestCase):
    def setUp(self):
        self.game = campaign('208-10', version=18).session.game
        self.state = self.game.state
        self.state.phase = 'ai'
        self.rows = self.state.extension['city_development']['cities']
        self.towns = {k: c for k, c in self.state.cities.items() if c.owner == 'wu'}
        for key, city in self.towns.items():
            city.gold = 5000
            city.grain = 20000
            self.rows[key].update(governance=75, cooldown=0)

    def limit_books(self, count):
        while command_books.remaining(self.state, 'wu') > count:
            command_books.spend(self.state, self.towns['wuchang'], 'develop_land')

    def test_urgent_order_once_and_new_owner_protected(self):
        self.limit_books(2)
        self.rows['danyang']['governance'] = 49
        self.towns['danyang'].gold = 0
        self.rows['wuchang'].update(governance=12, cooldown=1)
        self.rows['xindu']['governance'] = 15
        self.towns['xindu'].owner = 'wei'
        before = self.state.rng.draws
        receipt = city_development.stabilize(self.game, self.state, 'wu')
        self.assertEqual((receipt['city'], receipt['after'], receipt['gold']), ('danyang', 50, 0))
        self.rows['wuchang']['cooldown'] = 0
        self.assertIsNone(city_development.stabilize(self.game, self.state, 'wu'))
        self.assertIsNone(city_development.stabilize(self.game, self.state, 'wei'))
        self.assertEqual((self.state.rng.draws, command_books.remaining(self.state, 'wu')), (before, 1))
        self.assertEqual((self.rows['xindu']['governance'], self.rows['wuchang']['governance']), (15, 12))

    def test_single_batch_rechecks_books_gold_and_actor_quotes(self):
        from remake import facilities
        dev = city_development
        g, s = self.game, self.state
        before = {k: c.gold for k, c in self.towns.items()}
        books = command_books.remaining(s, 'wu')
        with patch.object(g, '_march_ids', wraps=g._march_ids) as marches, \
                patch.object(facilities, '_battle_ids', wraps=facilities._battle_ids) as battles, \
                patch.object(dev, 'synchronize', wraps=dev.synchronize) as sync, \
                patch.object(dev, 'quote', wraps=dev.quote) as quotes:
            actions = dev.auto_turn(g, s, 'wu')
            self.assertEqual(dev.auto_turn(g, s, 'wu'), [])
            self.assertEqual([m.call_count for m in (marches, battles, sync, quotes)], [1, 1, 1, books])
        self.assertGreater(books, 1)
        self.assertEqual(len(actions), books)
        for key, town in self.towns.items():
            self.assertEqual(before[key] - town.gold, sum(a['gold'] for a in actions if a['city'] == key))

    def test_population_growth_only_with_spare_fields_and_capacity(self):
        from types import SimpleNamespace
        from remake import economy_rules
        self.limit_books(1)
        for key in self.towns:
            self.rows[key].update(governance=100, population=150000, land=999, industry=999)
        key = 'wuchang'
        cap = economy_rules.TOWN_AGRICULTURE[city_development.town_level(self.game, self.state, key)].population_cap
        for reason in ('cap', 'shortage', 'camp', 'epidemic', 'open'):
            with self.subTest(reason=reason):
                s = deepcopy(self.state)
                s.extension['city_development']['cities'][key]['population'] = cap if reason == 'cap' else 10000
                shortages = {key: SimpleNamespace(zero_in=99)} if reason == 'shortage' else {}
                if reason == 'camp':
                    recovery.sites(s)[key] = dict(waiting=100)
                if reason == 'epidemic':
                    epi.sites(s)[key] = dict(start=1, duration=9)
                result = city_development.auto_turn(self.game, s, 'wu', shortages=shortages)
                self.assertEqual([(r['city'], r['development']) for r in result],
                                 [(key, 'population')] if reason == 'open' else [])

    def test_tax_step_and_wages_before_paid_growth(self):
        self.limit_books(2)
        for city in self.towns.values():
            city.gold = 0
        self.towns['wuchang'].gold = 500
        self.towns['xindu'].gold = 500
        self.rows['xindu']['governance'] = 70
        before = deepcopy(self.state)
        actions = city_development.auto_turn(self.game, self.state, 'wu')
        self.assertEqual(actions[0]['city'], 'xindu')
        self.assertGreater(city_development.tax_rate(self.rows['xindu']['governance']), 60)
        actions = city_development.auto_turn(self.game, before, 'wu',
            budgets={'xindu': {'wage_gold': 500}, 'wuchang': {'wage_gold': 474}})
        self.assertEqual([r['city'] for r in actions if r['gold']], ['wuchang'])
        self.assertGreaterEqual(before.cities['wuchang'].gold, 474)
        self.assertEqual(before.cities['xindu'].gold, 500)


class SeasonalTests(TestCase):
    def test_three_waves_save_replay_and_totals(self):
        for seat in ('wei', 'observer'):
            case = campaign('217-07', seat, version=18)
            total = 0
            severe = {}
            for turn in (13,16,19,30,33,36):
                state = case.at(turn)
                receipt = hist.ledger(state)[-1]
                rows = epi.sites(state)
                if turn <= 19:
                    self.assertEqual(len(receipt['basis']), {13:8,16:20,19:34}[turn])
                    for key in hist.JIANAN_WAVES[turn-13]:
                        self.assertEqual((rows[key]['start'],len(rows[key]['ticks'])), (turn,1))
                if turn == 19:
                    basis = sum(item[0] for item in receipt['basis'].values())
                    before = case.session.export_save()
                    with patch.object(epi, 'advance', wraps=epi.advance) as advance:
                        for _ in range(2):
                            roads.settle(case.session.game, state)
                            case.session.view()
                        self.assertEqual(advance.call_count,0)
                    self.assertEqual(case.session.export_save(), before)
                    rows['wei']['quota'] += 1
                    with self.assertRaises(ValueError):
                        epi.validate(state, replay=True)
                    rows['wei']['quota'] -= 1
                if turn >= 30:
                    for key in hist.JIANAN_WAVES[turn-30]:
                        r = rows[key]
                        self.assertEqual((r['level'],len(r['ticks']),r['lost']), (4,18,r['quota']))
                        total += r['lost']
                        if key in hist.HOTSPOTS:
                            self.assertEqual(r['lost'], (r['basis']*70+50)//100)
                            severe[key] = (r['basis'],r['lost'])
                if turn in (19,33):
                    case.reload(True)
            self.assertEqual(set(severe), hist.HOTSPOTS)
            self.assertEqual(total, (basis*40+50)//100)
            print('jianan',seat,basis,total,severe)

    def test_interventions_reduce_losses_without_delayed_catchup(self):
        row = dict(level=4, start=1, duration=18, basis=100000, quota=70000,
                   ticks=[], isolate=0, care=0)
        for restricted, factor, losses in ((0,100,[40,30]),(12,80,[32,34])):
            row['isolate'] = restricted
            self.assertEqual([epidemic_effects._loss(row,9,values) for values in
                              (epidemic_effects.CROPS, epidemic_effects.GOLD)], losses)
            paid = credit = 0
            for i in range(18):
                loss,credit = epi._payment(row,i,factor if 9 <= i < 12 else 100,
                                           row['basis']-paid,credit,100,paid=paid)
                paid += loss
            self.assertEqual(paid+credit,70000)
            self.assertEqual(paid < 70000, bool(restricted))
        self.assertEqual(hist.jianan_targets({'wei':[100,0,[]]}), {'wei':40})

    def test_monthly_seeding_and_lagged_flood_one_check_per_destination(self):
        case = campaign('208-10',version=18)
        state = case.at(1)
        game = case.session.game
        self.assertFalse(epi.background(state))
        state.turn, state.day = 4,1
        key = 'henan'
        for state.month, expected in ((4,51),(9,33),(12,45),(6,90)):
            self.assertEqual(epi.background(state)[key],expected)
        state.extension['facilities']['cities'][key]['preparedness'] = 100
        state.extension['road_disasters']['regional']['history'] = [
            dict(turn=3,hits={key:{'flood':3}}),dict(turn=4,hits={})]
        self.assertEqual(epi.background(state)[key],2490)
        with patch.object(epi,'_draw',return_value=100) as draw, patch.object(
                city_economy,'stationed_troops',wraps=city_economy.stationed_troops) as scan:
            epi._seed(game,state,epi.sites(state))
            checks = [c.args[1] for c in draw.call_args_list if c.args[2]=='entry']
            self.assertEqual(len(checks),len(set(checks)))
            self.assertEqual(scan.call_count,1)
        self.assertEqual(epi.sites(state)[key]['cause'],'flood')
        state.turn += 1
        state.day = 11
        self.assertFalse(epi.background(state))
        state.extension['road_disasters']['version'] = 17
        state.turn, state.day = 4,1
        self.assertFalse(epi.background(state))

    def test_canal_worker_forecast_cache_and_completion(self):
        case = campaign('208-10',version=18)
        game = case.session.game
        s = case.at(1)
        key = 'danyang'
        population = recovery._population(s,key)['population']
        game._ai_routes = (game.catalog.data,{})
        with grain_units.using(s), patch.object(city_development, 'adjust_income',
                wraps=city_development.adjust_income) as compute:
            dates = [(245,7),(245,8),(246,5),(246,6)]
            self.assertEqual([canals.workers(key,d) for d in dates], [0,10000,10000,0])
            a,b,c,d = [city_economy.monthly_income(game,key,s,date=date) for date in dates]
            self.assertEqual(compute.call_count,2)
            self.assertEqual((a,b),(d,c))
            self.assertLess(b['grain'],a['grain'])
            self.assertEqual(b['gold'],a['gold'])
            self.assertEqual(recovery._population(s,key)['population'],population)
            print('canal',key,population,a,b)
            s.extension['road_disasters']['version'] = 17
            self.assertEqual(city_economy.monthly_income(game,key,s,date=dates[1]),a)

    def test_proportional_migration_bounded_by_both_towns(self):
        case = campaign('208-10',version=18)
        s = case.at(1)
        game = case.session.game
        a,b = 'nanjun','henan'
        recovery.sites(s).clear()
        recovery._population(s,a)['population'] = 102000
        recovery._population(s,b)['population'] = 80000
        s.cities[b].grain = 10000
        before = people(s)
        refugees.displace(s,a,'war',2000)
        self.assertEqual((recovery.batch(s,a),recovery.batch(s,b)),(1000,800))
        with patch.object(game,'_known_routes',return_value=[{'mode':'land','from':a,'to':b}]) as scan:
            s.turn += 1
            refugees.advance(game,s,{})
            self.assertEqual(scan.call_count,1)
            self.assertEqual(recovery.sites(s)[a]['flight']['transit'],dict(target=b,people=800))
            recovery.validate(s,s.extension['road_disasters'])
            s.turn += 1
            refugees.advance(game,s,{})
            self.assertEqual(recovery._population(s,b)['population'],80800)
            self.assertEqual(people(s),before)
            self.assertEqual(scan.call_count,2)


class TransportTests(TestCase):
    def relief(self, version=18, mode='regional'):
        game = transport.CoordinationTests().game(
            version=30412, capacity=True, regional_market_rules_version=301,
            regional_trade_automation=True, disaster_rules_version=version,
            public_granary_version=1, strategic_granary_rules_version=3021,
            ai_logistics_strategy_version=212)
        s = game.state
        s.phase = 'ai'
        owner = 'wu'
        target = s.cities['danyang']
        for city in s.cities.values():
            if city.owner == owner:
                city.grain,city.gold = 5000,3000
        target.grain = target.gold = 0
        s.cities['wujun'].grain = 5100
        recovery._population(s,target.id).update(land=0,governance=0)
        s.soldiers['recruited'] += 30000-target.reserves
        target.reserves = 30000
        with grain_units.using(s):
            logistics.prepare_ai(game,s,owner)
            if mode != 'regional':
                for key in s.cities:
                    stock = grain_market.available(s,key,'buy')
                    if key != target.id and stock:
                        grain_market.transfer(s,key,'buy',stock)
            if mode == 'gold':
                s.cities['poyang'].grain = 3070
                s.cities['yuzhang'].grain = 3100
            policies = {k:deepcopy(r['policy']) for k,r in logistics._pool(s)['cities'].items()}
            before = command_books.remaining(s,owner)
            events = []
            with coordination.observing(lambda event,r:events.append(r) if event=='dispatch' else None):
                coordination.run(game,s,owner,'urgent')
                self.assertFalse(coordination.run(game,s,owner,'urgent'))
                self.assertEqual(policies,{k:r['policy'] for k,r in logistics._pool(s)['cities'].items()})
                self.assertEqual(len(events),int(version==18))
                if version==17:
                    self.assertFalse(any(logistics._inbound(s,target.id).values()))
                    return
                self.assertLess(command_books.remaining(s,owner),before)
                convoy, = logistics._pool(s)['convoys']
                self.assertEqual(convoy['target'],target.id)
                self.assertEqual((target.gold,target.grain),(0,0))
                cargo = deepcopy(convoy['cargo'])
                if mode=='regional':
                    self.assertEqual((events[0]['channel'],convoy['source']),('regional','yuzhang'))
                    self.assertGreater(cargo['grain'],0)
                else:
                    self.assertEqual((events[0]['channel'],convoy['source']),('ordinary','poyang'))
                    self.assertEqual(cargo['gold'],85)
                    self.assertEqual(cargo['grain']==0,mode=='gold')
                coordination.validate(s)
                grain_market.validate(s)
                for _ in range(8):
                    game._complete_turn(s)
                    opening = (target.gold,target.grain)
                    logistics.process_arrivals(game,s)
                    if convoy['delivery_done']:
                        break
                self.assertTrue(convoy['delivery_done'])
                self.assertEqual(target.gold-opening[0],cargo['gold'])
                self.assertEqual(target.grain-opening[1],convoy['delivered']['grain'])
                print('shipment',mode,convoy['source'],cargo,s.turn,convoy['delivered'])
                if mode!='regional':
                    s.phase = 'ai'
                    events.clear()
                    coordination.run(game,s,owner,'urgent')
                    local = [r for r in events if r['target']==target.id and r['channel']=='local']
                    self.assertEqual(len(local),1)
                    self.assertGreater(local[0]['immediate_received'],0)
                    self.assertLess(target.gold,opening[0]+cargo['gold'])
                    print('local',mode,local[0]['immediate_received'])
                    grain_market.validate(s)

    def test_rear_purchase_and_legacy_policy(self):
        self.relief(version=17)
        self.relief()

    def test_gold_and_food_then_purchase(self):
        self.relief(mode='mixed')

    def test_gold_only_then_purchase(self):
        self.relief(mode='gold')


class LabTests(TestCase):
    def test_attach_to_started_survey_and_reopen_at_new_speed(self):
        from remake.session import CampaignSession
        session = CampaignSession([transport.ROOT / 'game/data/campaigns/208-10.json'])
        payload = dict(faction='wei', seed=1, disaster_rules_version=18)
        session.command('new', payload, 0)
        before = session.game.catalog
        lab = Bench(session)
        current = session.game.catalog
        self.assertIsNot(current, before)
        self.assertIs(current.test_rates, lab.rates)
        self.assertEqual(current.sha256, current.data['travel_rules']['geometry_sha256'])
        self.assertEqual(lab.snapshot()['active_speed'], 100)
        saved = session.export_save()
        session.load_save(saved, session.revision)
        self.assertIs(session.game.catalog, current)
        lab.apply(dict(revision=session.revision, rates={**lab.rates, 'speed': 200}))
        self.assertEqual(lab.snapshot()['active_speed'], 100)
        lab.start(payload, lambda: session.command('new', payload, session.revision))
        self.assertEqual(lab.snapshot()['active_speed'], 200)
        self.assertNotEqual(session.game.catalog.sha256, current.sha256)
        with self.assertRaises(GameError):
            session.load_save(saved, session.revision)

    def test_speed_locked_save_and_real_departure(self):
        with using_backend('python'):
            case = campaign('208-10',version=18)
            session = case.session
            original = session.export_save()
            lab = Bench(session)
            for speed,days in ((100,11),(200,6),(73,15)):
                lab.apply(dict(revision=session.revision,rates={**lab.rates,'speed':speed}))
                lab.start({},lambda:case.open(1,18,'wei'))
                state = case.at(5)
                quote = session.game._travel_path(state,'nanjun','jiangxia','wei','land',adjacent=True)
                self.assertEqual(quote['days'],days)
                case.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
                case.reload(True)
                save = session.export_save()
                lab.apply(dict(revision=session.revision,rates={**lab.rates,'speed':150}))
                self.assertEqual(lab.snapshot()['active_speed'],speed)
                with self.assertRaises(GameError):
                    lab.start(save,lambda:session.load_save(save,session.revision))
                self.assertEqual(session.export_save(),save)
                self.assertEqual(lab.snapshot()['active_speed'],speed)
                with self.assertRaises(GameError):
                    session.load_save(original,session.revision)
                print('march',speed,days)

    def test_live_rate_flows_into_next_monthly_credit_once(self):
        case = campaign('208-10',version=18,public_granary_version=1)
        lab = Bench(case.session)
        game = case.session.game
        s = case.at(3)
        key = 'danyang'
        with grain_units.using(s):
            before = city_economy.monthly_income(game,key,s,date=(208,11))
            lab.apply(dict(revision=case.session.revision,rates={**lab.rates,'grain':200,'outbreak':0}))
            quote = city_economy.monthly_income(game,key,s,date=(208,11))
        self.assertEqual(quote['grain'],before['grain']*2)
        self.assertGreater(quote['grain'],0)
        with patch.object(public_granary,'credit_crop',wraps=public_granary.credit_crop) as credit:
            case.at(4)
            roads.settle(game,s)
            case.session.view()
            self.assertEqual([c.args[3] for c in credit.call_args_list if c.args[2].id==key], [quote['grain']])
        print('monthly',key,before['grain'],quote['grain'])

    def test_all_route_types(self):
        case = campaign('208-10',version=18)
        game = case.session.game
        data = game.catalog.data
        routes = list(game._known_routes(game.state))
        totals = {}
        with using_backend('python'):
            for road in routes:
                a,b = road['from'],road['to']
                if not route_hazards.route_allowed(data,road,a,b):
                    a,b = b,a
                if not route_hazards.route_allowed(data,road,a,b):
                    continue
                def duration(rate):
                    data['_test_speed'] = rate
                    leg = route_hazards.evaluate_leg(data,road,a,b,10)
                    parts = logistics_rules.leg_parts(leg,data['travel_rules'])
                    self.assertTrue(all(ticks >= 0 for _,ticks in parts),road['id'])
                    self.assertEqual(sum(ticks for _,ticks in parts),leg['days']*logistics_rules.DAY_TICKS)
                    return leg['days']
                slow,normal,fast = [duration(i) for i in (50,100,300)]
                self.assertTrue(0 < fast <= normal <= slow,(road['id'],slow,normal,fast))
                totals[road['mode']] = totals.get(road['mode'],0)+1
        self.assertEqual(set(totals),{'land','river','sea'})
        print('routes',totals)

    def test_no_panel_in_production_or_static_release(self):
        from build_web import static_allowlist
        self.assertFalse({'test-lab.js','test-lab.css'} & static_allowlist().keys())
        handler = make_handler(None,{},'',{'/':('index.html','text/html')})
        with GameHTTPServer(('127.0.0.1',0),handler) as server:
            thread = Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                for path,code in (('/',200),('/api/test-rates',404),('/test-lab.js',404)):
                    conn = HTTPConnection(*server.server_address,timeout=5)
                    conn.request('GET',path)
                    response = conn.getresponse()
                    self.assertEqual(response.status,code)
                    self.assertNotIn(b'test-lab.js',response.read())
                    conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)
