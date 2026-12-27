"""Refuse to mix stale samples, fail fast on an incomplete log, retain stop records."""
from pathlib import Path
import shutil
import json
from summarize import DOC, PLAN, SEEDS, KEYS

root=Path('build/reserves')
for arm in PLAN['arms']:
    expected=set(PLAN['isolation']) if arm!='final' else {f'{seed}/{key}' for seed in SEEDS for key in KEYS}
    lines=(root/(arm+'.log')).read_text().splitlines()
    for event in ('start','end'):
        names=[s.split()[2] for s in lines if s.startswith(f'{event} {arm} ')]
        assert len(names)==len(expected) and set(names)==expected,(event,arm)
    for folder,suffix in (('5','.json.gz'),('audit','.json')):
        present={p.parts[-3]+'/'+p.name.removesuffix(suffix) for p in (root/'raw'/arm).glob('*/'+folder+'/*'+suffix)}
        assert present==expected,(arm,folder,expected^present)
for folder in ('raw','python','diagnosis','followup','winter','districts','tests'):
    shutil.copytree(root/folder,DOC/folder,dirs_exist_ok=True)
for locale in ('ja','zh-Hant'):
    shutil.copyfile(root/(locale+'-17-deposit.jpg'),DOC/(locale+'.jpg'))
f=DOC/'tests/web.json'
web=json.loads(f.read_text())
web['output']=str(Path(web['output']).relative_to(Path.cwd()))
f.write_text(json.dumps(web,sort_keys=True,indent=1)+'\n')
