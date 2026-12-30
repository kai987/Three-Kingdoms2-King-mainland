import json, gzip
from pathlib import Path
from remake.session import CampaignSession
root=Path('build/relief43')
raw=json.load(gzip.open(root/'local-openings.json.gz'))
names={}
for case in Path('docs/verification/tax-long/scenarios.txt').read_text().splitlines():
    folder='supplements' if case=='279-11' else 'campaigns'
    s=CampaignSession([Path('game/data')/folder/(case+'.json')],record_journal=False)
    base=next(iter(s.catalogs.values()))
    for world, catalog in [('core',base),('full', s.world_catalog(base))]:
        key=world+'/'+case
        if key not in raw: continue
        data=catalog.data
        cities={r['id']:r['name'] for r in data['cities']}
        owners={r['id']:r['name'] for r in data['factions']}
        owners['neutral']='中立'
        assert raw[key].keys() <= cities.keys()
        names[key] = dict(cities=cities,owners=owners,title=data.get('main_scenario',{}).get('title',data['title']))
    print(case,flush=True)
(root/'names.json').write_text(json.dumps(names,ensure_ascii=False,separators=(',',':')))
