"""Run at repo root with the frozen revision's source on PYTHONPATH."""
from pathlib import Path
from remake.session import CampaignSession
import json

out=Path('build/han184')
out.mkdir(exist_ok=True,parents=True)
files=sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
assert len(files)==30
digests={}
for file in files:
    ss=CampaignSession([file],record_journal=False)
    base=ss.game.catalog
    assert not base.data.get('han_authorities'), 'Use the frozen source directory on PYTHONPATH'
    for full in (False,True):
        catalog=ss.world_catalog(base) if full else base
        digests[f'{file.stem}-{int(full)}']=catalog.sha256
        if file.stem=='184-02':
            ss.command('new',dict(faction='observer',seed=18402,full_world=full),ss.revision)
            (out/f'old-{int(full)}.json').write_text(json.dumps(ss.export_save(compact=True),sort_keys=True))
(out/'catalogs.json').write_text(json.dumps(digests,sort_keys=True,indent=2)+'\n')
