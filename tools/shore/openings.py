"""Pair v12 and v13 maps. All samples use normal campaign route pricing."""
import gc
from hashlib import sha256
import json
from pathlib import Path

from remake import route_hazards, world_campaign as world
from remake.session import CampaignSession

root = Path('game/data')
out = Path('docs/verification/shore')
key = 'mokji:zhouhu:sea'
dates = {}
rows = []


def check(path):
    session = CampaignSession([path],record_journal=False)
    base = session.game.catalog
    old = world.expand(base,session._world_pack,legacy=12)
    new = session.world_catalog(base)
    data = new.data
    date = data['start_year']*100+data['start_month']
    assert date not in dates
    for field in ('active_cities','initial_owners','city_coordinates','initial_city_resources',
                  'initial_city_development','city_income','initial_governors'):
        assert old.data[field] == data[field], (date,field)
    routes = {r['id']:r for r in data['travel_routes']}
    previous = {r['id']:r for r in old.data['travel_routes']}
    assert len(routes)==len(data['travel_routes'])
    assert routes.keys()-previous.keys()=={key}
    assert all(routes[k]==r for k,r in previous.items())
    graph = session.surveyed_catalog(new).data
    leg = next(r for r in graph['travel_routes'] if r['id']==key)
    assert leg == routes[key]
    days = [route_hazards.evaluate_leg(graph,leg,start,end,data['start_month'])['days']
            for start,end in [('mokji','zhouhu'),('zhouhu','mokji')]]
    assert min(days)>0
    dates[date] = {k:data['initial_owners'][k] for k in data['active_cities']}
    assert all(dates[date][k]=='realm_'+k for k in ('mokji','gaya','saro','zhouhu'))
    rows.append([date,sha256(path.read_bytes()).hexdigest(),old.sha256,new.sha256,
                 len(dates[date]),len(previous),len(routes),leg['distance_km'],leg['sea_km'],*days])
    print(date,*rows[-1][4:],flush=True)


for group in ('campaigns','supplements'):
    for name in json.loads((root/group/'index.json').read_text())['catalogs']:
        check(root/name)
        gc.collect()
assert len(dates)==30
(out/'openings.tsv').write_text('date\tinput\tv12\tv13\tcities\told_routes\tnew_routes\tkm\tsea_km\tout_days\tback_days\n'
    +''.join('\t'.join(map(str,row))+'\n' for row in rows))
Path('build/shore/owners.js').write_text('globalThis.ShoreOwners='+json.dumps(dates,separators=(',',':'))+';\n')
