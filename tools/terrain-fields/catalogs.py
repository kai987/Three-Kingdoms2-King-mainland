"""All dated surveyed road variants, including bypasses not yet in use."""
from pathlib import Path
import json
from remake.session import CampaignSession
from remake import route_network

files=sorted(Path('game/data/campaigns').glob('[0-9]*.json'))+[Path('game/data/supplements/279-11.json')]
assert len(files)==30
def variants():
    for file in files:
        ss=CampaignSession([file],record_journal=False)
        base=ss.game.catalog
        for full in (False,True):
            c=ss.surveyed_catalog(ss.world_catalog(base) if full else base)
            for r in route_network.variants(c.data['travel_routes']):
                if r['mode']=='land':
                    yield file.stem,full,r
if __name__=='__main__':
    rows={}
    for year,full,r in variants():
        tag=r['id'],r['distance_km'],r.get('peak_m',0)
        rows.setdefault(tag,dict(year=year,full=full,**{k:r[k] for k in ('id','from','to','via','terrain','distance_km','peak_m','special') if k in r}))
    Path('build/terrain-fields/catalog.json').write_text(json.dumps(list(rows.values())))
    print(len(rows))
