"""Recompute paired motion77 metrics with the Python standard library."""
from pathlib import Path
import gzip
import json
from statistics import median

ROOT = Path(__file__).resolve().parent


def read(key):
    with gzip.open(ROOT / (key + '.json.gz')) as f:
        return json.load(f)


def compare(pairs, field):
    x, y = [median(r[field] for r in arm) for arm in pairs]
    return f'{x:,.1f} → {y:,.1f} ({100*(y/x-1):+.1f}%)'


def paired(rows, labels, repeat_key):
    arms = [[r for r in rows if r['arm'] == arm] for arm in labels]
    assert len(rows) == 6
    for a in arms:
        assert sorted(r[repeat_key] for r in a) == [0, 1, 2]
    return arms


def report(prefix):
    print('\n### ' + ('首輪' if prefix else '交付版') + '\n')
    print('| 寬度 | 主執行緒 ms | 拖曳 FPS | P95 ms |')
    print('|---:|---:|---:|---:|')
    for name in ('map', 'uhd'):
        data = read(prefix + name)
        assert not data['errors']
        for w in sorted(set(r['width'] for r in data['rows'])):
            rows = [r for r in data['rows'] if r['width'] == w]
            arms = paired(rows, ['base', 'optimized'], 'round')
            for r in rows:
                assert r['settled'] and len(r['times']) == 120
                for field in ('start', 'end', 'size', 'marks', 'zoom', 'zoomBox', 'box'):
                    assert r[field] == rows[0][field]
                for a, b in zip(r['checks'], rows[0]['checks'], strict=True):
                    for key in ('box', 'camera', 'dpr', 'cities', 'client'):
                        assert a[key] == b[key]
                assert abs(sum(r['times']) - r['elapsed']) < .01
                assert r['p95'] == sorted(r['times'])[113]
                r['fps'] = 120000 / r['elapsed']
            fps, p95 = [median(r[k] for r in arms[1]) for k in ('fps', 'p95')]
            print(f'| {w} | {compare(arms, "taskMs")} | {fps:.2f} | {p95:.2f} |')
    print('\n| 手勢 | 放手至最終地表 ms |\n|---|---:|')
    data = read(prefix + 'settle')
    assert not data['errors']
    for scene, gesture, title in ((1, 'pan', '2560 拖曳'), (1, 'wheel', '2560 滾輪'),
                                  (5, 'pan', '402 拖曳'), (5, 'pinch', '402 雙指')):
        records = [r for r in data['samples'] if r['scene'] == scene and r['gesture'] == gesture]
        arms = paired(records, [0, 1], 'round')
        for r in records:
            assert r['refreshed'] and abs(r['targetWidth']-r['presentedWidth']) < 1.5
            for key in ('start', 'end', 'size', 'box', 'cities'):
                assert r[key] == records[0][key]
        print(f'| {title} | {compare(arms, "ms")} |')
    print('\n| 連線及寬度 | 按鈕可用 ms | 可點城市 ms | 按鈕可用前收到標頭的正文大小 B |')
    print('|---|---:|---:|---:|')
    for name in (['cold'] if prefix else ['cold', 'limited']):
        trial = read(prefix + name)
        assert not trial['errors']
        for width in [440, 2560]:
            rows = [r for r in trial['rows'] if r['width'] == width]
            arms = paired(rows, ['base', 'optimized'], 'repeat')
            assert all(r['hits'] == 130 and sum(a[1] for a in r['cold']) == r['bytes'] for r in rows)
            mode = '50 Mbps' if name == 'limited' else '不限速'
            print(f'| {mode} {width} | {compare(arms, "enabledMs")} | {compare(arms, "mapMs")} | {compare(arms, "bytes")} |')


if __name__ == '__main__':
    for row in read('quality'):
        assert not row['errors'] and row['scroll'] == [0, 0]
        if row['arm']:
            before = next(r for r in read('quality') if not r['arm'] and r['width'] == row['width'])
            assert row['snapshots'] == before['snapshots'] and row['final'] == before['final']
            assert all(abs(x-a) <= 1 and abs(y-b) <= 1 and active for x, y, a, b, active in row['positions'])
    assert not read('scenes')['errors']
    report('')
    report('trial-')
