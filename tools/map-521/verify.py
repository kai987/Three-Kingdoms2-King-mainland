"""Compare the five local sets against Git and check all release decisions."""
from collections import Counter
from pathlib import Path
from hashlib import sha256, sha1
import csv, json, subprocess

d = Path('docs/verification/map-521')
refs = [
    'bf7b824716324b2bb8c414ac52182a8100b448a6',
    'f66bffa031d97bdbe77923691bc5c34ebdb9703f',
    '0c4e6b44002594adc0628d26f3294e18b6944cfb',
    '652e1abfb8627f8aa629dbd4734471aaf8650590',
    'e0639482fcc8732e374cc3e4c267b24b5ab2ea77',
]
if __name__ == '__main__':
    data = json.loads((d/'review.json').read_text())
    index = list(map(json.loads, (d/'index.jsonl').read_text().splitlines()))
    assert len(index) == len(data['people']) == 1224
    assert len({p['path'] for p in index}) == 1224
    for k, ref in enumerate(refs):
        listing = subprocess.check_output(['git','ls-tree','-r',ref,'game/assets/officers','game/assets/court/rulers'])
        git = {path: entry.split()[-1] for entry,path in
               (line.split('\t') for line in listing.decode().splitlines())}
        root = Path(f'build/m{517+k}/old') if k<4 else Path('.')
        for p in index:
            path = 'game'+p['path']
            img = (root/path).read_bytes()
            oid = sha1(b'blob %d\0'%len(img)+img).hexdigest()
            assert git[path] == oid and sha256(img).hexdigest() == p['sha'][k], (path,ref)
    people = data['people']
    ids = [r['id'] for r in people]
    assert ids == [r['id'] for r in index]
    assert Counter(r['action'] for r in people) == {'重绘':29,'精修':94,'保留':1023,'对照候选':78}
    assert Counter(r['action'] for r in people if r['women']) == {'重绘':9,'精修':9,'保留':37}
    assert {r['name'] for r in people if '复原战盔' in r['tags']} == {'徐盛','孙韶','魏延','夏侯渊'}
    assert sum('细化' in r['tags'] and r['action']=='精修' for r in people) == 29
    assert {r['name'] for r in people if r['locked'] and r['action']=='保留'} == {'赵氏贞','祝融'}
    for v, count in [(519,1840),(520,143)]:
        pairs = json.loads((d/'scores.json').read_text())[str(v)]['pairs']
        assert len(pairs) == len({(i,j) for i,j,s in pairs}) == count
        assert all(i<j and s>=.85 and ids[i].split('@')[0]!=ids[j].split('@')[0] for i,j,s in pairs)
    actions = {r['n'] for r in people if r['action']!='保留'}
    assert pairs == data['pairs']
    assert all({i,j} & actions for i,j,_ in pairs)
    assert all(any(({i,j}&actions)=={r['n']} for i,j,_ in pairs) for r in people if r['action']=='对照候选')
    with (d/'review.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))[1:]
    assert [(r[0],r[1],r[3],r[6]) for r in rows] == [
        (p['name'],p['action'],p['note'],p['id']) for p in sorted(people,key=lambda p:p['order'])]
    print(json.dumps(dict(versions=len(refs),git_matches=len(refs)*len(index),csv=len(rows),pairs=len(pairs),
                          unmatched=0,uncovered=0)))
