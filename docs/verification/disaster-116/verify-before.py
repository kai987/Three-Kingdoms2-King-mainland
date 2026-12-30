"""Recalculate the superseded, pre-adjustment sample only. No game imports."""
from fractions import Fraction
import json
from pathlib import Path
import sys


def fraction(index, rate):
    # Measure overlap using half-turns. Each quarter contains nine half-turns.
    parts = (5,25,55,15)
    return Fraction(rate * sum(parts[i//9] for i in (2*index,2*index+1)), 90000)


def reference(rate):
    residents, remainder, losses = 100000, Fraction(), []
    assert sum(fraction(i,rate) for i in range(18)) == Fraction(rate,100)
    for i in range(18):
        remainder += residents*fraction(i,rate)
        loss = remainder//100*100
        remainder -= loss
        residents -= loss
        losses.append(loss)
    return dict(standard_100000=100000-residents, peak=str(fraction(10,rate)*100),
                standard_losses=losses)


def verify(records, name, first, rate, waves):
    start = {city:first+3*i for i,keys in enumerate(waves) for city in keys.split()}
    total, carry, opening = {}, {}, {}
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
            onset, basis, factor, present, hardship, count, last, lost, after, moved = parts
            i = turn-onset
            assert onset == start[city] and count == min(18,i+1)
            if i == 0:
                opening[city],carry[city],total[city] = basis,Fraction(),0
                assert present == basis
            assert opening[city] == basis
            if i >= 18:
                assert lost == total[city]
                continue
            assert factor == 100 and hardship in (100,125,150)
            carry[city] += present*fraction(i,rate)*Fraction(hardship,100)
            due = min(present//100,carry[city]//100)*100
            carry[city] -= due
            total[city] += due
            assert (due,total[city]) == (last,lost)
            flee = (present-due)*(2 if rate == 25 else 3)//10000*100 if i == 9 else 0
            assert after == present-due-flee, (turn,city,parts)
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
    path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name('before-adjustment.jsonl')
    lines = path.read_text().splitlines()
    rows = {(r['event'],r['seat'],r['turn']):r for r in map(json.loads,lines)}
    assert len(rows) == len(lines) == 112
    jianan = ('wei zhao julu anping qinghe pingyuan henei bohai',
              'yingchuan henan chenliu dongjun qiao runan jiyin shanyang dongping taishan jinan qi',
              'hefei jiujiang lujiang guangling pengcheng xiapi donghai jingzhao fengyi fufeng '
              'nanyang xiangyang jiangxia nanjun')
    luoyang = ('henan','henei hongnong yingchuan','hedong chenliu nanyang wei')
    print(json.dumps(dict(jianan=verify(rows,'jianan',13,25,jianan),
                          luoyang=verify(rows,'luoyang',454,50,luoyang),paired_turns=56),indent=2))
