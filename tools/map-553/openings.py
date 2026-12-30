"""Paired all-catalog climate audit with handoff and read-only checks."""
import csv
import json
from pathlib import Path

from remake import regional_hazards, world_climate, world_sites, rim_sites
from remake.session import CampaignSession

base = Path('game/data')
cases = [base/p for folder in ['campaigns','supplements']
         for p in json.loads((base/folder/'index.json').read_text())['catalogs']]
assert len(set(cases)) == len(cases) == 30
rules = json.loads(Path('tools/map-547/rules.json').read_text())
expected = world_sites.SITES.keys() | rim_sites.SITES.keys()
normals = world_climate.MONTHS.keys()
seen = set()
with Path('build/m553/openings.tsv').open('w') as out:
    log = csv.writer(out, delimiter='\t', lineterminator='\n')
    log.writerow(('scenario','month','city_count','world_points','climate_points','retained_core',
                  'not_active','unmatched','reload'))
    for file in cases:
        session = CampaignSession([file],record_journal=False)
        results = []
        for version in (19,20):
            options = dict(rules,disaster_rules_version=version)
            result = session.command('new', dict(faction='observer', full_world=True, seed=2026,
                                     difficulty='normal', lifespan='historical', **options),session.revision)
            game = session.game
            state = game.state
            active = set(state.cities)
            hits = regional_hazards.current(state)
            results.append((active, {k:v for k,v in hits.items() if k not in normals}))
            weather = result['catalog']['weather']
            if version == 19:
                assert 'local_climate' not in weather
        assert results[0] == results[1],file
        local = set(weather['local_climate'])
        seen |= local
        unmatched = sorted((active & normals) ^ local)
        assert not unmatched
        snapshot = session.export_save(compact=True)
        session.load_save(snapshot,session.revision)
        assert session.export_save(compact=True)==snapshot,file
        assert session.view()['catalog']['weather']['local_climate']==weather['local_climate']
        log.writerow((file.stem,state.month,len(active),len(active&expected),len(local),
                      len(active-normals),','.join(sorted(normals-active)),unmatched,'OK'))
        out.flush()
        print(file.stem,len(active),len(local),flush=True)
assert seen==normals
