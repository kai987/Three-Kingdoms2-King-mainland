"""Recalculate the dated epidemic using exact fractions, without loading the game."""
from fractions import Fraction
import json
from pathlib import Path
import sys

legacy = 'wei yingchuan henan chenliu dongjun qiao runan'
waves = ('wei zhao julu anping qinghe pingyuan henei bohai',
         'yingchuan henan chenliu dongjun qiao runan jiyin shanyang dongping taishan jinan qi',
         'hefei jiujiang lujiang guangling pengcheng xiapi donghai jingzhao fengyi fufeng '
         'nanyang xiangyang jiangxia nanjun')
rates = {15: (0, 50, 125, 25), 16: (20, 100, 220, 60)}


def check(rows, v):
    start = {key: 13 + i*3 for i, wave in enumerate((legacy,) if v == 15 else waves)
             for key in wave.split()}
    assert len(start) == (7 if v == 15 else 34)
    openings, balances, paid = {}, {}, {}
    steps = 0
    by_phase = [0]*4
    for turn in range(13, 34):
        row = rows[v, 'wei', turn]
        other = rows[v, 'observer', turn]
        assert row['cities'] == other['cities']
        assert row['affected'] == other['affected'] == sum(t <= turn for t in start.values())
        active = {k for k, t in start.items() if 0 <= turn-t < 12}
        assert row['cities'].keys() == active
        for city, tick in row['cities'].items():
            onset, opening, relief, present, *extra, last, lost = tick
            assert start[city] == onset
            if turn == onset:
                assert opening == present
                openings[city], balances[city], paid[city] = opening, Fraction(), 0
            assert openings[city] == opening
            assert relief == 100 and (not extra if v == 15 else extra in ([100], [125], [150]))
            phase = (turn-onset)//3
            base = opening if v == 15 else present
            hardship = 100 if v == 15 else extra[0]
            balances[city] += Fraction(base * rates[v][phase] * relief * hardship, 10000*100*100)
            due = min(present//100, balances[city]//100)*100
            balances[city] -= due
            paid[city] += due
            by_phase[phase] += due
            assert (last, lost) == (due, paid[city]), (turn, city)
            steps += 1
    assert steps == 12*len(start)
    if v == 15:
        assert sum(paid.values()) == 30800
    return dict(cities=len(start), city_turns_per_seat=steps, sum_onset_residents=sum(openings.values()),
                losses_by_phase=by_phase, losses_per_seat=sum(paid.values()))


def reference():
    people, carry = 100000, Fraction()
    losses = [0]*4
    for turn in range(12):
        phase = turn//3
        carry += Fraction(people*rates[16][phase], 10000)
        loss = carry//100*100
        carry -= loss
        losses[phase] += loss
        people -= loss
    assert losses[2] > losses[1] > losses[3] > losses[0] > 0
    return dict(losses_by_phase=losses, remaining=people)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions')
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('turns.jsonl')
    lines = path.read_text().splitlines()
    records = {(r['version'], r['seat'], r['turn']): r for r in map(json.loads, lines)}
    assert len(records) == len(lines) == 84
    print(json.dumps(dict(v15=check(records, 15), v16=check(records, 16),
                          reference_100000=reference(), paired_turns=42), indent=2))
