"""Recount without relying on the production scripts or local model caches."""
import json
from collections import Counter
from pathlib import Path
from statistics import median

docs = Path('docs/verification/art37')

def load(name):
    return json.loads((docs / (name + '.json')).read_text())

base, installed, compare = map(load, ('base', 'installed', 'compare'))
all_rows = load('all')
images = list(installed.values())
assert set(installed) == {'/' + t['path'] for t in base.values() if t['advice'] != '暂留'}
assert len({r['sha'] for r in images}) == len(images) == 1282
for r in images:
    assert r['side'] >= 274 and not all_rows[r['source']].get('reason')
    assert abs(r['yaw']) <= 25 and -10 < r['pitch'] <= 16
    assert abs(r['yaw']) >= 10 or r['pitch'] <= 0
    assert r['gap'] / r['side'] >= .018
    assert r['key'] == base[str(r['id'])]['key']
def stats(seq):
    seq = sorted(seq)
    return [seq[0], median(seq), seq[-1]]

margins = [t['gap'] / t['side'] for t in images]
sizes = Counter(r['side'] for r in images)
summary = dict(
    frozen=Counter(t['advice'] for t in base.values()),
    persons=len({r['key'] for r in images}),
    files=len(images),
    slots=Counter(r['group'] for r in images),
    originals=len(load('sheets')),
    candidates=len(all_rows),
    screening=Counter(r.get('reason','usable') for r in all_rows.values()),
    side=dict(sorted(sizes.items())),
    passes=Counter(r['passes'] for r in images),
    yaw=stats(t['yaw'] for t in images),
    pitch=stats(t['pitch'] for t in images),
    direction=Counter(t['direction'] for t in images),
    margin=stats(margins),
    margin_below_target=sum(v < .05 for v in margins),
    margin_in_target=sum(.05 <= v <= .10 for v in margins),
    margin_above_target=sum(v > .10 for v in margins),
    previous_similarity=stats(t['match'] for t in images),
    same_person_pairs=len(compare['same']),
    other_person_pairs_flagged=len(compare['other']),
    previously_flagged_in_other=sum(pair[-2] >= .85 for pair in compare['other']),
)
print(json.dumps(summary, ensure_ascii=False, indent=2))
