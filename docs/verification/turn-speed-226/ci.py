"""Check two full four-shard/device receipts from calibrate_campaign_shards.py."""
from pathlib import Path
import gzip
import json
import sys


def read(path):
    data = json.loads(gzip.decompress(Path(path).read_bytes()))
    wf = data["workflow"]
    print(data['run_id'], wf['sha'], wf['conclusion'], wf['last_gate_prerequisite'])
    assert wf["conclusion"] == "success"
    assert any(j["job"] == "verify / gate" and j["conclusion"] == "success" for j in wf["jobs"])
    assert sum(j['elapsed'] for j in wf['jobs'] if j['conclusion'] == 'success') == wf['successful_job_seconds']
    inventory = {}
    for backend in ("python", "rust"):
        groups = data["campaign"][backend]
        assert [g['shard'] for g in groups] == list(range(1, 7))
        modules = []
        total = 0
        for g in groups:
            assert g['passed'] and sorted(g['files']) == sorted(g['module_ms'])
            assert len(g['workers']) == 2 and all(w['passed'] and w['cases'] for w in g['workers'])
            assert sorted(g['files']) == sorted(f for w in g['workers'] for f in w['files'])
            modules.extend(g['files'])
            total += sum(w['cases'] for w in g['workers'])
        assert len(modules) == len(set(modules)) == 214
        inventory[backend] = sorted(modules)
        print(backend, len(modules), "modules,", total, "loaded tests")
    browser = data['browser']
    assert browser['commit'] == wf['sha']
    assert len(browser['shards']) == 8
    metrics = {k:wf[k] for k in ('workflow_elapsed','successful_job_seconds')}
    for device in ("desktop-chromium", "touch-chromium"):
        rows = [r for r in browser["cases"] if r['project'] == device]
        assert {r['shard'] for r in rows} == {1, 2, 3, 4}
        assert len(rows) == len({r['id'] for r in rows}) == 84
        assert all(r['attempts'][-1]['status'] == 'passed' for r in rows)
        inventory[device] = sorted((r['id'], r['title']) for r in rows)
        opening = [r for r in rows if r['id'] in ('opening-catalog-first', 'opening-catalog-second')]
        assert len(opening) == 2
        metrics[device] = sum(r['duration_ms'] for r in opening) / 1000
        print(device, len(rows), "cases,", sum(len(r['attempts']) for r in rows), "attempts")
    metrics['opening_sum'] = metrics['desktop-chromium'] + metrics['touch-chromium']
    return inventory, metrics


if __name__ == '__main__':
    old, a = read(sys.argv[1])
    new, b = read(sys.argv[2])
    assert old == new
    print("Seconds before / after / percent saved")
    for metric in a:
        print(metric, a[metric], b[metric], round((1-b[metric]/a[metric])*100, 2))
