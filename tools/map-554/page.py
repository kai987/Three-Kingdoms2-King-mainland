"""Publish the new working survey to a local static directory, with 5.53 as a comparison."""
from areas import *
import sqlite3,subprocess,shutil,csv,gzip
r=setup()
page=Path(sys.argv[1]) if len(sys.argv)>1 else root/'page'
page.mkdir(parents=True,exist_ok=True)
for folder,names in [(prior,['ecoregions.tsv','ecoregions.tif']), (out,['water.tif','world.gpkg','ports.tsv','channels.geojson'])]:
    for name in names:shutil.copyfile(folder/name,page/name)
with (page/'prior.webp').open('wb') as f:
    subprocess.run(['git','show','b4a0cc7e15149b4b4be84f511eec5b588e873cf2:game/assets/map-426/expanded.webp'],stdout=f,check=True)
shutil.copyfile('game/assets/map-426/expanded.webp',page/'expanded.webp')
with rasterio.open(out/'water.tif') as f:
    with gzip.GzipFile(str(page/'water.gz'),mode='wb',mtime=0) as stream:
        for y in range(0,f.height,512):
            stream.write(np.packbits(f.read(1,window=Window(0,y,f.width,min(f.height-y,512))),axis=1,bitorder='little').tobytes())
with rasterio.open(prior/'ecoregions.tif') as f:
    (page/'eco.gz').write_bytes(gzip.compress(f.read(1).astype('<u2').tobytes(),mtime=0))
with sqlite3.connect(out/'world.gpkg') as c:
    towns=c.execute('SELECT i.x,i.y,d.name FROM district_index i JOIN district_shapes d ON i.revision=d.revision WHERE i.epoch=20810').fetchall()
dates=json.loads(subprocess.check_output(['node','-e',"require('./game/map-canal-data.js');console.log(JSON.stringify(Object.entries(GameCanalData).map(([k,v])=>[k,v.opens])))"]))
opened={key for key,date in dates if date and date<=[208,10]}
canal_ports={key for v in r.gis['voyages'] if v['group']=='canal' and v['id'] in opened for key in v['stops']}
active=[]
for i in r.gis['dates']['20810']['roads']:
    road=r.gis['roads'][i]
    if road[3] and r.gis['ports'][road[1]][2]==['canal'] and road[1] not in canal_ports:continue
    active.append(road)
active_keys={k for _,k,_,pier in active if pier}
ports=[]
for row in csv.DictReader((out/'ports.tsv').open(),delimiter='\t'):
    if row['key'] in active_keys:
        ports.append([float(row['icon_x']),float(row['icon_y'])])
lines=dict(roads=[(flag,ps) for a,b,parts,pier in active for flag,ps in (parts+([(0,pier)] if pier else []))],
           towns=towns,ports=ports,paths=[p for k,p,event in r.gis['paths'].values() if (not event or event in opened) and k!='explore'],
           canals=[r.gis['paths'][p][1] for key in sorted(opened) if key in r.gis['works'] for p in r.gis['works'][key][2]],
           rim=r.rim['routes'],ferries=r.gis['ferries'])
(page/'lines.json').write_text(json.dumps(lines,ensure_ascii=False,separators=(',',':')))
html=Path('tools/map-548/index.html').read_text()
html=html.replace('5.48','5.54').replace('水系与植被','河口与港津').replace('widths.tsv">断面实测','ports.tsv">港口坐标')
html=html.replace('交通与城址以 208 年开局为准','208 年 10 月城址及注册港津，含待探索港点')
html=html.replace('新底图','修正后').replace('原底图','修正前')
extra={'恒河三角洲':[89.9,22.4,110],'湄公河口':[106.1,10,74],'伊洛瓦底江口':[95.47,16.51,91],'华氏城 · 恒河':[85.30,25.66,23],'吕宋海港':[121.5745,18.39375,80]}
html=html.replace('const places={','const places={'+json.dumps(extra,ensure_ascii=False)[1:-1]+',')
html=html.replace('for(const k of keys)$(\'#place\').add(new Option(k,k));',"""for(const k of keys)$('#place').add(new Option(k,k));
const names=['bengal','mekong','irrawaddy','patna','luzon'];
function jump(){const i=names.indexOf(location.hash.slice(1));if(i>=0)$('#place').selectedIndex=i;}
jump();window.onhashchange=()=>{jump();focus()};""")
html=html.replace("$('#place').onchange=focus;","$('#place').onchange=()=>{focus();history.replaceState(null,'','#'+(names[$('#place').selectedIndex]||''))};")
html=html.replace('for(const ps of data.paths)', "for(const ps of data.canals)line(ps,'#267984',k*1.85);for(const ps of data.paths)")
html=html.replace('红点为港口。','红点为港标。新增河段为游戏推定。')
assert 'function jump()' in html
(page/'index.html').write_text(html)
print('Local comparison',len(ports),'registered approaches',len(towns),'sites',page)
