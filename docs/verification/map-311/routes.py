"""Compare physical road IDs with the separately registered bidirectional geometry."""
import collections
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

sys.path[:0] = ['source', 'game']
from remake import road_disasters, route_network, world_campaign
from remake.campaign import Catalog
from remake.map_presentation import city_names

root = Path('game/data')
lines = json.loads(subprocess.check_output(['node', Path(__file__).with_name('project.cjs')]))
unmatched = set()
cases = {}
totals = collections.Counter()


def signature(key):
    edges = []
    for part in lines.get(key, []):
        for path in part['d'].split('M')[1:]:
            assert 'Q' not in path
            pts = path.split('L')
            edges.extend(tuple(sorted((a, b))) for a, b in zip(pts, pts[1:]) if a != b)
    if not edges:
        unmatched.add(key)
    return sorted(edges)


for folder in ('campaigns', 'supplements'):
    for file in json.loads((root / folder / 'index.json').read_bytes())['catalogs']:
        data = json.loads((root / file).read_bytes())
        year, month = data['start_year'], data['start_month']
        cat = SimpleNamespace(data=data, map_cities=[c['id'] for c in data['cities']])
        names = city_names(cat, year, month)
        pack = world_campaign.additions(data)
        for world in (False, True):
            active = set(Catalog.active_city_ids(cat, year, month))
            opening = data['travel_routes']
            if world:
                active.update(c['id'] for c in pack['cities'])
                names.update({c['id']: c['name'] for c in pack['cities']})
                opening = opening + pack['regional_roads'] + pack['sea_routes']
            index = road_disasters.road_index(world)
            groups = collections.defaultdict(list)
            for r in route_network.effective(opening, active, year, month):
                if r['mode'] == 'land' and {r['from'], r['to']} <= active:
                    groups[tuple(sorted((r['from'], r['to'])))].append(r)
            counts = collections.Counter()
            for pair, routes in sorted(groups.items()):
                if len(routes) < 2:
                    continue
                ids = tuple(sorted(r['id'] for r in routes))
                pieces = {tuple(sorted(index.sections[key])) for key in ids}
                same = len(pieces) == 1
                if ids not in cases:
                    projected = [signature(key) for key in ids]
                    assert same == all(row == projected[0] for row in projected)
                days = {r['id']: r['days'] for r in routes}
                status = ('distinct' if not same else 'different_days' if len(set(days.values())) > 1 else 'same')
                counts[status] += 1
                case = cases.setdefault(ids, dict(pair='—'.join(names[x] for x in pair),
                                                  days=days, status=status, openings=0))
                assert case['status'] == status and case['days'] == days
                case['openings'] += 1
            totals[data['id']+'-'+str(int(world))] = dict(counts)
summary = collections.Counter(row['status'] for row in cases.values())
print(json.dumps(dict(summary=summary, unmatched=sorted(unmatched), cases=list(cases.values()),
                      boards=totals), ensure_ascii=False, indent=1))
assert not unmatched and len(totals) == 60 and summary == dict(same=34, different_days=4, distinct=2)
