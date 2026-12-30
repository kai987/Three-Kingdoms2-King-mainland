"""Replay winter food gaps with the preceding local pay receipts in two flagged cases."""
from collections import defaultdict
from pathlib import Path
import json
import sys

sys.path[:0]=['tools/tax-long','tools/fiscal']
import run
import report

SAMPLE=run.sample
months=defaultdict(list)
gaps=[]


def sample(state):
    frame=SAMPLE(state)
    for k,c in state.cities.items():
        if c.owner=='neutral':
            continue
        # The observation date is the date AFTER the preceding meals. The
        # new month receipt must not be treated as a cause of those meals.
        key=(k,c.owner)
        recent=[r for r in months[key] if 0<state.turn-r['turn']<=9]
        meal=state.extension['food']['cities'][k]['meal']
        if state.month in (12,1,2) and meal.get('missing'):
            gaps.append(dict(turn=state.turn,year=state.year,month=state.month,day=state.day,
                        owner=c.owner,city=k,missing=meal['missing'],recent=recent))
        if state.day==1 and state.turn>1:
            row=state.extension['taxation']['cities'][k]
            months[key].append(dict(turn=state.turn,credit=row['stipend'].get('gold',0),**row['settlement']))
    return frame


if __name__=='__main__':
    seed,key=sys.argv[1].split('/')
    run.sample=sample
    run.PLAN['options'].update(seed=int(seed),fiscal_balance=2)
    run.OUT=Path('build/reserves/winter')/seed
    assert not run.run(5,Path('game/data/campaigns')/(key+'.json'))
    actual=report.compare.read(run.OUT/'5'/(key+'.json.gz'),5,key,180)
    original=report.compare.read(Path('build/reserves/raw/final')/seed/'5'/(key+'.json.gz'),5,key,180)
    assert actual==original
    assert len(gaps)==sum(r[4] for _,m,_,items in actual['rows'][1:] if m in (12,1,2) for r in items.values())
    report.write(run.OUT/(key+'.json'),dict(gaps=gaps,save=original['save']))
    print('verified',key,len(gaps),'recent rotation',sum(any(r['issued'] for r in g['recent']) for g in gaps))
