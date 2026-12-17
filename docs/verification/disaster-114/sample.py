"""Rebuild per-turn balances using a fixed scenario and independent phase sums."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT/'source'), str(ROOT/'tests')]
from remake import epidemics as epi, historical_disasters as hist
from test_remake_historical_disasters import campaign


def record(**data):
    print(json.dumps(data, sort_keys=True, separators=(',',':')))


def expected(basis, rate, duration, turns):
    # One quarter-turn cell at a time, multiplying only once after integration.
    weights = [0]*duration + [2]*duration + [5]*duration + [1]*duration
    total_weight = sum(weights[:turns*4])
    return basis*rate*total_weight//(sum(weights)*10000*100)*100


def synthetic():
    case = campaign('217-07',version=15)
    game = case.session.game
    state = game.state
    city = 'wei'
    state.extension['city_development']['cities'][city]['population'] = 100000
    rows = epi.sites(state)
    for level, (lo,hi,small,large) in enumerate(epi.BANDS,1):
        for duration,rate in ((lo,small),(hi,large)):
            rows.clear()
            state.turn = 1
            state.extension['city_development']['cities'][city]['population'] = 100000
            with patch.object(epi,'_draw',side_effect=[duration-lo,rate-small]):
                epi.start(state,city,'camp',pressure=2*(level-1))
            row = rows[city]
            assert (row['duration'],row['rate'],row['level']) == (duration,rate,level)
            series = []
            for turn in range(1,duration+1):
                state.turn = turn
                epi.advance(game,state)
                assert row['lost'] == expected(100000,rate,duration,turn)
                series.append(row['last'])
            assert sum(series) == rate*10
            record(kind='band',basis=100000,level=level,rate=rate,duration=duration,debits=series)
    for name, count, rate in [('jianan',12,600),('luoyang',24,1500)]:
        rows.clear()
        state.turn = 1
        city = 'henan' if name=='luoyang' else 'wei'
        state.extension['city_development']['cities'][city]['population'] = 100000
        epi.start(state,city,name)
        series = []
        for turn in range(1,count+1):
            state.turn = turn
            epi.advance(game,state)
            series.append(rows[city]['last'])
            assert sum(series) == expected(100000,rate,count,turn)
        record(kind='historical_formula',name=name,basis=100000,duration=count,rate=rate,debits=series)


def paired():
    for seat in ('wei','observer'):
        results = []
        for version in (14,15):
            case = campaign('217-07',seat,version=version)
            state = case.at(13)
            receipt = hist.ledger(state)[-1]
            basis = {k:v[0] for k,v in receipt['basis'].items()}
            totals = {k:0 for k in basis}
            for turn in range(13,25):
                state = case.at(turn)
                if version == 14:
                    debits = {k:(n*6//10000*100 if turn==13 else 0) for k,n in basis.items()}
                    if turn==13:
                        assert sum(debits.values()) == hist.details(receipt)['people']
                else:
                    assert hist.details(receipt)['people']==0
                    debits = {k:epi.sites(state)[k]['last'] for k in basis}
                    for k in basis:
                        assert totals[k]+debits[k] == expected(basis[k],600,12,turn-12)
                for k,n in debits.items():
                    totals[k] += n
                record(kind='calendar',scenario='217-07',seed=1,seat=seat,version=version,turn=turn,
                       basis=basis,debits=debits,cumulative=sum(totals.values()))
            results.append((basis,totals))
        assert results[0] == results[1]


if __name__=='__main__':
    synthetic()
    paired()
