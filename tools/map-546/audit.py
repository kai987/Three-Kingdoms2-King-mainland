"""Audit both catalog modes, live officers, source attribution, and generated identities."""
from collections import Counter
import csv
import json
from pathlib import Path
from types import SimpleNamespace
from remake import civil_staff, runan_campaign, world_campaign
from remake.campaign import Catalog, Campaign

base = Path('game/data')
out = Path('build/m546')
out.mkdir(exist_ok=True, parents=True)
tables = [json.loads(Path('game/config/references', name + '.json').read_text())['abilities']
          for name in ('san14-abilities', 'san14-dlc-abilities')]
reference = {row['person_id']: row['stats'] for table in tables for row in table}
assert len(reference) == sum(map(len, tables)) == 1004
paths = [base / path for group in ('campaigns', 'supplements')
         for path in json.loads((base / group / 'index.json').read_text())['catalogs']]
assert len(paths) == 30
assert set(paths) == {p for group in ('campaigns','supplements')
                      for p in (base / group).glob('*.json') if p.name != 'index.json'}
unknown = {}
active = 0
for path in paths:
    original = Catalog(path)
    catalog = world_campaign.expand(original, world_campaign.additions(original.data))
    game = Campaign(catalog, record_journal=False)
    game.command('new', dict(faction=next(iter(original.factions)), seed=2026), 0)
    view = game.view()
    library = {p['person_id']:p for p in view['catalog']['library']}
    counts = Counter()
    assert len(library) == len(catalog.by_id)
    for ident, record in catalog.by_id.items():
        pid = record['person_id']
        row = library[pid]
        if pid not in reference:
            category = 'world' if pid.startswith('world-') else 'additional'
            if pid == runan_campaign.CAI_YANG:
                assert original.data['id'] == runan_campaign.SCENARIO
                category = 'event'
            counts[category] += 1
            unknown[pid] = (category, pid, record['name'])
            assert row['politics_source'] == 'estimated' and row['leadership'] is None
            continue
        counts['matched'] += 1
        expected = reference[pid]
        assert row['politics_source'] == 'san14'
        assert row['virtue'] == expected['charisma']
        for c in (original, catalog):
            p = c.profiles[ident]
            assert {k:getattr(p,k) for k in expected} == expected, (path,pid)
        assert {k:row['martial' if k == 'martial_strength' else k] for k in expected} == expected, (path,pid)
        if ident in game.state.officers:
            counts['live'] += 1
            active += 1
            wire = view['game']['officers'][str(ident)]['profile']
            assert {k:wire[k] for k in expected} == expected, (path,pid)
    assert counts['matched'] == 1004 and counts['additional'] == 79 and counts['live'] > 0
    print(path.stem, dict(counts), flush=True)
    del game, view, library, catalog
with (out / 'unmatched.csv').open('w', newline='') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow(('category','person_id','name'))
    writer.writerows(sorted(unknown.values()))
print('30 openings, 30120 five-stat rows per mode, live records',active)
print('Without a verified SAN14 row', dict(Counter(x[0] for x in unknown.values())))
game = SimpleNamespace(catalog=original)
state = SimpleNamespace(seed=2026)
pairs = Counter()
for n in range(1,4097):
    p = civil_staff._immutable_record(game,state,n)
    old = civil_staff._immutable_record(game,state,n,previous=True)
    assert all(p[k] == old[k] for k in p if k != 'profile')
    assert all(p['profile'][k] == old['profile'][k] for k in ('health_max','virtue','martial_strength'))
    typed = civil_staff.officer_profile(p)
    assert typed.politics == p['profile']['politics'] and typed.intellect == p['profile']['intellect']
    pairs[typed.intellect,typed.politics] += 1
for i in (0,1):
    assert {pair[i] for pair in pairs} == set(range(60,86))
assert {(60,85),(85,60)} <= pairs.keys()
print('4096 clerks, 60..85 x 60..85, distinct pairs',len(pairs),'same score',sum(pairs[i,i] for i in range(60,86)))
