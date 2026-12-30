"""Independent pair joins, coverage and economic diagnostics from the raw ledgers."""
from collections import Counter
import csv
from pathlib import Path
from types import SimpleNamespace

from remake import farmland, terrain_tables
from remake.session import CampaignSession
from remake.map_presentation import city_names
from catalogs import files

doc=Path('docs/verification/terrain-fields')
def load(name):
    with open(doc/(name+'.tsv')) as src:
        return list(csv.DictReader(src,delimiter='\t'))

def openings(name):
    rows=load(name)
    index={(r['opening'], r['world']):r for r in rows}
    assert len(rows)==len(index)==60
    return index

base= openings('base')
march=openings('march')
fields=openings('fields')
combined=openings('combined')
assert base.keys()==march.keys()==fields.keys()==combined.keys()
for k,b in base.items():
    for same in (march[k],fields[k],combined[k]):
        assert all(b[f]==same[f] for f in 'cities roads legs residents'.split())
    for f in 'grain deficit field_km2 max_km2'.split():
        assert b[f]==march[k][f]
        assert fields[k][f]==combined[k][f]
    assert b['days']==fields[k]['days']
    assert march[k]['days']==combined[k]['days']
segs=load('segments')
assert len(segs)==len(terrain_tables.ROADS)==563
print('matched 60/60, unmatched 0, control pairs without cross-effects 60/60')
print('variants',len(segs),'multiple classes',sum(int(r['classes'])>1 for r in segs),
      'bands',sum(int(r['samples']) for r in segs))
meters=Counter()
for (_,dist,_),pieces in terrain_tables.ROADS.items():
    assert sum(p[2] for p in pieces)==dist
    for kind,grade,m,_,_ in pieces:
        meters[kind]+=m
print('metres by terrain',dict(sorted(meters.items())))
print('series cities roads directions days grain residents below_self_sufficiency developed_km2 available_km2')
for name in ['base','fields-initial','fields-crop-only','march','fields','combined']:
    data=openings(name)
    assert data.keys()==base.keys()
    print(name,*(sum(int(row[col]) for row in data.values()) for col in list(next(iter(data.values())))[2:]))
turns=load('turns')
assert len(turns)==len({(t['opening'],t['treatment'],t['turn']) for t in turns})==24
assert all(int(t['meal_calls'])==1 for t in turns)
print('turns',len(turns),'meal calls',sum(int(t['meal_calls']) for t in turns))
ss=CampaignSession([files[0]],record_journal=False)
game=SimpleNamespace(catalog=ss.surveyed_catalog(ss.world_catalog(ss.game.catalog)))
names=city_names(game.catalog,184,2)
types=Counter()
assert set(farmland.GRAZING)<=terrain_tables.FIELDS.keys()
with open(doc/'land-use.tsv','w') as out:
    print('id name economy pastoral_weight district_km2 crop_cap_km2 graze_cap_km2 soil forage grade_limit'.replace(' ','\t'),file=out)
    for k in sorted(terrain_tables.FIELDS):
        d=farmland.district(game,k)
        assert 0<d.capacity<=d.surface
        kind='牧業' if d.share==100 else '農牧' if d.share else '農業'
        types[kind]+=1
        print(k,names.get(k,'—'),kind,d.share,d.surface,d.farm,d.pasture,d.soil,d.forage,farmland.limit(game,k),sep='\t',file=out)
print('districts',dict(types))
