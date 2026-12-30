"""Offline samples on the same scenario clock. No player or AI orders."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'source'), str(ROOT/'tests')]
from test_remake_historical_disasters import campaign

dest = ROOT/'build/map26-saves'
dest.mkdir(exist_ok=True, parents=True)
case = campaign('219-07', 'shu', version=17, public_granary_version=1,
                weather_rules_version=23, weather_forecast_version=231)
for turn in (1, 7, 19, 28):
    state = case.at(turn)
    catalog = case.session.view()['catalog']
    weather = catalog['weather']
    snow = {city: [row['depth'], row['severity']] for city in state.cities
            if (row := weather['regions'][weather['cities'][city]['climate_region_id']])
            and (row['depth'] or row['severity'])}
    current = {key: value['hits'] for key, value in catalog['map_regional']['cities'].items() if value['hits']}
    raw = json.dumps(case.session.export_save(compact=True), ensure_ascii=False, separators=(',', ':')).encode()
    (dest/f'{turn}.json').write_bytes(raw)
    print(json.dumps(dict(turn=turn, year=state.year, month=state.month, day=state.day,
                          sha256=hashlib.sha256(raw).hexdigest(), snow=snow, hits=current)), flush=True)
