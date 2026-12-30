"""Recalculate both calendars in exact arithmetic. No game imports."""
from fractions import Fraction
import json
from pathlib import Path
import sys


def fraction(index, rate):
    # Measure overlap using half-turns. Each quarter contains nine half-turns.
    parts = (5,25,55,15)
    return Fraction(rate * sum(parts[i//9] for i in (2*index,2*index+1)), 90000)


def rounded(value):
    return int(value + Fraction(1,2))


def due(i, rate, opening, paid, current, hardship, saved=0):
    target = rounded(Fraction(opening*rate,100))
    today = fraction(i,rate) * current * hardship
    future = sum(fraction(j,rate) for j in range(i+1,18)) * (opening-paid)*100
    return min(current,rounded((target-paid-saved)*today/(today+future))) if current else 0


def reference(rate):
    residents, losses, rates = 100000, [], []
    assert sum(fraction(i,rate) for i in range(18)) == Fraction(rate,100)
    for i in range(18):
        loss = due(i,rate,100000,100000-residents,residents,100)
        losses.append(loss)
        rates.append(round(100*loss/residents,5))
        residents -= loss
    assert 100000-residents == 1000*rate
    assert min(losses[9:13]) > max(losses[5:9]) > max(losses[14:]) > max(losses[:4])
    return dict(standard_100000=100000-residents, peak_percent=rates[9:13],
                standard_losses=losses)


def interventions(records, rows):
    expected = ({}, {'21':'isolate'}, {'21':'care'}, {'21':'care','22':'isolate'})
    assert [row['orders'] for row in rows] == list(expected)
    outcomes = []
    for row in rows:
        paid = records['jianan','wei',20]['cells']['wei'][7]
        saved = 0
        assert len(row['ticks']) == 10
        for turn, tick in enumerate(row['ticks'], 21):
            t, factor, current, hardship, last, lost, spared, training = tick
            assert turn == t
            active = {order for k,order in row['orders'].items() if int(k)<t<=int(k)+3}
            assert factor == (50 if 'care' in active else 100)*(4 if 'isolate' in active else 5)//5
            gross = due(t-13,25,130800,paid,current,hardship,saved)
            assert last == gross*factor//100
            paid += last
            saved += gross-last
            assert (paid,saved)==(lost,spared)
            if turn >= 22:
                peak_factor = row['ticks'][1][1]
                preserved = 4 - rounded(Fraction(4*peak_factor,100))
                assert training == rows[0]['ticks'][turn-21][-1] + preserved
            if not row['orders'] or turn==21:
                cell = records['jianan','wei',turn]['cells']['wei']
                assert (last,lost,training) == (cell[6],cell[7],cell[11])
        assert (paid,saved) == (row['deaths'],row['saved'])
        assert paid+saved == 32700
        assert row['training'] == rows[0]['training'] + preserved
        outcomes.append(dict(orders=row['orders'], deaths=paid, saved=saved, training=row['training']))
    assert all(a['deaths']>b['deaths'] for a,b in zip(outcomes,outcomes[1:]))
    return outcomes


def verify(records, name, first, rate, waves):
    start = {city:first+3*i for i,keys in enumerate(waves) for city in keys.split()}
    total, opening = {}, {}
    steps = evacuees = 0
    for turn in range(first,first+28):
        d = turn-first
        record = records[name,'wei',turn]
        assert record | {'seat':'observer'} == records[name,'observer',turn]
        assert record['affected'] == sum(t <= turn for t in start.values())
        assert record['cells'].keys() == {k for k,t in start.items() if t <= turn < t+21}
        owner, full, books = record['books']
        assert full-books == int(name == 'luoyang' and 3 <= d < 6)
        for city, parts in record['cells'].items():
            onset, basis, factor, present, hardship, count, last, lost, after, moved, saved, training = parts
            assert saved == 0 and 0 <= training <= 100
            i = turn-onset
            assert onset == start[city] and count == min(18,i+1)
            if i == 0:
                opening[city],total[city] = basis,0
                assert present == basis
            assert opening[city] == basis
            if i >= 18:
                assert lost == total[city]
                continue
            assert factor == 100 and hardship in (100,125,150)
            amount = due(i,rate,basis,total[city],present,hardship)
            total[city] += amount
            assert (amount,total[city]) == (last,lost)
            if i == 17:
                assert lost == rounded(Fraction(basis*rate,100))
            flee = (present-amount)*(2 if rate == 25 else 3)//10000*100 if i == 9 else 0
            assert after == present-amount-flee, (turn,city,parts)
            if i == 9:
                assert moved >= flee
                evacuees += flee
            steps += 1
    assert steps == 18*len(start)
    return dict(reference(rate), cities=len(start), active_city_turns_per_seat=steps,
                sum_at_onset=sum(opening.values()), lost=sum(total.values()), displaced=evacuees)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('turns.jsonl')
    lines = path.read_text().splitlines()
    rows = {(r['event'],r['seat'],r['turn']):r for r in map(json.loads,lines)}
    assert len(rows) == len(lines) == 112
    jianan = ('wei zhao julu anping qinghe pingyuan henei bohai',
              'yingchuan henan chenliu dongjun qiao runan jiyin shanyang dongping taishan jinan qi',
              'hefei jiujiang lujiang guangling pengcheng xiapi donghai jingzhao fengyi fufeng '
              'nanyang xiangyang jiangxia nanjun')
    luoyang = ('henan','henei hongnong yingchuan','hedong chenliu nanyang wei')
    orders = Path(sys.argv[2]) if len(sys.argv)>2 else path.with_name('orders.json')
    print(json.dumps(dict(jianan=verify(rows,'jianan',13,25,jianan),
                          luoyang=verify(rows,'luoyang',454,50,luoyang),paired_turns=56,
                          wei=interventions(rows, json.loads(orders.read_text()))),indent=2))
