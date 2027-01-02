"""Recompute the ai86 acceptance gates from individual paired observations."""
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault('ENGINE_EVIDENCE', 'docs/verification/ai86')
from tools.ai85 import check as paired


def report(label, rows, gate=True):
    paired_report(label, rows, gate=False)
    if not gate:
        return
    old, new = [mean(side) for side in zip(*(r['turn'] for r in rows))]
    assert new < old and all(b <= a * 1.05 for a, b in (r['turn'] for r in rows))
    if label in ('desktop', 'touch', 'iphone'):
        assert sum(r['view'][1] for r in rows) < sum(r['view'][0] for r in rows)
    print('30% target', round(old * 0.7, 2), 'ms, gap', round(new - old * 0.7, 2), 'ms')


def work():
    a, b = paired.read('base-profile.json'), paired.read('new-profile.json')
    assert a['pages'] == b['pages'] and len(a['pages']) == 64
    for prefix in ('page ', 'demands ', 'offers '):
        def by_phase(data):
            return [data['counts'][prefix + p] for p in ('urgent', 'followup', 'elective')]
        assert by_phase(a) == by_phase(b)
        print(prefix + 'urgent, followup, elective', *by_phase(a))
    print('ordered candidate pages', a['pages'])
    for section in ('ai_counts', 'view_counts'):
        for key, old in a[section].items():
            print(section, key, old, '→', b[section][key])
    for section, key in [('ai_counts', 'travel._quote'), ('ai_counts', 'faction_economy.plan'),
                         ('ai_counts', 'grain_delivery.remaining_turns'), ('view_counts', 'faction_economy.pending'),
                         ('view_counts', 'disaster_costs._district'), ('view_counts', 'city_development.adjust_income')]:
        assert b[section][key] < a[section][key]
    builds = paired.read('artifacts.json')
    for key in ('art_count', 'art_sha256'):
        assert builds['control'][key] == builds['new'][key]
    assert builds['control']['commit'] == '8fc58257e924026dc4022058fef12532dd3f4176'
    assert builds['new']['files'].keys() == {'runtime/python.zip', 'runtime/engine-manifest.json'}
    print('identical art files', builds['new']['art_count'])
    sources = paired.read('sources.json')
    for name, (old, new) in sources.items():
        assert old != new and sha256(Path(name).read_bytes()).hexdigest() == new
    print('changed runtime sources verified against Python bundle', len(sources))


if __name__ == '__main__':
    # Keep the frozen case loader and hash checks. Apply this round's
    # whole-turn and view thresholds in place of ai85's AI threshold.
    paired_report = paired.report
    paired.report = report
    for i in range(1, 4):
        path = f'phase{i}.jsonl'
        if (paired.V / path).exists():
            paired.native(path, 1)
    work()
    paired.native()
    for mode in ('desktop', 'touch', 'iphone'):
        report(mode, [paired.web(mode, start) for start in paired.START])
        rows = [r for start in paired.START for r in paired.read(f'paired-{start}-{mode}.json')['rows']]
        for key in ('ms', 'ai', 'viewMs'):
            faster = sum(r['candidate'][key] < r['control'][key] for r in rows)
            print(mode, key, 'faster pairs', faster, '/', len(rows))
    paired.web('desktop', 99, True)
    smoke = json.loads((paired.V / 'smoke.txt').read_text().splitlines()[-1])
    assert smoke['ok'] and smoke['cpu_save_bytes_equal'] and smoke['logistics_route_parity']
    assert smoke['ai_turns'] and smoke['previews'] == 30
    print('smoke', smoke['requests'], 'requests, save', smoke['save_sha256'])
    print('PASS')
