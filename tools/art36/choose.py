"""Choose one original crop per role. Do not transform a pose to reach a quota."""

from collections import Counter, defaultdict
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix
from plan import b, d, save, read

slots = read(d / 'slots.json')
trials = read(b / 'trials.json')
drop = read(d / 'review.json') if (d / 'review.json').exists() else {}
clerks = read(b / 'clerks.json')
keys = [
    k for k, t in trials.items() if not t.get('reject') and k not in drop and clerks[k][1] < 0.85
]
targets = {'LU': 9, 'RU': 10, 'L': 36, 'F': 72, 'R': 37}
vectors = np.stack([np.load(b / 'vectors' / (trials[k]['sha'] + '.npy')) for k in keys])
sim = np.triu(vectors @ vectors.T, 1)
by_id = defaultdict(list)
by_dir = defaultdict(list)
costs = []
for i, k in enumerate(keys):
    t = trials[k]
    n = t['n']
    s = slots[str(n)]
    by_id[n].append(i)
    by_dir[s['sex'], t['z']].append(i)
    costs.append(
        -1000
        + 0.15 * (t['z'] != s['direction'])
        + 0.03 * abs(t['gap'] - 20)
        + 0.01 * abs(t['chin'] - 194)
        + i * 0.00001
    )
rows = []
cols = []
vals = []
rhs = []


def limit(subset, count):
    for i in subset:
        rows.append(len(rhs))
        cols.append(i)
        vals.append(1)
    rhs.append(count)


for indices in by_id.values():
    limit(indices, 1)
for (sex, z), indices in by_dir.items():
    limit(indices, targets[z])
for i, j in zip(*np.where(sim >= 0.80)):
    u, v = [slots[str(trials[keys[o]]['n'])] for o in [i, j]]
    if trials[keys[i]]['n'] == trials[keys[j]]['n']:
        continue
    if sim[i, j] >= 0.85 or (set(u['styles']) == set(v['styles']) and sim[i, j] >= 0.82):
        limit([i, j], 1)
    costs[i] += float(sim[i, j] - 0.8)
    costs[j] += float(sim[i, j] - 0.8)
matrix = coo_matrix((vals, (rows, cols)), shape=(len(rhs), len(keys)))
solution = milp(
    costs,
    integrality=1,
    bounds=Bounds(0, 1),
    constraints=LinearConstraint(matrix, -np.inf, rhs),
    options={'mip_rel_gap': 0},
)
assert solution.success
ix = np.flatnonzero(solution.x > 0.5)
selected = {trials[keys[i]]['n']: keys[i] for i in ix}
save(b / 'best.json', dict(sorted(selected.items())))
failed = sorted(set(range(33, 361)) - set(selected))
print(
    'selected',
    len(selected),
    'of 328, missing',
    len(failed),
    'of which',
    sum(n in by_id for n in failed),
    'for direction, similarity or additional review',
)
print('pairs', int((sim[np.ix_(ix, ix)] >= 0.80).sum()), 'max', sim[np.ix_(ix, ix)].max())
for sex in (0, 1):
    print(
        'needed',
        sex,
        Counter(targets)
        - Counter(trials[k]['z'] for n, k in selected.items() if (n + 1) % 2 == sex),
    )
print('unfilled', failed[:12])
