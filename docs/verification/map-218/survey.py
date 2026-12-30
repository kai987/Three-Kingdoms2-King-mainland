"""Compare every catalog entry against the exact survey used by the browser."""
import csv
import json
from pathlib import Path
import sys

game = Path(__file__).resolve().parents[3] / 'game'
seats = json.loads((game/'map-history-data.js').read_text().split('=', 1)[1].rstrip(';\n'))
survey = {r['id']: r for r in seats if r['region'] == 'C'}
base = json.loads((game/'data/campaigns/208-10.json').read_bytes())
old = base['city_coordinates']
assert set(survey) == set(old)
cases = sorted((game/'data/campaigns').glob('[0-9]*.json'))
assert len(cases) == 29
count = 0
for path in cases:
    campaign = json.loads(path.read_bytes())
    for key in campaign['active_cities']:
        assert campaign['city_coordinates'][key] == old[key], (path.name, key)
        count += 1
assert count == 4053
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['id', '戰役名', '史圖名', '治所或代用點', '今地參照', '口徑', '原經', '原緯', '史圖經', '史圖緯', '變更'])
for row in base['cities']:
    key = row['id']
    r = survey[key]
    writer.writerow([key, row['name'], r['name'], r['seat'], r['locality'], r['source'],
                     *old[key], *r['ll'], '調整' if old[key] != r['ll'] else '保留'])
