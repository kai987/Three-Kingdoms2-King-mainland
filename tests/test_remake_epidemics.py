"""Disaster 1.14. Exercise the common clock, incoming journeys and paid orders."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from test_remake_historical_disasters import campaign
from test_remake_disaster_response import books, proposals, submit
from remake import (city_economy, disaster_response, epidemics as epi, historical_disasters as hist,
                    refugees, road_disasters as roads, seismic_damage, seismic_field, seismic_recovery as recovery)
from remake.campaign import digest
from remake.errors import GameError


class Epidemics(TestCase):
    def test_jianan_once_per_turn_both_seats_and_expiry(self):
        for seat in ('wei','observer'):
            case = campaign('217-07',seat,version=15)
            s = case.session
            case.at(12)
            with patch.object(epi,'advance',wraps=epi.advance) as advance:
                state = case.at(13)
                saved = s.export_save()
                receipt = hist.ledger(state)[-1]
                self.assertEqual(hist.details(receipt)['people'],0)
                expected = {k:v[0]*6//10000*100 for k,v in receipt['basis'].items()}
                self.assertEqual(len(expected),7)
                for _ in range(2):
                    roads.settle(s.game,state)
                    projection = s.view()['catalog']['map_epidemics']['cities']
                    self.assertEqual(projection['wei']['phases'],['latent'])
                    self.assertEqual(projection['wei']['remaining'],11)
                    self.assertEqual(projection['wei']['lost'],0)
                self.assertEqual(saved,s.export_save())
                case.reload(True)
                for turn,phase in ((16,'spread'),(19,'peak'),(22,'decline'),(24,'decline')):
                    state = case.at(turn)
                    self.assertEqual(epi.view(state)['cities']['wei']['phases'],[phase])
                self.assertEqual(advance.call_count,12)
                self.assertEqual({k:epi.sites(state)[k]['lost'] for k in expected},expected)
                self.assertEqual(epi.view(state)['cities']['wei']['available'],[])
                case.reload()
                self.assertFalse(epi.view(case.at(27))['cities']['wei']['phases'])
                self.assertNotIn('wei',epi.sites(case.at(28)))
                case.reload(True)

    def test_five_bands_all_durations_carry_and_caps(self):
        for lo,hi,minimum,maximum in epi.BANDS:
            for duration in range(lo,hi+1):
                for rate in (minimum,maximum):
                    row = dict(basis=100000,rate=rate,duration=duration)
                    total = carry = 0
                    phases = set()
                    for i in range(duration):
                        phases.update(epi._phases(row,i))
                        amount, carry = epi._payment(row,i,100,100000-total,carry)
                        total += amount
                        self.assertEqual(amount%100,0)
                    self.assertEqual(phases,set(epi.PHASES))
                    self.assertEqual(total,rate*10)
        self.assertEqual(epi._payment(row,40,100,199,0)[0],100)
        self.assertEqual(epi._payment(row,40,100,0,0)[0],0)

    def test_paid_care_and_isolation_repeat_declined_and_replay(self):
        case = campaign('217-07',version=15)
        s = case.session
        city = case.at(13).cities['wei']
        orders = [p for p in proposals(s) if p['city']=='wei' and p['kind']=='epidemic_response']
        self.assertEqual([o['payload']['action'] for o in orders],['care','isolate'])
        submit(s,orders[0])
        state = s.game.state
        self.assertEqual((city.gold-state.cities['wei'].gold,books(state,'wei')['used']),(60,1))
        self.assertEqual(epi.view(state)['cities']['wei']['available'],[])
        snapshot = s.export_save()
        with self.assertRaises(GameError):
            submit(s,orders[1])
        self.assertEqual(snapshot,s.export_save())
        case.reload(True)
        state = case.at(14)
        self.assertEqual(epi.view(state)['cities']['wei']['available'],['isolate'])
        gold = state.cities['wei'].gold
        submit(s,orders[1])
        self.assertEqual(gold-s.game.state.cities['wei'].gold,40)
        case.reload()
        state = case.at(18)
        row = epi.sites(state)['wei']
        self.assertEqual([t[0] for t in row['ticks']],[100,50,40,40,80,100])
        self.assertFalse(epi.isolated(state,'wei'))
        case.reload(True)
        state = case.at(24)
        row = epi.sites(state)['wei']
        self.assertLess(row['lost'],row['basis']*6//10000*100)
        case.reload()

    def test_tampering_never_replaces_live_campaign(self):
        case = campaign('217-07',version=15)
        case.at(16)
        s = case.session
        saved = s.export_save()
        for field in ('missing','unpaid','credit','last','level','duration','basis','care','ticks','cause'):
            changed = deepcopy(saved)
            rows = changed['state']['extension'][roads.POOL][epi.FIELD]
            if field == 'missing':
                del rows['wei']
            elif field == 'unpaid':
                rows['wei'].update(ordered=16,care=19)
            elif field == 'ticks':
                rows['wei']['ticks'][0][0] = 50
            elif field == 'cause':
                rows['wei']['cause'] = 'luoyang'
            else:
                rows['wei'][field] += 100 if field=='basis' else 1
            del changed['checksum']
            changed['checksum'] = digest(changed)
            with self.assertRaises(GameError,msg=field):
                s.load_save(changed,s.revision)
            self.assertEqual(s.export_save(),saved)

    def test_columns_one_scan_no_double_hop_and_defence_floor(self):
        for version in (15,16):
            with self.subTest(version=version):
                self._check_columns(version)

    def _check_columns(self,version):
        case = campaign('217-07',version=version)
        state = case.at(16)
        game = case.session.game
        a,b,c,d,e,f = 'wei','hepu','cangwu','nanjun','jiangxia','changsha'
        pool = state.extension[roads.POOL]
        pool['field']['moves'] = [dict(origin=a,target=b,people=200),dict(origin=b,target=c,people=100)]
        for key in (b,c,d,e,f):
            state.extension['facilities']['cities'][key]['preparedness'] = 100
        def journey(target,days=5):
            return dict(source=a,target=target,quote=dict(days=5),arrival_turn=state.turn,
                        supply=dict(elapsed_days=days,closed_tick=None))
        state.extension['travel']['marches'] = [
            dict(journey(d),source=f,journey_source=a),journey(f,4),
            dict(journey(f),checked_turn=15,departure_turn=12),dict(journey(f),journey_source=d)]
        state.extension['logistics']['convoys'] = [dict(target=e,journeys=[journey(e)])]*2
        rows = epi.sites(state)
        self.assertTrue({b,c,d,e,f}.isdisjoint(rows))
        with patch.object(seismic_field,'columns',wraps=seismic_field.columns) as columns, \
                patch.object(city_economy,'stationed_troops',return_value={}) as troops, \
                patch.object(epi,'_draw',return_value=0) as draw:
            epi._seed(game,state,rows)
            self.assertEqual((columns.call_count,troops.call_count),(1,1))
            self.assertEqual(sum(call.args[1:]==(e,'entry') for call in draw.call_args_list),1)
        self.assertEqual([rows[k]['cause'] for k in (b,d,e)],['refugees','march','convoy'])
        self.assertNotIn(c,rows)
        self.assertNotIn(f,rows)
        self.assertEqual({rows[k]['origin'] for k in (b,d,e)},{a})

    def test_in_transit_isolation_returns_people_and_prevents_departure(self):
        case = campaign('208-10',version=15)
        case.open(2,15,'wei')
        state = case.at(2)
        camp = recovery.sites(state)['hepu']
        self.assertEqual(camp['flight']['transit'],dict(target='cangwu',people=200))
        epi.start(state,'hepu','camp',pressure=4)
        epi.sites(state)['hepu']['isolate'] = 5
        state.turn += 1
        refugees.advance(case.session.game,state,{})
        self.assertIsNone(camp['flight']['transit'])
        self.assertEqual((camp['waiting'],camp['moved']),(200,{}))

    def test_real_quake_and_completed_column(self):
        for version in (15,16):
            case = campaign('190-01','dong_zhuo',version=version)
            case.open(24670,version,'dong_zhuo',public_granary_version=1)
            self.assertNotIn('jingzhao',epi.sites(case.at(1)))
            state = case.at(2)
            self.assertEqual(epi.sites(state)['jingzhao']['cause'],'quake')
            self.assertEqual(len(epi.sites(state)['jingzhao']['ticks'][0]), 3 if version == 16 else 2)
            case.reload(True)
        case = campaign('208-10',version=15)
        case.at(6)
        case.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
        self.assertFalse(epi._contacts(case.session.game.state,{'nanjun'}))
        case.advance()
        contacts = epi._contacts(case.session.game.state,{'nanjun'})
        self.assertEqual(contacts,{'jiangxia':{('march','nanjun')}})
        case.reload(True)

    def test_legacy_chibi_and_real_turn_commands(self):
        case = campaign('208-10',version=14)
        state = case.at(7)
        expected = hist.details(hist.ledger(state)[-1])
        self.assertNotIn(epi.FIELD,state.extension[roads.POOL])
        self.assertNotIn('map_epidemics',case.session.view()['catalog'])
        case.reload(True)
        for seat in ('wei','observer'):
            case = campaign('208-10',seat,version=15)
            state = case.at(7)
            self.assertEqual(hist.details(hist.ledger(state)[-1]),expected)
            self.assertTrue(any(r['cause']=='chibi' for r in epi.sites(state).values()))
            with patch.object(epi,'advance',wraps=epi.advance) as advance:
                if seat=='observer':
                    case.order('observe_turn')
                else:
                    case.order('end_turn')
                    case.order('ai',turn=7)
                self.assertEqual(advance.call_count,1)
                self.assertEqual(case.session.game.state.turn,8)
                case.reload(True)

    def test_ai_uses_same_service_and_quake_does_not_double_debit(self):
        case = campaign('217-07','observer',version=15)
        state = case.at(13)
        state.phase = 'ai'
        with patch.object(epi,'execute',wraps=epi.execute) as act:
            disaster_response.run_ai(case.session.game,state)
            self.assertGreater(act.call_count,0)
            cities = [call.args[2]['city'] for call in act.call_args_list]
            self.assertEqual(len(cities),len(set(cities)))
            for key in cities:
                self.assertEqual(epi.sites(state)[key]['ordered'],13)
        before = dict(seismic_damage.MAXIMUM,population=100000,preparedness=0)
        offset = dict(monthly='',grain=0,damage=0,people=0,level=0)
        current,_,_ = seismic_damage.estimate(0,0,{'illness'},before,offset,[],revised=True,gradual=True)
        legacy,_,_ = seismic_damage.estimate(0,0,{'illness'},before,offset,[],revised=True)
        self.assertEqual((current['dead'],legacy['dead']),(0,900))

    def test_luoyang_calendar_and_real_transport_contact(self):
        case = campaign('263-05','observer',version=15)
        game = case.session.game
        state = game.state
        state.year,state.month,state.day = 275,12,1
        people = recovery._population(state,'henan')
        people['population'] = 100000
        hist.advance(game,state)
        hist.validate(game,state)
        self.assertEqual(people['population'],100000)
        self.assertEqual(hist.view(state)[0]['cities']['henan']['schedule'],24)
        for index in range(24):
            state.turn = 1+index
            epi.advance(game,state)
        self.assertEqual(people['population'],85000)
        self.assertEqual(epi.sites(state)['henan']['lost'],15000)

        case = campaign('190-01','liu_yan',version=15)
        case.order('dispatch_transport',source='hanzhong',target='zitong',officers=[937],
                   route_mode='land',cargo=dict(gold=100,grain=900,reserves=100))
        seen = []
        for _ in range(10):
            case.advance()
            state = case.session.game.state
            contacts = epi._contacts(state,{'hanzhong'})
            if contacts:
                self.assertEqual(contacts,{'zitong':{('convoy','hanzhong')}})
                seen.append(state.turn)
            if state.phase=='arrivals':
                case.order('arrivals')
            if not any(seismic_field.columns(case.session.game.state)):
                break
        self.assertEqual(len(seen),1)
        case.reload(True)


class RegionalEpidemics(TestCase):
    def test_wave_clock_and_replay(self):
        case = campaign('217-07', version=16)
        session = case.session
        case.at(12)

        def checked(fn):
            def settle(game, state):
                rng = deepcopy(state.rng)
                fn(game, state)
                self.assertEqual(state.rng, rng)
            return settle

        with patch.object(hist, 'advance', wraps=checked(hist.advance)) as history, \
                patch.object(epi, 'advance', wraps=checked(epi.advance)) as advance:
            for turn, count, sample in ((13, 8, 'wei'), (16, 20, 'henan'), (19, 34, 'hefei')):
                state = case.at(turn)
                saved = session.export_save()
                rows = epi.sites(state)
                receipt = hist.ledger(state)[-1]
                self.assertEqual(len(receipt['basis']), count)
                self.assertEqual(set(rows), set(receipt['basis']))
                self.assertEqual(rows[sample]['start'], turn)
                self.assertEqual(rows[sample]['basis'], rows[sample]['ticks'][0][1])
                self.assertEqual(rows[sample]['basis'], receipt['basis'][sample][0])
                self.assertEqual(len(rows['wei']['ticks']), turn-12)
                roads.settle(session.game, state)
                session.view()
                self.assertEqual((advance.call_count, history.call_count), (turn-12, turn-12))
                self.assertEqual(session.export_save(), saved)
                case.reload(True)
        state = session.game.state
        self.assertEqual(len(hist.ledger(state)), 1)
        current = epi.view(state)['cities']
        self.assertEqual([current[k]['phases'][0] for k in ('wei','henan','hefei')],
                         ['peak','spread','latent'])
        self.assertEqual(current['wei']['rate_percent'], 2.2)
        periods = hist.view(state)[-1]['cities']
        self.assertEqual([(periods[k]['year'],periods[k]['month']) for k in ('wei','henan','hefei')],
                         [(217,11),(217,12),(218,1)])
        self.assertTrue({'xiangyang','jiangxia','jingzhao','guangling','qi'} <= set(current))
        for turn, present in ((28, {'henan','hefei'}), (31, {'hefei'}), (34, set())):
            state = case.at(turn)
            self.assertEqual({k for k in ('wei','henan','hefei')
                              if epi.sites(state).get(k,{}).get('cause') == 'jianan'}, present)
            case.reload(True)

    def test_dynamic_population_credit_orders_and_distress(self):
        case = campaign('217-07', version=16)
        state = case.at(13)
        district = state.extension['city_development']['cities']['wei']
        start = epi.sites(state)['wei']
        self.assertEqual(start['last'], start['basis']*2//100000*100)
        self.assertEqual(epi._hardship(state,'wei'), 100)
        with patch.object(recovery,'sites',return_value={'wei':{'waiting':500}}):
            self.assertEqual(epi._hardship(state,'wei'), 125)
            with patch.object(state.cities['wei'], 'grain', 0):
                self.assertEqual(epi._hardship(state,'wei'), 150)
        # A controlled influx after the first payment. The next turn must
        # use the increased resident count and yesterday's unrounded carry.
        district['population'] = 200000
        state = case.at(14)
        row = epi.sites(state)['wei']
        self.assertEqual(row['ticks'][-1], [100,200000,100])
        self.assertEqual(row['last'],400)
        self.assertEqual(epi.view(state)['cities']['wei']['residents'],200000)
        order = next(p for p in proposals(case.session) if p['city']=='wei'
                     and p['kind']=='epidemic_response' and p['payload']['action']=='care')
        submit(case.session,order)
        state = case.session.game.state
        state.extension['city_development']['cities']['wei']['population'] = 50000
        state = case.at(15)
        row = epi.sites(state)['wei']
        self.assertEqual(row['ticks'][-1], [50,50000,100])
        self.assertEqual(row['lost'], (row['basis']*2+400000+50000)//100000*100)
        self.assertEqual(epi.view(state)['cities']['wei']['rate_percent'],0.1)
        case.reload(True)

    def test_four_phase_weights_and_short_episodes(self):
        row = dict(basis=100000,rate=1200,duration=12)
        residents = row['basis']
        carry = 0
        phases = [0]*4
        for i, rate in enumerate([2]*3+[10]*3+[22]*3+[6]*3):
            n,d = epi._fraction(row,i,100,100)
            self.assertEqual(n*1000, d*rate)
            loss, carry = epi._payment(row,i,100,residents,carry,100)
            residents -= loss
            phases[i//3] += loss
        self.assertTrue(phases[2] > phases[1] > phases[3] > phases[0] > 0)
        self.assertEqual(epi._payment(row,7,100,0,carry,150)[0],0)
        self.assertEqual(epi._payment(row,7,40,100000,0,125)[0],1100)
        for duration in range(2,73):
            row['duration'] = duration
            values = [epi._fraction(row,i,100,100) for i in range(duration)]
            self.assertEqual(sum(n for n,_ in values)*100, values[0][1]*12)

    def test_dynamic_ledger_rejects_invalid_waves_and_credits(self):
        case = campaign('217-07', version=16)
        case.at(19)
        s = case.session
        before = s.export_save()
        for field in ('wave','basis','date','hardship','credit','population','shape'):
            changed = deepcopy(before)
            pool = changed['state']['extension'][roads.POOL]
            row = pool[epi.FIELD]['jingzhao']
            if field == 'wave':
                del pool['chronicle'][-1]['basis']['hefei']
            elif field == 'basis':
                row['basis'] += 100
            elif field == 'date':
                row['start'] -= 3
            elif field == 'hardship':
                row['ticks'][0][2] = 130
            elif field == 'credit':
                row['credit'] += 1
            elif field == 'population':
                pool[epi.FIELD]['wei']['ticks'][1][1] += 100
            else:
                row['ticks'][0].pop()
            del changed['checksum']
            changed['checksum'] = digest(changed)
            with self.assertRaises(GameError,msg=field):
                s.load_save(changed,s.revision)
            self.assertEqual(s.export_save(),before)
