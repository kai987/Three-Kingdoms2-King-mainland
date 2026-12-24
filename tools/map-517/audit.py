"""Recalculate framing and pose statistics offline, without invoking the solver."""
from collections import Counter
from pathlib import Path
from statistics import mean
import json
import hashlib
import os

revision = 518 if os.getenv('TK2_PORTRAITS') == '518' else 517
docs = Path(f'docs/verification/map-{revision}')


def rows(name):
    return [json.loads(line) for line in (docs / (name + '.jsonl')).read_text().splitlines()]


def value(row, axis):
    return mean(p[axis] for p in row['pose'] if p)


def cell(row, flip=False):
    x = value(row, 0) * (-1 if flip else 1)
    y = value(row, 1)
    col = 0 if x <= -10 else 2 if x >= 10 else 1
    line = 0 if y >= 10 else 2 if y <= -10 else 1
    return line * 3 + col


def hist(data):
    counts = Counter(data)
    return [counts[j] for j in range(9)]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit():
    after, choices, base = map(rows, ['after', 'selection', 'baseline'])
    if revision == 518:
        before, prior = map(rows, ['../map-517/after', '../map-517/selection'])
        expected = {r['num'] for r in prior if r['zone'] >= 6} | {5}
        assert len(expected) == 124 and prior[5]['name'] == '庞统'
    else:
        before = rows('before')
    plans = json.loads((docs / 'sheets.json').read_text())
    assert plans.keys() == json.loads((docs / 'prompts.json').read_text()).keys()
    if revision == 518:
        assert {j for p in plans.values() for j in p['ids']} == expected
    else:
        assert len(plans) == 32
    files = {}
    for key, plan in plans.items():
        meta = json.loads((docs / 'boundaries' / (key + '.json')).read_text())
        points = rows('measurements/' + key)
        assert [r['num'] for r in points] == plan['ids']
        for tile, result in zip(meta['tiles'], points, strict=True):
            num = result['num']
            assert tile['id'] == base[num]['id'] and tile['num'] == num
            assert result['sha'] == tile['hash']
            files[key, num] = result
    assert len(choices) == len({r['sha'] for r in after}) == 1224
    assert len({r['id'] for r in base[:1220]}) == 1220
    offsets, margins, single = [], [], []
    for j, (src, dst, pick, old) in enumerate(zip(before, after, choices, base, strict=True)):
        assert j == src['num'] == dst['num'] == pick['num'] == old['num']
        assert pick['id'] == old['id'] + ('@royal' if j >= 1220 else '')
        if revision == 518:
            prev = prior[j]
            assert pick['name'] == old['name'] == prev['name'] and pick['id'] == prev['id']
            assert cell(src, old['flip']) == old['zone'] == prev['zone']
            assert pick['zone'] < 6
            if j in expected:
                assert pick['key'] != 'old' and dst['sha'] != src['sha']
                assert 3 <= pick['zone'] <= 5
            else:
                assert pick['key'] == 'old' and pick['frame'] == prev['frame']
        else:
            assert cell(src) == cell(old)
        assert cell(dst, pick['flip']) == pick['zone']
        chosen = src if pick['key'] == 'old' else files[pick['key'], j]
        assert dst['sha'] == chosen['sha'] == pick['sha'] == sha(Path('game' + old['path']))
        if not all(dst['pose']):
            single.append(pick['name'])
        cx, cy, span, mirror = pick['frame']
        assert mirror == int(pick['flip'])
        for i in (3, 11, 13, 15, 17, 19):
            dx = (1000 * value(dst, i) - cx) / (.8 * span)
            dy = (1000 * value(dst, i + 1) - cy) / span
            distance = max(abs(dx), abs(dy))
            if i == 3:
                offsets.append(distance)
            else:
                margins.append(.5 - distance)
    browser = json.loads((docs / 'browser.json').read_text())
    assert browser['count'] == 1224 and max(browser['max'], max(offsets)) <= .05
    assert min(browser['margin'], min(margins)) > 0
    regular = choices[:1220]
    distribution = hist(r['zone'] for r in regular)
    if revision == 518:
        assert distribution == [146, 49, 146, 281, 317, 281, 0, 0, 0]
    else:
        assert distribution == [146, 49, 146, 244, 268, 244, 49, 25, 49]
    print(json.dumps(dict(
        before=hist(cell(r, base[i].get('flip', False)) for i, r in enumerate(before[:1220])), after=distribution,
        royal=hist(r['zone'] for r in choices[1220:]), candidates=len(files),
        new=sum(r['key'] != 'old' for r in regular),
        reflected_old=sum(r['key'] == 'old' and r['flip'] for r in regular),
        reflected_new=sum(r['key'] != 'old' and r['flip'] for r in regular),
        single=single, max_offset=max(offsets), min_margin=min(margins),
        browser=browser), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    audit()
