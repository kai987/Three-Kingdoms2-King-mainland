"""Recompute the delivery, input and timing comparisons from archived samples."""
from pathlib import Path
from statistics import median
import gzip
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'docs/verification/cdn72'


def read(name):
    path = BASE / f'{name}.json'
    return json.loads(path.read_bytes() if path.exists() else gzip.decompress(
        path.with_suffix('.json.gz').read_bytes()))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check():
    before, after = read('before'), read('after')
    assert before['commit'] == read('plan')['baseline']
    for manifest in (before, after):
        assert sha((json.dumps(manifest['files'], separators=(',', ':'), ensure_ascii=False) + '\n').encode()) == manifest['content_sha256']
    original, site = before['files'], after['files']
    remote, upload = read('remote'), read('upload')
    art = gzip.decompress((BASE / 'art.json.gz').read_bytes())
    assert site['runtime/art.json'] == {'bytes': len(art), 'sha256': sha(art)}
    data = json.loads(art)
    config = json.loads((ROOT / 'game/config/art-delivery.json').read_bytes())
    assert config == {k: data[k] for k in config} == {k: remote[k] for k in config}
    assert not remote['failures'] and not upload['errors']
    objects = data['files']
    assert set(original) - set(site) == set(objects)
    assert set(site) - set(original) == {'runtime/art.json'}
    assert len(upload['ok']) == len(objects) == 7592
    assert objects == remote['results'] == {key: {'sha256': h, 'bytes': n} for key, h, n in upload['ok']}
    assert all(original[key] == (site.get(key) or objects[key]) for key in original if key.startswith('assets/'))
    for group, stamp in config['groups'].items():
        keys = sorted(k for k in objects if k.startswith('assets/' + group + '/'))
        assert keys and sha(''.join(k + ' ' + objects[k]['sha256'] + '\n' for k in keys).encode()) == stamp
        print(group, len(keys), sum(objects[k]['bytes'] for k in keys))
    old, new = [sum(f['bytes'] for f in m.values()) for m in (original, site)]
    assert new < 10**9
    print('Pages', old, new, 'reduction %', round(100 * (1 - new / old), 3))
    print('CDN', len(objects), sum(x['bytes'] for x in objects.values()), 'retries', len(remote['retries']))
    for name in ('cold', 'limited'):
        cold = read(name)
        assert not cold['errors'] and len(cold['rows']) == 12
        assert len({r['hits'] for r in cold['rows']}) == 1
        for width in (2560, 440):
            for arm in ('base', 'optimized'):
                group = [r for r in cold['rows'] if r['width'] == width and r['arm'] == arm]
                assert [r['repeat'] for r in group] == [0, 1, 2]
                for row in group:
                    assert row['hits'] > 0 and row['bytes'] == sum(n for _, n, _ in row['cold'])
                    if name == 'cold':
                        assert any(k == 'assets/map-regions.webp' for k, _, _ in row['cold']) == (arm == 'base')
                print(name, width, arm, *(round(median(r[k] for r in group), 1)
                                          for k in ('bytes', 'enabledMs', 'mapMs')))
    for name, flag in [('map', '--phones'), ('uhd', '--uhd')]:
        subprocess.run(['node', 'tools/gl61/map.cjs', str(BASE / (name + '.json')), 'verify', flag,
                        '--sustained'], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
        for r in read(name)['summary']:
            print('Drag', r['width'], round(r['fps'][1], 2), round(r['p95'][1], 2),
                  'task delta %', round(-r['reductionPct'], 2))
    settle = read('settle')
    assert not settle['errors'] and len(settle['samples']) == 24
    for scene, gesture in [(1, 'pan'), (1, 'wheel'), (5, 'pan'), (5, 'pinch')]:
        pair = []
        for arm in (0, 1):
            vals = [r for r in settle['samples'] if (r['scene'], r['gesture'], r['arm']) == (scene, gesture, arm)]
            assert len(vals) == 3 and all(r['preview'] == 12 and r['refreshed'] and r['cities'] for r in vals)
            pair.append(round(median(r['ms'] for r in vals), 1))
        print('Settle', scene, gesture, *pair)
    turns = read('switch')
    assert not turns['errors'] and len(turns['rows']) == 9 and len(turns['storage']) == 3
    for row in turns['rows']:
        assert len(row['row']) == 9 and row['row'][0] == row['row'][-1]
        assert all(x['camera']['zoom'] == x['z'] and x['hits'] == row['row'][0]['hits'] > 0 for x in row['row'])
    for ctx in turns['storage']:
        assert (not ctx['keys'] if ctx['blocked'] else 0 < len(ctx['keys']) <= 160)
        assert ctx['requests'] and all(path.startswith('/v1/' + config['groups']['map-426'] + '/assets/map-426/') for path in ctx['requests'])
        print('Cache', ctx['width'], len(ctx['keys']), 'entries')


if __name__ == '__main__':
    check()
