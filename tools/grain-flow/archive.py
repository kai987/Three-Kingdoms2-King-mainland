"""Copy complete logs and samples without mixing the two frozen comparisons."""
import json
from pathlib import Path
import shutil
from report_flow import DOC, PLAN, ARMS, SEEDS, KEYS

root=Path('build/grain-flow')
for arm in ARMS:
    expected=set(PLAN['focus']) if arm!='final' else {f'{seed}/{key}' for seed in SEEDS for key in KEYS}
    log='final.log' if arm=='final' else 'steps.log'
    lines=(root/log).read_text().splitlines()
    for event in ('start','end'):
        names=[s.split()[2] for s in lines if s.startswith(f'{event} {arm} ')]
        assert len(names)==len(expected) and set(names)==expected,(event,arm)
    for folder,suffix in (('5','.json.gz'),('audit','.json'),('flow','.json')):
        present={p.parts[-3]+'/'+p.name.removesuffix(suffix) for p in (root/'raw'/arm).glob('*/'+folder+'/*'+suffix)}
        assert present==expected,(arm,folder,expected^present)
for folder in ('raw','diagnosis','workers','tests'):
    shutil.copytree(root/folder,DOC/folder,dirs_exist_ok=True)
for locale in ('ja','zh-Hant'):
    for width in (430,1440):
        name=f'{locale}{width}.jpg'
        shutil.copyfile(root/name,DOC/'tests'/name)
for name in ('steps.log','final.log','diagnose.log','workers.log'):
    lines=(root/name).read_text().splitlines()
    (DOC/'tests'/name.replace('.log','.txt')).write_text(''.join(line.rstrip()+'\n' for line in lines))
f=DOC/'tests/web.json'
web=json.loads(f.read_text())
web['output']=str(Path(web['output']).relative_to(Path.cwd()))
f.write_text(json.dumps(web,sort_keys=True,indent=1)+'\n')
