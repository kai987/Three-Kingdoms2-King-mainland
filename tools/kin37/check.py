"""Exercise all core and full openings against the actual browser lineage functions."""
import json
from pathlib import Path
import runpy
import subprocess

from remake.session import CampaignSession

work = Path('build/kin37')
work.mkdir(parents=True, exist_ok=True)
session, _ = runpy.run_path('tools/family-ages/fixture.py')['prepare']()
(work / 'family.json').write_text(json.dumps(session.export_save(compact=True), ensure_ascii=False))
campaigns = sorted(Path('game/data/campaigns').glob('*-*.json')) + [Path('game/data/supplements/279-11.json')]
assert len(campaigns) == 30
with (work / 'openings.jsonl').open('w') as rows:
    for path in campaigns:
        for full in False, True:
            session = CampaignSession([path], record_journal=False)
            options = dict(full_world=full, seed=18402, faction='observer')
            if full:
                options['historical_women'] = True
            v = session.command('new', options, 0)
            lib = v['catalog']['library']
            game = v['game']
            slim = dict(library=[{k:p[k] for k in ('id','person_id','name')} for p in lib])
            live = dict(officers={k:dict(person_id=o['person_id']) for k,o in game['officers'].items()})
            proc = subprocess.run(['node','tools/kin37/check.cjs'], input=json.dumps([slim,live]),
                                  text=True, stdout=subprocess.PIPE, check=True)
            row = dict(scenario=path.stem, full=full, **json.loads(proc.stdout))
            print(json.dumps(row, ensure_ascii=False), file=rows, flush=True)
            print(path.stem, full, row['officers'], row['linked'], row['active'], flush=True)
            del v, lib, game, session
