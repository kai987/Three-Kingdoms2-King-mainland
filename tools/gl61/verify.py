"""Independently verify the archived WebGL, browser and native measurements."""
import json
from pathlib import Path
from statistics import mean, median
import subprocess
import sys

root = Path('docs/verification/gl61')
plan = json.loads((root / 'plan.json').read_text())
turns = json.loads(Path(plan['turn']['plan']).read_text())
assert turns['repeat'] == plan['turn']['repeats']
for field in ('warmup', 'turns'):
    assert turns[field] == plan['turn'][field]
subprocess.run([sys.executable, 'tools/perf60/turns.py', 'verify', root/'turns.json'], check=True)
subprocess.run(['node', 'tools/gl61/map.cjs', root/'map.json', 'verify'], check=True)
maps = json.loads((root / 'map.json').read_text())
for row in maps['rows']:
    assert len(row['times']) == len(row['inputs']) == 36
    assert abs(sum(row['times']) - row['elapsed']) < 1e-6
    assert sorted(row['times'])[34] == row['p95']
    assert [c['camera']['zoom'] for c in row['checks']] == plan['map']['zooms']
scenes = json.loads((root / 'scenes.json').read_text())
assert not scenes['errors']
assert [(r['engine'], r['mobile'], r['disable']) for r in scenes['results']] == [
    ('chromium', False, False), ('chromium', True, False),
    ('chromium', True, True), ('webkit', True, False)]
for row in scenes['results']:
    assert row['aligned'] and row['tap'] and row['cities'] and row['overflow'] == 0
    assert row['originalOverview'] and len(row['overviews']) == len(set(row['overviews']))
    assert '/assets/map-426/winter/expanded.webp' in row['overviews']
    if row['disable']:
        assert not row['layers']
    else:
        assert {'terrain', 'water', 'border', 'road-trunk', 'ports'} <= set(row['layers'])
    if not row['disable'] and row['engine'] == 'chromium':
        assert row['terrain'] == row['cached'] and row['hiddenRoads'] and row['hiddenInSvg'] and row['channels']
        assert 'army' in row['army'] and row['switched'] == 'court'
        if not row['mobile']:
            assert row['lossRestored'] == row['cities']
signatures = set()
for platform in ['desktop', 'touch']:
    print(platform, flush=True)
    data = root/platform
    subprocess.run([sys.executable, 'tools/perf60/web.py', data], check=True)
    for arm in ['control', 'new']:
        row = json.loads((data / (arm+'.jsonl')).read_text())
        signatures.add((row['save_sha256'], *row['save_checksums'], *row['view_checksums']))
        if platform == 'touch':
            assert row['touch'] == dict(viewport=dict(width=390, height=844), hasTouch=True,
                                        isMobile=True, deviceScaleFactor=2)
        else:
            assert 'touch' not in row
        for key in ('strategicAI', 'routes'):
            times = [sample[key] for sample in row['samples']]
            print(arm, key, 'mean', round(mean(times), 2), 'median', round(median(times), 2))
assert len(signatures) == 1
