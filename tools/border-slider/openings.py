"""Export only immutable map fields. No game commands or save files."""
from pathlib import Path
import json

from remake.session import (CampaignSession, city_names, faction_colors, map_names,
                            preview_city_history, profiles_at, world_campaign)

root = Path('game/data')
out = Path('build/border-slider')
out.mkdir(parents=True, exist_ok=True)
files = [root/f for folder in ('campaigns', 'supplements')
         for f in json.loads((root/folder/'index.json').read_text())['catalogs']]
session = CampaignSession(files, record_journal=False)


def snapshot(base, wide):
    catalog = session.surveyed_catalog(session.world_catalog(base) if wide else base)
    data = catalog.data
    y, m = data['start_year'], data['start_month']
    seats = city_names(catalog, y, m)
    labels = map_names(data, y, m, seats, profiles_at(data, y, m))
    active = set(data['active_cities'])
    cities = [dict(id=k, name=labels.get(k) or row['name'], seat=seats[k])
              for k, row in catalog.map_cities.items() if k in active]
    assert len(cities)==len(active)
    return dict(id=data['id'], title=base.data['title'], year=y, month=m, wide=wide,
                active=cities, opening=data['initial_owners'], city_history=preview_city_history(catalog),
                factions=data['factions'], faction_colors=faction_colors(catalog))


def save(name, obj):
    (out/name).write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')))


save('pack.json', world_campaign.additions(json.loads((root/'campaigns/208-10.json').read_text())))
save('openings.json', [snapshot(b,wide) for b in session.catalogs.values() for wide in (False,True)])
