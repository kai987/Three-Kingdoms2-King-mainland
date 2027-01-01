"""Read the real opening households without saving or advancing a turn."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
from subprocess import check_output
from remake.session import CampaignSession


def capture(task):
    path, full, rules = task
    s = CampaignSession([path],record_journal=False)
    s.command('new',dict(rules,faction='observer',seed=74,difficulty='normal',lifespan='historical'),0)
    state = s.game.state
    return dict(opening=path.stem,full=full,officers={k:dict(person_id=v.person_id) for k,v in state.officers.items()},
                extension=dict(households=dict(couples=state.extension['households']['couples'])))


if __name__ == '__main__':
    options = json.loads(check_output(['node','tools/kin38/rules.cjs']))
    root = Path('game/data')
    tasks = [(root/f,full,rules) for index in ('campaigns','supplements')
             for f in json.loads((root/index/'index.json').read_text())['catalogs']
             for full,rules in enumerate(options)]
    assert len(tasks)==60
    with ProcessPoolExecutor(max_workers=3) as pool:
        for row in pool.map(capture,tasks):
            print(json.dumps(row,separators=(',',':')),flush=True)
