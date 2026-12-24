"""The road node and the visible city can differ. Share both with the atlas."""
import csv
from pathlib import Path


def city_positions(data):
    pending = {(day, key) for day, epoch in data['dates'].items() for key in epoch['sites']}
    with Path('docs/verification/map-506/roads.tsv').open() as records:
        for row in csv.DictReader(records, delimiter='\t'):
            day, key, tier = (row[k] for k in ('date', 'id', 'tier'))
            pending.remove((day, key))
            point, _, _, offsets = data['dates'][day]['sites'][key]
            dx, dy = ((offsets or {}).get(tier) or [0, 0])[:2]
            # Match the two displaced gates in game/map-gis.js.
            if tier == 'normal' and key == 'ito' and point == [1513.98, 493.8]:
                dx, dy = 0, 4
            if tier == 'normal' and key == 'fumi' and point == [1521.26, 492.9]:
                dx, dy = 4.5, 4
            yield day, key, tier, point, [point[0] + dx, point[1] + dy]
    assert not pending, sorted(pending)
