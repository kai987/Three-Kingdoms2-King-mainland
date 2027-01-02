"""Independently match the saved inputs and all outputs before comparing times."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import mean, median

V = Path(os.getenv('ENGINE_EVIDENCE', 'docs/verification/ai85'))
INPUT = Path('docs/verification/engine80')
START = (99, 180)
ARMS = ('control', 'candidate')
NEW = {'dispatch_offer', 'council', 'offices', 'military_targets'}


def read(name):
    return json.loads((V / name).read_bytes())


def digest(turn):
    return sha256(gzip.decompress((INPUT / f'turn{turn}.json.gz').read_bytes())).hexdigest()


def matched(a, b, turn):
    assert a['turn'] == b['turn'] == turn
    assert a['view'] == b['view'] and a['save'] == b['save']
    assert len(a['view']) == len(a['save']) == 64


def report(label, rows, gate=True):
    overall = {key: [mean(pair) for pair in zip(*(r[key] for r in rows))] for key in rows[0]}
    for name, row in zip((*START, 'mean'), [*rows, overall]):
        print(label, name, ' '.join(f'{k} {a:.1f} → {b:.1f} ({(b / a - 1) * 100:+.2f}%)'
                                    for k, (a, b) in row.items()))
    if gate:
        assert overall['ai'][1] < overall['ai'][0]
        assert all(b <= a * 1.05 for a, b in (r['turn'] for r in rows))


def native(path='native.jsonl', trials=3):
    data = [json.loads(line) for line in (V / path).read_bytes().splitlines()]
    assert len(data) == 28 * trials
    cases = []
    for index, start in enumerate(START):
        fields = {'ai': 'ai_ns', 'turn': 'ns', 'view': 'view_ns'}
        values = {k: [] for k in fields}
        for trial in range(trials):
            pair = [[r for r in data if r['trial'] == trial and r['arm'] == arm and r['case'] == index]
                    for arm in ARMS]
            assert len(pair[0]) == 7
            for t, (a, b) in enumerate(zip(*pair, strict=True)):
                matched(a, b, start + t)
                assert a['warmup'] == b['warmup'] == (t == 0)
            for name, k in fields.items():
                values[name].append([mean(r[k] for r in arm[1:])/1e6 for arm in pair])
        cases.append({name: list(map(median, zip(*rows))) for name, rows in values.items()})
    report(path, cases, trials == 3)


def web(mode, start, blocked=False):
    prefix = 'fallback/' if blocked else ''
    doc = read(f'{prefix}paired-{start}-{mode}.json')
    assert doc['mode'] == mode and doc['save'] == digest(start)
    assert not any(doc[a]['errors'] for a in ARMS)
    assert len(doc['rows']) == (2 if blocked else 6)
    for i, row in enumerate(doc['rows']):
        assert row['index'] == i
        matched(row['control'], row['candidate'], start + i)
    batches = [b for r in doc['rows'] for b in r['batches']]
    if blocked:
        assert doc['blocked'] and batches and not any(batches)
    elif mode == 'iphone':
        assert 'iPhone' in doc['options']['userAgent'] and not batches and not doc['candidate']['helpers']
    else:
        assert batches and all(batches)
    fields = {'ai': 'ai', 'turn': 'ms', 'view': 'viewMs', 'render': 'drawMs'}
    return {k: [mean(r[a][field] for r in doc['rows']) for a in ARMS] for k, field in fields.items()}


def traffic():
    def compare(label, a, b):
        x, y = (r['request'] + r['reply'] for r in (a, b))
        for metric in ('calls', 'request', 'reply'):
            print(label, metric, a[metric], b[metric], 'change', round(100*(b[metric]/a[metric]-1), 2))
        print(label, 'bytes', x, y, 'change', round(100*(y/x-1), 2))
        assert b['calls'] < a['calls'] and y < x

    old, new = read('before.json'), read('after.json')
    assert old['turns'] == new['turns'] == 6 and NEW <= new['calls'].keys()
    compare('native', *({k: sum(r[k].values()) for k in ('calls', 'request', 'reply')} for r in (old, new)))
    doc = read('browser-traffic.json')
    assert doc['turns'] == 3 and len(doc['runs']) == 4
    totals = [Counter(), Counter()]
    for start in START:
        pair = [r for r in doc['runs'] if r['start'] == start]
        assert [r['build'] for r in pair] == ['control', 'new']
        assert pair[0]['hashes'] == pair[1]['hashes'] and len(pair[0]['hashes']) == 3
        assert pair[0]['version'] == pair[1]['version']
        assert NEW <= pair[1]['traffic'].keys()
        for i, r in enumerate(pair):
            assert r['input'] == digest(start)
            for counts in r['traffic'].values():
                totals[i].update(counts)
    compare('wasm', *totals)
    files = read('artifacts.json')
    for key in ('art_count', 'art_sha256'):
        assert files['control'][key] == files['new'][key]
    assert files['new']['files']['wasm/march_core.wasm']['sha256'] == sha256(
        Path('game/wasm/march_core.wasm').read_bytes()).hexdigest()


if __name__ == '__main__':
    for i in range(1, 5):
        path = f'phase{i}.jsonl'
        if (V / path).exists():
            native(path, 1)
    traffic()
    native()
    for mode in ('desktop', 'touch', 'iphone'):
        report(mode, [web(mode, turn) for turn in START])
    web('desktop', 99, True)
    smoke = json.loads((V / 'smoke.txt').read_text().splitlines()[-1])
    assert smoke['ok'] and smoke['cpu_save_bytes_equal'] and smoke['logistics_route_parity']
    assert smoke['ai_turns'] and smoke['previews'] == 30
    print('smoke', smoke['requests'], 'requests, save', smoke['save_sha256'])
    print('PASS')
