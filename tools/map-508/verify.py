"""Cross-check the original art, the game catalog, the audit and browser outputs."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

base='b4c946cd2549cc9688a38c3c58770c44b97eddae'
evidence=Path('docs/verification/map-508')
art=Path('game/assets/loading')
recorded=Path(sys.argv[1]) if len(sys.argv)>1 else evidence

def rows(root,name,sep='\t'):
    with (root/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f,delimiter=sep))

history=rows(evidence,'coverage.csv',',')
timeline=rows(evidence,'timeline.tsv')
encoded=rows(evidence,'encode.tsv')
desktop=rows(recorded,'desktop.tsv')
mobile=rows(recorded,'touch.tsv')
frames=rows(recorded,'frames.tsv')
originals=set(subprocess.check_output(['git','ls-tree','-r','--name-only',base,'game/assets/loading'],text=True).splitlines())
plates={r['art']:r for r in history}
assert len(history)==len(plates)==90
assert len({r['chapter'] for r in history})==24
assert len(timeline)==len(desktop)==len(mobile)==108 and len(frames)==109
assert frames[0]['key']==frames[-1]['key']
assert [r['type'] for r in timeline]==['history']*102+['IF']*6
assert set(plates)<={r['image'] for r in timeline}
assert len({r['source'] for r in json.loads(Path('tools/map-508/paintings.json').read_text())['scenes'].values()})==62
assert len({r['PNG'] for r in encoded})==len(encoded)==62
masters={r['key']:r for r in encoded}
hashes=set()
for i,(t,d,m,f) in enumerate(zip(timeline,desktop,mobile,frames[:-1],strict=True)):
    key=t['image']
    assert t['scenario']==d['scenario']==m['scenario']
    assert key==d['image']==m['image']==f['key']
    assert d['caption']==f['caption'] and m['caption'],key
    assert d['full']=='3840x2160' and f['width']=='3840' and f['height']=='2160'
    assert d['preview']==m['preview']=='1672x941'
    if key in plates:
        assert plates[key]['chapter']==t['scenario'] and plates[key]['group']==t['group']
        assert bool(int(plates[key]['new']))==(key in masters)
    folder=art if key in ['winter-beacon','red-fleet','river-dusk','spring-town'] else art/'history'
    for tier,name in [('','preview'),('4k','UHD')]:
        src=folder/tier/(key+'.webp')
        digest=hashlib.sha256(src.read_bytes()).hexdigest()
        assert digest not in hashes,src
        hashes.add(digest)
        if key in masters:
            assert str(src) not in originals and digest==masters[key][name]
        else:
            assert str(src) in originals
            assert subprocess.check_output(['git','show',base+':'+str(src)])==src.read_bytes()
assert len(hashes)==216
print('24 historical scenarios / 90 unique groups / 28 original matches / 62 new')
print('108 matched cover and menu captions, 108 desktop UHD and',sum(r['full']!='-' for r in mobile),'touch enlargements')
print('216 different encodings, 46 original pairs unchanged, no missing or unpaired rows')
