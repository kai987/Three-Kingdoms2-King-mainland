"""Recompute the changes to the opening distributions and the fixed frame checks."""
import json
from pathlib import Path
from PIL import Image, ImageChops

root = Path('build/kin51')


def rows(filename):
    return [json.loads(line) for line in (root/filename).read_text().splitlines()]


def saves(version):
    data = rows(version+'.jsonl')
    result = {(r['name'],r['full']):r['save'] for r in data}
    assert len(result)==len(data)==60
    return result


before, after = saves('before'),saves('after')
assert set(before)==set(after)
changed = sorted(k for k in before if before[k]!=after[k])
print('Paired',len(before),'unmatched',len(before.keys() ^ after.keys()),'save changes',changed)
assert changed == [('200-01',0),('200-01',1)]
samples = rows('ui.jsonl')
assert len(samples)==4
for row in samples:
    assert not row['errors'] and row['scenario']==['400','400']
    if row['width']<1000:
        assert all(frame[4]=='visible' for frame in row['frames'])
        continue
    prefix = f"{row['skin']}-{row['width']}"
    start, middle, end = [Image.open(root/f'{prefix}-{k}.png').convert('RGB') for k in ('0','0.5','1')]
    top, bottom = row['frames'][0][:2]
    for step in (middle,end):
        diff=ImageChops.difference(start,step).getbbox()
        print(prefix, 'height',start.height,'fixed insets',top,bottom,'changed pixels bounded by',diff)
        assert diff and diff[1]>=top and diff[3]<=start.height-bottom
