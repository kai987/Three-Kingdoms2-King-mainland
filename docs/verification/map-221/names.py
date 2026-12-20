"""Rebuild the city-by-city index, check every actual opening against the old data."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

from remake.session import CampaignSession
from remake.map_presentation import city_names, map_names
from remake.city_economy import profiles_at

sources = [row.split()[:5] for row in Path('game/config/atlas/seats.txt').read_text().splitlines()
           if row and not row.startswith('#')]
paths = sorted(Path('game/data/campaigns').glob('[0-9]*.json'))
session = CampaignSession(paths)
rows = session.view()['catalog']['scenarios']
assert len(rows) == 29 and len(sources) == 160
seen = defaultdict(set)
count = 0
for preview in rows:
    catalog = session.catalogs[preview['id']]
    original = json.loads((Path(sys.argv[1])/catalog.path.name).read_text())
    data = json.loads(catalog.path.read_text())
    assert [a[0] for a in sources] == [site['id'] for site in data['cities']]
    assert set(data['active_cities']) - set(original['active_cities']) == {'shangjun','dingxiang'}
    for k in ('city_profiles','city_coordinates','initial_city_resources','initial_owners','city_income','transit_control'):
        assert all(data[k][key] == value for key,value in original[k].items()), k
    assert [r for r in data['travel_routes'] if
            {r['from'],r['to']}.isdisjoint({'shangjun','dingxiang'})] == original['travel_routes']
    assert [k for k in data['active_cities'] if k not in ('shangjun','dingxiang')] == original['active_cities']
    for k in ('cities','links','regional_roads'):
        assert data[k][:len(original[k])] == original[k], k
    assert len(data['links']) == len(original['links']) + 5
    labels = {}
    for key in preview['active_cities']:
        profile = preview['city_profiles'][key]
        name = preview['city_names'][key]
        label = preview['map_names'].get(key, name)
        if len(label)>1 and (label[-1] in '县縣道亭' or len(label)>2 and label[-1] in '郡国國'):
            label = label[:-1]
        assert label and label not in labels, (preview['id'],key,label,labels.get(label))
        labels[label] = key
        tier = profile.get('kind',profile['tier'])
        if tier in ('giant','large'):
            assert key not in preview['map_names']
        seen[key].add((tier,name,label))
        count += 1
    assert labels['朔方']=='shuofang' and labels['上郡']=='shangjun' and labels['定襄']=='dingxiang'
assert count == 4111
# Three sites are not open at the beginning of any chapter. Exercise the real
# naming function on their scheduled founding dates without simulating a war.
later = {}
catalog = session.catalogs['mainland263-05']
for key in set(catalog.map_cities) - seen.keys():
    founding = catalog.data['city_foundings'][key]
    year, month = founding['year'], founding['month']
    names = city_names(catalog, year, month)
    profiles = profiles_at(catalog.data, year, month)
    label = map_names(catalog.data, year, month, names, profiles).get(key, names[key])
    assert label in {'wuxing': ('吴兴', '吳興'), 'shixing': ('始兴', '始興'), 'shian': ('始安',)}[key]
    later[key] = f'{year}.{month:02d} 設郡／{names[key]}→{label}'
assert len(later) == 3 and len(seen) + len(later) == 160
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['id','史圖','治所或代用點','約址','史圖口徑','開局級別／原稱→圖名'])
for key,title,seat,place,code in sources:
    variants = '、'.join(f'{tier}／{name}→{label}' for tier,name,label in sorted(seen.get(key, ())))
    out.writerow([key,title,seat,place,code,variants or later[key]])
print(len(rows),count,len(seen),file=sys.stderr)
