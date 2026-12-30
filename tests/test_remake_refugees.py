"""Disaster 1.13. Real sessions plus isolated, deterministic intake boundaries."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from test_remake_historical_disasters import campaign
from remake import (city_economy, historical_disasters as history, quake_losses, refugees,
                    road_disasters as roads, seismic_cascades, seismic_damage, seismic_recovery as recovery)
from remake.campaign import digest
from remake.errors import GameError


def people(state):
    rows = state.extension['city_development']['cities']
    camps = recovery.sites(state).values()
    return sum(r['population'] for r in rows.values()) + sum(
        r['waiting'] + (r['flight']['transit'] or {}).get('people', 0) + r['flight']['lost'] for r in camps)


class Refugees(TestCase):
    def test_both_seats_weather_departure_arrival_once_and_save(self):
        for seat in ('wei', 'observer'):
            case = campaign('208-10', seat, version=14)
            case.open(2,14,seat)
            session = case.session
            camp = recovery.sites(case.at(1))['hepu']
            self.assertEqual((camp['waiting'],camp['flight']['weather']), (200,200))
            with patch.object(recovery, '_neighbors', wraps=recovery._neighbors) as scan:
                state = case.at(2)
                before = session.export_save()
                roads.settle(session.game, state)
                for _ in range(2):
                    projection = session.view()['catalog']['facilities']['cities']['hepu']['recovery']
                    self.assertEqual(projection['flight']['transit'],dict(target='cangwu',people=200))
                    self.assertEqual((projection['waiting'],projection['grain']), (0,0))
                self.assertEqual(scan.call_count,1)
                self.assertEqual(before, session.export_save())
            case.reload(True)
            state = case.at(3)
            self.assertEqual(recovery.sites(state)['hepu']['moved'], {'cangwu':200})
            moves = session.view()['catalog']['map_field']['moves']
            self.assertEqual([m['people'] for m in moves if m['origin']=='hepu'], [200])
            case.reload()
            self.assertNotIn('hepu',[m['origin'] for m in case.at(4).extension['road_disasters']['field']['moves']])

    def test_turn_commands_and_legacy(self):
        for seat in ('wei','observer'):
            case = campaign('208-10',seat,version=14)
            case.open(2,14,seat)
            with patch.object(refugees,'advance',wraps=refugees.advance) as advance:
                if seat=='observer':
                    case.order('observe_turn')
                else:
                    case.order('end_turn')
                    case.order('ai',turn=1)
                    if case.session.game.state.phase=='arrivals':
                        case.order('arrivals')
                self.assertEqual(case.session.game.state.turn,2)
                case.reload(True)
                self.assertEqual(advance.call_count,1)
        case = campaign('208-10',version=13)
        case.open(2,13,'wei')
        self.assertNotIn('hepu',recovery.sites(case.at(2)))
        case.reload(True)

    def test_food_shortage_share_no_extra_charge_and_recovery(self):
        case = campaign('208-10',version=14)
        state = case.at(1)
        game = case.session.game
        key = 'nanjun'
        city = state.cities[key]
        pop = recovery._population(state,key)
        city.grain = 0
        pop['population'] = 50000
        city_economy.settle_turn_grain(game,state)
        row = recovery.sites(state)[key]
        self.assertEqual((pop['population'],row['flight']['hunger'],row['waiting']), (45000,4000,4000))
        self.assertEqual(recovery.quote(state, city)['grain'],0)
        state.turn += 3
        refugees._advance_home(state,key,row)
        self.assertEqual(row['waiting'],4000)
        city.grain=500
        self.assertEqual(recovery.quote(state,city)['grain'],500)
        refugees._advance_home(state,key,row)
        self.assertEqual((row['returned'],row['waiting'],pop['population']), (500,3500,45500))

    def test_battle_result_and_duplicate(self):
        case = campaign('208-10',version=14)
        case.at(5)  # Two travel turns for the 11-day land route.
        case.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
        state = case.at(7)
        battle = state.battle['id']
        case.order('retreat',battle_id=battle)
        before = recovery._population(case.session.game.state,'jiangxia')['population']
        case.order('settle',battle_id=battle)
        state = case.session.game.state
        evacuated = recovery.sites(state)['jiangxia']['flight']['war']
        self.assertGreater(evacuated,0)
        self.assertEqual(evacuated,before//10000*100)
        self.assertEqual(recovery._population(state,'jiangxia')['population'],before-evacuated)
        saved = case.session.export_save()
        case.order('settle',battle_id=battle)
        self.assertEqual(state.settled_battles.count(battle),1)
        self.assertEqual(case.session.export_save(),saved)
        case.reload(True)

    def test_border_preference_closure_and_shared_capacity(self):
        case = campaign('208-10',version=14)
        state = case.at(1)
        game = case.session.game
        ledger = recovery.sites(state)
        ledger.clear()
        a,b,c,d = 'nanjun','jiangxia','henan','chaisang'
        for k,owner in zip((a,b,c,d),('wei','wei','wei','wu')):
            state.cities[k].owner=owner
            state.cities[k].grain=1000
            recovery._population(state,k)['population']=20000
        initial=people(state)
        for k in (a,b):
            refugees.displace(state,k,'war',1000)
        state.cities[c].grain=300
        state.turn += 1
        routes=[{'mode':'land','from':src,'to':dst} for src in (a,b) for dst in (c,d)]
        def step(edges):
            with patch.object(game,'_known_routes',return_value=edges) as scan:
                refugees.advance(game,state,{})
                self.assertEqual(scan.call_count,1)
            self.assertEqual(people(state),initial)
            recovery.validate(state,state.extension[roads.POOL])
        step(routes)
        parties={row['flight']['transit']['target']:key for key,row in ledger.items()}
        self.assertEqual(set(parties),{c,d})
        self.assertEqual(ledger[parties[c]]['flight']['transit']['people'],300)
        self.assertEqual(ledger[parties[d]]['flight']['transit']['people'],500)
        state.turn += 1
        state.cities[parties[d]].grain=0
        step([r for r in routes if r['to']==c])
        self.assertEqual(recovery._population(state,c)['population'],20300)
        self.assertEqual(recovery._population(state,d)['population'],20000)
        self.assertEqual(ledger[parties[d]]['flight']['lost'],100)
        self.assertEqual(sum(row['flight']['lost'] for row in ledger.values()),100)

    def test_reject_tampered_transit_and_source_balance(self):
        case=campaign('208-10',version=14)
        case.open(2,14,'wei')
        case.at(2)
        s=case.session
        saved=s.export_save()
        for field in ('weather','lost','people','target','distant'):
            changed=deepcopy(saved)
            f=changed['state']['extension'][roads.POOL]['recovery']['hepu']['flight']
            if field=='distant':
                f['transit']['target']='henan'
            elif field in f:
                f[field]+=100
            else:
                f['transit'][field]='hepu' if field=='target' else 300
            del changed['checksum']
            changed['checksum']=digest(changed)
            with self.assertRaises(GameError):
                s.load_save(changed,s.revision)
            self.assertEqual(saved,s.export_save())

    def test_chronicle_real_jianan_and_famine(self):
        case=campaign('217-07',version=14)
        state=case.at(13)
        receipt=history.ledger(state)[-1]
        self.assertEqual(receipt['mortality'],6)
        total=sum(v[0]*6//10000*100 for v in receipt['basis'].values())
        self.assertEqual(history.details(receipt)['people'],total)
        self.assertEqual(sum(c['people'] for c in history.view(state)[-1]['cities'].values()),total)
        case.reload(True)
        case=campaign('194-06',version=14)
        state=case.at(4)
        self.assertGreater(recovery.sites(state)['jiyin']['flight']['hunger'],0)
        case.reload()

    def test_epidemic_and_displacement_pairs(self):
        for name,old,new in (('jianan',2,6),('luoyang',5,15)):
            for version,percent in ((13,old),(14,new)):
                from types import SimpleNamespace
                state=SimpleNamespace(extension={roads.POOL:dict(version=version)})
                rate=history.mortality(state,name)
                self.assertEqual(history.losses(name,[100000,0,[]],rate=rate)[0],percent*1000)
        for wet,minimum in ((True,500),(False,300)):
            self.assertEqual(seismic_cascades.illness_risk(wet,100,True),minimum)
            self.assertGreater(seismic_cascades.illness_risk(wet,99,True),minimum)
            self.assertEqual(seismic_cascades.illness_risk(wet,100,False),0)
        before = dict(seismic_damage.MAXIMUM, population=100000,reserves=10000,preparedness=0)
        offset = dict(monthly='',grain=0,damage=0,people=0,level=0)
        for revised,expected in ((False,(300,100,4,50,3)),(True,(900,200,8,100,6))):
            losses,staff,_=seismic_damage.estimate(0,0,{'illness'},before,offset,[(10000,80)],revised=revised)
            self.assertEqual((losses['dead'],losses['reserves'],losses['governance'],staff['troops'],staff['health']),expected)
        self.assertEqual(quake_losses.EVACUATIONS,(20,120,400,900))

    def test_luoyang_calendar_receipt(self):
        case=campaign('263-05','observer',version=14)
        game=case.session.game
        state=game.state
        # Isolate the event at the target calendar date, without a 12-year AI run.
        state.year,state.month,state.day=275,12,1
        pop=recovery._population(state,'henan')
        pop['population']=100000
        history.advance(game,state)
        self.assertEqual(pop['population'],85000)
        row,=history.ledger(state)
        self.assertEqual(history.details(row)['people'],15000)
        self.assertEqual(history.view(state)[0]['cities']['henan']['mortality'],15)
        history.validate(game,state)

    def test_real_quake_ledger_and_replay(self):
        case=campaign('190-01','dong_zhuo',version=14)
        case.open(24670,14,'dong_zhuo')
        before=case.at(1)
        self.assertGreater(recovery.sites(before)['jingzhao']['displaced'],500)
        case.reload()
        case.at(4)
        case.reload(True)

    def test_illness_even_at_full_protection_requires_the_camp(self):
        case=campaign('208-10',version=14)
        catalog=case.session.game.catalog
        for water,expected in (('flood',500), ('drought',300)):
            for waiting in (0,500):
                hit=seismic_cascades.Exposure()
                timers={'water':2}
                with patch.object(seismic_cascades,'chance',return_value=True) as chance:
                    seismic_cascades.local(catalog,2,2,4,'henan',hit,{'water':3},timers,
                        dict(waiting=waiting,damage=5,cutoff=False),100,water=water,revised=True)
                    if waiting:
                        chance.assert_called_once_with(2,2,'henan','illness',expected)
                        self.assertEqual(hit.causes,{'illness'})
                        self.assertNotIn('water',timers)
                    else:
                        chance.assert_not_called()
                        self.assertEqual(hit.causes,set())
