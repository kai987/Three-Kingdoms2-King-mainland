"""Compare actual openings and pre-change saves. Run baseline.py on frozen source first."""
import csv
import json
from pathlib import Path

from remake.session import CampaignSession

b = Path('build/han184')
d = Path('docs/verification/han-184')
before = json.loads((b/'catalogs.json').read_text())
files = sorted(Path('game/data/campaigns').glob('[0-9]*.json')) + [Path('game/data/supplements/279-11.json')]
changes = dict.fromkeys('henei hedong hongnong fengyi fufeng'.split(), 'han')
changes.update(anping='yellow_turban', qinghe='yellow_turban')
summary, seats = [], []
for path in files:
    ss = CampaignSession([path], record_journal=False)
    base = ss.game.catalog
    preview = ss._scenario_previews()[0]
    for full in (False, True):
        key = f'{path.stem}-{int(full)}'
        catalog = ss.world_catalog(base) if full else base
        game = ss.command('new', dict(faction='observer', seed=18402, full_world=full), ss.revision)
        view = game['catalog']
        state = ss.game.state
        owners = {k:c.owner for k,c in state.cities.items()}
        assert {k:catalog.data['initial_owners'][k] for k in owners} == owners
        projection = dict(owners=owners, factions=view['factions'], preview=preview, pack=view['world_pack'] if full else None)
        (b/(key+'.json')).write_text(json.dumps(projection, ensure_ascii=False))
        old_digest = before[key]
        count = 0
        if path.stem == '184-02':
            assert old_digest != catalog.sha256
            new = ss.export_save(compact=True)
            prior = json.loads((b/f'old-{int(full)}.json').read_text())
            ss.load_save(prior,ss.revision)
            assert prior == ss.export_save(compact=True)
            old = ss.game.state
            assert set(old.cities) == set(state.cities)
            assert {k:c.owner for k,c in old.cities.items()} | changes == owners
            assert state.soldiers['initial'] == old.soldiers['initial']
            assert sum(o.owner=='neutral' for o in old.cities.values()) == (99 if full else 100)
            for k,c in state.cities.items():
                o = old.cities[k]
                assert (o.gold,o.grain,o.reserves,o.roster.officer_ids) == (c.gold,c.grain,c.reserves,c.roster.officer_ids)
                if o.owner!=c.owner:
                    count+=1
                h=view['city_history'].get(k,{})
                a=h.get('authority_184',{})
                if a.get('owner') == c.owner:
                    kind = a['kind']
                elif k=='xiyu' and c.owner=='han':
                    kind='official'
                elif c.owner.startswith('realm_') or c.owner=='south_xiongnu':
                    kind='tribe'
                else:
                    assert k=='luzon', k
                if k=='luzon':
                    assert not a
                    kind='unbuilt'
                elif c.owner=='neutral':
                    assert a['region'] and h['neutral_label']
                seats.append((int(full), k, view['map_names'].get(k) or catalog.map_cities[k]['name'],
                              preview['city_names'].get(k, catalog.map_cities[k]['name']),
                              o.owner,c.owner,kind,h['neutral_label'] if c.owner=='neutral' else '-'))
            assert count==7
            ss.load_save(new,ss.revision)
            assert ss.export_save(compact=True)==new
        else:
            assert catalog.sha256 == old_digest
        summary.append((key,old_digest,catalog.sha256,len(owners),count))
        print(key,len(owners),count,flush=True)

assert len(summary)==len(before)==60
for name, header, rows in [('compare','opening before after seats changed', summary),
                           ('seats','world city district seat previous military administration local_title',seats)]:
    with (d/(name+'.tsv')).open('w',encoding='utf-8',newline='') as f:
        out=csv.writer(f, delimiter='\t', lineterminator='\n')
        out.writerow(header.split())
        out.writerows(rows)
