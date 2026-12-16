"""Scheduled event acceptance receipts. No AI orders or online services."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_remake_historical_disasters import campaign
from remake import historical_disasters as history, facilities, city_economy


def record(**values):
    print(json.dumps(values, sort_keys=True, ensure_ascii=False, separators=(',',':')), flush=True)


def sample(directory):
    scenarios = (
        ('191-10', 'observer', [(91,'sanfu'),(94,'sanfu'),(97,'swarm'),(100,'famine'),(103,None)]),
        ('194-06', 'wei', [(1,'swarm'),(4,'famine'),(7,None)]),
        ('208-10', 'wei', [(6,None),(7,'chibi'),(10,None)]),
        ('217-07', 'wei', [(12,None),(13,'jianan'),(16,None)]),
        ('263-05', 'observer', [(453,None),(454,'luoyang'),(457,None)]),
    )
    for scenario,seat,points in scenarios:
        case = campaign(scenario, seat)
        source = ROOT / 'game/data/campaigns' / (scenario+'.json')
        for turn, expected in points:
            t = case.at(turn)
            case.assertEqual(t.turn,turn)
            active = history.active(t)
            case.assertEqual(active,history.EPISODES.get(expected))
            case.reload(True)
            case.assertEqual(t.extension['road_disasters']['settled_turn'],turn)
            if active:
                receipt = history.ledger(t)[-1]
                e = history.details(receipt)
                if directory and active.month == t.month and (scenario != '191-10' or expected == 'sanfu'):
                    with (directory / (expected+'.json')).open('x',encoding='utf-8') as stream:
                        json.dump(case.session.export_save(compact=True),stream,ensure_ascii=False,separators=(',',':'))
            else:
                e = None
            record(scenario=scenario, sha256=sha256(source.read_bytes()).hexdigest(), seed=1, seat=seat,
                   turn=turn, date=[t.year,t.month,t.day], totals=e, chronicle=history.view(t))


def pairs():
    for version in (8,9):
        for market in (0,301):
            case = campaign('194-06',version=version,regional_market_rules_version=market)
            state = case.at(4)
            game = case.session.game
            city = state.cities['jiyin']
            town = state.extension['facilities']['cities'][city.id]['town']
            rate = facilities._trade_quote(game,state,city,town,'buy')['rate']
            income = city_economy.monthly_income(game,city.id,state)['grain']
            case.order('trade_grain',city=city.id,actor=101,direction='buy',batches=1)
            paid = city.gold-case.session.game.state.cities[city.id].gold
            case.assertEqual(rate,paid)
            record(version=version, scenario='194-06', seed=1, turn=4, city=city.id,
                   grain=city.grain, reserves=city.reserves, rate=rate, market=market, income=income, paid=paid)
        case = campaign('208-10',version=version)
        case.at(6)
        case.order('depart',source='nanjun',target='jiangxia',officers=[100],route_mode='land')
        t = case.at(7)
        case.reload(True)
        record(version=version,scenario='208-10',seed=1,turn=7,officer=100,troops=t.officers[100].troops,
               points=t.battle['extended']['tactical']['points'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples',type=Path,help='Existing directory to receive six compact saves')
    args = parser.parse_args()
    pairs()
    sample(args.examples)
