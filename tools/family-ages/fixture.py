"""Bring a pre-scenario family into an actual compact save for browser verification."""
from collections import Counter
from pathlib import Path
import json
from test_remake_operations import start
from remake import households as h, civil_staff as staff

def prepare():
    session = start(24, '208-10', 'wei')
    session.command('strategy', dict(action='marry', city='wei', first=520, second=815), session.revision)
    game = session.game
    state = game.state
    pool = state.extension[h.FIELD]
    now = staff.month_index(state)
    pair = pool['couples'][0]
    pair['start'] = now - 180
    # The parents married before the scenario and had one daughter 13 years ago.
    key = f"clerk-{state.extension['civil_staff']['next_id']:06d}"
    state.extension['civil_staff']['next_id'] += 1
    pool['children'][key] = dict(pair=0, birth=now-156, art_version=h.art.EDITION,
        sibling=0, origin=pair['origin'].copy(), stats=[h._stats(state.officers[k]) for k in pair['parents']])
    assert h._child_record(game,state,key)['gender'] == 'female'
    # A second delivery 98 months before opening has a natural two-child draw.
    assert h.birth_count(state.seed,520,815,now-98)==2
    h._deliver(game,state,0,pair,now-98,Counter({(0,1):1}))
    before = session.export_save(compact=True)
    session.load_save(before, session.revision)
    assert before == session.export_save(compact=True)
    return session, key

if __name__ == '__main__':
    session, key = prepare()
    path = Path('build/ages25')
    path.mkdir(parents=True, exist_ok=True)
    (path/'family.json').write_text(json.dumps(session.export_save(compact=True), ensure_ascii=False, separators=(',',':')))
    (path/'child.txt').write_text(key)
    print(key)
