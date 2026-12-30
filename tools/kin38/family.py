"""Synthetic two-mother household for browser checks. No player save is an input."""
from collections import Counter
from pathlib import Path
import json
import runpy

from remake import households, civil_staff


def build():
    session, _ = runpy.run_path('tools/family-ages/fixture.py')['prepare']()
    session.command('strategy',dict(action='marry',city='wei',first=520,second=321,secondary=True),session.revision)
    state = session.game.state
    pool = state.extension['households']
    pair = pool['couples'][1]
    now = civil_staff.month_index(state)
    pair['start'] = now-36
    pair.pop('due',None)
    households._deliver(session.game,state,1,pair,now-5,Counter())
    assert Counter(row['pair'] for row in pool['children'].values()) == {0:3,1:1}
    save = session.export_save(compact=True)
    session.load_save(save,session.revision)
    assert session.export_save(compact=True) == save
    out = Path('build/kin38')
    out.mkdir(exist_ok=True,parents=True)
    (out/'family.json').write_text(json.dumps(save,ensure_ascii=False))
    print('Two mothers and four children validated after reload.')


if __name__ == '__main__':
    build()
