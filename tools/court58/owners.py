"""Build the survey from the 30 live expanded scenarios, with current ownership."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

from remake.session import CampaignSession

options = json.loads(Path('docs/verification/kin54/options.json').read_text())[1]


def owners(path):
    session = CampaignSession([path], record_journal=False)
    session.command('new', dict(options, faction='observer', seed=2026, difficulty='normal',
                                lifespan='historical'), 0)
    state = session.game.state
    return state.year*100+state.month, {k: c.owner for k,c in state.cities.items()}


if __name__ == '__main__':
    tasks = [Path('game/data')/name for group in ('campaigns','supplements')
             for name in json.loads(Path('game/data',group,'index.json').read_text())['catalogs']]
    with ProcessPoolExecutor(max_workers=3) as workers:
        rows = dict(workers.map(owners,tasks))
    assert len(rows)==30 and rows[20001]['hefei']=='wu'
    print(len(rows), 'openings,', sum(map(len,rows.values())), 'city records')
    target = Path('build/shore/owners.js')
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text('globalThis.ShoreOwners='+json.dumps(rows,separators=(',',':'))+';\n')
