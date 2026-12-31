"""Pair identical opening saves and compare AI household queries across revisions."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from pathlib import Path
import hashlib
import json

from remake.session import CampaignSession
from remake import households as h

PLAN = json.loads(Path('docs/verification/kin55/plan.json').read_text())


def digest(session):
    payload = json.dumps(session.export_save(compact=True), sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(payload.encode()).hexdigest()


def capture(task):
    path, full, rules = task
    session = CampaignSession([path], record_journal=False)
    session.command('new', dict(rules, faction='observer', seed=PLAN['seed'],
                                difficulty='normal', lifespan='historical'), 0)
    game = session.game
    state = game.state
    before = digest(session)
    owners = set(state.extension['leaders'])
    candidates = list(h._candidates(game, state, ai_owners=owners))
    counts = Counter(p['limit'] for p in candidates if not p['female'])
    assert all(p['used'] < p['limit'] for p in candidates if p['wife'])
    assert digest(session) == before
    return dict(start=path.stem, full=bool(full), saved=before, draws=state.rng.draws,
                marriages=len(state.extension[h.FIELD]['couples']), limits=counts)


if __name__ == '__main__':
    options = json.loads(Path('docs/verification/kin54/options.json').read_text())
    tasks = [(Path('game/data') / f, full, rules) for index in ('campaigns', 'supplements')
             for f in json.loads(Path(f'game/data/{index}/index.json').read_text())['catalogs']
             for full, rules in enumerate(options)]
    assert len(tasks) == PLAN['paired_openings']
    with ProcessPoolExecutor(max_workers=4) as pool:
        for row in pool.map(capture, tasks):
            print(json.dumps(row, separators=(',', ':')), flush=True)
