"""Join native-input records by delivered SHA-256, not just by reused scene names."""
from pathlib import Path
from collections import Counter
import csv,hashlib
from PIL import Image
root=Path('docs/verification')
out=Path('build/m503/public/map510')
def rows(name):
    with (root/name).open() as f:
        yield from csv.DictReader(f,delimiter='\t')
known={}
for source in ['map-508/encode.tsv','map-510/art.tsv']:
    for row in rows(source):
        known[row['UHD']]=(source,row['width']+'×'+row['height'])
entries=list(rows('map-510/frames.tsv'))
assert entries[0]['key']==entries[-1]['key']
stats=Counter()
seen=set()
with (out/'cover-source.csv').open('w',encoding='utf-8-sig',newline='') as f:
    report=csv.writer(f,lineterminator='\n')
    report.writerow(['輪播序號','場景','檔名','遊戲大圖尺寸','已核對來源尺寸','來源記錄','大圖 SHA-256'])
    for row in entries[:-1]:
        k=row['key']
        folder='' if k in {'spring-town','winter-beacon','river-dusk','red-fleet'} else 'history'
        path=Path('game/assets/loading')/folder/'4k'/(k+'.webp')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        with Image.open(path) as img:
            assert img.size==(3840,2160)
        assert digest not in seen
        seen.add(digest)
        source,size=known.get(digest,('未收錄','未核實'))
        stats[size]+=1
        report.writerow([row['frame'],row['caption'],k,'3840×2160',size,source,digest])
assert len(seen)==208
print('UHD',len(seen),'input sizes',dict(stats))
