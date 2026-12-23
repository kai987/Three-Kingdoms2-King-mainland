"""Read identity bindings from the playable opening catalog, including world mode."""
from pathlib import Path
import json

from remake.session import CampaignSession

data = Path('game/data')
paths = [data / name for group in ('campaigns', 'supplements')
         for name in json.loads((data / group / 'index.json').read_text())['catalogs']]
session = CampaignSession(paths, record_journal=False)
catalog = session.view()['catalog']
scenarios = catalog['scenarios']
assert len(scenarios) == 30
people = {f['ruler_person_id']: f['captain'] for s in scenarios for f in s['factions']}
assert len(people) == 76, len(people)
# Bian Zhang appears in November 184, after the opening selection screen.
all_rulers = {c.by_id[c.data['faction_rulers'][f['id']]]['person_id']: f['captain']
              for c in session.catalogs.values() for f in c.data['factions']}
assert set(all_rulers) - set(people) == {'historical-bian-zhang'}
assert len(all_rulers) == 77
chiefs = {f['ruler_person_id']: f['captain'] for f in catalog['world_pack']['factions']}
assert len(chiefs) == 45
print(json.dumps({**all_rulers, **chiefs}, ensure_ascii=False, sort_keys=True, indent=2))
