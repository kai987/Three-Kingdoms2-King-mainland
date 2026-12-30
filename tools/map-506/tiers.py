"""Resolve each city's actual dated tier from the campaign catalogue."""
from pathlib import Path
import json
from remake.city_economy import profile_at
base=Path('build/m506')
data=json.loads((base/'map-gis-data.js').read_text().split('GameGISData=')[1].strip()[:-1])
epochs=json.loads(Path('build/m426/public/world.json').read_text())['epochs']
files={str(e['date']):e['file'] for e in epochs}
tiers={}
for date,e in data['dates'].items():
    year,month=date[:3],date[3:]
    doc=json.loads(Path('game/data',files[date]).read_text())
    def current(site):
        profile=profile_at(doc,site,int(year),int(month))
        return 'outpost' if profile.get('kind')=='frontier_outpost' else profile['tier']
    tiers[date]={k:current(k) for k in e['sites']}
(base/'tiers.json').write_text(json.dumps(tiers,separators=(',',':')))
