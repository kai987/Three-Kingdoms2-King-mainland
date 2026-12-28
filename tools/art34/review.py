"""Offline, matched 1:1 comparison. No production code or original sheets in the web build."""
import json
from pathlib import Path
from shutil import copyfile

work = Path('build/art34')
out = Path('build/art31/local/v34')
out.mkdir(exist_ok=True, parents=True)
(out/'before').mkdir(exist_ok=True)
gallery = Path('docs/verification/art31/gallery.html').read_text()
groups = json.loads(gallery.split('const groups=',1)[1].split(';\nconst menu',1)[0])
rows = json.loads((work/'rows.json').read_text())
choices = json.loads((work/'best.json').read_text())
data = {}
for key, (group, files) in groups.items():
    items = []
    for file, title, yaw, pitch in files:
        dest = out/'assets'/file
        dest.parent.mkdir(exist_ok=True, parents=True)
        copyfile(Path('game/assets')/file, dest)
        who = dest.stem
        if who in choices:
            prev = rows[who]
            assert prev['file'] == file and prev['n'] < 274
            copyfile(work/'before'/dest.name, out/'before'/dest.name)
            items.append([title, file, who, prev['n'], round(prev['x'],1),round(prev['y'],1),
                          yaw, pitch, choices[who]])
    if items:
        data[key] = [group, items]
assert sum(len(items) for _, items in data.values()) == 1139
(out/'gallery.html').write_text(gallery.replace('../../../game/assets/', 'assets/'))
html = Path(__file__).with_name('compare.html').read_text()
(out/'index.html').write_text(html.replace('/* PAIRS */{}', json.dumps(data,ensure_ascii=False)))
