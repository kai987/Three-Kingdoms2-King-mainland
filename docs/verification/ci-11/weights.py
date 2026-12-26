"""Recompute the complete browser weights from the three reviewed runs."""
from pathlib import Path
from statistics import median
import json

folder = Path(__file__).resolve().parent
root = next(p for p in folder.parents if (p/'tools/browser-tests/full-case-durations.json').is_file())
baseline = json.loads((root/'tools/browser-tests/full-case-durations.json').read_text())
registry = json.loads((root/'tools/browser-tests/cases.json').read_text())
cases = {c['id']: c['title'] for c in registry['cases']}
for project, source in baseline['source'].items():
    series = []
    for rid, sha in zip(source['run_ids'], source['commits'], strict=True):
        path = folder/str(rid)/'browser.json' if rid == 51986724174 else folder/f'weights/{rid}-browser.json'
        report = json.loads(path.read_text())
        assert sha == report['commit']
        data = [c for c in report['cases'] if c['project'] == project]
        assert len(data) == len(cases) and {c['id']:c['title'] for c in data} == cases
        assert all([a['status'] for a in c['attempts']] == ['passed'] for c in data)
        series.append({c['id']:c['duration_ms'] for c in data})
    assert len(series)==3
    assert baseline['projects'][project] == {k:median(d[k] for d in series) for k in cases}
    print(project, len(cases), 'weights matched')

# The calibration runs and the first CI 1.1 run, excluding the follow-up.
restricted = {'command-books','facilities','order-confirmation-allocation'}
for project in baseline['projects']:
    by_case = {}
    for rid in [51939685025,51970041580,51986724174,51999249026]:
        path = folder/str(rid)/'browser.json' if (folder/str(rid)).is_dir() else folder/f'weights/{rid}-browser.json'
        rows = [row for row in json.loads(path.read_text())['cases'] if row['project']==project]
        serial = {row['shard'] for row in rows if row['id'] in restricted}
        for row in rows:
            by_case.setdefault(row['id'], [[],[]])[int(row['shard'] in serial)].append(row['duration_ms'])
    ratios = [median(pair)/median(single) for pair,single in by_case.values() if pair and single]
    print(project, len(ratios), 'cases in both modes, median duration ratio', round(median(ratios),3))
