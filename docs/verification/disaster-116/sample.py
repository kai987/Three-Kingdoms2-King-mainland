"""Controlled campaign calendars. Keep AI orders fixed and exercise full city settlement."""
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root/'tests'),str(root/'source')]
from test_remake_historical_disasters import campaign
from remake import command_books, domestic, epidemics, historical_disasters, seismic_recovery


def record(name, scenario, first, seat):
    case = campaign(scenario,seat,version=17,lifespan='none')
    for turn in range(first,first+28):
        s = case.at(turn)
        event = historical_disasters.ledger(s)[-1]
        assert s.seed == 1 and s.turn == turn and event['episode'] == name
        resident = s.extension['city_development']['cities']
        owner = s.cities['henan'].owner
        books = s.extension['command_books']['factions'][owner]
        cells = {}
        for key, row in epidemics.sites(s).items():
            if row['cause'] == name:
                flight = seismic_recovery.sites(s).get(key,{}).get('flight',{})
                cells[key] = [row['start'], row['basis'], *row['ticks'][-1], len(row['ticks']),
                              row['last'], row['lost'], resident[key]['population'], flight.get('epidemic',0),
                              row['credit'],domestic.morale(s,key)]
        print(json.dumps(dict(event=name, seat=seat, turn=turn, date=[s.year,s.month,s.day],
                              books=[owner,command_books.total(books['city_count']),books['total']],
                              affected=len(event['basis']), cells=cells), sort_keys=True), flush=True)
        if turn-first in (0,3,5,6,9,15,18,21,24,27):
            case.reload(True)


if __name__ == '__main__':
    for mode in ('wei','observer'):
        record('jianan','217-07',13,mode)
        record('luoyang','263-05',454,mode)
