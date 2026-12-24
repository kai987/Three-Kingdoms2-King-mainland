"""Regenerate GIS geometry from the same files used at game startup."""
from sites import city_positions
import json, sqlite3, shutil, subprocess, sys
from pathlib import Path
from collections import defaultdict
import fiona
from shapely.geometry import LineString, mapping
z=Path('build/m512')
t=Path('tools/map-512')
out=Path('build/m503/public/map510')
# Generate the established hydrography, epochs and terrain attributes first.
# Reuse the archived 5.11 delta, not a transient set of merge candidates.
work=Path('build/m511')
work.mkdir(exist_ok=True,parents=True)
for key in ['merges.tsv','reclaimed.tsv']:
    shutil.copyfile(Path('docs/verification/map-511')/key,work/key)
for old_plot in ('fengyi-review.png','runan-review.png'):
    out.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(Path('docs/verification/map-511')/old_plot,out/old_plot)
for script in ('510/atlas','510/gallery','511/gis','511/covers'):
    subprocess.run([sys.executable,'-B','tools/map-'+script+'.py'],check=True)
data=json.loads(Path('game/map-gis-data.js').read_text().split('GameGISData=')[1].strip()[:-1])
def dump(file,obj):file.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
def ll(p):return p[0]/26+72,50-p[1]/30
def coords(pts):
    return [ll(p) for j,p in enumerate(pts) if not j or p!=pts[j-1]]
def line(points,**meta):
    return dict(geometry=mapping(LineString(coords(points))),properties=meta)
dates={day:dict(roads=e['roads'],centres=[]) for day,e in data['dates'].items()}
for day,_,_,p,centre in city_positions(data):
    dates[day]['centres'].append([p,centre])
db=z/'world.gpkg'
shutil.copyfile(work/'world.gpkg',db)
water=[]
with fiona.open(db,layer='navigable') as f:
    for row in f:
        assert row.properties['scale']==1.5
        water.append(dict(geometry=dict(type=row.geometry.type,coordinates=row.geometry.coordinates),properties=dict(layer='navigable')))
dump(out/'core.json',dict(features=water))
# A projected map switch has no effect on WGS84. Do not simplify shared
# roads separately. Segments and their membership are available as layers.
parts=[]
membership=defaultdict(list)
for day,e in dates.items():
    for i in e['roads']:membership[i].append(day)
for i,(a,b,pieces,pier) in enumerate(data['roads']):
    for j,(flag,pts) in enumerate(pieces):
        parts.append(line(pts,road=i,seq=j,kind='wet' if flag else 'land',epochs=','.join(membership[i])))
    if pier:
        parts.append(line(pier,road=i,seq=len(pieces),kind='pier',epochs=','.join(membership[i])))
for i,(_,span,links) in enumerate(data['ferries']):
    for j,p in enumerate([span,*links]):
        parts.append(line(p,road=-i-1,seq=j,kind='land' if j else 'wet',epochs='all'))
with fiona.open(db,'w',driver='GPKG',layer='road_sections',crs='EPSG:4326',
                schema=dict(geometry='LineString',properties=dict(road='int',seq='int',kind='str',epochs='str'))) as f:
    f.writerecords(parts)
with sqlite3.connect(db) as c:
    c.execute("update gpkg_contents set last_change='2026-12-24T00:00:00.000Z' where table_name='road_sections'")
    assert c.execute('pragma integrity_check').fetchone()==('ok',)
network=dict(dates=dates,roads=data['roads'],ports=data['ports'],ferries=data['ferries'])
dump(out/'network.json',network)
saved=json.loads((out/'network.json').read_text())
assert saved==network
assert len(membership)==569 and len(dates)==30 and len(water)==96
n=0
with fiona.open(db,layer='roads') as f:
    assert len(f)==569
    for row in f:
        i=int(row.properties['key'])
        a,b,ps,pier=saved['roads'][i]
        assert (a,b)==(row.properties['src'],row.properties['dst'])
        q=coords([v for _,points in ps for v in points])
        assert q==list(row.geometry.coordinates),i
        n+=len(q)
with fiona.open(db,layer='road_sections') as f:
    assert len(f)==len(parts)
    for row,expected in zip(f,parts):
        assert list(row.geometry.coordinates)==list(expected['geometry']['coordinates'])
        assert dict(row.properties)==expected['properties']
print('verified 569 roads',n,'vertices',len(parts),'sections',len(water),'channels',len(dates),'epochs')
shutil.copyfile(db,out/'world.gpkg')
page=out/'index.html'
s=page.read_text().replace('歷史地理圖　5.11','歷史地理圖　5.12')
s=s.replace('<div class="layers">','''<div class="network">
<label>路網年代 <select id="opening" aria-label="路網年代"></select></label>
<div id="route-count"></div><button data-corridor="huai">汝南 · 淮河</button>
<button data-corridor="fengyi">馮翊 · 弘農</button>
</div><div class="layers">''')
s=s.replace('</style>','''.network{font:14px/1.65 system-ui;margin:8px 0 16px;color:var(--jade)}
.network select{width:auto;margin:0 0 5px 6px}.network button{margin-top:5px;font-size:13px}
</style>''')
s=s.replace('年份切換只更新史料判讀。','路網年代選擇各劇本的規劃線位，含待開渠港路。下方年份只更新史料判讀。')
s=s.replace('資料與製圖說明</a>', '資料與製圖說明</a>　<a href="../map512/">封面試繪</a>')
page.write_text(s)
js=out/'atlas.js'
s=js.read_text().replace('function overlay(){',(t/'network.js').read_text()+'\nfunction overlay(){')
s=s.replace(" chosen=p;"," $('#era').closest('.note').hidden=false;$('#place option:disabled')?.remove();chosen=p;")
s=s.replace(' overlay();',' overlay();drawRoads();')
s=s.replace(' function openLink(){',""" setupNetwork(await (await fetch('network.json')).json());
 function openLink(){""")
s=s.replace("  if(target==='check'){","  if(target==='huai'||target==='fengyi'){focusRoad(target);return}\n  if(target==='check'){")
s=s.replace('Math.min(28,Math.max','Math.min(72,Math.max')
js.write_text(s)
notes=out/'sources.html'
notes.write_text(notes.read_text().replace('Map 5.11','Map 5.12')+"""
<h2>5.12　路網與地表</h2>
<p>勘察圖、遊戲與資料庫採同一份道路。road_sections 保留各段順序、旱路、渡段、碼頭引橋和劇本清單，負號為獨立津渡。圖上會顯示該年規劃港路，實際可用港口和通行條件以遊戲為準。地表先預留通道與城港津口，水面循原岸線，地形與植物依可用空間選材。<a href="./#huai">查看淮河</a></p>
""")
