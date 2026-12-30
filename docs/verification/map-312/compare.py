"""Rebuild the undirected display graph independently from the two browser dumps."""
from collections import defaultdict
import json
import math
import zlib
from functools import cache
from pathlib import Path

root = Path('build/m312')


def graph(paths):
    links = defaultdict(set)
    ends, edges = set(), set()
    length = 0
    zero = duplicate = 0
    for d in paths:
        for line in d.split('M')[1:]:
            points = [tuple(map(float, p.split())) for p in line.split('L')]
            for a, b in zip(points, points[1:]):
                if a == b:
                    zero += 1
                    continue
                key = tuple(sorted((a, b)))
                duplicate += key in edges
                edges.add(key)
                links[a].add(b)
                links[b].add(a)
                length += math.dist(a, b)
            if any(a != points[0] for a in points):
                ends.update([points[0], points[-1]])
    ends.update(p for p, adj in links.items() if len(adj) != 2)
    return links, ends, dict(nodes=len(paths), empty=paths.count(''), zero=zero, duplicate=duplicate,
                             edges=len(edges), length=round(length, 3))


def components(links, anchors):
    unseen = set(links)
    result = set()
    while unseen:
        start = unseen.pop()
        todo, group = [start], {start}
        while todo:
            for v in links[todo.pop()]:
                if v in unseen:
                    group.add(v)
                    unseen.remove(v)
                    todo.append(v)
        result.add(frozenset(group & anchors))
    return result


terrain = zlib.decompress(Path('game/map-source/road-relief.zlib').read_bytes())
assert len(terrain) == 936 * 900


@cache
def water(a, b):
    # EQC chart cells are two units wide. Test both sides of every grid
    # boundary exactly, including short diagonals near cell corners.
    points = {0., 1.}
    for x, y in zip(a, b):
        if x != y:
            points.update((k*2-x)/(y-x) for k in range(math.floor(min(x,y)/2)+1, math.ceil(max(x,y)/2)))
    order = sorted(points)
    points.update((p+q)/2 for p, q in zip(order, order[1:]))
    cells = {int((a[0]+(b[0]-a[0])*t)/2) + 936*int((a[1]+(b[1]-a[1])*t)/2) for t in points}
    return {k for k in cells if not terrain[k] or terrain[k] >= 128}


def crossed(links):
    return set().union(*(water(a, b) for a in links for b in links[a] if a < b))


def check_walks(old, new, anchors):
    """Trace each original run between anchors in order, within 3.65 chart units."""
    walked = set()
    changed = runs = 0
    forks = set()
    for start in sorted(anchors):
        for step in old[start]:
            if (start, step) in walked:
                continue
            path = [start, step]
            while path[-1] not in anchors:
                path.append(next(v for v in old[path[-1]] if v != path[-2]))
            runs += 1
            for a, b in zip(path, path[1:]):
                walked.update(((a, b), (b, a)))
            if all(b in new.get(a, ()) for a, b in zip(path, path[1:])):
                continue
            changed += 1
            samples = [start]
            for (x, y), (u, v) in zip(path, path[1:]):
                n = math.ceil(math.hypot(u-x, v-y)*4)
                samples.extend((x+(u-x)*i/n, y+(v-y)*i/n) for i in range(1, n+1))
            # BFS constrained by distance to the old path. Never substitute a
            # roundabout connection to the same endpoint elsewhere in the graph.
            prev, todo = {start: None}, [start]
            for p in todo:
                if p == path[-1]:
                    break
                for q in new[p]:
                    if q in prev or q in anchors and q != path[-1]:
                        continue
                    n = math.ceil(math.dist(p, q)*2)
                    if all(any(math.dist((p[0]+(q[0]-p[0])*i/n, p[1]+(q[1]-p[1])*i/n), s) <= 3.65
                               for s in samples) for i in range(1, n+1)):
                        prev[q] = p
                        todo.append(q)
            assert path[-1] in prev, ('unmatched run', path)
            p = path[-1]
            trace = [p]
            while prev[p] is not None:
                q = prev[p]
                if len(new[q]) > 2 and q not in anchors:
                    forks.add(q)
                n = math.ceil(math.dist(p, q)*4)
                trace.extend((p[0]+(q[0]-p[0])*i/n, p[1]+(q[1]-p[1])*i/n) for i in range(1, n+1))
                p = q
            assert all(any(math.dist(s, t) <= 3.65 for t in trace) for s in samples), ('lost bend', path)
    assert len(walked) == sum(map(len, old.values()))
    return dict(runs=runs, changed=changed, shared_forks=len(forks))


def compare(a, b):
    old, anchors, before = graph(a['roads'])
    new, _, after = graph(b['roads'])
    assert before['length'] > after['length'] and not any(after[k] for k in ('empty', 'zero', 'duplicate'))
    assert anchors <= new.keys(), ('missing', anchors - new.keys())
    assert not any(len(adj) == 1 and p not in anchors for p, adj in new.items()), 'new loose end'
    assert components(old, anchors) == components(new, anchors), 'changed connectivity'
    assert all(a[k] == b[k] for k in a if k != 'roads'), 'non-road geometry changed'
    assert a.get('projection', 'eqc') == 'eqc'
    added_water = crossed(new) - crossed(old)
    assert not added_water, ('new water cells', added_water)
    return dict(before=before, after=after, routes=check_walks(old, new, anchors),
                anchors=len(anchors), components=len(components(old, anchors)), added_water=len(added_water),
                cities=len(a['cities']), bridges=len(a['bridges']), water=len(a['water']))


def load(path):
    return json.loads(path.read_bytes())


boards = {}
forks = defaultdict(list)
for path in sorted((root/'before').glob('*.json')):
    old, fitted = load(path), load(root/'after'/path.name)
    assert fitted == load(root/'current'/path.name), ('browser replay mismatch', path)
    boards[path.stem] = compare(old, fitted)
    _, anchors, _ = graph(old['roads'])
    links, _, _ = graph(fitted['roads'])
    added = {p for p in links if p not in anchors and len(links[p]) > 2}
    assert len(added) == boards[path.stem]['routes']['shared_forks']
    for p in added:
        forks[p].append(path.stem)
assert len(boards) == len(list((root/'after').glob('*.json'))) == 60
assert len(list((root/'current').glob('*.json'))) == len(boards)
live = [load(root/(s+'.json')) for s in ('before', 'after')]
for snapshot in live:
    snapshot['roads'] = [line for line, in snapshot['roads']]
print(json.dumps(dict(unpaired=[], game=compare(*live), setup=boards,
                      forks=[dict(point=p, boards=forks[p]) for p in sorted(forks)]), indent=1))
