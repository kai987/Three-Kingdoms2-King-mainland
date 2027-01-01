"""Verify recorded UI comparisons and recompute percentages from event counts."""
import csv
import json
import sys
from pathlib import Path

folder = Path(sys.argv[1] if len(sys.argv) > 1 else 'docs/verification/family78')


def read(name):
    return json.loads((folder / name).read_text(encoding='utf-8'))


for width in (1440, 390):
    control, current = (read(f'{phase}-{width}.json') for phase in ('before', 'after'))
    previous, now = current['before'], current['after']
    assert not control['errors'] and not current['errors'] and not current['overflow']
    # The taller mobile preview moves the outer panel. Compare its position
    # across commands within each build, and compare identical inputs across builds.
    assert all(control['before'][k] == v for k, v in previous.items() if k != 'scroll')
    assert previous == current['cancelled']
    assert not control['after']['lists'][0]['text'] and previous['lists'][0]['text']
    assert len({tuple(pair) for pair in control['sizes']['marriage']}) == 2
    assert set(current['sizes']) == {'marriage', 'dialogue', 'compact', 'event', 'lineage'}
    for group in current['sizes'].values():
        assert len(group) >= 2 and all(w == h == group[0][0] > 0 for w, h in group)
    for field in ('books', 'rev', 'marriages'):
        assert now[field] == previous[field] + 1
    for field in ('scroll', 'union', 'method'):
        assert now[field] == previous[field]
    assert len(now['lists']) == len(previous['lists']) == 2
    for old, new in zip(previous['lists'], now['lists']):
        assert all(new[k] == old[k] for k in ('text', 'sort', 'top'))
        assert new['synced'] and new['ordered'] and new['value'] != old['value']
    assert now['lists'][0]['count'] == previous['lists'][0]['count'] - 1
    assert current['visit']['lists'] == now['lists'] and current['localeChanged']
menus = read('menus.json')
assert {m['width'] for m in menus} == {390, 1440}
assert all(m['council'] and m['orders'] == 2 and not m['errors'] for m in menus)

weights = (3143, 2843, 2025, 1074, 337, 142, 117, 93, 92, 46, 45, 45)
rates = {13: 15.8, 16: 11, 20: 11, 25: 9.85, 30: 13, 35: 20.85, 40: 33.2, 45: 55.25}
with (folder / 'windows.csv').open(encoding='utf-8') as f:
    rows = list(csv.DictReader(f))
assert len(rows) == len(rates) * (len(weights) + 1)
errors = {'total': [], 'interval': []}
for age, rate in rates.items():
    entries = {r['days']: r for r in rows if int(r['age']) == age}
    assert len(entries) == 13
    assert sum(int(r['losses']) for k, r in entries.items() if k != 'all') == int(entries['all']['losses'])
    for i, w in enumerate((*weights, sum(weights)), start=2):
        key = f'{i*10}-{i*10+10}' if i < 14 else 'all'
        row = entries[key]
        assert int(row['weight']) == w and int(row['trials']) == 250_000
        actual = int(row['losses']) * 100 / int(row['trials'])
        expected = rate * w / sum(weights)
        delta = abs(expected - actual)
        for col, value in [('expected_pct', expected), ('actual_pct', actual), ('abs_delta_pp', delta)]:
            assert abs(float(row[col]) - value) <= 0.00000051
        assert delta < 0.6
        errors['total' if key == 'all' else 'interval'].append(delta)
print('UI checks passed. Max absolute differences (percentage points):',
      {key: round(max(values), 6) for key, values in errors.items()})
