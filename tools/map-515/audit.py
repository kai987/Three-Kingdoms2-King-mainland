"""Recompute coverage, source identity and the net artwork budget in a static build."""
import hashlib
import json
from pathlib import Path
import re
from remake import world_campaign as w
from statistics import median

root=Path('game')
site=Path('build/m426/site')
docs=Path('docs/verification/map-515')
def read(file):
    return json.loads(file.read_text())
def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
def sha(files,dest):
    dest.write_text(''.join(f'{digest(p)}  {p.as_posix()}\n' for p in sorted(files)))
def registry(file):
    return json.loads((root/file).read_text().split('Object.freeze(',1)[1].split(');',1)[0])

painted=registry('officer-paintings.js')
court=registry('court-rulers.js')
roster=read(docs/'roster.json')
plates=read(docs/'plates.json')
icons=read(docs/'icons.json')
assert set(roster)==set(plates)
assert set(plates)|set(icons)==set(read(docs/'prompts.json'))
assert sorted(painted)==sorted(k for v in roster.values() for k in v['ids'])
native=set(read(root/'assets/portraits/index.json')['people'])
world={'world-'+k+'-'+r for k in w.SITES for r in ('chief','guard')}
expected=native|world|{'historical-cai-yang-runan'}
assert not court.keys()&painted.keys() and expected==painted.keys()|court.keys()
assert len(expected)==1220
required={f'assets/officers/{k}.webp' for k in painted}
required.update(f'assets/regional/{k}.webp' for chart in icons.values() for k in chart['sprites'])
rulers={f'assets/court/rulers/{k}.webp' for k in court}
rulers.update(f'assets/court/rulers/imperial/san14-candidate-{id}.webp' for id in ('0521','0952','0553','0032'))
files=required|rulers
missing=[name for name in files if not (site/name).is_file()]
assert not missing,missing[:10]
assert all(digest(site/name)==digest(root/name) for name in files)
sha([root/name for name in files],docs/'SHA256-art')
skipped=[p for folder in ('portraits/white','portraits/thumb','court/rulers/thumb','court/rulers/imperial/thumb')
         for p in (root/'assets'/folder).iterdir() if p.suffix in ('.webp','.png')]
assert all(not (site/p.relative_to(root)).exists() for p in skipped)
for tag in ('desktop','touch'):
    preview=read(docs/(tag+'.json'))
    assert set(w.SITES).issubset(preview['towns'])
    assert w.PORTS.issubset({k.split('@')[0] for k in preview['ports']})
    assert not preview['missing']
    assert set(preview['towns'])==set(w.SITES)|{'guonei','yizhou'}
assert read(docs/'desktop.json')==read(docs/'touch.json')
strength=min(min(v[axis]['strength']) for v in plates.values() for axis in ('x','y'))
assert strength>25
art_bytes=sum((root/name).stat().st_size for name in required)
old_bytes=sum(p.stat().st_size for p in skipped)
stats=dict(people=len(expected),court=len(court),distinct_new=len(painted),min_side=min(painted.values()),
           median_side=median(painted.values()),max_side=max(painted.values()),unmatched=missing,
           portraits_by_plate={k:len(v['ids']) for k,v in roster.items()},minimum_cut_contrast=strength,
           town_designs=sum(k.startswith('assets/regional/town-') for k in required),
           port_designs=sum(k.startswith('assets/regional/port-') for k in required),
           towns=len(preview['towns']),landings=len(preview['ports']),local_archive_files=len(skipped),
           old_bytes=old_bytes,new_bytes=art_bytes,net_artwork_saved=old_bytes-art_bytes)
(docs/'coverage.json').write_text(json.dumps(stats,indent=1)+'\n')
print(len(files),'unique deployed paintings and icons;',len(skipped),'archive files not bundled;',old_bytes-art_bytes,'artwork bytes saved')
