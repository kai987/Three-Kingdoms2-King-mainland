"""Compare the old and new typhoon strikes on identical dates, seeds and city sets."""
import ast
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

import rasterio
import shapely as sh
from remake import cyclones, regional_hazards, world_campaign
from remake.session import CampaignSession

base = '5b9f800526ab8b664275068969b5b937c21c3b02'
# Parse the archived tables as literals. No historical code is executed.
def literal(name, key):
    src = subprocess.check_output(['git','show',base+':source/remake/'+name+'.py'])
    return next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(src))
                if isinstance(n,ast.Assign) and getattr(n.targets[0],'id',None)==key)


previous = literal('regional_hazards','TRACKS')
overseas = literal('regional_hazards','tracks') + literal('world_climate','CYCLONES')
assert len(previous)+len(overseas)==len(cyclones.PATH)==13
with rasterio.open('docs/verification/map-554/water.tif') as raster:
    for key, points in cyclones.PATH.items():
        wet = [int(v[0]) for v in raster.sample(points)]
        assert wet == [1,1,0,0,0], (key,wet)
print('13 tracks, 26 sea fixes, 39 land fixes')
island = json.loads(Path('docs/verification/map-557/zhouhu.geojson').read_text())
seat, quay, road, lane, land = [sh.geometry.shape(f['geometry']) for f in island['features']]
assert land.is_valid and land.contains(road) and not land.intersects(lane)
assert seat.equals(sh.Point(road.coords[0])) and quay.equals(sh.Point(road.coords[-1]))
with rasterio.open('docs/verification/map-554/water.tif') as raster:
    for line,expected in [(road,0),(lane,1)]:
        samples = list(sh.get_coordinates([line.interpolate(t/2000,normalized=True) for t in range(2001)]))
        assert all(int(v[0])==expected for v in raster.sample(samples))
print('GeoJSON shore, access and voyage 4002 / 4002')

def original(seed,turn,month,active):
    def draw(*keys,limit=100):
        return regional_hazards.roll(seed,turn,*keys,limit=limit)
    result={}
    if draw('storm') < (0,0,0,0,3,8,19,26,23,13,4,0)[month-1]:
        choices=(0,1,1,2,2,3,3,4,5) if 7<=month<=9 else (0,0,1,1,2,3)
        coast,fringe=previous[choices[draw('track',limit=len(choices))]]
        level=1+draw('storm-level',limit=3)
        for key in coast.split():
            if key in active:
                result[key]=level
        for key in fringe.split():
            if level>1 and key in active:
                result[key]=level-1
    for basin,band,months in overseas:
        if month in months and draw('cyclone',basin)<months[month]:
            for key in band.split():
                if key in active:
                    result[key]=1+draw('cyclone-level',basin,limit=3)
    return result

s=CampaignSession([Path('game/data/campaigns/208-10.json')],record_journal=False)
s.command('new',dict(faction='observer',full_world=True,seed=1,weather_rules_version=23,disaster_rules_version=20),0)
state=s.game.state
active=state.cities.keys()-{'zhouhu'}
counts=Counter()
digest=hashlib.sha256()
for seed in range(1,257):
    state.seed=seed
    for turn in range(1,37):
        month=(9+(turn-1)//3)%12+1
        old=original(seed,turn,month,active)
        new={}
        for basin,strength,targets in cyclones.passages(state,regional_hazards.roll,turn,month,active):
            counts[basin]+=1
            new.update(targets)
        assert old==new,(seed,turn,old,new)
        digest.update(json.dumps(new,sort_keys=True).encode())
assert set(counts)==set(cyclones.PATH)
print('V7 paired city strikes and levels 9216/9216, unpaired 0',digest.hexdigest())
print('corridor samples',dict(sorted(counts.items())))
for folder in ['campaigns','supplements']:
    for file in json.loads(Path('game/data',folder,'index.json').read_text())['catalogs']:
        data=json.loads(Path('game/data',file).read_text())
        pack=world_campaign.additions(data)
        old=world_campaign.additions(data,world_campaign.V7_ROUTES,world_campaign.V7_SITES)
        assert pack['cities'][:-1]==old['cities'] and pack['sea_routes'][:-1]==old['sea_routes']
        assert pack['regional_roads']==old['regional_roads']
        for groups in [pack,pack['late']]:
            assert groups['initial_owners']['zhouhu']=='realm_zhouhu'
        print(file,pack['sea_routes'][-1]['id'],'V7 positions and routes unchanged')
