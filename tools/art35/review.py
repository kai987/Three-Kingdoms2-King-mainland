"""Create an offline review folder with the original WebPs alongside the new set."""
from pathlib import Path
from shutil import copyfile
import json

from audit import groups, read, sha, work

out = Path('build/art31/local/v35')
out.mkdir(exist_ok=True, parents=True)
(out/'before').mkdir(exist_ok=True)
registry = Path('docs/verification/art31')
gallery = (registry/'gallery.html').read_text()
records = json.loads(gallery.split('const groups=',1)[1].split(';\nconst menu',1)[0])
original = read(work/'rows.json')
updated = read(work/'measurements.json')['best']
items = {}
for key,(label,rows) in records.items():
    for file,title,x,y in rows:
        target = out/'assets'/file
        target.parent.mkdir(exist_ok=True, parents=True)
        copyfile(Path('game/assets')/file,target)
        if target.stem.startswith('local-'):
            items[target.stem] = [file,title.split(' · ')[1]]
for digest,row in read(registry/'portraits.json').items():
    assert sha(out/'assets'/row[0])==digest
    if (Path('build/art31/site/assets')/row[0]).exists():
        assert sha(Path('build/art31/site/assets')/row[0])==digest
data = []
for ids in groups():
    culture = ids[0].split('-')[1]
    for who in ids:
        assert (who in updated) == (who!=ids[0])
        file = items[who][0]
        assert original[who]['file']==file
        before = work/'before'/(who+'.webp')
        assert sha(before)==original[who]['h']
        assert (sha(before)!=sha(out/'assets'/file)) == (who in updated)
        if who in updated:
            copyfile(before,out/'before'/before.name)
    data.append([culture,records[culture][0],[items[who] for who in ids]])
(out/'gallery.html').write_text(gallery.replace('../../../game/assets/','assets/'))
html = Path(__file__).with_name('compare.html').read_text()
(out/'index.html').write_text(html.replace('/* SETS */[]',json.dumps(data,ensure_ascii=False)))
print(out/'index.html')
