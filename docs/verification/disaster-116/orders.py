"""Compare four responses from one pre-peak snapshot using the actual proposals."""
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root/'tests'), str(root/'source')]
from test_remake_historical_disasters import campaign
from test_remake_disaster_response import proposals, submit
from remake import epidemics


def run(case, snapshot, orders):
    session = case.session
    session.load_save(snapshot, session.revision)
    assert session.export_save() == snapshot
    ticks = []
    for turn in range(21, 32):
        state = case.at(turn)
        row = epidemics.sites(state)['wei']
        info = epidemics.view(state)['cities']['wei']
        assert row['basis'] == 130800 and info['target'] == 32700
        if turn in orders:
            proposal = next(p for p in proposals(session) if p['city']=='wei'
                            and p['kind']=='epidemic_response' and p['payload']['action']==orders[turn])
            submit(session,proposal)
            assert epidemics.sites(session.game.state)['wei']['ticks'] == row['ticks']
        if turn in (22, 26, 31):
            case.reload(True)
        if turn <= 30:
            factor, current, hardship = row['ticks'][-1]
            ticks.append([turn, factor, current, hardship, info['last'], info['lost'],
                          info['spared'], info['training']])
            if turn >= 26:
                assert info['spared'] == ticks[-2][6]
        else:
            assert not info['phases'] and info['spirit'] == 0
            assert info['lost'] + info['spared'] == 32700
            assert info['lost'] == ticks[-1][5] and info['spared'] == ticks[-1][6]
    return dict(orders=orders, ticks=ticks, deaths=info['lost'], saved=info['spared'],
                training=info['training'])


if __name__ == '__main__':
    case = campaign('217-07',version=17,lifespan='none')
    case.at(21)
    snapshot = case.session.export_save()
    rows = [run(case,snapshot,orders) for orders in
            ({}, {21:'isolate'}, {21:'care'}, {21:'care',22:'isolate'})]
    assert rows[0]['deaths'] == 32700
    assert all(a['deaths'] > b['deaths'] for a,b in zip(rows,rows[1:]))
    print(json.dumps(rows, ensure_ascii=False, separators=(',',':')))
