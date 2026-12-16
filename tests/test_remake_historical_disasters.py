"""Disaster 1.8 integration samples use real scenario clocks, orders and saves."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_remake_regional_hazards as fixtures
from remake import city_economy, facilities, historical_disasters as hist, road_disasters, treasures
from remake import grain_market, public_granary, regional_hazards as weather
from remake.campaign import digest
from remake.errors import GameError
from remake.session import CampaignSession

ROOT = Path(__file__).resolve().parents[1]


def campaign(name, seat='wei', version=9, **options):
    case = fixtures.Regional()
    case.session = CampaignSession([ROOT/'game/data/campaigns'/(name+'.json')], record_journal=False)
    case.open(1, version, seat, **options)
    return case


class HistoricalDisasters(TestCase):
    def test_compound_famine_zero_income_once_then_recovery(self):
        # Real July sequence. No replacement of the generator or crop ledger.
        for seat in ('wei','observer'):
            case = campaign('194-06',seat,version=11)
            case.open(151514,11,seat,public_granary_version=1)
            s = case.session
            with patch.object(weather,'advance',wraps=weather.advance) as advance:
                for turn,loss,grain in ((4,84,237),(5,92,118),(6,100,0)):
                    state = case.at(turn)
                    game = s.game
                    before = s.export_save()
                    for _ in range(2):
                        road_disasters.settle(game,state)
                        projection = s.view()['catalog']['map_regional']
                        self.assertTrue(projection['compound'])
                        city = projection['cities']['jiyin']
                        self.assertEqual(city['total_crop'],loss)
                        self.assertEqual(city['crop'],{4:9,5:17,6:26}[turn])
                        self.assertEqual(city_economy.monthly_income(game,'jiyin',state)['grain'],grain)
                    self.assertEqual(before,s.export_save())
                    case.reload(True)
                self.assertEqual(advance.call_count,5)
            state = s.game.state
            self.assertEqual(state.cities['jiyin'].grain,29754)
            self.assertEqual(weather.crop_percent(state,'jiyin',(194,8)),100)
            self.assertEqual(weather.crop_percent(state,'jiyin',(194,9)),0)
            self.assertEqual(weather.crop_percent(state,'jiangxia',(194,7)),0)
            with patch.object(public_granary,'credit_crop',wraps=public_granary.credit_crop) as store:
                state = case.at(7)
                deposits = [c.args[3] for c in store.call_args_list if c.args[2].id=='jiyin']
                self.assertEqual(deposits,[0])
            self.assertEqual(grain_market.row(state,'jiyin')['monthly_supply'],1000)
            self.assertEqual(state.cities['jiyin'].grain,28585)
            self.assertEqual(weather.crop_percent(state,'jiyin',(194,8)),0)
            self.assertEqual(city_economy.monthly_income(s.game,'jiyin',state)['grain'],1486)
            case.reload()
            self.assertEqual(grain_market.row(case.at(10),'jiyin')['monthly_supply'],1594)
            case.reload(True)

    def test_illustrated_harvest_preserves_historical_floor_and_report(self):
        case = campaign('194-06','wei',version=10)
        state = case.at(4)
        game = case.session.game
        events = [r['details']['episode'] for r in state.extension['events']['items'] if r['kind']==hist.EVENT]
        self.assertEqual(events,['swarm','famine'])
        normal = city_economy._normal_income(game,'jiyin',state,(194,7),None)['grain']
        self.assertEqual(city_economy.monthly_income(game,'jiyin',state)['grain'],normal//4)
        case.reload(True)
        self.assertIsNone(hist.active(case.at(7)))
        case.reload()

    def test_calendar_once_player_and_observer(self):
        for seat in ('wei','observer'):
            with patch.object(hist,'advance',wraps=hist.advance) as calls:
                case = campaign('194-06',seat)
                state = case.at(4)
                s = case.session
                before = s.export_save()
                self.assertEqual([r['episode'] for r in hist.ledger(state)],['swarm','famine'])
                for _ in range(2):
                    road_disasters.settle(s.game, state)
                    self.assertEqual(s.view()['catalog']['map_chronicle'][-1]['cities']['jiyin']['recruits'],65)
                self.assertEqual(calls.call_count,4)
                self.assertEqual(before,s.export_save())
                case.reload(True)
                self.assertIsNone(hist.active(case.at(7)))
                case.reload()

    def test_famine_production_and_actual_trade(self):
        for market in (0,301):
            runs = []
            for version in (8,9):
                case = campaign('194-06',version=version,regional_market_rules_version=market)
                state = case.at(4)
                game = case.session.game
                city = state.cities['jiyin']
                town = state.extension['facilities']['cities'][city.id]['town']
                price = facilities._trade_quote(game,state,city,town,'buy')['rate']
                runs.append((price,city.grain,city.reserves))
                if version==9:
                    normal = city_economy._normal_income(game,city.id,state,(194,7),None)['grain']
                    self.assertEqual(city_economy.monthly_income(game,city.id,state)['grain'],normal//4)
                    self.assertEqual(hist.premium(state,'jiangxia'),0)
                case.order('trade_grain',city=city.id,actor=101,direction='buy',batches=1)
                self.assertEqual(city.gold-case.session.game.state.cities[city.id].gold,price)
                case.reload(True)
            regular, affected = runs
            self.assertEqual(affected[0]-regular[0],14)
            self.assertEqual(regular[1]-affected[1],823)
            self.assertEqual(regular[2]-affected[2],65)

    def test_chibi_arrival_and_side_specific_grant(self):
        case = campaign('208-10')
        state = case.at(6)
        self.assertEqual(state.officers[100].troops,1135)
        case.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
        case.advance()
        state = case.session.game.state
        self.assertEqual(state.phase,'arrivals')
        self.assertEqual(state.officers[100].troops,1021)
        self.assertEqual(hist.view(state)[0]['cities']['jiangxia']['troops'],114)
        case.reload(True)
        case.order('arrivals')
        state = case.session.game.state
        battle = state.battle
        self.assertEqual(battle['target'],'jiangxia')
        for day in range(1,5):
            points = battle['extended']['tactical']['points']
            self.assertEqual(points,dict(attackers=13 if day<=3 else 16,defenders=20))
            if day<4:
                points.update(attackers=0,defenders=0)
                for _ in range(2):
                    case.session.game._end_tactical_side(state)
                # Mirror the command wrapper after forcing both sides to pass.
                treasures.synchronize(case.session.game, state)
        case.reload(True)
        case.order('retreat',battle_id=battle['id'])
        case.order('settle',battle_id=battle['id'])
        case.reload()

    def test_chibi_garrisons_and_jianan_civilians(self):
        for scenario,turn,kind,people,troops in (
                ('208-10',7,'chibi',0,2025), ('217-07',13,'jianan',10100,0)):
            case = campaign(scenario)
            self.assertEqual(hist.ledger(case.at(turn-1)),[])
            state = case.at(turn)
            receipt, = hist.ledger(state)
            self.assertEqual(receipt['episode'],kind)
            self.assertEqual(hist.details(receipt)['people'],people)
            self.assertEqual(hist.details(receipt)['troops'],troops)
            for city, (before,_,_) in receipt['basis'].items():
                if before:
                    self.assertEqual(state.extension['city_development']['cities'][city]['population'],
                                     before - before*2//10000*100)
            case.reload(True)
            self.assertEqual(hist.ledger(case.at(turn+1)),[receipt])

    def test_changed_receipts_rejected_atomically(self):
        case = campaign('194-06')
        case.at(4)
        s = case.session
        original = s.export_save()
        for mutation in ('missing','duplicate','place','date','people','recruits'):
            altered = deepcopy(original)
            ext = altered['state']['extension']
            rows = ext['road_disasters']['chronicle']
            if mutation=='missing':
                rows.pop()
            elif mutation=='duplicate':
                rows.append(deepcopy(rows[-1]))
            elif mutation=='place':
                rows[-1]['basis']['jiangxia'] = rows[-1]['basis'].pop('jingzhao')
            elif mutation=='date':
                rows[-1]['turn'] -= 1
            else:
                event = next(r for r in ext['events']['items'] if r['kind']==hist.EVENT and r['turn']==4)
                event['details'][mutation] += 100
            del altered['checksum']
            altered['checksum'] = digest(altered)
            with self.assertRaises(GameError):
                s.load_save(altered,s.revision)
            self.assertEqual(s.export_save(),original)
