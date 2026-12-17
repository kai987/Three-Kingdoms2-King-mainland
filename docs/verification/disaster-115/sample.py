"""Actual campaign calendar, including expired and empty turns."""
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root/'tests'), str(root/'source')]
from test_remake_historical_disasters import campaign
from remake import epidemics, historical_disasters


def record(version, seat):
    case = campaign('217-07', seat, version=version)
    for turn in range(13, 34):
        state = case.at(turn)
        assert state.turn == turn and state.seed == 1
        ledger = historical_disasters.ledger(state)[-1]
        assert ledger['episode'] == 'jianan'
        cities = {}
        for key, item in epidemics.sites(state).items():
            if item['cause'] == 'jianan' and turn < item['start'] + item['duration']:
                cities[key] = [item['start'], item['basis'], *item['ticks'][-1],
                               item['last'], item['lost']]
        print(json.dumps(dict(version=version, seat=seat, turn=turn,
                              affected=len(ledger['basis']), cities=cities), sort_keys=True))


if __name__ == '__main__':
    for v in (15, 16):
        for role in ('wei', 'observer'):
            record(v, role)
