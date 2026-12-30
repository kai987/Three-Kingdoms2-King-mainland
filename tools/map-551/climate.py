"""Observe default 208 configurations in two separate, read-only opening sessions."""
import csv
import json
from pathlib import Path

from remake import linked_weather, seismic_belts, winter_climate
from remake.session import CampaignSession

out = Path('build/m551')
out.mkdir(parents=True, exist_ok=True)
rules = json.loads(Path('tools/map-547/rules.json').read_text())
groups = []
for world in (False, True):
    session = CampaignSession([Path('game/data/campaigns/208-10.json')], record_journal=False)
    session.command('new', dict(faction='observer', full_world=world, seed=2026, difficulty='normal',
                                lifespan='historical', **rules), 0)
    state = session.game.state
    catalog = session.game.catalog
    locations = set(state.cities)
    groups.append(locations)
    assert linked_weather.enabled(state) and winter_climate.enabled(state)
    assert seismic_belts.world_enabled(state) == world
    print('full world', world, 'cities', len(locations), 'disaster rules',
          state.extension['road_disasters']['version'], 'regional weather', seismic_belts.world_enabled(state))

ordinary, expanded = groups
extra = expanded - ordinary
names = {r["id"]: r["name"] for r in catalog.data["cities"]}
assert ordinary < expanded and len(extra) == 68 and len(extra & linked_weather.CLIMATE.keys()) == 54
print('rain profiles', len(extra & linked_weather.CLIMATE.keys()), 'general rules', len(extra - linked_weather.CLIMATE.keys()))
with (out / 'climate.tsv').open('w') as f:
    writer = csv.writer(f, delimiter='\t', lineterminator='\n')
    writer.writerow(['ID', '城点', '经度', '纬度', '冬季气候区', '分区雨季（月）', '跳过温带冷害抽取'])
    for key in sorted(extra):
        zone = catalog.climate.cities[key]['climate_region_id']
        profile = linked_weather.CLIMATE.get(key)
        months = '、'.join(map(str, profile[1])) if profile else '通用规则'
        writer.writerow([key, names[key], *catalog.climate.coordinates[key], zone, months,
                         '是' if key in linked_weather.TROPICS else '否'])
