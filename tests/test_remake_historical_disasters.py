"""Disaster 1.8 integration samples use real scenario clocks, orders and saves."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import test_remake_regional_hazards as fixtures
from remake import city_economy, facilities, historical_disasters as hist, road_disasters, treasures
from remake import grain_market, public_granary, regional_hazards as weather
from remake.campaign import digest
from remake.historical_fronts import FRONTS
from remake.errors import GameError
from campaign_fixtures import CompiledRoadSession

ROOT = Path(__file__).resolve().parents[1]


def campaign(name, seat='wei', version=9, **options):
    case = fixtures.Regional()
    case.session = CompiledRoadSession([ROOT/'game/data/campaigns'/(name+'.json')], record_journal=False)
    case.open(1, version, seat, **options)
    return case


class HistoricalDisasters(TestCase):
    def test_compound_famine_zero_income_once_then_recovery(self):
        # The extra 2,819 active troops cost 507 more in June and 508
        # more in July after the famine reduces reserves. Crops are unchanged.
        self.check_famine_grain(28_908, 27_570)

    def test_prior_fronts_keep_the_same_disaster_receipts(self):
        with patch.dict(FRONTS, clear=True):
            self.check_famine_grain(29_754, 28_585)
            self.check_chibi_arrival(1_123, daily_points=16)
            self.check_epidemics(2_001)

    def check_famine_grain(self, before_harvest, after_harvest):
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
            self.assertEqual(state.cities['jiyin'].grain,before_harvest)
            self.assertEqual(weather.crop_percent(state,'jiyin',(194,8)),100)
            self.assertEqual(weather.crop_percent(state,'jiyin',(194,9)),0)
            self.assertEqual(weather.crop_percent(state,'jiangxia',(194,7)),0)
            with patch.object(public_granary,'credit_crop',wraps=public_granary.credit_crop) as store:
                state = case.at(7)
                deposits = [c.args[3] for c in store.call_args_list if c.args[2].id=='jiyin']
                self.assertEqual(deposits,[0])
            self.assertEqual(grain_market.row(state,'jiyin')['monthly_supply'],1000)
            self.assertEqual(state.cities['jiyin'].grain,after_harvest)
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
        self.check_chibi_arrival(5_830, daily_points=32)

    def check_chibi_arrival(self, strength, *, daily_points):
        case = campaign('208-10')
        sick = (strength + 9) // 10
        state = case.at(5)  # Two travel turns to Jiangxia.
        self.assertEqual(state.officers[100].troops,strength)
        case.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
        case.advance()
        self.assertNotEqual(case.session.game.state.phase,'arrivals')
        case.advance()
        state = case.session.game.state
        self.assertEqual(state.phase,'arrivals')
        self.assertEqual(state.officers[100].troops,strength - sick)
        self.assertEqual(hist.view(state)[0]['cities']['jiangxia']['troops'],sick)
        case.reload(True)
        case.order('arrivals')
        state = case.session.game.state
        battle = state.battle
        self.assertEqual(battle['target'],'jiangxia')
        for day in range(1,5):
            points = battle['extended']['tactical']['points']
            # The two deployments arrive with 1,010 and 5,247 troops.
            # Both lose three points on days 1-3 and recover on day 4.
            self.assertEqual(points, dict(attackers=daily_points - (3 if day <= 3 else 0), defenders=20))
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
        # One ceiling per officer, including the separate Yiling garrison.
        self.check_epidemics(9_605)

    def check_epidemics(self, chibi_losses):
        for scenario,turn,kind,people,troops in (
                ('208-10',7,'chibi',0,chibi_losses), ('217-07',13,'jianan',10100,0)):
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
