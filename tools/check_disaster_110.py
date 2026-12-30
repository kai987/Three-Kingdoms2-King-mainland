"""Disaster 1.10 vs 1.9. Fixed clocks and ordinary saves, without AI orders."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_remake_historical_disasters import campaign
from remake import city_economy, grain_market, historical_disasters, regional_hazards
from remake.map_presentation import city_names


# The July cases are selected for hail and locust exposure, not frequency estimates.
SAMPLES = (
    ('190-01', 1, 'dong_zhuo', 'jingzhao', (5,6,7)),
    ('194-06', 31749, 'li_jue', 'jingzhao', (4,5,6,7)),
    ('194-06', 151514, 'wei', 'jiyin', (4,5,6,7,10)),
    ('194-06', 162405, 'li_jue', 'fufeng', (4,5,6,7)),
    ('194-06', 171272, 'li_jue', 'fufeng', (4,5,6,7)),
)


def sample(directory):
    for name,seed,seat,key,turns in SAMPLES:
        source = ROOT/'game/data/campaigns'/(name+'.json')
        cases = {}
        for version in (10,11):
            case = campaign(name,seat,version)
            case.open(seed,version,seat)
            cases[version] = case
        for turn in turns:
            results = {}
            for version,case in cases.items():
                state = case.at(turn)
                game = case.session.game
                clock = state.year,state.month
                hits = regional_hazards.current(state)
                if version == 10:
                    reference = hits
                else:
                    case.assertEqual(hits,reference)
                pool = regional_hazards.pool(state)
                local = pool['crop'].get(key,0)
                dated = historical_disasters.crop_floor(state,key,pool['month'])
                loss = regional_hazards.crop_percent(state,key,clock)
                regular = city_economy._normal_income(game,key,state,clock,None)['grain']
                grain = city_economy.monthly_income(game,key,state)['grain']
                case.assertEqual(loss,min(100,local+dated) if version==11 else max(local,dated))
                case.assertEqual(grain,regular*(100-loss)//100)
                results[version] = dict(local=local,dated=dated,loss=loss,regular=regular,
                                        grain=grain,stock=state.cities[key].grain,
                                        market_supply=grain_market.row(state,key)['monthly_supply'])
                case.reload(True)
                if directory and seed==151514 and version==11 and turn in (5,6,7):
                    target = directory/f'harvest-{turn}.json'
                    with target.open('x',encoding='utf-8') as stream:
                        json.dump(case.session.export_save(compact=True),stream,
                                  ensure_ascii=False,separators=(',',':'))
            record = dict(scenario=name,sha256=sha256(source.read_bytes()).hexdigest(),
                          seed=seed,seat=seat,city=key,label=city_names(game.catalog,*clock)[key],
                          turn=turn,date=[*clock,state.day],hits=hits.get(key,{}),results=results)
            print(json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(',',':')),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--examples',type=Path,help='Existing empty directory for the July/August saves')
    sample(parser.parse_args().examples)
