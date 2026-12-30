"""Look for island polities, including inactive city records, in each expanded catalog."""
import csv
import json
from pathlib import Path
import re
import sys

from remake.session import CampaignSession

root = Path('game/data')
rules = json.loads(Path('tools/map-547/rules.json').read_text())
cases = [root / item for folder in ('campaigns', 'supplements')
         for item in json.loads((root / folder / 'index.json').read_text())['catalogs']]
assert len(cases) == len(set(cases)) == 30
# Generous search windows in degrees, for candidate review (not territory polygons).
windows = {'Jeju': (126, 33, 127.15, 33.7), 'Ryukyu': (122.75, 24, 130.6, 30.55)}
names = re.compile('济州|濟州|耽羅|耽罗|州胡|琉球|流求|琉求|沖縄|沖繩|冲绳|首里|奄美|宮古|宫古|八重山|'
                   'jeju|cheju|tamna|ryukyu|okinawa|amami|miyako|yaeyama|shuri', re.I)
rows = csv.writer(sys.stdout, delimiter='\t', lineterminator='\n')
rows.writerow(('scenario', 'active', 'catalog', 'factions', 'coordinates missing', *windows, 'name hits'))
for path in cases:
    session = CampaignSession([path], record_journal=False)
    session.command('new', dict(faction='observer', full_world=True, seed=2026, difficulty='normal',
                                lifespan='historical', **rules), 0)
    catalog = session.game.catalog
    cities, factions = (catalog.data[k] for k in ('cities', 'factions'))
    points = catalog.climate.coordinates
    missing = set(session.game.state.cities).union(c['id'] for c in cities).difference(points)
    matches = [c['id'] for c in cities + factions if names.search(c['id'] + ' ' + c['name'])]
    sites = [[key for key, (x, y) in points.items() if w <= x <= e and s <= y <= n]
             for w, s, e, n in windows.values()]
    rows.writerow((path.stem, len(session.game.state.cities), len(cities), len(factions),
                   sorted(missing), *sites, matches))
    assert not (missing or matches or any(sites)), path
