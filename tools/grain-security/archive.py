"""Retain the stopped screening sample separately from the clean, paired runs."""
from pathlib import Path
import gzip
from hashlib import sha256
import json
import shutil
from report_security import DOC, ARMS, KEYS, PLAN, SEEDS, prior

root=Path('build/grain-security')
def copylog(path,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    text=path.read_text().replace(str(Path.cwd())+'/', '')
    dest.write_text(''.join(line.rstrip()+'\n' for line in text.splitlines()))

for subset in ('initial',''):
    folder=root/subset
    for arm in (ARMS[:-1] if subset else ARMS):
        expected=set(PLAN['focus']) if arm!='final' else {f'{s}/{k}' for s in SEEDS for k in KEYS}
        log=folder/('final.log' if arm=='final' else 'steps.log')
        rows=log.read_text().splitlines()
        for marker in ('start','end'):
            found=[r.split()[2] for r in rows if r.startswith(marker+' '+arm+' ')]
            assert len(found)==len(expected) and set(found)==expected
        for part,suffix in (('5','.json.gz'),('flow','.json'),('audit','.json')):
            present={p.parts[-3]+'/'+p.name.removesuffix(suffix)
                     for p in (folder/'raw'/arm).glob('*/'+part+'/*'+suffix)}
            assert present==expected,(subset,arm,part,expected^present)
    shutil.copytree(folder/'raw',DOC/subset/'raw',dirs_exist_ok=True)
# The first 29 full runs and 15 screening cases were rerun after fixing
# the timing of public store reconciliation. Keep both passes, never pool them.
carry=root/'before-carry'
expected={('final',p) for p in (carry/'started.txt').read_text().splitlines()}
expected.update((a,n) for a in ARMS[:-1] for n in PLAN['focus'])
rows=(root/'recheck.log').read_text().splitlines()
for marker in ('start','end','verified'):
    seen=[tuple(line.split()[1:3]) for line in rows if line.startswith(marker+' ')]
    assert len(seen)==len(expected) and set(seen)==expected
shutil.copytree(carry,DOC/'before-carry',dirs_exist_ok=True)
shutil.copytree(root/'carry',DOC/'before-carry/replay',dirs_exist_ok=True)
copylog(root/'carry.log',DOC/'before-carry/replay.txt')
copylog(root/'recheck.log',DOC/'tests/recheck.txt')
for folder in ('tests','diagnosis'):
    shutil.copytree(root/folder,DOC/folder,dirs_exist_ok=True)
if (root/'workers').exists():
    shutil.copytree(root/'workers',DOC/'workers',dirs_exist_ok=True)
for locale in ('ja','zh-Hant'):
    for width in (430,1440):
        name=f'{locale}{width}.jpg'
        shutil.copyfile(root/name,DOC/'tests'/name)
for name in ('steps','final','replay'):
    copylog(root/(name+'.log'),DOC/'tests'/(name+'.txt'))
copylog(root/'initial/steps.log',DOC/'initial/steps.txt')
for name in ('cause','trace'):
    copylog(root/(name+'.log'),DOC/'initial'/(name+'.txt'))
    folder='trace' if name=='trace' else 'check-cause'
    shutil.copytree(root/folder,DOC/'initial'/folder,dirs_exist_ok=True)
for name in ('first-ui.txt','fixture-initial.log','check-prior.txt'):
    copylog(root/name,DOC/'initial'/(name.split('.')[0]+'.txt'))
shutil.copyfile(root/'initial/before.patch',DOC/'initial/before.patch')
f=DOC/'tests/web.json'
web=json.loads(f.read_text())
web['output']=str(Path(web['output']).relative_to(Path.cwd()))
prior.write(f,web)
# Independent repeat of the focus case with the largest previous arrears increase.
checks=[]
for name in ('5/210-11.json.gz','audit/210-11.json','flow/210-11.json'):
    rel=Path('final/20810')/name
    a,b=[(root/part/rel).read_bytes() for part in ('confirm','raw')]
    if rel.suffix=='.gz':
        a,b=gzip.decompress(a),gzip.decompress(b)
    assert a==b
    checks.append(f'MATCH (uncompressed SHA-256) {sha256(a).hexdigest()} {rel}')
copylog(root/'confirm.log',DOC/'tests/confirm.txt')
with (DOC/'tests/confirm.txt').open('a') as log:
    for check in checks:
        print(check,file=log)
